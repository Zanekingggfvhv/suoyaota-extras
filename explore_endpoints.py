"""
尝试多个端点获取推文
"""
import json
import time
import requests
import warnings
warnings.filterwarnings("ignore")

USERNAME = "Mimiwftt"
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

session = requests.Session()
session.verify = False
session.headers.update({
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
    "Authorization": f"Bearer {TOKEN}",
    "X-Twitter-Active-User": "yes",
    "X-Twitter-Client-Language": "zh-cn",
    "Accept": "*/*",
    "Accept-Language": "zh-CN,zh;q=0.9",
})

# guest token
resp = session.post("https://api.x.com/1.1/guest/activate.json",
                     headers={"Content-Type": "application/x-www-form-urlencoded"})
if resp.status_code == 200:
    session.headers["X-Guest-Token"] = resp.json().get("guest_token")

# 用户信息
user_vars = {'screen_name': USERNAME, 'withSafetyModeUserFields': False}
user_features = {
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
params = {
    "variables": json.dumps(user_vars),
    "features": json.dumps(user_features),
    "fieldToggles": json.dumps({"withAuxiliaryUserLabels": False})
}

resp = session.get("https://x.com/i/api/graphql/NimuplG1OB7Fd2btCLdBOw/UserByScreenName", params=params)
data = resp.json()
user_result = data.get("data", {}).get("user", {}).get("result", {})
user_id = user_result.get("rest_id")
print(f"用户: {user_result.get('legacy', {}).get('name')} (ID: {user_id})")

# 尝试多个端点
endpoints = [
    # UserTweets
    ("UserTweets", "QWF3SzpHmykQHsQMixG0cg/UserTweets", {
        'userId': user_id, 'count': 20,
        'includePromotedContent': True, 'withQuickPromoteEligibilityTweetFields': True,
        'withVoice': True, 'withV2Timeline': True
    }),
    # UserTweetsAndReplies
    ("UserTweetsAndReplies", "vMkJyzx1wdmvOeeNG0n6Wg/UserTweetsAndReplies", {
        'userId': user_id, 'count': 20,
        'includePromotedContent': True, 'withQuickPromoteEligibilityTweetFields': True,
        'withVoice': True, 'withV2Timeline': True
    }),
    # UserMedia
    ("UserMedia", "2tLOJWwGuCTytDrGBg8VwQ/UserMedia", {
        'userId': user_id, 'count': 20,
        'includePromotedContent': True, 'withQuickPromoteEligibilityTweetFields': True,
        'withVoice': True, 'withV2Timeline': True
    }),
    # UserHighlightsTweets
    ("UserHighlightsTweets", "tHFm_XZc_NNi-CfUThwbNw/UserHighlightsTweets", {
        'userId': user_id, 'count': 20,
        'includePromotedContent': True, 'withVoice': True
    }),
    # SearchTimeline (搜索用户)
    ("SearchTimeline", "flaR-PUMshxFWZWPNpq4zA/SearchTimeline", {
        'rawQuery': f'from:{USERNAME}',
        'count': 20,
        'querySource': 'typed_query',
        'product': 'Top'
    }),
]

for name, endpoint, variables in endpoints:
    params = {
        "variables": json.dumps(variables),
        "features": json.dumps(FEATURES)
    }
    
    resp = session.get(f"https://x.com/i/api/graphql/{endpoint}", params=params)
    print(f"\n{'='*60}")
    print(f"📌 {name}: HTTP {resp.status_code} ({len(resp.text)} bytes)")
    
    if resp.status_code == 200:
        data = resp.json()
        result = data.get("data", {})
        
        # 寻找推文
        tweet_count = 0
        instructions = []
        
        # 遍历可能的路径
        for container_key in ["user", "search_by_raw_query"]:
            container = result.get(container_key, {})
            if isinstance(container, dict):
                inner = container.get("result", container)
                if isinstance(inner, dict):
                    tl = None
                    if "timeline_v2" in inner:
                        tl = inner["timeline_v2"].get("timeline", {})
                    elif "timeline" in inner:
                        tl = inner["timeline"]
                    
                    if tl:
                        instructions = tl.get("instructions", [])
        
        for inst in instructions:
            if inst.get("type") == "TimelineAddEntries":
                for entry in inst.get("entries", []):
                    c = entry.get("content", {})
                    et = c.get("entryType", "")
                    ct = c.get("cursorType", "")
                    
                    if ct == "Bottom":
                        print(f"  📍 底部游标: {c.get('value', '')[:30]}")
                    elif et == "TimelineTimelineItem":
                        tweet_result = c.get("itemContent", {}).get("tweet_results", {}).get("result", {})
                        if tweet_result and tweet_result.get("__typename") == "Tweet":
                            tweet_count += 1
                    elif et == "TimelineTimelineModule":
                        items = c.get("items", [])
                        tweet_count += len(items)
        
        terminated = any(inst.get("type") == "TimelineTerminateTimeline" for inst in instructions)
        print(f"  推文数: {tweet_count}")
        print(f"  时间线终止: {terminated}")
        
        if tweet_count == 0:
            # 打印前几条指令
            for inst in instructions[:3]:
                print(f"  指令: {inst.get('type')}")
    else:
        print(f"  {resp.text[:200]}")

    time.sleep(1)
