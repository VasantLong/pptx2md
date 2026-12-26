# 步骤 1–3 结论（RapidOCR v4 vs PP-OCRv5 对照）

样本：第一章 电子商务安全（130 页，137 图）+ 第二章 网络营销-1（102 页，102 图）→ 唯一图片 234 张、52.7MB。
脚手架：`~/tmp/course-docs/bench/`（manifest.py 抽图+页级上下文、ocr_rapid.py / ocr_rapid_alpha.py / ocr_paddle.py 跑分、
analyze.py 统一按主管线 clean_ocr_lines + need_vl 口径汇总、time_clean_*.py 单进程干净计时）。

## 基线校验（步骤 2）

RapidOCR 复算与仓库 `tools/pptx2md/reports/*.report.json` 完全一致：
- 第一章：kept 98 / dropped 39 / vl 标记 24 出现（22 图、21 页）
- 第二章：kept 91 / dropped 11 / vl 标记 29 出现（29 图、28 页，与 vl_used 29 一致）

（踩坑：manifest 里 slide_chars 的 `\s` 正则写成双反斜杠导致空白没剔掉，边界页 s116_1 漏 1 例；已修。）

## 关键发现：管线目前的 OCR 漏读 RGBA 图

- 样本 234 张里 103 张是 **RGBA 且 RGB 全 0、内容只在 alpha 通道**（PPT 导出透明底文字截图）。
- `ocr_bytes()` 把原始 blob 直接喂 RapidOCR → 这些图基本读不出字；同样输入先合成白底后：
  总有效字符 17128 → 20534（+20%），52 张图字符明显变多、5 张变少，kept 189 → 197，dropped 50 → 42。
- 与 qwen3-vl 参照文本的差异率 0.546 → 0.449；need_vl（结构性触发）45 图/44 页 → 37 图/37 页。
- 对表里 `rapidocr`（现管线）与 `rapidocr_alpha`（只加白底合成）两列就是这项收益。

## 三引擎对照（alpha 合成对齐后）

| 指标 | rapidocr(现管线) | rapidocr+alpha | ppocrv5_server | ppocrv5_mobile |
| --- | --- | --- | --- | --- |
| kept / dropped 出现次数 | 189 / 50 | 197 / 42 | 192 / 47 | 190 / 49 |
| 有效字符均值 | 90.6 | 104.3 | 105.6 | 106.5 |
| clean 丢弃行占比 | 0.680 | 0.496 | 0.773 | 0.771 |
| 碎片行占比(<=6字) | 0.292 | 0.240 | 0.242 | 0.253 |
| 平均置信 | 0.873 | 0.882 | 0.832 | 0.815 |
| need_vl 图数（含分数项） | 52 | 45 | 53 | 63 |
| need_vl 结构性触发图数 | 45 | 37 | 31 | 36 |
| vs qwen3-vl 文本差异率 | 0.546 | 0.449 | 0.448 | 0.466 |
| 单进程秒/图 median（24 张抽样） | 0.82 | ≈0.82 | 2.66 | 1.86 |
| 单进程秒/图 mean / max | 1.08 / 3.6 | 1.08 / 3.6 | 4.46 / 27.5 | 3.62 / 25.7 |

- v4+alpha 与 v5_server 逐图字符量：223 张相当、2 张 v5 更多、8 张 v4 更多 → **质量基本持平**。
- v5_server 相对 v4+alpha 唯一优势是 need_vl 结构性触发少 6 张（37→31），代价是单图 CPU 中位耗时 3.2×
  （0.82→2.66s；批量并发跑的 per-image 长尾 89s vs v4 27s）+ 新依赖 paddlepaddle（186MB）+ 需 `enable_mkldnn=False` 绕 PIR/oneDNN 报错。
- `ppocrv5_mobile`（mobile_rec）比 server_rec 快（中位 1.86s vs 2.66s），但质量更差（vs-vl 0.466 vs 0.448、
  结构性 need_vl 36 vs 31）→ 仍不划算，弃。
- 置信分数标定差异：v4 均值 0.873、v5 0.803，主管线 `avg_score < 0.88` 阈值只适用于 v4；若换 v5 必须重标定阈值，
  否则 need_vl 反而变多（52→53）。

## 环境坑

- 只装 `paddleocr==3.8.0` 缺 `paddlepaddle`：`Engine 'paddle_static' is unavailable`；装上 paddle 3.3.1 后又报
  `NotImplementedError: ConvertPirAttribute2RuntimeAttribute ... onednn_instruction.cc` → `PaddleOCR(..., enable_mkldnn=False)` 绕过。
- PaddleOCR 3.x `predict` 返回对象 `.json['res']` 里的 `rec_texts/rec_scores/rec_polys`；要 session 里
  `rec_polys` 与 v4 的 box 对齐成 x1/x2/y1/y2。
- v5 det 默认 limit_side_len=736、limit_type=max；调 1536/1920 或降阈值对零检出图无改善——根因是 alpha，不是分辨率。

## 建议（待用户确认后进步骤 4）

1. **不必换 OCR 引擎**：先在 `ocr_bytes()` 入口把 RGBA/L/P 合成白底（与 `compress_jpg` 同一做法）再 OCR；
   缓存版本化（`ocr_cache.json` 增加 schema/engine 字段，或新增 v2 文件），重跑全量后复算 need_vl。
2. PP-OCRv5 若仍想保留作为可选引擎，需先做分数阈值重标定（现在阈值对它不公平），且要接受 3× CPU 与 paddlepaddle 依赖。
3. 步骤 5 的 PaddleOCR-VL 1.8 臂（Docker vLLM，镜像已 load）与 alpha 修正互相独立，可并行推进。
