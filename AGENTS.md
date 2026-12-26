# AGENTS.md（pptx2md）

> 本仓是截图型 PPTX 课件转 Markdown 的独立管线仓，2026-12-26 从 course-docs 抽出。全局规则见 `~/.pi/agent/AGENTS.md`。

## 文档地图

| 想找什么 | owner |
| --- | --- |
| 管线口径：脚本清单 / 参数 / 缓存版本 / 已知坑 | `tools/pptx2md/README.md` |
| 领域术语 | `GLOSSARY.md` |
| 评审判据 | `CODING_STANDARDS.md` |
| 方案理由 | `docs/adr/` |
| 对照数据、日志与复现脚本 | `docs/research/pptx-ocr-comparison/README.md` |

## 修改纪律

- **MUST** 修改管线脚本时同步 `tools/pptx2md/README.md` 与 `test/*.test.sh`；改提示词或模型输入口径必须同一次提交升对应 `*_CACHE_VERSION`。
- **MUST** 默认保持管线脚本 stdlib only（需要 PIL/rapidocr 的步骤除外）；Python 环境一律 uv 管理（`tools/pptx2md/pyproject.toml` + `uv.lock`），不手建 venv。
- **SHOULD** 提交前运行相关 `bash test/<name>.test.sh`；改动 `docs/research/` 归档产物前先读其 README 的复跑说明（重跑会覆写产物）。
- 提交格式 `type(scope): English (中文关键词)`，一个提交一件事。
