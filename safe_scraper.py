"""
安全抓取 X 推文 - 使用 twikit 登录
严格限速，模拟正常用户行为，绝不触发风控
"""
import asyncio
import json
import time
from twikit import Client

EMAIL = "zwang76335@gmail.com"
PASSWORD = "Zw19991226"
USERNAME = "Mimiwftt"
MAX_TWEETS = 500
OUTPUT_FILE = "tweets_output.json"

async def main():
    client = Client(language='zh-cn')
    
    print("🔐 正在登录 X ...")
    
    try:
        # 登录
        await client.login(
            auth_info_1=EMAIL,
            password=PASSWORD
        )
        print(f"✅ 登录成功！当前用户: @{client.user.screen_name}")
        
    except Exception as e:
        print(f"❌ 登录失败: {e}")
        return
    
    print(f"\n🔍 获取 @{USERNAME} 的用户信息...")
    
    try:
        user = await client.get_user_by_screen_name(USERNAME)
        print(f"用户: {user.name} (@{user.screen_name})")
        print(f"推文总数: {user.statuses_count:,}")
        print(f"关注者: {user.followers_count:,}")
    except Exception as e:
        print(f"❌ 获取用户信息失败: {e}")
        return
    
    print(f"\n📥 开始抓取推文（最多 {MAX_TWEETS} 条）...")
    print("   安全策略: 每次40条 | 间隔2-3秒 | 最多13页\n")
    
    all_tweets = []
    batch = None
    page = 0
    
    try:
        # 第一批
        print(f"📄 第 1 页...", end=" ")
        batch = await user.get_tweets('Tweets', count=40)
        
        count = len(batch) if batch else 0
        all_tweets.extend(batch if batch else [])
        print(f"+{count} 条 (总计 {len(all_tweets)})")
        
        # 翻页
        while len(all_tweets) < MAX_TWEETS and batch:
            page += 1
            
            # 关键安全措施：间隔 2-3 秒，模拟正常浏览行为
            delay = 2.0 + (page % 3) * 0.5  # 2.0 ~ 3.0 秒
            await asyncio.sleep(delay)
            
            print(f"📄 第 {page+1} 页...", end=" ")
            
            try:
                more = await batch.next()
                if not more:
                    print("没有更多推文了")
                    break
                
                all_tweets.extend(more)
                batch = more
                print(f"+{len(more)} 条 (总计 {len(all_tweets)})")
                
            except Exception as e:
                err_msg = str(e)
                if '429' in err_msg or 'rate' in err_msg.lower():
                    print(f"\n⚠ 触发限速，等待 60 秒...")
                    await asyncio.sleep(60)
                    continue
                else:
                    print(f"出错: {e}")
                    break
        
    except Exception as e:
        print(f"\n❌ 抓取出错: {e}")
    
    # 保存结果
    result = []
    for t in all_tweets:
        try:
            result.append({
                "id": str(t.id),
                "text": t.text,
                "created_at": str(t.created_at) if t.created_at else None,
                "retweet_count": getattr(t, 'retweet_count', 0),
                "favorite_count": getattr(t, 'favorite_count', 0),
                "reply_count": getattr(t, 'reply_count', 0),
                "view_count": getattr(t, 'view_count', 'N/A'),
                "is_retweet": hasattr(t, 'retweeted_tweet') and t.retweeted_tweet is not None,
            })
        except Exception:
            continue
    
    with open(OUTPUT_FILE, 'w', encoding='utf-8') as f:
        json.dump(result, f, ensure_ascii=False, indent=2)
    
    print(f"\n{'='*50}")
    print(f"✅ 保存 {len(result)} 条推文 → {OUTPUT_FILE}")
    
    if result:
        print(f"\n📋 预览:")
        for i, t in enumerate(result[:5]):
            text = t['text'][:120].replace('\n', ' ')
            print(f"\n[{i+1}] {t['created_at']}")
            print(f"    {text}...")
            print(f"    ❤{t['favorite_count']:,}  🔄{t['retweet_count']:,}  💬{t['reply_count']:,}")

if __name__ == "__main__":
    asyncio.run(main())
