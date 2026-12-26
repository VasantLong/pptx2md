#!/usr/bin/env python3
"""验收：每个课件 md 的页数、图片链接是否都能解析、外链检测、空页统计。

用法: python tools/pptx2md/verify_outputs.py [A07目录]
"""
from __future__ import annotations

import re
import sys
from pathlib import Path
from urllib.parse import unquote

from md_links import ImageRef, extract_images, is_external, strip_image_spans
from md_pages import old_page_headings, page_headings

root = (Path(sys.argv[1]) if len(sys.argv) > 1
        else Path(__file__).resolve().parents[2] / 'A07电子商务')
skip = {'电商专业课考前复习与考试说明.md', '电子商务真题_单选判断多选.md'}
bad = 0
for md in sorted(root.glob('*.md')):
    if md.name in skip:
        continue
    text = md.read_text(encoding='utf-8')
    headers = page_headings(text)
    old_headers = old_page_headings(text)
    refs = extract_images(text)
    dests = [r.dest for r in refs]
    # 视觉模型幻觉出来的外部 URL 图片：不是本仓库附件，直接判问题（不按 missing 重复计）
    external = [p for p in dests if is_external(p)]
    local_refs = [r for r in refs if not is_external(r.dest)]
    # CommonMark 链接目的地不能含裸空格 / & / 尖括号 / # / ?；含即会被 VSCode、Gitea 截断破图。
    # 尖括号目的地 <...> 与 HTML src="..." 允许空格，其余禁用字符照查。
    bad_url = [
        r.dest for r in local_refs
        if re.search(r'[<>&#?]', r.dest)
        or (not r.angle and r.kind != 'html' and re.search(r'\s', r.dest))
    ]
    # 目的地是百分号编码的 URL，需 unquote 后再查磁盘是否真有该文件
    missing = [r.dest for r in local_refs if not (root / unquote(r.dest)).exists()]
    empty_pages = 0
    for i, (_no, _line_start, line_end) in enumerate(headers):
        end = headers[i + 1][1] if i + 1 < len(headers) else len(text)
        seg = text[line_end:end]
        seg_refs = [
            ImageRef(r.dest, r.kind, r.angle, r.start - line_end, r.end - line_end)
            for r in refs if line_end <= r.start < end
        ]
        seg = strip_image_spans(seg, seg_refs)
        if not re.sub(r'\s+', '', seg):
            empty_pages += 1
    problems = (([] if not external else [f'EXTERNAL {len(external)}'])
                + ([] if not bad_url else [f'BAD_URL {len(bad_url)}'])
                + ([] if not missing else [f'MISSING {len(missing)}'])
                + ([] if not old_headers else [f'OLD_PAGE_HEADING {len(old_headers)}']))
    status = 'OK' if not problems else ' '.join(problems)
    if problems:
        bad += 1
    print(f'{md.name}: {md.stat().st_size // 1024}KB, pages={len(headers)}, imgs={len(dests)}, '
          f'external={len(external)}, missing={len(missing)}, bad_url={len(bad_url)}, '
          f'empty_pages={empty_pages}, old_page={len(old_headers)}', status)
    for p in external[:5]:
        print('   external:', p)
    for p in bad_url[:5]:
        print('   bad_url:', p)
    for p in missing[:5]:
        print('   missing:', p)
    for off, line in old_headers[:5]:
        lineno = text.count('\n', 0, off) + 1
        print(f'   old_page_heading:{lineno}: {line}')
print('files_with_problems =', bad)
sys.exit(1 if bad else 0)
