#!/usr/bin/env python3
"""启发式检测连续页共享的课件大标题（共享大标题 / 章节分组，stdlib only）。

用法: python3 tools/pptx2md/outline_pages.py [A07目录] [--md 文件] [--json]
规则：每页取第一条非空、非图片、非围栏代码的正文行作为标题候选；
过滤 >24 字、含句读标点、列表/编号/标题/HTML 开头的行；
文档顺序上相邻页的标题归一化后相同且累计 >=2 页 → 输出 page a-b: 标题。
仅报告不修改 md；课件版式不规整时可能漏检（可人工补）。
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

from md_pages import iter_fenced_lines, iter_pages

MAX_TITLE_LEN = 24
_BULLET_RE = re.compile(r'^(?:[-*+>|#]+|\d+[.)、])\s*')
_PUNCT_RE = re.compile(r'[。，,.;；：:!?？]')


def _first_text_line(body: str) -> str | None:
    for _off, raw, is_code in iter_fenced_lines(body):
        line = raw.strip()
        if not line or is_code:
            continue
        if line.startswith('![') or line.lower().startswith('<img'):
            continue
        return line
    return None


def normalize_title(s: str) -> str:
    return re.sub(r'\s+', ' ', s).strip()


def is_title(s: str) -> bool:
    if not s or len(s) > MAX_TITLE_LEN:
        return False
    if _BULLET_RE.match(s) or _PUNCT_RE.search(s):
        return False
    return not s.startswith(('`', '!', '<'))


def title_runs(text: str) -> list[dict]:
    """返回相邻页共享标题的 run：{'title', 'start', 'end', 'pages'}。"""
    runs: list[dict] = []
    cur: dict | None = None
    for pg, body in iter_pages(text):
        cand = _first_text_line(body)
        norm = normalize_title(cand) if cand else ''
        title = norm if is_title(norm) else None
        if title and cur and cur['title'] == title:
            cur['end'] = pg
            cur['pages'].append(pg)
        else:
            if cur and len(cur['pages']) >= 2:
                runs.append(cur)
            cur = {'title': title, 'start': pg, 'end': pg, 'pages': [pg]} if title else None
    if cur and len(cur['pages']) >= 2:
        runs.append(cur)
    return runs


def main() -> int:
    ap = argparse.ArgumentParser(description='检测连续页共享的课件大标题')
    ap.add_argument('root', nargs='?',
                    default=str(Path(__file__).resolve().parents[2] / 'A07电子商务'))
    ap.add_argument('--md', help='只检查指定 md（须在 root 内）')
    ap.add_argument('--json', action='store_true', help='输出 JSON')
    args = ap.parse_args()
    root = Path(args.root).resolve()
    if not root.is_dir():
        print(f'✘ 目录不存在：{root}', file=sys.stderr)
        return 2
    if args.md:
        md_path = Path(args.md).resolve()
        if not md_path.is_file():
            print(f'✘ 找不到 md：{args.md}', file=sys.stderr)
            return 2
        if not md_path.is_relative_to(root):
            print(f'✘ md 不在目录内：{args.md}', file=sys.stderr)
            return 2
        targets = [md_path]
    else:
        targets = sorted(root.rglob('*.md'))
    result: dict[str, list[dict]] = {}
    failed = False
    for md in targets:
        try:
            text = md.read_text(encoding='utf-8')
        except (OSError, UnicodeDecodeError) as exc:
            print(f'✘ 读取失败 {md}: {exc}', file=sys.stderr)
            failed = True
            continue
        runs = title_runs(text)
        if runs:
            key = md.relative_to(root).as_posix()
            result[key] = [
                {'title': r['title'], 'start': r['start'], 'end': r['end']} for r in runs
            ]
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 1 if failed else 0
    for name, runs in result.items():
        print(name)
        for r in runs:
            span = f"page {r['start']}-{r['end']}" if r['start'] != r['end'] else f"page {r['start']}"
            print(f"  {span}: {r['title']}")
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main())
