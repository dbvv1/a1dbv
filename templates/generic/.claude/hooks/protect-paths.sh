#!/usr/bin/env bash
# 编辑工具辅助 Hook；不是 Bash/MCP 或文件系统安全边界。
# 规则：<deny|ask> <bash-glob> [原因]，相对项目根目录，第一条匹配生效；MultiEdit 多路径任一命中 deny 优先于 ask。
# 依赖 jq、python3 或 python。未设 CLAUDE_PROJECT_DIR 时自当前子目录向上发现最近包含 .claude/protected-paths.txt 或 .git 的项目根。
# 路径仅做词法规范化：绝对盘符字母统一大写，Windows（msys/cygwin）盘符／UNC 根按大小写不敏感匹配并保留原因输出原大小写，POSIX 路径保留原大小写，不解析符号链接。
# 解析/依赖错误返回 1；默认运行时策略下仍不是阻止操作。
set -uo pipefail

find_ancestor_root() {
  local cur="${1//\\//}" parent stop_home="${HOME:-${USERPROFILE:-}}" stop_tmp="${TMPDIR:-${TEMP:-${TMP:-}}}"
  cur="${cur%/}"
  stop_home="${stop_home//\\//}"; stop_home="${stop_home%/}"
  stop_tmp="${stop_tmp//\\//}"; stop_tmp="${stop_tmp%/}"
  while [ -n "$cur" ]; do
    if [ -f "$cur/.claude/protected-paths.txt" ] || [ -e "$cur/.git" ]; then
      printf '%s' "$cur"
      return 0
    fi
    if [ "$cur" = "/" ] || [ "$cur" = "/tmp" ] || { [ -n "$stop_home" ] && [ "$cur" = "$stop_home" ]; } || { [ -n "$stop_tmp" ] && [ "$cur" = "$stop_tmp" ]; }; then
      break
    fi
    case "$cur" in
      [a-zA-Z]:|[a-zA-Z]:/) break ;;
    esac
    parent="${cur%/*}"
    [ "$parent" != "$cur" ] || break
    if [ -z "$parent" ]; then
      cur="/"
    elif [[ "$parent" =~ ^[a-zA-Z]:$ ]]; then
      cur="$parent/"
    else
      cur="$parent"
    fi
  done
  printf '%s' "$1"
}

LAUNCH_PWD="$(pwd -W 2>/dev/null || pwd)"
if [ -n "${CLAUDE_PROJECT_DIR:-}" ]; then
  ROOT="$CLAUDE_PROJECT_DIR"
  HAS_EXPLICIT_ROOT=1
else
  ROOT="$(find_ancestor_root "$LAUNCH_PWD")"
  HAS_EXPLICIT_ROOT=0
fi
RULES="${PROTECTED_PATHS_FILE:-$ROOT/.claude/protected-paths.txt}"
[ -f "$RULES" ] || exit 0

fail() { printf 'protect-paths: %s\n' "$1" >&2; exit 1; }
py3_bin="$(command -v python3 2>/dev/null || true)"
if [ -n "$py3_bin" ]; then
  case "${py3_bin//\\//}" in
    */[Ww]indows[Aa]pps/python3*) [ -s "$py3_bin" ] || py3_bin="" ;;
  esac
fi
if command -v jq >/dev/null 2>&1; then
  parser=jq
elif [ -n "$py3_bin" ]; then
  parser=python3
elif command -v python >/dev/null 2>&1; then
  parser=python
else
  fail '需要 jq、python3 或 python'
fi
input="$(cat)" || fail '无法读取输入'
input="${input#$'\xef\xbb\xbf'}"

# 校验完整事件；允许缺失/null 路径及 MultiEdit edits[].file_path，拒绝非字符串及控制字符。
# jq -s 同时拒绝空输入与多个 JSON 文档，和 json.loads 保持一致。
json_paths() {
  if [ "$parser" = jq ]; then
    printf '%s' "$input" | jq -ser '
      def path_value: . == null or (type == "string" and (test("[\u0000-\u001f\u007f]") | not));
      def edit_item: type == "object" and ((.file_path // null) | path_value);
      if length != 1 then error("expected one JSON event") else .[0] end |
      if type != "object" then error("event must be an object") else . end |
      if has("tool_input") and (.tool_input | type) != "object" then error("tool_input must be an object") else . end |
      if ([.tool_input.file_path, .tool_input.notebook_path, .cwd] | all(path_value)) | not
        then error("paths and cwd must be strings without control characters") else . end |
      if ((.tool_input | type) == "object" and (.tool_input | has("edits")) and .tool_input.edits != null and ((.tool_input.edits | type) != "array" or ((.tool_input.edits | all(edit_item)) | not)))
        then error("edits must be an array of edit objects with valid file_path") else . end |
      (.tool_input.file_path // "") as $p |
      (if $p == "" then (.tool_input.notebook_path // "") else $p end) as $primary |
      ([(.tool_input.edits // [])[] | (.file_path // "") | select(. != "")]) as $edits |
      ([(.cwd // "")] + (if $primary != "" then [$primary] else [] end) + $edits) |
      join("\u001f")'
  else
    printf '%s' "$input" | PYTHONUTF8=1 PYTHONIOENCODING=utf-8 "$parser" -c '
import json, sys
data = json.loads(sys.stdin.buffer.read().decode("utf-8-sig"))
if not isinstance(data, dict):
    raise ValueError("event must be an object")
tool = data.get("tool_input", {})
if not isinstance(tool, dict):
    raise ValueError("tool_input must be an object")
def ok_str(v):
    return v is None or (isinstance(v, str) and not any(ord(c) < 32 or ord(c) == 127 for c in v))
for value in (tool.get("file_path"), tool.get("notebook_path"), data.get("cwd")):
    if not ok_str(value):
        raise ValueError("paths and cwd must be strings without control characters")
edits = tool.get("edits")
extra = []
if edits is not None:
    if not isinstance(edits, list):
        raise ValueError("edits must be a list")
    for item in edits:
        if not isinstance(item, dict) or not ok_str(item.get("file_path")):
            raise ValueError("invalid edit item")
        ep = item.get("file_path") or ""
        if ep:
            extra.append(ep)
primary = tool.get("file_path") or tool.get("notebook_path") or ""
fields = [data.get("cwd") or ""]
if primary:
    fields.append(primary)
fields.extend(extra)
sys.stdout.buffer.write(("\x1f".join(fields) + "\n").encode("utf-8"))
'
  fi
}

# U+001F 已被完整校验拒绝，可无损分隔 cwd 与所有候选路径（含空字符串、空白和反斜杠）。
# 若 PATH 前置了失效的 Microsoft Store python3 应用执行别名（退出 49/9009 且无输出），自动切至 python 重试一次。
event_paths="$(json_paths)"
jp_rc=$?
if [ "$jp_rc" -ne 0 ] && [ "$parser" = python3 ] && [ -z "$event_paths" ] && { [ "$jp_rc" -eq 49 ] || [ "$jp_rc" -eq 9009 ]; } && command -v python >/dev/null 2>&1; then
  parser=python
  event_paths="$(json_paths)"
  jp_rc=$?
fi
[ "$jp_rc" -eq 0 ] || fail '无效 Hook 输入'
case "$event_paths" in
  *$'\\x1f'*|*$'\x1f'*) ;;
  *) exit 0 ;;
esac
cwd="${event_paths%%$'\x1f'*}"
rest_paths="${event_paths#*$'\x1f'}"
[ -n "$rest_paths" ] || exit 0

# 不读取目标文件，也不使用 realpath；.. 仅在无符号链接前提下等价。
normalize_path() {
  local part result='' prefix='' path="${1//\\//}"
  local lower='abcdefghijklmnopqrstuvwxyz' upper='ABCDEFGHIJKLMNOPQRSTUVWXYZ' before
  case "${OSTYPE:-}" in
    msys*|cygwin*)
      case "$path" in
        //\?/[a-zA-Z]:/*|//./[a-zA-Z]:/*)
          path="${path:4}"
          ;;
        /[a-zA-Z]|/[a-zA-Z]/*)
          path="${path:1:1}:/${path:3}"
          ;;
      esac
      ;;
  esac
  case "$path" in
    [a-zA-Z]:/*)
      prefix="${path:0:2}"
      case "${path:0:1}" in
        [a-z])
          # 仅统一绝对盘符字母的大小写，其余部分仍按原大小写比较。
          before="${lower%%"${path:0:1}"*}"
          prefix="${upper:${#before}:1}:"
          ;;
      esac
      path="${path:2}"
      ;;
    /*) ;;
    *) return 1 ;;
  esac
  case "$path" in
    *[$'\x01'-$'\x1f'$'\x7f']*) return 1 ;;
  esac
  path="$path/"
  while [ -n "$path" ]; do
    part="${path%%/*}"
    path="${path#*/}"
    case "$part" in
      ''|.) ;;
      ..) result="${result%/*}" ;;
      *) result="$result/$part" ;;
    esac
  done
  printf '%s' "$prefix${result:-/}"
}

root="$(normalize_path "$ROOT")" || fail '项目根目录必须是绝对路径'
if [ -z "$cwd" ]; then
  if [ "$HAS_EXPLICIT_ROOT" -eq 1 ]; then
    cwd="$root"
  else
    cwd="$LAUNCH_PWD"
  fi
fi
cwd="$(normalize_path "$cwd")" || fail 'cwd 必须是绝对路径'

decide() {
  if [ "$parser" = jq ]; then
    jq -n --arg action "$1" --arg reason "$2" \
      '{hookSpecificOutput:{hookEventName:"PreToolUse",permissionDecision:$action,permissionDecisionReason:$reason}}'
  else
    PYTHONUTF8=1 PYTHONIOENCODING=utf-8 "$parser" -c 'import json,sys; sys.stdout.buffer.write((json.dumps({"hookSpecificOutput":{"hookEventName":"PreToolUse","permissionDecision":sys.argv[1],"permissionDecisionReason":sys.argv[2]}}, ensure_ascii=True) + "\n").encode("utf-8"))' "$1" "$2"
  fi
}

rule_actions=()
rule_globs=()
rule_reasons=()
first_line=1
while IFS= read -r line || [ -n "$line" ]; do
  if [ "$first_line" -eq 1 ]; then
    line="${line#$'\xef\xbb\xbf'}"
    first_line=0
  fi
  line="${line%$'\r'}"
  case "$line" in ''|'#'*) continue ;; esac
  read -r action glob reason <<< "$line"
  case "$action" in deny|ask) ;; *) continue ;; esac
  rule_actions+=("$action")
  rule_globs+=("$glob")
  rule_reasons+=("$reason")
done < "$RULES"

norm_paths=()
remaining="$rest_paths"$'\x1f'
while [ -n "$remaining" ]; do
  file_path="${remaining%%$'\x1f'*}"
  remaining="${remaining#*$'\x1f'}"
  [ -n "$file_path" ] || continue
  file_path="${file_path//\\//}"
  case "$file_path" in
    /*|[a-zA-Z]:/*) ;;
    *) file_path="$cwd/$file_path" ;;
  esac
  path="$(normalize_path "$file_path")" || fail '无效文件路径'
  norm_paths+=("$path")
done

case "${OSTYPE:-}" in
  msys*|cygwin*)
    case "$root" in
      [A-Z]:/*|//*/*) shopt -s nocasematch ;;
    esac
    ;;
esac
root_prefix="${root%/}/"

ask_set=0
ask_reason=""
for path in "${norm_paths[@]}"; do
  if [[ "$path" == "$root_prefix"* ]]; then
    rel="${path:${#root_prefix}}"
  else
    continue
  fi
  for idx in "${!rule_actions[@]}"; do
    r_act="${rule_actions[$idx]}"
    r_glob="${rule_globs[$idx]}"
    r_rsn="${rule_reasons[$idx]}"
    # shellcheck disable=SC2053
    if [[ "$rel" == $r_glob ]]; then
      msg="${r_rsn:-$rel 受保护（规则：$r_act $r_glob）}"
      if [ "$r_act" = "deny" ]; then
        decide "deny" "$msg" || fail '无法序列化决定'
        exit 0
      elif [ "$ask_set" -eq 0 ]; then
        ask_set=1
        ask_reason="$msg"
      fi
      break
    fi
  done
done

if [ "$ask_set" -eq 1 ]; then
  decide "ask" "$ask_reason" || fail '无法序列化决定'
fi
exit 0
