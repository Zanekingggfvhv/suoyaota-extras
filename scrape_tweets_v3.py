"""
改进版：使用 x.com 域名 + 多种回退方案抓取推文
"""
import json
import time
import requests
import warnings
warnings.filterwarnings("ignore")

USERNAME = "Mimiwftt"
MAX_TWEETS = 500
OUTPUT_FILE = "tweets_output.json"

# 创建 session，关闭 SSL 验证（网络环境问题）
session = requests.Session()
session.verify = False
session.headers.update({
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Authorization": "Bearer AAAAAAAAAAAAAAAAAAAAANRILgAAAAAAnNwIzUejRCOuH5E6I8xnZz4puTs%3D1Zv7ttfk8LF81IUq16cHjhLTvJu4FA33AGWWjCpTnA",
    "X-Twitter-Active-User": "yes",
    "X-Twitter-Client-Language": "zh-cn",
    "Origin": "https://x.com",
    "Referer": "https://x.com/",
    "Accept": "*/*",
    "Accept-Language": "zh-CN,zh;q=0.9",
})

def get_guest_token():
    """获取访客令牌 - 尝试多个端点"""
    endpoints = [
        "https://x.com/i/api/1.1/guest/activate.json",
        "https://api.x.com/1.1/guest/activate.json",
        "https://api.twitter.com/1.1/guest/activate.json",
    ]
    
    for url in endpoints:
        try:
            print(f"尝试: {url}")
            resp = session.post(
                url,
                headers={"Content-Type": "application/x-www-form-urlencoded"},
                timeout=15
            )
            if resp.status_code == 200:
                data = resp.json()
                token = data.get("guest_token")
                if token:
                    session.headers["X-Guest-Token"] = token
                    print(f"✓ 获取 guest token 成功")
                    return token
            else:
                print(f"  状态码: {resp.status_code}")
        except Exception as e:
            print(f"  失败: {e}")
    
    return None

def get_user_by_screen_name(username):
    """通过用户名获取用户信息"""
    variables = {
        "screen_name": username,
        "withSafetyModeUserFields": True,
        "withSuperFollowsUserFields": True,
    }
    features = {
        "hidden_profile_subscriptions_enabled": True,
        "rweb_tipjar_consumption_enabled": True,
        "responsive_web_graphql_exclude_directive_enabled": True,
        "verified_phone_label_enabled": False,
        "subscriptions_verification_info_is_identity_verified_enabled": True,
        "subscriptions_verification_info_verified_since_enabled": True,
        "highlights_tweets_tab_ui_enabled": True,
        "responsive_web_twitter_article_notes_tab_enabled": True,
        "subscriptions_feature_can_gift_premium": True,
        "creator_subscriptions_tweet_preview_api_enabled": True,
        "responsive_web_graphql_skip_user_profile_image_extensions_enabled": False,
        "responsive_web_graphql_timeline_navigation_enabled": True,
    }
    params = {
        "variables": json.dumps(variables),
        "features": json.dumps(features),
        "fieldToggles": json.dumps({"withAuxiliaryUserLabels": False}),
    }
    
    for base_url in ["https://x.com", "https://api.x.com", "https://twitter.com"]:
        try:
            url = f"{base_url}/i/api/graphql/32pL5BWe9WKeSK1MoPvFQQ/UserByScreenName"
            resp = session.get(url, params=params, timeout=15)
            if resp.status_code == 200:
                data = resp.json()
                result = data.get("data", {}).get("user", {}).get("result", {})
                if result and result.get("__typename") == "User":
                    print(f"✓ 获取用户信息成功 (via {base_url})")
                    return result
            elif resp.status_code == 403:
                print(f"  {base_url} 返回 403, 可能需要重新获取 token")
        except Exception as e:
            print(f"  {base_url} 失败: {e}")
    
    return None

def get_user_tweets(user_id, cursor=None):
    """获取用户的推文"""
    variables = {
        "userId": user_id,
        "count": 40,
        "includePromotedContent": False,
        "withQuickPromoteEligibilityTweetFields": True,
        "withVoice": True,
        "withV2Timeline": True,
    }
    if cursor:
        variables["cursor"] = cursor
    
    features = {
        "rweb_tipjar_consumption_enabled": True,
        "responsive_web_graphql_exclude_directive_enabled": True,
        "verified_phone_label_enabled": False,
        "creator_subscriptions_tweet_preview_api_enabled": True,
        "responsive_web_graphql_timeline_navigation_enabled": True,
        "responsive_web_graphql_skip_user_profile_image_extensions_enabled": False,
        "communities_web_enable_tweet_community_results_fetch": True,
        "c9s_tweet_anatomy_moderator_badge_enabled": True,
        "articles_preview_enabled": True,
        "responsive_web_edit_tweet_api_enabled": True,
        "graphql_is_translatable_rweb_tweet_is_translatable_enabled": True,
        "view_counts_everywhere_api_enabled": True,
        "longform_notetweets_consumption_enabled": True,
        "responsive_web_twitter_article_tweet_consumption_enabled": True,
        "tweet_awards_web_tipping_enabled": False,
        "creator_subscriptions_quote_tweet_preview_enabled": False,
        "freedom_of_speech_not_reach_fetch_enabled": True,
        "standardized_nudges_misinfo": True,
        "tweet_with_visibility_results_prefer_gql_limited_actions_policy_enabled": True,
        "rweb_video_timestamps_enabled": True,
        "longform_notetweets_rich_text_read_enabled": True,
        "longform_notetweets_inline_media_enabled": True,
        "responsive_web_enhance_cards_enabled": False,
    }
    
    params = {
        "variables": json.dumps(variables),
        "features": json.dumps(features),
        "fieldToggles": json.dumps({"withArticlePlainText": False}),
    }
    
    for base_url in ["https://x.com", "https://api.x.com", "https://twitter.com"]:
        try:
            url = f"{base_url}/i/api/graphql/V7H0Ap3_Hh2Fyfcj3AdYPw/UserTweets"
            resp = session.get(url, params=params, timeout=15)
            
            if resp.status_code == 429:
                print("⚠ 被限速 (429), 等待...")
                time.sleep(60)
                continue
            
            if resp.status_code == 200:
                return resp.json()
            else:
                print(f"  {base_url} → {resp.status_code}")
        except Exception as e:
            print(f"  {base_url} 失败: {e}")
    
    return None

def parse_tweets(timeline_data):
    """解析推文时间线数据"""
    tweets = []
    
    # 尝试不同的数据路径
    data_user = timeline_data.get("data", {}).get("user", {})
    if not data_user:
        return [], None
    
    result = data_user.get("result", {})
    timeline_v2 = result.get("timeline_v2", {}) or result.get("timeline", {})
    timeline = timeline_v2.get("timeline", {}) if isinstance(timeline_v2, dict) else {}
    instructions = timeline.get("instructions", [])
    
    for instruction in instructions:
        if instruction.get("type") == "TimelineAddEntries":
            for entry in instruction.get("entries", []):
                content = entry.get("content", {})
                entry_type = content.get("entryType", "")
                
                if entry_type == "TimelineTimelineItem":
                    item_content = content.get("itemContent", {})
                    tweet_result = item_content.get("tweet_results", {}).get("result", {})
                    if tweet_result and tweet_result.get("__typename") == "Tweet":
                        tweets.append(extract_tweet_info(tweet_result))
                
                elif entry_type == "TimelineTimelineModule":
                    for item in content.get("items", []):
                        tweet_result = item.get("item", {}).get("itemContent", {}).get("tweet_results", {}).get("result", {})
                        if tweet_result and tweet_result.get("__typename") == "Tweet":
                            tweets.append(extract_tweet_info(tweet_result))
    
    # 获取游标
    cursor = None
    for instruction in instructions:
        if instruction.get("type") == "TimelineAddEntries":
            for entry in instruction.get("entries", []):
                content = entry.get("content", {})
                if content.get("cursorType") == "Bottom":
                    cursor = content.get("value")
    
    return tweets, cursor

def extract_tweet_info(tweet):
    """从推文数据中提取关键信息"""
    legacy = tweet.get("legacy", {})
    core = tweet.get("core", {})
    user_results = core.get("user_results", {}).get("result", {})
    
    return {
        "id": tweet.get("rest_id") or legacy.get("id_str"),
        "text": legacy.get("full_text", ""),
        "created_at": legacy.get("created_at"),
        "retweet_count": legacy.get("retweet_count", 0),
        "favorite_count": legacy.get("favorite_count", 0),
        "reply_count": legacy.get("reply_count", 0),
        "quote_count": legacy.get("quote_count", 0),
        "view_count": tweet.get("views", {}).get("count", "N/A") if isinstance(tweet.get("views"), dict) else "N/A",
        "lang": legacy.get("lang"),
        "is_retweet": "retweeted_status_result" in legacy,
        "author": user_results.get("legacy", {}).get("screen_name"),
    }

def main():
    print(f"开始抓取 @{USERNAME} 的推文...")
    print("(禁用 SSL 验证以绕过网络限制)\n")
    
    # 1. 获取 guest token
    guest_token = get_guest_token()
    if not guest_token:
        print("\n❌ 无法获取 guest token，尝试无 token 模式...")
    
    # 2. 获取用户信息
    user = get_user_by_screen_name(USERNAME)
    if not user:
        print("❌ 无法获取用户信息")
        return
    
    user_id = user.get("rest_id")
    legacy = user.get("legacy", {})
    print(f"\n用户: {legacy.get('name')} (@{legacy.get('screen_name')})")
    print(f"推文总数: {legacy.get('statuses_count')}, 关注者: {legacy.get('followers_count')}")
    print(f"用户 ID: {user_id}\n")
    
    # 3. 抓取推文
    all_tweets = []
    cursor = None
    page = 0
    
    while len(all_tweets) < MAX_TWEETS:
        page += 1
        print(f"📄 第 {page} 页 (已获取 {len(all_tweets)} 条)...", end=" ")
        
        data = get_user_tweets(user_id, cursor)
        if not data:
            print("获取失败")
            break
        
        tweets, cursor = parse_tweets(data)
        if not tweets:
            print("没有更多推文")
            break
        
        all_tweets.extend(tweets)
        print(f"+{len(tweets)} 条 → 总计 {len(all_tweets)}")
        
        if not cursor:
            print("没有更多页面")
            break
        
        time.sleep(2)
    
    # 4. 保存结果
    with open(OUTPUT_FILE, 'w', encoding='utf-8') as f:
        json.dump(all_tweets, f, ensure_ascii=False, indent=2)
    
    print(f"\n{'='*50}")
    print(f"✓ 成功保存 {len(all_tweets)} 条推文到 {OUTPUT_FILE}")
    
    # 预览
    for i, t in enumerate(all_tweets[:5]):
        text = t['text'][:120].replace('\n', ' ')
        print(f"\n[{i+1}] {t['created_at']}")
        print(f"    {text}...")
        print(f"    ❤{t['favorite_count']} 🔄{t['retweet_count']} 💬{t['reply_count']} 👁{t['view_count']}")

if __name__ == "__main__":
    main()
