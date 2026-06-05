"""
使用浏览器 Cookie 通过 api.x.com 抓取推文
"""
import json
import time
import requests
import warnings
warnings.filterwarnings("ignore")

AUTH_TOKEN = "ec099b5c40bcacb7247b2a0d0b38b717cfbd6e5e"
CT0 = "22db0843e559773f7f47b18d3a7d887ee2c76117af8d3333fe551dbebeea113427c4090ee2247d4484ba1b493d814cebb14c5f86015ebe5580a5f56c32ee1707f82c1d789b226d9cdc417fde4fa4fc05"

USERNAME = "Mimiwftt"
MAX_TWEETS = 500
OUTPUT_FILE = "tweets_output.json"

# 创建 session
session = requests.Session()
session.verify = False

# 设置 cookies
session.cookies.set("auth_token", AUTH_TOKEN, domain="x.com")
session.cookies.set("ct0", CT0, domain="x.com")

# Headers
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

def gql_get(endpoint, variables):
    """调用 GraphQL API"""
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
                print(f"  ⚠ 限速 429, 等待 {wait}s...")
                time.sleep(wait)
                continue
            elif resp.status_code == 401:
                print(f"  ⚠ 401 未授权 - Cookie 可能已过期")
                return None
            elif resp.status_code == 403:
                # 可能 csrf token 问题
                new_ct0 = resp.headers.get("x-csrf-token") or resp.cookies.get("ct0")
                if new_ct0:
                    session.headers["X-Csrf-Token"] = new_ct0
                    continue
                print(f"  ⚠ 403 禁止访问")
                return None
            else:
                print(f"  HTTP {resp.status_code}")
                return None
        except Exception as e:
            print(f"  网络错误: {e}")
            time.sleep(5)
    return None

def get_user_info(username):
    """获取用户信息"""
    variables = {
        'screen_name': username,
        'withSafetyModeUserFields': False,
    }
    data = gql_get('NimuplG1OB7Fd2btCLdBOw/UserByScreenName', variables)
    if data:
        return data.get("data", {}).get("user", {}).get("result", {})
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

def parse_tweets(timeline_data):
    """解析推文"""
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

def extract_tweet(tweet):
    """提取推文信息"""
    legacy = tweet.get("legacy", {})
    core = tweet.get("core", {})
    user_legacy = core.get("user_results", {}).get("result", {}).get("legacy", {})
    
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
        "is_retweet": "retweeted_status_result" in legacy,
        "author": user_legacy.get("screen_name", USERNAME),
    }

def main():
    print(f"🔍 使用 Cookie 认证抓取 @{USERNAME} 的推文\n")
    
    # 1. 获取用户信息
    print("获取用户信息...", end=" ")
    user = get_user_info(USERNAME)
    if not user:
        print("❌ 失败")
        print("可能 Cookie 已过期，请在浏览器中重新登录 X 并导出新的 auth_token 和 ct0")
        return
    
    user_id = user.get("rest_id")
    legacy = user.get("legacy", {})
    print(f"✅")
    print(f"用户: {legacy.get('name')} (@{legacy.get('screen_name')})")
    print(f"总推文: {legacy.get('statuses_count'):,} | 关注者: {legacy.get('followers_count'):,}\n")
    
    # 2. 抓取推文
    all_tweets = []
    cursor = None
    page = 0
    seen_ids = set()
    
    while len(all_tweets) < MAX_TWEETS:
        page += 1
        
        # 安全间隔：2-3秒，防止触发风控
        time.sleep(2.0)
        
        print(f"📄 第 {page} 页 (已有 {len(all_tweets)} 条)...", end=" ")
        
        data = get_user_tweets(user_id, cursor)
        if not data:
            print("✗ 失败")
            # 检查是否 cookie 过期
            if page == 1:
                print("\n⚠ Cookie 认证失败。请重新导出浏览器中的 auth_token 和 ct0")
            break
        
        tweets, cursor = parse_tweets(data)
        
        if not tweets:
            # 检查是否 TimelineTerminateTimeline
            instructions = data.get("data", {}).get("user", {}).get("result", {}).get("timeline_v2", {}).get("timeline", {}).get("instructions", [])
            if any(i.get("type") == "TimelineTerminateTimeline" for i in instructions):
                print("⚠ 时间线被终止（Cookie 可能无效）")
            else:
                print("没有更多推文")
            break
        
        new_tweets = [t for t in tweets if t["id"] not in seen_ids]
        for t in new_tweets:
            seen_ids.add(t["id"])
        
        all_tweets.extend(new_tweets)
        print(f"+{len(new_tweets)} → {len(all_tweets)} 条")
        
        if not cursor:
            print("没有更多页")
            break
    
    # 3. 保存
    with open(OUTPUT_FILE, 'w', encoding='utf-8') as f:
        json.dump(all_tweets, f, ensure_ascii=False, indent=2)
    
    print(f"\n{'='*50}")
    print(f"✅ 保存 {len(all_tweets)} 条推文 → {OUTPUT_FILE}")
    
    if all_tweets:
        print(f"\n📋 预览:")
        for i, t in enumerate(all_tweets[:5]):
            text = t['text'][:120].replace('\n', ' ')
            print(f"\n[{i+1}] {t['created_at']}")
            print(f"    {text}...")
            print(f"    ❤{t['favorite_count']:,}  🔄{t['retweet_count']:,}  💬{t['reply_count']:,}")

if __name__ == "__main__":
    main()
