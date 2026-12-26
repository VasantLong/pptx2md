# pptx2md — 课件 PPTX 转 Markdown 固定流程

面向「正文大量是整页截图」的 PPTX 课件：python-pptx 抽文本框/备注/图片 → RapidOCR → 视觉模型（Ollama qwen3-vl，仅碎片化页）→ 每课件输出一个 `.md`（`## page N`）和 `images/<课件名>/` 压缩图。

## 目录

- `pptx2md_final.py` — 主管线（默认 `--state-dir` = 本目录，缓存/报告都落在这里）
- `batch.sh` — 遍历 `A07电子商务/*.pptx` 逐课件批处理，日志写 `$HOME/tmp/course-docs/batch.log`（`A07电子商务/` 是消费仓目录约定（脚本默认根 = 仓根/`A07电子商务`）；本仓不含产物与源 PPTX）
- `fix_md_artifacts.sh` — 清理视觉模型幻觉外链 / 占位说明（批处理后必跑；调用 `md_sanitize.strip_external_images()`，跳过两份手写 md）
- `md_pages.py` — 页标题解析与围栏行迭代共用模块（`## page N`、旧记法 `## 第 N 页` 检测、`iter_pages()`、`iter_fenced_lines()`；stdlib only）
- `migrate_page_notation.py` — 把旧页标题 `## 第 N 页` 批量迁移为 `## page N`（默认 dry-run，`--apply` 写回，幂等，跳过围栏代码块）
- `outline_pages.py` — 启发式检测连续页共享大标题（首行短标题 + run 合并；默认打印分段目录，`--md <文件>` 限定、`--json` 输出结构化结果；仅报告不改 md）
- `md_links.py` — 图片引用解析共用模块（stdlib only）：内联（alt 可含嵌套/转义方括号 + 可选 title + 尖括号目的地）、引用式 `![alt][label]` + 定义行、HTML `<img src>`，跳过围栏代码块 / 行内代码 / 转义 `\!`；`is_external()` 统一判定 http(s)/协议相对/data:；verify / prune / sanitize 共用
- `ollama_client.py` — 本地 Ollama 文本模型调用（stdlib only，http.client；`chat()` 走 `/api/chat` + `think:false`，model 默认 `qwen3:8b`，只允许 http(s) URL）
- `struct_md.py` — qwen3:8b 文本后处理（stdlib only，调 `ollama_client.chat()`）：逐页规范化（`###`/`####` 层级 + 嵌套列表 + 表格；真实流程可画 ```mermaid 并在节点 ≥4 时附 `#### 流程说明`；`STRUCT_PROMPT` 写明必画情形与示例）+ 每课件 `## 本章大纲`（两级、带 `（page a–b）`，`OUTLINE_PROMPT`）。图片行由 `split_images()` 抽出、`reinsert_images()` 按原文锚点回插（锚点与插入点避开围栏代码块，`fix_fenced_images()` 修历史误插、不闭合围栏原样返回）；护栏 `validate_struct_output()` / `validate_outline()`（严格：页码从 1 连续覆盖到末页；strict 连拒 3 次降级 `ok_lenient` 并缓存，缓存重放同样走两级校验）不过关回退原文不写缓存；`skipped_trivial`（非空白 ≤2 字噪声页跳过）与 `normalize_struct_output()`（##### 压回 ####，已缓存/已结构化页同样规整，跳过围栏代码块）；cache `struct_cache.json` / `outline_cache.json` 版本化（占位检查：纯噪声页 ≤2 字跳过；大纲 strict 失败 3 次后 `ok_lenient` 降级；缩进 >2 压成二级）（改提示词必须升 `STRUCT_CACHE_VERSION` / `OUTLINE_CACHE_VERSION`），按页原文/大纲索引 sha256 命中；已结构化页按输出哈希跳过（幂等）。CLI：`--apply` 写回，`--only-struct`/`--only-outline`（互斥），`--pages 40-42,67` 单页试跑，`--workers>1` 直接拒绝（qwen3:8b 并发会卡死 Ollama，单路）
- `exam_annotate.py` — 考点标注（stdlib only）：真题 md 按题型分批（12 题/批，JSON 模式）给每题 `> **考点**：<2–8 字标签>`，文首 `## 错题考点分布` 按错题速览聚合（幂等替换）；复习说明原文不动，抽考点条目（名词解释范围 / 客观题讲评 / 论述题三问）→ 在 15 份课件 md 检索页码摘录 → 仅依据摘录用 `- 文件名（page N）：要点` 作答，校验页码必须在摘录集合内、无摘录时必须写「课件未检索到明确表述」，文末 `## 考点速查（对照课件）`。缓存 `annot_cache.json` 版本化（改 `ZHENTI_PROMPT` / `SCOPE_PROMPT` 必须升 `ANNOT_CACHE_VERSION`；scope 缓存键含摘录正文哈希）；`--limit N` 试跑（必须配 `--out`）、`--out <副本>`（必须配 `--only`）、`--force` 忽略缓存、`--apply` 写回原文件（缺省两者都写，`--only` 指定单个）、`--root` 指定 A07 目录（测试 fixture 用）；`apply_tags` 只改 tags 命中的题（未命中保留旧标注）；`ANNOT_CACHE_VERSION = 2`
- `json_cache.py` — 版本化 JSON 缓存共用模块（`{version, entries}`，版本不符/旧裸格式整份作废、损坏报错）
- `verify_outputs.py` — 验收：页数、图片链接可解析、外链检测（`external=`）、空页统计
- `md_sanitize.py` — 输出阶段净化：`strip_external_images()` 剥掉外部图片引用（含列表项/混合行里的片段，内联 / 引用式 / HTML 等写法）与占位示意图注记；`strip_all_images()` 在 VL 转写文本入 md 前摘掉全部图片语法（VL 幻觉相对链接如 `![x](图片)` 会让 verify 报 MISSING）；stdlib only，`fix_md_artifacts.sh` 也调用它
- `image_gate.py` — 图像分类准入 + 版面/行序异常检测 + VL 输出接受检查：`web_screenshot`（网页/界面截图只抽标注性文字，不转写正文、不送 VL）、`logic_diagram`（检出长直线段/方框连接线 + 短标签碎片才判逻辑图）、`text`、`decor`；`layout_signals()` 检测多栏 gutter / 行内 x 跳变 / 中英文与字母数字边界断裂 / 左右半句不连贯 / 词表二字词命中骤降（`lexicon_break`）；`needs_vl()` 在 `slide_chars<30` 且命中任一异常时送 VL；`accept_vl_text()`/`choose_vl_text()` 拒绝空/退化输出并回退 OCR
- `prune_images.py` — 清理 `images/` 下未被任何 md 引用的孤儿图片（手删 md 图文后跑；默认 dry-run，`--apply` 才删，`--md <文件>` 限定课件目录，`--check` 有孤儿时 exit 1，已接入 `scripts/check.sh`；stdlib only）
- `link_exam_pages.py` — 把 `考点集中复习与论述题.md` 里的页码引用转成 notes 站 wikilink（`[[文件名#page N|原文]]`）：支持显式文件引用、标题/同行上下文继承、范围与 `、` 并列、短别名 `、8 p86—99`；跳过已有 wikilink/链接/代码/围栏/`p?`，校验目标文件与起止页存在，失败 fail closed（exit 1，`--apply` 不写）；默认 dry-run，`--apply` 写回幂等，`--check` 未转换 exit 1，已接入 `scripts/check.sh`；stdlib only
- `post_cleanup_when_done.sh` / `notify_when_done.sh` — 等批处理结束自动跑清理、汇总推飞书
- `ocr_cache.json` / `vl_cache.json` — 按图片 sha1 的 OCR / 视觉转写缓存（重跑可复用），均为版本化格式 `{version, entries}`，版本不符或旧裸 `{sha: ...}` 格式整份作废重算：`OCR_CACHE_VERSION = 2`（OCR 输入经 `ocr_input_bytes()` 把 RGBA/LA/P 合成到白底——RapidOCR 自带的 4 通道反相 / 调色板当灰度缺陷，RGB 图原样返回不重编码）、`VL_CACHE_VERSION = 3`（VL_PROMPT 明确章节标题层级 ###/####、mermaid 边界、Markdown 表格与网页截图只转标注）
- `reports/*.report.json` — 每个课件每页的保留/丢弃/视觉转写明细；kept 条目记录 `type`（图像类型）与 `layout_signals`（命中的版面异常信号），`vl_used`（按页按图计数、同 sha 多页复用各记一条；缓存命中本轮未调模型的条目带 `cached: true`）/`vl_failed`/`vl_rejected`/`ocr_only` 记录 VL 使用与退化回退

## 环境（uv 管理）

Python 依赖由本目录的 `pyproject.toml` + `uv.lock` 锁定（Python 3.11，`.python-version`；rapidocr-onnxruntime 1.4.4、python-pptx 1.0.2、pillow 13.0.0、numpy 2.4.6），用 `uv sync` 建环境、`uv run` 执行，不手建 venv（根 `pyrightconfig.json` 指向 `tools/pptx2md/.venv`，供 pi-lens 解析依赖，勿删）：

```bash
uv sync                          # 建/更新 tools/pptx2md/.venv（已 gitignore）
uv run python tools/pptx2md/pptx2md_final.py <pptx> <out_dir>
```

脚本里默认走 `uv run --directory tools/pptx2md python`，`COURSE_DOCS_PYTHON` 可覆盖为任意解释器路径。
视觉模型走 Windows 宿主 Ollama `http://127.0.0.1:11434`，模型必须是 `qwen3-vl:8b-instruct-q4_K_M`（`qwen3-vl:8b` 是 thinking 变体，输出会被 thinking 吃光）。

## 图像分类与 VL 准入（2026-12-24 改进）

- **先分类再定轨**（`image_gate.py`）：`decor` 丢弃；`web_screenshot`（浏览器词、URL 线索，或 UI 词 >=3 且带结构线索：稀疏/低分/浏览器/URL——纯 UI 词不算，避免电商正文页误判）只留标注性文字（按字高相对整图 OCR 中位字高筛选的红框大字/标题/印章），不转写网页正文、不送 VL；抽不到任何标注文字时 `apply_image_type()` 回退 `text` + OCR 原文，不整页丢字；`logic_diagram` 才允许 VL 用 `mermaid` 骨架（节点只放短标签）；`text` 走 OCR，版面/行序异常再送 VL。
- **logic_diagram 判据**：`detect_connector_lines()` 要求连成一体 >=5 段且横竖都有；`is_table_grid()` 排除等距横竖线相交的表格网格；且必须 `fragmented(stats)`（短标签碎片），两者缺一不算逻辑图。
- **版面/行序异常**：多栏垂直空白 gutter、同行 x 间距跳变、中英/数字边界断裂（`script_break`：仅未闭合括号夹长英文词 / 字母数字多段连写，不误伤 `Internet网络`、`100M`）、同行左右半句无标点直接拼接（`semantic_break`）、长段中文常用二字词命中率相对同图基线骤降（`lexicon_break`，基线 <4% 时要求整图 >=32 汉字）。
- **VL 触发**：`needs_vl()` 在 `slide_chars < 30` 且（`avg_score < 0.88` / `fragmented(stats)` 短标签碎片 / 命中任一版面信号 / `logic_diagram`）时送 qwen3-vl；`web_screenshot` 一律不送。
- **VL 提示词**（`VL_PROMPT`，改提示词必须同时升 `VL_CACHE_VERSION`）：只输出转写正文（无开场白、无整段代码块包裹）；章节识别——最大章节标题（“一、…”“第2章 …”“第一节 …”）用 `###`，下一级小节（`1.1`/`(一)`/`1）`）用 `####`，再下层用列表缩进，不输出 `#` 与 `## page N`；仅当图中存在明确连线/箭头把节点连成流程/层级/因果关系时才输出 ` ```mermaid ` 代码块（`flowchart LR/TD`，节点只放 ≤10 字短标签，长说明另起小节，不臆造节点）；无连线并列概念（含环绕中心星形概念）用 `####` 小节 + 列表或段落，孤立方框用列表，表格用 Markdown 表格；网页/界面截图只转写醒目标注（标题/红框标注/印章），不逐字转写界面正文；忽略水印/页码/页眉页脚/装饰图，不编造文字
- **VL 输出接受检查**：`accept_vl_text()` 拒绝空/纯空白/纯标点/重复退化/远短于 OCR（按同图 OCR 原文比较），拒绝后回退 OCR 行；报告统一记 `vl_rejected`（`reason: degenerate_output` 任务期拒绝 / `cached_rejected` 渲染期缓存被拒），调用/传输错误才记 `vl_failed`，任何回退 OCR 的图记 `ocr_only`；`VL_CACHE_VERSION` 升版时整份作废重算，避免旧提示词结果永久复用。

## 用法

```bash
# 单个课件
uv run --directory tools/pptx2md python pptx2md_final.py \
  "../../A07电子商务/第二章 电子商务模式.pptx" "../../A07电子商务" --workers 4

# 整批 + 后清理 + 验收
bash tools/pptx2md/batch.sh
bash tools/pptx2md/fix_md_artifacts.sh
bash scripts/check.sh        # = verify_outputs.py + 孤儿图片 + 外链 grep + staged 拦截
bash test/check.test.sh      # 闸门契约测试
bash test/prune.test.sh      # 孤儿图片清理契约测试
bash test/page-notation.test.sh  # 页记法迁移契约测试
bash test/outline.test.sh    # 共享大标题检测契约测试
bash test/ocr-input.test.sh  # OCR 输入修正 + 缓存版本化契约测试（需 uv 环境：PIL/RapidOCR）
bash test/image-gate.test.sh # 图像分类准入 + 版面异常送 VL + VL 接受检查 + mermaid 围栏放行契约测试
bash test/struct.test.sh    # qwen3:8b 逐页结构化/大纲 护栏+缓存+幂等契约测试
bash test/exam-annotate.test.sh # 真题/复习说明考点标注契约测试
bash test/link-exam-pages.test.sh  # 考点集页码 wikilink 契约测试
python3 tools/pptx2md/migrate_page_notation.py A07电子商务 --apply  # 旧页记法迁移

# 人工审阅删完 md 图文后清理孤儿图片（stdlib only，可直接 python3，不依赖 uv 环境）
# 先看列表（按目录分组 + 页号提示），确认再加 --apply
python3 tools/pptx2md/prune_images.py
python3 tools/pptx2md/prune_images.py --apply

# 改完考点集后把页码引用转成 wikilink（默认 dry-run，先看数量再 --apply）
python3 tools/pptx2md/link_exam_pages.py A07电子商务
python3 tools/pptx2md/link_exam_pages.py A07电子商务 --apply
```

日志目录可用 `COURSE_DOCS_LOG_DIR` 覆盖（默认 `~/tmp/course-docs`）。转换进度汇总发飞书：`python3 ~/feishu/feishu-notify.py --file <txt> --to p2p`。

## 已知坑

- **文字以原图为准**：OCR 与视觉模型混合生成可能有误差；`qwen3:8b` 偶发改字（如 接收→接错），人工润色需抽检；对「发送方/接收方」式 bullet 流程常拒绝转 mermaid（p41/p42 类），视觉提示词后续版本已补（待办）。
- **视觉模型并发 2 路最佳**（实测 7s/图），4 路反而更慢；**文本模型 `qwen3:8b` 必须单路**（`--workers 1` 默认；并发 2 路会把 Windows Ollama/llamacpp 卡死：请求挂起、`/api/ps` 仍显示模型已加载、GPU 空闲，须 `Stop-Process ollama` 后重启 serve）。
- **`qwen3-vl:8b` tag 是 thinking 变体**：`think:false` 不生效、输出被 thinking 吃掉 → 必须指定 `qwen3-vl:8b-instruct-q4_K_M`。
- **图片按 sha1 去重**：多页引用同一张原图会出现相同图片链接（正常）。
- **图片链接目的地必须百分号编码**（`md_url()`，空格→`%20`、`&`→`%26`）：课件名含空格，裸空格会被 CommonMark 在空格处截断，VSCode / Gitea / notes 站预览破图（Typora 宽容会掩盖）；`verify_outputs.py` 拦不合规目的地（尖括号 `<...>` 目的地按 CommonMark 放行裸空格）。
- **页标题统一 `## page N`**（`page` 小写）：旧 `## 第 N 页` 被 `verify_outputs.py` 报 `OLD_PAGE_HEADING` 拦截，迁移跑 `migrate_page_notation.py --apply`；站点目录干扰在上传副本用 `enableToc: false` 处理（见 ADR-0002），不降级页标题。
- **图片行不进文本模型输入**：8b 会丢占位符/搬动位置/编造路径 → `split_images()` 抽图、`reinsert_images()` 锚点回插；护栏（`validate_struct_output()` / `validate_outline()`）不过关回退原文且不写缓存，有失败/拒绝时脚本 exit 1。
- **`RapidOCR` 1.4.4 的 `LoadImage` 对透明通道/调色板不可靠**：RGBA 在非透明区均值 >0 时整幅反相（透明底黑字图 → 0 检出）、P 模式把调色板索引当灰度 → `ocr_input_bytes()` 先把 RGBA/LA/P 合成白底 RGB PNG 再送检（其他模式原样返回不重编码），压缩图与 OCR 共用 `flatten_to_rgb()`；改 OCR 输入或引擎必须升 `OCR_CACHE_VERSION`。
- **`md_links.py` 解析边界**：支持嵌套/转义 alt、引用式定义、HTML `<img src>`；未定义引用 `![x][nope]`、围栏代码块（闭合围栏不得带 info string）、行内代码、前面带奇数反斜杠的 `![` 不计为引用；`http(s)://`、`//`、`data:` 统一算外链。
- **方案对照已做**（2026-12-24，234 图五臂：PP-OCRv5 / PaddleOCR-VL 1.8 / docling / MinerU / marker 均不替换本管线，见 ADR-0001）；源 PPTX 不入本仓（`.gitignore` 排除）。
