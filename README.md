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

## 可选 Docker Compose 部署

```sh
docker compose up --build
```
