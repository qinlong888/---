"""
API引擎模块
支持硅基流动(SiliconFlow)等OpenAI兼容API
包含多类别模型预置
"""

import json
import logging
from typing import List, Dict, Generator, Optional, Any

logger = logging.getLogger(__name__)

SILICONFLOW_BASE_URL = "https://api.siliconflow.cn/v1"

MODEL_CATEGORIES = {
    "LLM": {
        "icon": "🧠",
        "name": "通用大模型",
        "description": "通用语言理解与生成",
    },
    "Embedding": {
        "icon": "📊",
        "name": "文本嵌入",
        "description": "文本向量化、语义相似度",
    },
    "Reranker": {
        "icon": "🔄",
        "name": "重排序模型",
        "description": "搜索结果重排序、语义匹配",
    },
    "VL": {
        "icon": "👁️",
        "name": "视觉语言模型",
        "description": "图文理解、视觉问答",
    },
    "Coder": {
        "icon": "💻",
        "name": "代码模型",
        "description": "代码生成、代码补全",
    },
    "Speech": {
        "icon": "🎙️",
        "name": "语音模型",
        "description": "语音合成、语音识别",
    },
    "ImageVideo": {
        "icon": "🎨",
        "name": "图像/视频生成",
        "description": "文生图、视频生成",
    },
    "Thinking": {
        "icon": "🤔",
        "name": "思考模型",
        "description": "深度推理、思维链",
    },
    "MoE": {
        "icon": "⚡",
        "name": "混合专家模型",
        "description": "稀疏混合专家架构",
    },
}

SILICONFLOW_MODELS = {

    "Qwen/Qwen2.5-7B-Instruct": {
        "name": "Qwen2.5-7B-Instruct",
        "category": "LLM",
        "size_display": "7B",
        "description": "通义千问2.5代7B指令版",
    },
    "Qwen/Qwen2.5-14B-Instruct": {
        "name": "Qwen2.5-14B-Instruct",
        "category": "LLM",
        "size_display": "14B",
        "description": "通义千问2.5代14B指令版",
    },
    "Qwen/Qwen2.5-32B-Instruct": {
        "name": "Qwen2.5-32B-Instruct",
        "category": "LLM",
        "size_display": "32B",
        "description": "通义千问2.5代32B指令版",
    },
    "Qwen/Qwen2.5-72B-Instruct": {
        "name": "Qwen2.5-72B-Instruct",
        "category": "LLM",
        "size_display": "72B",
        "description": "通义千问2.5代72B指令版",
    },
    "Qwen/Qwen2.5-72B-Instruct-128K": {
        "name": "Qwen2.5-72B-Instruct-128K",
        "category": "LLM",
        "size_display": "72B",
        "description": "通义千问2.5代72B，长上下文128K",
    },
    "Qwen/Qwen2-7B-Instruct": {
        "name": "Qwen2-7B-Instruct",
        "category": "LLM",
        "size_display": "7B",
        "description": "通义千问2代7B指令版",
    },
    "Qwen/Qwen3-8B": {
        "name": "Qwen3-8B",
        "category": "LLM",
        "size_display": "8B",
        "description": "通义千问3代8B，综合能力强",
    },
    "Qwen/Qwen3-14B": {
        "name": "Qwen3-14B",
        "category": "LLM",
        "size_display": "14B",
        "description": "通义千问3代14B",
    },
    "Qwen/Qwen3-32B": {
        "name": "Qwen3-32B",
        "category": "LLM",
        "size_display": "32B",
        "description": "通义千问3代32B",
    },
    "Qwen/Qwen3-235B-A22B": {
        "name": "Qwen3-235B-A22B",
        "category": "LLM",
        "size_display": "235B",
        "description": "通义千问3代超大模型",
    },
    "deepseek-ai/DeepSeek-V3": {
        "name": "DeepSeek-V3",
        "category": "LLM",
        "size_display": "671B",
        "description": "DeepSeek V3，超大规模",
    },
    "deepseek-ai/DeepSeek-V3.1-Terminus": {
        "name": "DeepSeek-V3.1-Terminus",
        "category": "LLM",
        "size_display": "671B",
        "description": "DeepSeek V3.1迭代版",
    },
    "deepseek-ai/DeepSeek-V3.2": {
        "name": "DeepSeek-V3.2",
        "category": "LLM",
        "size_display": "671B",
        "description": "DeepSeek V3.2最新版本",
    },
    "deepseek-ai/DeepSeek-V2.5": {
        "name": "DeepSeek-V2.5",
        "category": "LLM",
        "size_display": "236B",
        "description": "DeepSeek V2.5 MoE版本",
    },
    "deepseek-ai/deepseek-vl2": {
        "name": "DeepSeek-VL2",
        "category": "VL",
        "size_display": "16B",
        "description": "DeepSeek视觉语言模型",
    },
    "THUDM/GLM-4-9b-chat": {
        "name": "GLM-4-9B-Chat",
        "category": "LLM",
        "size_display": "9B",
        "description": "智谱GLM-4 9B对话版",
    },
    "THUDM/GLM-4-9B-0414": {
        "name": "GLM-4-9B-0414",
        "category": "LLM",
        "size_display": "9B",
        "description": "智谱GLM-4 9B 0414版本",
    },
    "THUDM/GLM-4-32B-0414": {
        "name": "GLM-4-32B-0414",
        "category": "LLM",
        "size_display": "32B",
        "description": "智谱GLM-4 32B版本",
    },
    "THUDM/GLM-Z1-32B-0414": {
        "name": "GLM-Z1-32B-0414",
        "category": "Thinking",
        "size_display": "32B",
        "description": "智谱深度思考模型",
    },
    "THUDM/GLM-Z1-9B-0414": {
        "name": "GLM-Z1-9B-0414",
        "category": "Thinking",
        "size_display": "9B",
        "description": "智谱深度思考模型9B",
    },
    "THUDM/GLM-Z1-Rumination-32B-0414": {
        "name": "GLM-Z1-Rumination-32B",
        "category": "Thinking",
        "size_display": "32B",
        "description": "智谱反思推理模型",
    },
    "THUDM/GLM-4.1V-9B-Thinking": {
        "name": "GLM-4.1V-9B-Thinking",
        "category": "Thinking",
        "size_display": "9B",
        "description": "智谱视觉思考模型",
    },
    "moonshotai/Kimi-Dev-72B": {
        "name": "Kimi-Dev-72B",
        "category": "LLM",
        "size_display": "72B",
        "description": "月之暗面Kimi开发者模型",
    },
    "moonshotai/Kimi-K2-Instruct-0905": {
        "name": "Kimi-K2-Instruct",
        "category": "LLM",
        "size_display": "70B+",
        "description": "Kimi K2指令微调版",
    },
    "moonshotai/Kimi-K2-Thinking": {
        "name": "Kimi-K2-Thinking",
        "category": "Thinking",
        "size_display": "70B+",
        "description": "Kimi K2思考模型",
    },
    "internlm/internlm2_5-7b-chat": {
        "name": "InternLM2.5-7B-Chat",
        "category": "LLM",
        "size_display": "7B",
        "description": "书生·浦语2.5 7B对话版",
    },
    "tencent/Hunyuan-MT-7B": {
        "name": "Hunyuan-MT-7B",
        "category": "LLM",
        "size_display": "7B",
        "description": "腾讯混元7B对话版",
    },
    "tencent/Hunyuan-A13B-Instruct": {
        "name": "Hunyuan-A13B-Instruct",
        "category": "LLM",
        "size_display": "13B",
        "description": "腾讯混元A13B指令版",
    },
    "ByteDance-Seed/Seed-OSS-36B-Instruct": {
        "name": "Seed-OSS-36B-Instruct",
        "category": "LLM",
        "size_display": "36B",
        "description": "字节Seed OSS 36B",
    },
    "SeedLLM/Seed-Rice-7B": {
        "name": "Seed-Rice-7B",
        "category": "LLM",
        "size_display": "7B",
        "description": "Seed语言模型7B",
    },
    "Kwaipilot/KAT-Dev": {
        "name": "KAT-Dev",
        "category": "LLM",
        "size_display": "7B",
        "description": "Kwaipilot开发模型",
    },
    "inclusionAI/Ling-mini-2.0": {
        "name": "Ling-mini-2.0",
        "category": "LLM",
        "size_display": "7B",
        "description": "聆音mini 2.0对话模型",
    },
    "inclusionAI/Ling-flash-2.0": {
        "name": "Ling-flash-2.0",
        "category": "Thinking",
        "size_display": "7B",
        "description": "聆音flash 2.0思考模型",
    },
    "inclusionAI/Ring-flash-2.0": {
        "name": "Ring-flash-2.0",
        "category": "Thinking",
        "size_display": "7B",
        "description": "Ring flash 2.0思考模型",
    },
    "Tongyi-Zhiwen/QwenLong-L1-32B": {
        "name": "QwenLong-L1-32B",
        "category": "LLM",
        "size_display": "32B",
        "description": "通义Long长上下文模型",
    },
    "stepfun-ai/step3": {
        "name": "Step3",
        "category": "LLM",
        "size_display": "100B+",
        "description": "阶跃星辰Step3",
    },

    "Qwen/Qwen3-Embedding-0.6B": {
        "name": "Qwen3-Embedding-0.6B",
        "category": "Embedding",
        "size_display": "0.6B",
        "description": "通义千问文本嵌入0.6B",
    },
    "Qwen/Qwen3-Embedding-4B": {
        "name": "Qwen3-Embedding-4B",
        "category": "Embedding",
        "size_display": "4B",
        "description": "通义千问文本嵌入4B",
    },
    "Qwen/Qwen3-Embedding-8B": {
        "name": "Qwen3-Embedding-8B",
        "category": "Embedding",
        "size_display": "8B",
        "description": "通义千问文本嵌入8B",
    },
    "BAAI/bge-m3": {
        "name": "BGE-M3",
        "category": "Embedding",
        "size_display": "0.5B",
        "description": "智源BGE-M3多语言嵌入",
    },
    "netease-youdao/bce-embedding-base_v1": {
        "name": "BCE-Embedding-Base",
        "category": "Embedding",
        "size_display": "0.3B",
        "description": "网易有道BCE文本嵌入",
    },

    "Qwen/Qwen3-Reranker-0.6B": {
        "name": "Qwen3-Reranker-0.6B",
        "category": "Reranker",
        "size_display": "0.6B",
        "description": "通义千问重排序0.6B",
    },
    "Qwen/Qwen3-Reranker-4B": {
        "name": "Qwen3-Reranker-4B",
        "category": "Reranker",
        "size_display": "4B",
        "description": "通义千问重排序4B",
    },
    "Qwen/Qwen3-Reranker-8B": {
        "name": "Qwen3-Reranker-8B",
        "category": "Reranker",
        "size_display": "8B",
        "description": "通义千问重排序8B",
    },
    "BAAI/bge-reranker-v2-m3": {
        "name": "BGE-Reranker-V2-M3",
        "category": "Reranker",
        "size_display": "0.6B",
        "description": "智源BGE重排序V2",
    },
    "netease-youdao/bce-reranker-base_v1": {
        "name": "BCE-Reranker-Base",
        "category": "Reranker",
        "size_display": "0.3B",
        "description": "网易有道BCE重排序",
    },

    "Qwen/Qwen3-VL-8B-Instruct": {
        "name": "Qwen3-VL-8B-Instruct",
        "category": "VL",
        "size_display": "8B",
        "description": "通义千问视觉语言8B",
    },
    "Qwen/Qwen3-VL-32B-Instruct": {
        "name": "Qwen3-VL-32B-Instruct",
        "category": "VL",
        "size_display": "32B",
        "description": "通义千问视觉语言32B",
    },
    "Qwen/Qwen3-VL-235B-A22B-Instruct": {
        "name": "Qwen3-VL-235B-A22B-Instruct",
        "category": "VL",
        "size_display": "235B",
        "description": "通义千问超大视觉模型",
    },
    "Qwen/Qwen3-VL-30B-A3B-Instruct": {
        "name": "Qwen3-VL-30B-A3B-Instruct",
        "category": "VL",
        "size_display": "30B",
        "description": "通义千问VL 30B MoE",
    },
    "Qwen/Qwen2.5-VL-7B-Instruct": {
        "name": "Qwen2.5-VL-7B-Instruct",
        "category": "VL",
        "size_display": "7B",
        "description": "通义千问2.5 VL 7B",
    },
    "Qwen/Qwen2.5-VL-32B-Instruct": {
        "name": "Qwen2.5-VL-32B-Instruct",
        "category": "VL",
        "size_display": "32B",
        "description": "通义千问2.5 VL 32B",
    },
    "Qwen/Qwen2.5-VL-72B-Instruct": {
        "name": "Qwen2.5-VL-72B-Instruct",
        "category": "VL",
        "size_display": "72B",
        "description": "通义千问2.5 VL 72B",
    },
    "Qwen/Qwen2-VL-72B-Instruct": {
        "name": "Qwen2-VL-72B-Instruct",
        "category": "VL",
        "size_display": "72B",
        "description": "通义千问2 VL 72B",
    },
    "Qwen/QwQ-32B": {
        "name": "QwQ-32B",
        "category": "Thinking",
        "size_display": "32B",
        "description": "通义千问Q思考模型32B",
    },
    "Qwen/Qwen3-VL-8B-Thinking": {
        "name": "Qwen3-VL-8B-Thinking",
        "category": "Thinking",
        "size_display": "8B",
        "description": "通义千问VL思考模型8B",
    },
    "Qwen/Qwen3-VL-235B-A22B-Thinking": {
        "name": "Qwen3-VL-235B-A22B-Thinking",
        "category": "Thinking",
        "size_display": "235B",
        "description": "通义千问超大VL思考模型",
    },
    "Qwen/Qwen3-VL-32B-Thinking": {
        "name": "Qwen3-VL-32B-Thinking",
        "category": "Thinking",
        "size_display": "32B",
        "description": "通义千问VL思考模型32B",
    },
    "Qwen/Qwen3-VL-30B-A3B-Thinking": {
        "name": "Qwen3-VL-30B-A3B-Thinking",
        "category": "Thinking",
        "size_display": "30B",
        "description": "通义千问VL思考MoE",
    },
    "zai-org/GLM-4.5V": {
        "name": "GLM-4.5V",
        "category": "VL",
        "size_display": "30B+",
        "description": "智谱GLM-4.5视觉版",
    },
    "zai-org/GLM-4.6V": {
        "name": "GLM-4.6V",
        "category": "VL",
        "size_display": "30B+",
        "description": "智谱GLM-4.6视觉版",
    },
    "zai-org/GLM-4.5": {
        "name": "GLM-4.5",
        "category": "LLM",
        "size_display": "30B+",
        "description": "智谱GLM-4.5最新版",
    },
    "zai-org/GLM-4.5-Air": {
        "name": "GLM-4.5-Air",
        "category": "LLM",
        "size_display": "9B+",
        "description": "智谱GLM-4.5轻量版",
    },
    "zai-org/GLM-4.6": {
        "name": "GLM-4.6",
        "category": "LLM",
        "size_display": "30B+",
        "description": "智谱GLM-4.6最新版",
    },
    "baidu/ERNIE-4.5-VL-424B-A47B-Paddle": {
        "name": "ERNIE-4.5-VL-424B",
        "category": "VL",
        "size_display": "424B",
        "description": "文心4.5超大规模视觉模型",
    },
    "baidu/ERNIE-4.5-VL-28B-A3B-Paddle": {
        "name": "ERNIE-4.5-VL-28B",
        "category": "VL",
        "size_display": "28B",
        "description": "文心4.5视觉28B MoE",
    },
    "baidu/ERNIE-4.5-VL-21B-A3B-Paddle": {
        "name": "ERNIE-4.5-VL-21B",
        "category": "VL",
        "size_display": "21B",
        "description": "文心4.5视觉21B MoE",
    },
    "baidu/ERNIE-4.5-21B-A3B-Paddle": {
        "name": "ERNIE-4.5-21B",
        "category": "LLM",
        "size_display": "21B",
        "description": "文心4.5 21B MoE",
    },
    "baidu/ERNIE-4.5-300B-A47B": {
        "name": "ERNIE-4.5-300B",
        "category": "LLM",
        "size_display": "300B",
        "description": "文心4.5超大300B模型",
    },

    "Qwen/Qwen2.5-Coder-32B-Instruct": {
        "name": "Qwen2.5-Coder-32B-Instruct",
        "category": "Coder",
        "size_display": "32B",
        "description": "通义千问2.5代码32B",
    },
    "Qwen/Qwen2.5-Coder-7B-Instruct": {
        "name": "Qwen2.5-Coder-7B-Instruct",
        "category": "Coder",
        "size_display": "7B",
        "description": "通义千问2.5代码7B",
    },
    "Qwen/Qwen3-Coder-30B-A3B-Instruct": {
        "name": "Qwen3-Coder-30B-A3B-Instruct",
        "category": "Coder",
        "size_display": "30B",
        "description": "通义千问3代码30B MoE",
    },
    "Qwen/Qwen3-Coder-480B-A35B-Instruct": {
        "name": "Qwen3-Coder-480B-A35B",
        "category": "Coder",
        "size_display": "480B",
        "description": "通义千问3代码超大模型",
    },
    "Qwen/Qwen3-30B-A3B-Instruct-2507": {
        "name": "Qwen3-30B-A3B-Instruct-2507",
        "category": "Thinking",
        "size_display": "30B",
        "description": "通义千问3代30B MoE",
    },
    "Qwen/Qwen3-30B-A3B-Thinking-2507": {
        "name": "Qwen3-30B-A3B-Thinking-2507",
        "category": "Thinking",
        "size_display": "30B",
        "description": "通义千问3思考模型2507版",
    },
    "Qwen/Qwen3-Next-80B-A3B-Instruct": {
        "name": "Qwen3-Next-80B-A3B-Instruct",
        "category": "LLM",
        "size_display": "80B",
        "description": "通义千问3 Next 80B MoE",
    },
    "Qwen/Qwen3-Next-80B-A3B-Thinking": {
        "name": "Qwen3-Next-80B-A3B-Thinking",
        "category": "Thinking",
        "size_display": "80B",
        "description": "通义千问3 Next思考模型",
    },
    "Qwen/QVQ-72B-Preview": {
        "name": "QVQ-72B-Preview",
        "category": "Thinking",
        "size_display": "72B",
        "description": "通义千问Q视觉思考预览版",
    },
    "Qwen/Qwen3-235B-A22B-Thinking-2507": {
        "name": "Qwen3-235B-A22B-Thinking-2507",
        "category": "Thinking",
        "size_display": "235B",
        "description": "通义千问3超大思考模型",
    },
    "Qwen/Qwen3-235B-A22B-Instruct-2507": {
        "name": "Qwen3-235B-A22B-Instruct-2507",
        "category": "LLM",
        "size_display": "235B",
        "description": "通义千问3代235B 2507版",
    },
    "Qwen/Qwen3-Omni-30B-A3B-Instruct": {
        "name": "Qwen3-Omni-30B-A3B-Instruct",
        "category": "VL",
        "size_display": "30B",
        "description": "通义千问全模态30B MoE",
    },
    "Qwen/Qwen3-Omni-30B-A3B-Thinking": {
        "name": "Qwen3-Omni-30B-A3B-Thinking",
        "category": "Thinking",
        "size_display": "30B",
        "description": "通义千问全模态思考模型",
    },
    "Qwen/Qwen3-Omni-30B-A3B-Captioner": {
        "name": "Qwen3-Omni-30B-A3B-Captioner",
        "category": "VL",
        "size_display": "30B",
        "description": "通义千问全模态描述模型",
    },

    "TeleAI/TeleSpeechASR": {
        "name": "TeleSpeech-ASR",
        "category": "Speech",
        "size_display": "0.2B",
        "description": "电信智梦语音识别",
    },
    "FunAudioLLM/CosyVoice2-0.5B": {
        "name": "CosyVoice2-0.5B",
        "category": "Speech",
        "size_display": "0.5B",
        "description": "阿里CosyVoice语音合成",
    },
    "FunAudioLLM/SenseVoiceSmall": {
        "name": "SenseVoice-Small",
        "category": "Speech",
        "size_display": "0.2B",
        "description": "阿里SenseVoice语音识别",
    },
    "RVC-Boss/GPT-SoVITS": {
        "name": "GPT-SoVITS",
        "category": "Speech",
        "size_display": "0.4B",
        "description": "GPT-SoVITS音色克隆合成",
    },
    "fnlp/MOSS-TTSD-v0.5": {
        "name": "MOSS-TTSD-v0.5",
        "category": "Speech",
        "size_display": "0.2B",
        "description": "复旦MOSS语音合成",
    },
    "IndexTeam/IndexTTS-2": {
        "name": "IndexTTS-2",
        "category": "Speech",
        "size_display": "0.2B",
        "description": "Index语音合成TTS",
    },

    "black-forest-labs/FLUX.1-schnell": {
        "name": "FLUX.1-Schnell",
        "category": "ImageVideo",
        "size_display": "12B",
        "description": "FLUX快速图像生成",
    },
    "black-forest-labs/FLUX.1-dev": {
        "name": "FLUX.1-Dev",
        "category": "ImageVideo",
        "size_display": "12B",
        "description": "FLUX开发版图像生成",
    },
    "Kwai-Kolors/Kolors": {
        "name": "Kolors",
        "category": "ImageVideo",
        "size_display": "26B",
        "description": "快手Kolors图像生成",
    },
    "Wan-AI/Wan2.2-T2V-A14B": {
        "name": "Wan2.2-T2V-A14B",
        "category": "ImageVideo",
        "size_display": "14B",
        "description": "Wan文生视频14B",
    },
    "Wan-AI/Wan2.2-I2V-A14B": {
        "name": "Wan2.2-I2V-A14B",
        "category": "ImageVideo",
        "size_display": "14B",
        "description": "Wan图生视频14B",
    },
    "Qwen/Qwen-Image": {
        "name": "Qwen-Image",
        "category": "ImageVideo",
        "size_display": "7B",
        "description": "通义千问图像生成",
    },
    "Qwen/Qwen-Image-Edit": {
        "name": "Qwen-Image-Edit",
        "category": "ImageVideo",
        "size_display": "7B",
        "description": "通义千问图像编辑",
    },
    "Qwen/Qwen-Image-Edit-2509": {
        "name": "Qwen-Image-Edit-2509",
        "category": "ImageVideo",
        "size_display": "7B",
        "description": "通义千问图像编辑2509版",
    },

    "deepseek-ai/DeepSeek-R1": {
        "name": "DeepSeek-R1",
        "category": "Thinking",
        "size_display": "671B",
        "description": "DeepSeek R1深度推理模型",
    },
    "deepseek-ai/DeepSeek-R1-Distill-Qwen-32B": {
        "name": "DeepSeek-R1-Distill-Qwen-32B",
        "category": "Thinking",
        "size_display": "32B",
        "description": "DeepSeek R1蒸馏Qwen-32B",
    },
    "deepseek-ai/DeepSeek-R1-Distill-Qwen-14B": {
        "name": "DeepSeek-R1-Distill-Qwen-14B",
        "category": "Thinking",
        "size_display": "14B",
        "description": "DeepSeek R1蒸馏Qwen-14B",
    },
    "deepseek-ai/DeepSeek-R1-Distill-Qwen-7B": {
        "name": "DeepSeek-R1-Distill-Qwen-7B",
        "category": "Thinking",
        "size_display": "7B",
        "description": "DeepSeek R1蒸馏Qwen-7B",
    },
    "deepseek-ai/DeepSeek-R1-0528-Qwen3-8B": {
        "name": "DeepSeek-R1-0528-Qwen3-8B",
        "category": "Thinking",
        "size_display": "8B",
        "description": "DeepSeek R1 0528版Qwen3-8B",
    },
    "deepseek-ai/DeepSeek-OCR": {
        "name": "DeepSeek-OCR",
        "category": "VL",
        "size_display": "7B",
        "description": "DeepSeek OCR文档识别",
    },

    "ascend-tribe/pangu-pro-moe": {
        "name": "Pangu-Pro-MoE",
        "category": "MoE",
        "size_display": "300B+",
        "description": "华为盘古混合专家模型",
    },
    "MiniMaxAI/MiniMax-M1-80k": {
        "name": "MiniMax-M1-80K",
        "category": "LLM",
        "size_display": "456B",
        "description": "MiniMax M1超长上下文80K",
    },
    "MiniMaxAI/MiniMax-M2": {
        "name": "MiniMax-M2",
        "category": "LLM",
        "size_display": "456B",
        "description": "MiniMax M2最新版本",
    },
}


class APIEngine:
    """
    API推理引擎
    支持硅基流动等OpenAI兼容API
    支持思考模式控制
    """

    def __init__(
        self,
        api_key: str,
        base_url: str = SILICONFLOW_BASE_URL,
        model: str = "Qwen/Qwen2.5-7B-Instruct",
        max_tokens: int = 4096,
        temperature: float = 0.7,
        top_p: float = 0.9,
        enable_thinking: bool = True,
    ):
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.max_tokens = max_tokens
        self.temperature = temperature
        self.top_p = top_p
        self.enable_thinking = enable_thinking
        self._conversation_history: List[Dict[str, str]] = []
        self.max_history = 10

    def is_loaded(self) -> bool:
        """检查API是否可用（有API Key即可）"""
        return bool(self.api_key)

    def update_config(self, **kwargs):
        """更新配置"""
        for key, value in kwargs.items():
            if hasattr(self, key):
                setattr(self, key, value)

    def generate(
        self,
        prompt: str,
        max_tokens: int = 512,
        temperature: float = 0.7,
        top_p: float = 0.9,
        **kwargs
    ) -> str:
        """生成文本（单轮）"""
        try:
            import httpx

            url = f"{self.base_url}/chat/completions"
            headers = {
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
            }
            payload = {
                "model": self.model,
                "messages": [{"role": "user", "content": prompt}],
                "max_tokens": max_tokens or self.max_tokens,
                "temperature": temperature or self.temperature,
                "top_p": top_p or self.top_p,
                "stream": False,
            }

            response = httpx.post(url, headers=headers, json=payload, timeout=60.0)
            response.raise_for_status()

            data = response.json()
            return self._process_output(data["choices"][0]["message"]["content"].strip())

        except httpx.HTTPStatusError as e:
            error_msg = f"API请求失败 (HTTP {e.response.status_code})"
            try:
                error_data = e.response.json()
                error_msg += f": {error_data.get('error', {}).get('message', '')}"
            except Exception:
                error_msg += f": {e.response.text[:200]}"
            logger.error(error_msg)
            return f"API错误: {error_msg}"
        except Exception as e:
            logger.error(f"API调用失败: {e}")
            return f"API调用失败: {str(e)}"

    def stream_generate(
        self,
        prompt: str,
        max_tokens: int = 512,
        temperature: float = 0.7,
        top_p: float = 0.9,
        **kwargs
    ) -> Generator[str, None, None]:
        """流式生成文本"""
        try:
            import httpx

            url = f"{self.base_url}/chat/completions"
            headers = {
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
            }
            payload = {
                "model": self.model,
                "messages": [{"role": "user", "content": prompt}],
                "max_tokens": max_tokens or self.max_tokens,
                "temperature": temperature or self.temperature,
                "top_p": top_p or self.top_p,
                "stream": True,
            }

            with httpx.stream("POST", url, headers=headers, json=payload, timeout=60.0) as response:
                response.raise_for_status()
                for line in response.iter_lines():
                    if not line or not line.startswith("data: "):
                        continue
                    data_str = line[6:]
                    if data_str.strip() == "[DONE]":
                        break
                    try:
                        data = json.loads(data_str)
                        delta = data.get("choices", [{}])[0].get("delta", {})
                        content = delta.get("content", "")
                        if content:
                            yield content
                    except json.JSONDecodeError:
                        continue

        except httpx.HTTPStatusError as e:
            yield f"API错误: HTTP {e.response.status_code}"
        except Exception as e:
            logger.error(f"API流式调用失败: {e}")
            yield f"API调用失败: {str(e)}"

    def chat(
        self,
        messages: List[Dict[str, str]],
        system_prompt: Optional[str] = None,
        **kwargs
    ) -> tuple:
        """对话模式（多轮），返回(reasoning_content, content)"""
        api_messages = self._build_api_messages(messages, system_prompt)

        try:
            import httpx

            url = f"{self.base_url}/chat/completions"
            headers = {
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
            }
            payload = {
                "model": self.model,
                "messages": api_messages,
                "max_tokens": kwargs.get("max_tokens", self.max_tokens),
                "temperature": kwargs.get("temperature", self.temperature),
                "top_p": kwargs.get("top_p", self.top_p),
                "stream": False,
            }

            if self.enable_thinking:
                payload["extra_body"] = {"enable_thinking": True}

            response = httpx.post(url, headers=headers, json=payload, timeout=60.0)
            response.raise_for_status()

            data = response.json()
            msg = data["choices"][0]["message"]
            content = msg.get("content", "").strip()
            reasoning = msg.get("reasoning_content", "").strip()
            return (reasoning, content)

        except httpx.HTTPStatusError as e:
            error_msg = f"API请求失败 (HTTP {e.response.status_code})"
            try:
                error_data = e.response.json()
                error_msg += f": {error_data.get('error', {}).get('message', '')}"
            except Exception:
                pass
            logger.error(error_msg)
            return ("", f"API错误: {error_msg}")
        except Exception as e:
            logger.error(f"API对话失败: {e}")
            return ("", f"API调用失败: {str(e)}")

    def stream_chat(
        self,
        messages: List[Dict[str, str]],
        system_prompt: Optional[str] = None,
        **kwargs
    ) -> Generator[tuple, None, None]:
        """流式对话模式，返回(reasoning_content, content)元组
        reasoning_content: 思考/推理过程内容
        content: 最终答案
        """
        api_messages = self._build_api_messages(messages, system_prompt)

        try:
            import httpx

            url = f"{self.base_url}/chat/completions"
            headers = {
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
            }

            payload = {
                "model": self.model,
                "messages": api_messages,
                "max_tokens": kwargs.get("max_tokens", self.max_tokens),
                "temperature": kwargs.get("temperature", self.temperature),
                "top_p": kwargs.get("top_p", self.top_p),
                "stream": True,
            }

            if self.enable_thinking:
                payload["extra_body"] = {"enable_thinking": True}

            full_reasoning = ""
            full_content = ""
            last_yield_reasoning_len = 0
            last_yield_content_len = 0
            with httpx.stream("POST", url, headers=headers, json=payload, timeout=120.0) as response:
                response.raise_for_status()
                for line in response.iter_lines():
                    if not line or not line.startswith("data: "):
                        continue
                    data_str = line[6:]
                    if data_str.strip() == "[DONE]":
                        break
                    try:
                        data = json.loads(data_str)
                        delta = data.get("choices", [{}])[0].get("delta", {})
                        reasoning = delta.get("reasoning_content", "")
                        content = delta.get("content", "")
                        if reasoning:
                            full_reasoning += reasoning
                        if content:
                            full_content += content

                        if len(full_reasoning) > last_yield_reasoning_len:
                            yield (full_reasoning, "")
                            last_yield_reasoning_len = len(full_reasoning)
                        if len(full_content) > last_yield_content_len:
                            yield ("", full_content)
                            last_yield_content_len = len(full_content)
                    except json.JSONDecodeError:
                        continue

            if len(full_reasoning) > last_yield_reasoning_len:
                yield (full_reasoning, "")

        except httpx.HTTPStatusError as e:
            yield (None, f"API错误: HTTP {e.response.status_code}")
        except Exception as e:
            logger.error(f"API流式对话失败: {e}")
            yield (None, f"API调用失败: {str(e)}")

    def _build_api_messages(
        self,
        messages: List[Dict[str, str]],
        system_prompt: Optional[str] = None
    ) -> List[Dict[str, str]]:
        """构建API消息格式"""
        api_messages = []

        if system_prompt:
            api_messages.append({"role": "system", "content": system_prompt})

        for msg in messages[-self.max_history * 2:]:
            role = msg.get("role", "user")
            content = msg.get("content", "")
            if role in ("user", "assistant", "system"):
                api_messages.append({"role": role, "content": content})

        return api_messages

    def add_to_history(self, role: str, content: str):
        """添加对话历史"""
        self._conversation_history.append({"role": role, "content": content})
        if len(self._conversation_history) > self.max_history * 2:
            self._conversation_history = self._conversation_history[-self.max_history * 2:]

    def clear_history(self):
        """清空对话历史"""
        self._conversation_history = []

    def get_history(self) -> List[Dict[str, str]]:
        """获取对话历史"""
        return self._conversation_history.copy()

    @staticmethod
    def get_default_system_prompt() -> str:
        """获取默认系统提示词"""
        return """你是一个智能助手，专门帮助用户回答问题。
请用简洁、准确的方式回答用户的问题。
如果不知道答案，请如实说明，不要编造信息。"""

    @staticmethod
    def test_connection(api_key: str, base_url: str = SILICONFLOW_BASE_URL, model: str = "Qwen/Qwen2.5-7B-Instruct") -> tuple:
        """测试API连接"""
        try:
            import httpx

            url = f"{base_url.rstrip('/')}/chat/completions"
            headers = {
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
            }
            payload = {
                "model": model,
                "messages": [{"role": "user", "content": "你好"}],
                "max_tokens": 10,
                "stream": False,
            }

            response = httpx.post(url, headers=headers, json=payload, timeout=30.0)

            if response.status_code == 200:
                data = response.json()
                reply = data["choices"][0]["message"]["content"]
                return True, f"连接成功！模型回复: {reply[:50]}"
            elif response.status_code == 401:
                return False, "API Key无效，请检查"
            elif response.status_code == 429:
                return False, "请求频率超限，请稍后重试"
            else:
                return False, f"HTTP {response.status_code}: {response.text[:100]}"

        except httpx.ConnectError:
            return False, "无法连接到API服务器，请检查网络"
        except Exception as e:
            return False, f"连接测试失败: {str(e)}"
