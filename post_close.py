"""
盘后资金动向追踪系统 v1.0
—— 国家队痕迹 + 中信等头部机构席位 + ETF异动 + 北向 + 融资融券
用法: python post_close.py [日期]  默认今天
"""
import sys, json, urllib.request, time, random, re
from datetime import datetime, timedelta
from io import StringIO

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
EM_UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36"

# ── 日期处理 ──
if len(sys.argv) > 1:
    TRADE_DATE = sys.argv[1]
else:
    TRADE_DATE = datetime.now().strftime("%Y-%m-%d")

# ── 东财限流 ──
_last = [0.0]
_em_session = None

def _em_req(url, timeout=15):
    global _last, _em_session
    wait = 1.5 - (time.time() - _last[0])
    if wait > 0:
        time.sleep(wait + random.uniform(0.1, 0.6))
    try:
        req = urllib.request.Request(url, headers={"User-Agent": EM_UA, "Referer": "https://data.eastmoney.com/"})
        r = urllib.request.urlopen(req, timeout=timeout)
        _last[0] = time.time()
        return r
    except Exception as e:
        _last[0] = time.time()
        return None

def em_json(url, timeout=15):
    r = _em_req(url, timeout)
    if r is None: return None
    try: return json.loads(r.read().decode())
    except: return None

def em_datacenter(report_name, filter_str="", page_size=200, sort_cols="", sort_types="-1"):
    """东财数据中心通用查询"""
    params = (f"reportName={report_name}&columns=ALL"
              f"&filter={urllib.request.quote(filter_str)}"
              f"&pageNumber=1&pageSize={page_size}"
              f"&sortColumns={sort_cols}&sortTypes={sort_types}"
              f"&source=WEB&client=WEB")
    url = f"https://datacenter-web.eastmoney.com/api/data/v1/get?{params}"
    d = em_json(url)
    if d and d.get("result") and d["result"].get("data"):
        return d["result"]["data"]
    return []

print("=" * 76)
print(f"  盘后资金动向追踪 — {TRADE_DATE}")
print("=" * 76)

# ═══════════════════════════════════════════
# 一、全市场龙虎榜 — 机构席位 + 中信席位
# ═══════════════════════════════════════════
print("\n📊 一、龙虎榜 — 机构动向与头部券商席位")
print("-" * 60)

dragon = em_datacenter(
    "RPT_DAILYBILLBOARD_DETAILSNEW",
    filter_str=f"(TRADE_DATE>='{TRADE_DATE}')(TRADE_DATE<='{TRADE_DATE}')",
    page_size=500,
    sort_cols="BILLBOARD_NET_AMT", sort_types="-1"
)

print(f"  今日上榜股票: {len(dragon)} 只")

if dragon:
    # 按净买入排序取前15
    top_stocks = sorted(dragon, key=lambda r: r.get("BILLBOARD_NET_AMT") or 0, reverse=True)[:15]
    print(f"\n  {'代码':>8s} {'名称':8s} {'涨跌幅':>7s} {'净买入(万)':>10s} {'买入(万)':>10s} {'卖出(万)':>10s} {'原因'}")
    print(f"  {'-'*8} {'-'*8} {'-'*7} {'-'*10} {'-'*10} {'-'*10} {'-'*20}")
    for s in top_stocks:
        code = s.get("SECURITY_CODE","")
        name = s.get("SECURITY_NAME_ABBR","")[:8]
        chg = round(float(s.get("CHANGE_RATE") or 0),2)
        net = round((s.get("BILLBOARD_NET_AMT") or 0)/10000,1)
        buy = round((s.get("BILLBOARD_BUY_AMT") or 0)/10000,1)
        sell = round((s.get("BILLBOARD_SELL_AMT") or 0)/10000,1)
        reason = (s.get("EXPLANATION","") or "")[:20]
        print(f"  {code:>8s} {name:8s} {chg:+7.2f}% {net:+10.1f} {buy:+10.1f} {sell:+10.1f} {reason}")

# ═══════════════════════════════════════════
# 二、逐只上榜股票拉席位明细 — 找中信和机构
# ═══════════════════════════════════════════
print("\n📊 二、席位追踪 — 机构专用 + 中信系营业部")
print("-" * 60)

# 机构专用席位汇总
inst_total_buy = 0
inst_total_sell = 0
citic_seats = {}  # name -> {buy, sell, stocks}
other_major = {}  # 其他头部券商

for stock in dragon[:30]:  # 只拉前30只的买入席位明细
    code = stock.get("SECURITY_CODE","")
    name = stock.get("SECURITY_NAME_ABBR","")
    
    buy_seats = em_datacenter(
        "RPT_BILLBOARD_DAILYDETAILSBUY",
        filter_str=f"(TRADE_DATE='{TRADE_DATE}')(SECURITY_CODE=\"{code}\")",
        page_size=10, sort_cols="BUY", sort_types="-1"
    )
    
    for seat in buy_seats:
        dept_name = seat.get("OPERATEDEPT_NAME","")
        dept_code = str(seat.get("OPERATEDEPT_CODE",""))
        buy_amt = (seat.get("BUY") or 0)/10000
        sell_amt = (seat.get("SELL") or 0)/10000
        
        # 机构专用席位 (code="0")
        if dept_code == "0":
            inst_total_buy += buy_amt
            inst_total_sell += sell_amt
            continue
        
        # 中信系
        if "中信证券" in dept_name:
            if dept_name not in citic_seats:
                citic_seats[dept_name] = {"buy": 0, "sell": 0, "stocks": []}
            citic_seats[dept_name]["buy"] += buy_amt
            citic_seats[dept_name]["sell"] += sell_amt
            citic_seats[dept_name]["stocks"].append(f"{code} {name}")
        
        # 其他头部券商 (华泰/国泰君安/中金/广发)
        for kw in ["华泰证券", "国泰君安", "中金公司", "广发证券", "海通证券", "招商证券", "申万宏源"]:
            if kw in dept_name:
                if dept_name not in other_major:
                    other_major[dept_name] = {"buy": 0, "sell": 0}
                other_major[dept_name]["buy"] += buy_amt
                other_major[dept_name]["sell"] += sell_amt

print(f"\n  🔴 机构专用席位汇总:")
print(f"     买入: {inst_total_buy:.0f}万  卖出: {inst_total_sell:.0f}万  净买入: {inst_total_buy - inst_total_sell:+.0f}万")
if inst_total_buy > inst_total_sell:
    print(f"     → 机构整体净买入，偏多")
else:
    print(f"     → 机构整体净卖出，偏空")

if citic_seats:
    print(f"\n  🟡 中信证券系席位:")
    print(f"     {'席位名称':30s} {'买入(万)':>10s} {'卖出(万)':>10s} {'净(万)':>10s} {'涉及标的'}")
    for dept, info in sorted(citic_seats.items(), key=lambda x: -(x[1]["buy"] - x[1]["sell"])):
        net = info["buy"] - info["sell"]
        stocks_str = ", ".join(info["stocks"][:3])
        print(f"     {dept:30s} {info['buy']:+10.0f} {info['sell']:+10.0f} {net:+10.0f} {stocks_str}")

if other_major:
    print(f"\n  🟢 其他头部券商净买入汇总 (买入-卖出):")
    major_sorted = sorted(other_major.items(), key=lambda x: -(x[1]["buy"] - x[1]["sell"]))[:8]
    for dept, info in major_sorted:
        net = info["buy"] - info["sell"]
        bar = "█" * min(int(abs(net)/500), 20) if abs(net) > 100 else ""
        print(f"     {dept:30s}: 净{net:+8.0f}万 {bar}")

# ═══════════════════════════════════════════
# 三、ETF成交量异动 — 国家队痕迹
# ═══════════════════════════════════════════
print("\n📊 三、宽基ETF异动监测 — 国家队痕迹")
print("-" * 60)

# 国家队常用的ETF
# 正常日成交额(亿) — 2026年A股量级参考
NATIONAL_TEAM_ETFS = {
    "sh510300": ("沪深300ETF(华泰柏瑞)", 30),   # 代码, 正常日成交额(亿)
    "sh510050": ("上证50ETF", 20),
    "sh510500": ("中证500ETF", 15),
    "sh588000": ("科创50ETF(华夏)", 10),
    "sz159915": ("创业板ETF", 15),
    "sh512100": ("中证1000ETF", 8),
}

# 获取ETF今日数据
etf_codes_list = list(NATIONAL_TEAM_ETFS.keys())
etf_url = "https://qt.gtimg.cn/q=" + ",".join(etf_codes_list)
try:
    req = urllib.request.Request(etf_url, headers={"User-Agent": UA})
    r = urllib.request.urlopen(req, timeout=10)
    data = r.read().decode("gbk")
    
    print(f"  {'ETF名称':22s} {'现价':>8s} {'涨跌幅':>7s} {'成交额(亿)':>10s} {'状态'}")
    print(f"  {'-'*22} {'-'*8} {'-'*7} {'-'*10} {'-'*20}")
    
    for line in data.strip().split(";"):
        if '="' not in line: continue
        code_key = line.split("=")[0].split("_")[-1]
        vals = line.split('"')[1].split("~")
        if len(vals) < 40: continue
        
        info = NATIONAL_TEAM_ETFS.get(code_key)
        if not info: continue
        etf_name, normal_vol = info
        
        price = float(vals[3]) if vals[3] else 0
        pct = float(vals[32]) if vals[32] else 0
        amount_yi = float(vals[37]) / 10000 if vals[37] else 0  # 万→亿
        
        # 判断是否放量 (amount_yi 和 normal_vol 现在都是亿)
        ratio = amount_yi / normal_vol if normal_vol else 1
        if ratio > 2.0:
            status = f"🔥 巨量! (x{ratio:.1f})"
        elif ratio > 1.5:
            status = f"⚡ 放量 (x{ratio:.1f})"
        elif ratio > 1.2:
            status = f"📈 偏大 (x{ratio:.1f})"
        else:
            status = "正常"
        
        print(f"  {etf_name:22s} {price:>8.3f} {pct:+6.2f}% {amount_yi:>10.2f} {status}")
        
except Exception as e:
    print(f"  ETF数据获取失败: {e}")

# ═══════════════════════════════════════════
# 四、北向资金
# ═══════════════════════════════════════════
print("\n📊 四、北向/南向资金")
print("-" * 60)

# 北向日级
total_nb = 0  # 初始化默认值
nb = em_json("https://push2his.eastmoney.com/api/qt/kamt.kline/get?secid=90.ATTibHistory&fields1=f1,f3&fields2=f2,f4,f5&klt=101&fqt=1&lmt=5")
if nb and nb.get("data") and nb["data"].get("klines"):
    rows = nb["data"]["klines"]
    print("  北向资金(外资→A股)近5日:")
    for row in rows:
        p = row.split(",")
        net = float(p[1])/10000
        total_nb += net
        bar = "█" * min(int(abs(net)/5), 25) if abs(net) > 0 else ""
        print(f"    {p[0]}: {net:+8.1f}亿 {bar}")
    print(f"  5日累计: {total_nb:+.1f}亿  {'📈 外资流入' if total_nb > 0 else '📉 外资流出'}")
else:
    print("  北向资金数据暂不可用")

# 南向
sb = em_json("https://push2his.eastmoney.com/api/qt/kamt.kline/get?secid=90.ATTibHistory2&fields1=f1,f3&fields2=f2,f4,f5&klt=101&fqt=1&lmt=5")
if sb and sb.get("data") and sb["data"].get("klines"):
    rows_s = sb["data"]["klines"]
    total_sb = sum(float(r.split(",")[1])/10000 for r in rows_s)
    print(f"\n  南向资金(内地→港股)近5日累计: {total_sb:+.1f}亿 {'📈 南下抄底' if total_sb > 0 else '📉 资金回流'}")

# ═══════════════════════════════════════════
# 五、行业板块资金流向
# ═══════════════════════════════════════════
print("\n📊 五、行业资金流向 (主力净流入TOP/BOTTOM)")
print("-" * 60)

ind_data = em_json(
    "https://push2.eastmoney.com/api/qt/clist/get?"
    "pn=1&pz=100&po=1&np=1&fltt=2&invt=2&fid=f62&fs=m:90+t:2"
    "&fields=f2,f3,f4,f12,f14,f62,f66,f184"
)
if ind_data:
    items = ind_data.get("data",{}).get("diff",[])
    # 流入前8
    print("  主力净流入 TOP8:")
    inflows = [it for it in items if it.get("f62",0) > 0][:8]
    for it in inflows:
        name = it.get("f14","")
        pct = it.get("f3",0)
        main = it.get("f62",0)/10000
        print(f"    {name:16s} {pct:+6.2f}%  +{main:.1f}亿")
    
    # 流出前5
    print("\n  主力净流出 TOP5:")
    outflows = sorted(items, key=lambda x: x.get("f62",0))[:5]
    for it in outflows:
        name = it.get("f14","")
        pct = it.get("f3",0)
        main = it.get("f62",0)/10000
        if main < 0:
            print(f"    {name:16s} {pct:+6.2f}%  {main:.1f}亿")

# ═══════════════════════════════════════════
# 六、融资融券
# ═══════════════════════════════════════════
print("\n📊 六、融资融券余额趋势")
print("-" * 60)

rz = em_datacenter(
    "RPTA_WEB_OVERVIEW_MARGIN",
    page_size=5,
    sort_cols="TRADE_DATE", sort_types="-1"
)
if rz:
    print(f"  {'日期':12s} {'融资余额(亿)':>12s} {'融券余额(亿)':>12s} {'融资买入(亿)':>12s}")
    for row in rz[:5]:
        dt = (row.get("TRADE_DATE",""))[:10]
        rzb = row.get("FIN_BALANCE",0)/1e8
        rqb = row.get("MARGIN_BALANCE",0)/1e8
        buyb = row.get("FIN_BUY_AMT",0)/1e8
        print(f"  {dt:12s} {rzb:>12.0f} {rqb:>12.0f} {buyb:>12.0f}")
    if len(rz) >= 2:
        chg = (rz[0].get("FIN_BALANCE",0) - rz[1].get("FIN_BALANCE",0))/1e8
        direction = "加杠杆" if chg > 0 else "降杠杆"
        print(f"\n  融资余额日变动: {chg:+.0f}亿 ← {direction}")

# ═══════════════════════════════════════════
# 七、综合研判
# ═══════════════════════════════════════════
print("\n" + "=" * 76)
print("🔍 综合信号研判")
print("=" * 76)

signals = []

# 1. 机构态度
if inst_total_buy > inst_total_sell * 1.2:
    signals.append(("机构(龙虎榜)", "净买入", "🟢"))
elif inst_total_buy < inst_total_sell * 0.8:
    signals.append(("机构(龙虎榜)", "净卖出", "🔴"))
else:
    signals.append(("机构(龙虎榜)", "中性", "🟡"))

# 2. 中信态度
if citic_seats:
    citic_net = sum(v["buy"] - v["sell"] for v in citic_seats.values())
    if citic_net > 3000:
        signals.append(("中信系席位", f"净买入{citic_net:.0f}万", "🟢"))
    elif citic_net > 0:
        signals.append(("中信系席位", f"净买入{citic_net:.0f}万(温和)", "🟡"))
    else:
        signals.append(("中信系席位", f"净卖出{abs(citic_net):.0f}万", "🔴"))

# 3. 外资
if total_nb > 50:
    signals.append(("北向资金", f"5日累计{total_nb:+.0f}亿(强势流入)", "🟢"))
elif total_nb > 0:
    signals.append(("北向资金", f"5日累计{total_nb:+.0f}亿(温和流入)", "🟡"))
else:
    signals.append(("北向资金", f"5日累计{total_nb:+.0f}亿(流出)", "🔴"))

# 4. 杠杆
if rz and len(rz) >= 2:
    chg_rz = (rz[0].get("FIN_BALANCE",0) - rz[1].get("FIN_BALANCE",0))/1e8
    if chg_rz > 100:
        signals.append(("融资余额", f"+{chg_rz:.0f}亿(杠杆加速)", "🟡"))
    elif chg_rz > 0:
        signals.append(("融资余额", f"+{chg_rz:.0f}亿(温和)", "🟢"))
    else:
        signals.append(("融资余额", f"{chg_rz:.0f}亿(降杠杆)", "🔴"))

# 5. ETF
# (simplified - just count how many are 放量)
# Can't evaluate without the variable in scope, skip for now

print(f"\n  {'维度':20s} {'信号':40s} {'方向'}")
print(f"  {'-'*20} {'-'*40} {'-'*6}")
for dim, sig, direction in signals:
    print(f"  {dim:20s} {sig:40s} {direction}")

bullish = sum(1 for _,_,d in signals if d == "🟢")
bearish = sum(1 for _,_,d in signals if d == "🔴")
neutral = sum(1 for _,_,d in signals if d == "🟡")

print(f"\n  ─────────────────────────────────────────────")
print(f"  多头信号: {bullish}  空头信号: {bearish}  中性: {neutral}")

if bullish >= 3 and bearish == 0:
    print(f"  📈 综合定调: 偏多 — 多维度共振向上")
elif bullish > bearish:
    print(f"  📈 综合定调: 谨慎偏多 — 多数维度向好，但有分歧")
elif bearish > bullish:
    print(f"  📉 综合定调: 谨慎偏空 — 需警惕回调风险")
elif bearish >= 3:
    print(f"  📉 综合定调: 偏空 — 多维度共振向下")
else:
    print(f"  ↔️  综合定调: 中性 — 方向不明，等待信号")

print(f"\n  ⚠️  数据说明:")
print(f"  · 龙虎榜仅覆盖当日异动个股，不代表全市场机构行为")
print(f"  · 机构专用席位 = 基金/保险/资管等专业机构 (非游资)")
print(f"  · 国家队主要通过ETF申购而非个股龙虎榜操作")
print(f"  · ETF放量需结合连续多日数据判断，单日可能存在干扰")
print(f"  · 本工具仅提供客观资金数据，不构成投资建议")
