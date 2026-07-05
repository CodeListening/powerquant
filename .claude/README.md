# .claude/ — AI 协作配置

本目录是 Claude Code 等 AI 协作工具的配置入口，**对外发布**（入库）。包含三类资产：

## 目录结构

```
.claude/
├── README.md           本文档 — AI 协作约定
├── settings.json       Claude Code 工具权限白名单（如需）
├── skills/             领域 skill（AI 在特定场景应主动调用）
│   ├── pqds-setup/             [底层] pqds 连接配置
│   ├── pqds-troubleshoot/      [底层] pqds 报错排查
│   ├── pqds-api/               [底层] pqds 接口规范 + Python 示例
│   ├── query-symbol/           [业务] 名称 → 代码查询
│   ├── analyze-stock/          [业务] 单股速读
│   ├── analyze-sector/         [业务] 板块扫描
│   ├── screen-stocks/          [业务] 多股排查
│   ├── pairs-cointegration/    [业务] 协整套利
│   └── futures-arb/            [业务] 期货品种套利
└── commands/           快捷命令（用户输入 /xxx 时触发）
    ├── analyze-stock.md
    ├── analyze-sector.md
    ├── futures-arb.md
    ├── pairs-cointegration.md
    ├── query-symbol.md
    └── screen-stocks.md
```

## skills 索引（两层结构）

### 底层 — pqds 客户端配置（数据 plumbing）

| Skill | 触发场景 |
|-------|---------|
| `pqds-setup` | 用户首次配置 pqds / 报 401 / 拿到新 apikey / 切换服务地址 |
| `pqds-troubleshoot` | pqds 调用失败（401/403/404/413/422/429/503）/ 返回空数据 / 限流排查 |
| `pqds-api` | 写 Python 代码调 pqds / 查接口参数与字段约束 / 决定用哪个 `PqdsClient` 方法 |

### 业务层 — 投资分析技能（基于底层之上）

| Skill | 触发场景 |
|-------|---------|
| `query-symbol` | 用户提到股票/期货名称（"茅台"、"螺纹钢主力"）需要解析到代码 |
| `analyze-stock` | 用户要"分析" / "速读"某个具体标的，需要 4 面板图 + 报告 |
| `analyze-sector` | 用户提到"板块"或"行业"，要横向对比多只股票 / 找龙头 |
| `screen-stocks` | 用户要"筛选" / "扫描"全市场，按量化条件过滤 |
| `pairs-cointegration` | 用户问"两只股票是否协整" / "能不能做配对" |
| `futures-arb` | 用户问期货套利 / 价差交易（跨期或跨品种） |

新加 skill 时在 `.claude/skills/<name>/SKILL.md` 写 frontmatter（`name` kebab-case + `description` "Use when..." 开头），并在此表登记。

## 两层之间的关系

```
[业务 skill] analyze-stock / screen-stocks / pairs-cointegration / ...
     │ 调用
     ▼
[业务脚本] scripts/*.py
     │ 调用
     ▼
[Python 库] src/powerquant/client.py (PqdsClient) / config.py / plotting.py / ...
     │ HTTP REST
     ▼
[pqds 服务] 外部依赖，独立部署
```

- **底层 skill** 教 AI 如何配置和排查 `PqdsClient` — 数据流通的基础设施
- **业务 skill** 教 AI 如何用 `scripts/*.py` 完成投资分析 — 用户最终使用的功能
- 业务 skill 通常假定底层已配好；如果业务 skill 跑不通且报 401/连接错，回到底层 skill 排查

## AI 协作原则

### 1. Skill 优先

AI 在被问到与已有 skill 匹配的任务时，**必须先调用 skill**（`Skill` 工具），不能凭训练记忆瞎编接口/字段/约束。skill 内容是从源码提取并端到端测试过的，准确性高于通用知识。

skill 失效（接口变更、字段重命名）时，应同步更新 skill 并 commit。

### 2. 文档分层（强制）

| 类别 | 位置 | 是否入库 | 例子 |
|------|------|---------|------|
| 用户向文档 | `docs/`、`README.md`、`CLAUDE.md`、`CONTRIBUTING.md` | ✅ 入库 | 使用指南、API 参考、安装说明 |
| AI 协作配置 | `.claude/` | ✅ 入库 | skill、命令、权限白名单 |
| 开发过程产物 | `docs/superpowers/` | ❌ 不入库 | 设计 spec、brainstorm 记录、debug 笔记 |
| 凭证 | `.env`、`*.pem`、`*.key` | ❌ 不入库 | apikey、密码、证书 |

**提交前自检**：「这个文件是给用户/贡献者看的，还是我自己开发过程用的？」后者不进 git。

### 3. 不要把过程产物写进仓库

设计文档、brainstorm 笔记、debug 笔记、临时规划：
- 走对话上下文（首选，不落盘）
- 必须落盘时写到 `docs/superpowers/`（已 .gitignore）

不要新建 `NOTES.md`、`PLAN.md`、`TODO.md` 之类裸文件到仓库根。

### 4. Skill 之间的引用

skill 之间用 `` `skill-name` `` 反引号引用，不写绝对路径。例如 `analyze-stock` 技能里写"如需找代码先调 `query-symbol`"，让用户/AI 能从一个 skill 跳到另一个。

### 5. 修改 skill 后

修 skill 内容（脚本参数、输出格式、判断标准）时：
1. 改 SKILL.md
2. 端到端跑一遍 `uv run python scripts/xxx.py ...` 确认工作
3. commit message 用 `docs(skill): xxx` 或 `fix(skill): xxx`

### 6. Skill 调用约定

PowerQuant 的技能都通过 `scripts/xxx.py` 调用，不直接调核心库。AI 调用流程：

```bash
# 1. 配置（首次）— 见 pqds-setup
cp .env.example .env
# 编辑 .env 填入 PQDS_API_KEY
uv run powerquant ping  # 健康检查

# 2. 调用业务技能
uv run python scripts/analyze_stock.py --symbol 600519 --exchange XSHG

# 3. 输出位置
output/{今天}/{symbol}/
├── chart.png
└── report.md
```

输出目录默认是 `output/{今天}/{...}/`，AI 应该读 `report.md` 把内容呈现给用户，并告诉用户图的位置。

### 7. 技能间协作

| 场景 | 推荐流程 |
|------|---------|
| 首次使用 powerquant | 先 `pqds-setup` 配置 → `pqds-setup` Step 5 验证 |
| 报错 401/连接拒绝 | 直接 `pqds-troubleshoot` 症状速查表 |
| 写自定义查询代码 | 先 `pqds-api` 看接口规范 → 用 `PqdsClient` 包装类 |
| 用户说"分析下茅台" | 先 `query-symbol` 解析 → 再 `analyze-stock` |
| 用户说"白酒板块龙头" | 直接 `analyze-sector` |
| 用户说"找近期最强的股票" | 直接 `screen-stocks` |
| 用户说"茅台 vs 五粮液能不能做配对" | 先 `query-symbol` 解析两个 → 再 `pairs-cointegration` |
| 用户说"螺纹钢跨期套利" | 直接 `futures-arb`，用 RB88 / RB99 主力连续 |
