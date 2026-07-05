# GitHub 仓库管理指南

PowerQuant 采用 **双镜像仓库策略**：gitee（中国大陆访问）+ github（全球访问），保持两边同步。

## 仓库地址

- **gitee**：https://gitee.com/power-quant/powerquant.git
- **github**：https://github.com/CodeListening/powerquant.git

## Remote 配置

本地同时挂两个 remote：

```bash
git remote add origin https://gitee.com/power-quant/powerquant.git
git remote add github https://github.com/CodeListening/powerquant.git
```

查看：

```bash
git remote -v
# origin  → gitee（中国快）
# github  → github（全球）
```

---

## 推送流程

每次有新 commit，分别推两边：

```bash
git push origin main   # gitee
git push github main   # github
```

或一键推送两边：

```bash
git push origin main && git push github main
```

---

## gh CLI 安装（可选，但推荐）

GitHub 官方命令行工具，用于建仓、查 PR、管 release。

### Windows

```powershell
winget install --id GitHub.cli -e --silent --accept-package-agreements --accept-source-agreements
```

安装后路径：`C:\Program Files\GitHub CLI\gh.exe`

### 验证

```bash
gh --version
```

---

## 中国大陆网络配置（关键经验）

直连 `github.com` / `login.github.com` 经常超时或 TLS 握手失败（DPI 干扰）。
**解决方案**：仅对 `github.com` 走本地代理，其他流量（gitee / localhost / 系统其他应用）保持直连。

### Step 1：git per-host 代理（一次性配置）

```bash
git config --global http.https://github.com/.proxy http://127.0.0.1:7897
git config --global http.https://gist.github.com/.proxy http://127.0.0.1:7897
```

**作用范围**：仅 github.com / gist.github.com 的 git 操作走代理。
**不受影响**：gitee.com、localhost、其他公司内网等。

验证：

```bash
git config --global --get-regexp "^http\."
# 输出应只看到 github.com 的条目
```

取消（如不再需要）：

```bash
git config --global --unset http.https://github.com/.proxy
git config --global --unset http.https://gist.github.com/.proxy
```

### Step 2：gh CLI 认证（PAT 方式，推荐）

**重要**：浏览器 OAuth 流程（`login.github.com/login/device/code`）在中国大陆常被 DPI 切断，
会报 `TLS handshake timeout` 或 `EOF`。**直接用 PAT 方式，绕过此问题**。

#### 2.1 生成 PAT

浏览器打开：https://github.com/settings/tokens/new

- **Note**：`powerquant-push`（自定义）
- **Expiration**：30 天（或按需）
- **Scopes**：勾选 `repo`（全部）、`workflow`、`read:org`

生成后复制 `ghp_xxxx...` 字符串。

#### 2.2 用 PAT 登录 gh

**PowerShell**（代理环境变量仅本命令生效，不污染 session）：

```powershell
$env:HTTPS_PROXY="http://127.0.0.1:7897"; `
$env:HTTP_PROXY="http://127.0.0.1:7897"; `
"ghp_YOUR_TOKEN_HERE" | & "C:\Program Files\GitHub CLI\gh.exe" auth login --with-token; `
Remove-Item env:HTTPS_PROXY; `
Remove-Item env:HTTP_PROXY
```

**Bash（MSYS2/Git Bash）**：

```bash
HTTPS_PROXY=http://127.0.0.1:7897 HTTP_PROXY=http://127.0.0.1:7897 \
  echo "ghp_YOUR_TOKEN_HERE" | gh auth login --with-token
```

#### 2.3 验证

```bash
HTTPS_PROXY=http://127.0.0.1:7897 gh auth status
```

应看到 `✓ Logged in to github.com account <用户名>`。

---

## 新建 GitHub 仓库（首次推送）

如果远端仓库尚未创建：

```bash
# 在项目根目录
HTTPS_PROXY=http://127.0.0.1:7897 gh repo create CodeListening/powerquant \
  --public \
  --source=. \
  --description "Claude Code 投资分析技能包" \
  --remote=github \
  --push
```

如果远端已创建空仓库：

```bash
git remote add github https://github.com/CodeListening/powerquant.git
git push -u github main
```

---

## 推送前安全审查清单

PowerQuant 是公开开源项目，每次推送前必须确认：

### ✅ 自动扫描命令

```bash
# 1. API key / 密钥泄露
grep -rE "pk_[a-zA-Z0-9]{20,}|sk-[a-zA-Z0-9]{20,}|AKIA[0-9A-Z]{16}" --include="*.py" --include="*.md" .

# 2. 数据库 URI
grep -rE "mongodb(\+srv)?://|postgres(ql)?://|mysql://|redis://|tdengine://" .

# 3. Cookie / JWT / token
grep -riE "password|secret|cookie|jwt|rqjwt" --include="*.py" --include="*.json" .

# 4. 本地路径泄露（Windows 个人路径）
grep -rE "C:\\\\Users\\\\[a-zA-Z]+" .

# 5. 确认 .env 已 gitignored
git check-ignore .env && echo "OK: .env ignored"
```

### ✅ .gitignore 必须包含

```
.env
.env.local
output/
*.png
*.log
cookies.json
__pycache__/
```

### ✅ 作者邮箱

`git log --pretty=format:"%ae"` 暴露作者邮箱（公开后不可逆）。
如需匿名：

```bash
git config user.email "新邮箱"
git commit --amend --reset-author --no-edit
```

---

## 常见问题排查

### Q: `git push github` 报 `Connection was reset`

A: 检查代理是否在跑（`curl -x http://127.0.0.1:7897 https://github.com/`），并确认
   `git config --global http.https://github.com/.proxy` 已设置。

### Q: `gh auth login` 浏览器流程报 `EOF` 或 `TLS handshake timeout`

A: 这是 DPI 切断了 `login.github.com`。改用 PAT 方式（见上文 Step 2）。

### Q: 推送后 GitHub API 显示 `size: 0`

A: GitHub 的 `size` 字段是缓存延迟（最多几小时才更新）。真实内容是否在线，用：
   ```bash
   gh api repos/CodeListening/powerquant/contents/README.md
   ```
   能返回 JSON 就说明推送成功。

### Q: 双 remote 同步不一致

A: 推送时记得两边都推。可以加个 alias 简化：
   ```bash
   git config alias.pushall '!git push origin main && git push github main'
   # 以后用：git pushall
   ```

---

## 维护备注

- **首次公开推送时间**：2026-07-06
- **gitee 主仓 / github 镜像**：以 gitee 为权威源，github 为全球镜像
- **代理端口约定**：`7897`（Clash 默认），无密码
- **PAT 更新周期**：30 天到期前重新生成，运行 `gh auth refresh`
