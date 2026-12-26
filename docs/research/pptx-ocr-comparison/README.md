# pptx-ocr-comparison — 课件 OCR / 整页解析方案对照归档

> 用途：写博客（课件 PPTX → Markdown 工作流 + OCR / 文档解析模型对比）的数据与日志存档。2026-12-24 采集，2026-12-26 从仓外脚手架 `~/tmp/course-docs/` 迁入。
> 结论 owner 不在本目录：决策见 `docs/adr/0001-hybrid-pptx-to-markdown-pipeline.md`，管线口径见 `tools/pptx2md/README.md`，选型与实测表见 pi-sync 知识库 `infrastructure/` 三份词条：`pptx课件OCR与文档解析选型.md`、`pptx课件OCR与文档解析实测对照.md`、`pptx课件整页文档解析对照.md`。

## 样本

- **234 张唯一图**（原图 52.7MB），两门课件：第一章 电子商务安全（130 页 / 137 次出现 / 133 唯一图）+ 第二章 网络营销-1（102 页 / 102 唯一图）。
- 其中 103 张是 RGBA 透明底图（内容只在 alpha 通道）——「OCR 漏读透明底图」发现与 alpha 白底合成修正的样本。
- 页级上下文与 sha→页映射：`bench/manifest.json`（`samples` 页序 + `images` 唯一图列表）。
- 源 PPTX（`.gitignore` 排除）与 234 张原图 `bench/blobs/` **未入仓**。重建：`uv run --project tools/pptx2md python docs/research/pptx-ocr-comparison/bench/scripts/manifest.py`（需 `A07电子商务/*.pptx`；会覆写 `manifest.json` 并在 `bench/blobs/` 重出原图）。

## 目录

| 路径 | 内容 |
| --- | --- |
| `bench/` | OCR 引擎对照（步骤 1–4）：`report.md` / `report.json` 四列对照表、`findings.md` 结论与环境坑、`manifest.json`、4 份逐图 OCR 缓存 `ocr_cache.{rapidocr,rapidocr_alpha,ppocrv5_server,ppocrv5_mobile}.json`、`scripts/`（抽图 + 跑分 + 统一分析）、`logs/`（安装 / 运行 / 干净计时日志） |
| `vl-arm/` | PaddleOCR-VL 1.8 臂（步骤 5）：`ocr_cache.paddleocr_vl18.json`（逐图 md + blocks）、`report_vl.json`、`cmp_trigger.md`（rapidocr_alpha 结构性触发 37 图三引擎并排）、`scripts/`、`run.log`、`backend_config.json` |
| `step6/` | 整页文档解析三臂（docling / MinerU / marker）+ 五臂汇总：`report_step6.md` / `.json`、`out/{docling,mineru,marker}.json`、`compare/`（234 图按页序的五组文本并排，写博客最直观）、`scripts/`、`README.md`（当时运行配方与避坑） |
| `pipeline-logs/` | 主管线运行日志：`batch.log`、`struct-full{,2,3}.{log,out}`、`outline4.{log,out}`、`annot-full.{log,out}`；`rerun-baseline/`（alpha 修正全量重跑前后：`reports-before/` 快照、`第一章 电子商务安全.md` 重跑前稿、`batch.log.run1`、`rerun_summary.py`） |

## 数据口径与注意事项

- **全程 CPU 对照**（`CUDA_VISIBLE_DEVICES=` + torch CPU wheel；只有 PaddleOCR-VL 1.8 走 Docker vLLM GPU、qwen3-vl 参照走宿主 Ollama）。版本：RapidOCR 1.4.4（PP-OCRv4 ONNX）、PaddleOCR 3.8.0（PP-OCRv5 mobile_det + server_rec / mobile_rec）、PaddleOCR-VL 1.8-0.9B、docling 2.159.2、MinerU 4.4.6（`MinerUParser(tier="flash")`）、marker-pdf 2.x（`--mode fast`）。版本号以各 cache / report 的 `meta` 为准；实测表 owner 见上述 KB。运行配方与踩坑见 `step6/README.md`、`bench/findings.md`。
- **归档快照对应当时的管线状态**：`bench/` 与 `vl-arm/` 对应 commit `2e48357`；`step6/` 对应 `71e0104`。之后的 image_gate 改造删掉了 `clean_ocr_lines` / `need_vl`，直接对当前 main 跑会 `AttributeError`。2026-12-26 复算验证：`PPTX2MD_REPO` 指向对应旧 commit 的 `git archive` 后，上述报告与归档字节一致（`step6/report_step6.md` 末尾「结论」节为手工追加，脚本不产出）。
- **`step6/out/mineru.json` 已剥 base64**：160 张图内嵌的 `data:image/webp;base64,...` 已替换为 `;base64,<omitted>`（保留 `![](...)` 语法，`analyze_step6.py` 指标不变；58M → 121K）。该文件 `meta.total_sec=1.2` / `returncode=2` **不可信**，耗时用逐图 `sec` 求和（413.9s，即报告所用）。
- **`step6/compare/*.md` 图片行**：仓内 `A07电子商务/images/<stem>/` 仍保留的压缩图直接相对链接（91 处：第一章 76 + 第二章 15，目的地百分号编码）；其余 148 处写「原图未入仓」占位（仓库无对应压缩图：未保留 / 已手工删除 / 同 sha 重复页从未落文件）。91 + 148 = 239 = 137 + 102 次出现。
- **复算脚本路径与重跑**：脚本默认读写本目录；`PPTX_OCR_DATA` 可指到副本或旧脚手架根，`PPTX2MD_REPO` 可指到旧 commit 的 checkout/archive（默认按脚本位置推仓根）。**重跑会覆写本目录产物**——先拷副本或设 `PPTX_OCR_DATA` 到临时目录。示例（`bench/scripts/analyze.py`）：

  ```bash
  mkdir -p ~/tmp/course-docs/repo-2e48357
  git archive 2e48357 | tar -x -C ~/tmp/course-docs/repo-2e48357
  PPTX2MD_REPO=~/tmp/course-docs/repo-2e48357 \
    uv run --project tools/pptx2md python docs/research/pptx-ocr-comparison/bench/scripts/analyze.py
  ```

  `step6/scripts/analyze_step6.py` 用 `71e0104`；`make_compare.py` 用 `71e0104` 且图片始终查本仓 `A07电子商务/images/`。
- **归档脚本不在闸门内**：`pyrightconfig.json` 只 include `tools/`，`scripts/check.sh` 不扫本目录；脚本是当时脚手架的存档（保留逐图/流程原貌），不按现行 `CODING_STANDARDS.md` 重构，lint/类型告警不适用。
- `step6/README.md` 与脚本 docstring 里出现的 `~/tmp/course-docs/...` 指原脚手架根，内容已迁至本目录。
