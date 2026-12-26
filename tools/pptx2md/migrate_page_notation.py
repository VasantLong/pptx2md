#!/usr/bin/env python3
"""把课件 md 的旧页标题 `## 第 N 页` 批量迁移为 `## page N`。

用法: python3 tools/pptx2md/migrate_page_notation.py [A07目录] [--apply]
- 默认 dry-run 只报告；--apply 写回（幂等）
- 跳过围栏代码块（``` / ~~~）里的示例行；保留原行尾（LF/CRLF）
- 仅标准库
"""
from __future__ import annotations

import argparse
import contextlib
import sys
from pathlib import Path

from md_pages import OLD_PAGE_HEADING_LINE_RE, iter_fenced_lines


def convert_text(text: str) -> tuple[str, int]:
    """返回 (迁移后文本, 迁移行数)。"""
    parts = list(iter_fenced_lines(text))
    out: list[str] = []
    changed = 0
    for i, (off, line, is_code) in enumerate(parts):
        next_off = parts[i + 1][0] if i + 1 < len(parts) else len(text)
        raw = text[off:next_off]
        eol = raw[len(line):]
        if not is_code:
            new_line = OLD_PAGE_HEADING_LINE_RE.sub(
                lambda mo: f'## page {int(mo.group(1))}', line
            )
            if new_line != line:
                changed += 1
                out.append(new_line + eol)
                continue
        out.append(raw)
    return ''.join(out), changed


def main() -> int:
    ap = argparse.ArgumentParser(description='把课件 md 的旧页标题迁移为 ## page N')
    ap.add_argument('root', nargs='?',
                    default=str(Path(__file__).resolve().parents[2] / 'A07电子商务'))
    ap.add_argument('--apply', action='store_true', help='写回文件（默认 dry-run）')
    args = ap.parse_args()
    root = Path(args.root).resolve()
    if not root.is_dir():
        print(f'✘ 目录不存在：{root}', file=sys.stderr)
        return 2
    total = 0
    files = 0
    failed = 0
    for md in sorted(root.rglob('*.md')):
        try:
            with md.open(encoding='utf-8', newline='') as f:
                text = f.read()
        except (OSError, UnicodeDecodeError) as exc:
            print(f'✘ 读取失败 {md}: {exc}', file=sys.stderr)
            failed += 1
            continue
        new_text, count = convert_text(text)
        if count == 0:
            continue
        files += 1
        total += count
        print(f'{md.relative_to(root).as_posix()}: {count} 处')
        if args.apply:
            # 原子替换需同文件系统，故临时文件放目标同目录（短生命周期、异常即清）
            tmp = md.with_name(md.name + '.tmp')
            try:
                with tmp.open('w', encoding='utf-8', newline='') as f:
                    f.write(new_text)
                tmp.chmod(md.stat().st_mode & 0o777)
                tmp.replace(md)
            except OSError as exc:
                print(f'✘ 写入失败 {md}: {exc}', file=sys.stderr)
                with contextlib.suppress(OSError):
                    tmp.unlink(missing_ok=True)
                failed += 1
    if total == 0:
        print('无需迁移')
        return 1 if failed else 0
    if args.apply:
        print(f'已写回 {files} 个文件，迁移 {total} 处')
    else:
        print(f'迁移 {total} 处，涉及 {files} 个文件（dry-run，未改文件）')
        print('提示: 确认后加 --apply')
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main())
