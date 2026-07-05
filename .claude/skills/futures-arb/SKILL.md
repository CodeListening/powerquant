---
name: futures-arb
description: >
  Use when the user asks about futures spread/arbitrage, including calendar
  spreads (same product different month) and cross-product spreads:
  "螺纹钢跨期套利", "RB 主力和次主力价差", "螺纹 vs 热卷价差", "黄金白银比".
  Outputs spread series, percentile, Z-score, and trade signals.
---

# futures-arb — 期货品种套利

## 何时触发

- 用户提到期货套利 / 价差交易
- **跨期**：同品种不同月份（RB主力 vs RB次主力）
- **跨品种**：相关品种（螺纹 vs 热卷、黄金 vs 白银、豆粕 vs 菜粕）
- 用户问"XX 和 XX 的价差" / "比值"

## 工作流

### 跨期套利（同品种不同月份）

```bash
uv run python scripts/futures_arb.py \
  --y RB88.SHFE \
  --x RB99.SHFE \
  --days 120 \
  --threshold 2.0
```

注意：主力连续合约用 `88` 后缀（如 RB88），次主力用 `99`，具体月份用 `2601` 等。

### 跨品种套利

```bash
# 螺纹 vs 热卷
uv run python scripts/futures_arb.py \
  --y RB88.SHFE \
  --x HC88.SHFE \
  --days 90

# 黄金白银比（ratio 模式）
uv run python scripts/futures_arb.py \
  --y AU88.SHFE \
  --x AG88.SHFE \
  --mode ratio \
  --days 180
```

参数：
- `--y` `--x` — 标的（必填）
- `--exchange SHFE` — 共同交易所（y/x 都没后缀时用）
- `--y-exchange` / `--x-exchange` — 跨交易所时分别指定
- `--days 120` — 回看天数
- `--threshold 2.0` — Z-score 阈值
- `--mode auto|spread|ratio` — 默认 auto：同品种用 spread，跨品种用 ratio

## 输出

```
output/{今天}/futures_{Y}_{X}/
├── spread.png    # 价差 + Z-score 双面板
└── report.md
```

报告关键字段：
- **价差类型** — spread（差）或 ratio（比）
- **最新价差** + **历史分位**
- **Z-score** — 标准化偏离度
- **±Nσ 阈值** — 开仓线

## 常见套利对

| 类型 | 配对 | 说明 |
|------|------|------|
| 钢厂利润 | 螺纹 RB / 铁矿 I / 焦炭 J | 钢厂利润 = 螺纹 − 1.6 矿 − 0.5 焦 |
| 油粕比 | 豆油 Y / 豆粕 M | 压榨产业链 |
| 金银比 | 黄金 AU / 白银 AG | 经典避险/工业对 |
| 塑化对 | PP / 塑料 L | 同产业链 |
| 跨期 | RB88 / RB99 | 主力 vs 次主力 |

## 实操注意

- **升贴水**：跨期看升贴水结构（近月高于远月 = backwardation）
- **保证金**：套利双边占保，但通常单边豁免
- **流动性**：远月合约流动性差，注意滑点
- **季节性**：农产品、能源品种有强季节性，参考历史同期
