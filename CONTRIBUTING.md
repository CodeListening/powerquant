# Contributing to PowerQuant

感谢参与 PowerQuant 开发。本文档说明开发环境、代码规范、技能扩展流程、提交规则与文档分层原则。

## 开发环境

| 工具 | 版本 | 说明 |
|------|------|------|
| Python | 3.12+ | 通过 uv 管理（不直接用系统 python） |
| uv | 最新 | Python 包管理器（[安装](https://docs.astral.sh/uv/)） |
| pqds | 远程服务 | 行情数据源（运营方托管，本地仅作客户端） |

### 首次设置

```bash
git clone https://gitee.com/power-quant/powerquant.git
cd powerquant

uv sync                                # 安装依赖
cp .env.example .env                   # 复制环境模板
# 编辑 .env 填入 PQDS_API_KEY

# 验证连通
uv run python -c "from powerquant import PqdsClient; print(PqdsClient().ping())"

# pre-commit hooks（ruff / 私钥检测等）
uv tool install pre-commit             # 或 pip install pre-commit
pre-commit install
pre-commit install --hook-type pre-push
pre-commit run --all-files             # 首次全量自检
```

## 代码规范

### Python

- 工具：`ruff` (`E,W,F,I,UP`) + `ruff format`，line-length 120
- 类型注解：公开 API 必须，内部辅助函数推荐
- 测试：pytest，新功能必须带测试

```bash
uv run ruff check .
uv run ruff format --check .
uv run pytest tests/ -v
```

### 项目结构约定

```
powerquant/
├── src/powerquant/         核心库（client / config / indicators / plotting / report / stats）
├── scripts/                6 个技能对应的 CLI 入口
├── tests/                  pytest 单元 + 集成测试
├── docs/                   用户向文档（SPEC / INSTALL / SKILL-DEV / GITHUB）
├── .claude/skills/         Claude Code 技能定义（SKILL.md）
├── .claude/commands/       Claude Code 快捷命令
├── .env.example            环境变量模板
└── pyproject.toml
```

## 技能扩展流程

新增一个分析技能的步骤：

1. **核心库**：在 `src/powerquant/` 实现业务逻辑（不要把核心逻辑塞进脚本）
2. **CLI 脚本**：在 `scripts/` 加 `my_skill.py`，参数用 argparse，输出到 `output/{今天}/{...}/`
3. **SKILL.md**：在 `.claude/skills/my-skill/SKILL.md` 写 frontmatter（`name` kebab-case + `description` "Use when..." 开头）
4. **命令（可选）**：在 `.claude/commands/my-skill.md` 写快捷命令
5. **测试**：在 `tests/` 加单元测试，覆盖核心函数 + 边界情况
6. **文档**：如果是重要技能，在 `docs/SPEC.md` 的技能清单登记

详细指南见 [docs/SKILL-DEV.md](docs/SKILL-DEV.md)。

## 文档分层（强制）

PowerQuant 是公开开源项目，仓库内容必须区分「用户向」与「过程向」：

| 类别 | 位置 | 入库 | 例子 |
|------|------|------|------|
| 用户向文档 | `docs/`、`README.md`、`CLAUDE.md`、`CONTRIBUTING.md` | ✅ | 使用指南、API 参考、安装说明 |
| AI 配置 | `.claude/`（skills、commands、settings） | ✅ | skill 定义、权限白名单 |
| 开发过程 | `docs/superpowers/` | ❌ | 设计 spec、brainstorm、debug 笔记 |
| 凭证 | `.env`、`*.pem`、`*.key` | ❌ | apikey、密码、证书 |

`docs/superpowers/` 已在 `.gitignore`，永远不会进 git。

**提交前自检**：这个文件是「用户/贡献者需要看」还是「我自己开发过程用」？后者不进 git。

## 提交规范

使用 [Conventional Commits](https://www.conventionalcommits.org/)：

```
<type>(<scope>): <subject>

[可选 body 说明动机 / 关键决策]
```

**type**：`feat` 新功能 / `fix` 修复 / `refactor` 重构 / `docs` 文档 / `test` 测试 / `chore` 杂项 / `perf` 性能 / `ci` CI

**scope**（可选）：影响范围 — `client` / `skill` / `script` / `docs` / `chart` 等

**subject**：祈使句，中文或英文均可；首字母小写（英文）；不超过 72 字符

例子：
```
feat(skill): 新增 futures-arb 期货品种套利技能
fix(client): pqds 单次范围上限从 1825 修正为 1830 天
docs: 完善安装指南的 Windows 路径
chore: uv.lock 同步依赖
```

## 双镜像仓库（gitee + github）

PowerQuant 同时推 gitee（中国大陆访问）和 github（全球），保持两边同步。
推送流程、网络代理配置、PAT 认证详见 [docs/GITHUB.md](docs/GITHUB.md)。

简言之每次推送：
```bash
git push origin main && git push github main
```

## 推送前安全审查

PowerQuant 是公开仓库，每次推送前必须自检：

```bash
# API key / 密钥泄露
grep -rE "pk_[a-zA-Z0-9]{20,}|sk-[a-zA-Z0-9]{20,}" --include="*.py" --include="*.md" .

# 确认 .env 已 gitignored
git check-ignore .env && echo "OK"
```

详见 [docs/GITHUB.md](docs/GITHUB.md) 「推送前安全审查清单」章节。

## AI 协作

详见 [.claude/README.md](.claude/README.md)。简言之：
- AI 被问到与已有 skill 匹配的任务时必须先调 skill
- AI 协作产生的设计 spec / brainstorm / debug 笔记写到 `docs/superpowers/`（不入库）
- AI 修改 skill 内容后需端到端测试再 commit

## 测试

```bash
# 全量
uv run pytest tests/ -v

# 单个测试文件
uv run pytest tests/test_client.py -v

# 覆盖率
uv run pytest tests/ --cov=powerquant --cov-report=term-missing
```

新功能 PR 必须包含测试，覆盖正常路径 + 关键边界（空数据、网络异常、限流）。

## 行为准则

保持讨论聚焦技术，尊重不同意见；issue / PR 描述清晰可执行。
