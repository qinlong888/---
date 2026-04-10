"""
项目初始化脚本
创建必要的目录结构，验证环境配置
"""

import os
import sys
import platform
from pathlib import Path


def print_section(title: str):
    """打印分节标题"""
    print("\n" + "=" * 60)
    print(f"  {title}")
    print("=" * 60)


def print_step(step_num: int, total: int, description: str):
    """打印步骤信息"""
    print(f"\n[步骤 {step_num}/{total}] {description}")


def check_python_version():
    """检查Python版本"""
    print_section("Python 版本检查")

    version = sys.version_info
    print(f"当前版本: {version.major}.{version.minor}.{version.micro}")

    if version.major == 3 and version.minor >= 10:
        print("✅ Python版本符合要求 (>=3.10)")
        return True
    else:
        print("❌ Python版本过低，需要 Python 3.10 或更高版本")
        print("   请从 https://www.python.org/downloads/ 下载最新版本")
        return False


def check_virtual_env():
    """检查是否在虚拟环境中"""
    print_section("虚拟环境检查")

    in_venv = (
        hasattr(sys, 'real_prefix') or
        (hasattr(sys, 'base_prefix') and sys.base_prefix != sys.prefix)
    )

    if in_venv:
        print(f"✅ 当前已在虚拟环境中: {sys.prefix}")
        return True
    else:
        print("ℹ️  当前不在虚拟环境中")
        print("   建议使用虚拟环境以避免依赖冲突")
        print("   Windows: python -m venv venv && venv\\Scripts\\activate")
        print("   Linux/Mac: python3 -m venv venv && source venv/bin/activate")
        return True  # 不强制要求，只是提示


def check_required_packages():
    """检查必需的包是否已安装"""
    print_section("必需包检查")

    required_packages = {
        "streamlit": "streamlit",
        "torch": "torch",
        "transformers": "transformers",
        "llama_cpp": "llama_cpp",
        "faiss": "faiss",
        "sentence_transformers": "sentence_transformers",
        "modelscope": "modelscope",
        "PyPDF2": "PyPDF2",
        "docx": "docx",
        "pymysql": "pymysql",
    }

    display_names = {
        "streamlit": "Streamlit (Web框架)",
        "torch": "PyTorch (深度学习框架)",
        "transformers": "Transformers (模型加载)",
        "llama_cpp": "llama-cpp-python (LLM推理)",
        "faiss": "FAISS (向量数据库)",
        "sentence_transformers": "sentence-transformers (文本嵌入)",
        "modelscope": "ModelScope SDK (模型下载)",
        "PyPDF2": "PyPDF2 (PDF解析)",
        "docx": "python-docx (Word解析)",
        "pymysql": "PyMySQL (数据库连接)",
    }

    missing_packages = []
    installed_packages = []

    for import_name, package_name in required_packages.items():
        try:
            if import_name == "llama_cpp":
                __import__("llama_cpp")
            elif import_name == "docx":
                __import__("docx")
            else:
                __import__(import_name)
            print(f"✅ {display_names.get(package_name, package_name)}")
            installed_packages.append(package_name)
        except ImportError:
            print(f"❌ {display_names.get(package_name, package_name)} - 未安装")
            missing_packages.append(package_name)

    if missing_packages:
        print(f"\n缺失 {len(missing_packages)} 个必需包")
        print(f"\n💡 请运行以下命令安装缺失的包:")
        print(f"   pip install {' '.join(missing_packages)}")
        return False
    else:
        print(f"\n✅ 所有必需包已安装 ({len(installed_packages)}/{len(required_packages)})")
        return True


def check_gpu_support():
    """检查GPU支持"""
    print_section("GPU 支持检查")

    try:
        import torch
        if torch.cuda.is_available():
            print(f"✅ CUDA 可用")
            print(f"   GPU数量: {torch.cuda.device_count()}")
            for i in range(torch.cuda.device_count()):
                print(f"   GPU {i}: {torch.cuda.get_device_name(i)}")
            print(f"   CUDA版本: {torch.version.cuda}")
            return True
        else:
            print("ℹ️  CUDA 不可用，将使用CPU推理")
            print("   注意: 小模型使用CPU推理速度较慢，建议使用GPU")
            return False
    except Exception as e:
        print(f"ℹ️  PyTorch未正确安装或不支持CUDA")
        print("   系统将使用CPU进行推理")
        return False


def check_llama_cpp_cuda():
    """检查llama-cpp-python的CUDA支持"""
    print_section("llama-cpp-python CUDA支持检查")

    try:
        import llama_cpp
        print(f"llama-cpp-python 已安装")

        # 尝试检查CUDA支持
        from llama_cpp import llama_cpp
        if hasattr(llama_cpp, 'llama_supports_gpu'):
            supports_cuda = llama_cpp.llama_supports_gpu()
            if supports_cuda:
                print("✅ 支持CUDA GPU加速")
            else:
                print("ℹ️  不支持CUDA加速，将使用CPU")
        else:
            print("ℹ️  无法检测CUDA支持，请参考官方文档安装CUDA版本")

        return True
    except ImportError:
        print("❌ llama-cpp-python 未安装")
        print("   如需运行GGUF模型，请安装:")
        print("   pip install llama-cpp-python")
        print("")
        print("   如需GPU支持，请参考:")
        print("   https://github.com/abetlen/llama-cpp-python#supported-backends")
        return False
    except Exception as e:
        print(f"⚠️  检查llama-cpp-python时出错: {e}")
        return False


def create_directories():
    """创建项目目录结构"""
    print_section("创建目录结构")

    base_dir = Path(__file__).parent.parent

    directories = {
        "models": "模型文件存储目录",
        "data/documents": "上传文档存储",
        "data/vectors": "向量索引存储",
        "data/history": "对话历史存储",
        "config": "配置目录",
        "src/llm": "LLM引擎模块",
        "src/embedding": "文本嵌入模块",
        "src/vectorstore": "向量存储模块",
        "src/document": "文档解析模块",
        "src/database": "数据库模块",
        "src/services": "服务层模块",
        "pages": "Streamlit页面",
        "scripts": "工具脚本",
        "docs": "文档目录",
    }

    for dir_name, description in directories.items():
        dir_path = base_dir / dir_name
        dir_path.mkdir(parents=True, exist_ok=True)
        print(f"✅ {dir_name}/ ({description})")

    print("\n✅ 目录结构创建完成")
    return True


def create_gitkeep_files():
    """创建.gitkeep文件"""
    base_dir = Path(__file__).parent.parent

    gitkeep_files = [
        "models/.gitkeep",
        "data/documents/.gitkeep",
        "data/vectors/.gitkeep",
        "data/history/.gitkeep",
    ]

    for file_path in gitkeep_files:
        full_path = base_dir / file_path
        full_path.touch(exist_ok=True)


def check_models_directory():
    """检查模型目录"""
    print_section("模型目录检查")

    base_dir = Path(__file__).parent.parent
    models_dir = base_dir / "models"

    if not models_dir.exists():
        print(f"❌ 模型目录不存在: {models_dir}")
        return False

    print(f"模型目录: {models_dir}")

    model_keys = [
        "qwen2.5-0.5b",
        "qwen3.5-0.8b",
        "qwen3-0.6b-fp8",
        "minimind-3v-moe",
        "huihui-moe-0.8b",
    ]

    from config import MODELS_CONFIG

    found_count = 0
    for key in model_keys:
        if key in MODELS_CONFIG:
            config = MODELS_CONFIG[key]
            model_path = models_dir / key / config.get("file_name", "")

            if model_path.exists():
                file_size = model_path.stat().st_size / (1024 * 1024)
                print(f"✅ {config.get('name', key)} - 已下载 ({file_size:.1f} MB)")
                found_count += 1
            else:
                print(f"❌ {config.get('name', key)} - 未下载")

    print(f"\n已下载模型: {found_count}/{len(model_keys)}")

    if found_count == 0:
        print("\n💡 下载模型:")
        print("   python scripts/download_model.py --list    # 查看可用模型")
        print("   python scripts/download_model.py --model qwen2.5-0.5b  # 下载默认模型")

    return True


def print_system_info():
    """打印系统信息"""
    print_section("系统信息")

    print(f"操作系统: {platform.system()} {platform.release()}")
    print(f"Python版本: {sys.version.split()[0]}")
    print(f"工作目录: {Path.cwd()}")

    try:
        import psutil
        memory = psutil.virtual_memory()
        print(f"系统内存: {memory.total / (1024**3):.1f} GB (可用: {memory.available / (1024**3):.1f} GB)")
    except ImportError:
        print("系统内存: (请安装psutil获取内存信息)")


def print_summary():
    """打印初始化总结"""
    print_section("初始化总结")

    print("""
📋 智能问数系统 - 初始化检查完成！

🚀 下一步操作:

1️⃣  安装依赖（如果尚未安装）:
    pip install -r requirements.txt

2️⃣  下载模型（二选一）:
    • 自动下载: python scripts/download_model.py --model qwen2.5-0.5b
    • 手动下载: 从 https://modelscope.cn/models/Qwen/Qwen2.5-0.5B-Instruct

3️⃣  启动系统:
    • Windows: 双击 "启动.bat"
    • 或手动: streamlit run app.py

4️⃣  访问系统:
    浏览器打开 http://localhost:8501

📖 更多信息请参考 docs/智能问数系统/ 目录
""")


def main():
    """主函数"""
    print("\n" + "#" * 60)
    print("#" + " " * 15 + "智能问数系统 - 初始化检查" + " " * 15 + "#")
    print("#" * 60)

    # 打印系统信息
    print_system_info()

    # 创建目录
    create_directories()
    create_gitkeep_files()

    # 检查各项
    python_ok = check_python_version()
    venv_ok = check_virtual_env()
    packages_ok = check_required_packages()
    gpu_available = check_gpu_support()
    llama_cuda_ok = check_llama_cpp_cuda()
    models_ok = check_models_directory()

    # 打印总结
    print_summary()

    all_critical_ok = python_ok and packages_ok

    if all_critical_ok:
        print("✅ 核心检查通过！")
        if not models_ok:
            print("⚠️  建议先下载模型后再使用")
        return 0
    else:
        print("⚠️  请先解决上述问题后再继续")
        return 1


if __name__ == "__main__":
    sys.exit(main())