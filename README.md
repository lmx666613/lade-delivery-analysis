# 吉林末端配送运营数据分析（SQL + 可视化看板）

基于菜鸟网络公开的工业级配送数据集 LaDe-D（KDD 2024，Apache-2.0，吉林子集 3.1 万单 / 57 骑手 / 163 天）的个人分析项目。

## 分析内容

- 数据清洗后建 SQLite 分析库，编写 11 组 SQL 查询，完成分时段、分区域、分骑手维度的履约分析
- 定位早高峰运力紧张（7-10 点集中 76.6% 单量）与区域异常率超标（10.5%）等问题
- 搭建可视化看板，输出骑手异常预警名单与排班优化建议

## 项目结构

- `analysis.sql` — 11 组 SQL 分析查询
- `gen_and_analyze.py` — 清洗 → 建库 → 查询 → 出图全流程代码
- `分析报告.md` — 分析结论与业务建议
- `dashboard.html` — 交互式看板
- `charts/` — 看板静态图

## 复现方式

数据集：HuggingFace `Cainiao-AI/LaDe-D`（吉林子集）

```bash
pip install pandas pyarrow matplotlib plotly
python gen_and_analyze.py
```
