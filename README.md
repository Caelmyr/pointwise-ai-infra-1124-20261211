# Flowquilt 路由观察台

## 本机 Python 测试与 CLI

```sh
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src python3 -m unittest discover -s tests -v
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src pytest -q -p no:cacheprovider  # 任选已有 pytest 环境
PYTHONPATH=src python3 -m flowquilt demo
PYTHONPATH=src python3 -m flowquilt bench --count 1024 --rounds 5
PYTHONPATH=src python3 -m flowquilt fuzz --seed 163 --rounds 32
```

Python 3.11 标准库。`demo` 实际发一张运营图带。`bench` 测量观察汇总的时延、吞吐和峰值内存。`fuzz` 对照整轨、重排分段和重传。可以用同一运行柜重开后读回日志。

```sh
export PYTHONPATH=src
python3 -m flowquilt --reel working demo
python3 -m flowquilt --reel working receipt regular morning
python3 -m flowquilt --reel working serve --port 23011
```

`fixtures/drift.json` 和 `quiet.json` 的 `roster` 发到 `declare`，`bundles` 元素逐个发到 `spool`。用 `{"window":"drift"}` 或 `{"window":"quiet"}` 封存。`remote-chart.json` 是另一柜导来的授权单，与 `drift` 的同轨完整档案配套。写入支持内联 JSON、`@文件` 或 `-` 标准输入。[接口](docs/HTTP.md) 和 [数据](docs/SPEC.md) 列出细节。

三态环向的精确整轨反射检验见 `flow` 查询（CLI：`python3 -m flowquilt --reel working flow drift`；HTTP：`GET /api/flow?window=drift`）：`drift` 为 alarm（实测绝对净流 48，精确尾概率 `1/32768`，阈值 `alpha=1/20`，相等也告警），`quiet` 为 quiet（净流 0，尾概率 1）；两窗占用与无向越迁表相同。默认出口策略对 alarm 选 `vault`（逐请求轨片入隔离库）、对 quiet 选 `chart`（匿名群体图带交看板）。chart 实发由 `chart-minimum` 与跨图 `chart-contract` 两道守卫保护，拒收不留回执。完整排查、双账续领与真实 CLI/HTTP 实测见 [docs/DRILL.md](docs/DRILL.md)，可复跑：

```sh
bash scripts/drill.sh /tmp/flowquilt-drill
bash scripts/http_drill.sh /tmp/flowquilt-http 23012
```

## 可选 Docker Compose 部署

```sh
docker compose up --build
```
