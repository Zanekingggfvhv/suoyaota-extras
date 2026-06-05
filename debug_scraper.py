"""
调试版 - 查看 API 原始返回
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

# 获取 guest token
resp = session.post("https://api.x.com/1.1/guest/activate.json",
                     headers={"Content-Type": "application/x-www-form-urlencoded"})
if resp.status_code == 200:
    token = resp.json().get("guest_token")
    session.headers["X-Guest-Token"] = token
    print(f"✓ Guest token: {token[:20]}...")

# 获取用户信息
user_vars = {'screen_name': USERNAME, 'withSafetyModeUserFields': False}
params = {
    "variables": json.dumps(user_vars),
    "features": json.dumps({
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
    }),
    "fieldToggles": json.dumps({"withAuxiliaryUserLabels": False})
}

resp = session.get("https://x.com/i/api/graphql/NimuplG1OB7Fd2btCLdBOw/UserByScreenName", params=params)
if resp.status_code == 200:
    data = resp.json()
    user_result = data.get("data", {}).get("user", {}).get("result", {})
    user_id = user_result.get("rest_id")
    print(f"✓ 用户: {user_result.get('legacy', {}).get('name')} (ID: {user_id})")
    
    # 获取推文
    tweet_vars = {
        'userId': user_id,
        'count': 20,
        'includePromotedContent': True,
        'withQuickPromoteEligibilityTweetFields': True,
        'withVoice': True,
        'withV2Timeline': True
    }
    params2 = {
        "variables": json.dumps(tweet_vars),
        "features": json.dumps(FEATURES)
    }
    
    print(f"\n请求推文...")
    resp2 = session.get("https://x.com/i/api/graphql/QWF3SzpHmykQHsQMixG0cg/UserTweets", params=params2)
    print(f"HTTP {resp2.status_code}")
    print(f"响应长度: {len(resp2.text)} 字节")
    
    if resp2.status_code == 200:
        raw = resp2.json()
        
        # 保存原始响应
        with open("debug_response.json", "w", encoding="utf-8") as f:
            json.dump(raw, f, ensure_ascii=False, indent=2)
        print("✓ 原始响应已保存到 debug_response.json")
        
        # 探索数据结构
        print("\n--- 数据结构探索 ---")
        d = raw.get("data", {})
        print(f"data keys: {list(d.keys())}")
        
        u = d.get("user", {})
        print(f"user keys: {list(u.keys())}")
        
        r = u.get("result", {})
        print(f"result keys: {list(r.keys())}")
        print(f"result __typename: {r.get('__typename')}")
        
        tv2 = r.get("timeline_v2", {})
        print(f"timeline_v2 keys: {list(tv2.keys())}")
        
        tl = tv2.get("timeline", {})
        print(f"timeline keys: {list(tl.keys())}")
        
        instructions = tl.get("instructions", [])
        print(f"instructions count: {len(instructions)}")
        
        for i, inst in enumerate(instructions):
            t = inst.get("type", "?")
            if t == "TimelineAddEntries":
                entries = inst.get("entries", [])
                print(f"  [{i}] {t}: {len(entries)} entries")
                for j, entry in enumerate(entries[:5]):
                    c = entry.get("content", {})
                    et = c.get("entryType", "?")
                    ct = c.get("cursorType", "")
                    if ct:
                        print(f"      [{j}] cursor: {ct} = {c.get('value', '')[:30]}")
                    elif et == "TimelineTimelineItem":
                        tr = c.get("itemContent", {}).get("tweet_results", {}).get("result", {})
                        tn = tr.get("__typename", "?")
                        txt = tr.get("legacy", {}).get("full_text", "")[:80]
                        print(f"      [{j}] {et}: {tn} | {txt}...")
                    elif et == "TimelineTimelineModule":
                        items = c.get("items", [])
                        print(f"      [{j}] {et}: {len(items)} items")
                    else:
                        print(f"      [{j}] {et}")
            else:
                print(f"  [{i}] {t}")
    else:
        print(f"错误: {resp2.text[:500]}")
else:
    print(f"用户信息失败: {resp.status_code} {resp.text[:200]}")
