# 步骤 6 对照结果（docling / MinerU / marker）

| 指标 | rapidocr_alpha | paddleocr_vl18 | docling | mineru | marker |
| --- | --- | --- | --- | --- | --- |
| 图数 | 234 | 234 | 234 | 234 | 234 |
| 有效字符均值 | 91.7 | 580.6 | 109.6 | 68.7 | 126.0 |
| clean 行保留占比 | 1.0 | 0.956 | 0.955 | 0.995 | 0.935 |
| 碎片行占比(<=6字) | 0.295 | 0.432 | 0.309 | 0.131 | 0.278 |
| 含标题图数 | 0 | 113 | 93 | 106 | 80 |
| 含表格图数 | 0 | 8 | 1 | 0 | 26 |
| 含<img>占位图数 | 0 | 151 | 0 | 160 | 0 |
| 无正文图数 | 25 | 67 | 9 | 91 | 20 |
| vs qwen3-vl 差异率(含空=1) | 0.449 | 0.534 | 0.572 | 0.559 | 0.451 |
| vs qwen3-vl 差异率(非空) | 0.449 | 0.382 | 0.572 | 0.301 | 0.451 |
| 总耗时(s) | 1222.9 | 1177.8 | 690.6 | 413.9 | 67.7 |
| 单图秒 median | 4.684 | 2.97 | 1.605 | 0.81 | None |

## 结论（2026-12-24，CPU 臂口径）

- 样本：`bench/manifest.json` 234 张唯一图（第一章 + 第二章 网络营销-1），输入统一 RGBA/LA/P→白底；三臂均 CPU（`CUDA_VISIBLE_DEVICES=`、pytorch CPU index）。
- 版本/模式：docling 2.159.2 默认 PDF pipeline（RapidOCR 需补 `onnxruntime` 才不落到 pytorch engine 报 `weights_only`；OCR 即 PP-OCRv4）；MinerU 4.4.6 `MinerUParser(tier='flash')`（CPU 官方档，ONNX PP-DocLayoutV2 + OCR；CLI 已改为文档库/server 架构，旧 `mineru -p -o -b pipeline` 不存在）；marker-pdf `--mode fast`（Indra ONNX；默认 auto 会尝试 `docker run vllm/vllm-openai` + GPU，CPU 跑必须显式 fast）。
- 共同硬伤：三臂都把「整页课件截图」按版面块切分，图片/图表块不做 OCR，无正文图数分别 9（docling）/ 91（mineru）/ 20（marker）；MinerU 还把 160 张图内嵌成 base64 `data:image/webp` 占位（markdown 体积暴涨，需剥离）。
- 质量：含空差异率 CER_all 最低的是 rapidocr_alpha 0.449 与 marker 0.451，docling 0.572 最差；MinerU 非空时 0.301 最准但覆盖率最低（91 图无正文）。marker 会把幻灯片文字误排成表格（26 图 <table>），OCR 噪声明显（「俺来啦」→「南来啦」）。
- 速度：marker fast 67.7s（0.29s/doc，2 workers）≫ MinerU flash 413.9s（median 0.81s/img）> docling 690.6s（median 1.6s/img，且与 mineru 冒烟/安装有部分重叠略偏高）≫ PaddleOCR-VL 1177.8s > rapidocr_alpha 1222.9s（vL 数字为步骤5 GPU/Docker）。
- 决策：三臂均不替换现有 v4 管线（RapidOCR+alpha 作 OCR 轨，qwen3-vl 作结构转写轨）。docling/marker/mineru flash 只能作无 Ollama 的离线纯文本页兜底；MinerU 4 在课件截图上因 image/chart 块不 OCR 而不可用（除非启用需 torch/VLM 的 standard 档，CPU 不现实）。结论回写 KB 与 Engram 留待步骤 7。
