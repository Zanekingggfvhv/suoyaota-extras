"""
Serenity X Crawler — crawl.py
Time-sharded X profile crawler with multiple fallback strategies.

本模块提供多种爬取策略，按优先级尝试：
1. fxtwitter API (无需认证，获取用户资料)
2. vxtwitter API (备选)
3. X.com GraphQL API (访客模式，用户资料可获取)
4. nitter.net (如实例可用)

使用方式：
    python crawl.py --handle Mimiwftt
    python crawl.py --handle Mimiwftt --since 2024-01-01 --until 2026-07-01

注意：2025年后 X/Twitter 限制了访客模式的用户时间线访问。
      完整推文获取需要 X 账号登录或 nitter 实例。
"""
import json
import time
import requests
import argparse
import warnings
from datetime import datetime, timezone
from typing import Optional

warnings.filterwarnings("ignore")

# X API 常量
X_BEARER_TOKEN = "AAAAAAAAAAAAAAAAAAAAANRILgAAAAAAnNwIzUejRCOuH5E6I8xnZz4puTs%3D1Zv7ttfk8LF81IUq16cHjhLTvJu4FA33AGWWjCpTnA"

# 最新 GraphQL 端点 ID（从 X.com JS 中提取）
GRAPHQL_ENDPOINTS = {
    "UserByScreenName": "IGgvgiOx4QZndDHuD3x9TQ/UserByScreenName",
    "UserTweets": "PNd0vlufvrcIwrAnBYKE9g/UserTweets",
    "UserTweetsAndReplies": "EqtpEwt0CoQXmDfq5DKH0A/UserTweetsAndReplies",
    "UserMedia": "g_rGPF0fLON-M9cyVjXuzA/UserMedia",
    "SearchTimeline": "-TFXKoMnMTKdEXcCn-eahw/SearchTimeline",
}

USER_FEATURES = {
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
    'responsive_web_graphql_timeline_navigation_enabled': True,
}

TWEET_FEATURES = {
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


def create_session():
    """创建带标准 headers 的 requests session"""
    session = requests.Session()
    session.verify = False
    session.headers.update({
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
        "Authorization": f"Bearer {X_BEARER_TOKEN}",
        "X-Twitter-Active-User": "yes",
        "X-Twitter-Client-Language": "zh-cn",
        "Accept": "*/*",
        "Accept-Language": "zh-CN,zh;q=0.9",
    })
    return session


def get_guest_token(session) -> Optional[str]:
    """获取 X API 访客令牌"""
    resp = session.post(
        "https://api.x.com/1.1/guest/activate.json",
        headers={"Content-Type": "application/x-www-form-urlencoded"},
        timeout=15,
    )
    if resp.status_code == 200:
        token = resp.json().get("guest_token")
        if token:
            session.headers["X-Guest-Token"] = token
            return token
    return None


def crawl_via_fxtwitter(handle: str) -> dict:
    """
    通过 fxtwitter API 获取用户资料。
    fxtwitter 提供无需认证的用户资料查询。
    """
    result = {"source": "fxtwitter", "user": None, "tweets": [], "success": False}
    
    session = requests.Session()
    session.verify = False
    session.headers.update({"User-Agent": "Mozilla/5.0"})
    
    try:
        resp = session.get(f"https://api.fxtwitter.com/{handle}", timeout=15)
        if resp.status_code == 200:
            data = resp.json()
            user = data.get("user")
            if user:
                result["user"] = {
                    "username": user["screen_name"],
                    "name": user.get("name"),
                    "user_id": user.get("id"),
                    "followers": user.get("followers"),
                    "following": user.get("following"),
                    "tweets_count": user.get("tweets"),
                    "likes": user.get("likes"),
                    "media_count": user.get("media_count"),
                    "description": user.get("description"),
                    "avatar_url": user.get("avatar_url"),
                    "joined": user.get("joined"),
                    "verified": user.get("verification", {}).get("verified", False),
                    "location": user.get("location"),
                    "website": user.get("website"),
                }
                result["success"] = True
    except Exception as e:
        result["error"] = str(e)
    
    return result


def crawl_via_vxtwitter(handle: str) -> dict:
    """
    通过 vxtwitter API 获取用户资料。
    """
    result = {"source": "vxtwitter", "user": None, "tweets": [], "success": False}
    
    session = requests.Session()
    session.verify = False
    session.headers.update({"User-Agent": "Mozilla/5.0"})
    
    try:
        resp = session.get(f"https://api.vxtwitter.com/{handle}", timeout=15)
        if resp.status_code == 200:
            data = resp.json()
            result["user"] = {
                "username": data.get("screen_name"),
                "name": data.get("name"),
                "user_id": data.get("id"),
                "followers": data.get("followers_count"),
                "following": data.get("following_count"),
                "tweets_count": data.get("tweet_count"),
                "description": data.get("description"),
                "avatar_url": data.get("profile_image_url"),
                "verified": not data.get("protected", True),
            }
            result["success"] = True
    except Exception as e:
        result["error"] = str(e)
    
    return result


def crawl_via_x_api(handle: str) -> dict:
    """
    通过 X.com GraphQL API（访客模式）获取用户资料。
    注意：2025年后访客模式无法获取用户时间线。
    """
    result = {"source": "x_api", "user": None, "tweets": [], "success": False}
    
    session = create_session()
    token = get_guest_token(session)
    if not token:
        result["error"] = "无法获取 guest token"
        return result
    
    # 获取用户信息
    variables = {
        "screen_name": handle,
        "withSafetyModeUserFields": True,
        "withSuperFollowsUserFields": True,
    }
    params = {
        "variables": json.dumps(variables),
        "features": json.dumps(USER_FEATURES),
        "fieldToggles": json.dumps({"withAuxiliaryUserLabels": False}),
    }
    
    try:
        resp = session.get(
            f"https://x.com/i/api/graphql/{GRAPHQL_ENDPOINTS['UserByScreenName']}",
            params=params,
            timeout=15,
        )
        if resp.status_code == 200:
            data = resp.json()
            user_result = data.get("data", {}).get("user", {}).get("result", {})
            legacy = user_result.get("legacy", {})
            
            result["user"] = {
                "username": legacy.get("screen_name"),
                "name": legacy.get("name"),
                "user_id": user_result.get("rest_id"),
                "followers": legacy.get("followers_count"),
                "following": legacy.get("friends_count"),
                "tweets_count": legacy.get("statuses_count"),
                "likes": legacy.get("favourites_count"),
                "description": legacy.get("description"),
                "avatar_url": legacy.get("profile_image_url_https"),
                "joined": legacy.get("created_at"),
                "verified": legacy.get("verified", False),
                "location": legacy.get("location"),
            }
            result["success"] = True
        else:
            result["error"] = f"HTTP {resp.status_code}: {resp.text[:200]}"
    except Exception as e:
        result["error"] = str(e)
    
    # 尝试获取推文（已知在访客模式下可能失败）
    if result["user"] and result["user"]["user_id"]:
        tweet_vars = {
            "userId": result["user"]["user_id"],
            "count": 20,
            "includePromotedContent": True,
            "withQuickPromoteEligibilityTweetFields": True,
            "withVoice": True,
            "withV2Timeline": True,
        }
        params = {
            "variables": json.dumps(tweet_vars),
            "features": json.dumps(TWEET_FEATURES),
        }
        try:
            resp = session.get(
                f"https://x.com/i/api/graphql/{GRAPHQL_ENDPOINTS['UserTweets']}",
                params=params,
                timeout=15,
            )
            if resp.status_code == 200:
                data = resp.json()
                instructions = (
                    data.get("data", {})
                    .get("user", {})
                    .get("result", {})
                    .get("timeline_v2", {})
                    .get("timeline", {})
                    .get("instructions", [])
                )
                is_terminated = any(
                    inst.get("type") == "TimelineTerminateTimeline"
                    for inst in instructions
                )
                if is_terminated:
                    result["tweet_access"] = "denied"
                    result["tweet_note"] = (
                        "X 访客模式无法访问用户时间线（返回 TimelineTerminateTimeline）。"
                        "需要 X 账号登录或使用 nitter 实例。"
                    )
        except Exception:
            pass
    
    return result


def crawl(handle: str, since: str = None, until: str = None) -> dict:
    """
    综合爬取用户资料。

    策略优先级：
    1. fxtwitter API（最快、最稳定）
    2. vxtwitter API（备用）
    3. X.com GraphQL API（访客模式）
    """
    print(f"\n🔍 爬取 @{handle} 的用户资料...")
    if since:
        print(f"   时间范围: {since} 至 {until or '现在'}")

    # 策略 1: fxtwitter
    print("\n📌 策略 1: fxtwitter API")
    result = crawl_via_fxtwitter(handle)
    if result["success"]:
        print(f"  ✅ 成功获取用户资料")
        user = result["user"]
        print(f"     用户名: {user['name']} (@{user['username']})")
        print(f"     推文数: {user['tweets_count']:,}")
        print(f"     关注者: {user['followers']:,}")
        print(f"     关注中: {user['following']:,}")
        if user.get("description"):
            desc = user["description"][:100].replace("\n", " ")
            print(f"     简介: {desc}...")
        return result

    # 策略 2: vxtwitter
    print("\n📌 策略 2: vxtwitter API")
    result = crawl_via_vxtwitter(handle)
    if result["success"]:
        print(f"  ✅ 成功获取用户资料")
        return result

    # 策略 3: X.com API
    print("\n📌 策略 3: X.com GraphQL API（访客模式）")
    result = crawl_via_x_api(handle)
    if result["success"]:
        print(f"  ✅ 成功获取用户资料")
        user = result["user"]
        print(f"     用户名: {user['name']} (@{user['username']})")
        print(f"     推文数: {user['tweets_count']:,}")
        if result.get("tweet_access") == "denied":
            print(f"  ⚠ {result.get('tweet_note', '无法获取推文内容')}")
        return result

    print(f"\n❌ 所有策略均失败")
    return result


def main():
    parser = argparse.ArgumentParser(description="Serenity X Crawler — 爬取 X 用户资料")
    parser.add_argument("--handle", required=True, help="X 用户名（不含 @）")
    parser.add_argument("--since", help="起始日期 (YYYY-MM-DD)")
    parser.add_argument("--until", help="结束日期 (YYYY-MM-DD)")
    args = parser.parse_args()

    result = crawl(args.handle, args.since, args.until)

    # 保存结果
    output = {
        "handle": args.handle,
        "crawled_at": datetime.now(timezone.utc).isoformat(),
        "result": result,
    }
    filename = f"{args.handle}_crawl_result.json"
    with open(filename, "w", encoding="utf-8") as f:
        json.dump(output, f, ensure_ascii=False, indent=2)
    print(f"\n📁 结果已保存到 {filename}")


if __name__ == "__main__":
    main()
