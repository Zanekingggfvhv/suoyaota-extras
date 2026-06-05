"""
智能全量爬虫: UserTweets + 日期搜索 双引擎
突破 ~800 条 API 限制，按日期分段回溯
"""
import json, time, os, sys, random, requests, warnings
warnings.filterwarnings("ignore")

AUTH_TOKEN = "ec099b5c40bcacb7247b2a0d0b38b717cfbd6e5e"
CT0 = "22db0843e559773f7f47b18d3a7d887ee2c76117af8d3333fe551dbebeea113427c4090ee2247d4484ba1b493d814cebb14c5f86015ebe5580a5f56c32ee1707f82c1d789b226d9cdc417fde4fa4fc05"

USERNAME = "Mimiwftt"
TOTAL = 4172
OUTPUT = "tweets_output.json"
CHECKPOINT = "checkpoint.json"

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

def gql(endpoint, variables, features=None):
    f = features or FEATURES
    params = {"variables": json.dumps(variables), "features": json.dumps(f)}
    url = f"https://x.com/i/api/graphql/{endpoint}"
    for attempt in range(4):
        try:
            resp = session.get(url, params=params, timeout=20)
            if resp.status_code == 200:
                return resp.json()
            elif resp.status_code == 429:
                wait = min(90 * (attempt + 1), 300)
                log(f"    429 rate limit, waiting {wait}s...")
                time.sleep(wait)
                continue
            elif resp.status_code >= 400:
                log(f"    HTTP {resp.status_code}, retry in 15s...")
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

def parse_timeline(data):
    tweets, cursor = [], None
    result = data.get("data", {}).get("user", {}).get("result", {})
    instructions = result.get("timeline_v2", {}).get("timeline", {}).get("instructions", [])
    for inst in instructions:
        if inst.get("type") == "TimelineTerminateTimeline":
            return [], "__TERMINATED__"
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

def get_user_tweets(uid, cursor):
    v = {'userId': uid, 'count': 40, 'includePromotedContent': True,
         'withQuickPromoteEligibilityTweetFields': True, 'withVoice': True, 'withV2Timeline': True}
    if cursor:
        v['cursor'] = cursor
    return gql('QWF3SzpHmykQHsQMixG0cg/UserTweets', v)

def search_user_tweets(uid, query, cursor=None):
    """搜索用户推文（日期分段突破限制）"""
    v = {'rawQuery': query, 'count': 40, 'querySource': 'typed_query', 'product': 'Latest'}
    if cursor:
        v['cursor'] = cursor
    return gql('flaR-PUMshxFWZWPNpq4zA/SearchTimeline', v)

def parse_search(data):
    """解析搜索结果（结构与时间线不同）"""
    tweets, cursor = [], None
    result = data.get("data", {}).get("search_by_raw_query", {})
    if not result:
        return [], None
    search_result = result.get("search_timeline", {}).get("timeline", {})
    # 尝试 search_timeline
    if search_result:
        instructions = search_result.get("instructions", [])
        for inst in instructions:
            if inst.get("type") == "TimelineAddEntries":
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

# ====== Main ======

# Load state
cp = {}
if os.path.exists(CHECKPOINT):
    cp = json.load(open(CHECKPOINT))
all_tweets = cp.get("tweets", [])
cursor = cp.get("cursor", None)
page = cp.get("page", 0)
seen = set(cp.get("seen_ids", []))
strategy = cp.get("strategy", "timeline")  # timeline | search

if all_tweets:
    dates = [t["created_at"] for t in all_tweets if t["created_at"]]
    oldest = dates[-1] if dates else "?"
    log(f"[*] Resume: {len(all_tweets)} tweets, page {page}, strategy={strategy}")
    log(f"    Date range: {oldest} -> {dates[0] if dates else '?'}")

# Get user ID
uv = {'screen_name': USERNAME, 'withSafetyModeUserFields': False}
ud = gql('NimuplG1OB7Fd2btCLdBOw/UserByScreenName', uv)
if not ud:
    log("[X] Auth failed - cookie may be expired!")
    sys.exit(1)
uid = ud["data"]["user"]["result"]["rest_id"]
log(f"User: {ud['data']['user']['result']['legacy']['name']} (@{USERNAME}), target={TOTAL}\n")

def save_all():
    json.dump(all_tweets, open(OUTPUT, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    json.dump({"tweets": all_tweets, "cursor": cursor, "page": page, "seen_ids": list(seen),
               "strategy": strategy}, open(CHECKPOINT, "w"))

def add_tweets(new_list):
    global media_count
    added = 0
    for t in new_list:
        if t["id"] not in seen:
            seen.add(t["id"])
            all_tweets.append(t)
            added += 1
            if t["has_media"]:
                media_count += 1
    return added

media_count = sum(1 for t in all_tweets if t.get("has_media"))
consecutive_empty = 0

# Wait for rate limit reset if needed
log("Waiting 60s for rate limit safety...")
time.sleep(60)
log("Starting crawl...\n")

# Phase 1: Continue timeline (if strategy was timeline)
if strategy == "timeline" and cursor:
    log("=== Phase 1: Continue UserTweets timeline ===")
    while len(all_tweets) < TOTAL:
        page += 1
        time.sleep(2.5 + random.random() * 1.5)
        
        if consecutive_empty >= 10:
            log(f"[!] {consecutive_empty} empty pages, switching to search strategy")
            strategy = "search"
            cursor = None
            consecutive_empty = 0
            break
        
        if page % 15 == 0:
            log(f"  [rest] page {page}")
            time.sleep(10)
        
        if page % 30 == 0:
            save_all()
            log(f"  [save] {len(all_tweets)} tweets")
        
        data = get_user_tweets(uid, cursor)
        if not data:
            consecutive_empty += 1
            log(f"[X] p{page} failed (empty={consecutive_empty})")
            time.sleep(30)
            continue
        
        tweets, new_cursor = parse_timeline(data)
        
        if new_cursor == "__TERMINATED__":
            log("[!] Timeline terminated, switching to search")
            strategy = "search"
            cursor = None
            break
        
        if not tweets:
            consecutive_empty += 1
            cursor = new_cursor or cursor
            if consecutive_empty <= 3:
                log(f"[>] p{page}: 0 tweets (empty={consecutive_empty})")
            continue
        
        consecutive_empty = 0
        cursor = new_cursor
        added = add_tweets(tweets)
        pct = min(100, len(all_tweets) * 100 // TOTAL)
        log(f"[>] p{page} +{added} -> {len(all_tweets)}/{TOTAL} ({pct}%) | img:{media_count}")
        
        if not cursor:
            log("[!] No cursor, switching to search")
            strategy = "search"
            break

# Phase 2: Date-range search for older tweets
if strategy == "search" or len(all_tweets) < TOTAL:
    log("\n=== Phase 2: Date-range search ===")
    
    # Determine date ranges to search
    # We have tweets from oldest_date to newest_date
    # Search for earlier periods
    dates = sorted([t["created_at"] for t in all_tweets if t["created_at"]])
    if dates:
        oldest_str = dates[0]  # Format: "Sat May 02 03:52:52 +0000 2026"
        # Parse to YYYY-MM-DD
        from datetime import datetime
        try:
            oldest_dt = datetime.strptime(oldest_str, "%a %b %d %H:%M:%S %z %Y")
            log(f"Oldest tweet: {oldest_dt.strftime('%Y-%m-%d')}")
            
            # Search by month going backward
            search_months = []
            current = oldest_dt.replace(day=1)
            while current.year >= 2026:
                end_month = current
                start_month = current.replace(month=((current.month - 2) % 12) or 12)
                if current.month <= 2:
                    start_month = start_month.replace(year=current.year - 1)
                if start_month.year < 2026:
                    start_month = start_month.replace(year=2026, month=4, day=1)
                
                until_str = end_month.strftime("%Y-%m-%d")
                since_str = start_month.strftime("%Y-%m-%d")
                
                if start_month <= datetime(2026, 4, 1, tzinfo=oldest_dt.tzinfo):
                    break
                
                search_months.append((since_str, until_str))
                current = start_month
                
                if len(search_months) >= 6:
                    break
            
            log(f"Will search {len(search_months)} month ranges: {search_months}")
        except Exception as e:
            log(f"Date parse error: {e}")
            search_months = []
    else:
        search_months = []
    
    # Try general search without date filter first
    search_query = f"from:@{USERNAME}"
    
    for attempt in range(3):
        log(f"\nSearch attempt {attempt+1}: '{search_query}'")
        time.sleep(3)
        
        data = search_user_tweets(uid, search_query)
        if not data:
            log(f"  Search failed")
            continue
        
        tweets, search_cursor = parse_search(data)
        if not tweets:
            log(f"  No results from search")
            # Try search with date range
            if search_months:
                for since_str, until_str in search_months:
                    q = f"from:@{USERNAME} until:{until_str} since:{since_str}"
                    log(f"  Searching: {q}")
                    time.sleep(3)
                    data2 = search_user_tweets(uid, q)
                    if data2:
                        tweets2, _ = parse_search(data2)
                        added = add_tweets(tweets2)
                        log(f"    +{added} tweets")
            continue
        
        added = add_tweets(tweets)
        log(f"  +{added} tweets from search (total: {len(all_tweets)})")
        
        # Paginate search results
        sc = search_cursor
        sp = 0
        while sc and len(all_tweets) < TOTAL:
            sp += 1
            time.sleep(2.5 + random.random())
            data = search_user_tweets(uid, search_query, sc)
            if not data:
                break
            tweets, sc = parse_search(data)
            added = add_tweets(tweets)
            log(f"  search p{sp}: +{added} -> {len(all_tweets)}")
            if not added:
                break

# Final save
save_all()

retweets = sum(1 for t in all_tweets if t["is_retweet"])
orig = len(all_tweets) - retweets
log(f"\n[OK] FINAL: {len(all_tweets)} tweets ({orig} original, {retweets} RT)")
log(f"     Media: {media_count} items")
log(f"     Saved to: {OUTPUT}")
if all_tweets:
    favs = [t["favorite_count"] for t in all_tweets]
    log(f"     Avg likes: {sum(favs)/len(favs):.0f} | Max: {max(favs):,}")
