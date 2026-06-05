"""
终极合并爬虫: 双端点 + 正确解析路径
QWF3SzpHmykQHsQMixG0cg → timeline_v2 路径
PNd0vlufvrcIwrAnBYKE9g → timeline 路径（新！可突破限制）
"""
import json, time, os, random, requests, warnings
warnings.filterwarnings("ignore")

AUTH_TOKEN = "ec099b5c40bcacb7247b2a0d0b38b717cfbd6e5e"
CT0 = "22db0843e559773f7f47b18d3a7d887ee2c76117af8d3333fe551dbebeea113427c4090ee2247d4484ba1b493d814cebb14c5f86015ebe5580a5f56c32ee1707f82c1d789b226d9cdc417fde4fa4fc05"
USERNAME = "Mimiwftt"
OUTPUT = "tweets_output.json"
CHECKPOINT = "checkpoint_v2.json"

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

def log(msg):
    print(msg, flush=True)

def gql(endpoint, variables):
    params = {"variables": json.dumps(variables), "features": json.dumps(FEATURES)}
    url = f"https://x.com/i/api/graphql/{endpoint}"
    for attempt in range(4):
        try:
            resp = session.get(url, params=params, timeout=20)
            if resp.status_code == 200:
                return resp.json()
            elif resp.status_code == 429:
                wait = min(90 * (attempt + 1), 300)
                log(f"    429! wait {wait}s")
                time.sleep(wait)
                continue
            elif resp.status_code >= 400:
                log(f"    HTTP {resp.status_code}")
                time.sleep(15)
                continue
        except Exception as e:
            log(f"    net: {e}")
            time.sleep(10)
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
                item["bitrate"] = best.get("bitrate", 0)
            item["duration_ms"] = m.get("video_info", {}).get("duration_millis", 0)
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

def parse_timeline_v2(data):
    """解析 timeline_v2 路径 (QWF3SzpHmykQHsQMixG0cg)"""
    tweets, cursor = [], None
    result = data.get("data", {}).get("user", {}).get("result", {})
    instructions = result.get("timeline_v2", {}).get("timeline", {}).get("instructions", [])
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

def parse_timeline_v1(data):
    """解析 timeline 路径 (PNd0vlufvrcIwrAnBYKE9g - 旧版端点)"""
    tweets, cursor = [], None
    result = data.get("data", {}).get("user", {}).get("result", {})
    instructions = result.get("timeline", {}).get("timeline", {}).get("instructions", [])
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

# ====== Main ======

# Load existing from the standard output file
all_tweets = json.load(open(OUTPUT, encoding="utf-8"))
seen = {t["id"] for t in all_tweets}
log(f"Loaded {len(all_tweets)} existing tweets from {OUTPUT}")

# Load new checkpoint
cp = {}
if os.path.exists(CHECKPOINT):
    cp = json.load(open(CHECKPOINT))
cursor = cp.get("cursor", None)
page = cp.get("page", 0)
if page:
    log(f"[*] New endpoint checkpoint: page {page}")

# Get user ID
uv = {'screen_name': USERNAME, 'withSafetyModeUserFields': False}
ud = gql('NimuplG1OB7Fd2btCLdBOw/UserByScreenName', uv)
uid = ud["data"]["user"]["result"]["rest_id"]
log(f"UserID: {uid}\n")

def add_tweets(new_list):
    added = 0
    for t in new_list:
        if t["id"] not in seen:
            seen.add(t["id"])
            all_tweets.append(t)
            added += 1
    return added

def save_all(c, p):
    json.dump(all_tweets, open(OUTPUT, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    json.dump({"cursor": c, "page": p}, open(CHECKPOINT, "w"))

# ====== Phase: New endpoint (PNd0vlufvrcIwrAnBYKE9g) ======
ENDPOINT = "PNd0vlufvrcIwrAnBYKE9g/UserTweets"
USE_TIMELINE_V1 = True  # Using timeline (not timeline_v2) parser

log(f"=== New endpoint: {ENDPOINT} ===")
log("Waiting 30s for safety...")
time.sleep(30)

consecutive_empty = 0
total_new = 0
media_count = sum(1 for t in all_tweets if t.get("has_media"))

while consecutive_empty < 8:
    page += 1
    time.sleep(2.5 + random.random() * 1.5)
    
    if page % 15 == 0:
        log(f"  [rest] page {page}")
        time.sleep(10)
    
    if page % 30 == 0:
        save_all(cursor, page)
        log(f"  [save] {len(all_tweets)} total")
    
    v = {'userId': uid, 'count': 40, 'includePromotedContent': True,
         'withQuickPromoteEligibilityTweetFields': True, 'withVoice': True, 'withV2Timeline': True}
    if cursor:
        v['cursor'] = cursor
    
    data = gql(ENDPOINT, v)
    if not data:
        consecutive_empty += 1
        log(f"  p{page}: failed (empty={consecutive_empty})")
        time.sleep(20)
        continue
    
    tweets, new_cursor = parse_timeline_v1(data)
    
    if new_cursor == "__TERM__":
        log(f"  p{page}: terminated")
        break
    
    if not tweets:
        consecutive_empty += 1
        cursor = new_cursor or cursor
        log(f"  p{page}: 0 tweets (empty={consecutive_empty})")
        continue
    
    consecutive_empty = 0
    cursor = new_cursor
    
    added = add_tweets(tweets)
    for t in tweets:
        if t["id"] in seen and t.get("has_media"):
            pass  # already counted
        elif t.get("has_media"):
            media_count += 1
    
    total_new += added
    log(f"  p{page}: +{added} new (total {len(all_tweets)}) | cursor: {str(cursor)[:30] if cursor else 'None'}")
    
    if not cursor:
        log(f"  No cursor, stopping")
        break

save_all(cursor, page)

log(f"\n[OK] New endpoint added: {total_new} tweets")
log(f"     Total: {len(all_tweets)} tweets in {OUTPUT}")

# Stats
retweets = sum(1 for t in all_tweets if t["is_retweet"])
orig = len(all_tweets) - retweets
media = sum(1 for t in all_tweets if t.get("has_media"))
log(f"     Original: {orig} | RT: {retweets} | Media: {media}")

dates = sorted([t["created_at"] for t in all_tweets if t.get("created_at")])
if dates:
    log(f"     Range: {dates[0]} -> {dates[-1]}")
