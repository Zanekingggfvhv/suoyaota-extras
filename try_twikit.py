"""
使用 twikit 抓取推文（访客模式 + 修复后的 httpx）
"""
import asyncio
import json
from twikit import Client

USERNAME = "Mimiwftt"
MAX_TWEETS = 200
OUTPUT_FILE = "tweets_output.json"

async def main():
    # 访客模式
    client = Client(language='zh-cn')
    
    print(f"正在以访客模式获取 @{USERNAME} 的推文...")
    
    try:
        # 先试访客 client
        from twikit.guest import GuestClient
        guest = GuestClient()
        
        user = await guest.get_user_by_screen_name(USERNAME)
        print(f"用户: {user.name} (@{user.screen_name})")
        print(f"推文总数: {user.statuses_count}")
        
        tweets = []
        try:
            batch = await user.get_tweets('Tweets', count=min(MAX_TWEETS, 40))
            tweets.extend(batch)
            print(f"已获取 {len(tweets)} 条推文...")
            
            while len(tweets) < MAX_TWEETS:
                try:
                    more = await batch.next()
                    if not more:
                        print("没有更多推文了")
                        break
                    tweets.extend(more)
                    batch = more
                    print(f"已获取 {len(tweets)} 条推文...")
                except Exception as e:
                    print(f"翻页错误: {e}")
                    break
        except Exception as e:
            print(f"获取推文错误: {e}")
            import traceback
            traceback.print_exc()
        
        # 保存
        result = []
        for t in tweets:
            result.append({
                "id": t.id,
                "text": t.text,
                "created_at": str(t.created_at),
                "retweet_count": t.retweet_count,
                "favorite_count": t.favorite_count,
                "reply_count": getattr(t, 'reply_count', 0),
                "view_count": getattr(t, 'view_count', 'N/A'),
            })
        
        with open(OUTPUT_FILE, 'w', encoding='utf-8') as f:
            json.dump(result, f, ensure_ascii=False, indent=2)
        
        print(f"\n✅ 成功保存 {len(result)} 条推文到 {OUTPUT_FILE}")
        
        for i, t in enumerate(result[:5]):
            text = t['text'][:120].replace('\n', ' ')
            print(f"\n[{i+1}] {t['created_at']}")
            print(f"    {text}...")
            
    except Exception as e:
        print(f"错误: {type(e).__name__}: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    asyncio.run(main())
