import os
from utils.logger_handler import logger
from langchain_core.tools import tool
from rag.rag_service import RagSummarizeService
import random
import httpx          # HTTP 客户端：调用天气/IP 定位等外部 API
import streamlit as st
from utils.config_handler import agent_conf
from utils.path_tool import get_abs_path
from datetime import datetime, timezone
from zoneinfo import ZoneInfo 

rag = RagSummarizeService()

user_ids = ["1001", "1002", "1003", "1004", "1005", "1006", "1007", "1008", "1009", "1010",]
month_arr = ["2025-01", "2025-02", "2025-03", "2025-04", "2025-05", "2025-06",
             "2025-07", "2025-08", "2025-09", "2025-10", "2025-11", "2025-12", ]

external_data = {}


@tool(description="从向量存储中检索参考资料")
#传入名叫query的str参数  返回str文字
def rag_summarize(query: str) -> str:
    #调用定义了的rag函数并执行rag_summarize搜索函数
    return rag.rag_summarize(query)


# ===== 真实数据工具：天气 + 定位 =====
# 城市 -> 经纬度映射（Open-Meteo 按经纬度查天气，先把城市名转成坐标）
CITY_COORDS = {
    "北京": (39.9042, 116.4074), "上海": (31.2304, 121.4737),
    "深圳": (22.5431, 114.0579), "广州": (23.1291, 113.2644),
    "合肥": (31.8206, 117.2272), "杭州": (30.2741, 120.1551),
    "成都": (30.5728, 104.0668), "武汉": (30.5928, 114.3055),
    "南京": (32.0603, 118.7969), "西安": (34.3416, 108.9398),
    "重庆": (29.5630, 106.5516), "苏州": (31.2989, 120.5853),
    "天津": (39.3434, 117.3616), "长沙": (28.2282, 112.9388),
    "郑州": (34.7466, 113.6254), "青岛": (36.0671, 120.3826),
}

# Open-Meteo 天气码 -> 中文描述
WEATHER_CODE_MAP = {
    0: "晴", 1: "基本晴朗", 2: "多云", 3: "阴",
    45: "雾", 48: "冻雾",
    51: "毛毛雨", 53: "小雨", 55: "中雨",
    61: "小雨", 63: "中雨", 65: "大雨",
    71: "小雪", 73: "中雪", 75: "大雪",
    80: "阵雨", 81: "强阵雨", 82: "暴雨",
    95: "雷暴", 96: "雷暴伴冰雹", 99: "强雷暴伴冰雹",
}

# 模拟数据兜底（外部 API 不可用时降级使用，保证 Agent 不崩）
FALLBACK_WEATHER = "城市{city}天气为晴天，气温26摄氏度，空气湿度50%，南风1级，AQI21，最近6小时降雨概率极低"


@tool(description="获取指定城市的天气，以消息字符串的形式返回")
def get_weather(city: str) -> str:
    # 城市名 -> 经纬度（不在表里的城市直接降级）
    coords = CITY_COORDS.get(city)
    if not coords:
        return FALLBACK_WEATHER.format(city=city)

    try:
        # 调用 Open-Meteo（免费、无需 key）：按经纬度查实时天气
        resp = httpx.get(
            "https://api.open-meteo.com/v1/forecast",
            params={
                "latitude": coords[0],
                "longitude": coords[1],
                "current_weather": "true",
            },
            timeout=5,          # 5 秒超时，防止外部接口卡死 Agent
        )
        resp.raise_for_status()
        data = resp.json().get("current_weather", {})

        temp = data.get("temperature")          # 摄氏温度
        wind = data.get("windspeed")            # 风速 km/h
        code = data.get("weathercode")          # 天气码（整数）
        desc = WEATHER_CODE_MAP.get(code, f"代码{code}")   # 天气码 -> 中文

        return f"城市{city}当前天气：{desc}，气温{temp}℃，风速{wind}km/h（数据来源：Open-Meteo 实时）"
    except Exception as e:
        # 外部 API 失败：记录日志并降级为模拟数据，不让 Agent 崩
        logger.warning(f"[get_weather]Open-Meteo 调用失败，降级为模拟数据：{e}")
        return FALLBACK_WEATHER.format(city=city)


@tool(description="获取用户所在城市的名称，以纯字符串形式返回")
def get_user_location() -> str:
    try:
        # 通过公网 IP 定位真实城市（ip-api.com 免费接口，无需 key）
        resp = httpx.get("http://ip-api.com/json/?lang=zh-CN", timeout=5)
        resp.raise_for_status()
        city = resp.json().get("city")
        if city:
            return city
        return random.choice(["深圳", "合肥", "杭州"])   # 定位失败降级
    except Exception as e:
        # IP 定位失败：记录日志并降级为随机城市
        logger.warning(f"[get_user_location]IP 定位失败，降级为随机城市：{e}")
        return random.choice(["深圳", "合肥", "杭州"])


@tool(description="获取用户的ID，以纯字符串形式返回")
def get_user_id() -> str:
    try:
        # 从 Streamlit 会话读取稳定用户 ID（app.py 初始化时分配，整个会话内不变）
        return st.session_state.get("user_id", "1001")
    except Exception:
        # 非 Streamlit 环境（命令行测试等）访问 session 会异常，兜底返回 1001
        return "1001"


@tool(description="获取当前月份，以纯字符串形式返回")#保证返回的一定是北京时间
def get_current_month() -> str:
    return datetime.now(ZoneInfo("Asia/Shanghai")).strftime("%Y-%m")


def generate_external_data():
    """
    {
        "user_id": {
            "month" : {"特征": xxx, "效率": xxx, ...}
            "month" : {"特征": xxx, "效率": xxx, ...}
            "month" : {"特征": xxx, "效率": xxx, ...}
            ...
        },
        "user_id": {
            "month" : {"特征": xxx, "效率": xxx, ...}
            "month" : {"特征": xxx, "效率": xxx, ...}
            "month" : {"特征": xxx, "效率": xxx, ...}
            ...
        },
        "user_id": {
            "month" : {"特征": xxx, "效率": xxx, ...}
            "month" : {"特征": xxx, "效率": xxx, ...}
            "month" : {"特征": xxx, "效率": xxx, ...}
            ...
        },
        ...
    }
    :return:
    """
    if not external_data:
        external_data_path = get_abs_path(agent_conf["external_data_path"])

        if not os.path.exists(external_data_path):
            raise FileNotFoundError(f"外部数据文件{external_data_path}不存在")

        with open(external_data_path, "r", encoding="utf-8") as f:
            for line in f.readlines()[1:]:
                arr: list[str] = line.strip().split(",")

                user_id: str = arr[0].replace('"', "")
                feature: str = arr[1].replace('"', "")          # 专业/年级特征
                accuracy: str = arr[2].replace('"', "")         # 各课程练习正确率
                weakness: str = arr[3].replace('"', "")         # 薄弱知识点
                comparison: str = arr[4].replace('"', "")       # 成绩对比
                time: str = arr[5].replace('"', "")

                if user_id not in external_data:
                    external_data[user_id] = {}

                external_data[user_id][time] = {
                    "特征": feature,
                    "正确率": accuracy,
                    "薄弱知识点": weakness,
                    "对比": comparison,
                }


#查用户的历史使用记录
#@tool表示直接给大模型调用的工具，description给LLM看的
@tool(description="从外部学习管理系统中获取指定学生在指定月份的学习记录（课程练习正确率、薄弱知识点），以纯字符串形式返回， 如果未检索到返回空字符串")

#明确输入输出，（输入）->输出
def fetch_external_data(user_id: str, month: str) -> str:

    #调用另一个函数
    generate_external_data()

    #尝试从external中找user_id文件夹里面的month
    try:
        return external_data[user_id][month] #有就返回
    except KeyError:
        #没有就日志里面写上这些
        logger.warning(f"[fetch_external_data]未能检索到用户：{user_id}在{month}的使用记录数据")
        return "" #LLM发现返回为空，自动回复没有


@tool(description="无入参，无返回值，调用后触发中间件自动为报告生成的场景动态注入上下文信息，为后续提示词切换提供上下文信息")
def fill_context_for_report():
    return "fill_context_for_report已调用"
