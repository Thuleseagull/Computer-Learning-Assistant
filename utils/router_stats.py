import sqlite3
import os
from datetime import datetime
from utils.path_tool import get_abs_path
from utils.logger_handler import logger
from utils.config_handler import rag_conf

DB_PATH = get_abs_path("logs/router_stats.db")

# 成本估算单价（元/千token，来自 config/rag.yml）
INPUT_PRICE = float(rag_conf.get("llm_input_price_per_1k", 0.0024))
OUTPUT_PRICE = float(rag_conf.get("llm_output_price_per_1k", 0.0096))


def _connect():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = sqlite3.connect(DB_PATH)

    # 计数表（route -> count，用于页面展示）
    conn.execute(
        "CREATE TABLE IF NOT EXISTS router_stats("
        "route TEXT PRIMARY KEY,"
        "count INTEGER NOT NULL DEFAULT 0)"
    )

    # 明细表（每次对话一行：路由结果/时间/耗时/token 用量）
    conn.execute(
        "CREATE TABLE IF NOT EXISTS router_log("
        "id INTEGER PRIMARY KEY AUTOINCREMENT,"
        "route TEXT NOT NULL,"
        "created_at TEXT NOT NULL,"
        "latency_ms REAL,"
        "prompt_tokens INTEGER DEFAULT 0,"
        "completion_tokens INTEGER DEFAULT 0)"
    )
    conn.commit()
    return conn


def record_route(route: str, latency_ms: float = None,
                 prompt_tokens: int = 0, completion_tokens: int = 0):
    """记录一次路由结果：更新计数表 + 写入明细表"""
    conn = _connect()
    try:
        # 计数
        conn.execute(
            "INSERT INTO router_stats(route, count) VALUES(?, 1) "
            "ON CONFLICT(route) DO UPDATE SET count = count + 1",
            (route,),
        )
        # 明细
        conn.execute(
            "INSERT INTO router_log(route, created_at, latency_ms, prompt_tokens, completion_tokens) "
            "VALUES(?, ?, ?, ?, ?)",
            (route, datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
             latency_ms, prompt_tokens, completion_tokens),
        )
        conn.commit()
    except Exception as e:
        logger.error(f"[router_stats]记录失败：{e}")
    finally:
        conn.close()


def get_stats() -> dict:
    """页面展示用：{route: count}"""
    conn = _connect()
    try:
        rows = conn.execute("SELECT route, count FROM router_stats").fetchall()
        return {route: count for route, count in rows}
    finally:
        conn.close()


def get_detailed_stats() -> dict:
    """汇总明细数据：轮次/延迟/token/成本/节省估算（简历数据来源）"""
    conn = _connect()
    try:
        total = conn.execute("SELECT COUNT(*) FROM router_log").fetchone()[0]

        local_row = conn.execute(
            "SELECT COUNT(*), AVG(latency_ms) FROM router_log WHERE route='local'"
        ).fetchone()

        agent_row = conn.execute(
            "SELECT COUNT(*), AVG(latency_ms), SUM(prompt_tokens), SUM(completion_tokens) "
            "FROM router_log WHERE route='agent'"
        ).fetchone()
    finally:
        conn.close()

    local_count = local_row[0] or 0
    local_latency = local_row[1]
    agent_count = agent_row[0] or 0
    agent_latency = agent_row[1]
    agent_pt = agent_row[2] or 0
    agent_ct = agent_row[3] or 0

    # 云端真实成本
    cloud_cost = agent_pt / 1000 * INPUT_PRICE + agent_ct / 1000 * OUTPUT_PRICE

    # 节省估算：本地轮次若也走云端，按云端平均每轮 token 折算
    saved_cost = 0.0
    if agent_count > 0 and local_count > 0:
        avg_pt = agent_pt / agent_count
        avg_ct = agent_ct / agent_count
        saved_cost = (avg_pt / 1000 * INPUT_PRICE + avg_ct / 1000 * OUTPUT_PRICE) * local_count

    return {
        "total": total,
        "local_count": local_count,
        "agent_count": agent_count,
        "local_ratio": (local_count / total * 100) if total else 0,
        "local_avg_latency_ms": local_latency,
        "agent_avg_latency_ms": agent_latency,
        "agent_prompt_tokens": agent_pt,
        "agent_completion_tokens": agent_ct,
        "cloud_cost_yuan": cloud_cost,
        "estimated_saved_cost_yuan": saved_cost,
    }
