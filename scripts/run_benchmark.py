"""
模型路由对比实验：验证分流能减少多少 API 调用量
用法：
    python scripts/run_benchmark.py            # 快速模式（纯关键词判断，无需 API key）
    python scripts/run_benchmark.py --real     # 真实模式（无关键词样本真实调用本地模型分类）
输出：logs/benchmark_report.md
"""
import sys
import argparse
from datetime import datetime

sys.path.insert(0, ".")   # 允许从项目根目录外调用

from utils.path_tool import get_abs_path
from utils.config_handler import rag_conf

INPUT_PRICE = float(rag_conf.get("llm_input_price_per_1k", 0.0024))
OUTPUT_PRICE = float(rag_conf.get("llm_output_price_per_1k", 0.0096))

# 云端 Agent 每轮平均 token（DB 无数据时的估算基线）
DEFAULT_PT_PER_ROUND = 1500
DEFAULT_CT_PER_ROUND = 800

# 关键词列表与 router/query_router.py 保持一致（此处内联避免 import 云端模型）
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

# 50 条测试样本：10 寒暄 + 35 领域（含关键词） + 5 边界（无关键词，真实模式走本地模型分类）
SAMPLES = [
    # --- 寒暄（10）---
    "你好", "谢谢", "再见", "在吗", "嗨", "你是谁", "随便聊聊",
    "早上好", "拜拜", "辛苦了",
    # --- 领域（35，含关键词）---
    "操作系统进程调度有哪几种算法", "数据结构红黑树怎么理解",
    "计算机网络TCP三次握手过程", "数据库事务隔离级别有哪些",
    "编译原理LL(1)文法怎么构造", "算法动态规划和贪心的区别",
    "操作系统虚拟内存怎么实现", "数据库索引为什么用B+树",
    "进程和线程的区别", "TCP和UDP的区别", "怎么准备数据结构考试",
    "操作系统期末试卷哪里有", "计算机网络常考考点", "如何复习编译原理",
    "链表和数组的区别", "二叉树遍历有几种方式", "快速排序的时间复杂度",
    "死锁产生的四个必要条件", "SQL注入怎么防范", "HTTP和HTTPS的区别",
    "帮我生成我的学习报告", "查一下我的学习情况", "我的薄弱知识点有哪些",
    "今天天气适合去图书馆自习吗", "帮我对比数据库和操作系统的学习难度",
    "栈和队列的区别", "哈希冲突怎么解决", "图的遍历算法",
    "操作系统的页面置换算法", "数据库范式怎么理解", "二分查找的实现",
    "递归和迭代的区别", "线程同步有哪几种方式", "TCP拥塞控制",
    "计算机组成原理Cache映射方式",
    # --- 边界（5，无关键词 → 真实模式走本地模型分类）---
    "这个知识点重要吗", "我该怎么学", "期末会考吗",
    "有没有重点", "推荐看什么书",
]


def _route_quick(text: str) -> str:
    """快速模式：纯关键词判断，无关键词保守走云端（不调用任何模型）"""
    if any(k in text for k in STRONG_AGENT_KEYWORDS):
        return "agent"
    if any(k in text for k in SIMPLE_KEYWORDS):
        return "local"
    return "agent"


def _route_real(text: str) -> str:
    """真实模式：与线上一致的路由逻辑（无关键词样本会真实调用本地模型分类）"""
    from router.query_router import route_query
    return route_query(text)


def estimate_round_cost(pt: int, ct: int) -> float:
    return pt / 1000 * INPUT_PRICE + ct / 1000 * OUTPUT_PRICE


def run(real_mode: bool) -> str:
    route_fn = _route_real if real_mode else _route_quick

    results = []
    local_count = 0
    agent_count = 0
    for s in SAMPLES:
        r = route_fn(s)
        results.append((s, r))
        if r == "local":
            local_count += 1
        else:
            agent_count += 1

    cost_per_agent_round = estimate_round_cost(DEFAULT_PT_PER_ROUND, DEFAULT_CT_PER_ROUND)
    routed_cost = agent_count * cost_per_agent_round
    baseline_cost = len(SAMPLES) * cost_per_agent_round
    saved_cost = baseline_cost - routed_cost
    saved_rounds = len(SAMPLES) - agent_count

    mode_label = "真实模式（本地模型参与边界样本分类）" if real_mode else "快速模式（纯关键词判断）"

    lines = []
    lines.append("# 模型路由对比实验报告\n")
    lines.append(f"生成时间：{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
    lines.append(f"运行模式：{mode_label}\n")
    lines.append(f"样本量：{len(SAMPLES)} 条（寒暄 10 / 领域 35 / 边界 5）\n")
    lines.append(f"估算单价：输入 ¥{INPUT_PRICE}/千token，输出 ¥{OUTPUT_PRICE}/千token（估算）\n")
    lines.append(f"云端 Agent 平均每轮 token 基线：{DEFAULT_PT_PER_ROUND} in / {DEFAULT_CT_PER_ROUND} out\n")

    lines.append("## 一、路由模式（开启分流）\n")
    lines.append("| 指标 | 数值 |")
    lines.append("|---|---|")
    lines.append(f"| 本地处理 | {local_count} 轮（{local_count/len(SAMPLES)*100:.1f}%） |")
    lines.append(f"| 云端处理 | {agent_count} 轮 |")
    lines.append(f"| 路由模式估算成本 | ¥{routed_cost:.4f} |\n")

    lines.append("## 二、对照模式（关闭分流，全走云端）\n")
    lines.append(f"- 云端处理：{len(SAMPLES)} 轮")
    lines.append(f"- 对照模式估算成本：¥{baseline_cost:.4f}\n")

    lines.append("## 三、对比结论（简历数据）\n")
    lines.append(f"- **减少云端 API 调用：{saved_rounds} 轮（{saved_rounds/len(SAMPLES)*100:.0f}%）**")
    lines.append(f"- **估算节省成本：¥{saved_cost:.4f}（按 qwen-max 计费估算）**\n")
    lines.append("> 说明：以上为 50 条样本的一次性快照；持续使用请运行 `python -m utils.stats_report` 查看累计统计。\n")

    lines.append("## 四、逐条路由明细\n")
    lines.append("| 样本 | 路由 |")
    lines.append("|---|---|")
    for s, r in results:
        lines.append(f"| {s} | {r} |")

    report = "\n".join(lines)
    report_path = get_abs_path("logs/benchmark_report.md")
    with open(report_path, "w", encoding="utf-8") as f:
        f.write(report)
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description="模型路由对比实验")
    parser.add_argument("--real", action="store_true", help="真实模式：边界样本调用本地模型分类")
    args = parser.parse_args()

    print(run(real_mode=args.real))
    print(f"\n报告已保存: {get_abs_path('logs/benchmark_report.md')}")
