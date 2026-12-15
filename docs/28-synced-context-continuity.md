# 28 · Synced 群聊上下文连续性修复

## 根因

`prompting._build_prompt` 的 synced 分支此前只调用 `_synced_group_prompt`，仅发送
「频道标签 + 当前消息」，完全跳过 `_format_recent` 里的阶段摘要、长期规则和队友消息，
也没有最近消息窗口。结果是 Muse 官方里的 Agent 只看得到当前一句，容易复读旧话题。
2026-12-15 `#general` #408–#413 的「谁连接着我的 github」—「？」事故即此问题。

## 修复

- 新增 `_recent_messages_block`：取 `tier3` 最近 8 条有效消息（排除 trigger / system /
  secret_receipt），输出 `【最近群聊上下文】`。
- synced 群聊 prompt 追加 `_format_recent`（阶段摘要 + 频道长期规则 + 期间队友新消息）
  与 `_recent_messages_block`，再接讨论块与个人记忆；DM 与 task 分支保持原样。

## 验证

- `test_v14_slim_prompt_and_hubctl.py` 覆盖：synced 群聊带摘要/长期规则/最近窗口；
  self 最后发言时，窗口仍包含自己之前的消息。
- `test_ux_optimizations.py` 更新 synced 群聊预期。
- 全量 `pytest -q` 通过。
