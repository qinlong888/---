"""
模型下载脚本
从ModelScope/HuggingFace下载safetensors格式的小模型
"""

import os
import sys
import logging
from pathlib import Path

project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)


def get_models_config():
    """获取预置模型配置"""
    from config import MODELS_CONFIG, MODELS_DIR
    return MODELS_CONFIG, MODELS_DIR


def download_from_modelscope(model_id: str, save_dir: str) -> bool:
    """
    从ModelScope下载完整模型目录

    Args:
        model_id: ModelScope模型ID
        save_dir: 保存目录

    Returns:
        bool: 下载是否成功
    """
    try:
        from modelscope import snapshot_download

        logger.info(f"正在从ModelScope下载: {model_id}")
        logger.info(f"保存到: {save_dir}")

        save_path = Path(save_dir)
        save_path.mkdir(parents=True, exist_ok=True)

        local_path = snapshot_download(
            model_name=model_id,
            revision="master",
            cache_dir=str(save_path.parent),
            local_dir=save_path,
            local_dir_use_symlinks=False,
        )

        logger.info(f"下载完成: {local_path}")
        return True

    except ImportError:
        logger.error("modelscope未安装，请运行: pip install modelscope")
        return False
    except Exception as e:
        logger.error(f"ModelScope下载失败: {e}")
        return False


def download_from_huggingface(repo_id: str, save_dir: str) -> bool:
    """
    从HuggingFace下载完整模型目录

    Args:
        repo_id: HuggingFace仓库ID
        save_dir: 保存目录

    Returns:
        bool: 下载是否成功
    """
    try:
        from huggingface_hub import snapshot_download as hf_snapshot_download

        logger.info(f"正在从HuggingFace下载: {repo_id}")

        save_path = Path(save_dir)
        save_path.mkdir(parents=True, exist_ok=True)

        local_path = hf_snapshot_download(
            repo_id=repo_id,
            local_dir=save_path,
            local_dir_use_symlinks=False,
        )

        logger.info(f"下载完成: {local_path}")
        return True

    except ImportError:
        logger.error("huggingface-hub未安装，请运行: pip install huggingface-hub")
        return False
    except Exception as e:
        logger.error(f"HuggingFace下载失败: {e}")
        return False


def download_model(model_key: str, model_config: dict, models_dir: str) -> bool:
    """
    下载单个模型

    Args:
        model_key: 模型配置key
        model_config: 模型配置字典
        models_dir: 模型保存根目录

    Returns:
        bool: 下载是否成功
    """
    model_name = model_config.get("name", model_key)
    model_id = model_config.get("model_id", "")
    model_dir = model_config.get("model_dir", model_key)

    logger.info(f"\n{'='*50}")
    logger.info(f"准备下载模型: {model_name}")
    logger.info(f"Model ID: {model_id}")
    logger.info(f"{'='*50}\n")

    save_dir = Path(models_dir) / model_dir

    if save_dir.exists() and any(save_dir.iterdir()):
        safetensors = list(save_dir.glob("*.safetensors"))
        config_file = save_dir / "config.json"
        if safetensors and config_file.exists():
            logger.info(f"模型已存在: {save_dir}")
            return True

    success = download_from_modelscope(
        model_id=model_id,
        save_dir=str(save_dir),
    )

    if not success:
        logger.warning("ModelScope下载失败，尝试HuggingFace...")
        success = download_from_huggingface(
            repo_id=model_id,
            save_dir=str(save_dir),
        )

    if success:
        logger.info(f"✅ 模型 {model_name} 下载成功!")
    else:
        logger.error(f"❌ 模型 {model_name} 下载失败!")

    return success


def list_available_models():
    """列出所有可用模型及其下载状态"""
    models_config, models_dir = get_models_config()

    print("\n" + "=" * 70)
    print("📦 智能问数系统 - 可用模型列表")
    print("=" * 70)
    print(f"{'模型名称':<25} {'大小':<12} {'内存需求':<10} {'状态':<15}")
    print("-" * 70)

    for key, config in models_config.items():
        model_dir = Path(models_dir) / config.get("model_dir", key)
        has_safetensors = model_dir.exists() and any(model_dir.glob("*.safetensors"))
        has_config = (model_dir / "config.json").exists() if model_dir.exists() else False
        status = "✅ 已下载" if (has_safetensors and has_config) else "❌ 未下载"

        recommended = " [推荐]" if config.get("recommended") else ""
        name = config.get("name", key)[:20] + recommended

        print(f"{name:<25} {config.get('size_display', '?'):<12} {config.get('memory_required', '?'):<10} {status:<15}")

    print("-" * 70)
    print("\n💡 使用方法:")
    print("   python scripts/download_model.py --all     # 下载所有模型")
    print("   python scripts/download_model.py --model qwen3.5-0.8b  # 下载指定模型")
    print("   python scripts/download_model.py --list    # 只显示列表")


def download_all_models():
    """下载所有预置模型"""
    models_config, models_dir = get_models_config()

    print("\n🚀 开始下载所有模型...\n")

    success_count = 0
    fail_count = 0

    for key, config in models_config.items():
        if download_model(key, config, str(models_dir)):
            success_count += 1
        else:
            fail_count += 1

    print("\n" + "=" * 60)
    print(f"📊 下载完成!")
    print(f"   ✅ 成功: {success_count}")
    print(f"   ❌ 失败: {fail_count}")
    print("=" * 60)


def download_single_model(model_key: str):
    """下载指定模型"""
    models_config, models_dir = get_models_config()

    if model_key not in models_config:
        print(f"❌ 未知的模型: {model_key}")
        print("\n可用模型:")
        for key in models_config.keys():
            print(f"   - {key}")
        return

    config = models_config[model_key]
    download_model(model_key, config, str(models_dir))


def main():
    import argparse

    parser = argparse.ArgumentParser(description="智能问数系统 - 模型下载工具")

    parser.add_argument(
        "--list", "-l",
        action="store_true",
        help="列出所有可用模型",
    )

    parser.add_argument(
        "--all", "-a",
        action="store_true",
        help="下载所有模型",
    )

    parser.add_argument(
        "--model", "-m",
        type=str,
        help="下载指定模型（如 qwen3.5-0.8b）",
    )

    args = parser.parse_args()

    if args.list:
        list_available_models()
    elif args.all:
        download_all_models()
    elif args.model:
        download_single_model(args.model)
    else:
        list_available_models()
        print("\n请指定要下载的模型或使用 --all 下载所有模型")


if __name__ == "__main__":
    main()
