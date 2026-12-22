# Playwright CLI vs MCP 令牌预算与 Test Agent Healer 反假绿离线门禁

> 关联文档：[23 · 前端与浏览器验证](../../docs/23-browser-verification.md)、[04 · MCP](../../docs/04-mcp.md)、[一手核查记录](../../docs/research/2026-12-12-playwright-cli-mcp-and-healer-audit.md)

## 解决什么读者问题

1. **纠偏“MCP 必然比 CLI 贵 4 倍”的过时传闻**：自 `@playwright/mcp@0.0.69`（2026-03-30）改为文件链接返回快照后，真正拉开 ~370× 令牌差距的是**是否读整页快照**与**是否开启延迟工具加载 / 误载入 3.8K–6K 的 CLI Skill**。
2. **拦截 Playwright Test Agents Healer 假绿掩盖真 Bug**：放行纯定位器自愈（如按钮文案 `Apply` → `Redeem`），阻断新增 `test.skip`/`test.fixme`、净删 `expect(...)`、把 `toHaveText` 弱化为 `toBeVisible`、篡改金额/数值预期、删除 `pageerror` 监听或用空 `catch` 吞掉断言。

## 快速运行（零第三方依赖，仅需 Python 3）

```bash
# 1. 运行 20 项内置正反/边界自测（兼容 python -O）
python experiments/browser-verify-token-and-healer-gate/check_browser_verify_gate.py --selftest
python -O experiments/browser-verify-token-and-healer-gate/check_browser_verify_gate.py --selftest

# 2. 对比 4 种策略在 12 步会话下的峰值上下文与重放复利 token
python experiments/browser-verify-token-and-healer-gate/check_browser_verify_gate.py --budget --steps 12

# 3. 审计当前 PR Diff 中的 Healer 改动（命中 BLOCK 返回退出码 1）
git diff origin/main...HEAD -- tests/ > pr.diff
python experiments/browser-verify-token-and-healer-gate/check_browser_verify_gate.py --audit-diff pr.diff

# 4. 审计 .mcp.json 是否存在旧版 0.0.68 / --caps all / 缺 --isolated 膨胀陷阱
python experiments/browser-verify-token-and-healer-gate/check_browser_verify_gate.py --audit-mcp-config .mcp.json
```

## 适用边界与未验证项

- 本脚本为**离线静态审计与算术模型**，不替代真实浏览器执行与人工对照 `specs/` 业务规格评审。
- 在线云端 LLM 实跑账单与生产环境 Healer 误修率标为 **「未验证」**。
