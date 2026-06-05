"""
使用 snscrape 爬取用户推文（修复 Python 3.14 兼容性问题）
"""
import sys
import os
import json
import importlib
import importlib.util
import importlib.machinery

# ---------------------------------------------------------------------------
# 修复 snscrape 模块加载：Python 3.14 不再支持 find_module()
# ---------------------------------------------------------------------------
PKG_PATH = r'C:\Users\zwang\AppData\Local\Programs\Python\Python314\Lib\site-packages\snscrape'

def _patch_snscrape_modules():
    """手动加载 snscrape.modules.twitter 绕过 __init__ 的自动导入"""
    spec_base = importlib.machinery.ModuleSpec('snscrape', None)
    spec_base.submodule_search_locations = [PKG_PATH]
    module_base = importlib.util.module_from_spec(spec_base)
    sys.modules['snscrape'] = module_base

    # 加载需要的子模块
    for mod_name in ['twitter']:
        mod_path = os.path.join(PKG_PATH, 'modules', f'{mod_name}.py')
        if os.path.exists(mod_path):
            loader = importlib.machinery.SourceFileLoader(
                f'snscrape.modules.{mod_name}', mod_path
            )
            spec = importlib.util.spec_from_loader(
                f'snscrape.modules.{mod_name}', loader, origin=loader.path
            )
            mod = importlib.util.module_from_spec(spec)
            sys.modules[f'snscrape.modules.{mod_name}'] = mod
            loader.exec_module(mod)
    
    # 也加载 base 模块（可能有依赖）
    base_path = os.path.join(PKG_PATH, 'base.py')
    if os.path.exists(base_path):
        loader = importlib.machinery.SourceFileLoader('snscrape.base', base_path)
        spec = importlib.util.spec_from_loader('snscrape.base', loader, origin=loader.path)
        mod = importlib.util.module_from_spec(spec)
        sys.modules['snscrape.base'] = mod
        loader.exec_module(mod)

_patch_snscrape_modules()

from snscrape.modules.twitter import TwitterProfileScraper, TwitterSearchScraper

# ---------------------------------------------------------------------------
# 主逻辑
# ---------------------------------------------------------------------------
USERNAME = "Mimiwftt"
MAX_TWEETS = 500
OUTPUT_FILE = "tweets_output.json"

print(f"🔍 使用 snscrape 爬取 @{USERNAME} 的推文...")
print(f"   目标: {MAX_TWEETS} 条\n")

all_tweets = []

# 尝试方法1：TwitterProfileScraper
print("📌 方法1: TwitterProfileScraper")
try:
    scraper = TwitterProfileScraper(USERNAME)
    for i, tweet in enumerate(scraper.get_items()):
        if i >= MAX_TWEETS:
            break
        all_tweets.append({
            "id": str(tweet.id),
            "text": tweet.rawContent,
            "created_at": str(tweet.date),
            "retweet_count": getattr(tweet, 'retweetCount', 0),
            "favorite_count": getattr(tweet, 'likeCount', 0),
            "reply_count": getattr(tweet, 'replyCount', 0),
            "quote_count": getattr(tweet, 'quoteCount', 0),
            "url": tweet.url,
        })
        if i < 5:
            print(f"  [{i}] {tweet.date}: {tweet.rawContent[:100]}...")
    
    print(f"  → 获取了 {len(all_tweets)} 条推文\n")
except Exception as e:
    print(f"  ✗ 失败: {type(e).__name__}: {e}\n")

# 尝试方法2：如果方法1没有结果，尝试搜索
if len(all_tweets) == 0:
    print("📌 方法2: TwitterSearchScraper")
    try:
        scraper = TwitterSearchScraper(f"from:{USERNAME}")
        for i, tweet in enumerate(scraper.get_items()):
            if i >= MAX_TWEETS:
                break
            all_tweets.append({
                "id": str(tweet.id),
                "text": tweet.rawContent,
                "created_at": str(tweet.date),
                "retweet_count": getattr(tweet, 'retweetCount', 0),
                "favorite_count": getattr(tweet, 'likeCount', 0),
                "reply_count": getattr(tweet, 'replyCount', 0),
                "quote_count": getattr(tweet, 'quoteCount', 0),
                "url": tweet.url,
            })
            if i < 5:
                print(f"  [{i}] {tweet.date}: {tweet.rawContent[:100]}...")
        
        print(f"  → 获取了 {len(all_tweets)} 条推文\n")
    except Exception as e:
        print(f"  ✗ 失败: {type(e).__name__}: {e}\n")

# 保存结果
if all_tweets:
    with open(OUTPUT_FILE, 'w', encoding='utf-8') as f:
        json.dump(all_tweets, f, ensure_ascii=False, indent=2)
    
    print(f"\n{'='*50}")
    print(f"✅ 成功保存 {len(all_tweets)} 条推文到 {OUTPUT_FILE}")
    
    # 统计信息
    dates = [t['created_at'][:10] for t in all_tweets if t['created_at']]
    if dates:
        print(f"   时间范围: {min(dates)} ~ {max(dates)}")
    
    total_likes = sum(t['favorite_count'] for t in all_tweets)
    total_retweets = sum(t['retweet_count'] for t in all_tweets)
    print(f"   总点赞: {total_likes:,} | 总转发: {total_retweets:,}")
else:
    print("\n❌ 没有获取到任何推文")
    print("提示: snscrape 需要 X/Twitter 的 nitter 实例或 GraphQL API")
    print("      当前环境下这两个都不可用。")
