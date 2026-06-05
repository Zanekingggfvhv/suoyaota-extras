"""
组合全面分析 — 13只标的 (ETF+个股)
含成本、盈亏、相关性矩阵、行业集中度、风险诊断
"""
import sys, json, urllib.request
from datetime import datetime
from io import StringIO
import pandas as pd
import numpy as np

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"

# ── 组合完整定义 ──
HOLDINGS = [
    {"code":"588080", "name":"科创50ETF",       "cost":1.791, "w":8.3, "entry":"2024-01-18", "logic":"核心资产",     "cat":"A股科技(科创板)"},
    {"code":"159601", "name":"A50ETF",          "cost":1.641, "w":8.3, "entry":"2024-01-18", "logic":"核心资产",     "cat":"A股大盘价值"},
    {"code":"300750", "name":"宁德时代",         "cost":155.0, "w":8.3, "entry":"2024-01-19", "logic":"扩张周期",     "cat":"新能源电池"},
    {"code":"002594", "name":"比亚迪",           "cost":63.47, "w":8.3, "entry":"2024-03-05", "logic":"政策受益",     "cat":"新能源汽车"},
    {"code":"512480", "name":"半导体ETF",        "cost":0.664, "w":8.3, "entry":"2024-04-24", "logic":"政策受益",     "cat":"A股半导体"},
    {"code":"688981", "name":"中芯国际",         "cost":83.65, "w":8.3, "entry":"2025-06-05", "logic":"政策受益",     "cat":"半导体制造"},
    {"code":"688256", "name":"寒武纪",           "cost":400.18,"w":8.3, "entry":"2025-06-16", "logic":"政策受益",     "cat":"AI芯片"},
    {"code":"002352", "name":"顺丰控股",         "cost":48.91, "w":8.3, "entry":"2025-06-27", "logic":"经济感受拐点",  "cat":"物流"},
    {"code":"601127", "name":"赛力斯",           "cost":91.28, "w":8.3, "entry":"2026-04-02", "logic":"中产人群规模",  "cat":"新能源汽车"},
    {"code":"159516", "name":"半导体设备ETF",    "cost":0.894, "w":8.3, "entry":"2026-04-10", "logic":"大基金调仓",   "cat":"A股半导体设备"},
    {"code":"516670", "name":"畜牧养殖ETF",      "cost":0.700, "w":8.3, "entry":"2026-04-14", "logic":"猪周期",       "cat":"畜牧业"},
    {"code":"688041", "name":"海光信息",         "cost":277.43,"w":8.3, "entry":"2026-04-29", "logic":"国产替代",     "cat":"国产CPU"},
    {"code":"159530", "name":"机器人ETF",        "cost":1.640, "w":8.3, "entry":"2026-05-27", "logic":"政策受益",     "cat":"机器人产业"},
]

# ── 市场前缀 ──
def tk(code):
    if code.startswith(("6","9")): return f"sh{code}"
    if code.startswith("8"): return f"bj{code}" if code.startswith("8") and len(code)==6 and code[1] in "34" else f"sh{code}" if code.startswith("688") else f"bj{code}"
    return f"sz{code}"

# ── 获取日线 ──
def get_kline(code, maxdays=500):
    t = tk(code)
    url = f"https://ifzq.gtimg.cn/appstock/app/fqkline/get?param={t},day,,,{maxdays},qfq"
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    r = urllib.request.urlopen(req, timeout=15)
    data = json.loads(r.read().decode())
    klines = data["data"][t].get("day") or data["data"][t].get("qfqday")
    if not klines: return None
    records = [{"date": k[0], "close": float(k[2])} for k in klines]
    df = pd.DataFrame(records)
    df["date"] = pd.to_datetime(df["date"])
    df.set_index("date", inplace=True)
    df.sort_index(inplace=True)
    df.rename(columns={"close": code}, inplace=True)
    return df

# ── 获取实时价 ──
def get_live_price(code):
    t = tk(code)
    url = f"https://qt.gtimg.cn/q={t}"
    try:
        req = urllib.request.Request(url, headers={"User-Agent": UA})
        r = urllib.request.urlopen(req, timeout=10)
        line = r.read().decode("gbk")
        if '="' not in line: return None
        vals = line.split('"')[1].split("~")
        if len(vals) <= 3 or not vals[3]: return None
        return float(vals[3])
    except:
        return None

print("=" * 80)
print("  投资组合全面诊断 — 13只标的")
print("=" * 80)

# ────────────────────────────────────────
# 1. 持仓概览 + 实时盈亏
# ────────────────────────────────────────
print("\n📋 持仓明细 (成本 vs 现价)")
print(f"  {'代码':>8s} {'名称':10s} {'成本':>8s} {'现价':>8s} {'盈亏%':>8s} {'权重':>5s} {'入场':>10s} {'逻辑'}")
print(f"  {'-'*8} {'-'*10} {'-'*8} {'-'*8} {'-'*8} {'-'*5} {'-'*10} {'-'*20}")

total_pnl = 0
for h in HOLDINGS:
    code = h["code"]
    price = get_live_price(code)
    if price:
        pnl = (price / h["cost"] - 1) * 100
        total_pnl += pnl * (h["w"] / 100)
    else:
        pnl = None
    ps = f"{price:.2f}" if price else "N/A"
    ps_pnl = f"{pnl:+.1f}%" if pnl is not None else "N/A"
    print(f"  {code:>8s} {h['name']:10s} {h['cost']:>8.2f} {ps:>8s} {ps_pnl:>8s} {h['w']:>4.1f}% {h['entry']:>10s} {h['logic']}")

print(f"\n  组合加权盈亏: {total_pnl:+.1f}%")

# ────────────────────────────────────────
# 2. 获取所有日线数据
# ────────────────────────────────────────
print("\n📊 获取历史日线数据...")
dfs = {}
for h in HOLDINGS:
    code = h["code"]
    try:
        df = get_kline(code)
        if df is not None:
            dfs[code] = df
            p = df[code].iloc[-1]
            print(f"  {code} {h['name']:10s}: {len(df):4d}条 {df.index[0].date()}~{df.index[-1].date()} 最新¥{p:.2f}")
        else:
            print(f"  {code} {h['name']:10s}: 无数据")
    except Exception as e:
        print(f"  {code} {h['name']:10s}: 失败 {e}")

if len(dfs) < 3:
    print("❌ 数据不足")
    sys.exit(1)

# ────────────────────────────────────────
# 3. 全对齐价格矩阵（取最大共同窗口）
# ────────────────────────────────────────
print("\n🔗 构建价格矩阵 (最大共同窗口)...")
price_df = None
for code, df in dfs.items():
    s = df[code]
    if price_df is None:
        price_df = s.to_frame()
    else:
        price_df = price_df.join(s, how="inner")
price_df.dropna(inplace=True)

codes_in = price_df.columns.tolist()
print(f"  全对齐: {len(price_df)} 天 ({price_df.index[0].date()} ~ {price_df.index[-1].date()})")
print(f"  有效标的: {len(codes_in)} 只")

# ────────────────────────────────────────
# 4. 日收益率 + 相关性矩阵
# ────────────────────────────────────────
ret_df = price_df.pct_change().dropna()
corr = ret_df.corr()

print("\n" + "=" * 80)
print("📈 日收益率 Pearson 相关系数矩阵")
print("=" * 80)

# Compact header
cn = codes_in
short_names = {}
for h in HOLDINGS:
    if h["code"] in cn:
        short_names[h["code"]] = h["name"][:4]

# Header row
print(f"  {'':>7s}", end="")
for c in cn:
    print(f"{c:>7s}", end="")
print()
print(f"  {'':>7s}", end="")
for c in cn:
    print(f"{'--':>7s}", end="")
print()

for c1 in cn:
    label = f"{c1[:6]}"
    print(f"  {label:>7s}", end="")
    for c2 in cn:
        v = corr.loc[c1, c2]
        print(f"{v:+7.3f}", end="")
    print()

# ────────────────────────────────────────
# 5. 高相关对
# ────────────────────────────────────────
print("\n🔴 高相关对 (r>0.75) — 分散化冗余")
pairs = []
for i, c1 in enumerate(cn):
    for j, c2 in enumerate(cn):
        if i < j and corr.loc[c1, c2] > 0.75:
            pairs.append((c1, c2, corr.loc[c1, c2]))
pairs.sort(key=lambda x: -x[2])
if pairs:
    for c1, c2, r in pairs:
        n1 = next(h["name"] for h in HOLDINGS if h["code"]==c1)
        n2 = next(h["name"] for h in HOLDINGS if h["code"]==c2)
        print(f"  {c1}({n1}) ↔ {c2}({n2}): r={r:+.3f}")
else:
    print("  (无)")

# ────────────────────────────────────────
# 6. 每个标的的平均相关性
# ────────────────────────────────────────
print("\n📊 各标的与其他标的的平均相关性")
for c in cn:
    others = [x for x in cn if x != c]
    avg = corr.loc[c, others].mean()
    cat = next(h["cat"] for h in HOLDINGS if h["code"]==c)
    print(f"  {c} {short_names[c]:6s} [{cat:14s}]: avg_r={avg:+.3f}")

avg_all = np.mean([corr.loc[c1, c2] for i, c1 in enumerate(cn) for j, c2 in enumerate(cn) if i < j])
print(f"\n  组合平均两两相关: {avg_all:+.3f}")

# ────────────────────────────────────────
# 7. 行业集中度分析
# ────────────────────────────────────────
print("\n" + "=" * 80)
print("🏭 行业集中度")
print("=" * 80)

cat_weights = {}
cat_members = {}
for h in HOLDINGS:
    if h["code"] in cn:
        cat = h["cat"]
        cat_weights[cat] = cat_weights.get(cat, 0) + h["w"]
        cat_members.setdefault(cat, []).append(h["code"])

# Sort by weight
sorted_cats = sorted(cat_weights.items(), key=lambda x: -x[1])
for cat, w in sorted_cats:
    members = cat_members[cat]
    bar = "█" * int(w / 2)
    print(f"  {cat:20s}: {w:5.1f}% {bar} ({len(members)}只: {', '.join(m for m in members)})")

# 半导体/科技 总暴露
tech_cats = ["A股科技(科创板)", "A股半导体", "半导体制造", "AI芯片", "A股半导体设备", "国产CPU"]
tech_w = sum(cat_weights.get(c, 0) for c in tech_cats)
print(f"\n  ⚡ 半导体/科技总暴露: {tech_w:.1f}%")
ev_cats = ["新能源电池", "新能源汽车"]
ev_w = sum(cat_weights.get(c, 0) for c in ev_cats)
print(f"  ⚡ 新能源车总暴露:    {ev_w:.1f}%")

# 类别内相关性
print(f"\n📊 主要类别内部相关性:")
for cat in set(h["cat"] for h in HOLDINGS if h["code"] in cn):
    members = cat_members.get(cat, [])
    if len(members) >= 2:
        intra = [corr.loc[c1, c2] for i, c1 in enumerate(members) for j, c2 in enumerate(members) if i < j]
        print(f"  {cat}: 平均相关={np.mean(intra):+.3f} ({len(members)}只)")

# ────────────────────────────────────────
# 8. 风险收益指标
# ────────────────────────────────────────
print("\n" + "=" * 80)
print("📉 风险/收益指标 (年化, 基于共同窗口)")
print("=" * 80)
print(f"  {'代码':>8s} {'名称':10s} {'年化波动':>8s} {'年化收益':>8s} {'Sharpe':>7s} {'最大回撤':>8s} {'累计':>8s} {'vs成本':>8s}")
print(f"  {'-'*8} {'-'*10} {'-'*8} {'-'*8} {'-'*7} {'-'*8} {'-'*8} {'-'*8}")

for c in cn:
    vol = ret_df[c].std() * np.sqrt(252) * 100
    ann = ret_df[c].mean() * 252 * 100
    sharpe = ann / vol if vol > 0 else 0
    cum = (1 + ret_df[c]).prod() - 1
    cmax = price_df[c].cummax()
    dd = (price_df[c] - cmax) / cmax
    maxdd = dd.min() * 100
    # vs cost
    cost = next(h["cost"] for h in HOLDINGS if h["code"]==c)
    live = price_df[c].iloc[-1]
    vs_cost = (live / cost - 1) * 100
    print(f"  {c:>8s} {short_names[c]:10s} {vol:8.1f}% {ann:+8.1f}% {sharpe:+7.3f} {maxdd:+8.1f}% {cum:+8.1f}% {vs_cost:+8.1f}%")

# ────────────────────────────────────────
# 9. 简单等权组合
# ────────────────────────────────────────
ew = ret_df.mean(axis=1)
ew_vol = ew.std() * np.sqrt(252) * 100
ew_ann = ew.mean() * 252 * 100
ew_sharpe = ew_ann / ew_vol
ew_cum = (1 + ew).prod() - 1
ew_cmax = (1 + ew).cumprod().cummax()
ew_dd = ((1 + ew).cumprod() - ew_cmax) / ew_cmax
ew_maxdd = ew_dd.min() * 100

print(f"\n  等权组合: 年化={ew_ann:+.1f}%  波动={ew_vol:.1f}%  Sharpe={ew_sharpe:+.3f}  最大回撤={ew_maxdd:.1f}%  累计={ew_cum*100:+.1f}%")

# ────────────────────────────────────────
# 10. 诊断总结
# ────────────────────────────────────────
print("\n" + "=" * 80)
print("🔍 诊断总结")
print("=" * 80)

# 集中度风险
print(f"\n  1. 行业集中度:")
if tech_w > 40:
    print(f"     🔴 半导体/科技类合计 {tech_w:.0f}% — 高度集中，若科技板块回调则组合重伤")
else:
    print(f"     🟡 半导体/科技类合计 {tech_w:.0f}%")

# 相关性
if avg_all > 0.55:
    print(f"     🔴 平均相关 {avg_all:.3f} 偏高 — 多数标的同涨同跌，真实分散化不足")
elif avg_all > 0.35:
    print(f"     🟡 平均相关 {avg_all:.3f} 中等")

# 真正提供分散化的标的
low_corr_stars = []
for c in cn:
    others_avg = corr.loc[c, [x for x in cn if x != c]].mean()
    if others_avg < 0.4:
        low_corr_stars.append((c, short_names[c], others_avg))

if low_corr_stars:
    print(f"\n  2. 低相关标的 (真正的分散化来源):")
    for c, n, r in low_corr_stars:
        print(f"     ✅ {c} {n}: avg_r={r:+.3f}")

# 重叠建议
print(f"\n  3. 潜在合并/精简:")
if pairs:
    # Group overlapping pairs
    overlap_groups = {}
    for c1, c2, r in pairs:
        found = False
        for g in overlap_groups:
            if c1 in overlap_groups[g] or c2 in overlap_groups[g]:
                overlap_groups[g].add(c1)
                overlap_groups[g].add(c2)
                found = True
                break
        if not found:
            overlap_groups[f"group_{len(overlap_groups)}"] = {c1, c2}
    for g, members in overlap_groups.items():
        names = [f"{m}({short_names[m]})" for m in members]
        print(f"     • 重叠群: {', '.join(names)}")

# 猪周期 516670 是唯一的逆周期标的
print(f"\n  4. 防御性:")
defensive = [c for c in cn if next(h["cat"] for h in HOLDINGS if h["code"]==c) in ["畜牧业", "物流"]]
print(f"     防御/逆周期标的: {len(defensive)} 只 ({', '.join(f'{c}({short_names[c]})' for c in defensive)})")
print(f"     防御权重合计: {sum(next(h['w'] for h in HOLDINGS if h['code']==c) for c in defensive):.1f}%")

# 入场时间分散度
print(f"\n  5. 入场时间分布:")
entry_dates = [(h["entry"], h["code"], h["name"]) for h in HOLDINGS if h["code"] in cn]
entry_dates.sort()
for entry, code, name in entry_dates:
    logic = next(h["logic"] for h in HOLDINGS if h["code"]==code)
    print(f"     {entry}  {code} {name} [{logic}]")

print()
