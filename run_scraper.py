"""
全量抓取 + 媒体提取（基于已验证的 cookie_scraper）
"""
import json
import time
import os
import sys
import random
import requests
import warnings
warnings.filterwarnings("ignore")

AUTH_TOKEN = "ec099b5c40bcacb7247b2a0d0b38b717cfbd6e5e"
CT0 = "22db0843e559773f7f47b18d3a7d887ee2c76117af8d3333fe551dbebeea113427c4090ee2247d4484ba1b493d814cebb14c5f86015ebe5580a5f56c32ee1707f82c1d789b226d9cdc417fde4fa4fc05"

USERNAME = "Mimiwftt"
TOTAL = 4172
OUTPUT = "tweets_output.json"
CHECKPOINT = "checkpoint.json"
MEDIA_DIR = "tweets_media"

os.makedirs(MEDIA_DIR, exist_ok=True)

session = requests.Session()
session.verify = False
session.cookies.set("auth_token", AUTH_TOKEN, domain="x.com")
session.cookies.set("ct0", CT0, domain="x.com")
session.headers.update({
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
    "Authorization": "Bearer AAAAAAAAAAAAAAAAAAAAANRILgAAAAAAnNwIzUejRCOuH5E6I8xnZz4puTs%3D1Zv7ttfk8LF81IUq16cHjhLTvJu4FA33AGWWjCpTnA",
    "X-Twitter-Active-User": "yes",
    "X-Twitter-Client-Language": "zh-cn",
    "X-Csrf-Token": CT0,
    "Accept": "*/*",
    "Accept-Language": "zh-CN,zh;q=0.9",
    "Origin": "https://x.com",
    "Referer": "https://x.com/",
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
                log(f"  429! wait {wait}s...")
                time.sleep(wait)
                continue
            elif resp.status_code >= 400:
                log(f"  HTTP {resp.status_code}, retry...")
                time.sleep(10)
                continue
        except Exception as e:
            log(f"  net err: {e}, retry...")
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
                item["bitrate"] = best.get("bitrate", 0)
            item["duration_ms"] = m.get("video_info", {}).get("duration_millis", 0)
        media_list.append(item)
    return media_list

def extract_tweet(tweet):
    legacy = tweet.get("legacy", {})
    core = tweet.get("core", {})
    user_legacy = core.get("user_results", {}).get("result", {}).get("legacy", {})
    is_rt = "retweeted_status_result" in legacy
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
        "is_retweet": is_rt,
        "is_quote": legacy.get("is_quote_status", False),
        "author": user_legacy.get("screen_name", USERNAME),
        "media": extract_media(tweet),
        "has_media": "extended_entities" in legacy,
    }

def parse(data):
    tweets, cursor = [], None
    result = data.get("data", {}).get("user", {}).get("result", {})
    instructions = result.get("timeline_v2", {}).get("timeline", {}).get("instructions", [])
    for inst in instructions:
        if inst.get("type") != "TimelineAddEntries":
            continue
        for entry in inst.get("entries", []):
            c = entry.get("content", {})
            if c.get("cursorType") == "Bottom":
                cursor = c.get("value")
                continue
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

# --- checkpoint ---
cp = {}
if os.path.exists(CHECKPOINT):
    cp = json.load(open(CHECKPOINT))
all_tweets = cp.get("tweets", [])
cursor = cp.get("cursor", None)
page = cp.get("page", 0)
seen = set(cp.get("seen_ids", []))
if all_tweets:
    log(f"[*] resume: {len(all_tweets)} tweets from page {page}")

# --- user info ---
log(f"get user info...")
uv = {'screen_name': USERNAME, 'withSafetyModeUserFields': False}
ud = gql('NimuplG1OB7Fd2btCLdBOw/UserByScreenName', uv)
if not ud:
    log("[X] user info failed - cookie may be expired")
    sys.exit(1)
uid = ud["data"]["user"]["result"]["rest_id"]
log(f"OK: {ud['data']['user']['result']['legacy']['name']} (@{USERNAME}), {TOTAL} tweets\n")

# --- crawl ---
consecutive_empty = 0
media_count = sum(1 for t in all_tweets if t.get("has_media"))

while len(all_tweets) < TOTAL:
    page += 1
    
    if consecutive_empty >= 5:
        log(f"[!] {consecutive_empty} empty pages in a row, but continuing...")
        time.sleep(15)
        consecutive_empty = 0  # reset, keep trying
    
    delay = 2.0 + random.random()
    time.sleep(delay)
    
    if page % 15 == 0:
        log(f"  [pause] page {page}, rest 8s...")
        time.sleep(8)
    
    if page % 50 == 0:
        json.dump({"tweets": all_tweets, "cursor": cursor, "page": page, "seen_ids": list(seen)},
                  open(CHECKPOINT, "w"))
        log(f"  [save] checkpoint (page {page}, {len(all_tweets)} tweets)")
    
    data = gql('QWF3SzpHmykQHsQMixG0cg/UserTweets',
               {'userId': uid, 'count': 40, 'includePromotedContent': True,
                'withQuickPromoteEligibilityTweetFields': True, 'withVoice': True,
                'withV2Timeline': True, **({'cursor': cursor} if cursor else {})})
    if not data:
        log(f"[X] page {page} failed")
        time.sleep(30)
        data = gql('QWF3SzpHmykQHsQMixG0cg/UserTweets',
                   {'userId': uid, 'count': 40, 'includePromotedContent': True,
                    'withQuickPromoteEligibilityTweetFields': True, 'withVoice': True,
                    'withV2Timeline': True, **({'cursor': cursor} if cursor else {})})
        if not data:
            log("  still failed, save & exit")
            json.dump({"tweets": all_tweets, "cursor": cursor, "page": page-1, "seen_ids": list(seen)},
                      open(CHECKPOINT, "w"))
            break
    
    tweets, new_cursor = parse(data)
    
    if not tweets:
        consecutive_empty += 1
        cursor = new_cursor or cursor
        continue
    
    consecutive_empty = 0
    cursor = new_cursor
    
    new_tweets = [t for t in tweets if t["id"] not in seen]
    for t in new_tweets:
        seen.add(t["id"])
        if t["has_media"]:
            media_count += 1
    
    if not new_tweets:
        log(f"[>] p{page}: 0 new (dedup)")
        continue
    
    all_tweets.extend(new_tweets)
    pct = min(100, len(all_tweets) * 100 // TOTAL)
    log(f"[>] p{page} +{len(new_tweets)} -> {len(all_tweets)}/{TOTAL} ({pct}%) | img:{media_count}")
    
    if not cursor:
        log("[end] no more pages")
        break

# --- save ---
json.dump(all_tweets, open(OUTPUT, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
json.dump({"tweets": all_tweets, "cursor": cursor, "page": page, "seen_ids": list(seen)},
          open(CHECKPOINT, "w"))

retweets = sum(1 for t in all_tweets if t["is_retweet"])
log(f"\n[OK] Done! {len(all_tweets)} tweets | img:{media_count} | original:{len(all_tweets)-retweets} rt:{retweets}")
log(f"     saved to {OUTPUT}")
if all_tweets:
    favs = [t["favorite_count"] for t in all_tweets]
    log(f"     avg likes: {sum(favs)/len(favs):.0f}  max: {max(favs):,}")
