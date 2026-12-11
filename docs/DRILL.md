# Drift vs Quiet：三态环向回流排查与续领演练

本文件记录 `fixtures/drift.json`、`fixtures/quiet.json` 的统计判断、出口策略、
图带保护合同，以及可复跑的真实 CLI / HTTP 操作与实测结果。全部代码仅用
Python 3.11 标准库；复跑脚本在 `scripts/`。

## 1. 统计方法（精确整轨反射检验）

状态表环向顺序为 `A → B → C → A`。相邻步按环向计号：顺环一步 `+1`
（`A→B`、`B→C`、`C→A`），逆环一步 `-1`（`A→C`、`C→B`、`B→A`），
同态步 `0`。每条完整封存轨迹是一个独立观测单位，其原始方向净贡献为
`w_i = Σ 步号`；全窗实测绝对净流为 `T = |Σ w_i|`（先按原始方向求带符号
净流，再取绝对）。

零偏流原假设下，每条完整轨迹保持内部相邻关系，可独立“保持原向 / 整条反向”，
两取向等权 `1/2`；整条反向等价于 `w_i → -w_i`。精确尾概率为

```
p = # { ε∈{±1}^n : |Σ ε_i w_i| ≥ T } / 2^n
```

实现 `flowquilt/current/flow.py` 用带符号和动态规划计数（零权重轨迹仍把
两种取向分别计数，总数恒为 `2^n`），不做蒙特卡洛、不枚举 `2^n`。清册阈值
`alpha = [1,20] = 1/20`；判定 `p <= alpha` 即告警，**等于阈值也算告警**。

### 实测两窗（16 条轨迹，每条 4 个坐标、3 个相邻步）

| 量 | `drift` | `quiet` |
|---|---|---|
| 轨迹形态 | 16 条全为 `A B C A`（顺环） | 8 条 `A C B A`（逆）+ 8 条 `A B C A`（顺），按 t00/t01 奇偶交替 |
| 每轨净贡献 | 全部 `+3` | 8 个 `-3`、8 个 `+3` |
| 带符号全窗净流 `Σw` | `+48` | `0` |
| 实测 `T` | **48** | **0** |
| 达到/超过 T 的取向数 | 2（全顺、全逆） | 65536（全部） |
| 精确概率 | `2/65536 = 1/32768 ≈ 3.052e-5` | `65536/65536 = 1/1` |
| 对 `alpha=1/20` | `1/32768 ≤ 1/20` → **alarm** | `1 > 1/20` → **quiet** |
| 票证决策 | `{method:"trace-reflection", state:"alarm", statistic:48, tail:"1/32768"}` | `{..., state:"quiet", statistic:0, tail:"1/1"}` |

完整支持分布（两窗的随机化分布形状相同，差别只在实测点落在分布的哪一端）：

```
|T*| :   0      6      12     18     24     30     36    42    48
计数 : 12870  22880  16016   8736   3640   1120    240    32     2
```

**为什么旧工作台把两窗都当平静、而新判断不同**：旧 `report` 的
`occupancy-load` 只数越迁起点，两窗都是 `{A:16,B:16,C:16}`（若按全部坐标
计，A 为 32、B/C 各 16，仍然相同）；无向越迁表每条无向边都是 16 次
（`A-B`、`B-C`、`C-A`），`compare drift quiet` 实测
`equal_occupancy=true, equal_crossings=true`。这些边际量丢弃了方向相干性：
`drift` 的 16 条请求整轨同向绕环，是值班员怀疑的“同向回流”，在零偏流反射
原假设下只有“全部同向”两种取向能达到 48，精确概率 `1/32768`，与随仓
`fixtures/remote-chart.json` 中另一柜签发的正确决策和 `statistic=48,
tail="1/32768"` 完全一致；`quiet` 的顺逆轨迹一一抵消，实测净流为 0，位于
分布正中，尾概率为 1。切包、乱序、等值重送只改变坐标入档顺序，封存摘要与
`flow` 结论不变（见 `tests/test_flow.py::test_repacking_shuffling_and_duplicates_keep_analysis`）；
缺步仍在 `seal` 的 `incomplete-trace` 拦截，同坐标冲突仍在 `spool` 回滚。

## 2. 程序决定的默认出口策略

`flowquilt/release/policy.py` 的 `directional-reflection-default`：

- 诊断 `alarm`（同向回流嫌疑，查回流需要逐请求片）→ `issue` 默认授权
  **`vault`**（现有隔离库，交逐请求轨片）；
- 诊断 `quiet`（含普通班次）→ 默认 **`chart`**（匿名群体流量交运营看板）。

一份封存窗只能有一个出口：`issue` 幂等返回既有授权，`attach` 安装异路线
票证报 `release-occupied`，`deliver` 路线与授权不符报 `release-route`
（HTTP 409）。告警窗的匿名图带仍可通过**独立进口**安装随仓正确运营件
`fixtures/remote-chart.json`（`route=chart`，roster/evidence/digest 三项
校验全部通过：roster `2ef1f0d1…`、seal `f226a961…`、ticket digest
`81dd47e0…`）获得。

回执新增纯函数 `cost`，使“交付了什么、代价多大”可核查：

- chart：`{outlet:"chart", observation_units:<参与迹数>, state_coordinates:
  legs+units, payload_bytes, per_request_clips:false}`，载荷只有
  `{traces, aggregate}`，不含轨迹 id 或成员列表；
- vault：`{outlet:"vault", observation_units:<片数>, state_coordinates:
  Σ片长, payload_bytes, per_request_clips:true}`，载荷为逐请求
  `{trace,site,states}` 片。

实测同是 drift/full 16 迹：chart 回执载荷 395 字节（regular 班次口径；
drift alpha/beta 8 迹为 292 字节），vault 16 片载荷 923 字节。

## 3. 图带守卫与跨图保护合同

`flowquilt/outfeed/contract.py` 在 chart 交付事务内、写回执之前执行：

1. 模板经 `consent.resolve` 后仍有资格的完整轨迹为空 → `empty-output`；
2. 数量 < 清册 `minimum=2` → `chart-minimum`（409）。`narrow=[t00,t01]`，
   `withdraw-one.json` 退出 `t00` 后只剩 `t01`，单发 narrow 图即被拒；
3. 跨图显式保护合同：读取本窗**已成功 chart 交付记录**中冻结的实际贡献者
   `members`（旧回执归属不变），把准备发的新图按当前资格成员计入；对每个曾
   贡献 ≥1 张图的轨迹，按其参与过的**图带集合**分桶，每个非空桶大小都必须
   `≥ minimum`，否则 `chart-contract`（409）。拒收随事务回滚，不写
   `delivery`、不留回执，模板/退样/旧交付均不变，也不拿并集外的迹补数。

### 复跑的两份独立账（同一有效运营件 `remote-chart.json`）

两账都先装同一张 chart 票，实交 `alpha`（t00–t07，8 迹，回执
`926e4fb6…`）与 `beta`（t00–t03,t08–t11，8 迹，回执 `212f5201…`）。
此时参与桶为 `{alpha,beta}={t00,t01,t02,t03}`、`{alpha}={t04..t07}`、
`{beta}={t08..t11}`，各 4 条，合同满足。

| 账 | 退样 | 发 gamma（候选 t00,t01,t04,t05,t08,t09,t12,t13） | 结果 |
|---|---|---|---|
| `contract-one` | `withdraw-one`：退 `t00` | 新 gamma 实际集合 7 条（含 `t01`，不含 `t00`） | `t01` 同时在 alpha/beta/gamma 三带 → 桶 `{alpha,beta,gamma}=[t01]` 仅 1 < 2 → **`chart-contract` 拒收**，无 gamma 回执；账内仍 2 张图 |
| `contract-pair` | `withdraw-pair`：退 `t00,t01` | 新 gamma 实际集合 6 条（t04,t05,t08,t09,t12,t13） | 三带交集桶为空（非空桶最小为 2）→ **gamma 实交 6 迹**，回执 `c6a38953…`；账内 3 张图 |

重开（CLI 每次调用本就是新进程；HTTP 另做了服务器重启）后重放原请求：
两账 `receipt drift alpha-1` 与首次交付 stdout **逐字节相同**
（`cmp` 通过），重复 `deliver` 同一 request id 幂等返回原回执，
`receipt-check` 均 `matches_frozen_release:true`。

## 4. 复现操作（真实 CLI 与 HTTP，均已实测）

```sh
cd /workspace
# 全量单测（59 条原有 + 11 条新增 = 70 OK）
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src python3 -m unittest discover -s tests

# 完整 CLI 演练：两窗诊断/对比、默认策略、vault 实交与 chart 被拒、
# narrow 单迹拒收、alpha 多迹实交、两份独立账 alpha/beta→退样→gamma、
# 重开字节级重放、demo 正常班次。产物与逐命令记录在 $WORK/transcript.log
bash scripts/drill.sh /tmp/flowquilt-drill

# 真实 HTTP（curl + 标准库 ThreadingHTTPServer，含重启重放与状态码断言）
bash scripts/http_drill.sh /tmp/flowquilt-http 23012

# 保留的普通班次入口
PYTHONPATH=src python3 -m flowquilt demo
```

手工核心 CLI 等价操作（先用 `scripts/prep_docs.py` 从夹具拆出名册/束/请求文档）：

```sh
cd /workspace
export PYTHONPATH=src
python3 -I scripts/prep_docs.py fixtures /tmp/manual-docs
W=/tmp/manual-drift
python3 -m flowquilt --reel "$W" declare @/tmp/manual-docs/drift-roster.json
python3 -m flowquilt --reel "$W" spool @/tmp/manual-docs/drift-bundle-bin-0.json
python3 -m flowquilt --reel "$W" spool @/tmp/manual-docs/drift-bundle-bin-8.json
python3 -m flowquilt --reel "$W" seal '{"window":"drift"}'
python3 -m flowquilt --reel "$W" flow drift          # 1/32768 alarm
python3 -m flowquilt --reel "$W" attach @fixtures/remote-chart.json
python3 -m flowquilt --reel "$W" withdraw @fixtures/withdraw-one.json
python3 -m flowquilt --reel "$W" deliver @/tmp/manual-docs/req-narrow-after-one.json  # exit 2 chart-minimum
python3 -m flowquilt --reel "$W" receipt drift narrow-after-one                      # 404
python3 -m flowquilt --reel "$W" deliver @/tmp/manual-docs/req-alpha-multi.json     # 200, traces=7
```

HTTP 实测关键状态码（`scripts/http_drill.sh` 输出）：

```
GET  /api/flow?window=drift                         200  decision=alarm 48 1/32768
GET  /api/flow?window=quiet                        200  decision=quiet  0  1/1
GET  /api/compare?first=drift&second=quiet        200  equal_occupancy=true equal_crossings=true
POST /api/attach  @fixtures/remote-chart.json       200  route=chart digest=81dd47e0…
POST /api/withdraw @fixtures/withdraw-one.json     200
POST /api/deliver narrow (narrow-after-one)         409 {"code":"chart-minimum",…}
GET  /api/receipt?…request=narrow-after-one         404 {"code":"not-found",…}
POST /api/deliver alpha (alpha-multi)               200  traces=7 receipt=f9cb0ce1…
POST /api/deliver vault full（chart 授权下）         409 {"code":"release-route",…}
GET  /api/receipt-check?…request=alpha-multi        200  matches_frozen_release=true
重启服务器后 GET /api/receipt alpha-multi           200  与交付回执字节相同（ASSERT OK）
```

CLI 演练汇总：`assertions passed: 8 / failed: 0`；HTTP 演练 5 条状态断言全部
`ASSERT OK` 且重启重放字节一致。运行账位于 `/tmp/flowquilt-drill/`
（`compare`、`vault`、`narrow`、`contract-one`、`contract-pair`、`regular`）
与 `/tmp/flowquilt-http/reel`，逐命令 stdout/stderr 在各自 `out/` 与
`transcript.log`。

## 5. 不变量与回归

- 运营图载荷与回执不含逐请求轨迹或成员列表；隔离轨片只存在于 vault 授权窗，
  chart 授权入口的 vault 投递被 `release-route` 拒绝，`pages?route=chart`
  只回 chart 回执。
- 拒收（`chart-minimum` / `chart-contract` / `release-route` / 参数错误）
  一律不留回执；`outfeed-ledger`、`pages`、`receipt` 三方一致。
- 旧查询与档案读取（`roster/timing/matrix/spread/slices/stripe/gaps/
  journal/register/locate/footprint/notices/…`）与 `demo/bench/fuzz` 保持可用；
  原 59 个测试全部不改语义通过，新增 11 个测试覆盖环向符号、精确概率、
  阈值等权、两窗差异、重打包等价、单迹拒收、双账合同分叉、出口隔离与策略。
