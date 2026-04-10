#!/bin/bash

# ====================================
#   智能问数系统 - 启动脚本
#   自动检测并创建虚拟环境
# ====================================

set -e

# 颜色定义
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

echo ""
echo "===================================="
echo "   智能问数系统 - 启动中"
echo "===================================="
echo ""

# 获取脚本所在目录
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
PROJECT_ROOT="$SCRIPT_DIR"
cd "$PROJECT_ROOT" || {
    echo -e "${RED}[错误] 无法进入项目目录${NC}"
    exit 1
}

# 虚拟环境目录
VENV_DIR="$PROJECT_ROOT/venv"

# ====================================
# 步骤1: 检测Python环境
# ====================================
echo -e "${YELLOW}[步骤1/5] 检查Python环境...${NC}"

if ! command -v python3 &> /dev/null; then
    echo -e "${RED}[错误] 未找到Python，请先安装 Python 3.10+${NC}"
    echo ""
    echo "请从以下地址下载安装Python:"
    echo "   https://www.python.org/downloads/"
    echo ""
    exit 1
fi

PY_VERSION=$(python3 --version)
echo -e "       ${PY_VERSION}"
echo -e "${GREEN}[OK] Python环境检测通过${NC}"

# ====================================
# 步骤2: 检测并创建虚拟环境
# ====================================
echo ""
echo -e "${YELLOW}[步骤2/5] 检查虚拟环境...${NC}"

if [ -d "$VENV_DIR" ] && [ -f "$VENV_DIR/bin/activate" ]; then
    echo -e "       发现已有虚拟环境"
    NEED_CREATE=0
else
    echo -e "       未发现虚拟环境，正在创建..."
    NEED_CREATE=1
fi

if [ "$NEED_CREATE" == "1" ]; then
    echo -e "       正在创建虚拟环境 (venv)..."
    python3 -m venv "$VENV_DIR"
    if [ $? -ne 0 ]; then
        echo -e "${RED}[错误] 虚拟环境创建失败${NC}"
        exit 1
    fi
    echo -e "${GREEN}[OK] 虚拟环境创建成功${NC}"
else
    echo -e "${GREEN}[OK] 使用已有虚拟环境${NC}"
fi

# ====================================
# 步骤3: 激活虚拟环境
# ====================================
echo ""
echo -e "${YELLOW}[步骤3/5] 激活虚拟环境...${NC}"

source "$VENV_DIR/bin/activate"

if [ $? -ne 0 ]; then
    echo -e "${RED}[错误] 虚拟环境激活失败${NC}"
    exit 1
fi
echo -e "${GREEN}[OK] 虚拟环境已激活${NC}"

# ====================================
# 步骤4: 检查并安装依赖
# ====================================
echo ""
echo -e "${YELLOW}[步骤4/5] 检查依赖...${NC}"

if ! python -c "import streamlit" &> /dev/null; then
    echo -e "       发现未安装的依赖，正在安装..."
    pip install --upgrade pip
    pip install -r "$PROJECT_ROOT/requirements.txt"
    if [ $? -ne 0 ]; then
        echo -e "${RED}[错误] 依赖安装失败${NC}"
        echo ""
        echo "请手动运行以下命令:"
        echo "   pip install -r requirements.txt"
        exit 1
    fi
    echo -e "${GREEN}[OK] 依赖安装完成${NC}"
else
    echo -e "${GREEN}[OK] 依赖已安装${NC}"
fi

# ====================================
# 步骤5: 检查llama-cpp-python
# ====================================
echo ""
echo -e "${YELLOW}[步骤5/5] 检查llama-cpp-python...${NC}"

if ! python -c "import llama_cpp" &> /dev/null; then
    echo -e "${YELLOW}[提示] llama-cpp-python 未安装${NC}"
    echo "       如需运行GGUF模型，请运行:"
    echo "       pip install llama-cpp-python"
    echo ""
    echo "       如需GPU支持，请参考:"
    echo "       https://github.com/abetlen/llama-cpp-python#supported-backends"
    echo ""
else
    echo -e "${GREEN}[OK] llama-cpp-python 已安装${NC}"
fi

# ====================================
# 启动Streamlit
# ====================================
echo ""
echo "===================================="
echo "   环境准备完成，正在启动..."
echo "===================================="
echo ""
echo -e "   访问地址: ${GREEN}http://localhost:8501${NC}"
echo "   按 Ctrl+C 停止服务"
echo ""

# 启动Streamlit
streamlit run "$PROJECT_ROOT/app.py" --server.port 8501 --server.headless true