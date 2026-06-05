"""
直接使用 Twitter 内部 API 抓取用户推文
"""
import json
import time
import requests

USERNAME = "Mimiwftt"
MAX_TWEETS = 500
OUTPUT_FILE = "tweets_output.json"

session = requests.Session()
session.headers.update({
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Authorization": "Bearer AAAAAAAAAAAAAAAAAAAAANRILgAAAAAAnNwIzUejRCOuH5E6I8xnZz4puTs%3D1Zv7ttfk8LF81IUq16cHjhLTvJu4FA33AGWWjCpTnA",
    "X-Twitter-Active-User": "yes",
    "X-Twitter-Client-Language": "zh-cn",
    "Origin": "https://x.com",
    "Referer": "https://x.com/",
})

def get_guest_token():
    """获取访客令牌"""
    resp = session.post(
        "https://api.twitter.com/1.1/guest/activate.json",
        headers={"Content-Type": "application/x-www-form-urlencoded"}
    )
    data = resp.json()
    token = data.get("guest_token")
    if token:
        session.headers["X-Guest-Token"] = token
        print(f"✓ 获取 guest token: {token[:20]}...")
    return token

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
    resp = session.get(
        "https://x.com/i/api/graphql/32pL5BWe9WKeSK1MoPvFQQ/UserByScreenName",
        params=params,
    )
    if resp.status_code != 200:
        print(f"获取用户信息失败: {resp.status_code} {resp.text[:200]}")
        return None
    data = resp.json()
    result = data.get("data", {}).get("user", {}).get("result", {})
    return result

def get_user_tweets(user_id, cursor=None):
    """获取用户的推文"""
    variables = {
        "userId": user_id,
        "count": 40,
        "includePromotedContent": True,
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
    
    resp = session.get(
        "https://x.com/i/api/graphql/V7H0Ap3_Hh2Fyfcj3AdYPw/UserTweets",
        params=params,
    )
    
    if resp.status_code == 429:
        print("⚠ 被限速了 (429)，等待 60 秒...")
        time.sleep(60)
        return get_user_tweets(user_id, cursor)
    
    if resp.status_code != 200:
        print(f"获取推文失败: {resp.status_code} {resp.text[:300]}")
        return None
    
    return resp.json()

def parse_tweets(timeline_data):
    """解析推文时间线数据"""
    tweets = []
    instructions = timeline_data.get("data", {}).get("user", {}).get("result", {}).get("timeline_v2", {}).get("timeline", {}).get("instructions", [])
    
    for instruction in instructions:
        if instruction.get("type") == "TimelineAddEntries":
            for entry in instruction.get("entries", []):
                content = entry.get("content", {})
                if content.get("entryType") == "TimelineTimelineItem":
                    tweet_result = content.get("itemContent", {}).get("tweet_results", {}).get("result", {})
                    if tweet_result and tweet_result.get("__typename") == "Tweet":
                        tweets.append(extract_tweet_info(tweet_result))
                elif content.get("entryType") == "TimelineTimelineModule":
                    # 可能有嵌套推文
                    for item in content.get("items", []):
                        tweet_result = item.get("item", {}).get("itemContent", {}).get("tweet_results", {}).get("result", {})
                        if tweet_result and tweet_result.get("__typename") == "Tweet":
                            tweets.append(extract_tweet_info(tweet_result))
    
    # 获取游标
    cursor = None
    for instruction in instructions:
        if instruction.get("type") == "TimelineAddEntries":
            for entry in instruction.get("entries", []):
                if entry.get("content", {}).get("cursorType") == "Bottom":
                    cursor = entry.get("content", {}).get("value")
    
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
        "view_count": tweet.get("views", {}).get("count", "N/A"),
        "lang": legacy.get("lang"),
        "is_quote_status": legacy.get("is_quote_status", False),
        "is_retweet": legacy.get("retweeted_status_result") is not None,
        "author": user_results.get("legacy", {}).get("screen_name"),
    }

def main():
    print(f"开始抓取 @{USERNAME} 的推文...")
    
    # 1. 获取 guest token
    guest_token = get_guest_token()
    if not guest_token:
        print("❌ 无法获取 guest token")
        return
    
    # 2. 获取用户信息
    user = get_user_by_screen_name(USERNAME)
    if not user:
        print("❌ 无法获取用户信息")
        return
    
    user_id = user.get("rest_id")
    legacy = user.get("legacy", {})
    print(f"用户: {legacy.get('name')} (@{legacy.get('screen_name')})")
    print(f"推文总数: {legacy.get('statuses_count')}, 关注者: {legacy.get('followers_count')}")
    print(f"用户 ID: {user_id}")
    
    # 3. 抓取推文
    all_tweets = []
    cursor = None
    page = 0
    
    while len(all_tweets) < MAX_TWEETS:
        page += 1
        print(f"\n📄 第 {page} 页 (已获取 {len(all_tweets)} 条)...")
        
        data = get_user_tweets(user_id, cursor)
        if not data:
            print("获取失败，退出")
            break
        
        tweets, cursor = parse_tweets(data)
        if not tweets:
            print("没有更多推文了")
            break
        
        all_tweets.extend(tweets)
        print(f"  本页获取 {len(tweets)} 条，总计 {len(all_tweets)} 条")
        
        if not cursor:
            print("没有更多页面了")
            break
        
        # 避免限速
        time.sleep(1.5)
    
    # 4. 保存结果
    with open(OUTPUT_FILE, 'w', encoding='utf-8') as f:
        json.dump(all_tweets, f, ensure_ascii=False, indent=2)
    
    print(f"\n{'='*50}")
    print(f"✓ 成功保存 {len(all_tweets)} 条推文到 {OUTPUT_FILE}")
    
    # 打印前几条作为预览
    for i, t in enumerate(all_tweets[:5]):
        print(f"\n--- 推文 #{i+1} ---")
        print(f"时间: {t['created_at']}")
        print(f"内容: {t['text'][:150]}...")
        print(f"❤ {t['favorite_count']} | 🔄 {t['retweet_count']} | 💬 {t['reply_count']} | 👁 {t['view_count']}")

if __name__ == "__main__":
    main()
