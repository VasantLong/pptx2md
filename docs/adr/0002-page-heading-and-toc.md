# 0002 页标题保持 `## page N`，站点目录在上传副本关闭

- 日期：2026-12-26
- 状态：已采纳

## 背景

课件 md 每页一个 `## page N`（单文件 40–130 个 h2），notes 站（Quartz）右侧目录默认 `maxDepth: 3` 会把所有页标题展开，干扰阅读。曾考虑把 page 标题降级为 h5 或更小。

## 决策

- **源文件**页标题保持 `## page N`：`verify_outputs.py`、`md_pages.py`、`migrate_page_notation.py`、`test/page-notation.test.sh` 都以它为分页锚点。
- **站点侧**在**上传副本**给课件条目加 frontmatter `enableToc: false`（Quartz `@quartz-community/table-of-contents` 支持按页覆盖），右侧目录不渲染，只留人工写的 `## 本章大纲`。
- 不降级为 h5/h6：h5 只隐藏 page 标题本身，页内 `###` 仍会进目录；且跳过 h4 触发 markdownlint MD001，并把页记法维护面放大到脚本 + 测试。

## 影响

- 上传副本与源文件允许 metadata 差异；调整只写副本，不回写仓库。
- 若将来需要页级导航，先确认 minihub notes 站 `quartz.config.yaml` 的 TOC `maxDepth` 再定。
- notes 站 wikilink / 目录配置的实测事实见 KB `~/pi-sync/knowledge-base/personal/数字花园/quartz-wikilink与页内目录.md`。
