# pptx2md

面向「正文大量是整页截图」的 PPTX 课件：用 python-pptx 抽文本框 / 备注 / 图片，RapidOCR 批量 OCR，条件送视觉模型 `qwen3-vl` 重建版面碎片页，再叠 `qwen3:8b` 文本后处理（逐页结构化 / 章节大纲 / 考点标注）与链接清理，输出每课件一个 Markdown（`## page N`）和 `images/<课件名>/` 压缩图。

本仓库于 2026-12-26 从 `course-docs` 抽出，作为管线、契约测试与选型对照数据的独立来源；配套文章素材同步归档在这里。

## 仓库结构

| 路径 | 内容 |
| --- | --- |
| `tools/pptx2md/` | 主管线、图像分类准入、文本后处理、净化 / 孤儿图 / wikilink 脚本、报告与缓存；口径、参数、缓存版本、已知坑的 owner 是 `tools/pptx2md/README.md` |
| `test/` | 9 个契约测试（`bash test/<name>.test.sh`） |
| `docs/research/pptx-ocr-comparison/` | 234 图 OCR 引擎与五臂整页文档解析对照数据、逐页并排、运行日志与复现脚本（2026-12-24 采集） |
| `docs/adr/` | ADR-0001 混合管线 / ADR-0002 页标题 / ADR-0003 考点集 wikilink |
| `GLOSSARY.md` | 领域术语 |
| `CODING_STANDARDS.md` / `AGENTS.md` | 评审判据与协作纪律 |

## 快速开始

Python 依赖由 `tools/pptx2md/pyproject.toml` + `uv.lock` 锁定（Python 3.11），用 `uv sync` / `uv run`，不手建 venv；视觉模型走 Ollama（`qwen3-vl:8b-instruct-q4_K_M`），文本后处理用 `qwen3:8b`。

```bash
uv sync --directory tools/pptx2md
uv run --directory tools/pptx2md python pptx2md_final.py <pptx> <out_dir>
bash test/check.test.sh
```

整批转换与后处理流程、参数说明、缓存版本与已知坑见 [tools/pptx2md/README.md](tools/pptx2md/README.md)。

## 对照数据

样本：第一章 电子商务安全 + 第二章 网络营销-1，共 234 张唯一图。对照方案：RapidOCR（PP-OCRv4）、PP-OCRv5、PaddleOCR-VL 1.8、docling、MinerU、marker；结论与数据表入口见 [docs/research/pptx-ocr-comparison/README.md](docs/research/pptx-ocr-comparison/README.md)。

## License

[MIT](LICENSE)

## 来源

初始内容取自 `course-docs` 仓的 `tools/pptx2md/`、`test/`、`docs/research/pptx-ocr-comparison/`、`docs/adr/` 与相关文档；课件产物与源 PPTX 不在本仓。
