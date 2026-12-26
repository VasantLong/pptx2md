#!/usr/bin/env python3
"""md 产物净化：剥掉视觉模型幻觉出来的外部图片链接 / 占位示意图注记 / VL 转写里的全部图片引用。

pptx2md_final.py 写 md 前调用 strip_external_images()（整页正文）与 strip_all_images()（VL 转写文本）；
verify_outputs.py 与 scripts/check.sh 负责在入库前拦住漏网的。
仅用标准库（不依赖 pptx / OCR 依赖），便于用系统 python3 直接导入测试。
注：按行清理，不跟踪围栏代码块（管线产物只有内联图片，够用）。
"""
from __future__ import annotations

import re
from collections.abc import Callable

from md_links import ImageRef, extract_images, is_external, strip_image_spans

__all__ = ["strip_all_images", "strip_external_images"]

PLACEHOLDER_NOTE_RE = re.compile(r'^\s*（注：[^\n]*示意图[^\n]*）\s*$')
EXTERNAL_DEF_RE = re.compile(
    r'^\s*\[(?:\\.|[^\]\\])+\]:\s*(?:<)?(?:(?:https?:)?//|data:)', re.I
)
# 摘掉图片片段后只剩这些 markdown 标记的行整行丢弃（单字符列表符号 / 有序列表序号 / 空标题 / 空表格行）
_RESIDUE_ONLY_RE = re.compile(r'^\s*(?:[-*+]|\d+[.)]|#+|\|(?:\s*\|)+)\s*$')


def _strip_images(text: str, pred: Callable[[ImageRef], bool]) -> str:
    """按行摘掉 pred 选中的图片引用片段；整行只剩空白/标记符号时整行丢弃。

    行内只摘掉图片片段、保留同行的文字（VL 幻觉外链常嵌在 "- ![图标](url)" 列表项里），
    并折叠摘除后留在行内的多余空格（不动行首缩进）。
    """
    refs = [r for r in extract_images(text) if pred(r)]
    if not refs:
        return text
    lines = text.split('\n')
    starts = []
    pos = 0
    for line in lines:
        starts.append(pos)
        pos += len(line) + 1
    kept = []
    for line, start in zip(lines, starts, strict=True):
        end = start + len(line)
        line_refs = [r for r in refs if start <= r.start < end]
        if line_refs:
            shifted = [
                ImageRef(r.dest, r.kind, r.angle, r.start - start, r.end - start)
                for r in line_refs
            ]
            line = strip_image_spans(line, shifted).rstrip()
            if not line.strip() or _RESIDUE_ONLY_RE.match(line):
                continue
            m = re.match(r'^(\s*)(.*)$', line)
            indent, body = (m.group(1), m.group(2)) if m else ('', line)
            line = indent + re.sub(r'[ \t]{2,}', ' ', body)
        kept.append(line)
    return '\n'.join(kept)


def strip_external_images(text: str) -> str:
    """摘掉外部 URL 图片引用（含列表项/混合行里的片段）与占位示意图注记，其余行原样保留。"""
    text = _strip_images(text, lambda r: is_external(r.dest))
    kept = []
    for line in text.split('\n'):
        if PLACEHOLDER_NOTE_RE.match(line):
            continue
        if EXTERNAL_DEF_RE.match(line):
            continue
        kept.append(line)
    return '\n'.join(kept)


def strip_all_images(text: str) -> str:
    """摘掉文本里所有图片引用（VL 转写文本不该产生图片语法，含幻觉相对链接），保留正文。"""
    return _strip_images(text, lambda r: True)
