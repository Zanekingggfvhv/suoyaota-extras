"""
CFFEX 机构持仓 × 指数走势 相关性回测
=====================================
从 CFFEX 官网拉历史持仓，与同期指数涨跌做相关性分析
找出哪些机构的步调与大盘最一致，中信专项

用法: python cffex_backtest.py [回看天数] [--detail]
      python cffex_backtest.py 60        # 回看60个交易日
      python cffex_backtest.py 60 --top10  # 只显示相关性最高的10家
"""
import sys, urllib.request, xml.etree.ElementTree as ET
from datetime import datetime, timedelta
from collections import defaultdict
import json, io

# Fix Windows GBK encoding
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
CFFEX_URL = "http://www.cffex.com.cn/sj/ccpm"
PRODUCTS = [("IF", "沪深300"), ("IH", "上证50"), ("IC", "中证500"), ("IM", "中证1000")]

# ═══════════════════════════════════════════════
# 获取交易日列表
# ═══════════════════════════════════════════════
def get_trading_days(end_date, count):
    """往前推 count 个交易日"""
    days = []
    dt = datetime.strptime(end_date, "%Y-%m-%d") if isinstance(end_date, str) else end_date
    while len(days) < count:
        if dt.weekday() < 5:  # Mon-Fri (简化，不处理节假日)
            days.append(dt.strftime("%Y-%m-%d"))
        dt -= timedelta(days=1)
    return sorted(days)

# ═══════════════════════════════════════════════
# 获取指数日收益 (东方财富 API)
# ═══════════════════════════════════════════════
INDEX_CODES = {
    "IF": "1.000300",   # 沪深300
    "IH": "1.000016",   # 上证50
    "IC": "1.000905",   # 中证500
    "IM": "1.000852",   # 中证1000
}

def fetch_index_returns(days):
    """获取指数日收益，返回 {date: {IF: return_pct, ...}}"""
    # 使用东方财富日K线 API
    returns = defaultdict(dict)
    
    for code, full_code in INDEX_CODES.items():
        # 计算起始日期
        start = datetime.strptime(days[0], "%Y-%m-%d") - timedelta(days=10)
        end = datetime.strptime(days[-1], "%Y-%m-%d") + timedelta(days=1)
        
        url = (
            f"https://push2his.eastmoney.com/api/qt/stock/kline/get?"
            f"secid={full_code}&fields1=f1,f2,f3,f4,f5,f6&fields2=f51,f52,f53,f54,f55,f56,f57,f58,f59,f60,f61"
            f"&klt=101&fqt=1&end=20500101&lmt={len(days)+20}"
        )
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            data = json.loads(urllib.request.urlopen(req, timeout=15).read().decode("utf-8"))
            klines = data.get("data", {}).get("klines", [])
            for kline in klines:
                parts = kline.split(",")
                date_str = parts[0]
                if date_str in days:
                    pct_chg = float(parts[8]) if len(parts) > 8 else 0  # 涨跌幅
                    returns[date_str][code] = pct_chg
        except Exception as e:
            print(f"  [warn] 无法获取 {code} 指数数据: {e}")
    
    return dict(returns)


# ═══════════════════════════════════════════════
# 解析 CFFEX XML
# ═══════════════════════════════════════════════
def parse_cffex_members(xml_text):
    """返回 {member_name: {long_chg, short_chg, net_chg}}"""
    root = ET.fromstring(xml_text)
    instruments = sorted({d.findtext("instrumentid","") for d in root.findall("data")})
    if not instruments:
        return {}
    front_month = instruments[0]

    members = {}
    for data in root.findall("data"):
        if data.findtext("instrumentid") != front_month:
            continue
        if int(data.findtext("rank", "999")) > 20:
            continue

        dtype = data.findtext("datatypeid", "")
        name = data.findtext("shortname", "")
        vol = int(float(data.findtext("volume", "0") or 0))
        var = int(float(data.findtext("varvolume", "0") or 0))

        if name not in members:
            members[name] = {"long_chg": 0, "short_chg": 0, "net_chg": 0}
        
        if dtype == "2":
            members[name]["long_chg"] = var
        elif dtype == "0":
            members[name]["short_chg"] = var

    for m in members.values():
        m["net_chg"] = m["long_chg"] - m["short_chg"]
    
    return members


# ═══════════════════════════════════════════════
# 主回测
# ═══════════════════════════════════════════════
def backtest(lookback_days=60):
    end_date = datetime.now().strftime("%Y-%m-%d")
    trading_days = get_trading_days(end_date, lookback_days)
    
    print(f"\n{'='*80}")
    print(f"  CFFEX 机构持仓 × 指数走势 相关性回测")
    print(f"  回看: {trading_days[0]} → {trading_days[-1]} ({len(trading_days)} 个交易日)")
    print(f"{'='*80}")
    
    # ── 获取指数收益 ──
    print(f"\n📊 获取指数日收益...")
    index_returns = fetch_index_returns(trading_days)
    valid_idx_days = sorted(index_returns.keys())
    print(f"  获取到 {len(valid_idx_days)} 天指数数据")
    
    # ── 获取 CFFEX 持仓 ──
    print(f"\n📊 获取 CFFEX 历史持仓...")
    # 结构: {date: {code: {member: {net_chg}}}}
    cffex_data = defaultdict(lambda: defaultdict(dict))
    fetched = 0
    failed = 0
    
    for date_str in trading_days:
        dt = datetime.strptime(date_str, "%Y-%m-%d")
        for code, cn_name in PRODUCTS:
            url = f"{CFFEX_URL}/{dt.year}{dt.month:02d}/{dt.day:02d}/{code}.xml"
            try:
                req = urllib.request.Request(url, headers={
                    "User-Agent": UA,
                    "Referer": "http://www.cffex.com.cn/cn/ccpm.html",
                })
                xml_text = urllib.request.urlopen(req, timeout=10).read().decode("utf-8")
                members = parse_cffex_members(xml_text)
                if members:
                    cffex_data[date_str][code] = members
                    fetched += 1
            except:
                pass  # 非交易日/节假日
        
        if (fetched % 20) == 0 and fetched > 0:
            print(f"  已获取 {fetched} 条...", end="\r")
    
    print(f"\n  共获取 {fetched} 条有效持仓记录")
    
    if not cffex_data:
        print("❌ 无数据")
        return
    
    # ── 按机构汇总 ──
    # 每个机构在每一天的"综合净变动" = sum over contracts of net_chg
    # 然后与对应日期的指数收益做相关性
    
    # 先收集所有出现的机构
    all_members = set()
    for date_data in cffex_data.values():
        for code_data in date_data.values():
            all_members.update(code_data.keys())
    
    print(f"\n  共出现 {len(all_members)} 个机构会员")
    
    # 对每个机构，构建时间序列
    # 机构判定 "偏多/偏空/中性" 而非连续值（因为手数绝对值受合约规模影响）
    # 我们用 +1 (net>0) / -1 (net<0) / 0 (net=0) 作为机构方向信号
    
    # ── 相关性计算 ──
    print(f"\n{'='*80}")
    print(f"  机构持仓方向 × 指数涨跌 相关性排名")
    print(f"{'='*80}")
    
    results = []
    
    for member_name in sorted(all_members):
        # 构建该机构在各指数上的方向序列
        # 对每个指数分别算相关性
        for code, cn_name in PRODUCTS:
            # IF 对应沪深300指数，IH对应对上证50，IC对应对中证500，IM对应中证1000
            idx_returns = []  # 指数当日涨跌幅
            member_dirs = []  # 机构当日净变动方向
            
            for date_str in sorted(set(cffex_data.keys()) & set(index_returns.keys())):
                idx_ret = index_returns.get(date_str, {}).get(code)
                member_net = None
                
                if date_str in cffex_data and code in cffex_data[date_str]:
                    member = cffex_data[date_str][code].get(member_name)
                    if member:
                        member_net = member["net_chg"]
                
                if idx_ret is not None and member_net is not None:
                    idx_returns.append(idx_ret)
                    member_dirs.append(1 if member_net > 0 else (-1 if member_net < 0 else 0))
            
            if len(idx_returns) < 10:  # 至少10个有效数据点
                continue
            
            # 计算皮尔逊相关系数
            n = len(idx_returns)
            sum_x = sum(idx_returns)
            sum_y = sum(member_dirs)
            sum_xy = sum(x * y for x, y in zip(idx_returns, member_dirs))
            sum_x2 = sum(x * x for x in idx_returns)
            sum_y2 = sum(y * y for y in member_dirs)
            
            denom = ((n * sum_x2 - sum_x * sum_x) * (n * sum_y2 - sum_y * sum_y)) ** 0.5
            if denom == 0:
                continue
            
            r = (n * sum_xy - sum_x * sum_y) / denom
            
            # 计算胜率：机构方向与指数方向一致的天数
            correct = sum(1 for x, y in zip(idx_returns, member_dirs) if (x > 0 and y > 0) or (x < 0 and y < 0))
            hit_rate = correct / n if n > 0 else 0
            
            # 计算"偏空日"胜率（机构偏空→指数下跌）
            bear_days = [(x, y) for x, y in zip(idx_returns, member_dirs) if y < 0]
            bear_correct = sum(1 for x, y in bear_days if x < 0) if bear_days else 0
            bear_rate = bear_correct / len(bear_days) if bear_days else 0
            
            # 计算"偏多日"胜率（机构偏多→指数上涨）
            bull_days = [(x, y) for x, y in zip(idx_returns, member_dirs) if y > 0]
            bull_correct = sum(1 for x, y in bull_days if x > 0) if bull_days else 0
            bull_rate = bull_correct / len(bull_days) if bull_days else 0
            
            results.append({
                "member": member_name,
                "code": code,
                "cn_name": cn_name,
                "n": n,
                "r": r,
                "hit_rate": hit_rate,
                "bear_rate": bear_rate,
                "bull_rate": bull_rate,
                "is_citic": "中信" in member_name,
            })
    
    # ── 排序输出 ──
    results.sort(key=lambda x: abs(x["r"]), reverse=True)
    
    top_n = int(sys.argv[2]) if len(sys.argv) > 2 and sys.argv[2].isdigit() else 0
    
    # ── 中信专项 ──
    print(f"\n{'─'*80}")
    print(f"  ⭐ 中信系机构专项")
    print(f"{'─'*80}")
    print(f"  {'机构':20s} {'合约':>6s} {'样本':>5s} {'相关系数':>8s} {'胜率':>7s} {'偏多胜率':>8s} {'偏空胜率':>8s}")
    print(f"  {'─'*20} {'─'*6} {'─'*5} {'─'*8} {'─'*7} {'─'*8} {'─'*8}")
    
    citic_results = [r for r in results if r["is_citic"]]
    for r in sorted(citic_results, key=lambda x: abs(x["r"]), reverse=True):
        bar = "█" * min(int(abs(r["r"]) * 20), 20)
        print(f"  {r['member']:20s} {r['code']:>6s} {r['n']:>5d} {r['r']:>+8.3f} {r['hit_rate']:>6.1%} {r['bull_rate']:>7.1%} {r['bear_rate']:>7.1%}  {bar}")
    
    # ── 全机构排名 ──
    print(f"\n{'─'*80}")
    print(f"  全机构相关性排名 (按 |r| 降序)")
    print(f"{'─'*80}")
    print(f"  {'机构':20s} {'合约':>6s} {'样本':>5s} {'相关系数':>8s} {'胜率':>7s} {'偏多胜率':>8s} {'偏空胜率':>8s}")
    print(f"  {'─'*20} {'─'*6} {'─'*5} {'─'*8} {'─'*7} {'─'*8} {'─'*8}")
    
    shown = 0
    for r in results:
        if top_n and shown >= top_n:
            break
        bar = "█" * min(int(abs(r["r"]) * 20), 20)
        mark = " ⭐" if r["is_citic"] else ""
        print(f"  {r['member']:20s} {r['code']:>6s} {r['n']:>5d} {r['r']:>+8.3f} {r['hit_rate']:>6.1%} {r['bull_rate']:>7.1%} {r['bear_rate']:>7.1%}  {bar}{mark}")
        shown += 1
    
    # ── 汇总洞察 ──
    print(f"\n{'='*80}")
    print(f"  📊 汇总洞察")
    print(f"{'='*80}")
    
    # 胜率>55%的机构
    good_hitters = [r for r in results if r["hit_rate"] > 0.55 and r["n"] >= 15]
    good_hitters.sort(key=lambda x: x["hit_rate"], reverse=True)
    
    if good_hitters:
        print(f"\n  胜率 > 55% 的机构 (可能具有领先性):")
        for r in good_hitters[:10]:
            mark = " ⭐中信" if r["is_citic"] else ""
            print(f"    {r['member']:20s} {r['code']:>6s} 胜率={r['hit_rate']:.1%}  r={r['r']:+.3f} (n={r['n']}){mark}")
    
    # 中信总结
    if citic_results:
        avg_r = sum(r["r"] for r in citic_results) / len(citic_results)
        best_citic = max(citic_results, key=lambda x: abs(x["r"]))
        print(f"\n  ⭐ 中信系平均相关系数: {avg_r:+.3f}")
        print(f"  ⭐ 中信最强信号: {best_citic['member']} × {best_citic['cn_name']}({best_citic['code']})")
        print(f"     r={best_citic['r']:+.3f}, 胜率={best_citic['hit_rate']:.1%}, n={best_citic['n']}")
    
    print(f"\n  ⚠️ 注:")
    print(f"    1. 相关系数基于机构当日净变动方向(±1) × 指数当日涨跌幅")
    print(f"    2. 这里测算的是 '同步性' 而非 '领先性'")
    print(f"    3. 领先性需要将机构信号滞后/领先N天再测（可扩展）")
    print(f"    4. 节假日可能导致部分日期缺失\n")


if __name__ == "__main__":
    days = int(sys.argv[1]) if len(sys.argv) > 1 else 60
    backtest(days)
