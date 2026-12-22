#!/usr/bin/env python3
"""Offline VRAM, KV-Cache, License & Tokenizer Capacity Auditor for 2026-12 Local/Open-Weight Coding LLMs.

Pure Python 3 standard library. Zero network calls or third-party dependencies.
Provides:
  1. Explicit memory accounting separating ACTIVE vs TOTAL STORED weights (e.g., Qwen4-35B-A3B:
     3B active vs 56.8B stored = 113.6 GB BF16 / 46.9 GB measured NVFP4+FP8 mixed precision).
  2. Real HuggingFace config.json parser (--hf-config, Dense GQA & Sparse MoE parameter/KV derivation),
     local serving config auditor (--serving-config JSON/JSONC/TOML), and live repository workload
     scanner (--scan-repo with locale tokenizer-inflation detection & symlink/NTFS-junction containment).
  3. Context & concurrency KV-Cache sizing, unified-memory OS headroom reservation, and 3-tier
     diagnosis: FIT_FULL_GPU | NEEDS_CPU_OFFLOAD | CERTAIN_OOM.
  4. Checkpoint-specific commercial/regional license compliance checks (Apache 2.0 / MIT vs
     Tencent Hy License 1.0 $50M MaaS / 100M MAU cliff vs Llama 4 EU developer restriction)
     and cross-tokenizer inflation alerts (Wavect 2026-12-05 measured up to +43.3% on German).
  5. 28 deterministic self-tests (--selftest) + 10-scenario hardware matrix (--run-matrix).
"""

from __future__ import annotations

import argparse
from dataclasses import asdict, dataclass
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import tomllib
from typing import Any


class PathEscapeError(RuntimeError):
    """Raised when a scanned repository contains an out-of-root symlink or NTFS junction."""


@dataclass(frozen=True)
class ModelPreset:
    key: str
    label: str
    stored_params_b: float
    active_params_b: float
    n_layers: int
    n_kv_heads: int
    head_dim: int
    kv_layer_ratio: float
    native_context: int
    vision_overhead_gb: float
    license_id: str
    tokenizer_de_ratio: float
    measured_4bit_gb: float | None = None


MODEL_PRESETS: dict[str, ModelPreset] = {
    "gpt-oss-20b": ModelPreset(
        key="gpt-oss-20b",
        label="GPT-OSS 20B (21B total / 3.6B active MoE)",
        stored_params_b=21.0,
        active_params_b=3.6,
        n_layers=24,
        n_kv_heads=8,
        head_dim=128,
        kv_layer_ratio=1.0,
        native_context=131_072,
        vision_overhead_gb=0.0,
        license_id="apache-2.0",
        tokenizer_de_ratio=1.25,
        measured_4bit_gb=12.4,
    ),
    "gemma-4-12b": ModelPreset(
        key="gemma-4-12b",
        label="Gemma 4 12B (11.95B multimodal)",
        stored_params_b=11.95,
        active_params_b=11.95,
        n_layers=48,
        n_kv_heads=8,
        head_dim=256,
        kv_layer_ratio=0.5,
        native_context=262_144,
        vision_overhead_gb=1.1,
        license_id="apache-2.0",
        tokenizer_de_ratio=1.25,
    ),
    "qwen3.8-27b": ModelPreset(
        key="qwen3.8-27b",
        label="Qwen3.8-27B (27B dense + vision)",
        stored_params_b=27.0,
        active_params_b=27.0,
        n_layers=64,
        n_kv_heads=8,
        head_dim=128,
        kv_layer_ratio=1.0,
        native_context=262_144,
        vision_overhead_gb=1.4,
        license_id="apache-2.0",
        tokenizer_de_ratio=1.30,
    ),
    "muse-glimmer-30b": ModelPreset(
        key="muse-glimmer-30b",
        label="Muse Glimmer-30B (29.6B dense + perception)",
        stored_params_b=29.6,
        active_params_b=29.6,
        n_layers=64,
        n_kv_heads=8,
        head_dim=128,
        kv_layer_ratio=1.0,
        native_context=131_072,
        vision_overhead_gb=1.5,
        license_id="apache-2.0",
        tokenizer_de_ratio=1.24,
    ),
    "qwen4-35b-a3b": ModelPreset(
        key="qwen4-35b-a3b",
        label="Qwen4-35B-A3B (56.8B stored / 3B active MoE+PLE+MTP)",
        stored_params_b=56.8,
        active_params_b=3.0,
        n_layers=40,
        n_kv_heads=8,
        head_dim=128,
        kv_layer_ratio=0.25,
        native_context=1_048_576,
        vision_overhead_gb=1.2,
        license_id="apache-2.0",
        tokenizer_de_ratio=1.30,
        measured_4bit_gb=46.9,
    ),
    "glm-5.3": ModelPreset(
        key="glm-5.3",
        label="GLM-5.3 (753B cluster checkpoint)",
        stored_params_b=753.0,
        active_params_b=40.0,
        n_layers=92,
        n_kv_heads=8,
        head_dim=128,
        kv_layer_ratio=1.0,
        native_context=1_048_576,
        vision_overhead_gb=0.0,
        license_id="glm-5.3-license",
        tokenizer_de_ratio=1.45,
    ),
    "deepseek-v4.1-flash": ModelPreset(
        key="deepseek-v4.1-flash",
        label="DeepSeek V4.1 Flash-1017 (763B MoE)",
        stored_params_b=763.0,
        active_params_b=37.0,
        n_layers=61,
        n_kv_heads=8,
        head_dim=128,
        kv_layer_ratio=0.25,
        native_context=1_048_576,
        vision_overhead_gb=1.2,
        license_id="mit",
        tokenizer_de_ratio=1.58,
    ),
    "hy4-final": ModelPreset(
        key="hy4-final",
        label="Tencent Hy4 Final (770B total / 49B active)",
        stored_params_b=770.0,
        active_params_b=49.0,
        n_layers=80,
        n_kv_heads=8,
        head_dim=128,
        kv_layer_ratio=1.0,
        native_context=1_048_576,
        vision_overhead_gb=1.5,
        license_id="tencent-hy-1.0",
        tokenizer_de_ratio=1.57,
    ),
    "kimi-k3.1-pro": ModelPreset(
        key="kimi-k3.1-pro",
        label="Kimi K3.1 Pro (2.8T total / 104B active)",
        stored_params_b=2800.0,
        active_params_b=104.0,
        n_layers=96,
        n_kv_heads=8,
        head_dim=128,
        kv_layer_ratio=0.35,
        native_context=1_048_576,
        vision_overhead_gb=1.8,
        license_id="kimi-k3.1-pro-license",
        tokenizer_de_ratio=1.78,
    ),
    "llama-4-scout": ModelPreset(
        key="llama-4-scout",
        label="Llama 4 Scout (109B total / 17B active)",
        stored_params_b=109.0,
        active_params_b=17.0,
        n_layers=48,
        n_kv_heads=8,
        head_dim=128,
        kv_layer_ratio=1.0,
        native_context=10_000_000,
        vision_overhead_gb=1.5,
        license_id="llama-4-community",
        tokenizer_de_ratio=1.30,
    ),
}

WAVECT_TOKENIZER_BENCHMARK: list[dict[str, Any]] = [
    {"model": "Muse Glimmer-30B", "vocab": 202048, "en": 132, "de": 164, "es": 162, "zh": 130, "python": 94, "json": 52},
    {"model": "Qwen3.8-27B / Qwen4-35B-A3B", "vocab": 248077, "en": 132, "de": 171, "es": 168, "zh": 125, "python": 99, "json": 60},
    {"model": "GLM-5.3", "vocab": 154856, "en": 132, "de": 191, "es": 191, "zh": 128, "python": 93, "json": 53},
    {"model": "Hy4", "vocab": 120832, "en": 132, "de": 207, "es": 203, "zh": 124, "python": 95, "json": 53},
    {"model": "DeepSeek V4.1 Flash-1017", "vocab": 129280, "en": 132, "de": 209, "es": 197, "zh": 126, "python": 96, "json": 55},
    {"model": "Kimi K3.1 Pro", "vocab": 163584, "en": 132, "de": 235, "es": 229, "zh": 124, "python": 94, "json": 52},
]

SCAN_EXTENSIONS = {
    ".py",
    ".mjs",
    ".cjs",
    ".js",
    ".ts",
    ".tsx",
    ".jsx",
    ".css",
    ".html",
    ".md",
    ".rst",
    ".txt",
    ".json",
    ".toml",
    ".yaml",
    ".yml",
    ".sh",
    ".po",
    ".sql",
    ".go",
    ".rs",
}

SKIP_SCAN_DIRS = {
    ".git",
    "__pycache__",
    "node_modules",
    ".venv",
    "venv",
    "dist",
    "build",
    ".svelte-kit",
    ".turbo",
    ".next",
    ".nuxt",
    ".cache",
    ".output",
    "coverage",
    ".pytest_cache",
    ".mypy_cache",
}

LOCKFILE_NAMES = frozenset({
    "pnpm-lock.yaml",
    "package-lock.json",
    "npm-shrinkwrap.json",
    "yarn.lock",
    "bun.lock",
    "bun.lockb",
    "poetry.lock",
    "uv.lock",
    "Pipfile.lock",
    "Cargo.lock",
    "Gemfile.lock",
    "composer.lock",
    "mix.lock",
    "flake.lock",
})

GENERATED_FILE_SUFFIXES = (
    ".min.js",
    ".min.css",
    ".bundle.js",
    ".map",
    ".snap",
)


@dataclass
class ComplianceAlert:
    code: str
    severity: str
    message: str


def _is_link_or_junction(path_str: str) -> bool:
    if os.path.islink(path_str):
        return True
    is_junc = getattr(os.path, "isjunction", None)
    return bool(is_junc and is_junc(path_str))


def _strip_jsonc(raw: str) -> str:
    """Strip // line comments, /* */ block comments, and trailing commas outside strings."""
    out: list[str] = []
    i = 0
    n = len(raw)
    in_str = False
    esc = False
    while i < n:
        ch = raw[i]
        if in_str:
            out.append(ch)
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == '"':
                in_str = False
            i += 1
            continue
        if ch == '"':
            in_str = True
            out.append(ch)
            i += 1
            continue
        if ch == "/" and i + 1 < n and raw[i + 1] == "/":
            i += 2
            while i < n and raw[i] not in ("\r", "\n"):
                i += 1
            continue
        if ch == "/" and i + 1 < n and raw[i + 1] == "*":
            i += 2
            while i + 1 < n and not (raw[i] == "*" and raw[i + 1] == "/"):
                i += 1
            i += 2
            continue
        out.append(ch)
        i += 1
    no_comments = "".join(out)
    # Remove trailing commas before closing } or ] outside strings
    cleaned: list[str] = []
    i = 0
    m = len(no_comments)
    in_str = False
    esc = False
    while i < m:
        ch = no_comments[i]
        if in_str:
            cleaned.append(ch)
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == '"':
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
            while j < m and no_comments[j] in (" ", "\t", "\r", "\n"):
                j += 1
            if j < m and no_comments[j] in ("}", "]"):
                i += 1
                continue
        cleaned.append(ch)
        i += 1
    return "".join(cleaned)


def load_structured_config(path: Path) -> dict[str, Any]:
    if not path.is_file():
        raise FileNotFoundError(f"Configuration file not found: {path.name}")
    raw = path.read_text(encoding="utf-8-sig")
    if path.suffix.lower() == ".toml":
        data = tomllib.loads(raw)
    else:
        data = json.loads(_strip_jsonc(raw))
    if not isinstance(data, dict):
        raise ValueError(f"Expected JSON/TOML object in {path.name}")
    return data


def parse_hf_config(path: Path) -> dict[str, Any]:
    """Derive stored/active parameters and KV-Cache geometry from a HuggingFace config.json."""
    cfg = load_structured_config(path)
    tc = dict(cfg)
    if isinstance(cfg.get("text_config"), dict):
        tc.update(cfg["text_config"])

    for req in ("hidden_size", "num_hidden_layers", "num_attention_heads"):
        if req not in tc:
            raise ValueError(f"HF config missing required field '{req}'")
    hidden_size = int(tc["hidden_size"])
    n_layers = int(tc["num_hidden_layers"])
    n_heads = int(tc["num_attention_heads"])
    if hidden_size <= 0 or n_layers <= 0 or n_heads <= 0:
        raise ValueError("HF config hidden_size, num_hidden_layers, and num_attention_heads must be > 0")

    n_kv_heads = int(tc.get("num_key_value_heads") or n_heads)
    head_dim = int(tc.get("head_dim") or max(1, hidden_size // n_heads))
    vocab_size = int(tc.get("vocab_size") or 152_064)
    native_context = int(tc.get("max_position_embeddings") or 32_768)
    tie_emb = bool(tc.get("tie_word_embeddings", False))

    emb_params = vocab_size * hidden_size * (1 if tie_emb else 2)
    attn_per_layer = (
        hidden_size * (n_heads * head_dim)
        + (n_heads * head_dim) * hidden_size
        + 2 * hidden_size * (n_kv_heads * head_dim)
    )

    num_experts = int(
        tc.get("num_local_experts")
        or tc.get("num_experts")
        or tc.get("n_routed_experts")
        or 0
    )
    top_k = int(
        tc.get("num_experts_per_tok")
        or tc.get("num_selected_experts")
        or (1 if num_experts <= 1 else min(2, num_experts))
    )
    if num_experts > 1:
        if top_k <= 0 or top_k > num_experts:
            raise ValueError("HF MoE config num_experts_per_tok must be in [1, num_experts]")
        moe_inter = int(tc.get("moe_intermediate_size") or tc.get("intermediate_size") or (hidden_size * 2))
        shared_inter = int(tc.get("shared_expert_intermediate_size") or 0)
        ffn_stored = num_experts * (3 * hidden_size * moe_inter) + (3 * hidden_size * shared_inter)
        ffn_active = top_k * (3 * hidden_size * moe_inter) + (3 * hidden_size * shared_inter)
    else:
        inter = int(tc.get("intermediate_size") or (hidden_size * 4))
        ffn_stored = 3 * hidden_size * inter
        ffn_active = ffn_stored

    stored_params_b = round((emb_params + n_layers * (attn_per_layer + ffn_stored)) / 1e9, 2)
    active_params_b = round((emb_params + n_layers * (attn_per_layer + ffn_active)) / 1e9, 2)
    has_vision = isinstance(cfg.get("vision_config"), dict)
    archs = tc.get("architectures") or cfg.get("architectures") or ["CustomHFModel"]
    arch_name = str(archs[0]) if isinstance(archs, list) and archs else "CustomHFModel"

    return {
        "architecture": arch_name,
        "stored_params_b": max(0.05, stored_params_b),
        "active_params_b": max(0.05, min(stored_params_b, active_params_b)),
        "n_layers": n_layers,
        "n_kv_heads": n_kv_heads,
        "head_dim": head_dim,
        "native_context": native_context,
        "is_moe": num_experts > 1,
        "num_experts": num_experts,
        "num_experts_per_tok": top_k if num_experts > 1 else 1,
        "vision_overhead_gb": 1.2 if has_vision else 0.0,
    }


def _next_bucket_tokens(tokens: int) -> int:
    for bucket in (16_384, 32_768, 65_536, 131_072, 262_144):
        if tokens <= bucket:
            return bucket
    return 262_144


def scan_repo_workload(repo_dir: Path, scopes: list[str] | None = None) -> dict[str, Any]:
    """Scan a repository (or monorepo package scopes) to size local agent context windows & detect non-English locale inflation."""
    if not repo_dir.is_dir():
        raise FileNotFoundError(f"Repository directory not found: {repo_dir.name}")
    if _is_link_or_junction(str(repo_dir)):
        raise PathEscapeError(f"Repository root cannot be a symlink or junction: {repo_dir.name}")
    root = repo_dir.resolve()

    scan_roots: list[Path] = []
    normalized_scopes: list[str] = []
    if scopes:
        for raw_sc in scopes:
            norm = raw_sc.strip().strip("/").replace("\\", "/")
            if not norm:
                continue
            if ".." in Path(norm).parts:
                raise PathEscapeError(f"Scope path contains '..' traversal: {raw_sc}")
            cur_chk = repo_dir
            for part in Path(norm).parts:
                cur_chk = cur_chk / part
                if _is_link_or_junction(str(cur_chk)):
                    raise PathEscapeError(f"Scope path traverses link or junction: {raw_sc}")
            sc_resolved = cur_chk.resolve()
            if not sc_resolved.is_relative_to(root):
                raise PathEscapeError(f"Scope path escapes repository root: {raw_sc}")
            if not sc_resolved.exists():
                raise FileNotFoundError(f"Scope path not found: {norm}")
            scan_roots.append(sc_resolved)
            normalized_scopes.append(sc_resolved.relative_to(root).as_posix())
    if not scan_roots:
        scan_roots = [repo_dir]

    source_files = 0
    total_tokens = 0
    largest_file = ""
    largest_tokens = 0
    excluded_lockfiles = 0
    excluded_lockfile_tokens = 0
    excluded_changelogs = 0
    excluded_changelog_tokens = 0
    detected_locales: set[str] = set()
    visited_files: set[str] = set()

    de_re = re.compile(r"(?:^|/)(?:de|de[_-]de)(?:/|\.|$)|\.de\.po$", re.IGNORECASE)
    es_re = re.compile(r"(?:^|/)(?:es|es[_-]es)(?:/|\.|$)|\.es\.po$", re.IGNORECASE)

    def _process_single_file(fp: Path) -> None:
        nonlocal source_files, total_tokens, largest_file, largest_tokens
        nonlocal excluded_lockfiles, excluded_lockfile_tokens, excluded_changelogs, excluded_changelog_tokens
        if _is_link_or_junction(str(fp)):
            resolved = fp.resolve()
            if not resolved.is_relative_to(root):
                raise PathEscapeError(
                    f"File link escapes repository root: {fp.resolve().name}"
                )
            return
        rel = fp.resolve().relative_to(root).as_posix()
        if rel in visited_files:
            return
        visited_files.add(rel)
        if de_re.search(rel):
            detected_locales.add("de")
        if es_re.search(rel):
            detected_locales.add("es")

        fname = fp.name
        low_name = fname.lower()
        ext = fp.suffix.lower()
        if fname in LOCKFILE_NAMES or low_name.endswith(GENERATED_FILE_SUFFIXES):
            try:
                sz_lk = fp.stat().st_size
            except OSError:
                return
            if sz_lk <= 5_000_000:
                txt_lk = fp.read_text(encoding="utf-8", errors="ignore")
                excluded_lockfiles += 1
                excluded_lockfile_tokens += max(1, (len(txt_lk) + 3) // 4)
            return

        if ext not in SCAN_EXTENSIONS and fname not in ("SKILL.md", "AGENTS.md", "CLAUDE.md", "Makefile"):
            return
        try:
            sz = fp.stat().st_size
        except OSError:
            return
        if sz > 5_000_000:
            return
        text = fp.read_text(encoding="utf-8", errors="ignore")
        est_tok = max(1, (len(text) + 3) // 4)
        if fname.upper().startswith("CHANGELOG"):
            excluded_changelogs += 1
            excluded_changelog_tokens += est_tok
            return
        source_files += 1
        total_tokens += est_tok
        if est_tok > largest_tokens:
            largest_tokens = est_tok
            largest_file = rel

    for sr in scan_roots:
        if sr.is_file():
            _process_single_file(sr)
            continue
        for cur_dir, subdirs, files in os.walk(sr, followlinks=False):
            cur_path = Path(cur_dir)
            safe_subdirs: list[str] = []
            for d in subdirs:
                dp = cur_path / d
                if _is_link_or_junction(str(dp)):
                    resolved = dp.resolve()
                    if not resolved.is_relative_to(root):
                        raise PathEscapeError(
                            f"Directory link escapes repository root: {dp.relative_to(sr).as_posix()}"
                        )
                    continue
                if d not in SKIP_SCAN_DIRS:
                    safe_subdirs.append(d)
            subdirs[:] = sorted(safe_subdirs)

            for fname in sorted(files):
                _process_single_file(cur_path / fname)

    rec_ctx = 16_384 if total_tokens < 1_000_000 else 32_768
    full_stuffing_ctx = _next_bucket_tokens(max(16_384, largest_tokens + 8_192))
    return {
        "source_files": source_files,
        "total_repo_tokens": total_tokens,
        "largest_file": largest_file,
        "largest_file_tokens": largest_tokens,
        "excluded_lockfiles": excluded_lockfiles,
        "excluded_lockfile_tokens": excluded_lockfile_tokens,
        "excluded_changelogs": excluded_changelogs,
        "excluded_changelog_tokens": excluded_changelog_tokens,
        "scopes": normalized_scopes,
        "recommended_agent_context_tokens": rec_ctx,
        "full_file_stuffing_context_tokens": full_stuffing_ctx,
        "requires_slice_reading_on_24gb": largest_tokens > 16_384,
        "detected_high_inflation_locales": sorted(detected_locales),
    }


def estimate_weight_gb(
    stored_params_b: float,
    quant_bits: float,
    measured_4bit_gb: float | None = None,
) -> float:
    """Estimate resident weight memory in GB (decimal), including quantization metadata overhead."""
    if stored_params_b <= 0:
        raise ValueError("stored_params_b must be > 0")
    if quant_bits not in (2, 3, 4, 5, 6, 8, 16):
        raise ValueError("quant_bits must be one of {2, 3, 4, 5, 6, 8, 16}")

    if quant_bits == 4 and measured_4bit_gb is not None:
        return round(measured_4bit_gb, 2)

    raw_gb = stored_params_b * (quant_bits / 8.0)
    overhead = 1.02 if quant_bits >= 16 else 1.08
    return round(raw_gb * overhead, 2)


def estimate_kv_cache_gb(
    context_tokens: int,
    concurrency: int,
    n_layers: int = 64,
    n_kv_heads: int = 8,
    head_dim: int = 128,
    kv_bits: int = 16,
    kv_layer_ratio: float = 1.0,
) -> float:
    """Estimate KV-Cache memory in GiB for context_tokens * concurrency."""
    if context_tokens <= 0:
        raise ValueError("context_tokens must be > 0")
    if concurrency <= 0:
        raise ValueError("concurrency must be > 0")
    if kv_bits not in (4, 8, 16):
        raise ValueError("kv_bits must be one of {4, 8, 16}")
    if not (0.0 < kv_layer_ratio <= 1.0):
        raise ValueError("kv_layer_ratio must be in (0, 1]")

    bytes_per_elem = kv_bits / 8.0
    effective_layers = n_layers * kv_layer_ratio
    total_bytes = 2.0 * effective_layers * n_kv_heads * head_dim * bytes_per_elem * context_tokens * concurrency
    return round(total_bytes / (1024**3), 2)


def evaluate_license_and_tokenizer(
    license_id: str,
    deployment_mode: str = "internal",
    annual_maas_revenue_m: float = 0.0,
    product_mau_m: float = 0.0,
    region: str = "GLOBAL",
    language: str = "en",
    tokenizer_de_ratio: float = 1.24,
) -> list[ComplianceAlert]:
    """Evaluate checkpoint-specific license compliance & cross-tokenizer inflation warnings."""
    lic = license_id.strip().lower()
    mode = deployment_mode.strip().lower()
    reg = region.strip().upper()
    lang = language.strip().lower()
    if mode not in ("internal", "product", "maas"):
        raise ValueError("deployment_mode must be one of: internal, product, maas")
    if annual_maas_revenue_m < 0 or product_mau_m < 0:
        raise ValueError("Revenue and MAU must be non-negative")

    alerts: list[ComplianceAlert] = []

    if lic == "tencent-hy-1.0":
        if mode == "maas" and annual_maas_revenue_m > 50.0:
            alerts.append(
                ComplianceAlert(
                    code="LICENSE_COMMERCIAL_THRESHOLD_EXCEEDED",
                    severity="HIGH",
                    message=(
                        f"Tencent Hy License 1.0 requires a separate written license for MaaS revenue "
                        f"> $50M/yr (input: ${annual_maas_revenue_m}M). Hy4 final weights are NOT Apache 2.0."
                    ),
                )
            )
        elif mode == "product" and product_mau_m > 100.0:
            alerts.append(
                ComplianceAlert(
                    code="LICENSE_COMMERCIAL_THRESHOLD_EXCEEDED",
                    severity="HIGH",
                    message=(
                        f"Tencent Hy License 1.0 requires a separate written license for products "
                        f"> 100M MAU (input: {product_mau_m}M MAU). Purely internal use is exempt."
                    ),
                )
            )
        elif mode != "internal":
            alerts.append(
                ComplianceAlert(
                    code="LICENSE_CUSTOM_REVIEW_REQUIRED",
                    severity="MEDIUM",
                    message="Tencent Hy License 1.0 is not OSI Apache 2.0; track MaaS revenue ($50M) & MAU (100M) thresholds.",
                )
            )
    elif lic == "llama-4-community":
        if reg == "EU":
            alerts.append(
                ComplianceAlert(
                    code="LICENSE_EU_DEVELOPER_RESTRICTION",
                    severity="HIGH",
                    message=(
                        "Llama 4 multimodal use policy withholds developer rights for EU-domiciled "
                        "individuals/companies (distinct from Muse Glimmer-30B Apache 2.0)."
                    ),
                )
            )
        else:
            alerts.append(
                ComplianceAlert(
                    code="LICENSE_CUSTOM_REVIEW_REQUIRED",
                    severity="MEDIUM",
                    message="Llama 4 Community License has custom commercial/MAU clauses; review exact checkpoint terms.",
                )
            )
    elif lic in ("glm-5.3-license", "kimi-k3.1-pro-license", "qwen3.8-max-license"):
        alerts.append(
            ComplianceAlert(
                code="LICENSE_CUSTOM_REVIEW_REQUIRED",
                severity="MEDIUM",
                message=(
                    f"Checkpoint uses custom license '{lic}' (not MIT/Apache 2.0); "
                    "verify MaaS/large-product clauses before external deployment."
                ),
            )
        )
    elif lic not in ("apache-2.0", "mit"):
        alerts.append(
            ComplianceAlert(
                code="LICENSE_UNKNOWN_REVIEW_REQUIRED",
                severity="MEDIUM",
                message=f"Unrecognized license '{lic}'; verify exact checkpoint license file.",
            )
        )

    if lang in ("de", "es") and tokenizer_de_ratio >= 1.45:
        inflation_vs_muse = round(((tokenizer_de_ratio / 1.24) - 1.0) * 100.0, 1)
        alerts.append(
            ComplianceAlert(
                code="TOKENIZER_INFLATION_WARNING",
                severity="MEDIUM",
                message=(
                    f"Tokenizer ratio {tokenizer_de_ratio:.2f}x on '{lang}' text (~+{inflation_vs_muse}% vs Muse Glimmer-30B); "
                    "inflates both KV-Cache occupancy and per-task token cost."
                ),
            )
        )

    return alerts


def diagnose_capacity(
    vram_gb: float,
    stored_params_b: float,
    quant_bits: float = 4,
    context_tokens: int = 32_768,
    concurrency: int = 1,
    active_params_b: float | None = None,
    system_ram_gb: float = 0.0,
    unified_memory: bool = False,
    n_layers: int = 64,
    n_kv_heads: int = 8,
    head_dim: int = 128,
    kv_bits: int = 16,
    kv_layer_ratio: float = 1.0,
    vision_overhead_gb: float = 0.0,
    measured_4bit_gb: float | None = None,
    license_id: str = "apache-2.0",
    deployment_mode: str = "internal",
    annual_maas_revenue_m: float = 0.0,
    product_mau_m: float = 0.0,
    region: str = "GLOBAL",
    language: str = "en",
    tokenizer_de_ratio: float = 1.24,
) -> dict[str, Any]:
    """Run full VRAM + KV-Cache + Offload + License capacity diagnosis."""
    if vram_gb <= 0:
        raise ValueError("vram_gb must be > 0")
    if system_ram_gb < 0:
        raise ValueError("system_ram_gb must be >= 0")

    active_b = stored_params_b if active_params_b is None else active_params_b
    if active_b <= 0 or active_b > stored_params_b:
        raise ValueError("active_params_b must be > 0 and <= stored_params_b")

    weight_gb = estimate_weight_gb(stored_params_b, quant_bits, measured_4bit_gb=measured_4bit_gb)
    kv_cache_gb = estimate_kv_cache_gb(
        context_tokens=context_tokens,
        concurrency=concurrency,
        n_layers=n_layers,
        n_kv_heads=n_kv_heads,
        head_dim=head_dim,
        kv_bits=kv_bits,
        kv_layer_ratio=kv_layer_ratio,
    )
    runtime_buffer_gb = 1.5
    total_required_gb = round(weight_gb + kv_cache_gb + vision_overhead_gb + runtime_buffer_gb, 2)

    os_reserved_gb = round(min(8.0, max(4.0, vram_gb * 0.20)), 2) if unified_memory else 0.5
    usable_vram_gb = round(max(0.0, vram_gb - os_reserved_gb), 2)
    usable_offload_ram_gb = 0.0 if unified_memory else round(max(0.0, system_ram_gb * 0.75), 2)
    total_available_with_offload_gb = round(usable_vram_gb + usable_offload_ram_gb, 2)

    alerts = evaluate_license_and_tokenizer(
        license_id=license_id,
        deployment_mode=deployment_mode,
        annual_maas_revenue_m=annual_maas_revenue_m,
        product_mau_m=product_mau_m,
        region=region,
        language=language,
        tokenizer_de_ratio=tokenizer_de_ratio,
    )

    if stored_params_b / active_b >= 2.0:
        alerts.append(
            ComplianceAlert(
                code="ACTIVE_VS_STORED_WEIGHT_GAP",
                severity="MEDIUM",
                message=(
                    f"Model activates {active_b}B/token but stores {stored_params_b}B total weights "
                    f"({stored_params_b / active_b:.1f}x gap); size memory for ALL stored weights, not active params."
                ),
            )
        )

    if total_required_gb <= usable_vram_gb:
        verdict = "FIT_FULL_GPU"
        headroom_gb = round(usable_vram_gb - total_required_gb, 2)
    elif (not unified_memory) and total_required_gb <= total_available_with_offload_gb and usable_vram_gb >= min(4.0, weight_gb * 0.2):
        verdict = "NEEDS_CPU_OFFLOAD"
        headroom_gb = round(total_available_with_offload_gb - total_required_gb, 2)
    else:
        verdict = "CERTAIN_OOM"
        headroom_gb = round(total_available_with_offload_gb - total_required_gb, 2)

    high_alerts = sum(1 for a in alerts if a.severity == "HIGH")
    return {
        "verdict": verdict,
        "usable_vram_gb": usable_vram_gb,
        "os_reserved_gb": os_reserved_gb,
        "usable_offload_ram_gb": usable_offload_ram_gb,
        "breakdown_gb": {
            "weights_gb": weight_gb,
            "kv_cache_gb": kv_cache_gb,
            "vision_overhead_gb": round(vision_overhead_gb, 2),
            "runtime_buffer_gb": runtime_buffer_gb,
            "total_required_gb": total_required_gb,
        },
        "headroom_gb": headroom_gb,
        "high_alerts": high_alerts,
        "alert_codes": sorted({a.code for a in alerts}),
        "alerts": [asdict(a) for a in alerts],
    }


def diagnose_preset(
    preset_key: str,
    vram_gb: float,
    quant_bits: float = 4,
    context_tokens: int = 32_768,
    concurrency: int = 1,
    system_ram_gb: float = 0.0,
    unified_memory: bool = False,
    kv_bits: int = 16,
    deployment_mode: str = "internal",
    annual_maas_revenue_m: float = 0.0,
    product_mau_m: float = 0.0,
    region: str = "GLOBAL",
    language: str = "en",
) -> dict[str, Any]:
    if preset_key not in MODEL_PRESETS:
        raise ValueError(f"Unknown preset '{preset_key}'. Available: {sorted(MODEL_PRESETS)}")
    p = MODEL_PRESETS[preset_key]
    res = diagnose_capacity(
        vram_gb=vram_gb,
        stored_params_b=p.stored_params_b,
        active_params_b=p.active_params_b,
        quant_bits=quant_bits,
        context_tokens=context_tokens,
        concurrency=concurrency,
        system_ram_gb=system_ram_gb,
        unified_memory=unified_memory,
        n_layers=p.n_layers,
        n_kv_heads=p.n_kv_heads,
        head_dim=p.head_dim,
        kv_bits=kv_bits,
        kv_layer_ratio=p.kv_layer_ratio,
        vision_overhead_gb=p.vision_overhead_gb,
        measured_4bit_gb=p.measured_4bit_gb,
        license_id=p.license_id,
        deployment_mode=deployment_mode,
        annual_maas_revenue_m=annual_maas_revenue_m,
        product_mau_m=product_mau_m,
        region=region,
        language=language,
        tokenizer_de_ratio=p.tokenizer_de_ratio,
    )
    res["preset"] = p.key
    res["label"] = p.label
    res["license_id"] = p.license_id
    return res


def build_hardware_matrix() -> dict[str, Any]:
    """Compute representative 2026-12 hardware-tier diagnosis matrix & tokenizer inflation table."""
    scenarios = [
        ("16GB_GPU_gpt_oss_20b_16k", "gpt-oss-20b", 16.0, 4, 16_384, 1, 32.0, False),
        ("24GB_GPU_qwen38_27b_32k", "qwen3.8-27b", 24.0, 4, 32_768, 1, 64.0, False),
        ("24GB_GPU_qwen38_27b_262k", "qwen3.8-27b", 24.0, 4, 262_144, 1, 64.0, False),
        ("24GB_GPU_muse_30b_32k", "muse-glimmer-30b", 24.0, 4, 32_768, 1, 64.0, False),
        ("24GB_GPU_qwen4_35b_a3b_32k", "qwen4-35b-a3b", 24.0, 4, 32_768, 1, 64.0, False),
        ("32GB_Unified_qwen38_27b_32k", "qwen3.8-27b", 32.0, 4, 32_768, 1, 0.0, True),
        ("64GB_Unified_qwen4_35b_a3b_64k", "qwen4-35b-a3b", 64.0, 4, 65_536, 1, 0.0, True),
        ("80GB_GPU_qwen4_35b_a3b_262k", "qwen4-35b-a3b", 80.0, 4, 262_144, 1, 128.0, False),
        ("8x80GB_Cluster_glm53_128k_c4", "glm-5.3", 640.0, 4, 131_072, 4, 512.0, False),
        ("8x80GB_Cluster_hy4_128k_c4", "hy4-final", 640.0, 4, 131_072, 4, 512.0, False),
    ]
    rows = []
    for name, preset, vram, qbits, ctx, conc, ram, unified in scenarios:
        r = diagnose_preset(
            preset_key=preset,
            vram_gb=vram,
            quant_bits=qbits,
            context_tokens=ctx,
            concurrency=conc,
            system_ram_gb=ram,
            unified_memory=unified,
        )
        r["scenario"] = name
        r["context_tokens"] = ctx
        r["concurrency"] = conc
        rows.append(r)

    muse_de = WAVECT_TOKENIZER_BENCHMARK[0]["de"]
    kimi_de = WAVECT_TOKENIZER_BENCHMARK[-1]["de"]
    max_inflation_pct = round(((kimi_de - muse_de) / muse_de) * 100.0, 2)

    return {
        "note": (
            "Offline VRAM/KV-Cache/License capacity model grounded in 2026-11/12 primary sources "
            "(Wavect 2026-12-05, BenchLM 2026-12-11, Hugging Face model cards). "
            "Local quantized throughput (tok/s) and coding task quality are UNVERIFIED."
        ),
        "scenarios": rows,
        "tokenizer_benchmark_wavect_2026_12_05": {
            "max_german_inflation_pct_kimi_vs_muse": max_inflation_pct,
            "rows": WAVECT_TOKENIZER_BENCHMARK,
        },
    }


def run_selftests() -> dict[str, Any]:
    """Run 28 deterministic unit, boundary, HF/serving config, repo-scan, and license self-tests."""
    cases: list[dict[str, Any]] = []

    def check(name: str, cond: bool, detail: str = "") -> None:
        cases.append({"name": name, "passed": bool(cond), "detail": detail})

    # 1. Qwen4-35B-A3B (56.8B stored / 3B active) cannot fit full GPU on 24GB and flags active/stored gap
    r1 = diagnose_preset("qwen4-35b-a3b", vram_gb=24.0, quant_bits=4, context_tokens=32_768, system_ram_gb=64.0)
    check(
        "01_qwen4_35b_a3b_24gb_not_full_gpu_and_flags_gap",
        r1["verdict"] == "NEEDS_CPU_OFFLOAD"
        and "ACTIVE_VS_STORED_WEIGHT_GAP" in r1["alert_codes"]
        and r1["breakdown_gb"]["weights_gb"] == 46.9,
        f"verdict={r1['verdict']} weights={r1['breakdown_gb']['weights_gb']}",
    )

    # 2. Qwen4-35B-A3B NVFP4 (46.9GB) fits on single 80GB GPU at 262K context
    r2 = diagnose_preset("qwen4-35b-a3b", vram_gb=80.0, quant_bits=4, context_tokens=262_144)
    check(
        "02_qwen4_35b_a3b_80gb_nvfp4_262k_fits",
        r2["verdict"] == "FIT_FULL_GPU" and r2["headroom_gb"] > 0,
        f"verdict={r2['verdict']} total={r2['breakdown_gb']['total_required_gb']}GB",
    )

    # 3. Qwen3.8-27B Q4 on 24GB: fits 16K, overflows 262K full context due to KV-Cache cliff
    r3_short = diagnose_preset("qwen3.8-27b", vram_gb=24.0, quant_bits=4, context_tokens=16_384, system_ram_gb=0.0)
    r3_long = diagnose_preset("qwen3.8-27b", vram_gb=24.0, quant_bits=4, context_tokens=262_144, system_ram_gb=0.0)
    check(
        "03_qwen38_27b_24gb_16k_fits_262k_oom",
        r3_short["verdict"] == "FIT_FULL_GPU" and r3_long["verdict"] == "CERTAIN_OOM",
        f"16k={r3_short['verdict']}, 262k={r3_long['verdict']}",
    )

    # 4. GPT-OSS 20B MXFP4 fits 16GB at 8K, overflows at concurrency=8 & 64K
    r4_ok = diagnose_preset("gpt-oss-20b", vram_gb=16.0, quant_bits=4, context_tokens=8_192, concurrency=1)
    r4_hi = diagnose_preset("gpt-oss-20b", vram_gb=16.0, quant_bits=4, context_tokens=65_536, concurrency=8)
    check(
        "04_gpt_oss_20b_16gb_short_fits_high_conc_oom",
        r4_ok["verdict"] == "FIT_FULL_GPU" and r4_hi["verdict"] == "CERTAIN_OOM",
        f"ok={r4_ok['verdict']}, hi={r4_hi['verdict']}",
    )

    # 5. Unified memory (Apple Silicon 32GB) reserves OS headroom (6.4GB -> 25.6GB usable)
    r5 = diagnose_preset("muse-glimmer-30b", vram_gb=32.0, quant_bits=4, context_tokens=65_536, unified_memory=True)
    check(
        "05_unified_memory_reserves_os_headroom",
        r5["os_reserved_gb"] == 6.4 and r5["usable_vram_gb"] == 25.6 and r5["verdict"] == "CERTAIN_OOM",
        f"usable={r5['usable_vram_gb']}GB req={r5['breakdown_gb']['total_required_gb']}GB",
    )

    # 6. Cluster model GLM-5.3 (753B) on 24GB GPU + 32GB RAM -> CERTAIN_OOM
    r6 = diagnose_preset("glm-5.3", vram_gb=24.0, quant_bits=4, context_tokens=8_192, system_ram_gb=32.0)
    check(
        "06_cluster_753b_certain_oom_on_workstation",
        r6["verdict"] == "CERTAIN_OOM" and "LICENSE_CUSTOM_REVIEW_REQUIRED" in r6["alert_codes"],
        f"verdict={r6['verdict']}",
    )

    # 7. Tencent Hy License 1.0: internal exempt, MaaS >$50M or product >100M MAU blocked
    r7_int = diagnose_preset("hy4-final", vram_gb=640.0, deployment_mode="internal", annual_maas_revenue_m=80.0)
    r7_maas = diagnose_preset("hy4-final", vram_gb=640.0, deployment_mode="maas", annual_maas_revenue_m=60.0)
    r7_mau = diagnose_preset("hy4-final", vram_gb=640.0, deployment_mode="product", product_mau_m=120.0)
    check(
        "07_hy4_license_internal_exempt_vs_commercial_cliffs",
        r7_int["high_alerts"] == 0
        and "LICENSE_COMMERCIAL_THRESHOLD_EXCEEDED" in r7_maas["alert_codes"]
        and "LICENSE_COMMERCIAL_THRESHOLD_EXCEEDED" in r7_mau["alert_codes"],
        f"int={r7_int['high_alerts']}, maas={r7_maas['alert_codes']}, mau={r7_mau['alert_codes']}",
    )

    # 8. Apache 2.0 & MIT checkpoints have 0 license alerts even at high MaaS scale
    r8_ap = diagnose_preset("muse-glimmer-30b", vram_gb=48.0, deployment_mode="maas", annual_maas_revenue_m=200.0, region="EU")
    r8_mit = diagnose_preset("deepseek-v4.1-flash", vram_gb=640.0, deployment_mode="maas", annual_maas_revenue_m=200.0, region="EU")
    check(
        "08_apache2_and_mit_clean_at_high_commercial_scale",
        r8_ap["high_alerts"] == 0 and r8_mit["high_alerts"] == 0 and "LICENSE_EU_DEVELOPER_RESTRICTION" not in r8_ap["alert_codes"],
        f"muse={r8_ap['alert_codes']}, deepseek={r8_mit['alert_codes']}",
    )

    # 9. Llama 4 in EU triggers EU developer restriction while Muse Glimmer-30B does not
    r9 = diagnose_preset("llama-4-scout", vram_gb=80.0, region="EU", deployment_mode="product")
    check(
        "09_llama4_eu_developer_restriction_caught",
        "LICENSE_EU_DEVELOPER_RESTRICTION" in r9["alert_codes"] and r9["high_alerts"] == 1,
        f"codes={r9['alert_codes']}",
    )

    # 10. Cross-tokenizer German inflation: Kimi 235 vs Muse 164 = +43.29% and triggers warning
    muse_de = WAVECT_TOKENIZER_BENCHMARK[0]["de"]
    kimi_de = WAVECT_TOKENIZER_BENCHMARK[-1]["de"]
    infl = round(((kimi_de - muse_de) / muse_de) * 100.0, 2)
    r10 = diagnose_preset("kimi-k3.1-pro", vram_gb=2000.0, language="de")
    check(
        "10_tokenizer_german_43pct_inflation_and_alert",
        infl == 43.29 and "TOKENIZER_INFLATION_WARNING" in r10["alert_codes"],
        f"inflation={infl}%, codes={r10['alert_codes']}",
    )

    # 11. Concurrency scales KV-Cache linearly (8x concurrency -> 8x KV)
    kv1 = estimate_kv_cache_gb(32_768, concurrency=1, n_layers=64, n_kv_heads=8, head_dim=128, kv_bits=16)
    kv8 = estimate_kv_cache_gb(32_768, concurrency=8, n_layers=64, n_kv_heads=8, head_dim=128, kv_bits=16)
    check(
        "11_concurrency_linear_kv_cache_scaling",
        kv1 == 8.0 and kv8 == 64.0,
        f"kv1={kv1}GB, kv8={kv8}GB",
    )

    # 12. Invalid / missing parameters raise ValueError cleanly
    err_ok = True
    bad_calls = [
        lambda: diagnose_capacity(vram_gb=0, stored_params_b=27.0),
        lambda: diagnose_capacity(vram_gb=24, stored_params_b=27.0, quant_bits=7),
        lambda: diagnose_capacity(vram_gb=24, stored_params_b=27.0, context_tokens=0),
        lambda: diagnose_preset("nonexistent-model-xyz", vram_gb=24.0),
    ]
    for fn in bad_calls:
        try:
            fn()
            err_ok = False
        except ValueError:
            pass
    check("12_invalid_inputs_rejected_cleanly", err_ok, "4/4 invalid calls raised ValueError")

    with tempfile.TemporaryDirectory(prefix="vram_selftest_") as tmp_str:
        tmp = Path(tmp_str)

        # 13. Dense HuggingFace config.json derivation (UTF-8 BOM)
        hf_d = tmp / "dense_config.json"
        hf_d.write_text(
            json.dumps(
                {
                    "architectures": ["Qwen2ForCausalLM"],
                    "hidden_size": 5120,
                    "intermediate_size": 13824,
                    "num_hidden_layers": 48,
                    "num_attention_heads": 40,
                    "num_key_value_heads": 8,
                    "vocab_size": 152064,
                    "max_position_embeddings": 131072,
                }
            ),
            encoding="utf-8-sig",
        )
        p_d = parse_hf_config(hf_d)
        check(
            "13_hf_dense_config_derivation",
            (not p_d["is_moe"])
            and 13.0 <= p_d["stored_params_b"] <= 16.0
            and p_d["stored_params_b"] == p_d["active_params_b"],
            f"stored={p_d['stored_params_b']}B",
        )

        # 14. Sparse MoE HuggingFace config.json derivation & active/stored gap
        hf_m = tmp / "moe_config.json"
        hf_m.write_text(
            json.dumps(
                {
                    "architectures": ["Qwen3MoeForCausalLM"],
                    "hidden_size": 2048,
                    "moe_intermediate_size": 1024,
                    "num_hidden_layers": 48,
                    "num_attention_heads": 16,
                    "num_key_value_heads": 4,
                    "num_experts": 128,
                    "num_experts_per_tok": 8,
                    "vocab_size": 151936,
                }
            ),
            encoding="utf-8-sig",
        )
        p_m = parse_hf_config(hf_m)
        check(
            "14_hf_moe_config_stored_vs_active_derivation",
            p_m["is_moe"] and p_m["stored_params_b"] / p_m["active_params_b"] >= 5.0,
            f"stored={p_m['stored_params_b']}B active={p_m['active_params_b']}B",
        )

        # 15. Multimodal nested text_config + vision_config support
        hf_vl = tmp / "vl_config.json"
        hf_vl.write_text(
            json.dumps(
                {
                    "vision_config": {"hidden_size": 1152},
                    "text_config": {
                        "hidden_size": 4096,
                        "intermediate_size": 11008,
                        "num_hidden_layers": 32,
                        "num_attention_heads": 32,
                        "num_key_value_heads": 8,
                    },
                }
            ),
            encoding="utf-8",
        )
        p_vl = parse_hf_config(hf_vl)
        check(
            "15_hf_multimodal_text_and_vision_config",
            p_vl["vision_overhead_gb"] == 1.2 and p_vl["n_layers"] == 32,
            f"vision={p_vl['vision_overhead_gb']}GB",
        )

        # 16. JSONC serving config with comments & trailing commas
        srv_jsonc = tmp / "serving.json"
        srv_jsonc.write_text(
            "// vLLM config\n{\n  \"preset\": \"qwen3.8-27b\",\n  \"vram_gb\": 24,\n  \"max_model_len\": 262144,\n}\n",
            encoding="utf-8-sig",
        )
        cfg_jc = load_structured_config(srv_jsonc)
        check(
            "16_jsonc_comments_and_trailing_commas_parsed",
            cfg_jc["preset"] == "qwen3.8-27b" and cfg_jc["max_model_len"] == 262144,
            str(cfg_jc),
        )

        # 17. TOML serving config parsed cleanly
        srv_toml = tmp / "serving.toml"
        srv_toml.write_text('preset = "gpt-oss-20b"\nvram_gb = 24\nconcurrency = 2\n', encoding="utf-8-sig")
        cfg_tm = load_structured_config(srv_toml)
        check("17_toml_serving_config_parsed", cfg_tm["preset"] == "gpt-oss-20b" and cfg_tm["concurrency"] == 2, str(cfg_tm))

        # 18. Repository scanner counts files, largest file tokens, and German locale
        sample_repo = tmp / "sample_repo"
        (sample_repo / "src").mkdir(parents=True, exist_ok=True)
        (sample_repo / "docs" / "_locale" / "de_DE").mkdir(parents=True, exist_ok=True)
        (sample_repo / "src" / "main.py").write_text("x = 1\n" * 2000, encoding="utf-8")
        (sample_repo / "docs" / "_locale" / "de_DE" / "app.po").write_text('msgid "hi"\nmsgstr "hallo"\n', encoding="utf-8")
        scan_res = scan_repo_workload(sample_repo)
        check(
            "18_scan_repo_tokens_and_locale_detection",
            scan_res["source_files"] == 2
            and scan_res["largest_file"] == "src/main.py"
            and "de" in scan_res["detected_high_inflation_locales"],
            str(scan_res),
        )

        # 19. Repository scanner blocks out-of-root link / NTFS junction with PathEscapeError
        ext_d = tmp / "outside_dir"
        ext_d.mkdir(parents=True, exist_ok=True)
        esc_l = sample_repo / "escaped_link"
        created = False
        if os.name == "nt":
            jr = subprocess.run(["cmd", "/c", "mklink", "/J", str(esc_l), str(ext_d)], capture_output=True)
            created = jr.returncode == 0 and esc_l.exists()
        else:
            try:
                os.symlink(str(ext_d), str(esc_l), target_is_directory=True)
                created = True
            except OSError:
                created = False
        caught_19 = False
        if created:
            try:
                scan_repo_workload(sample_repo)
            except PathEscapeError:
                caught_19 = True
            if os.name == "nt":
                subprocess.run(["cmd", "/c", "rmdir", str(esc_l)], capture_output=True)
            else:
                esc_l.unlink(missing_ok=True)
        check("19_scan_repo_out_of_root_link_blocked", (not created) or caught_19, f"created={created}, caught={caught_19}")

        # 20. KV-Cache 8-bit quantization halves KV footprint vs 16-bit
        kv16 = estimate_kv_cache_gb(32_768, 1, n_layers=64, n_kv_heads=8, head_dim=128, kv_bits=16)
        kv8_q = estimate_kv_cache_gb(32_768, 1, n_layers=64, n_kv_heads=8, head_dim=128, kv_bits=8)
        check("20_kv_cache_fp8_halves_footprint", kv16 == 8.0 and kv8_q == 4.0, f"fp16={kv16}, fp8={kv8_q}")

        # 21. KV-Cache 4-bit quantization quarters KV footprint vs 16-bit
        kv4_q = estimate_kv_cache_gb(32_768, 1, n_layers=64, n_kv_heads=8, head_dim=128, kv_bits=4)
        check("21_kv_cache_int4_quarters_footprint", kv4_q == 2.0, f"int4={kv4_q}")

        # 22. Hybrid linear/sparse attention kv_layer_ratio reduces KV footprint proportionally
        kv_hyb = estimate_kv_cache_gb(32_768, 1, n_layers=64, n_kv_heads=8, head_dim=128, kv_bits=16, kv_layer_ratio=0.25)
        check("22_hybrid_kv_layer_ratio_scaling", kv_hyb == 2.0, f"hybrid={kv_hyb}")

        # 23. Spanish ('es') workload triggers tokenizer inflation warning on high-ratio checkpoints
        r23 = diagnose_preset("deepseek-v4.1-flash", vram_gb=640.0, language="es")
        check("23_spanish_tokenizer_inflation_alert", "TOKENIZER_INFLATION_WARNING" in r23["alert_codes"], str(r23["alert_codes"]))

        # 24. Unrecognized custom license triggers LICENSE_UNKNOWN_REVIEW_REQUIRED (MEDIUM, non-fatal)
        r24 = diagnose_capacity(vram_gb=24.0, stored_params_b=7.0, license_id="proprietary-beta-1.0")
        check(
            "24_unknown_license_medium_review_alert",
            "LICENSE_UNKNOWN_REVIEW_REQUIRED" in r24["alert_codes"] and r24["high_alerts"] == 0,
            str(r24["alert_codes"]),
        )

        # 25. Malformed HF config missing required fields raises ValueError cleanly
        bad_hf = tmp / "bad_hf.json"
        bad_hf.write_text('{"hidden_size": 4096}\n', encoding="utf-8")
        caught_25 = False
        try:
            parse_hf_config(bad_hf)
        except ValueError:
            caught_25 = True
        check("25_malformed_hf_config_rejected", caught_25, f"caught={caught_25}")

        # 26. CLI --serving-config OOM returns 1 and --warn-only returns 0 (quiet stdout for --json hygiene)
        import contextlib
        import io
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            rc_oom = main(["--serving-config", str(srv_jsonc), "--json-out", str(tmp / "oom.json")])
            rc_warn = main(["--serving-config", str(srv_jsonc), "--warn-only", "--json-out", str(tmp / "warn.json")])
        check("26_cli_serving_config_oom_and_warn_only", rc_oom == 1 and rc_warn == 0, f"oom={rc_oom}, warn={rc_warn}")

        # 27. CLI --scan-repo with German locale auto-propagates inflation alert on high-ratio preset
        out_27 = tmp / "scan27.json"
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            rc_27 = main(
                [
                    "--scan-repo",
                    str(sample_repo),
                    "--preset",
                    "deepseek-v4.1-flash",
                    "--vram-gb",
                    "640",
                    "--json-out",
                    str(out_27),
                ]
            )
        j27 = json.loads(out_27.read_text(encoding="utf-8"))
        check(
            "27_cli_scan_repo_locale_propagates_to_check",
            rc_27 == 0 and "TOKENIZER_INFLATION_WARNING" in j27["check"]["alert_codes"],
            str(j27["check"]["alert_codes"]),
        )

        # 28. Hardware matrix maintains exact 10 reference scenarios
        hm = build_hardware_matrix()
        check("28_hardware_matrix_10_scenarios_invariant", len(hm["scenarios"]) == 10, f"n={len(hm['scenarios'])}")

        # 29. pnpm-lock.yaml / package-lock.json / *.min.js excluded from largest_file & stuffing context
        lk_repo = tmp / "lock_repo"
        (lk_repo / "packages" / "core").mkdir(parents=True)
        (lk_repo / "packages" / "other").mkdir(parents=True)
        (lk_repo / "pnpm-lock.yaml").write_text("packages:\n" + ("  pkg: 1.0.0\n" * 40000), encoding="utf-8")
        (lk_repo / "bundle.min.js").write_text("var a=1;" * 20000, encoding="utf-8")
        (lk_repo / "CHANGELOG.md").write_text("# Changelog\n" + ("- entry\n" * 20000), encoding="utf-8")
        (lk_repo / "packages" / "core" / "index.ts").write_text("export const x = 1;\n" * 50, encoding="utf-8")
        (lk_repo / "packages" / "other" / "big.ts").write_text("export const y = 2;\n" * 100, encoding="utf-8")
        sc29 = scan_repo_workload(lk_repo)
        check(
            "29_lockfiles_and_minified_excluded_from_stuffing",
            sc29["largest_file"] == "packages/other/big.ts"
            and sc29["excluded_lockfiles"] == 2
            and sc29["excluded_lockfile_tokens"] > 50000
            and sc29["full_file_stuffing_context_tokens"] == 16384,
            f"largest={sc29['largest_file']}, excl_lk={sc29['excluded_lockfile_tokens']}",
        )

        # 30. Historical CHANGELOG.md excluded from largest active source file
        check(
            "30_changelog_excluded_from_largest_source",
            sc29["excluded_changelogs"] == 1 and sc29["excluded_changelog_tokens"] > 20000,
            f"excl_chg={sc29['excluded_changelog_tokens']}",
        )

        # 31. Monorepo --scope isolates package workload and blocks ../ path escape with rc=2
        sc31 = scan_repo_workload(lk_repo, scopes=["packages/core"])
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            rc31_esc = main(["--scan-repo", str(lk_repo), "--scope", "../outside", "--json"])
        check(
            "31_monorepo_scope_and_escape_rc2",
            sc31["source_files"] == 1 and sc31["largest_file"] == "packages/core/index.ts" and rc31_esc == 2,
            f"files={sc31['source_files']}, esc_rc={rc31_esc}",
        )

        # 32. Missing --scope path returns clean SCAN_ERROR rc=1
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            rc32_miss = main(["--scan-repo", str(lk_repo), "--scope", "packages/no_such_pkg", "--json"])
        check("32_missing_scope_returns_rc1", rc32_miss == 1, f"rc={rc32_miss}")

    passed = sum(1 for c in cases if c["passed"])
    return {
        "total": len(cases),
        "passed": passed,
        "failed": len(cases) - passed,
        "all_passed": passed == len(cases),
        "cases": cases,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Offline VRAM, KV-Cache, License & Tokenizer capacity auditor for 2026-12 open-weight coding models."
    )
    parser.add_argument("--selftest", action="store_true", help="Run 32 deterministic self-tests.")
    parser.add_argument("--run-matrix", action="store_true", help="Generate 10-scenario hardware & tokenizer matrix.")
    parser.add_argument("--check", action="store_true", help="Diagnose a single custom, HF, or preset configuration.")
    parser.add_argument("--hf-config", type=Path, help="Path to a HuggingFace config.json file.")
    parser.add_argument("--serving-config", type=Path, help="Path to a local serving JSON/JSONC/TOML configuration.")
    parser.add_argument("--scan-repo", type=Path, help="Scan a repository to estimate context tokens & locale inflation.")
    parser.add_argument("--scope", action="append", default=[], help="Optional relative subpackage path inside --scan-repo (repeatable).")
    parser.add_argument("--preset", type=str, help=f"Model preset: {', '.join(sorted(MODEL_PRESETS))}")
    parser.add_argument("--vram-gb", type=float, default=24.0, help="GPU VRAM or unified memory in GB.")
    parser.add_argument("--ram-gb", type=float, default=0.0, help="Host system RAM available for CPU offload in GB.")
    parser.add_argument("--unified-memory", action="store_true", help="Treat --vram-gb as shared Apple Silicon unified memory.")
    parser.add_argument("--stored-params-b", type=float, help="Total stored parameters in billions (for custom check).")
    parser.add_argument("--active-params-b", type=float, help="Active parameters per token in billions.")
    parser.add_argument("--quant-bits", type=float, default=4, help="Weight quantization bits (2,3,4,5,6,8,16).")
    parser.add_argument("--kv-bits", type=int, default=16, help="KV-Cache precision bits (4,8,16).")
    parser.add_argument("--context", type=int, default=None, help="Target context window in tokens.")
    parser.add_argument("--concurrency", type=int, default=1, help="Simultaneous active request slots.")
    parser.add_argument("--license", type=str, default="apache-2.0", help="Checkpoint license identifier.")
    parser.add_argument("--deployment", type=str, default="internal", help="internal | product | maas")
    parser.add_argument("--maas-revenue-m", type=float, default=0.0, help="Annual MaaS revenue in USD millions.")
    parser.add_argument("--mau-m", type=float, default=0.0, help="Product monthly active users in millions.")
    parser.add_argument("--region", type=str, default="GLOBAL", help="Deployment region (GLOBAL | EU).")
    parser.add_argument("--language", type=str, default=None, help="Primary prompt language (en | zh | de | es).")
    parser.add_argument("--warn-only", action="store_true", help="Exit 0 even on CERTAIN_OOM or HIGH license alerts.")
    parser.add_argument("--json", action="store_true", help="Print structured JSON output to stdout.")
    parser.add_argument("--json-out", type=Path, help="Optional path to write JSON report.")
    args = parser.parse_args(argv)

    has_action = bool(
        args.selftest
        or args.run_matrix
        or args.check
        or args.hf_config
        or args.serving_config
        or args.scan_repo
    )
    if not has_action:
        parser.print_usage(sys.stderr)
        print("Error: specify at least one of --selftest, --run-matrix, --check, --hf-config, --serving-config, or --scan-repo.", file=sys.stderr)
        return 2

    output: dict[str, Any] = {}
    exit_code = 0

    def fail_cli(code: str, msg: str, rc: int = 1) -> int:
        err_payload = {"error_code": code, "error": msg}
        if args.json_out:
            args.json_out.parent.mkdir(parents=True, exist_ok=True)
            args.json_out.write_text(json.dumps(err_payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        if args.json:
            print(json.dumps(err_payload, ensure_ascii=False, indent=2))
        else:
            print(f"Error [{code}]: {msg}", file=sys.stderr)
        return rc

    if args.selftest:
        st = run_selftests()
        output["selftest"] = st
        if not st["all_passed"]:
            exit_code = 1

    if args.run_matrix:
        output["hardware_matrix"] = build_hardware_matrix()

    repo_scan: dict[str, Any] | None = None
    if args.scan_repo is not None:
        try:
            repo_scan = scan_repo_workload(args.scan_repo, scopes=list(args.scope or []))
            output["repo_scan"] = repo_scan
        except PathEscapeError as exc:
            return fail_cli("PATH_ESCAPE", str(exc), 2)
        except (FileNotFoundError, ValueError, OSError) as exc:
            return fail_cli("SCAN_ERROR", str(exc), 1)

    should_check = bool(
        args.check
        or args.hf_config is not None
        or args.serving_config is not None
        or args.preset is not None
        or args.stored_params_b is not None
    )

    if should_check:
        try:
            srv_cfg: dict[str, Any] = {}
            if args.serving_config is not None:
                srv_cfg = load_structured_config(args.serving_config)

            preset = srv_cfg.get("preset") or srv_cfg.get("model_preset") or args.preset
            vram_gb = float(srv_cfg.get("vram_gb", args.vram_gb))
            ram_gb = float(srv_cfg.get("ram_gb", srv_cfg.get("system_ram_gb", args.ram_gb)))
            unified_mem = bool(srv_cfg.get("unified_memory", args.unified_memory))
            quant_bits = float(srv_cfg.get("quant_bits", args.quant_bits))
            kv_bits = int(srv_cfg.get("kv_bits", args.kv_bits))
            concurrency = int(srv_cfg.get("concurrency") or srv_cfg.get("max_num_seqs") or srv_cfg.get("parallel") or args.concurrency)

            if args.context is not None:
                context_tokens = int(args.context)
            elif any(k in srv_cfg for k in ("context_tokens", "max_model_len", "ctx_size")):
                context_tokens = int(srv_cfg.get("context_tokens") or srv_cfg.get("max_model_len") or srv_cfg.get("ctx_size"))
            elif repo_scan is not None:
                context_tokens = int(repo_scan["recommended_agent_context_tokens"])
            else:
                context_tokens = 32_768

            deployment = str(srv_cfg.get("deployment") or srv_cfg.get("deployment_mode") or args.deployment)
            maas_rev = float(srv_cfg.get("maas_revenue_m", srv_cfg.get("annual_maas_revenue_m", args.maas_revenue_m)))
            mau_m = float(srv_cfg.get("mau_m", srv_cfg.get("product_mau_m", args.mau_m)))
            region = str(srv_cfg.get("region", args.region))
            license_id = str(srv_cfg.get("license") or srv_cfg.get("license_id") or args.license)

            if args.language is not None:
                lang = args.language
            elif "language" in srv_cfg:
                lang = str(srv_cfg["language"])
            elif repo_scan and repo_scan.get("detected_high_inflation_locales"):
                lang = str(repo_scan["detected_high_inflation_locales"][0])
            else:
                lang = "en"

            hf_path = args.hf_config
            if hf_path is None and srv_cfg.get("hf_config"):
                hf_path = Path(str(srv_cfg["hf_config"]))

            if hf_path is not None:
                hf_info = parse_hf_config(hf_path)
                output["hf_model"] = hf_info
                chk = diagnose_capacity(
                    vram_gb=vram_gb,
                    stored_params_b=hf_info["stored_params_b"],
                    active_params_b=hf_info["active_params_b"],
                    quant_bits=quant_bits,
                    context_tokens=context_tokens,
                    concurrency=concurrency,
                    system_ram_gb=ram_gb,
                    unified_memory=unified_mem,
                    n_layers=hf_info["n_layers"],
                    n_kv_heads=hf_info["n_kv_heads"],
                    head_dim=hf_info["head_dim"],
                    kv_bits=kv_bits,
                    vision_overhead_gb=hf_info["vision_overhead_gb"],
                    license_id=license_id,
                    deployment_mode=deployment,
                    annual_maas_revenue_m=maas_rev,
                    product_mau_m=mau_m,
                    region=region,
                    language=lang,
                )
            elif preset:
                chk = diagnose_preset(
                    preset_key=str(preset),
                    vram_gb=vram_gb,
                    quant_bits=quant_bits,
                    context_tokens=context_tokens,
                    concurrency=concurrency,
                    system_ram_gb=ram_gb,
                    unified_memory=unified_mem,
                    kv_bits=kv_bits,
                    deployment_mode=deployment,
                    annual_maas_revenue_m=maas_rev,
                    product_mau_m=mau_m,
                    region=region,
                    language=lang,
                )
            else:
                stored_b = srv_cfg.get("stored_params_b", args.stored_params_b)
                active_b = srv_cfg.get("active_params_b", args.active_params_b)
                if stored_b is None:
                    raise ValueError("Provide --preset, --hf-config, --serving-config, or --stored-params-b when checking capacity")
                chk = diagnose_capacity(
                    vram_gb=vram_gb,
                    stored_params_b=float(stored_b),
                    active_params_b=float(active_b) if active_b is not None else None,
                    quant_bits=quant_bits,
                    context_tokens=context_tokens,
                    concurrency=concurrency,
                    system_ram_gb=ram_gb,
                    unified_memory=unified_mem,
                    kv_bits=kv_bits,
                    license_id=license_id,
                    deployment_mode=deployment,
                    annual_maas_revenue_m=maas_rev,
                    product_mau_m=mau_m,
                    region=region,
                    language=lang,
                )
        except (FileNotFoundError, ValueError, KeyError, TypeError, json.JSONDecodeError, tomllib.TOMLDecodeError) as exc:
            return fail_cli("CHECK_ERROR", str(exc), 1)

        output["check"] = chk
        if (chk["verdict"] == "CERTAIN_OOM" or chk["high_alerts"] > 0) and not args.warn_only:
            exit_code = 1

    rendered = json.dumps(output, ensure_ascii=False, indent=2)
    if args.json_out:
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(rendered + "\n", encoding="utf-8")

    if args.json:
        print(rendered)
        return exit_code

    lines: list[str] = []
    if "selftest" in output:
        st = output["selftest"]
        lines.append(f"[selftest] {st['passed']}/{st['total']} passed (all_passed={st['all_passed']})")
    if "hardware_matrix" in output:
        hm = output["hardware_matrix"]
        lines.append(
            f"[matrix] {len(hm['scenarios'])} hardware scenarios evaluated; "
            f"max German tokenizer inflation (Kimi vs Muse) = +{hm['tokenizer_benchmark_wavect_2026_12_05']['max_german_inflation_pct_kimi_vs_muse']}%"
        )
    if "repo_scan" in output:
        rs = output["repo_scan"]
        lines.append(
            f"[scan-repo] files={rs['source_files']} tokens={rs['total_repo_tokens']} "
            f"rec_ctx={rs['recommended_agent_context_tokens']} locales={rs['detected_high_inflation_locales']}"
        )
    if "check" in output:
        c = output["check"]
        lines.append(
            f"[check] verdict={c['verdict']} required={c['breakdown_gb']['total_required_gb']}GB "
            f"usable_vram={c['usable_vram_gb']}GB high_alerts={c['high_alerts']} codes={c['alert_codes']}"
        )
    print("\n".join(lines))
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
