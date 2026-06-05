"""
组合相关性矩阵分析
7只ETF: 588080, 513130, 159601, 159516, 510320, 159530, 520980
"""
import sys, json, urllib.request
from datetime import datetime
from io import StringIO
import pandas as pd
import numpy as np

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"

ETF_INFO = {
    "588080": {"name": "科创50ETF",        "market": "sh", "cat": "A股科技(科创板)",  "benchmark": "上证科创板50"},
    "513130": {"name": "恒生科技ETF",      "market": "sh", "cat": "港股科技",        "benchmark": "恒生科技指数"},
    "159601": {"name": "A50ETF",           "market": "sz", "cat": "A股大盘价值",      "benchmark": "MSCI中国A50"},
    "159516": {"name": "半导体设备ETF",    "market": "sz", "cat": "A股半导体",        "benchmark": "中证半导体材料设备"},
    "510320": {"name": "沪深300ETF",       "market": "sh", "cat": "A股大盘宽基",      "benchmark": "沪深300"},
    "159530": {"name": "机器人ETF",        "market": "sz", "cat": "A股主题(机器人)",  "benchmark": "国证机器人产业"},
    "520980": {"name": "港股通科技ETF",    "market": "sh", "cat": "港股科技",        "benchmark": "恒生港股通中国科技"},
}

CODES = list(ETF_INFO.keys())

print("=" * 72)
print("  组合相关性矩阵分析 — 7只ETF")
print("=" * 72)

# ────────────────────────────────────────
# 1. 产品概览
# ────────────────────────────────────────
print("\n📋 组合成分")
print(f"  {'代码':8s} {'名称':16s} {'类别':20s} {'跟踪指数'}")
print(f"  {'-'*8} {'-'*16} {'-'*20} {'-'*20}")
for c in CODES:
    info = ETF_INFO[c]
    print(f"  {c:8s} {info['name']:16s} {info['cat']:20s} {info['benchmark']}")

# ────────────────────────────────────────
# 2. 获取所有ETF历史数据
# ────────────────────────────────────────
print("\n📊 获取历史日线数据 (腾讯财经, 最长500日)...")
dfs = {}
for code in CODES:
    market = ETF_INFO[code]["market"]
    tk_code = f"{market}{code}"
    url = f"https://ifzq.gtimg.cn/appstock/app/fqkline/get?param={tk_code},day,,,500,qfq"
    try:
        req = urllib.request.Request(url, headers={"User-Agent": UA})
        r = urllib.request.urlopen(req, timeout=15)
        data = json.loads(r.read().decode())
        klines = data["data"][tk_code].get("day") or data["data"][tk_code].get("qfqday")
        if not klines:
            print(f"  {code} {ETF_INFO[code]['name']}: 无数据")
            continue
        records = [{"date": k[0], "close": float(k[2])} for k in klines]
        df = pd.DataFrame(records)
        df["date"] = pd.to_datetime(df["date"])
        df.set_index("date", inplace=True)
        df.sort_index(inplace=True)
        df.rename(columns={"close": code}, inplace=True)
        dfs[code] = df
        print(f"  {code} {ETF_INFO[code]['name']:16s}: {len(df):4d} 条  {df.index[0].date()} ~ {df.index[-1].date()}  最新 {df[code].iloc[-1]:.3f}")
    except Exception as e:
        print(f"  {code} {ETF_INFO[code]['name']}: 获取失败 - {e}")

if len(dfs) < 3:
    print("\n❌ 数据不足，退出")
    sys.exit(1)

# ────────────────────────────────────────
# 3. 对齐价格
# ────────────────────────────────────────
print("\n🔗 对齐日期...")
price_df = None
for code, df in dfs.items():
    s = df[code]
    if price_df is None:
        price_df = s.to_frame()
    else:
        price_df = price_df.join(s, how="inner")

price_df.dropna(inplace=True)
print(f"  全对齐后: {len(price_df)} 个共同交易日 ({price_df.index[0].date()} ~ {price_df.index[-1].date()})")

# ────────────────────────────────────────
# 4. 日收益率
# ────────────────────────────────────────
ret_df = price_df.pct_change().dropna()
print(f"  有效收益率: {len(ret_df)} 天")

# ────────────────────────────────────────
# 5. 相关性矩阵 (日收益率)
# ────────────────────────────────────────
corr_matrix = ret_df.corr()
print("\n" + "=" * 72)
print("📈 日收益率 Pearson 相关系数矩阵")
print("=" * 72)

# 构建表格
codes_in = corr_matrix.columns.tolist()
# 表头
header = f"  {'':14s}" + "".join(f"{c:>8s}" for c in codes_in)
print(header)
print(f"  {'-'*14}{'-'*8*len(codes_in)}")
for c1 in codes_in:
    vals = "".join(f"{corr_matrix.loc[c1, c2]:+8.4f}" for c2 in codes_in)
    label = f"{c1}({ETF_INFO[c1]['name'][:4]})"
    print(f"  {label:14s}{vals}")

# ────────────────────────────────────────
# 6. 均值相关性（每只ETF与其他ETF的平均相关）
# ────────────────────────────────────────
print("\n📊 各ETF与其他ETF的平均相关性")
for c in codes_in:
    others = [x for x in codes_in if x != c]
    avg_corr = corr_matrix.loc[c, others].mean()
    max_c = corr_matrix.loc[c, others].max()
    max_code = corr_matrix.loc[c, others].idxmax()
    min_c = corr_matrix.loc[c, others].min()
    min_code = corr_matrix.loc[c, others].idxmin()
    print(f"  {c} {ETF_INFO[c]['name']:16s}: 均值={avg_corr:+.3f}  "
          f"最高→{max_code}({ETF_INFO[max_code]['name']:8s})={max_c:+.3f}  "
          f"最低→{min_code}({ETF_INFO[min_code]['name']:8s})={min_c:+.3f}")

# ────────────────────────────────────────
# 7. 类别内相关性 vs 类别间相关性
# ────────────────────────────────────────
print("\n📊 类别内 vs 类别间相关性对比")
cats = {}
for c in codes_in:
    cat = ETF_INFO[c]["cat"]
    cats.setdefault(cat, []).append(c)

# 类别内
for cat, members in cats.items():
    if len(members) >= 2:
        intra_vals = []
        for i in range(len(members)):
            for j in range(i+1, len(members)):
                intra_vals.append(corr_matrix.loc[members[i], members[j]])
        print(f"  类别内 «{cat}» ({','.join(members)}): 平均相关={np.mean(intra_vals):+.4f} (n={len(intra_vals)})")

# 类别间 — 只对多成员类别
print(f"  类别间:")
for cat1, members1 in cats.items():
    for cat2, members2 in cats.items():
        if cat1 >= cat2:
            continue
        inter_vals = []
        for c1 in members1:
            for c2 in members2:
                inter_vals.append(corr_matrix.loc[c1, c2])
        if inter_vals:
            print(f"    {cat1} ↔ {cat2}: 平均相关={np.mean(inter_vals):+.4f} (n={len(inter_vals)})")

# ────────────────────────────────────────
# 8. 波动率与风险指标
# ────────────────────────────────────────
print("\n" + "=" * 72)
print("📉 风险指标 (年化)")
print("=" * 72)
print(f"  {'代码':8s} {'名称':14s} {'年化波动':>8s} {'年化收益':>8s} {'Sharpe':>8s} {'最大回撤':>8s} {'累计收益':>8s}")
print(f"  {'-'*8} {'-'*14} {'-'*8} {'-'*8} {'-'*8} {'-'*8} {'-'*8}")
for c in codes_in:
    vol = ret_df[c].std() * np.sqrt(252) * 100
    ann_ret = ret_df[c].mean() * 252 * 100
    sharpe = ann_ret / vol if vol > 0 else 0
    cum_ret = (1 + ret_df[c]).prod() - 1
    cum_max = price_df[c].cummax()
    drawdown = (price_df[c] - cum_max) / cum_max
    max_dd = drawdown.min() * 100
    print(f"  {c:8s} {ETF_INFO[c]['name']:14s} {vol:8.1f}% {ann_ret:+8.1f}% {sharpe:+8.3f} {max_dd:+8.1f}% {cum_ret:+8.1f}%")

# ────────────────────────────────────────
# 9. 价格走势归一化
# ────────────────────────────────────────
print("\n📈 累计收益归一化 (起点=100)")
norm = price_df / price_df.iloc[0] * 100
for c in codes_in:
    print(f"  {c} {ETF_INFO[c]['name']:14s}: 最终={norm[c].iloc[-1]:7.1f}  最高={norm[c].max():7.1f}  最低={norm[c].min():7.1f}")

# ────────────────────────────────────────
# 10. 组合诊断
# ────────────────────────────────────────
print("\n" + "=" * 72)
print("🔍 组合诊断与建议")
print("=" * 72)

# 找出高相关对 (r > 0.8)
high_corr_pairs = []
for i in range(len(codes_in)):
    for j in range(i+1, len(codes_in)):
        r = corr_matrix.iloc[i, j]
        if r > 0.75:
            high_corr_pairs.append((codes_in[i], codes_in[j], r))

if high_corr_pairs:
    high_corr_pairs.sort(key=lambda x: -x[2])
    print(f"\n  ⚠️ 高度重叠组合 (r>0.75), 可考虑合并:")
    for c1, c2, r in high_corr_pairs:
        print(f"    {c1}({ETF_INFO[c1]['name']}) ↔ {c2}({ETF_INFO[c2]['name']}): r={r:+.3f}")

# 平均相关系数
avg_all_corr = 0
count = 0
for i in range(len(codes_in)):
    for j in range(i+1, len(codes_in)):
        avg_all_corr += corr_matrix.iloc[i, j]
        count += 1
avg_all_corr /= count
print(f"\n  📌 组合平均两两相关: {avg_all_corr:+.3f}")
if avg_all_corr > 0.6:
    print(f"     ⚠️ 偏高 — 分散化效果有限，大部分ETF同涨同跌")
elif avg_all_corr > 0.4:
    print(f"     ⚡ 中等 — 有一定分散化，但多数时候方向一致")
else:
    print(f"     ✅ 较低 — 较好的分散化效果")

# 覆盖情况
cats_covered = set(ETF_INFO[c]["cat"] for c in codes_in)
print(f"\n  📌 策略类别覆盖: {len(cats_covered)} 类")
for cat in sorted(cats_covered):
    members = [c for c in codes_in if ETF_INFO[c]["cat"] == cat]
    print(f"    • {cat}: {', '.join(members)}")

# 重复覆盖
dups = {cat: members for cat, members in cats.items() if len(members) > 1}
if dups:
    print(f"\n  ⚠️ 重复覆盖的类别:")
    for cat, members in dups.items():
        print(f"    • {cat}: {len(members)}只ETF ({', '.join(members)})")

# ────────────────────────────────────────
# 11. 简单等权组合 vs 单一最大持仓对比
# ────────────────────────────────────────
print("\n📊 等权组合 vs 单ETF")
ew_ret = ret_df.mean(axis=1)
ew_vol = ew_ret.std() * np.sqrt(252) * 100
ew_ann = ew_ret.mean() * 252 * 100
ew_sharpe = ew_ann / ew_vol
ew_cum = (1 + ew_ret).prod() - 1
ew_cum_max = (1 + ew_ret).cumprod().cummax()
ew_dd = ((1 + ew_ret).cumprod() - ew_cum_max) / ew_cum_max
ew_maxdd = ew_dd.min() * 100
print(f"  等权组合: 年化收益={ew_ann:+.1f}%  波动={ew_vol:.1f}%  Sharpe={ew_sharpe:+.3f}  最大回撤={ew_maxdd:+.1f}%  累计={ew_cum*100:+.1f}%")
# best single
best = max(codes_in, key=lambda c: ret_df[c].mean() * 252 / (ret_df[c].std() * np.sqrt(252)))
print(f"  最佳单ETF Sharpe: {best} ({ETF_INFO[best]['name']})")

print()
