# 自定义技能开发指南

PowerQuant 的核心库 `src/powerquant/` 是个完整 Python 包，可以 import 使用。
你可以基于它快速开发自己的分析技能。

---

## 技能结构

一个技能由 3 部分组成：

```
.claude/skills/my-skill/SKILL.md   # 触发条件 + 工作流（YAML frontmatter + Markdown）
.claude/commands/my-skill.md       # （可选）快捷命令
scripts/my_script.py               # Python 实现
```

---

## 1. 写 SKILL.md

```markdown
---
name: my-skill
description: >
  Use when the user asks to ... (一句话描述触发条件，让 Claude 知道何时调用)
---

# my-skill — 一句话标题

## 何时触发

- 用户说 "..."
- 用户问 "..."

## 工作流

​```bash
uv run python scripts/my_script.py --symbol 600519
​```

## 参数说明

...

## 输出格式

...
```

### description 关键

`description` 字段是 Claude 决定是否调用此技能的依据。要写：

- ✅ **触发场景**："Use when the user asks to..."
- ✅ **关键词**：包含用户可能用的词
- ❌ 不要写实现细节
- ❌ 不要写"这是一个有用的工具"

对比：

```
❌ "分析股票的工具"
✅ "Use when the user asks to analyze a specific stock for a quick read,
    like '看看茅台' or '分析下 600519'. Generates 4-panel chart + signals."
```

---

## 2. 写脚本

### 简单例子：只读 K 线 + 输出

```python
"""my-script — 自定义分析示例。"""
from __future__ import annotations
import argparse
import sys
from datetime import date, timedelta
from typing import Sequence

from powerquant.client import PqdsClient
from powerquant.exceptions import PowerQuantError
from powerquant.indicators import ma, rsi
from powerquant.report import Report, save_report, symbol_output_dir


def main(argv: Sequence[str] | None = None) -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--symbol", required=True)
    p.add_argument("--exchange", required=True)
    p.add_argument("--days", type=int, default=60)
    args = p.parse_args(argv)

    end = date.today()
    start = end - timedelta(days=args.days * 2)

    try:
        with PqdsClient() as client:
            df = client.get_bars(args.symbol, args.exchange, start, end, adjust="pre")
    except PowerQuantError as e:
        print(f"❌ {e}", file=sys.stderr)
        return 2

    if df.empty:
        print("无数据", file=sys.stderr)
        return 1

    close = df["close"]
    rep = Report(title=f"{args.symbol} 自定义分析")
    s = rep.section("指标")
    s.add_kv("最新收盘", float(close.iloc[-1]), fmt="{:.2f}")
    if len(close) >= 20:
        s.add_kv("MA20", float(ma(close, 20).iloc[-1]), fmt="{:.2f}")
        s.add_kv("RSI(14)", float(rsi(close, 14).iloc[-1]), fmt="{:.1f}")

    out_dir = symbol_output_dir(f"{args.symbol}.{args.exchange}")
    md_path = save_report(rep, out_dir)
    print(f"✅ 报告：{md_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
```

### 用核心库

```python
from powerquant.client import PqdsClient
from powerquant.indicators import ma, ema, macd, rsi, bollinger, atr, volatility
from powerquant.stats import cointegration_test, zscore, spread, bollinger_threshold
from powerquant.plotting import four_panel_chart, spread_chart, rank_barh, apply_theme
from powerquant.report import Report, ReportSection, save_report, symbol_output_dir
from powerquant.exceptions import PowerQuantError, ConfigError, NetworkError, DataError, ComputeError
```

---

## 3. 错误处理约定

所有 PowerQuant 异常都继承 `PowerQuantError`。统一捕获模式：

```python
try:
    with PqdsClient() as client:
        # ...
except PowerQuantError as e:
    print(f"❌ {e}", file=sys.stderr)
    return 2
```

子类：
- `ConfigError` — 配置问题（API key 等）
- `NetworkError` — 网络问题（超时、5xx、限流）
- `DataError` — 数据问题（404、空数据）
- `ComputeError` — 计算问题（数据不足、奇异矩阵）

---

## 4. 输出约定

每个技能应该：

1. **生成 Markdown 报告** — 用 `Report` 类
2. **生成图表（如有视觉内容）** — 用 `plotting` 模块
3. **落到 `output/{date}/{key}/`** — 用 `symbol_output_dir()`
4. **打印摘要到 stdout** — 让 Claude 知道发生了什么

```python
out_dir = symbol_output_dir(symbol_id)  # output/2024-01-01/600519.XSHG/
chart_path = four_panel_chart(df, output_path=out_dir / "chart.png")
md_path = save_report(rep, out_dir)
print(f"✅ 报告：{md_path}")
```

---

## 5. 测试

参考 `tests/test_*.py`。核心库已 100% 覆盖。

自定义脚本建议加集成测试，mock `PqdsClient`：

```python
def test_my_script(sample_bars_df):
    # 用 sample_bars_df fixture
    ...
```

---

## 6. 添加快捷命令

在 `.claude/commands/my-skill.md`：

```markdown
---
description: 一句话描述
argument-hint: <参数提示>
---

执行 my-skill：$1

​```bash
uv run python scripts/my_script.py --symbol "$1"
​```
```

之后用户可以 `/my-skill 600519` 触发。

---

## 7. 实战案例：加一个"动量筛选"技能

需求：找近 5 日涨幅 Top 10 且 RSI 在 40-60 的股票。

步骤：

1. **新建脚本** `scripts/momentum_screen.py`
2. **新建技能** `.claude/skills/momentum-screen/SKILL.md`
3. **新建命令** `.claude/commands/momentum-screen.md`

技能 description：

```yaml
description: >
  Use when the user asks for momentum stocks: "找强势股",
  "近期涨得最好的", "动量筛选". Returns Top N stocks by 5-day return
  filtered by RSI range.
```

脚本主体：

```python
# 复用 screen_stocks.py 的逻辑，加 RSI 过滤
# 完整代码：见 scripts/screen_stocks.py 参考
```

---

## 关键原则

- **单一职责**：一个技能解决一类问题
- **可组合**：技能之间可串联（query → analyze → screen）
- **幂等**：同样输入应得到同样输出（除非数据更新）
- **优雅失败**：所有错误用 `PowerQuantError`，给出可操作的提示
- **充分利用核心库**：不要重复造轮子
