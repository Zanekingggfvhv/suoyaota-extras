"""
全量安全抓取 - 所有推文 + 媒体提取
Cookie 认证 | 安全限速 | 断点续传
"""
import json
import time
import os
import sys
import requests
import warnings
warnings.filterwarnings("ignore")

# Windows 控制台 UTF-8
if sys.platform == 'win32':
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')

AUTH_TOKEN = "ec099b5c40bcacb7247b2a0d0b38b717cfbd6e5e"
CT0 = "22db0843e559773f7f47b18d3a7d887ee2c76117af8d3333fe551dbebeea113427c4090ee2247d4484ba1b493d814cebb14c5f86015ebe5580a5f56c32ee1707f82c1d789b226d9cdc417fde4fa4fc05"

USERNAME = "Mimiwftt"
TOTAL_TWEETS = 4172  # 用户总推文数
OUTPUT_FILE = "tweets_output.json"
MEDIA_DIR = "tweets_media"
CHECKPOINT_FILE = "checkpoint.json"

# 安全参数
DELAY_BASE = 2.0          # 基础间隔（秒）
DELAY_JITTER = 1.0        # 随机抖动（0~1秒）
LONG_BREAK_EVERY = 15     # 每N页长休息
LONG_BREAK_SECS = 8       # 长休息秒数
BATCH_SIZE = 40

os.makedirs(MEDIA_DIR, exist_ok=True)

# Session
session = requests.Session()
session.verify = False
session.cookies.set("auth_token", AUTH_TOKEN, domain="x.com")
session.cookies.set("ct0", CT0, domain="x.com")
session.headers.update({
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Authorization": "Bearer AAAAAAAAAAAAAAAAAAAAANRILgAAAAAAnNwIzUejRCOuH5E6I8xnZz4puTs%3D1Zv7ttfk8LF81IUq16cHjhLTvJu4FA33AGWWjCpTnA",
    "X-Twitter-Active-User": "yes",
    "X-Twitter-Client-Language": "zh-cn",
    "X-Csrf-Token": CT0,
    "Accept": "*/*",
    "Accept-Language": "zh-CN,zh;q=0.9",
    "Origin": "https://x.com",
    "Referer": "https://x.com/",
})

FEATURES = {
    'creator_subscriptions_tweet_preview_api_enabled': True,
    'c9s_tweet_anatomy_moderator_badge_enabled': True,
    'tweetypie_unmention_optimization_enabled': True,
    'responsive_web_edit_tweet_api_enabled': True,
    'graphql_is_translatable_rweb_tweet_is_translatable_enabled': True,
    'view_counts_everywhere_api_enabled': True,
    'longform_notetweets_consumption_enabled': True,
    'responsive_web_twitter_article_tweet_consumption_enabled': True,
    'tweet_awards_web_tipping_enabled': False,
    'longform_notetweets_rich_text_read_enabled': True,
    'longform_notetweets_inline_media_enabled': True,
    'rweb_video_timestamps_enabled': True,
    'responsive_web_graphql_exclude_directive_enabled': True,
    'verified_phone_label_enabled': False,
    'freedom_of_speech_not_reach_fetch_enabled': True,
    'standardized_nudges_misinfo': True,
    'tweet_with_visibility_results_prefer_gql_limited_actions_policy_enabled': True,
    'responsive_web_media_download_video_enabled': False,
    'responsive_web_graphql_skip_user_profile_image_extensions_enabled': False,
    'responsive_web_graphql_timeline_navigation_enabled': True,
    'responsive_web_enhance_cards_enabled': False,
}

def load_checkpoint():
    if os.path.exists(CHECKPOINT_FILE):
        with open(CHECKPOINT_FILE, 'r') as f:
            return json.load(f)
    return {"tweets": [], "cursor": None, "page": 0, "seen_ids": []}

def save_checkpoint(tweets, cursor, page, seen_ids):
    with open(CHECKPOINT_FILE, 'w') as f:
        json.dump({
            "tweets": tweets,
            "cursor": cursor,
            "page": page,
            "seen_ids": list(seen_ids),
            "updated_at": time.strftime("%Y-%m-%d %H:%M:%S")
        }, f)

def save_final(tweets):
    with open(OUTPUT_FILE, 'w', encoding='utf-8') as f:
        json.dump(tweets, f, ensure_ascii=False, indent=2)

def gql_get(endpoint, variables):
    params = {
        "variables": json.dumps(variables),
        "features": json.dumps(FEATURES),
    }
    url = f"https://x.com/i/api/graphql/{endpoint}"
    
    for attempt in range(3):
        try:
            resp = session.get(url, params=params, timeout=20)
            if resp.status_code == 200:
                return resp.json()
            elif resp.status_code == 429:
                wait = 60 * (attempt + 1)
                print(f"\n  ⚠ 429 限速！等待 {wait} 秒...（安全第一）")
                time.sleep(wait)
                continue
            elif resp.status_code == 401:
                print(f"\n  ❌ Cookie 过期 (401)")
                return None
            else:
                print(f"\n  HTTP {resp.status_code}，重试中...")
                time.sleep(10)
                continue
        except Exception as e:
            print(f"\n  网络抖动: {e}，等 5 秒...")
            time.sleep(5)
    return None

def get_user_tweets(user_id, cursor=None):
    """获取用户推文"""
    variables = {
        'userId': user_id,
        'count': 40,
        'includePromotedContent': True,
        'withQuickPromoteEligibilityTweetFields': True,
        'withVoice': True,
        'withV2Timeline': True,
    }
    if cursor:
        variables['cursor'] = cursor
    return gql_get('QWF3SzpHmykQHsQMixG0cg/UserTweets', variables)

def extract_media(tweet):
    """提取推文中的媒体资源"""
    media_list = []
    legacy = tweet.get("legacy", {})
    entities = legacy.get("extended_entities", {}) or legacy.get("entities", {})
    
    for media in entities.get("media", []):
        item = {
            "type": media.get("type", "photo"),
            "url": media.get("media_url_https", ""),
            "display_url": media.get("display_url", ""),
            "expanded_url": media.get("expanded_url", ""),
        }
        
        # 提取不同尺寸
        sizes = media.get("sizes", {})
        if "large" in sizes:
            item["size"] = sizes["large"]
        
        # 视频信息
        if media.get("type") in ("video", "animated_gif"):
            variants = media.get("video_info", {}).get("variants", [])
            # 找最高码率的 mp4
            mp4_variants = [v for v in variants if v.get("content_type") == "video/mp4"]
            if mp4_variants:
                best = max(mp4_variants, key=lambda v: v.get("bitrate", 0))
                item["video_url"] = best.get("url", "")
                item["bitrate"] = best.get("bitrate", 0)
            item["duration_ms"] = media.get("video_info", {}).get("duration_millis", 0)
        
        media_list.append(item)
    
    # 也提取 card/media 中的图片（quote tweet 预览图等）
    card = tweet.get("card")
    if card:
        card_legacy = card.get("legacy", {})
        binding_values = card_legacy.get("binding_values", [])
        for bv in binding_values:
            if bv.get("key") == "unified_card":
                val = bv.get("value", {})
                if isinstance(val, dict) and val.get("type") == "IMAGE":
                    media_list.append({
                        "type": "card_image",
                        "url": val.get("string_value", ""),
                    })
    
    return media_list

def extract_tweet(tweet):
    legacy = tweet.get("legacy", {})
    core = tweet.get("core", {})
    user_legacy = core.get("user_results", {}).get("result", {}).get("legacy", {})
    
    # 处理转发
    is_retweet = "retweeted_status_result" in legacy
    retweeted = None
    if is_retweet:
        rt = legacy["retweeted_status_result"].get("result", {})
        rt_legacy = rt.get("legacy", {}) if rt else {}
        retweeted = {
            "id": rt.get("rest_id"),
            "text": rt_legacy.get("full_text", ""),
            "author": rt.get("core", {}).get("user_results", {}).get("result", {}).get("legacy", {}).get("screen_name", ""),
        }
    
    return {
        "id": tweet.get("rest_id") or legacy.get("id_str"),
        "text": legacy.get("full_text", ""),
        "created_at": legacy.get("created_at"),
        "retweet_count": legacy.get("retweet_count", 0),
        "favorite_count": legacy.get("favorite_count", 0),
        "reply_count": legacy.get("reply_count", 0),
        "quote_count": legacy.get("quote_count", 0),
        "bookmark_count": legacy.get("bookmark_count", 0),
        "view_count": tweet.get("views", {}).get("count", "N/A") if isinstance(tweet.get("views"), dict) else "N/A",
        "lang": legacy.get("lang"),
        "is_retweet": is_retweet,
        "is_quote": legacy.get("is_quote_status", False),
        "retweeted_tweet": retweeted,
        "author": user_legacy.get("screen_name", USERNAME),
        "media": extract_media(tweet),
        "has_media": "extended_entities" in legacy,
        "conversation_id": legacy.get("conversation_id_str", ""),
        "in_reply_to": legacy.get("in_reply_to_status_id_str"),
        "possibly_sensitive": legacy.get("possibly_sensitive", False),
    }

def parse_tweets(timeline_data):
    tweets = []
    cursor = None
    
    result = timeline_data.get("data", {}).get("user", {}).get("result", {})
    timeline = result.get("timeline_v2", {}).get("timeline", {})
    instructions = timeline.get("instructions", [])
    
    for instruction in instructions:
        if instruction.get("type") != "TimelineAddEntries":
            continue
        
        for entry in instruction.get("entries", []):
            content = entry.get("content", {})
            entry_type = content.get("entryType", "")
            
            if content.get("cursorType") == "Bottom":
                cursor = content.get("value")
                continue
            
            if entry_type == "TimelineTimelineItem":
                tweet_result = content.get("itemContent", {}).get("tweet_results", {}).get("result", {})
                if tweet_result and tweet_result.get("__typename") == "Tweet":
                    tweets.append(extract_tweet(tweet_result))
            
            elif entry_type == "TimelineTimelineModule":
                for item in content.get("items", []):
                    tweet_result = item.get("item", {}).get("itemContent", {}).get("tweet_results", {}).get("result", {})
                    if tweet_result and tweet_result.get("__typename") == "Tweet":
                        tweets.append(extract_tweet(tweet_result))
    
    return tweets, cursor

def main():
    print(f">> 全量抓取 @{USERNAME} 的推文")
    print(f"   目标: {TOTAL_TWEETS:,} 条 | 含媒体提取 | 安全限速\n")
    
    # 尝试加载断点
    cp = load_checkpoint()
    all_tweets = cp["tweets"]
    cursor = cp["cursor"]
    start_page = cp["page"]
    seen_ids = set(cp["seen_ids"])
    
    if all_tweets:
        print(f"[*] 断点续传: 已有 {len(all_tweets)} 条，从第 {start_page+1} 页继续\n")
    
    # 获取用户 ID
    user_vars = {'screen_name': USERNAME, 'withSafetyModeUserFields': False}
    data = gql_get('NimuplG1OB7Fd2btCLdBOw/UserByScreenName', user_vars)
    if not data:
        print("[X] 无法获取用户信息")
        return
    user_id = data["data"]["user"]["result"]["rest_id"]
    
    page = start_page
    media_count = sum(1 for t in all_tweets if t.get("has_media"))
    consecutive_empty = 0
    
    while len(all_tweets) < TOTAL_TWEETS:
        page += 1
        
        # 安全检查：连续空页
        if consecutive_empty >= 3:
            print(f"\n[!] 连续 {consecutive_empty} 页无新推文，可能已到底")
            break
        
        # 安全延迟
        import random
        delay = DELAY_BASE + random.random() * DELAY_JITTER
        time.sleep(delay)
        
        # 每 N 页长休息
        if page % LONG_BREAK_EVERY == 0 and page > start_page:
            print(f"\n  [pause] 第 {page} 页，长休息 {LONG_BREAK_SECS}s ...")
            time.sleep(LONG_BREAK_SECS)
        
        # 每 50 页自动保存 checkpoint
        if page % 50 == 0 and page > start_page:
            save_checkpoint(all_tweets, cursor, page, seen_ids)
            print(f"  [save] checkpoint 已保存 ({len(all_tweets)} 条)")
        
        data = get_user_tweets(user_id, cursor)
        if not data:
            print(f"\n[X] 第 {page} 页失败")
            # 等久一点重试
            time.sleep(30)
            data = get_user_tweets(user_id, cursor)
            if not data:
                print("   仍然失败，保存断点退出")
                save_checkpoint(all_tweets, cursor, page-1, seen_ids)
                break
        
        tweets, new_cursor = parse_tweets(data)
        
        if not tweets:
            consecutive_empty += 1
            cursor = new_cursor or cursor
            continue
        
        consecutive_empty = 0
        
        new_tweets = []
        for t in tweets:
            if t["id"] not in seen_ids:
                seen_ids.add(t["id"])
                new_tweets.append(t)
                if t["has_media"]:
                    media_count += 1
        
        if not new_tweets:
            print(f"[>] 第 {page} 页: 无新推文（去重）")
            cursor = new_cursor or cursor
            continue
        
        all_tweets.extend(new_tweets)
        cursor = new_cursor
        
        # 本页统计
        page_media = sum(1 for t in new_tweets if t.get("has_media"))
        progress = min(100, len(all_tweets) * 100 // TOTAL_TWEETS)
        
        print(f"[>] p{page} [+{len(new_tweets)}] -> {len(all_tweets):,}/{TOTAL_TWEETS:,} ({progress}%) | "
              f"[img]{media_count} | {time.strftime('%H:%M:%S')}")
        
        if not cursor:
            print("\n[end] 游标为空，已到末尾")
            break
    
    # 最终保存
    save_final(all_tweets)
    save_checkpoint(all_tweets, cursor, page, seen_ids)
    
    print(f"\n{'='*55}")
    print(f"[OK] 完成！共 {len(all_tweets):,} 条推文")
    print(f"   [img] 含媒体: {media_count} 条")
    print(f"   [file] 输出: {OUTPUT_FILE}")
    print(f"   [file] 媒体: {MEDIA_DIR}/ (链接已提取)")
    
    # 预览
    if all_tweets:
        print(f"\n[preview] 最新 3 条:")
        for i, t in enumerate(all_tweets[:3]):
            text = t['text'][:100].replace('\n', ' ')
            media_info = f" [img:{len(t['media'])}]" if t['media'] else ""
            print(f"  [{i+1}] {t['created_at']}{media_info}")
            print(f"      {text}...")
    
    # 统计报告
    retweets = sum(1 for t in all_tweets if t["is_retweet"])
    quotes = sum(1 for t in all_tweets if t.get("is_quote"))
    original = len(all_tweets) - retweets
    print(f"\n[stats] 统计:")
    print(f"   原创: {original} | 转发: {retweets} | 引用: {quotes}")
    print(f"   含媒体: {media_count}")
    if all_tweets:
        favs = [t["favorite_count"] for t in all_tweets]
        print(f"   平均点赞: {sum(favs)/len(favs):.0f} | 最高: {max(favs):,}")

if __name__ == "__main__":
    main()
