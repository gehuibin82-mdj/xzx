"""
AI Providers 模块
支持多厂商AI服务切换
"""
from .base import AIBaseProvider, AIAnalysisResult
from .deepseek import DeepSeekProvider
from .qwen_vl import QwenVLProvider

# Provider注册表
PROVIDER_REGISTRY = {
    "deepseek": DeepSeekProvider,
    # 预留其他provider
    # "qwen": QwenProvider,
    # "hunyuan": HunyuanProvider,
    # "openai": OpenAIProvider,
}


def get_provider(provider_name: str, api_key: str, model: str = "", **kwargs) -> AIBaseProvider:
    """
    获取AI Provider实例
    
    Args:
        provider_name: provider名称 (deepseek/qwen/hunyuan等)
        api_key: API密钥
        model: 模型名称
        **kwargs: 其他配置参数
    
    Returns:
        AIBaseProvider: Provider实例
    
    Raises:
        ValueError: 不支持的provider
    """
    provider_class = PROVIDER_REGISTRY.get(provider_name.lower())
    if not provider_class:
        raise ValueError(f"不支持的AI Provider: {provider_name}。支持的provider: {list(PROVIDER_REGISTRY.keys())}")
    
    return provider_class(api_key=api_key, model=model, **kwargs)


__all__ = [
    "AIBaseProvider",
    "AIAnalysisResult", 
    "DeepSeekProvider",
    "QwenVLProvider",
    "get_provider",
    "PROVIDER_REGISTRY"
]
