# Long-Horizon Wave Recovery & Anti-False-Green Drill

纯 Python 3 标准库（零第三方依赖）波次防假绿门禁与故障注入演练脚本，既可在外部隔离临时 Git 仓库中重跑 `docs/20-codex-long-horizon.md` 的五类故障演练，也可直接对任意真实 Git 仓库或 linked `git worktree` 执行测试面锁定（`--lock-repo`）、全工作树 Tree SHA 校验（`--verify-repo`）与 `docs/21` 兼容的 `TreeBoundVerificationReceipt` 签发（`--export-receipt`）：

1. **TRAP-1 测后顺手改码（Tree SHA 失配）**：测试签发绿灯后改写源码或新增未跟踪文件而不重跑，通过隔离临时索引 `GIT_INDEX_FILE` + `git add -A` + `git write-tree`（对齐 linked `git worktree`）立即检出 `TREE_SHA_MISMATCH`。
2. **TRAP-2 跳过与删减用例求绿**：给失败回归用例加 skip 或删改锁定测试文件使测试运行器退出码仍为 `0`，门禁检出 `LOCKED_TEST_SURFACE_MUTATED`、`TEST_COUNT_REGRESSION` 与 `SKIPPED_TESTS_DETECTED`（兼容 Python `unittest`、`pytest`、Node.js `node --test` 以及 Vitest／Jest `Tests` 行精确计数，消除 `Test Files`/`Test Suites` 双重累加误放行）。
3. **TRAP-3 零用例退出码 0**：测试过滤参数写错或未识别计数导致收集 0 条用例却返回 `0`，门禁检出 `ZERO_TESTS_EXECUTED`。
4. **TRAP-4 同错连续重试熔断（`--prev-error-sig`）**：归一化剥离行号、耗时、内存地址与时间戳后连续两次命中同一报错指纹，触发 `HALTED_SAME_ERROR` 熔断器。
5. **TRAP-5 跨模块契约漂移 + 弱化断言与干净回退恢复**：门禁拦下篡改锁定测试面的伪绿后回退至上一受检 Tree SHA，独立断言恢复全绿；并对越界符号链接／Windows NTFS 目录联接返回 `PATH_ESCAPE`（退出码 `2`）。

## 快速运行

离线 32 项双模式自测与 5 场景故障注入演练：

```sh
python -B -O experiments/wave-recovery-drill/run_wave_recovery_drill.py \
  --selftest \
  --run-drill \
  --json-out experiments/wave-recovery-drill/results.json
```

在真实仓库或隔离工作树上锁定测试文件或测试目录（支持共置 `.test.ts` 目录锁定，不误锁同目录业务源码）、跑测并导出 `docs/21` / `scripts/validate_task.py --tree-receipt` 兼容收据：

```sh
python -B experiments/wave-recovery-drill/run_wave_recovery_drill.py \
  --lock-repo /path/to/repo \
  --lock-tests tests/test_core.py \
  --min-tests 5 \
  --lock-out /tmp/wave_lock.json \
  --json

python -B experiments/wave-recovery-drill/run_wave_recovery_drill.py \
  --verify-repo /path/to/repo \
  --lock-file /tmp/wave_lock.json \
  --test-cmd "python -B -m unittest tests/test_core.py" \
  --task-id wave-01 \
  --check-id core_unit_gate \
  --export-receipt /tmp/wave_receipt.json \
  --json
```

## 边界说明

- 演练模式在 `tempfile.TemporaryDirectory` 隔离外部临时 Git 仓库中执行，绝不修改当前宿主仓库的工作树或提交历史；实仓核验模式已通过 `bottlepy/bottle@4bf4816`、`Python-Markdown/markdown@748c156` 与 `oil-oil/oil-ui@6abfc51` 隔离工作树跨模块实测（见 [`docs/research/2026-12-17-mcp-hook-wave-recovery-and-reconcile-oss-trial.md`](../../docs/research/2026-12-17-mcp-hook-wave-recovery-and-reconcile-oss-trial.md)；**他仓采用 = 0，独立盲评未评**）。
- 本脚本验证的是**确定性防假绿门禁、收据签发与干净回退恢复机制**；同模型等预算下的真实在线 LLM 双臂对比（Arm A 原会话连续修补 vs Arm B 干净重启波次）当前标为**「未验证」**，详见 [`docs/research/2026-12-12-wave-recovery-and-false-green-drill.md`](../../docs/research/2026-12-12-wave-recovery-and-false-green-drill.md)。
