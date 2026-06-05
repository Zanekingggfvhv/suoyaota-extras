"""
检查 UserHighlightsTweets 的实际内容
"""
import json
import requests
import warnings
warnings.filterwarnings("ignore")

TOKEN = "AAAAAAAAAAAAAAAAAAAAANRILgAAAAAAnNwIzUejRCOuH5E6I8xnZz4puTs%3D1Zv7ttfk8LF81IUq16cHjhLTvJu4FA33AGWWjCpTnA"
USERNAME = "Mimiwftt"

session = requests.Session()
session.verify = False
session.headers.update({
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
    "Authorization": f"Bearer {TOKEN}",
    "X-Twitter-Active-User": "yes",
    "X-Twitter-Client-Language": "zh-cn",
    "Accept": "*/*",
})

# guest token
resp = session.post("https://api.x.com/1.1/guest/activate.json",
                     headers={"Content-Type": "application/x-www-form-urlencoded"})
if resp.status_code == 200:
    session.headers["X-Guest-Token"] = resp.json().get("guest_token")

# user info
user_vars = {'screen_name': USERNAME, 'withSafetyModeUserFields': False}
user_features = {
    'hidden_profile_likes_enabled': True, 'hidden_profile_subscriptions_enabled': True,
    'responsive_web_graphql_exclude_directive_enabled': True, 'verified_phone_label_enabled': False,
    'subscriptions_verification_info_is_identity_verified_enabled': True,
    'subscriptions_verification_info_verified_since_enabled': True,
    'highlights_tweets_tab_ui_enabled': True, 'responsive_web_twitter_article_notes_tab_enabled': False,
    'creator_subscriptions_tweet_preview_api_enabled': True,
    'responsive_web_graphql_skip_user_profile_image_extensions_enabled': False,
    'responsive_web_graphql_timeline_navigation_enabled': True
}
params = {
    "variables": json.dumps(user_vars),
    "features": json.dumps(user_features),
    "fieldToggles": json.dumps({"withAuxiliaryUserLabels": False})
}

resp = session.get("https://x.com/i/api/graphql/NimuplG1OB7Fd2btCLdBOw/UserByScreenName", params=params)
data = resp.json()
user_id = data.get("data", {}).get("user", {}).get("result", {}).get("rest_id")
print(f"User ID: {user_id}")

# UserHighlightsTweets
HIGHLIGHTS_FEATURES = {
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

variables = {
    'userId': user_id,
    'count': 20,
    'includePromotedContent': True,
    'withVoice': True
}

params = {
    "variables": json.dumps(variables),
    "features": json.dumps(HIGHLIGHTS_FEATURES)
}

resp = session.get("https://x.com/i/api/graphql/tHFm_XZc_NNi-CfUThwbNw/UserHighlightsTweets", params=params)
print(f"\nUserHighlightsTweets: HTTP {resp.status_code}, {len(resp.text)} bytes")

if resp.status_code == 200:
    data = resp.json()
    # 保存
    with open("highlights_debug.json", "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    
    # 探索结构
    d = data.get("data", {})
    print(f"data keys: {list(d.keys())}")
    
    u = d.get("user", {})
    print(f"user keys: {list(u.keys())}")
    
    r = u.get("result", {})
    print(f"result __typename: {r.get('__typename')}")
    
    # 看看有哪些键
    for key in r:
        if key.startswith("timeline") or key == "__typename":
            continue
        val = r[key]
        if isinstance(val, dict):
            print(f"  {key} (dict): {list(val.keys())[:5]}")
        elif isinstance(val, list):
            print(f"  {key} (list): {len(val)} items")
            if val:
                print(f"    first item type: {type(val[0]).__name__}")
                if isinstance(val[0], dict):
                    print(f"    first item keys: {list(val[0].keys())[:5]}")
        else:
            print(f"  {key}: {str(val)[:80]}")
    
    # 找推文相关
    def find_tweets(obj, path=""):
        if isinstance(obj, dict):
            if obj.get("__typename") == "Tweet":
                legacy = obj.get("legacy", {})
                print(f"\n🐦 推文 at {path}:")
                print(f"   ID: {obj.get('rest_id')}")
                print(f"   文本: {legacy.get('full_text', '')[:150]}")
                print(f"   时间: {legacy.get('created_at')}")
                print(f"   点赞: {legacy.get('favorite_count')}, 转发: {legacy.get('retweet_count')}")
                return 1
            count = 0
            for k, v in obj.items():
                count += find_tweets(v, f"{path}.{k}")
            return count
        elif isinstance(obj, list):
            count = 0
            for i, v in enumerate(obj[:50]):
                count += find_tweets(v, f"{path}[{i}]")
            return count
        return 0
    
    total = find_tweets(data)
    print(f"\n总计找到 {total} 条推文")
