#!/usr/bin/env python3
"""把考点集里的页码引用转成 notes 站可跳转的 wikilink（stdlib only）。

规则：
- 支持显式文件引用（第一章 p56 / 第二章 网络营销-5 p3 / 网络营销-7 p41—46 /
  第五章-1 page 1—6 / 、8 p86—99）与省略文件名的继承引用（p57、page 4、
  表格行），上下文来自同一行最近的文件别名，或标题里的唯一文件别名。
- 标题、正文行里的「文件 + pN / page N + 范围」整体替换为
  [[完整文件名#page N|原文]]；页码范围只锚定起始页，别名保留原文。
- 已存在的 [[...]]、Markdown 链接、行内代码、围栏代码块、p? 占位不动。
- 校验目标文件与起始/结束页标题都存在；有任何解析失败即 fail closed（exit 1，
  --apply 不写文件）；guide 文件不存在 exit 2。
- 默认 dry-run；--apply 写回（幂等）；--check 门禁：有未转换引用 exit 1。
"""
from __future__ import annotations

import argparse
import re
import sys
from dataclasses import dataclass
from pathlib import Path

from md_links import _inline_code_spans
from md_pages import iter_fenced_lines, page_headings

GUIDE_NAME = '考点集中复习与论述题.md'

PROTECT_RE = re.compile(r'\[\[[^\]]*\]\]|!?\[[^\]]*\]\([^)]*\)')
PAGE_REF_RE = re.compile(r'(?<![A-Za-z0-9_])(page[ \t]+|p)(\d+)(?:[ \t]*[—–-][ \t]*(\d+))?')
# A07 课件的短别名：第二章 网络营销-7 里的「、8 p86—99」指 第二章 网络营销-8。
SHORT_NUMERIC_ALIAS_RE = re.compile(r'(?<=[、，,；;])([1-8])(?=[ \t]+p\d)')
SHORT_NUMERIC_ALIAS_FMT = '第二章 网络营销-{}'


@dataclass
class TransformResult:
    text: str
    count: int
    changed_lines: list[int]
    errors: list[str]


def read_text(path: Path) -> str:
    with path.open('r', encoding='utf-8', newline='') as f:
        return f.read()


def write_text(path: Path, text: str) -> None:
    with path.open('w', encoding='utf-8', newline='') as f:
        f.write(text)


def mask_line(line: str) -> str:
    """把受保护片段（wikilink/链接/行内代码）替换成等长 \x00，保持偏移量不变。"""
    spans = [m.span() for m in PROTECT_RE.finditer(line)] + _inline_code_spans(line)
    chars = list(line)
    for start, end in spans:
        for i in range(start, min(end, len(chars))):
            chars[i] = '\x00'
    return ''.join(chars)


def build_aliases(pages: dict[str, set[int]]) -> dict[str, str]:
    candidates: dict[str, set[str]] = {}

    def add(alias: str, stem: str) -> None:
        if alias:
            candidates.setdefault(alias, set()).add(stem)

    for stem in pages:
        add(stem, stem)
        if ' ' in stem:
            chapter, topic = stem.split(' ', 1)
            add(topic, stem)
            if topic.startswith('跨境电子商务-'):
                add(f'{chapter}-{topic.rsplit("-", 1)[1]}', stem)
        if re.fullmatch(r'第[一二三四五六七八九十]+章', stem.split(' ', 1)[0]):
            add(stem.split(' ', 1)[0], stem)
    return {alias: next(iter(stems)) for alias, stems in candidates.items() if len(stems) == 1}


def find_aliases(
    masked: str,
    alias_re: re.Pattern[str],
    aliases: dict[str, str],
    files: dict[str, set[int]],
) -> list[tuple[int, int, str]]:
    hits = [(m.start(), m.end(), aliases[m.group(0)]) for m in alias_re.finditer(masked)]
    for m in SHORT_NUMERIC_ALIAS_RE.finditer(masked):
        stem = SHORT_NUMERIC_ALIAS_FMT.format(m.group(1))
        if stem in files:
            hits.append((m.start(), m.end(), stem))
    hits.sort()
    return hits


def link_page_refs(text: str, files: dict[str, set[int]]) -> TransformResult:
    aliases = build_aliases(files)
    alias_re = re.compile('|'.join(re.escape(a) for a in sorted(aliases, key=len, reverse=True)))

    raw_lines = text.splitlines(keepends=True)
    fenced = list(iter_fenced_lines(text))

    out_lines: list[str] = []
    context: str | None = None
    conversions = 0
    changed_lines: list[int] = []
    errors: list[str] = []

    for idx, ((_off, line, is_code), raw) in enumerate(zip(fenced, raw_lines, strict=True), start=1):
        eol = raw[len(line):]
        if is_code:
            out_lines.append(raw)
            continue
        masked = mask_line(line)
        aliases_here = find_aliases(masked, alias_re, aliases, files)
        tokens = list(PAGE_REF_RE.finditer(masked))
        replacements: list[tuple[int, int, str]] = []
        last_file: str | None = None

        for t in tokens:
            start_no = int(t.group(2))
            end_no = int(t.group(3)) if t.group(3) else None
            prior = [a for a in aliases_here if a[1] <= t.start()]
            span_start = t.start()
            file: str | None = context
            if prior:
                a_start, a_end, a_file = prior[-1]
                file = a_file
                if masked[a_end:t.start()].strip() == '':
                    span_start = a_start
            if file is None:
                errors.append(f'L{idx}: {line[t.start():t.end()]} 无法确定所属课件')
                continue
            if file not in files:
                errors.append(f'L{idx}: {line[t.start():t.end()]} 目标课件不存在：{file}')
                continue
            page_set = files[file]
            missing_pages = [n for n in (start_no, end_no) if n is not None and n not in page_set]
            if missing_pages:
                errors.append(
                    f'L{idx}: {line[t.start():t.end()]} 目标 {file} 缺页 '
                    + '、'.join(str(n) for n in missing_pages)
                )
                continue
            if end_no is not None and end_no < start_no:
                errors.append(f'L{idx}: {line[t.start():t.end()]} 页码范围非法')
                continue
            display = line[span_start:t.end()]
            replacements.append((span_start, t.end(), f'[[{file}#page {start_no}|{display}]]'))
            last_file = file

        if replacements:
            new_line = line
            for start, end, repl in sorted(replacements, reverse=True):
                new_line = new_line[:start] + repl + new_line[end:]
            if new_line != line:
                conversions += len(replacements)
                changed_lines.append(idx)
                out_lines.append(new_line + eol)
            else:
                out_lines.append(raw)
        else:
            out_lines.append(raw)

        if last_file is not None:
            context = last_file
        elif line.lstrip().startswith('#'):
            heading_files = {a[2] for a in aliases_here}
            if len(heading_files) == 1:
                context = next(iter(heading_files))

    return TransformResult(''.join(out_lines), conversions, changed_lines, errors)


def main(argv: list[str] | None = None) -> int:
    default_root = Path(__file__).resolve().parents[2] / 'A07电子商务'
    parser = argparse.ArgumentParser(description='把考点集页码引用转为 wikilink')
    parser.add_argument('root', nargs='?', type=Path, default=default_root, help='A07电子商务 目录')
    parser.add_argument('--apply', action='store_true', help='写回 md（默认 dry-run）')
    parser.add_argument('--check', action='store_true', help='检查是否有未转换引用')
    args = parser.parse_args(argv)
    if args.apply and args.check:
        parser.error('--apply 与 --check 互斥')

    root = args.root
    guide = root / GUIDE_NAME
    if not guide.is_file():
        print(f'找不到考点集：{guide}', file=sys.stderr)
        return 2

    files: dict[str, set[int]] = {}
    for md in sorted(root.glob('*.md')):
        if md.name == GUIDE_NAME:
            continue
        pages = {no for no, _s, _e in page_headings(read_text(md))}
        if pages:
            files[md.stem] = pages
    if not files:
        print(f'{root} 下没有带 ## page N 的课件 md', file=sys.stderr)
        return 2

    result = link_page_refs(read_text(guide), files)
    if result.errors:
        for err in result.errors:
            print(err, file=sys.stderr)
        print(f'共 {len(result.errors)} 处页码引用无法解析，未写文件', file=sys.stderr)
        return 1
    if args.check:
        if result.count:
            print(f'存在 {result.count} 处未转换为 wikilink 的页码引用（{len(result.changed_lines)} 行）；'
                  "跑 python3 tools/pptx2md/link_exam_pages.py --apply")
            return 1
        return 0
    if args.apply:
        if result.count:
            write_text(guide, result.text)
            print(f'已转换 {result.count} 处（{len(result.changed_lines)} 行）')
        else:
            print('无需转换')
        return 0
    if result.count:
        print(f'将转换 {result.count} 处（{len(result.changed_lines)} 行）')
    else:
        print('无需转换')
    return 0


if __name__ == '__main__':
    sys.exit(main())
