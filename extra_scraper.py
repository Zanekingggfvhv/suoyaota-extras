"""
最后的补充抓取 - 使用 Tweets+Replies 端点
"""
import json, time, os, sys, random, requests, warnings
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

def log(msg):
    print(msg, flush=True)

def gql(endpoint, variables):
    params = {"variables": json.dumps(variables), "features": json.dumps(FEATURES)}
    url = f"https://x.com/i/api/graphql/{endpoint}"
    for attempt in range(3):
        try:
            resp = session.get(url, params=params, timeout=20)
            if resp.status_code == 200:
                return resp.json()
            elif resp.status_code == 429:
                wait = 60 * (attempt + 1)
                log(f"  429! wait {wait}s")
                time.sleep(wait)
                continue
            elif resp.status_code >= 400:
                log(f"  HTTP {resp.status_code}")
                return None
        except Exception as e:
            log(f"  err: {e}")
            time.sleep(5)
    return None

def extract_media(tweet):
    media_list = []
    legacy = tweet.get("legacy", {})
    entities = legacy.get("extended_entities", {}) or legacy.get("entities", {})
    for m in entities.get("media", []):
        item = {"type": m.get("type"), "url": m.get("media_url_https", "")}
        if m.get("type") in ("video", "animated_gif"):
            variants = m.get("video_info", {}).get("variants", [])
            mp4s = [v for v in variants if v.get("content_type") == "video/mp4"]
            if mp4s:
                best = max(mp4s, key=lambda v: v.get("bitrate", 0))
                item["video_url"] = best.get("url", "")
        media_list.append(item)
    return media_list

def extract_tweet(tweet):
    legacy = tweet.get("legacy", {})
    core = tweet.get("core", {})
    ul = core.get("user_results", {}).get("result", {}).get("legacy", {})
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
        "is_quote": legacy.get("is_quote_status", False),
        "author": ul.get("screen_name", USERNAME),
        "media": extract_media(tweet),
        "has_media": "extended_entities" in legacy,
    }

def parse_timeline(data):
    tweets, cursor = [], None
    result = data.get("data", {}).get("user", {}).get("result", {})
    timeline = result.get("timeline_v2", {}).get("timeline", {})
    instructions = timeline.get("instructions", [])
    for inst in instructions:
        if inst.get("type") == "TimelineTerminateTimeline":
            return [], "__TERM__"
        if inst.get("type") != "TimelineAddEntries":
            continue
        for entry in inst.get("entries", []):
            c = entry.get("content", {})
            if c.get("cursorType") == "Bottom":
                cursor = c.get("value")
            et = c.get("entryType", "")
            if et == "TimelineTimelineItem":
                tr = c.get("itemContent", {}).get("tweet_results", {}).get("result", {})
                if tr and tr.get("__typename") == "Tweet":
                    tweets.append(extract_tweet(tr))
            elif et == "TimelineTimelineModule":
                for item in c.get("items", []):
                    tr = item.get("item", {}).get("itemContent", {}).get("tweet_results", {}).get("result", {})
                    if tr and tr.get("__typename") == "Tweet":
                        tweets.append(extract_tweet(tr))
    return tweets, cursor

# Load existing tweets
existing = json.load(open(OUTPUT, encoding="utf-8"))
existing_ids = {t["id"] for t in existing}
log(f"Loaded {len(existing)} existing tweets")

# Get user ID
uv = {'screen_name': USERNAME, 'withSafetyModeUserFields': False}
ud = gql('NimuplG1OB7Fd2btCLdBOw/UserByScreenName', uv)
uid = ud["data"]["user"]["result"]["rest_id"]

# Try different endpoints
endpoints_to_try = [
    # Tweets+Replies (different tab, may have more data)
    ("TweetsAndReplies", "vMkJyzx1wdmvOeeNG0n6Wg/UserTweetsAndReplies"),
    # Media tab
    ("UserMedia", "2tLOJWwGuCTytDrGBg8VwQ/UserMedia"),
]

for name, ep in endpoints_to_try:
    log(f"\n=== Trying {name} ===")
    cursor = None
    page = 0
    added_total = 0
    consecutive_empty = 0
    
    while consecutive_empty < 5:
        page += 1
        time.sleep(2.5 + random.random())
        
        v = {'userId': uid, 'count': 40, 'includePromotedContent': True,
             'withQuickPromoteEligibilityTweetFields': True, 'withVoice': True, 'withV2Timeline': True}
        if cursor:
            v['cursor'] = cursor
        
        data = gql(ep, v)
        if not data:
            log(f"  p{page}: failed")
            consecutive_empty += 1
            continue
        
        tweets, new_cursor = parse_timeline(data)
        if new_cursor == "__TERM__":
            log(f"  Terminated")
            break
        
        if not tweets:
            consecutive_empty += 1
            cursor = new_cursor or cursor
            continue
        
        consecutive_empty = 0
        cursor = new_cursor
        
        # Merge
        new_count = 0
        for t in tweets:
            if t["id"] not in existing_ids:
                existing_ids.add(t["id"])
                existing.append(t)
                new_count += 1
        
        added_total += new_count
        log(f"  p{page}: +{new_count} new -> total {len(existing)} (endpoint: +{added_total})")
        
        if not cursor:
            log(f"  No cursor")
            break
    
    log(f"  {name}: total +{added_total} new tweets")

# Save merged
json.dump(existing, open(OUTPUT, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
log(f"\n[OK] Final: {len(existing)} tweets in {OUTPUT}")

# Stats
retweets = sum(1 for t in existing if t["is_retweet"])
orig = len(existing) - retweets
log(f"     Original: {orig} | Retweets: {retweets}")
media = sum(1 for t in existing if t.get("has_media"))
log(f"     With media: {media}")
