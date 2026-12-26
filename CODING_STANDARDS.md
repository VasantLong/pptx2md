# CODING_STANDARDS.md（pptx2md）

## 项目速览

- 语言：Python 3.11（`tools/pptx2md/`，uv 管理）+ bash（`test/`）
- 契约测试：`bash test/<name>.test.sh`（9 个，多数 stdlib only，少数需 uv 环境；清单见 `tools/pptx2md/README.md`）
- 对照数据归档：`docs/research/pptx-ocr-comparison/`

## 机械项

| 判据 | 执行者 |
| --- | --- |
| 管线行为契约（解析 / 分类 / 护栏 / 幂等 / 缓存版本） | `test/*.test.sh`（改对应脚本必须跑） |
| 类型解析（pi-lens 依赖） | `pyrightconfig.json` → `tools/pptx2md/.venv` |
| staged 不得含 `*.pptx` / `.pi/` | `.githooks/pre-commit` → `scripts/check.sh`（在含 A07 产物的消费仓中生效） |

## 判断题

- 一个提交只做一件事；格式 `type(scope): English (中文关键词)`。
- 不掩盖报错：不加宽泛 catch、不吞返回值、不注释掉断言。
- 管线脚本默认 stdlib only（需要 PIL/rapidocr 的步骤除外，其测试显式标「需 uv 环境」）。
- 改 `VL_PROMPT` / `STRUCT_PROMPT` / `OUTLINE_PROMPT` / `ZHENTI_PROMPT` / `SCOPE_PROMPT` 或模型输入口径必须同一次提交升对应 `*_CACHE_VERSION`。
- 管线脚本新增/改参数必须同步 `tools/pptx2md/README.md` 条目与 `test/*.test.sh`。
- 文档单一 owner：管线口径只在 `tools/pptx2md/README.md`，术语只在 `GLOSSARY.md`，方案理由只在 `docs/adr/`。
- 文档写绝对日期（`2026-12-24`），不写「今天 / 最近 / 刚刚」。
- 课件正文以原图为准；OCR/VL 文本有误差，不把转换产物当事实源。
