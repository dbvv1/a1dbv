#!/usr/bin/env bash
# 显式文件清单 → 仓库外暂存 → 人工审阅 → 显式提升；不读取默认用户目录。
set -euo pipefail
py_cmd=""
for cand in python3 python; do
  if command -v "$cand" >/dev/null 2>&1 && "$cand" -c 'import sys; raise SystemExit(0 if sys.version_info >= (3,) else 1)' >/dev/null 2>&1; then
    py_cmd="$cand"
    break
  fi
done
if [ -z "$py_cmd" ]; then
  printf '%s\n' '错误：需要 Python 3；未写入任何导出文件。' >&2
  exit 2
fi
exec "$py_cmd" "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/export_ai_config.py" "$@"
