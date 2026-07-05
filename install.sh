#!/usr/bin/env bash
# PowerQuant 一键安装脚本
# 检测环境、安装依赖、注册技能到 Claude Code

set -e

GREEN='\033[0;32m'
RED='\033[0;31m'
YELLOW='\033[0;33m'
BLUE='\033[0;34m'
NC='\033[0m'

info()  { echo -e "${BLUE}[INFO]${NC} $*"; }
ok()    { echo -e "${GREEN}[OK]${NC} $*"; }
warn()  { echo -e "${YELLOW}[WARN]${NC} $*"; }
err()   { echo -e "${RED}[ERR]${NC} $*" >&2; }

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$PROJECT_ROOT"

info "PowerQuant 安装开始（$PROJECT_ROOT）"
echo ""

# ---------------- 1. uv ----------------
info "检查 uv..."
if ! command -v uv &> /dev/null; then
    err "未找到 uv。请先安装："
    echo "  macOS/Linux:  curl -LsSf https://astral.sh/uv/install.sh | sh"
    echo "  Windows:      irm https://astral.sh/uv/install.ps1 | iex"
    exit 1
fi
ok "uv 已装：$(uv --version)"

# ---------------- 2. Python ----------------
info "检查 Python..."
UV_PYTHON=$(uv python find 3.12 2>/dev/null || true)
if [ -z "$UV_PYTHON" ]; then
    warn "未找到 Python 3.12，尝试下载..."
    uv python install 3.12
fi
ok "Python: $(uv python find 3.12)"

# ---------------- 3. 依赖 ----------------
info "安装依赖（uv sync）..."
uv sync
ok "依赖已安装"

# ---------------- 4. .env ----------------
info "检查 .env..."
if [ ! -f ".env" ]; then
    if [ -f ".env.example" ]; then
        cp .env.example .env
        warn "已从 .env.example 创建 .env。请编辑填入 PQDS_API_KEY 后重新运行此脚本。"
        exit 0
    else
        err ".env 不存在，且找不到 .env.example 模板"
        exit 1
    fi
fi

# 校验 .env 里有真实的 key
if grep -q "^PQDS_API_KEY=pk_xxx" .env 2>/dev/null; then
    warn ".env 中的 PQDS_API_KEY 还是占位符 pk_xxx。请填入实际 key 后重新运行。"
    exit 0
fi
ok ".env 已配置"

# ---------------- 5. 测试 pqds 连通 ----------------
info "测试 pqds 可达性..."
if uv run powerquant ping 2>/dev/null; then
    ok "pqds 可达"
else
    warn "pqds 连接失败。可能原因："
    echo "  - API key 无效"
    echo "  - PQDS_BASE_URL 错误"
    echo "  - 网络问题"
    echo "  继续注册技能，但建议先解决连接问题。"
fi
echo ""

# ---------------- 6. 注册技能 ----------------
info "注册技能到 Claude Code..."

CLAUDE_DIR="${CLAUDE_DIR:-$HOME/.claude}"
SKILLS_SRC="$PROJECT_ROOT/.claude/skills"
COMMANDS_SRC="$PROJECT_ROOT/.claude/commands"

mkdir -p "$CLAUDE_DIR/skills" "$CLAUDE_DIR/commands"

# 注册每个技能：建立软链
register_dir() {
    local src="$1"
    local dst_root="$2"
    local kind="$3"

    if [ ! -d "$src" ]; then
        warn "$src 不存在，跳过"
        return
    fi

    for item in "$src"/*; do
        [ -e "$item" ] || continue
        local name=$(basename "$item")
        local dst="$dst_root/$name"
        if [ -L "$dst" ] || [ -e "$dst" ]; then
            rm -f "$dst"
        fi
        # Windows MSYS2 软链可能需要 MSYS=winsymlinks:nativestrict
        # 用 cp 兼容性更好
        cp -r "$item" "$dst"
        ok "$kind: $name"
    done
}

register_dir "$SKILLS_SRC" "$CLAUDE_DIR/skills" "skill"
register_dir "$COMMANDS_SRC" "$CLAUDE_DIR/commands" "command"

echo ""
ok "✅ 安装完成！"
echo ""
info "下一步："
echo "  1. 启动 Claude Code：claude"
echo "  2. 试试：分析下茅台"
echo "  3. 或用命令：/analyze-stock 600519"
echo ""
echo "完整文档：docs/INSTALL.md"
