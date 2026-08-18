# 湖南大学计算机专业学习助手

基于 **LangChain + LangGraph + RAG** 构建的计算机专业课程智能学习助手，支持课程知识检索问答、历年考点解析与个性化学习报告生成。

## 项目亮点

- **ReAct Agent 架构**：基于 LangGraph 实现「思考→行动→观察→再思考」自主推理循环
- **RAG 检索增强**：ChromaDB 向量数据库 + 通义千问 text-embedding-v4，精准检索计算机专业课程资料与历年试卷
- **动态提示词切换**：通过 LangGraph 中间件（Middleware）实现客服模式与报告生成模式的自动切换
- **工具调用体系**：集成 7 个自定义工具（知识检索、真实天气/IP 定位、用户身份、当前月份、外部学习记录、报告上下文），支持"定位→查天气→给建议"完整工具链
- **多模型降本**：关键词+本地模型意图分类的路由，简单对话走本地 Ollama 3.4B，复杂任务走云端通义千问
- **真实数据集成**：天气与定位工具接入 Open-Meteo / ip-api 免费 API，含超时与异常降级容错
- **流式输出**：基于 Streamlit 实现实时流式对话体验，统计持久化至 SQLite

## 技术架构

```
用户输入 → Streamlit UI
              ↓
    route_query（路由判断）
         ↓           ↓
   本地 Ollama    ReactAgent (LangGraph)
   (免费/离线)         ↓
              ┌─────────┼─────────┐
              ↓         ↓         ↓
            Tools    Middleware   RAG Service
              ↓         ↓         ↓
        7个工具   监控/日志/   ChromaDB
       (含真实API) 提示词切换   向量检索
                           ↓
              SQLite 统计 / 成本 / 延迟
```

### 技术栈

| 层级 | 技术 | 版本 |
|------|------|------|
| Agent 框架 | LangChain + LangGraph | 1.3.0 / 1.2.0 |
| 大语言模型 | 阿里云通义千问 qwen3-max | - |
| 本地模型 | Ollama smallthinker | 3.4B Q8_0 |
| 嵌入模型 | text-embedding-v4 | - |
| 向量数据库 | ChromaDB | 1.5.x |
| Web 界面 | Streamlit | 1.58.x |
| 文档解析 | PyPDF | 6.x |
| 持久化 | SQLite（路由统计） | - |
| 外部 API | Open-Meteo、ip-api.com | 免费无 key |

## 项目结构

```
AI_RAG_Agentproject/
├── app.py                         # Streamlit Web 主入口（路由 + 统计）
├── requirements.txt               # Python 依赖
├── config/                        # YAML 配置文件
│   ├── rag.yml                    # 模型配置（含成本估算单价）
│   ├── chroma.yml                 # 向量库配置
│   ├── agent.yml                  # Agent 配置
│   └── prompts.yml                # 提示词路径配置
├── agent/                         # Agent 核心
│   ├── react_agent.py             # ReAct Agent（含 token 采集）
│   └── tools/
│       ├── agent_tools.py         # 7 个自定义工具（含真实 API）
│       └── middleware.py          # 中间件（监控/日志/提示词切换）
├── rag/                           # RAG 检索服务
│   ├── rag_service.py             # 检索+总结链
│   └── vector_store.py            # 向量库管理（MD5 增量去重）
├── router/                        # 模型路由（关键词+本地分类）
│   └── query_router.py            # 路由判断
├── model/                         # 模型工厂
│   └── factory.py                 # Chat/Embedding 模型工厂
├── utils/                         # 工具模块
│   ├── config_handler.py          # YAML 配置加载
│   ├── file_handler.py            # PDF/TXT 递归扫描
│   ├── logger_handler.py          # 日志系统
│   ├── local_model_loader.py      # Ollama 懒加载
│   ├── path_tool.py               # 路径工具
│   ├── prompt_loader.py           # 提示词加载
│   ├── router_stats.py            # 路由统计（SQLite）
│   └── stats_report.py            # 统计报告生成
├── scripts/                       # 可执行脚本
│   └── run_benchmark.py            # 路由对比实验
├── prompts/                       # 提示词模板
│   ├── main_prompt.txt            # 学习助手主提示词
│   ├── rag_summarize.txt          # RAG 总结提示词
│   └── report_prompt.txt          # 学习报告提示词
├── data/                          # 知识库（计算机专业历年试卷）
│   ├── 计算机类/
│   │   ├── 操作系统/
│   │   ├── 数据结构/
│   │   ├── 算法设计与分析/
│   │   ├── 数据库系统/
│   │   └── ...                    # 50+ 历年试卷
│   └── external/records.csv       # 模拟学习管理系统
└── logs/                          # 运行日志 + SQLite 统计
```

## 快速开始

### 环境要求

- Python 3.10+
- 阿里云 DashScope API Key（[免费申请](https://dashscope.console.aliyun.com/)）
- Ollama + smallthinker 模型（本地，已部署于 `D:\daily software\AI_model`）

### 本地运行

```bash
# 1. 克隆仓库
git clone https://github.com/YOUR_USERNAME/learn-assistant.git
cd learn-assistant

# 2. 安装依赖
pip install -r requirements.txt

# 3. 设置 API Key（Windows PowerShell）
$env:DASHSCOPE_API_KEY = "your_api_key_here"

# 4. 启动 Ollama（拉起本地模型服务）
ollama list        # 自动拉起服务
ollama pull smallthinker   # 如未下载

# 5. 加载知识库到向量数据库（首次运行）
python rag/vector_store.py

# 6. 启动应用
streamlit run app.py
```

浏览器打开 `http://localhost:8501` 即可使用。

## 功能演示

### 课程知识问答
用户可以咨询数据结构、操作系统、计算机网络、数据库、算法等课程问题，Agent 通过 RAG 检索历年试卷与课程资料后给出专业解答。

### 工具链示例
当用户问"今天天气适合去图书馆自习吗"，Agent 会自动：
1. 调用 `get_user_location` 获取 IP 定位的真实城市
2. 调用 `get_weather` 查询该城市实时天气
3. 综合判断并给出建议

### 个性化学习报告
当用户请求"生成我的学习报告"时，Agent 会自动：
1. 获取用户 ID → 2. 获取当前月份 → 3. 触发报告模式 → 4. 检索学习记录 → 5. 生成 Markdown 格式学习情况报告与复习建议

### 降本路由
简单对话（"你好/谢谢/在吗"）由本地 Ollama 模型处理（约 20% 对话），完全免费；领域问题走云端通义千问。统计与成本数据持久化至 SQLite，可在页面底部查看累计调用次数。

## 核心设计

### ReAct Agent 循环
Agent 遵循「思考→行动→观察→再思考」的推理范式，每次行动前先思考是否需要调用工具、调用哪个工具、获取什么信息。

### 中间件机制
- `monitor_tool`：工具调用监控与日志
- `log_before_model`：模型调用前日志记录
- `report_prompt_switch`：基于运行时上下文的动态提示词切换（学习问答 ↔ 报告生成）

### RAG 检索
使用 ChromaDB 存储向量化知识库（支持课程子目录递归加载），检索 top-3 相关文档片段，提交给 LLM 总结后生成专业回答。MD5 指纹实现增量去重，避免重复灌库。

### 模型路由
- **关键词优先**：领域词（如"算法/进程/TCP"）直接走云端 Agent
- **寒暄兜底**：常见寒暄词走本地 Ollama
- **本地模型分类**：无关键词长尾请求由本地 smallthinker 意图分类兜底
- **降级容错**：所有外部 API 调用 5s 超时 + try/except 异常降级

## 演示与统计

```bash
# 跑路由对比实验（产出简历数据）
python scripts/run_benchmark.py

# 生成累计统计报告
python -m utils.stats_report

# 报告输出到 logs/stats_report.md
```

## License

MIT License - 详见 [LICENSE](LICENSE) 文件。