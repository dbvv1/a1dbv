#!/usr/bin/env python3
"""Check local Markdown inline/reference links, fragments, and JSON/TOML syntax offline.

This is a deliberately small repository check, not a complete Markdown parser,
source-fact verifier, security scanner, or external-link availability test.
"""
import argparse
import json
import os
from pathlib import Path
import re
import sys
import tomllib
import unicodedata
from urllib.parse import unquote, urlsplit


# Coordination records stay short: they grew into process logs that crowded out reader content.
TASKS_FILE = Path("docs/collaboration/TASKS.md")
TASKS_MAX_BYTES = 10 * 1024
JOB_DIR = Path("docs/collaboration/local-jobs")
JOB_MAX_LINES = 80
JOB_FINAL = {"accepted", "cancelled"}

INLINE_CODE_RE = re.compile(r"(?<!`)(`+)(?!`)(?:(?!\1(?!`))(?:[^\n]|\n(?!\s*\n)))+?\1(?!`)")
INLINE_LINK_RE = re.compile(r"\[[^\]\n]*\]\(([^\s)]+)(?:\s+\"[^\"]*\")?\)")
REF_DEF_SINGLE_RE = re.compile(
  r"^\s{0,3}\[([^\]^\n][^\]]*)\]:\s*(\S+)(?:\s+(?:\"[^\"]*\"|'[^']*'|\([^)\n]*\)))?\s*$"
)
REF_DEF_HEAD_RE = re.compile(r"^\s{0,3}\[([^\]^\n][^\]]*)\]:\s*$")
REF_DEF_CONT_RE = re.compile(
  r"^\s+(\S+)(?:\s+(?:\"[^\"]*\"|'[^']*'|\([^)\n]*\)))?\s*$"
)
LINE_FRAGMENT_RE = re.compile(r"^L(\d+)(?:-L?(\d+))?$")
HTML_ID_RE = re.compile(r"""\b(?:id|name)\s*=\s*["']([^"']+)["']""", re.IGNORECASE)
ATTR_ID_RE = re.compile(r"\{:?[^}\n]*#([A-Za-z0-9_.:-]+)[^}\n]*\}")


def reject_duplicate_json_keys(pairs):
  out = {}
  for key, value in pairs:
    if key in out:
      raise ValueError(f"duplicate JSON key: {key!r}")
    out[key] = value
  return out


def reject_json_constant(value):
  raise ValueError(f"invalid JSON numeric constant: {value}")


JSONC_EXACT_NAMES = {
  "tsconfig.json",
  "jsconfig.json",
  "devcontainer.json",
  ".devcontainer.json",
  "api-extractor.json",
}
JSONC_PREFIX_RE = re.compile(r"^(?:tsconfig|jsconfig|api-extractor)\..+\.json$")


def is_jsonc_config(relative):
  name = relative.name.lower()
  if name.endswith(".example"):
    name = name[:-8]
  if name.endswith(".jsonc") or name in JSONC_EXACT_NAMES or JSONC_PREFIX_RE.match(name):
    return True
  parent_parts = {part.lower() for part in relative.parts[:-1]}
  return name.endswith(".json") and bool(parent_parts & {".vscode", ".devcontainer"})


def strip_jsonc(text):
  """Strip // and /* */ comments and trailing commas outside JSON string literals while preserving line numbers."""
  chars = []
  n = len(text)
  i = 0
  in_str = False
  while i < n:
    ch = text[i]
    if in_str:
      chars.append(ch)
      if ch == "\\" and i + 1 < n:
        chars.append(text[i + 1])
        i += 2
        continue
      if ch == '"':
        in_str = False
      i += 1
      continue
    if ch == '"':
      in_str = True
      chars.append(ch)
      i += 1
      continue
    if ch == "/" and i + 1 < n and text[i + 1] == "/":
      i += 2
      while i < n and text[i] != "\n":
        i += 1
      continue
    if ch == "/" and i + 1 < n and text[i + 1] == "*":
      i += 2
      closed = False
      while i < n:
        if text[i] == "*" and i + 1 < n and text[i + 1] == "/":
          chars.append("  ")
          i += 2
          closed = True
          break
        chars.append("\n" if text[i] == "\n" else " ")
        i += 1
      if not closed:
        raise ValueError("unterminated JSONC block comment")
      continue
    chars.append(ch)
    i += 1
  no_comments = "".join(chars)
  out = list(no_comments)
  m = len(out)
  j = 0
  in_str = False
  while j < m:
    ch = out[j]
    if in_str:
      if ch == "\\" and j + 1 < m:
        j += 2
        continue
      if ch == '"':
        in_str = False
      j += 1
      continue
    if ch == '"':
      in_str = True
      j += 1
      continue
    if ch == ",":
      k = j + 1
      while k < m and out[k] in " \t\r\n":
        k += 1
      if k < m and out[k] in "}]":
        out[j] = " "
    j += 1
  return "".join(out)


def record_limits(root, relative, text):
  rel = relative.as_posix()
  if relative == TASKS_FILE and len(text.encode("utf-8")) > TASKS_MAX_BYTES:
    return [f"{rel}: over {TASKS_MAX_BYTES // 1024} KB; move finished rows to archive/"]
  if relative.parent == JOB_DIR and relative.name != "README.md":
    status = re.search(r"^status\s*[:：]\s*(\S+)", text, re.M)
    lines = len(text.splitlines())
    if lines > JOB_MAX_LINES and not (status and status.group(1) in JOB_FINAL):
      return [f"{rel}: active job file has {lines} lines (max {JOB_MAX_LINES}); keep current state and next step, move process detail to commit messages"]
  return []


def is_link_or_junction(path):
  return path.is_symlink() or (hasattr(os.path, "isjunction") and os.path.isjunction(path))


POSIX_OS_SYMLINK_ANCESTORS = {Path("/var"), Path("/tmp"), Path("/etc")}


def has_link_ancestor(path):
  abs_p = Path(os.path.abspath(str(path)))
  for anc in (abs_p, *abs_p.parents):
    if os.name != "nt" and anc in POSIX_OS_SYMLINK_ANCESTORS:
      continue
    if is_link_or_junction(anc):
      return True
  return False


def has_link_parent(root, path):
  parent = root
  for part in path.relative_to(root).parts[:-1]:
    parent = parent / part
    if is_link_or_junction(parent):
      return True
  return False


def strip_fenced_blocks(text, skip_frontmatter=False):
  lines = text.splitlines()
  start_index = 0
  if skip_frontmatter and lines and lines[0].strip() == "---":
    for idx in range(1, min(len(lines), 80)):
      stripped = lines[idx].strip()
      if stripped in {"---", "..."}:
        start_index = idx + 1
        break
      if not stripped:
        break
  out = [""] * start_index
  fence = None
  for line in lines[start_index:]:
    marker_match = re.match(r"^\s*(`{3,}|~{3,})", line)
    if marker_match:
      marker = marker_match.group(1)
      if fence is None:
        fence = marker
        out.append("")
        continue
      if marker[0] == fence[0] and len(marker) >= len(fence):
        fence = None
        out.append("")
        continue
    out.append("" if fence is not None else line)
  return "\n".join(out)


def strip_code_regions(text):
  non_fenced = strip_fenced_blocks(text, skip_frontmatter=False)
  return INLINE_CODE_RE.sub(lambda m: "\n" * m.group(0).count("\n"), non_fenced)


def heading_slug_bases(raw_heading):
  heading = re.sub(r"\s*\{:?[^}\n]*\}\s*$", "", raw_heading)
  heading = re.sub(r"<[^>]+>", "", heading)
  heading = re.sub(r"!?\[([^\]]*)\]\([^)]*\)", r"\1", heading)
  heading = re.sub(r"!?\[([^\]]*)\]\[[^\]]*\]", r"\1", heading)
  heading = re.sub(r"[`*~]+", "", heading)
  heading = re.sub(r"(?<!\w)_+|_+(?!\w)", "", heading)
  lowered = heading.strip().lower()
  cleaned = "".join(
    ch for ch in lowered
    if ch in ("_", "-") or ch.isspace() or unicodedata.category(ch)[0] in ("L", "M", "N")
  )
  gh_base = re.sub(r"\s", "-", cleaned)
  toc_base = re.sub(r"-+", "-", gh_base).strip("-")
  ascii_toc = re.sub(r"-+", "-", re.sub(r"[^a-z0-9 -]", "", lowered).replace(" ", "-")).strip("-")
  return [b for b in dict.fromkeys((gh_base, toc_base, ascii_toc)) if b]


def markdown_anchors(text):
  non_fenced = strip_fenced_blocks(text, skip_frontmatter=True)
  anchors = set()
  for match in HTML_ID_RE.finditer(non_fenced):
    anchors.add(match.group(1))
  for match in ATTR_ID_RE.finditer(non_fenced):
    anchors.add(match.group(1))
  lines = non_fenced.splitlines()
  headings = []
  idx = 0
  while idx < len(lines):
    line = lines[idx]
    atx = re.match(r"^\s{0,3}#{1,6}\s+(.*?)\s*#*\s*$", line)
    if atx:
      headings.append(atx.group(1))
      idx += 1
      continue
    if idx + 1 < len(lines) and re.match(r"^\s{0,3}(?:={3,}|-{3,})\s*$", lines[idx + 1]):
      candidate = line.strip()
      if (candidate
          and not candidate.startswith(("#", ">", "|", "<!--", "- ", "* ", "+ "))
          and not re.match(r"^(?:---+|===+|\*\*\*+)$", candidate)):
        headings.append(candidate)
        idx += 2
        continue
    idx += 1
  counts = {}
  for raw_heading in headings:
    for base in heading_slug_bases(raw_heading):
      seen = counts.get(base, 0)
      anchors.add(base if seen == 0 else f"{base}-{seen}")
      counts[base] = seen + 1
  return anchors


def check(root):
  errors = []
  count = 0
  root_resolved = root.resolve()
  anchor_cache = {}
  line_count_cache = {}

  def get_anchors(md_path):
    if md_path not in anchor_cache:
      anchor_cache[md_path] = markdown_anchors(md_path.read_text(encoding="utf-8-sig"))
    return anchor_cache[md_path]

  def get_line_count(file_path):
    if file_path not in line_count_cache:
      line_count_cache[file_path] = len(
        file_path.read_text(encoding="utf-8-sig", errors="replace").splitlines()
      )
    return line_count_cache[file_path]

  def check_link_target(path, resolved_self, rel, line_number, raw_target):
    target = raw_target.strip("<>")
    try:
      if re.match(r"^[A-Za-z]:[/\\]", target):
        errors.append(f"{rel}:{line_number}: link escapes repository: {target}")
        return
      parsed = urlsplit(target)
      if parsed.scheme or parsed.netloc or (not parsed.path and not parsed.fragment):
        return
      unquoted = unquote(parsed.path)
      unquoted_frag = unquote(parsed.fragment)
      if "\x00" in unquoted or "\x00" in unquoted_frag:
        raise ValueError("embedded null byte")
      if unquoted.startswith("/"):
        depth = 0
        for seg in unquoted.lstrip("/").split("/"):
          if seg in ("", "."):
            continue
          if seg == "..":
            depth -= 1
            if depth < 0:
              errors.append(f"{rel}:{line_number}: link escapes repository: {target}")
              return
          else:
            depth += 1
        target_path = (root_resolved / unquoted.lstrip("/")).resolve()
      else:
        target_path = (path.parent / unquoted).resolve() if unquoted else resolved_self
      exists = target_path.exists()
    except (ValueError, OSError) as exc:
      # Malformed URL/path text is a document error, not a CLI traceback.
      errors.append(f"{rel}:{line_number}: invalid link target: {target} ({exc})")
      return
    if not target_path.is_relative_to(root_resolved):
      errors.append(f"{rel}:{line_number}: link escapes repository: {target}")
    elif not exists:
      errors.append(f"{rel}:{line_number}: missing link target: {target}")
    elif unquoted_frag and target_path.is_file():
      line_frag = LINE_FRAGMENT_RE.fullmatch(unquoted_frag)
      try:
        if line_frag:
          start_ln = int(line_frag.group(1))
          end_ln = int(line_frag.group(2)) if line_frag.group(2) is not None else start_ln
          total_ln = get_line_count(target_path)
          if start_ln < 1 or end_ln < start_ln or end_ln > total_ln:
            errors.append(f"{rel}:{line_number}: invalid line fragment: {target}")
        elif target_path.suffix.lower() == ".md":
          anchors = get_anchors(target_path)
          if unquoted_frag not in anchors and unquoted_frag.lower() not in anchors:
            errors.append(f"{rel}:{line_number}: missing link fragment: {target}")
      except (UnicodeError, OSError) as exc:
        errors.append(f"{rel}:{line_number}: invalid link target: {target} ({exc})")

  for path in sorted(root.rglob("*")):
    relative = path.relative_to(root)
    # Installed packages are not authored repository docs/configs. Keep checking
    # project manifests and lockfiles outside these dependency directories.
    if any(part in {".git", "__pycache__", ".cache", ".venv", "node_modules", ".svelte-kit", ".turbo", ".next"} for part in relative.parts):
      continue
    if not path.is_file() or is_link_or_junction(path) or has_link_parent(root, path):
      continue
    kind = path.suffix.lower()
    if path.name.lower().endswith((".json.example", ".jsonc.example", ".toml.example")):
      kind = Path(path.stem).suffix.lower()
    if kind not in {".md", ".json", ".jsonc", ".toml"}:
      continue
    count += 1
    try:
      text = path.read_text(encoding="utf-8-sig")
      if kind in {".json", ".jsonc"}:
        json_payload = strip_jsonc(text) if is_jsonc_config(relative) else text
        json.loads(
          json_payload,
          object_pairs_hook=reject_duplicate_json_keys,
          parse_constant=reject_json_constant,
        )
      elif kind == ".toml":
        tomllib.loads(text)
    except (UnicodeError, ValueError) as exc:
      errors.append(f"{relative.as_posix()}: {exc}")
      continue
    if kind != ".md":
      continue
    resolved_self = path.resolve()
    anchor_cache[resolved_self] = markdown_anchors(text)
    line_count_cache[resolved_self] = len(text.splitlines())
    errors.extend(record_limits(root, relative, text))
    rel = relative.as_posix()
    scannable_lines = strip_code_regions(text).splitlines()
    skip_next_ref_cont = False
    for idx, line in enumerate(scannable_lines):
      line_number = idx + 1
      if skip_next_ref_cont:
        skip_next_ref_cont = False
        continue
      ref_single = REF_DEF_SINGLE_RE.match(line)
      if ref_single:
        check_link_target(path, resolved_self, rel, line_number, ref_single.group(2))
        continue
      if REF_DEF_HEAD_RE.match(line) and idx + 1 < len(scannable_lines):
        ref_cont = REF_DEF_CONT_RE.match(scannable_lines[idx + 1])
        if ref_cont:
          check_link_target(path, resolved_self, rel, line_number + 1, ref_cont.group(1))
          skip_next_ref_cont = True
          continue
      for match in INLINE_LINK_RE.finditer(line):
        check_link_target(path, resolved_self, rel, line_number, match.group(1))
  return {"checked_files": count, "errors": errors,
          "limits": ["inline and reference-definition local link targets plus Markdown/line fragments; cross-file reference macros not checked",
                     "JSON/TOML syntax only; no runtime schema validation",
                     "no external links or factual claims verified"]}


def main():
  parser = argparse.ArgumentParser(description=__doc__)
  parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
  args = parser.parse_args()
  if not args.root.is_dir():
    parser.error("--root must be an existing directory")
  if has_link_ancestor(args.root) or has_link_ancestor(args.root.resolve()):
    parser.error("--root must not traverse a symlink or junction")
  result = check(args.root)
  print(json.dumps(result, ensure_ascii=True, indent=2))
  return bool(result["errors"])


if __name__ == "__main__":
  sys.exit(main())
