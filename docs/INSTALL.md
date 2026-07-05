# PowerQuant 安装指南

## 系统要求

- **Python**：3.12 或更高
- **uv**：最新版（包管理器）
- **OS**：Windows 10+ / macOS 11+ / Ubuntu 22.04+
- **磁盘**：约 500 MB（含依赖）
- **网络**：能访问 pqds 服务地址

---

## 1. 安装 uv

如果还没有 uv：

### Windows (PowerShell)

```powershell
irm https://astral.sh/uv/install.ps1 | iex
```

### macOS / Linux

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
```

验证：

```bash
uv --version
```

---

## 2. 克隆项目

```bash
git clone https://gitee.com/power-quant/powerquant.git
cd powerquant
```

---

## 3. 安装依赖

```bash
uv sync
```

这会创建 `.venv/` 并安装所有依赖（pandas / numpy / statsmodels / matplotlib / httpx 等）。

---

## 4. 配置 API key

```bash
cp .env.example .env
```

编辑 `.env`：

```dotenv
PQDS_API_KEY=pk_xxxxxxxxxxxxxxxx
PQDS_BASE_URL=https://your-pqds-host/api/v1
PQDS_TIMEOUT=30
PQDS_MAX_RETRIES=3
```

> ⚠️ **API key 是付费凭证，请勿提交 `.env` 到 git。** 项目已在 `.gitignore` 中排除。

---

## 5. 验证连接

```bash
uv run powerquant ping
```

期望输出：

```
✅ pqds 可达
  user: your-account
  plan: pro
  ...
```

如果失败，看 [常见问题](../README.md#-常见问题)。

---

## 6. 注册技能到 Claude Code

### 选项 A：用 install.sh（推荐）

```bash
./install.sh
```

脚本会自动检测：
- uv 已装
- Python 3.12+
- pqds 可达
- Claude Code 配置路径

并把 `.claude/` 软链到 `~/.claude/`。

### 选项 B：手动注册

在 `~/.claude/settings.json` 增加：

```json
{
  "plugins": [
    "/path/to/powerquant/.claude"
  ]
}
```

或把 `powerquant/.claude/skills/*` 复制到 `~/.claude/skills/`。

---

## 7. 在 Claude Code 中使用

启动 Claude Code：

```bash
claude
```

然后直接对话：

```
> 帮我分析下 600519
> 白酒板块谁最强
```

或用快捷命令：

```
/analyze-stock 600519
```

---

## 故障排除

### `PQDS_API_KEY` 缺失

错误：

```
ConfigError: PQDS_API_KEY 未配置...
```

解决：编辑 `.env`，填入 key。

### 连接超时

错误：

```
NetworkError: 无法连接 pqds
```

排查：
1. 确认 `PQDS_BASE_URL` 正确
2. 用 `curl` 测试：`curl -H "X-API-Key: pk_xxx" $PQDS_BASE_URL/me`
3. 检查公司代理是否拦截

### 限流（429）

PowerQuant 会自动重试。如果持续：

- 看 `X-RateLimit-Remaining` 头还剩多少
- 联系运营方提升配额

### matplotlib 中文乱码

PowerQuant 自动探测中文字体。Linux 服务器若没有，安装：

```bash
sudo apt install fonts-wqy-zenhei fonts-noto-cjk
```

然后清缓存：

```bash
rm -rf ~/.cache/matplotlib
```

---

## 升级

```bash
git pull
uv sync
```

如果 schema 有变化（罕见），会通过 CHANGELOG 提示。
