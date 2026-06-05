"""
用正确的解析路径测试 PNd0vlufvrcIwrAnBYKE9g
"""
import json, requests, warnings
warnings.filterwarnings("ignore")

AUTH_TOKEN = "ec099b5c40bcacb7247b2a0d0b38b717cfbd6e5e"
CT0 = "22db0843e559773f7f47b18d3a7d887ee2c76117af8d3333fe551dbebeea113427c4090ee2247d4484ba1b493d814cebb14c5f86015ebe5580a5f56c32ee1707f82c1d789b226d9cdc417fde4fa4fc05"

session = requests.Session()
session.verify = False
session.cookies.set("auth_token", AUTH_TOKEN, domain="x.com")
session.cookies.set("ct0", CT0, domain="x.com")
session.headers.update({
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
    "Authorization": "Bearer AAAAAAAAAAAAAAAAAAAAANRILgAAAAAAnNwIzUejRCOuH5E6I8xnZz4puTs%3D1Zv7ttfk8LF81IUq16cHjhLTvJu4FA33AGWWjCpTnA",
    "X-Twitter-Active-User": "yes", "X-Twitter-Client-Language": "zh-cn",
    "X-Csrf-Token": CT0, "Accept": "*/*",
    "Origin": "https://x.com", "Referer": "https://x.com/",
})

FEATURES = {
    'rweb_tipjar_consumption_enabled': True,
    'responsive_web_graphql_exclude_directive_enabled': True,
    'verified_phone_label_enabled': False,
    'creator_subscriptions_tweet_preview_api_enabled': True,
    'responsive_web_graphql_timeline_navigation_enabled': True,
    'responsive_web_graphql_skip_user_profile_image_extensions_enabled': False,
    'communities_web_enable_tweet_community_results_fetch': True,
    'c9s_tweet_anatomy_moderator_badge_enabled': True,
    'tweetypie_unmention_optimization_enabled': True,
    'responsive_web_edit_tweet_api_enabled': True,
    'graphql_is_translatable_rweb_tweet_is_translatable_enabled': True,
    'view_counts_everywhere_api_enabled': True,
    'longform_notetweets_consumption_enabled': True,
    'responsive_web_twitter_article_tweet_consumption_enabled': True,
    'tweet_awards_web_tipping_enabled': False,
    'creator_subscriptions_quote_tweet_preview_enabled': False,
    'freedom_of_speech_not_reach_fetch_enabled': True,
    'standardized_nudges_misinfo': True,
    'tweet_with_visibility_results_prefer_gql_limited_actions_policy_enabled': True,
    'rweb_video_timestamps_enabled': True,
    'longform_notetweets_rich_text_read_enabled': True,
    'longform_notetweets_inline_media_enabled': True,
    'responsive_web_enhance_cards_enabled': False,
}

def gql(endpoint, variables):
    params = {"variables": json.dumps(variables), "features": json.dumps(FEATURES)}
    url = f"https://x.com/i/api/graphql/{endpoint}"
    resp = session.get(url, params=params, timeout=20)
    return resp.json() if resp.status_code == 200 else None

uv = {'screen_name': "Mimiwftt", 'withSafetyModeUserFields': False}
ud = gql('NimuplG1OB7Fd2btCLdBOw/UserByScreenName', uv)
uid = ud["data"]["user"]["result"]["rest_id"]

v = {'userId': uid, 'count': 5, 'includePromotedContent': True,
     'withQuickPromoteEligibilityTweetFields': True, 'withVoice': True, 'withV2Timeline': True}

data = gql('PNd0vlufvrcIwrAnBYKE9g/UserTweets', v)

# Parse with timeline (not timeline_v2)
result = data.get("data", {}).get("user", {}).get("result", {})
timeline = result.get("timeline", {}).get("timeline", {})
instructions = timeline.get("instructions", [])

print(f"Instructions: {len(instructions)}")
for i, inst in enumerate(instructions):
    t = inst.get("type", "?")
    if t == "TimelineAddEntries":
        entries = inst.get("entries", [])
        print(f"  [{i}] {t}: {len(entries)} entries")
        for j, entry in enumerate(entries):
            c = entry.get("content", {})
            et = c.get("entryType", "?")
            ct = c.get("cursorType", "")
            if ct:
                print(f"      [{j}] cursor: {ct} = {c.get('value','')[:40]}")
            elif et == "TimelineTimelineItem":
                tr = c.get("itemContent", {}).get("tweet_results", {}).get("result", {})
                legacy = tr.get("legacy", {})
                txt = legacy.get("full_text", "")[:100]
                print(f"      [{j}] Tweet: {txt}")
            elif et == "TimelineTimelineModule":
                items = c.get("items", [])
                print(f"      [{j}] Module: {len(items)} items")
                for k, item in enumerate(items[:2]):
                    tr = item.get("item", {}).get("itemContent", {}).get("tweet_results", {}).get("result", {})
                    legacy = tr.get("legacy", {})
                    txt = legacy.get("full_text", "")[:80]
                    print(f"          [{k}] {txt}")
            else:
                print(f"      [{j}] {et}")
    else:
        print(f"  [{i}] {t}")
