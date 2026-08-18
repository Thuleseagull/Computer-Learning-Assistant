import time
import random

import streamlit as st   #引入网页构建工具
from agent.react_agent import ReactAgent  
from agent.tools.agent_tools import user_ids   #候选用户ID列表（单一数据源）
from router.query_router import route_query                 #路由判断
from utils.router_stats import record_route, get_stats      #路由统计（SQLite持久化）
from utils.local_model_loader import get_local_model        #本地模型懒加载

# 标题，并画上分割线
st.title("湖南大学计算机专业学习助手")
st.divider()

#状态管理机制 **①**
if "agent" not in st.session_state:

    #检查agent，如果没有创建agent
    st.session_state["agent"] = ReactAgent()

if "message" not in st.session_state:

    #检查聊天记录，~
    st.session_state["message"] = []

if "user_id" not in st.session_state:

    #首次进入会话时随机分配一个用户ID，整个会话内不再变化（get_user_id 工具从 session 读取）
    st.session_state["user_id"] = random.choice(user_ids)

for message in st.session_state["message"]:
    #每次刷新，显示历史聊天记录
    st.chat_message(message["role"]).write(message["content"])

# 用户输入提示词，聊天框
prompt = st.chat_input()

#如果输入内容了，先写进message
if prompt:
    st.chat_message("user").write(prompt)
    st.session_state["message"].append({"role": "user", "content": prompt})

    #路由判断（统计在分支执行后统一入库）
    route = route_query(prompt)

    #思考转圈圈
    response_messages = []

    if route == "local":
        # ===== 本地分支：本地小模型直接回答（免费） =====
        t0 = time.time()
        with st.spinner("学习助理思考中...（本地模型）"):
            local_reply = get_local_model().invoke(prompt).content
            response_messages.append(local_reply)
            st.chat_message("assistant").write(local_reply)
        latency_ms = (time.time() - t0) * 1000
        record_route("local", latency_ms=latency_ms)

    else:
        # ===== 云端分支：Agent 流式回答 =====
        t0 = time.time()
        agent = st.session_state["agent"]
        prev_pt = agent.usage_tokens["prompt"]
        prev_ct = agent.usage_tokens["completion"]

        with st.spinner("学习助理思考中...（云端推理）"):

            #流式输出：传最近 6 条消息（含刚发的当前问题），让 Agent 看到前几轮对话
            res_stream = agent.execute_stream(st.session_state["message"][-6:])

            #把AI输出存储response message
            def capture(generator, cache_list):

                for chunk in generator:
                    cache_list.append(chunk)

                    for char in chunk:
                        time.sleep(0.01)
                        yield char

            #创建客服聊天气泡；write_stream流式输出；capture显示LLM结果并存入response消息列表
            st.chat_message("assistant").write_stream(capture(res_stream, response_messages))

        latency_ms = (time.time() - t0) * 1000
        # 本轮新增的 token 用量 = 当前累计 - 调用前累计
        pt = agent.usage_tokens["prompt"] - prev_pt
        ct = agent.usage_tokens["completion"] - prev_ct
        record_route("agent", latency_ms=latency_ms, prompt_tokens=pt, completion_tokens=ct)

    # 刷新页面统计
    st.session_state["router_stats"] = get_stats()

    #两个分支共用：把回答存入聊天记录（保证多轮记忆连续）
    st.session_state["message"].append({"role": "assistant", "content": response_messages[-1]})

    #强制刷新，重新运行脚本
    st.rerun()

#页面底部常驻：路由统计展示（每次渲染都会执行，刷新不丢）
stats = st.session_state.get("router_stats", {"local": 0, "agent": 0})
st.caption(f"累计：本地 {stats.get('local', 0)} 次 / 云端 {stats.get('agent', 0)} 次")

'''
①streamlit每次用户交互都会重新执行，使用session可保留记忆
②全局重新执行（换取开发简单） + 局部缓存（换取运行性能）
'''
