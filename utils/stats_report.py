"""
生成路由统计报告（简历数据来源）
用法：python utils/stats_report.py
输出：logs/stats_report.md
"""
from datetime import datetime
from utils.path_tool import get_abs_path
from utils.router_stats import get_detailed_stats


def _fmt_yuan(v: float) -> str:
    return f"¥{v:.4f}"


def generate_report() -> str:
    s = get_detailed_stats()
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    lines = []
    lines.append("# 智扫通 · 模型路由统计报告\n")
    lines.append(f"生成时间：{now}\n")

    lines.append("## 一、分流概览\n")
    lines.append("| 指标 | 数值 |")
    lines.append("|---|---|")
    lines.append(f"| 总对话轮次 | {s['total']} |")
    lines.append(f"| 本地模型处理（local） | {s['local_count']} 轮 |")
    lines.append(f"| 云端 Agent 处理（agent） | {s['agent_count']} 轮 |")
    lines.append(f"| **本地分流占比** | **{s['local_ratio']:.1f}%** |\n")

    lines.append("## 二、API 调用量与成本（云端部分）\n")
    lines.append("| 指标 | 数值 |")
    lines.append("|---|---|")
    lines.append(f"| 输入 tokens | {s['agent_prompt_tokens']:,} |")
    lines.append(f"| 输出 tokens | {s['agent_completion_tokens']:,} |")
    lines.append(f"| 云端累计成本（估算） | {_fmt_yuan(s['cloud_cost_yuan'])} |")
    lines.append(f"| 本地分流节省成本（估算） | {_fmt_yuan(s['estimated_saved_cost_yuan'])} |\n")

    lines.append("## 三、响应延迟对比\n")
    lines.append("| 路径 | 平均延迟 |")
    lines.append("|---|---|")
    la = f"{s['local_avg_latency_ms']:.0f} ms" if s['local_avg_latency_ms'] else "-"
    aa = f"{s['agent_avg_latency_ms']:.0f} ms" if s['agent_avg_latency_ms'] else "-"
    lines.append(f"| 本地模型 | {la} |")
    lines.append(f"| 云端 Agent | {aa} |")

    if s['local_avg_latency_ms'] and s['agent_avg_latency_ms']:
        speedup = s['agent_avg_latency_ms'] / s['local_avg_latency_ms']
        lines.append(f"\n> 简单问答本地响应比云端快 **{speedup:.1f} 倍**")

    report = "\n".join(lines)
    report_path = get_abs_path("logs/stats_report.md")
    with open(report_path, "w", encoding="utf-8") as f:
        f.write(report)

    return report


if __name__ == '__main__':
    print(generate_report())
    print(f"\n报告已保存: {get_abs_path('logs/stats_report.md')}")
