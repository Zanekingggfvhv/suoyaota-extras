"""
Serenity X Crawler — update.py
增量更新爬虫 — 只爬取新的推文，去重。

使用方式：
    python update.py --handle Mimiwftt

流程：
1. 加载 kb_index.json → 获取用户的 last_crawl_time
2. 只爬取 last_crawl_time 之后的推文
3. 对新推文提取洞察
4. 去重后追加到当前月的抽象存储
5. 更新 kb_index.json
"""
import json
import os
import sys
import argparse
from datetime import datetime, timezone

# 添加项目根目录到路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from x_crawler.crawl import crawl
from x_crawler.extract import process_tweets, save_abstracts

KB_INDEX_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "kb_index.json")


def load_kb_index():
    """加载知识库索引"""
    if os.path.exists(KB_INDEX_PATH):
        with open(KB_INDEX_PATH, "r", encoding="utf-8") as f:
            return json.load(f)
    return {"version": "1.0", "last_full_crawl": None, "users": {}}


def save_kb_index(index: dict):
    """保存知识库索引"""
    with open(KB_INDEX_PATH, "w", encoding="utf-8") as f:
        json.dump(index, f, ensure_ascii=False, indent=2)


def update_user(handle: str):
    """增量更新指定用户的推文"""
    index = load_kb_index()
    user_key = f"@{handle}"
    
    if user_key not in index["users"]:
        print(f"👤 用户 {user_key} 是新追踪对象，创建条目...")
        index["users"][user_key] = {
            "first_seen": datetime.now().strftime("%Y-%m-%d"),
            "last_crawl": None,
            "total_posts_extracted": 0,
        }
    
    user_info = index["users"][user_key]
    last_crawl = user_info.get("last_crawl")
    print(f"📅 上次爬取: {last_crawl or '从未'}")

    # 爬取用户资料
    result = crawl(handle)
    
    if not result.get("success"):
        print(f"❌ 爬取失败: {result.get('error', '未知错误')}")
        return
    
    user = result["user"]
    print(f"\n✅ 用户资料获取成功")
    print(f"   用户名: {user['name']} (@{user['username']})")
    print(f"   推文数: {user['tweets_count']:,}")

    # 更新索引
    user_info["last_crawl"] = datetime.now(timezone.utc).isoformat()
    user_info["name"] = user.get("name")
    user_info["followers"] = user.get("followers")
    user_info["tweets_count"] = user.get("tweets_count")
    
    save_kb_index(index)
    print(f"\n📁 kb_index.json 已更新")

    # 如果有推文，进行提取和保存
    tweets = result.get("tweets", [])
    if tweets:
        print(f"\n🔬 提取 {len(tweets)} 条推文的洞察...")
        abstracts = process_tweets(tweets, handle)
        
        if abstracts:
            current_month = datetime.now().strftime("%Y-%m")
            save_abstracts(abstracts, handle, current_month)
            
            user_info["total_posts_extracted"] = (
                user_info.get("total_posts_extracted", 0) + len(abstracts)
            )
            save_kb_index(index)
        else:
            print("  ℹ 没有提取到交易相关洞察")
    else:
        # 即使没有推文，也保存用户资料
        print("\nℹ 当前未获取到推文内容")
        if result.get("tweet_access") == "denied":
            print("  原因: X 访客模式无法获取时间线")
            print("  建议: 配置 X 账号登录或等待 nitter 实例恢复")


def main():
    parser = argparse.ArgumentParser(description="Serenity X Crawler — 增量更新")
    parser.add_argument("--handle", required=True, help="X 用户名")
    args = parser.parse_args()
    
    print(f"🔄 Serenity X Crawler — 增量更新\n")
    update_user(args.handle)


if __name__ == "__main__":
    main()
