# 接口

`GET /healthz` 检查服务，`GET /routes` 查看具体端点。在 `/api/` 后填写与 CLI 一致的命令。未知资源 404，输入格式错误 400，业务冲突 409。错误用 `code` 和 `message` 表示。

| POST 名称 | 请求字段 |
|---|---|
| `declare` | 窗口清册，参见 `fixtures` |
| `spool` | `window`、`bundle`、`pieces`，每片带 `trace`、`start` 和 `states` |
| `seal`、`issue` | `window` |
| `attach` | `window`、`ticket` |
| `withdraw` | `window`、`notice`、`members`、`reason` |
| `deliver` | `window`、`group`、`route`、`request` |

| GET 名称 | 查询字段 |
|---|---|
| `roster`、`timing`、`gaps`、`report`、`flow`、`spread`、`release`、`outlets`、`consent`、`count` | `window` |
| `cohort`、`eligible`、`recount` | `window`、`group` |
| `bundle`、`stripe`、`notice`、`receipt` | `window` 及 `bundle`、`trace`、`notice` 或 `request` |
| `pages` | `window`，可选 `route` 和 `limit` |
| `notices` | `window`，可选 `limit` |
| `marks` | `window`，可选 `site`、`limit`、`after` |
| `ready` | `window`、`group`、`route` |
| `compare` | `first`、`second` |
| `journal` | `window`，可选 `after`、`limit` |

本机工作台接口用于管理柜台。正式交付件内容由 `deliver` 或 `receipt` 返回。

`flow` 返回三态环向的精确整轨反射检验：每条完整轨迹的环向净贡献、全窗实测绝对净流、`2**n` 种等权整轨反向取向的完整支持分布、达到或超过实测值的精确概率（约分分数与原始计数）以及按清册 `alpha`（`tail <= alpha`，相等也告警）给出的 `alarm`/`quiet` 结论。`report` 的 `decision` 即同一检验的票证兼容摘要 `{method, state, statistic, tail}`，`report.flow` 为完整核查件。

图带交付现在执行两道柜台守卫（仅 `route=chart`）：

- `chart-minimum`（409）：模板中仍有退样资格的完整轨迹少于清册 `minimum`（`narrow` 退出一人后只剩一条即此拒）；
- `chart-contract`（409）：连同待发新图，按轨迹参与过的图带集合分桶后，任一非空桶不足 `minimum`。

拒收在同一事务内回滚，不写 `delivery`、不产生回执；随后 `receipt` 查该请求为 404。成功回执额外带 `cost`（`outlet`、`observation_units`、`state_coordinates`、`payload_bytes`、`per_request_clips`），使两个出口的交付粒度与代价可从回执核对。

补充查询 `matrix`、`sources`、`carry`、`withdrawal-timeline`、`outfeed-ledger`、`register` 使用 `window`。`slices` 可加 `count` 和 `group`。`footprint` 另取 `trace`，`receipt-check` 另取 `request`，`locate` 另取 `action` 和 `identity`。
