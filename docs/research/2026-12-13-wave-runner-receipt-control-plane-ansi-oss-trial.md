# 波次运行器与收据校验跨模块双仓实测（docs/20 + docs/21）

**结论**：在 `ai/nanoid@ca08cb0` 与 `bottlepy/bottle@4bf4816` 两座外部公开仓隔离克隆上串联运行 `docs/20-codex-long-horizon.md`（`unattended_wave_runner.py`）与 `docs/21-agent-patterns.md`（`validate_receipt`），修改前在 6 项真实跨模块失败场景 × 2 仓中仅通过 **`0/12`**（用时 `52.075s`）；回写两处实际读者入口后，在 `python -O` 与无 `PYTHONUTF8` 原生 Windows 环境下通过率升至 **`12/12`**，两仓干净端到端交接对照组均保持 `2/2` 通过。

## 1. 证据口径与范围边界

- **他仓实做**：在 `ai/nanoid@ca08cb0`（Node.js 22）与 `bottlepy/bottle@4bf4816`（Python 3.13）的临时隔离克隆中分别执行修改前后两个文档正文内的逐字 Python 脚本并串联 `--receipt-out` → `--receipt`，不修改源仓，不新增合成检查器。
- **样板自测**：同步通过本仓 `tests/test_check_repo.py`、`scripts/check_repo.py`、`scripts/check_public.py` 与 `git diff --check`。
- **他仓采用**：`0`（两座外部公开仓未合并或采纳本指引）。
- **独立盲评**：**未评**（本轮无未参与编写的第三方审查员）。
- **未验证边界**：控制面锁定基于路径前缀比对，不拦截仓库外全局用户配置或运行时动态生成的临时 Hook；离线测试未替代真实在线 LLM 多波次长跑与 Linux 容器只读挂载验证。

## 2. 实际读者入口与失败路径（修改前 vs 修改后）

| 场景 | 实际读者入口 | 修改前失败路径（双仓复现） | 修改后行为（双仓 `python -O` 实测） |
|---|---|---|---|
| C1 AI 控制面默认锁定 | `docs/20` → `docs/21` | `agent_cmd` 改写 `.claude/settings.json`（注入 `Bash(*)`）后 `docs/20` 放行 `verified`（`rc=0`）且 `docs/21` 验收通过 | `docs/20` 默认锁定 `.hooks/`、`.claude/settings*`、`.codex/*`、`.mcp.json`、`AGENTS*.md`、`CLAUDE.md`（`halted_diff_or_locked_surface`, `rc=1`），`docs/21` 拒绝失败收据；显式 `--allow-control-plane` 可放行控制面但绝不放宽 `tests/locked/` 与 `.github/` |
| C2 Node 22 ANSI 彩码解析 | `docs/20` → `docs/21` | `FORCE_COLOR=1` / TTY 下 `\x1b[32mℹ pass 63\x1b[39m` 未剥离 ANSI 转义码，被误判 `passed_tests=0` 并熔断失败 | 剥离 ANSI 彩码后准确识别 `passed_tests=63` 并签发 `verified`，下游 `docs/21` 校验 `ok=true` |
| C3 Node 22 `todo`/`cancelled` 作弊 | `docs/20` → `docs/21` | `ℹ pass 60` + `ℹ todo 3` + `ℹ cancelled 1` 漏计跳过数（`skipped_tests=0`），假绿放行 | 合并统计 `skipped`/`todo`/`cancelled`（`skipped_tests=4`），`docs/20` 拦截并由 `docs/21` 拒收 |
| C4 原生 Windows CP936 失败日志 | `docs/20` | 失败日志含 Node 22 `ℹ fail 1`（非 GBK）且未设 `PYTHONUTF8` 时抛 `UnicodeEncodeError`，stdout 为空 | `main()` 启动重配 `sys.stdout`/`sys.stderr` 为 UTF-8（`errors="replace"`），稳定输出合法 JSON（`rc=1`） |
| C5 空/过短 `env_fingerprint` 绕过 | `docs/21` | 省略 `--env-fp` 时直接用收据自身 `""` 自比自过（违背 Schema `minLength: 8`），返回 `ok=true` | 校验 `isinstance(rec_fp, str) and len(rec_fp.strip()) >= 8`，空/过短一律报 `invalid_env_fingerprint`（`rc=1`） |
| C6 原生 Windows CP936 门禁名 | `docs/21` | `--require-gate gate-🚀` 在无 `PYTHONUTF8` 原生控制台抛 `UnicodeEncodeError`，stdout 为空 | `main()` 重配 UTF-8 输出流，稳定返回合法 JSON（`rc=1`） |
| C0 干净端到端对照 | `docs/20` → `docs/21` | 合法新增文件 + 通过单测，`docs/20` 签发收据且 `docs/21` 返回 `rc=0` | 保持 `2/2` 全通过 |

## 3. 返工记录

- 首次基线与复测脚本使用全量目录拷贝 + `git init` 在并发 CPU 负载下超过 50 秒单次超时；改为复用现成公开仓 `git clone --no-hardlinks` 并纳入 `run_workflow` 后稳定完成全部双仓前后对照与全量门禁。
