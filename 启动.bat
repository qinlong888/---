@echo off
chcp 65001 >nul 2>&1
title 智能问数系统

echo ========================================
echo   智能问数系统 - 启动脚本
echo ========================================
echo.

:: 第1步：检查Python
python --version >nul 2>&1
if %errorlevel% neq 0 (
    echo [错误] 未检测到Python，请先安装Python 3.10+
    echo 下载地址: https://www.python.org/downloads/
    pause
    exit /b 1
)
echo [OK] Python已安装

:: 第2步：检查/创建虚拟环境
set VENV_DIR=%~dp0venv
if not exist "%VENV_DIR%\Scripts\activate.bat" (
    echo [信息] 正在创建虚拟环境...
    python -m venv "%VENV_DIR%"
    if %errorlevel% neq 0 (
        echo [错误] 创建虚拟环境失败
        pause
        exit /b 1
    )
    echo [OK] 虚拟环境创建成功
) else (
    echo [OK] 虚拟环境已存在
)

:: 第3步：激活虚拟环境
call "%VENV_DIR%\Scripts\activate.bat"
echo [OK] 虚拟环境已激活

:: 第4步：检查/安装依赖
python -c "import streamlit" >nul 2>&1
if %errorlevel% neq 0 (
    echo [信息] 正在安装依赖包（首次安装可能需要几分钟）...
    pip install -r "%~dp0requirements.txt" -i https://pypi.tuna.tsinghua.edu.cn/simple
    if %errorlevel% neq 0 (
        echo [错误] 依赖安装失败，请检查网络连接
        pause
        exit /b 1
    )
    echo [OK] 依赖安装成功
) else (
    echo [OK] 依赖已安装
)

:: 第5步：检查模型
if not exist "%~dp0models\Qwen3.5-0.8B\config.json" (
    echo.
    echo [警告] 未检测到本地模型文件
    echo [信息] 请运行以下命令下载模型:
    echo   python scripts/download_model.py --model qwen3.5-0.8b
    echo.
    echo 也可以在启动后通过界面下载
    echo.
)

:: 第6步：启动Streamlit
echo.
echo ========================================
echo   正在启动智能问数系统...
echo   浏览器将自动打开 http://localhost:8501
echo   按 Ctrl+C 停止服务
echo ========================================
echo.

cd /d "%~dp0"
streamlit run app.py --server.port 8501

pause
