# -*- coding: utf-8 -*-
"""
配送运营数据分析（SQL + 可视化看板）
数据集：LaDe-D（菜鸟网络公开的真实末端配送数据集，KDD 2024，Apache-2.0）
       本分析使用其中吉林市（Jilin）配送子集 delivery_jl.parquet，共 31,415 单
       数据来源：https://huggingface.co/datasets/Cainiao-AI/LaDe-D
       论文：LaDe: The First Comprehensive Last-mile Delivery Dataset from Industry
流程：数据清洗(Python) -> 特征工程 -> 写入 SQLite -> 全部聚合分析由 SQL 完成 -> 可视化看板
运行：python3 gen_and_analyze.py
"""
import os
import numpy as np
import pandas as pd
import sqlite3

OUT = os.path.dirname(os.path.abspath(__file__))
CHARTS = os.path.join(OUT, "charts")
os.makedirs(CHARTS, exist_ok=True)

# ---------- 1. 读取与清洗 ----------
df = pd.read_parquet(os.path.join(OUT, "data", "delivery_jl.parquet"))

df["accept_dt"] = pd.to_datetime(df["accept_time"], format="%m-%d %H:%M:%S")
df["delivery_dt"] = pd.to_datetime(df["delivery_time"], format="%m-%d %H:%M:%S")
df["duration_min"] = (df["delivery_dt"] - df["accept_dt"]).dt.total_seconds() / 60
df["hour"] = df["accept_dt"].dt.hour
df["date"] = df["accept_dt"].dt.strftime("%m-%d")

def haversine(lon1, lat1, lon2, lat2):
    R = 6371.0
    p1, p2 = np.radians(lat1), np.radians(lat2)
    dp, dl = np.radians(lat2 - lat1), np.radians(lon2 - lon1)
    a = np.sin(dp / 2) ** 2 + np.cos(p1) * np.cos(p2) * np.sin(dl / 2) ** 2
    return 2 * R * np.arcsin(np.sqrt(a))

df["distance_km"] = haversine(df["accept_gps_lng"], df["accept_gps_lat"], df["lng"], df["lat"])

n_raw = len(df)
# 清洗规则（写入报告，可复现）：
# 1) 时长 <=0 或 >24h 的记录剔除（8 条，GPS/录入异常）
# 2) 直线距离 >20km 视为 GPS 漂移，距离置空（不把整单剔除，仅不参与距离类分析）
df = df[(df["duration_min"] > 0) & (df["duration_min"] <= 1440)].copy()
df.loc[df["distance_km"] > 20, "distance_km"] = np.nan
# 3) 服务基准：>8 小时记为"履约异常单"（分析用业务基准，非平台承诺时效）
df["over_8h"] = (df["duration_min"] > 480).astype(int)
df["speed_kmh"] = df["distance_km"] / (df["duration_min"] / 60)
df["region_name"] = df["region_id"].map(
    {31: "区域一(31)", 53: "区域二(53)", 129: "区域三(129)", 165: "区域四(165)"})
df["aoi_type_name"] = df["aoi_type"].map(
    lambda t: f"AOI类型{t}")  # aoi_type 为地物类型编码，报告中按编码呈现

cols = ["order_id", "date", "hour", "region_id", "region_name",
        "aoi_type", "courier_id", "distance_km", "duration_min",
        "speed_kmh", "over_8h"]
orders = df[cols].reset_index(drop=True)

print(f"原始 {n_raw} 单 -> 清洗后 {len(orders)} 单；骑手 {orders['courier_id'].nunique()} 人；"
      f"日期 {orders['date'].nunique()} 天")

# ---------- 2. 写入 SQLite ----------
db = os.path.join(OUT, "delivery.db")
if os.path.exists(db):
    os.remove(db)
con = sqlite3.connect(db)
orders.to_sql("orders", con, index=False)

# ---------- 3. SQL 分析 ----------
QUERIES = {
"整体核心指标": """
SELECT COUNT(*) AS 总单量,
       ROUND(AVG(duration_min),1) AS 平均时长_min,
       ROUND(AVG(CASE WHEN duration_min<=60 THEN 1 ELSE 0 END),4) AS 一小时内完成占比,
       ROUND(AVG(over_8h),4) AS 履约异常率_超8h,
       ROUND(AVG(distance_km),2) AS 平均直线距离_km,
       ROUND(AVG(speed_kmh),2) AS 平均配送速度_kmh,
       ROUND(AVG(CASE WHEN duration_min<=480 THEN duration_min END),1) AS 正常单平均时长_min
FROM orders;""",
"分日期趋势": """
SELECT date, COUNT(*) AS 单量,
       ROUND(AVG(duration_min),1) AS 平均时长_min,
       ROUND(AVG(over_8h),4) AS 履约异常率
FROM orders GROUP BY date ORDER BY date;""",
"分时段单量与时长": """
SELECT hour AS 时段, COUNT(*) AS 单量,
       ROUND(AVG(duration_min),1) AS 平均时长_min,
       ROUND(AVG(over_8h),4) AS 履约异常率,
       ROUND(AVG(distance_km),2) AS 平均距离_km
FROM orders GROUP BY hour ORDER BY hour;""",
"分区域指标": """
SELECT region_name, COUNT(*) AS 单量,
       ROUND(AVG(duration_min),1) AS 平均时长_min,
       ROUND(AVG(over_8h),4) AS 履约异常率,
       ROUND(AVG(distance_km),2) AS 平均距离_km,
       ROUND(AVG(speed_kmh),2) AS 平均速度_kmh
FROM orders GROUP BY region_id ORDER BY 单量 DESC;""",
"AOI类型指标": """
SELECT aoi_type, COUNT(*) AS 单量,
       ROUND(AVG(duration_min),1) AS 平均时长_min,
       ROUND(AVG(over_8h),4) AS 履约异常率
FROM orders GROUP BY aoi_type HAVING 单量>200 ORDER BY 单量 DESC;""",
"骑手效率TOP10": """
SELECT courier_id, COUNT(*) AS 单量,
       ROUND(AVG(duration_min),1) AS 平均时长_min,
       ROUND(AVG(distance_km),2) AS 平均距离_km,
       ROUND(AVG(speed_kmh),2) AS 平均速度_kmh,
       ROUND(AVG(over_8h),4) AS 履约异常率
FROM orders GROUP BY courier_id HAVING 单量 >= 100
ORDER BY 平均时长_min ASC LIMIT 10;""",
"骑手效率BOTTOM10": """
SELECT courier_id, COUNT(*) AS 单量,
       ROUND(AVG(duration_min),1) AS 平均时长_min,
       ROUND(AVG(distance_km),2) AS 平均距离_km,
       ROUND(AVG(speed_kmh),2) AS 平均速度_kmh,
       ROUND(AVG(over_8h),4) AS 履约异常率
FROM orders GROUP BY courier_id HAVING 单量 >= 100
ORDER BY 平均时长_min DESC LIMIT 10;""",
"履约异常单分布_时段": """
SELECT hour AS 时段, COUNT(*) AS 异常单量,
       ROUND(AVG(over_8h),4) AS 异常率
FROM orders GROUP BY hour ORDER BY hour;""",
"履约异常单分布_区域": """
SELECT region_name, COUNT(*) AS 总单量,
       SUM(over_8h) AS 异常单量,
       ROUND(AVG(over_8h),4) AS 异常率
FROM orders GROUP BY region_id ORDER BY 异常单量 DESC;""",
"距离时长相关性": """
SELECT CASE WHEN distance_km < 2 THEN '<2km'
            WHEN distance_km < 4 THEN '2-4km'
            WHEN distance_km < 6 THEN '4-6km'
            WHEN distance_km < 10 THEN '6-10km'
            ELSE '>10km' END AS 距离段,
       COUNT(*) AS 单量,
       ROUND(AVG(duration_min),1) AS 平均时长_min,
       ROUND(AVG(speed_kmh),2) AS 平均速度_kmh
FROM orders WHERE distance_km IS NOT NULL
GROUP BY 距离段 ORDER BY MIN(distance_km);""",
"骑单单量与时长关系": """
SELECT courier_id, COUNT(*) AS 总单量,
       ROUND(AVG(duration_min),1) AS 平均时长_min
FROM orders GROUP BY courier_id HAVING 总单量 >= 30
ORDER BY 总单量;""",
}

with open(os.path.join(OUT, "analysis.sql"), "w", encoding="utf-8") as f:
    for name, sql in QUERIES.items():
        f.write(f"-- ===== {name} =====\n{sql.strip()}\n\n")

results = {}
for name, sql in QUERIES.items():
    results[name] = pd.read_sql_query(sql, con)
    print(f"\n== {name} ==")
    print(results[name].to_string(index=False))

con.close()

# ---------- 4. 图表 ----------
import matplotlib
from matplotlib import font_manager
import matplotlib.pyplot as plt
FONT_PATH = os.path.join(OUT, "fonts", "NotoSansCJKsc-Regular.ttf")
if os.path.exists(FONT_PATH):  # 字体文件较大未随包附带时自动回退系统字体
    font_manager.fontManager.addfont(FONT_PATH)
    plt.rcParams["font.sans-serif"] = ["Noto Sans CJK SC"]
else:
    plt.rcParams["font.sans-serif"] = ["Noto Sans CJK SC", "WenQuanYi Zen Hei",
                                       "Microsoft YaHei", "SimHei", "sans-serif"]
plt.rcParams["axes.unicode_minus"] = False

hour_r = results["分时段单量与时长"]
region_r = results["分区域指标"]
abn_r = results["履约异常单分布_时段"]
dist_r = results["距离时长相关性"]
rel_r = results["骑单单量与时长关系"]
date_r = results["分日期趋势"]
aoi_r = results["AOI类型指标"]

fig, axes = plt.subplots(2, 3, figsize=(19, 10))

hour_plot = hour_r[hour_r["单量"] >= 10]  # 凌晨2-5点样本<10单，曲线易受单样本扰动
ax = axes[0][0]
ax.bar(hour_plot["时段"], hour_plot["单量"], color="#4C78A8", alpha=.85)
ax2 = ax.twinx()
ax2.plot(hour_plot["时段"], hour_plot["平均时长_min"], color="#F58518", marker="o")
ax.set_title("分时段：接单量 vs 平均配送时长")
ax.set_xlabel("小时")
ax.set_ylabel("单量")
ax2.set_ylabel("平均时长（分钟）")

ax = axes[0][1]
x = np.arange(len(region_r))
ax.bar(x - .2, region_r["单量"], .4, label="单量", color="#4C78A8")
axb = ax.twinx()
axb.bar(x + .2, region_r["平均时长_min"], .4, label="平均时长", color="#E45756")
ax.set_xticks(x); ax.set_xticklabels(region_r["region_name"], rotation=15)
ax.set_title("分区域：单量与平均时长")
ax.set_ylabel("单量")
axb.set_ylabel("平均时长（分钟）")

ax = axes[0][2]
ax.plot(date_r["date"], date_r["单量"], color="#4C78A8")
ax.set_title("分日期单量趋势")
ax.set_ylabel("单量")
tick_idx = np.arange(0, len(date_r), 10)
ax.set_xticks(tick_idx)
ax.set_xticklabels(date_r["date"].iloc[tick_idx], rotation=45, fontsize=8)

ax = axes[1][0]
ax.bar(abn_r["时段"], abn_r["异常单量"], color="#E45756")
ax.set_title("履约异常单（>8h）的时段分布")
ax.set_xlabel("小时")

ax = axes[1][1]
ax.bar(dist_r["距离段"].astype(str), dist_r["平均时长_min"], color="#72B7B2")
ax.set_title("直线距离段 vs 平均配送时长")
ax.set_xlabel("距离段")
ax.set_ylabel("平均时长（分钟）")

ax = axes[1][2]
ax.scatter(rel_r["总单量"], rel_r["平均时长_min"], alpha=.5, color="#4C78A8")
coef = np.polyfit(rel_r["总单量"], rel_r["平均时长_min"], 1)
xs = np.linspace(rel_r["总单量"].min(), rel_r["总单量"].max(), 50)
ax.plot(xs, coef[0] * xs + coef[1], color="#E45756",
        label=f"趋势：每+100单 时长{coef[0]*100:+.1f}分钟")
ax.set_title("骑手月单量 vs 平均时长")
ax.set_xlabel("单量")
ax.set_ylabel("平均时长（分钟）")



fig.suptitle("吉林末端配送运营分析看板（LaDe-D 真实数据，31,415 单 / 57 骑手 / 163 天）",
             fontsize=15)
fig.tight_layout(rect=[0, 0, 1, 0.95])
fig.savefig(os.path.join(CHARTS, "dashboard_overview.png"), dpi=130)
print("\n看板已保存：charts/dashboard_overview.png")
