# course-docs 术语表（GLOSSARY）

本仓库维护个人课程复习资料：A07 电子商务课件由 `tools/pptx2md/` 管线从 PPTX 转成 Markdown，另有考点集与真题。本文件只定义术语，不含实现规格（管线口径见 `tools/pptx2md/README.md`）。

## Language

**课件 Markdown（Lecture note）**：
一个课件（章/节）一个 md 文件，页标题统一 `## page N`，图片在 `images/<课件名>/`。
_Avoid_：讲义、笔记、ppt 转写稿

**页标题（Page heading）**：
`## page N` 形式的二级标题，N 为 PPT 页码，从 1 起；管线各阶段（结构化、图片回插、考点引用）都以它为分页锚点。
_Avoid_：`## 第 N 页`、slide、h5 页标题

**章节大纲（Outline）**：
课件 md 里的 `## 本章大纲` 段，两级列表带 `（page a–b）`，概览整章结构；不是逐页目录。
_Avoid_：目录、TOC

**考点集（Exam guide）**：
`考点集中复习与论述题.md`：跨课件的考点汇总与论述题框架，含 `## 课件索引`，也是本仓页码引用的唯一来源文件。
_Avoid_：复习说明、考点整理

**真题（Question bank）**：
`电子商务真题_单选判断多选.md`：历年客观题，每题答案行后带 `> **考点**：` 标签，文首有 `## 错题考点分布`。
_Avoid_：题库、题集

**考点标注（Exam tag）**：
真题每题与考点集条目上的短标签（2–8 字，`exam_annotate.py` 生成），把题目对应到考点。
_Avoid_：标签、tag（frontmatter tags 另有所指）

**页码引用（Page reference）**：
考点集里指向某课件某页的写法，统一为 notes 站 wikilink `[[完整文件名#page N|原文别名]]`（`link_exam_pages.py`）；范围只锚起始页。
_Avoid_：链接、引用（泛指）

**孤儿图（Orphan image）**：
`images/` 下未被任何 md 引用的图片，手删 md 图文后产生，由 `prune_images.py` 清理。
_Avoid_：无用图片、残留图

**上传副本（Upload copy）**：
从本仓拷到 minihub notes 站发布的那一份；站点侧调整（如课件条目 frontmatter `enableToc: false`）只写在副本，不回写源文件。
_Avoid_：发布稿、导出、export

**管线阶段（Pipeline stage）**：
课件转换的固定流程：转换（抽框 + OCR + VL）→ 输出净化 → 文本结构化/大纲 → 考点标注 → 链接转换与孤儿图清理。
_Avoid_：流程、步骤（泛指）

**缓存版本（Cache version）**：
每类模型/提示词产物带 `*_CACHE_VERSION`；改提示词或输入口径必须升版本，旧缓存整份作废重算。
_Avoid_：缓存失效、cache key
