from model.factory import local_model
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import JsonOutputParser

STRONG_AGENT_KEYWORDS = [
    "报告", "课程", "作业", "考试", "试卷", "复习", "实验", "代码",
    "算法", "数据结构", "操作系统", "网络", "数据库", "编译", "编程",
    "天气", "湿度", "怎么", "为什么", "题目", "考点", "知识点",
    "链表", "二叉树", "排序", "进程", "线程", "调度", "SQL", "HTTP", "TCP",
]

SIMPLE_KEYWORDS = [
    "你好", "谢谢", "再见", "你是谁", "随便聊聊", "在吗", "嗨", "哈喽",
    "早上好", "下午好", "晚上好", "拜拜", "辛苦了", "嗯嗯", "好的", "感谢", "晚安",
]

#自定义判断函数
def _has_keyword(text: str, keywords) -> bool:
    return any(keyword in text for keyword in keywords)


#主路由入口
def route_query(text: str) -> str:
    if _has_keyword(text, STRONG_AGENT_KEYWORDS):
        return "agent"

    if _has_keyword(text, SIMPLE_KEYWORDS):
        return "local"

    return _classify_with_local_model(text)


def _classify_with_local_model(text: str) -> str:
    prompt = ChatPromptTemplate.from_messages([
        (
            "system",
            "你是路由判断器。判断用户问题是否需要扫地机器人知识库、工具调用或报告生成。"
            "只需要输出 JSON，例如 {\"route\": \"agent\"} 或 {\"route\": \"local\"}。"
        ),
        ("human", "{text}"),
    ])
    chain = prompt | local_model | JsonOutputParser()

    try:
        result = chain.invoke({"text": text})
        return "agent" if result.get("route") == "agent" else "local"
    except Exception:
        # 分类失败时保守走 Agent，避免漏掉复杂问题
        return "agent"