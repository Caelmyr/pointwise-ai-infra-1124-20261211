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
| `roster`、`timing`、`gaps`、`report`、`spread`、`release`、`outlets`、`consent`、`count` | `window` |
| `cohort`、`eligible`、`recount` | `window`、`group` |
| `bundle`、`stripe`、`notice`、`receipt` | `window` 及 `bundle`、`trace`、`notice` 或 `request` |
| `pages` | `window`，可选 `route` 和 `limit` |
| `notices` | `window`，可选 `limit` |
| `marks` | `window`，可选 `site`、`limit`、`after` |
| `ready` | `window`、`group`、`route` |
| `compare` | `first`、`second` |
| `journal` | `window`，可选 `after`、`limit` |

本机工作台接口用于管理柜台。正式交付件内容由 `deliver` 或 `receipt` 返回。

补充查询 `matrix`、`sources`、`carry`、`withdrawal-timeline`、`outfeed-ledger`、`register` 使用 `window`。`slices` 可加 `count` 和 `group`。`footprint` 另取 `trace`，`receipt-check` 另取 `request`，`locate` 另取 `action` 和 `identity`。
