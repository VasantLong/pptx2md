# 0001 课件转换用 OCR + VL + 文本后处理混合管线

- 日期：2026-12-23（定版 v4）；方案对照 2026-12-24
- 状态：已采纳

## 背景

A07 课件正文大量是整页截图，纯文本抽取拿不到字；RapidOCR 覆盖大部分页，但碎片化页、逻辑图、网页截图需要分类准入。曾用 234 图对照五个整页文档解析方案（PP-OCRv5、PaddleOCR-VL 1.8、docling、MinerU、marker），均未替换现有管线。

## 决策

固定五段流程（脚本在 `tools/pptx2md/`）：

1. **转换**：python-pptx 抽文本框/备注/图片 → RapidOCR（透明/调色板图先合成白底 RGB）→ 图像分类准入 + 版面异常判据决定是否送 Windows Ollama `qwen3-vl:8b-instruct-q4_K_M`。
2. **输出净化**：剥掉视觉模型幻觉外链与图片语法（`md_sanitize.py`）。
3. **文本后处理**：本地 `qwen3:8b` 逐页结构化 + 每课件 `## 本章大纲`（图片行不进模型输入，护栏不过回退原文）。
4. **考点标注**：真题打考点标签、考点集生成对照表（`exam_annotate.py`）。
5. **链接与清理**：孤儿图清理（`prune_images.py`）、考点集页码转 wikilink（`link_exam_pages.py`，见 ADR-0003）。

## 影响

- 文字由 OCR 与视觉模型混合生成，可能有误差，以原图为准；人工润色仍需抽检。
- 改提示词或模型输入口径必须升对应 `*_CACHE_VERSION`。
- 每个非模型阶段都配 `test/*.test.sh` 契约测试；产物契约接入 `scripts/check.sh`。
- 管线脚本口径、参数、缓存版本、已知坑的唯一 owner 是 `tools/pptx2md/README.md`。
- 五臂逐图对照原始数据、归档脚本与运行日志见 `docs/research/pptx-ocr-comparison/`；选型细节见 pi-sync 知识库 `~/pi-sync/knowledge-base/infrastructure/pptx课件整页文档解析对照.md`。
- 源 PPTX 是否删除待用户决定（当前保留作输入）。
