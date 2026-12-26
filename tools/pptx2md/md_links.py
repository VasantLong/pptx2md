#!/usr/bin/env python3
"""课件 md 图片引用解析（verify_outputs / prune_images / md_sanitize 共用）。

仅用标准库（不依赖 pptx / OCR 依赖），避免各脚本各自写正则漂移。
支持的图片写法：
- 内联：![alt](dest)、![alt](dest "title")、![alt](<dest with space> "title")
  - alt 可含嵌套方括号与反斜杠转义，如 ![图1 [重要]](...)
- 引用式：![alt][label]、![alt][]、![label] + 文件内定义 [label]: dest "title"
- HTML：<img src="..."> / <img src='...'> / <img src=...>
- 忽略：围栏代码块（``` / ~~~，闭合围栏不得带 info string）内的示例、
  行内代码 `...` 内的示例、前面带奇数反斜杠的感叹号图片语法
- 未解析到定义的引用式/快捷引用不计入
"""
from __future__ import annotations

import re
from dataclasses import dataclass

from md_pages import iter_fenced_lines

__all__ = [
    "ImageRef",
    "extract_images",
    "is_external",
    "is_standalone_image_line",
    "strip_image_spans",
    "unescape_md",
]

_STANDALONE_IMAGE_RE = re.compile(
    r"^[ \t]*(?:!\[[^\n\]]*\]\([^\n()]*\)|<img\b[^\n>]*>)[ \t]*$", re.I
)


def is_standalone_image_line(line: str) -> bool:
    """整行只有一个图片引用（内联 markdown 或 <img ...>）——管线产物里的图片行判定。"""
    return bool(_STANDALONE_IMAGE_RE.match(line))

_DEF_RE = re.compile(
    r"^[ \t]{0,3}\[((?:\\.|[^\]\\])+)\]:[ \t]*(?:<([^>\n]*)>|(\S+))"
    r"(?:[ \t]+(?:\"[^\"]*\"|'[^']*'|\([^)]*\)))?[ \t]*$"
)
_HTML_IMG_RE = re.compile(r"<img\b[^>]*>", re.I)
_HTML_SRC_RE = re.compile(
    r"""(?<![-.\w])src\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s"'=<>`]+))""", re.I
)
_ESCAPE_RE = re.compile(r"\\([!\"#$%&'()*+,\-./:;<=>?@\[\]^_`{|}~\\])")
_EXTERNAL_RE = re.compile(r"(?:https?:)?//|data:", re.I)


def unescape_md(s: str) -> str:
    """还原 CommonMark 反斜杠转义（仅标点，\\ 本身也算）。"""
    return _ESCAPE_RE.sub(r"\1", s)


def is_external(dest: str) -> bool:
    """是否非本地附件目的地：http(s)://、协议相对 //、data: URI。"""
    return bool(_EXTERNAL_RE.match(dest.strip()))


@dataclass(frozen=True)
class ImageRef:
    dest: str
    kind: str  # inline | reference | html
    angle: bool  # 内联目的地是否用尖括号包裹（HTML img 恒为 False）
    start: int
    end: int


def _normalize_label(label: str) -> str:
    return re.sub(r"\s+", " ", label.strip()).casefold()


def _parse_brackets(line: str, start: int):
    """line[start] == '['；按嵌套方括号 + 反斜杠转义找闭括号，返回 (内容, 闭括号后下标)。"""
    k = start
    depth = 0
    while k < len(line):
        c = line[k]
        if c == "\\" and k + 1 < len(line):
            k += 2
            continue
        if c == "[":
            depth += 1
        elif c == "]":
            depth -= 1
            if depth == 0:
                return line[start + 1 : k], k + 1
        k += 1
    return None


def _parse_alt(line: str, start: int):
    """line[start:start+2] == '!['；返回 (alt, 闭括号后下标) 或 None。"""
    return _parse_brackets(line, start + 1)


def _inline_code_spans(line: str) -> list[tuple[int, int]]:
    """行内代码 `...` 的 [start, end) 区间。"""
    spans: list[tuple[int, int]] = []
    i = 0
    n = len(line)
    while i < n:
        if line[i] != "`":
            i += 1
            continue
        j = i
        while j < n and line[j] == "`":
            j += 1
        run = line[i:j]
        k = line.find(run, j)
        if k == -1:
            i = j
            continue
        spans.append((i, k + len(run)))
        i = k + len(run)
    return spans


def _in_spans(idx: int, spans: list[tuple[int, int]]) -> bool:
    return any(s <= idx < e for s, e in spans)


def _preceded_by_odd_backslashes(line: str, idx: int) -> bool:
    count = 0
    k = idx - 1
    while k >= 0 and line[k] == "\\":
        count += 1
        k -= 1
    return count % 2 == 1


def _parse_title(line: str, k: int):
    """若 k 处是标题起始引号/括号，返回标题结束后的下标；否则 None。"""
    close = {'"': '"', "'": "'", "(": ")"}[line[k]]
    j = k + 1
    while j < len(line):
        c = line[j]
        if c == "\\" and j + 1 < len(line):
            j += 2
            continue
        if c == close:
            return j + 1
        j += 1
    return None


def _parse_inline(line: str, start: int):
    """line[start] == '('；成功返回 (dest, angle, end) 或 None。"""
    k = start + 1
    while k < len(line) and line[k] in " \t":
        k += 1
    if k >= len(line):
        return None
    if line[k] == "<":
        angle = True
        k += 1
        buf = []
        while k < len(line):
            c = line[k]
            if c == "\\" and k + 1 < len(line):
                buf.append(line[k : k + 2])
                k += 2
                continue
            if c == ">":
                k += 1
                break
            if c == "<":
                return None
            buf.append(c)
            k += 1
        else:
            return None
        dest = unescape_md("".join(buf))
    else:
        angle = False
        buf = []
        depth = 0
        while k < len(line):
            c = line[k]
            if c == "\\" and k + 1 < len(line):
                buf.append(line[k : k + 2])
                k += 2
                continue
            if c == "(":
                depth += 1
            elif c == ")":
                if depth == 0:
                    break
                depth -= 1
            elif c in " \t":
                break
            buf.append(c)
            k += 1
        if depth != 0:
            return None
        dest = unescape_md("".join(buf))
    wk = k
    while wk < len(line) and line[wk] in " \t":
        wk += 1
    if wk < len(line) and line[wk] in "\"'(":
        after_title = _parse_title(line, wk)
        if after_title is None:
            return None
        k = after_title
        while k < len(line) and line[k] in " \t":
            k += 1
    if k < len(line) and line[k] == ")":
        return dest, angle, k + 1
    return None


def extract_images(text: str) -> list[ImageRef]:
    """按出现顺序返回所有图片引用；未解析到定义的引用式图片不计入。"""
    defs: dict[str, tuple[str, bool]] = {}
    for _pos, line, is_code in iter_fenced_lines(text):
        if is_code:
            continue
        m = _DEF_RE.match(line)
        if not m:
            continue
        label = _normalize_label(unescape_md(m.group(1)))
        if m.group(2) is not None:
            dest, angle = unescape_md(m.group(2)), True
        else:
            dest, angle = unescape_md(m.group(3)), False
        defs.setdefault(label, (dest, angle))

    refs: list[ImageRef] = []
    pending: list[tuple[str, int, int]] = []
    for line_start, line, is_code in iter_fenced_lines(text):
        if is_code:
            continue
        code_spans = _inline_code_spans(line)
        i = 0
        while True:
            idx = line.find("![", i)
            if idx == -1:
                break
            if _preceded_by_odd_backslashes(line, idx):
                i = idx + 2
                continue
            if _in_spans(idx, code_spans):
                i = idx + 2
                continue
            parsed = _parse_alt(line, idx)
            if parsed is None:
                i = idx + 2
                continue
            alt, after = parsed
            if after < len(line) and line[after] == "(":
                tail = _parse_inline(line, after)
                if tail is None:
                    i = idx + 2
                    continue
                dest, angle, end_col = tail
                refs.append(
                    ImageRef(dest, "inline", angle, line_start + idx, line_start + end_col)
                )
                i = end_col
                continue
            if after < len(line) and line[after] == "[":
                bracketed = _parse_brackets(line, after)
                if bracketed is not None:
                    content, after_ref = bracketed
                    label = content if content.strip() else alt
                    pending.append(
                        (
                            _normalize_label(unescape_md(label)),
                            line_start + idx,
                            line_start + after_ref,
                        )
                    )
                    i = after_ref
                    continue
            pending.append(
                (
                    _normalize_label(unescape_md(alt)),
                    line_start + idx,
                    line_start + after,
                )
            )
            i = after
        for m in _HTML_IMG_RE.finditer(line):
            if _in_spans(m.start(), code_spans):
                continue
            sm = _HTML_SRC_RE.search(m.group(0))
            if not sm:
                continue
            dest = sm.group(1) or sm.group(2) or sm.group(3)
            if not dest:
                continue
            refs.append(
                ImageRef(
                    unescape_md(dest),
                    "html",
                    False,
                    line_start + m.start(),
                    line_start + m.end(),
                )
            )
    for label, start, end in pending:
        if label in defs:
            dest, angle = defs[label]
            refs.append(ImageRef(dest, "reference", angle, start, end))
    refs.sort(key=lambda r: (r.start, r.end))
    out: list[ImageRef] = []
    last_end = -1
    for r in refs:
        if r.start < last_end:
            continue
        out.append(r)
        last_end = r.end
    return out


def strip_image_spans(text: str, refs: list[ImageRef] | None = None) -> str:
    """去掉图片引用片段（空页判定 / 净化用）。

    refs 的偏移必须相对同一份 text（默认现算）；extract_images 保证互不重叠。
    """
    if refs is None:
        refs = extract_images(text)
    for r in sorted(refs, key=lambda r: r.start, reverse=True):
        text = text[: r.start] + text[r.end :]
    return text
