#!/usr/bin/env python3
"""课件 md 页标题解析与围栏行迭代共用模块（stdlib only）。"""
from __future__ import annotations

import re
from collections.abc import Iterator
from pathlib import Path

PAGE_HEADING_LINE_RE = re.compile(r'^## page[ \t]+(\d+).*$')
OLD_PAGE_HEADING_LINE_RE = re.compile(r'^##[ \t]*第[ \t]*(\d+)[ \t]*页')
_FENCE_RE = re.compile(r'^[ \t]{0,3}(`{3,}|~{3,})')


def iter_fenced_lines(text: str) -> Iterator[tuple[int, str, bool]]:
    """逐行产出 (行首绝对偏移, 去换行内容, 是否在围栏代码块内/围栏行本身)。

    围栏闭合要求同字符且长度不短于开启围栏、后接内容只有空白（info string 不算闭合）。
    """
    pos = 0
    in_fence = False
    fence_char = ''
    fence_len = 0
    for raw in text.splitlines(keepends=True):
        line = raw.rstrip('\r\n')
        m = _FENCE_RE.match(line)
        is_fence_line = False
        if m:
            marker = m.group(1)
            rest = line[m.end():]
            if not in_fence:
                in_fence = True
                fence_char = marker[0]
                fence_len = len(marker)
                is_fence_line = True
            elif marker[0] == fence_char and len(marker) >= fence_len and rest.strip() == '':
                in_fence = False
                is_fence_line = True
        yield pos, line, (in_fence or is_fence_line)
        pos += len(raw)


def _safe_int(s: str) -> int | None:
    try:
        return int(s)
    except ValueError:
        return None


def page_headings(text: str) -> list[tuple[int, int, int]]:
    """返回非围栏区的页标题 [(页号, 行首偏移, 行尾偏移)]。"""
    out: list[tuple[int, int, int]] = []
    for off, line, is_code in iter_fenced_lines(text):
        if is_code:
            continue
        m = PAGE_HEADING_LINE_RE.match(line)
        if not m:
            continue
        no = _safe_int(m.group(1))
        if no is not None:
            out.append((no, off, off + len(line)))
    return out


def old_page_headings(text: str) -> list[tuple[int, str]]:
    """返回非围栏区的旧页标题 [(行首偏移, 行文本)]。"""
    out: list[tuple[int, str]] = []
    for off, line, is_code in iter_fenced_lines(text):
        if is_code:
            continue
        if OLD_PAGE_HEADING_LINE_RE.match(line):
            out.append((off, line))
    return out


def iter_pages(text: str) -> Iterator[tuple[int, str]]:
    """按页标题切分，产出 (页号, 该页正文)；围栏代码块里的标题行不算。"""
    headers = page_headings(text)
    for i, (no, _off, line_end) in enumerate(headers):
        end = headers[i + 1][1] if i + 1 < len(headers) else len(text)
        yield no, text[line_end:end]


HANDWRITTEN_MD_PREFIXES = ('电商专业课', '电子商务真题')


def lecture_md_files(root: Path) -> list[Path]:
    """A07 目录下的课件产物 md（排除手写的复习说明 / 真题），按文件名排序。"""
    return sorted(p for p in Path(root).glob('*.md')
                  if not p.name.startswith(HANDWRITTEN_MD_PREFIXES))
