# 0003 考点集页码引用统一转成 notes 站 wikilink（脚本化）

- 日期：2026-12-26
- 状态：已采纳

## 背景

`考点集中复习与论述题.md` 里约 65 处页码引用（`pNN` / `page NN`）在 notes 站不可跳转；大量是省略文件名的上下文简称（如「数字信封」小节的 `（p57、p70）` 指第一章），不能靠全局正则替换。

## 决策

- 目标形态：`[[完整文件名#page N|原文别名]]`（范围只锚起始页），依赖 notes 站 Quartz `wikilinks: true` + 最短路径解析（支持 `[[笔记#小节]]`）。
- 转换由 `tools/pptx2md/link_exam_pages.py` 完成：识别显式文件引用、标题/上一行上下文继承、表格继承、范围与 `、` 并列、短别名（`、8 p86—99`）；跳过已有 wikilink / Markdown 链接 / 行内代码 / 围栏 / `p?`。
- 校验目标课件文件与起止页标题存在；任一失败立即中止（fail closed，exit 1，`--apply` 不写）。
- `--check` 接入 `scripts/check.sh`（1c）：考点集出现未转换引用即红。

## 影响

- 重命名课件文件或删除被引用的 `## page N` 会断链（站点 `disableBrokenWikilinks: true` 会禁用该链接）；改完重跑 `link_exam_pages.py --check`。
- 新增页码引用写法时扩展解析规则并补 `test/link-exam-pages.test.sh` 用例。
- notes 站 `disableBrokenWikilinks: true` 与最短路径解析的实测事实见 KB `~/pi-sync/knowledge-base/personal/数字花园/quartz-wikilink与页内目录.md`。
