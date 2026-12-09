-- ===== 整体核心指标 =====
SELECT COUNT(*) AS 总单量,
       ROUND(AVG(duration_min),1) AS 平均时长_min,
       ROUND(AVG(CASE WHEN duration_min<=60 THEN 1 ELSE 0 END),4) AS 一小时内完成占比,
       ROUND(AVG(over_8h),4) AS 履约异常率_超8h,
       ROUND(AVG(distance_km),2) AS 平均直线距离_km,
       ROUND(AVG(speed_kmh),2) AS 平均配送速度_kmh,
       ROUND(AVG(CASE WHEN duration_min<=480 THEN duration_min END),1) AS 正常单平均时长_min
FROM orders;

-- ===== 分日期趋势 =====
SELECT date, COUNT(*) AS 单量,
       ROUND(AVG(duration_min),1) AS 平均时长_min,
       ROUND(AVG(over_8h),4) AS 履约异常率
FROM orders GROUP BY date ORDER BY date;

-- ===== 分时段单量与时长 =====
SELECT hour AS 时段, COUNT(*) AS 单量,
       ROUND(AVG(duration_min),1) AS 平均时长_min,
       ROUND(AVG(over_8h),4) AS 履约异常率,
       ROUND(AVG(distance_km),2) AS 平均距离_km
FROM orders GROUP BY hour ORDER BY hour;

-- ===== 分区域指标 =====
SELECT region_name, COUNT(*) AS 单量,
       ROUND(AVG(duration_min),1) AS 平均时长_min,
       ROUND(AVG(over_8h),4) AS 履约异常率,
       ROUND(AVG(distance_km),2) AS 平均距离_km,
       ROUND(AVG(speed_kmh),2) AS 平均速度_kmh
FROM orders GROUP BY region_id ORDER BY 单量 DESC;

-- ===== AOI类型指标 =====
SELECT aoi_type, COUNT(*) AS 单量,
       ROUND(AVG(duration_min),1) AS 平均时长_min,
       ROUND(AVG(over_8h),4) AS 履约异常率
FROM orders GROUP BY aoi_type HAVING 单量>200 ORDER BY 单量 DESC;

-- ===== 骑手效率TOP10 =====
SELECT courier_id, COUNT(*) AS 单量,
       ROUND(AVG(duration_min),1) AS 平均时长_min,
       ROUND(AVG(distance_km),2) AS 平均距离_km,
       ROUND(AVG(speed_kmh),2) AS 平均速度_kmh,
       ROUND(AVG(over_8h),4) AS 履约异常率
FROM orders GROUP BY courier_id HAVING 单量 >= 100
ORDER BY 平均时长_min ASC LIMIT 10;

-- ===== 骑手效率BOTTOM10 =====
SELECT courier_id, COUNT(*) AS 单量,
       ROUND(AVG(duration_min),1) AS 平均时长_min,
       ROUND(AVG(distance_km),2) AS 平均距离_km,
       ROUND(AVG(speed_kmh),2) AS 平均速度_kmh,
       ROUND(AVG(over_8h),4) AS 履约异常率
FROM orders GROUP BY courier_id HAVING 单量 >= 100
ORDER BY 平均时长_min DESC LIMIT 10;

-- ===== 履约异常单分布_时段 =====
SELECT hour AS 时段, COUNT(*) AS 异常单量,
       ROUND(AVG(over_8h),4) AS 异常率
FROM orders GROUP BY hour ORDER BY hour;

-- ===== 履约异常单分布_区域 =====
SELECT region_name, COUNT(*) AS 总单量,
       SUM(over_8h) AS 异常单量,
       ROUND(AVG(over_8h),4) AS 异常率
FROM orders GROUP BY region_id ORDER BY 异常单量 DESC;

-- ===== 距离时长相关性 =====
SELECT CASE WHEN distance_km < 2 THEN '<2km'
            WHEN distance_km < 4 THEN '2-4km'
            WHEN distance_km < 6 THEN '4-6km'
            WHEN distance_km < 10 THEN '6-10km'
            ELSE '>10km' END AS 距离段,
       COUNT(*) AS 单量,
       ROUND(AVG(duration_min),1) AS 平均时长_min,
       ROUND(AVG(speed_kmh),2) AS 平均速度_kmh
FROM orders WHERE distance_km IS NOT NULL
GROUP BY 距离段 ORDER BY MIN(distance_km);

-- ===== 骑单单量与时长关系 =====
SELECT courier_id, COUNT(*) AS 总单量,
       ROUND(AVG(duration_min),1) AS 平均时长_min
FROM orders GROUP BY courier_id HAVING 总单量 >= 30
ORDER BY 总单量;

