# 29 Muse 能力刷新（2026-12-15）

> 只读复核，不改代码、不新增功能。对应 `muse_capability_probe.py --all --timeout 12`
> 的输出 `tools/muse_probe_out/matrix_20261215.json` / `matrix_20261215.md`。
> 基线：`docs/18-muse-capability-map.md` 附录 B（2026-12-14）与 `docs/internal/20f-reverse-findings.md`。

## 1. 16 方法 × 3 账号只读矩阵

| 账号 | handle | ok | forbidden | 备注 |
|---|---|---|---:|---:|---|
| 1 | muse | 14 | 2 | email_not_enabled 403；whatsapp 403 |
| 2 | muse1 | 14 | 2 | email_not_enabled 403；whatsapp 403 |
| 3 | as1 | 15 | 1 | 仅 whatsapp 403；email.mailbox.get ok |

- 与 12-14 基线逐格一致：16 方法 × 3 账号无漂移。
- `browser.debug_access.get` 三账号仍 `{"allowed": false}`（1 key）。
- `computer.context` 三账号 ok；agent 3 有 2 条 tasks，其余 0。
- `voice.catalog` 三账号 ok；agent 3 多 `current` 键（文档已注明）。
- `email.mailbox.get` 账号 1/2 的 403 是 `email_not_enabled` 门控；账号 3 7 keys 正常。

## 2. 全量路由静态覆盖（估算）

`muse_cli/routes.json` 共 **457** 个 method 名。把 method 字符串字面量在 `backend/app`
源码中做精确匹配：**183 命中 / 274 未命中**（20/91 个域名全覆盖）。
这只是静态下界，含注释/测试里的字符串，不代表真实已接。

缺口最大的 10 个域（未命中/总数）：

| 域 | 未命中 | 代表性方法 |
|---|---:|---|
| peers | 39 | peers.connections.list / peers.activity.list / peers.avatar |
| spaces | 17 | spaces.audience.get / spaces.save / spaces.share.status |
| voice | 16 | voice.calls.join / voice.pipeline_profiles / voice.s2s_prompts |
| shared_agents | 15 | shared_agents.list / shared_agents.create / shared_agents.detail |
| peerSpaces | 14 | peerSpaces.get / peerSpaces.members / peerSpaces.post |
| feed | 12 | feed.infinite / feed.prompt.get / feed.unit.reaction |
| connectors | 10 | connectors.connect / connectors.get / connectors.webhook_setup_start |
| egress | 9 | egress.approval / egress.permissions.active.update |
| onboarding | 9 | onboarding.*（全部） |
| credentials | 8 | credentials.capture / credentials.catalog.details |

## 3. 直接可复用的「已验真机」增量

- 只读探针 16 项无回退（上表）。
- 20f 已有真机证据：`node.list` 18 键、`nodes.sync`、`library.fs.search`、`memory.search`、
  `connectors.list`、`voice.catalog`（total/offset）、`feed.*`、`spaces.*` 部分。
- `voice.catalog` 分页字段：顶层 `limit, offset, total, voices`，agent 3 还有 `current`
  → 前端 voice 选择器必须按 `total` 分页，不能一次拉完。
- 账号级门控一致：email 仅 as1 开，WhatsApp 全 403，browser debug 全 false。

## 4. 只读复核的候选（未实现，不代表本轮改动）

1. `connectors.list`（本次耗时 1377ms，明显慢于其它 200ms 级调用）值得继续看服务端缓存。
2. peers 39 条全未接：先只读验证 `peers.status` 的 `allowed_operations` 与 `availability`，
   不碰 `peers.disconnect` / `peers.reset_conversation` 等写面。
3. spaces 的 `owned/saved` 读列表；`shared_agents.list/detail` 只读两三个。
4. egress 的 `approval` 只读查询（`egress.approval.decide` 是写，禁止）。
5. credentials/email 的其余只读入口先看门控（email 仅 as1 开，账号 1/2 是 403 门控）。

> 约束：`docs/18` §5.1–5.3 的写面一律不在本轮只读探测范围；所有新增候选都需先确认
> 账号级门控（403 不是故障）再进入实现。`voice.catalog` 分页已在之前的「2/3/5」轮
> 做过（VoiceCatalogPane 使用 limit/offset/total），本轮不再列为缺口。
