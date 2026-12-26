# 五组逐图对照索引

样本：234 张唯一图（第一章 电子商务安全、第二章 网络营销-1），按课件内页码顺序排列；每张图后依次给出五组文本。

- **rapidocr_alpha**（209/234 非空）：`docs/research/pptx-ocr-comparison/bench/ocr_cache.rapidocr_alpha.json` — v4 管线 OCR 轨（RapidOCR+alpha 白底），按主管线 clean_ocr_lines 清洗后逐行输出
- **paddleocr_vl18**（224/234 非空）：`docs/research/pptx-ocr-comparison/vl-arm/ocr_cache.paddleocr_vl18.json` — PaddleOCR-VL 1.8（布局+识别，img 占位为检测框）
- **docling**（225/234 非空）：`docs/research/pptx-ocr-comparison/step6/out/docling.json` — docling 2.159.2 默认 PDF pipeline（CPU）
- **mineru**（234/234 非空）：`docs/research/pptx-ocr-comparison/step6/out/mineru.json` — MinerU 4.4.6 MinerUParser(tier="flash") CPU 档（内嵌 base64 图块已省略）
- **marker**（214/234 非空）：`docs/research/pptx-ocr-comparison/step6/out/marker.json` — marker-pdf 2.x --mode fast（Indra ONNX）

## 对照文件

- [第一章 电子商务安全](%E7%AC%AC%E4%B8%80%E7%AB%A0%20%E7%94%B5%E5%AD%90%E5%95%86%E5%8A%A1%E5%AE%89%E5%85%A8.md) — 133 张唯一图 / 137 次出现
- [第二章 网络营销-1](%E7%AC%AC%E4%BA%8C%E7%AB%A0%20%E7%BD%91%E7%BB%9C%E8%90%A5%E9%94%80-1.md) — 102 张唯一图 / 102 次出现

## 各组计数

| 组 | 记录数 | 非空 |
| --- | --- | --- |
| rapidocr_alpha | 234 | 209 |
| paddleocr_vl18 | 234 | 224 |
| docling | 234 | 225 |
| mineru | 234 | 234 |
| marker | 234 | 214 |
