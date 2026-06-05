"""
使用 Playwright 爬取 X (Twitter) 用户推文
"""
import asyncio
import json
import time
from playwright.async_api import async_playwright

USERNAME = "Mimiwftt"
MAX_TWEETS = 500
OUTPUT_FILE = "tweets_output.json"

async def main():
    async with async_playwright() as p:
        # 启动浏览器
        browser = await p.chromium.launch(
            headless=True,
            args=['--no-sandbox', '--disable-blink-features=AutomationControlled']
        )
        
        context = await browser.new_context(
            user_agent='Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36',
            viewport={'width': 1280, 'height': 800},
            locale='zh-CN',
        )
        
        page = await context.new_page()
        
        # 跳过 webdriver 检测
        await page.add_init_script("""
            Object.defineProperty(navigator, 'webdriver', {get: () => undefined});
        """)
        
        print(f"🔍 访问 https://x.com/{USERNAME} ...")
        
        try:
            # 导航到用户主页
            await page.goto(f'https://x.com/{USERNAME}', wait_until='networkidle', timeout=30000)
            
            # 等待页面加载
            await page.wait_for_timeout(3000)
            
            # 检查是否需要登录
            title = await page.title()
            print(f"页面标题: {title}")
            
            # 截图看看
            await page.screenshot(path='x_profile.png', full_page=False)
            print("✓ 截图已保存到 x_profile.png")
            
            # 检查是否被重定向到登录页
            current_url = page.url
            print(f"当前 URL: {current_url}")
            
            if 'login' in current_url.lower():
                print("⚠ 需要登录才能查看推文")
                print("X/Twitter 要求登录才能查看用户时间线。")
                print("请提供 X 账号的登录信息（用户名/邮箱 + 密码），以便继续抓取。")
                
                # 保存页面内容看看
                content = await page.content()
                with open('x_page.html', 'w', encoding='utf-8') as f:
                    f.write(content)
                print("✓ 页面 HTML 已保存到 x_page.html")
                
            else:
                # 已登录或有公开内容
                print("页面加载成功，开始提取推文...")
                
                tweets_data = []
                seen_texts = set()
                
                # 多次滚动加载
                for scroll_idx in range(30):  # 最多滚动 30 次
                    # 提取当前页面的推文
                    tweet_elements = await page.query_selector_all('article[data-testid="tweet"]')
                    
                    for el in tweet_elements:
                        try:
                            # 提取推文文本
                            text_el = await el.query_selector('[data-testid="tweetText"]')
                            if text_el:
                                text = await text_el.inner_text()
                            else:
                                continue
                            
                            if text in seen_texts:
                                continue
                            seen_texts.add(text)
                            
                            # 提取时间
                            time_el = await el.query_selector('time')
                            tweet_time = await time_el.get_attribute('datetime') if time_el else ''
                            
                            # 提取互动数据
                            stats = {}
                            for stat_name in ['reply', 'retweet', 'like', 'view']:
                                stat_el = await el.query_selector(f'[data-testid="{stat_name}"]')
                                if stat_el:
                                    aria_label = await stat_el.get_attribute('aria-label')
                                    stats[stat_name] = aria_label or ''
                            
                            tweets_data.append({
                                'text': text,
                                'time': tweet_time,
                                'stats': stats,
                            })
                        except Exception as e:
                            continue
                    
                    print(f"  滚动 {scroll_idx+1}/30, 已提取 {len(tweets_data)} 条推文...")
                    
                    if len(tweets_data) >= MAX_TWEETS:
                        break
                    
                    # 滚动到底部
                    await page.evaluate('window.scrollTo(0, document.body.scrollHeight)')
                    await page.wait_for_timeout(2000)  # 等待加载
                
                # 保存结果
                with open(OUTPUT_FILE, 'w', encoding='utf-8') as f:
                    json.dump(tweets_data, f, ensure_ascii=False, indent=2)
                
                print(f"\n✅ 成功保存 {len(tweets_data)} 条推文到 {OUTPUT_FILE}")
                
                # 预览
                for i, t in enumerate(tweets_data[:5]):
                    text = t['text'][:120].replace('\n', ' ')
                    print(f"\n[{i+1}] {t['time']}")
                    print(f"    {text}...")
                
        except Exception as e:
            print(f"❌ 错误: {e}")
            import traceback
            traceback.print_exc()
        
        finally:
            await browser.close()

if __name__ == "__main__":
    asyncio.run(main())
