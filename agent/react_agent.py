"""
①chat model
"""
from langchain.agents import create_agent
from langchain_core.messages import HumanMessage, AIMessage
from model.factory import chat_model
from utils.prompt_loader import load_system_prompts
from agent.tools.agent_tools import (rag_summarize, get_weather, get_user_location, get_user_id,
                                     get_current_month, fetch_external_data, fill_context_for_report)
from agent.tools.middleware import monitor_tool, log_before_model, report_prompt_switch


def _to_langchain_messages(messages: list[dict]):
    """把 session 里的 {role, content} 字典列表转成 LangChain 消息对象列表"""
    return [
        HumanMessage(content=m["content"]) if m["role"] == "user"
        else AIMessage(content=m["content"])
        for m in messages
    ]


def _extract_usage(message):
    """从 AIMessage 中提取 token 用量（兼容不同 provider 的字段名）"""
    um = getattr(message, "usage_metadata", None) or {}
    pt = um.get("input_tokens", um.get("prompt_tokens", 0)) or 0
    ct = um.get("output_tokens", um.get("completion_tokens", 0)) or 0
    return pt, ct


class ReactAgent:
    
    #初始化函数（只要写下reactagent就执行）
    def __init__(self):
        self.agent = create_agent(
            model=chat_model,
            system_prompt=load_system_prompts(),
            tools=[rag_summarize, get_weather, get_user_location, get_user_id,
                   get_current_month, fetch_external_data, fill_context_for_report],
            middleware=[monitor_tool, log_before_model, report_prompt_switch],
        )
        # 累计 token 用量（统计 API 成本用）
        self.usage_tokens = {"prompt": 0, "completion": 0}

    #流水线输出函数：接收最近 N 条历史消息（含当前问题），让 Agent 看到前几轮对话
    def execute_stream(self, messages: list[dict]):
        input_dict = {
            "messages": _to_langchain_messages(messages),
        }

        # 第三个参数context就是上下文runtime中的信息，就是我们做提示词切换的标记
        for chunk in self.agent.stream(input_dict, stream_mode="values", context={"report": False}):
            latest_message = chunk["messages"][-1]
            if latest_message.content:
                yield latest_message.content.strip() + "\n"

            # 累积本轮 token 用量（供 app.py 统计成本）
            pt, ct = _extract_usage(latest_message)
            self.usage_tokens["prompt"] += pt
            self.usage_tokens["completion"] += ct


if __name__ == '__main__':
    agent = ReactAgent()

    for chunk in agent.execute_stream([{"role": "user", "content": "给我生成我的使用报告"}]):
        print(chunk, end="", flush=True)
