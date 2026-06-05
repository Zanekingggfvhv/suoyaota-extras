"""
Twitter 推文抓取器 - 最终版
支持多域名回退、智能重试
"""
import json
import time
import requests
import warnings
warnings.filterwarnings("ignore")

USERNAME = "Mimiwftt"
MAX_TWEETS = 500
OUTPUT_FILE = "tweets_output.json"

TOKEN = "AAAAAAAAAAAAAAAAAAAAANRILgAAAAAAnNwIzUejRCOuH5E6I8xnZz4puTs%3D1Zv7ttfk8LF81IUq16cHjhLTvJu4FA33AGWWjCpTnA"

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
    'responsive_web_enhance_cards_enabled': False
}

USER_FEATURES = {
    'hidden_profile_likes_enabled': True,
    'hidden_profile_subscriptions_enabled': True,
    'responsive_web_graphql_exclude_directive_enabled': True,
    'verified_phone_label_enabled': False,
    'subscriptions_verification_info_is_identity_verified_enabled': True,
    'subscriptions_verification_info_verified_since_enabled': True,
    'highlights_tweets_tab_ui_enabled': True,
    'responsive_web_twitter_article_notes_tab_enabled': False,
    'creator_subscriptions_tweet_preview_api_enabled': True,
    'responsive_web_graphql_skip_user_profile_image_extensions_enabled': False,
    'responsive_web_graphql_timeline_navigation_enabled': True
}

def create_session():
    s = requests.Session()
    s.verify = False
    s.headers.update({
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
        "Authorization": f"Bearer {TOKEN}",
        "X-Twitter-Active-User": "yes",
        "X-Twitter-Client-Language": "zh-cn",
        "Accept": "*/*",
        "Accept-Language": "zh-CN,zh;q=0.9",
    })
    return s

session = create_session()

def try_request(method, urls, **kwargs):
    """尝试多个 URL，返回第一个成功的响应"""
    timeout = kwargs.pop('timeout', 15)
    for url in urls:
        try:
            resp = session.request(method, url, timeout=timeout, **kwargs)
            if resp.status_code == 200:
                return resp, url
            elif resp.status_code == 429:
                return resp, url  # 让调用者处理限速
            elif resp.status_code == 403:
                return resp, url  # 让调用者处理
        except Exception:
            continue
    return None, None

def get_guest_token():
    """获取访客令牌"""
    urls = [
        "https://api.x.com/1.1/guest/activate.json",
        "https://x.com/i/api/1.1/guest/activate.json",
        "https://api.twitter.com/1.1/guest/activate.json",
    ]
    resp, url = try_request("POST", urls, 
                            headers={"Content-Type": "application/x-www-form-urlencoded"})
    if resp and resp.status_code == 200:
        data = resp.json()
        token = data.get("guest_token")
        if token:
            session.headers["X-Guest-Token"] = token
            print(f"✓ Guest token 获取成功 (via {url})")
            return True
    print(f"⚠ Guest token 获取失败")
    return False

def gql_get(endpoint, variables, features=None, extra_params=None):
    """执行 GraphQL GET 请求，尝试多个域名"""
    params = {"variables": json.dumps(variables)}
    if features:
        params["features"] = json.dumps(features)
    if extra_params:
        for k, v in extra_params.items():
            params[k] = json.dumps(v) if isinstance(v, (dict, list)) else v
    
    urls = [
        f"https://x.com/i/api/graphql/{endpoint}",
        f"https://api.x.com/i/api/graphql/{endpoint}",
        f"https://twitter.com/i/api/graphql/{endpoint}",
    ]
    
    for url in urls:
        try:
            resp = session.get(url, params=params, timeout=20)
            if resp.status_code == 200:
                return resp.json()
            elif resp.status_code == 429:
                print(f"  ⚠ 429 限速, 等待 60s...")
                time.sleep(60)
                # 只重试一次
                try:
                    resp2 = session.get(url, params=params, timeout=20)
                    if resp2.status_code == 200:
                        return resp2.json()
                except Exception:
                    pass
                return None
            elif resp.status_code == 403:
                print(f"  ⚠ 403, 重新获取 token...")
                if get_guest_token():
                    try:
                        resp2 = session.get(url, params=params, timeout=20)
                        if resp2.status_code == 200:
                            return resp2.json()
                    except Exception:
                        pass
                return None
        except Exception:
            continue
    
    return None

def get_user_info(username):
    variables = {
        'screen_name': username,
        'withSafetyModeUserFields': False
    }
    extra_params = {
        'fieldToggles': {'withAuxiliaryUserLabels': False}
    }
    data = gql_get('NimuplG1OB7Fd2btCLdBOw/UserByScreenName', variables, USER_FEATURES, extra_params)
    if data:
        return data.get("data", {}).get("user", {}).get("result", {})
    return None

def get_user_tweets(user_id, count=40, cursor=None):
    variables = {
        'userId': user_id,
        'count': count,
        'includePromotedContent': True,
        'withQuickPromoteEligibilityTweetFields': True,
        'withVoice': True,
        'withV2Timeline': True
    }
    if cursor:
        variables['cursor'] = cursor
    return gql_get('QWF3SzpHmykQHsQMixG0cg/UserTweets', variables, FEATURES)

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

def extract_tweet(tweet):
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
    print(f"🔍 抓取 @{USERNAME} 的推文\n")
    
    # 1. Guest token
    get_guest_token()
    
    # 2. 用户信息
    print("获取用户信息...", end=" ")
    user = get_user_info(USERNAME)
    if not user:
        print("❌ 失败")
        return
    
    user_id = user.get("rest_id")
    legacy = user.get("legacy", {})
    print(f"✓")
    print(f"用户: {legacy.get('name')} (@{legacy.get('screen_name')})")
    print(f"推文总数: {legacy.get('statuses_count'):,} | 关注者: {legacy.get('followers_count'):,}\n")
    
    # 3. 抓取推文
    all_tweets = []
    cursor = None
    page = 0
    seen_ids = set()
    
    while len(all_tweets) < MAX_TWEETS:
        page += 1
        print(f"📄 第 {page} 页 (已获取 {len(all_tweets)})...", end=" ")
        
        data = get_user_tweets(user_id, count=40, cursor=cursor)
        if not data:
            print("✗ 失败")
            # 可能是限速，等一会重试
            print("  等待 30s 后重试...")
            time.sleep(30)
            data = get_user_tweets(user_id, count=40, cursor=cursor)
            if not data:
                print("  仍然失败，退出")
                break
        
        tweets, cursor = parse_tweets(data)
        
        new_tweets = []
        for t in tweets:
            if t["id"] not in seen_ids:
                seen_ids.add(t["id"])
                new_tweets.append(t)
        
        if not new_tweets:
            print("没有新推文")
            break
        
        all_tweets.extend(new_tweets)
        print(f"+{len(new_tweets)} → {len(all_tweets)} 条")
        
        if not cursor:
            print("没有更多页面")
            break
        
        time.sleep(1.5)
    
    # 4. 保存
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
            print(f"    ❤{t['favorite_count']:,} 🔄{t['retweet_count']:,} 💬{t['reply_count']:,} 👁{t['view_count']}")

if __name__ == "__main__":
    main()
