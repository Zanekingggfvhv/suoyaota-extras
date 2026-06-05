"""
尝试不同版本的端点 ID
"""
import json, time, requests, warnings
warnings.filterwarnings("ignore")

AUTH_TOKEN = "ec099b5c40bcacb7247b2a0d0b38b717cfbd6e5e"
CT0 = "22db0843e559773f7f47b18d3a7d887ee2c76117af8d3333fe551dbebeea113427c4090ee2247d4484ba1b493d814cebb14c5f86015ebe5580a5f56c32ee1707f82c1d789b226d9cdc417fde4fa4fc05"
USERNAME = "Mimiwftt"
OUTPUT = "tweets_output.json"

session = requests.Session()
session.verify = False
session.cookies.set("auth_token", AUTH_TOKEN, domain="x.com")
session.cookies.set("ct0", CT0, domain="x.com")
session.headers.update({
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
    "Authorization": "Bearer AAAAAAAAAAAAAAAAAAAAANRILgAAAAAAnNwIzUejRCOuH5E6I8xnZz4puTs%3D1Zv7ttfk8LF81IUq16cHjhLTvJu4FA33AGWWjCpTnA",
    "X-Twitter-Active-User": "yes", "X-Twitter-Client-Language": "zh-cn",
    "X-Csrf-Token": CT0, "Accept": "*/*", "Accept-Language": "zh-CN,zh;q=0.9",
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
    return resp.status_code, len(resp.text), resp.json() if resp.status_code == 200 else None

# Get user ID
uv = {'screen_name': USERNAME, 'withSafetyModeUserFields': False}
code, _, data = gql('NimuplG1OB7Fd2btCLdBOw/UserByScreenName', uv)
uid = data["data"]["user"]["result"]["rest_id"] if data else None
print(f"UserID: {uid}")

# Try every known endpoint
endpoint_variants = {
    "UserTweets": [
        "QWF3SzpHmykQHsQMixG0cg/UserTweets",       # twikit (working)
        "PNd0vlufvrcIwrAnBYKE9g/UserTweets",         # skill
    ],
    "UserTweetsAndReplies": [
        "vMkJyzx1wdmvOeeNG0n6Wg/UserTweetsAndReplies",  # twikit
        "EqtpEwt0CoQXmDfq5DKH0A/UserTweetsAndReplies",  # skill
        "fTC2wZ4BY0nPvUJqwSrh3g/UserTweetsAndReplies",  # older
    ],
    "UserMedia": [
        "2tLOJWwGuCTytDrGBg8VwQ/UserMedia",             # twikit
        "g_rGPF0fLON-M9cyVjXuzA/UserMedia",             # skill
    ],
    "SearchTimeline": [
        "flaR-PUMshxFWZWPNpq4zA/SearchTimeline",        # twikit
        "-TFXKoMnMTKdEXcCn-eahw/SearchTimeline",         # skill
    ],
}

v = {'userId': uid, 'count': 5, 'includePromotedContent': True,
     'withQuickPromoteEligibilityTweetFields': True, 'withVoice': True, 'withV2Timeline': True}

for name, endpoints in endpoint_variants.items():
    print(f"\n{name}:")
    for ep in endpoints:
        code, length, data = gql(ep, v)
        has_tweets = False
        if data:
            result = data.get("data", {}).get("user", {}).get("result", {})
            instructions = result.get("timeline_v2", {}).get("timeline", {}).get("instructions", [])
            has_tweets = any(i.get("type") == "TimelineAddEntries" for i in instructions)
            terminated = any(i.get("type") == "TimelineTerminateTimeline" for i in instructions)
            print(f"  {ep[:30]}... -> {code} ({length}B) | tweets:{has_tweets} | terminate:{terminated}")
        else:
            print(f"  {ep[:30]}... -> {code} ({length}B)")
