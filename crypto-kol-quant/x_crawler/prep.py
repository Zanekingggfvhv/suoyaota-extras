"""
Serenity X Crawler — prep.py
月度汇总器 — 聚合所有用户的月度摘要，刷新统计数据。

使用方式：
    python prep.py --month 2026-07

输出:
    - 每位用户的月度统计
    - 跨用户信号（共识方向、新兴主题）
    - _monthly_stats.json
"""
import json
import os
import argparse
from datetime import datetime
from collections import Counter, defaultdict


ABSTRACTS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "abstracts")


def load_month_abstracts(month: str) -> dict:
    """加载指定月份的所有用户摘要"""
    month_dir = os.path.join(ABSTRACTS_DIR, month)
    if not os.path.exists(month_dir):
        print(f"❌ 目录不存在: {month_dir}")
        return {}
    
    users_data = {}
    for filename in os.listdir(month_dir):
        if filename.endswith(".json") and not filename.startswith("_"):
            filepath = os.path.join(month_dir, filename)
            with open(filepath, "r", encoding="utf-8") as f:
                data = json.load(f)
                username = data.get("username", filename.replace(".json", ""))
                users_data[username] = data
    
    return users_data


def compute_user_stats(user_data: dict) -> dict:
    """计算单个用户的统计数据"""
    abstracts = user_data.get("abstracts", [])
    if not abstracts:
        return {"post_count": 0}
    
    # 方向统计
    directions = Counter(a.get("direction", "neutral") for a in abstracts)
    total = sum(directions.values())
    
    # 资产统计
    all_assets = []
    for a in abstracts:
        all_assets.extend(a.get("assets_mentioned", []))
    assets_counter = Counter(all_assets)
    
    # 类别统计
    all_categories = []
    for a in abstracts:
        all_categories.extend(a.get("categories", []))
    categories_counter = Counter(all_categories)
    
    # 时间框架统计
    timeframes = Counter(a.get("timeframe", "swing") for a in abstracts)
    
    # 互动统计
    total_engagement = {
        "total_likes": sum(a.get("engagement", {}).get("likes", 0) for a in abstracts),
        "total_reposts": sum(a.get("engagement", {}).get("reposts", 0) for a in abstracts),
        "total_replies": sum(a.get("engagement", {}).get("replies", 0) for a in abstracts),
    }
    
    return {
        "post_count": len(abstracts),
        "directional_bias": {
            "bullish": directions.get("bullish", 0) / total if total else 0,
            "bearish": directions.get("bearish", 0) / total if total else 0,
            "neutral": directions.get("neutral", 0) / total if total else 0,
        },
        "top_assets": assets_counter.most_common(10),
        "category_distribution": dict(categories_counter.most_common()),
        "timeframe_distribution": dict(timeframes.most_common()),
        "engagement": total_engagement,
    }


def compute_cross_user_signals(users_stats: dict) -> dict:
    """计算跨用户信号"""
    # 共识方向
    all_directions = Counter()
    all_assets = Counter()
    
    for username, stats in users_stats.items():
        bias = stats.get("directional_bias", {})
        if bias.get("bullish", 0) > 0.5:
            all_directions["bullish"] += 1
        elif bias.get("bearish", 0) > 0.5:
            all_directions["bearish"] += 1
        else:
            all_directions["neutral"] += 1
        
        for asset, _ in stats.get("top_assets", []):
            all_assets[asset] += 1
    
    total = sum(all_directions.values())
    
    return {
        "consensus_direction": {
            direction: count / total if total else 0
            for direction, count in all_directions.most_common()
        },
        "most_discussed_assets": all_assets.most_common(10),
        "total_users_analyzed": len(users_stats),
    }


def prep_month(month: str):
    """汇总指定月份的数据"""
    print(f"📊 Serenity X Crawler — 月度汇总: {month}\n")
    
    users_data = load_month_abstracts(month)
    if not users_data:
        print("没有找到数据")
        return
    
    print(f"找到 {len(users_data)} 位用户的摘要\n")
    
    # 计算每位用户的统计
    users_stats = {}
    for username, data in users_data.items():
        stats = compute_user_stats(data)
        users_stats[username] = stats
        
        print(f"👤 {username}")
        print(f"   推文数: {stats['post_count']}")
        if stats.get("directional_bias"):
            bias = stats["directional_bias"]
            print(f"   方向偏好: 📈 {bias['bullish']:.0%} | 📉 {bias['bearish']:.0%} | ➖ {bias['neutral']:.0%}")
        if stats.get("top_assets"):
            assets = ", ".join(f"{a}({c})" for a, c in stats["top_assets"][:5])
            print(f"   提及资产: {assets}")
        print()
    
    # 跨用户信号
    cross_signals = compute_cross_user_signals(users_stats)
    
    print("📈 跨用户信号:")
    print(f"   共识方向: {cross_signals['consensus_direction']}")
    print(f"   最热资产: {', '.join(a for a, _ in cross_signals['most_discussed_assets'][:5])}")
    
    # 保存月度统计
    monthly_stats = {
        "month": month,
        "generated_at": datetime.now().isoformat(),
        "users_count": len(users_data),
        "users": users_stats,
        "cross_user_signals": cross_signals,
    }
    
    output_path = os.path.join(ABSTRACTS_DIR, month, "_monthly_stats.json")
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(monthly_stats, f, ensure_ascii=False, indent=2)
    
    print(f"\n📁 月度统计已保存到 {output_path}")


def main():
    parser = argparse.ArgumentParser(description="Serenity X Crawler — 月度汇总")
    parser.add_argument("--month", default=datetime.now().strftime("%Y-%m"), help="月份 (YYYY-MM)")
    args = parser.parse_args()
    
    prep_month(args.month)


if __name__ == "__main__":
    main()
