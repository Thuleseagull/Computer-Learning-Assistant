from langchain_ollama import ChatOllama
from utils.logger_handler import logger

_local_model = None

def get_local_model():
    """懒加载本地模型：第一次调用时才创建 ChatOllama 实例。"""
    global _local_model
    if _local_model is None:
        try:
            _local_model = ChatOllama(
                model="smallthinker",
                base_url="http://localhost:11434",
                temperature=0.4,
                num_predict=256,
            )
            logger.info("[local_model]首次加载完成")
        except Exception as e:
            logger.error(f"[local_model]加载失败：{e}")
            raise    
        return _local_model
