#!/usr/bin/env python3
"""清理 images/ 下未被任何 md 引用的孤儿图片（--apply 也会回收 images/ 下已存在的空目录）。

用法: python3 tools/pptx2md/prune_images.py [A07目录] [--md 文件] [--apply | --check]
（仅标准库，可直接 python3 运行，不依赖 uv 环境）

- 引用集始终按 A07 目录下所有 md 计算（--md 只限定检查/删除的图片目录）
- 链接目的地先 unquote 再相对所在 md 解析；外链忽略
- 默认 dry-run 只报告；--apply 才删除（优先 trash-put，否则移入 ~/tmp/quarantine/）
- --check: 全 A07 门禁，存在孤儿时 exit 1；不接受 --md（避免局部假绿）
"""
from __future__ import annotations

import argparse
import re
import shutil
import subprocess
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import unquote

from md_links import extract_images, is_external

PAGE_IN_NAME_RE = re.compile(r'^s(\d+)_\d+\.')


def referenced_images(root: Path) -> set[Path]:
    """收集 root 下所有 md 引用的本地图片（unquote 后相对 md 所在目录解析）。"""
    refs: set[Path] = set()
    for md in sorted(root.rglob('*.md')):
        text = md.read_text(encoding='utf-8')
        for ref in extract_images(text):
            raw = ref.dest.strip()
            if is_external(raw):
                continue
            refs.add((md.parent / unquote(raw)).resolve())
    return refs


def unused_images(root: Path, md_filter: Path | None) -> list[Path]:
    refs = referenced_images(root)
    images = root / 'images'
    if not images.is_dir():
        return []
    if md_filter is not None:
        scope = images / md_filter.stem
        if not scope.is_dir():
            return []
        cands = sorted(p for p in scope.rglob('*') if p.is_file())
    else:
        cands = sorted(p for p in images.rglob('*') if p.is_file())
    return [p for p in cands if p.resolve() not in refs]


def page_hint(p: Path) -> str:
    m = PAGE_IN_NAME_RE.match(p.name)
    if not m:
        return ''
    try:
        return f'page {int(m.group(1))}'
    except ValueError:
        # 超长数字串 int() 会抛 ValueError（Python 3.11 数字长度限制）
        return ''


@dataclass
class RecycleResult:
    trashed: int = 0
    quarantined: int = 0
    failed: int = 0
    quarantine_dir: Path | None = None


def recycle(paths: list[Path], root: Path) -> RecycleResult:
    """回收 paths：优先 trash-put，失败或不可用时移入 ~/tmp/quarantine/<ts>/。"""
    res = RecycleResult()
    trash = shutil.which('trash-put')
    q = Path.home() / 'tmp' / 'quarantine' / f'course-docs-images-{time.strftime("%Y%m%d-%H%M%S")}'
    for p in paths:
        if trash:
            try:
                subprocess.run([trash, str(p)], check=True)
                res.trashed += 1
                continue
            except (subprocess.CalledProcessError, OSError) as exc:
                print(f'warning: trash-put 失败 {p}: {exc}，回退到 quarantine', file=sys.stderr)
        dest = q / p.relative_to(root)
        try:
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(p), str(dest))
            res.quarantined += 1
            res.quarantine_dir = q
        except OSError as exc:
            res.failed += 1
            print(f'warning: 移动失败 {p}: {exc}', file=sys.stderr)
    return res


def collect_empty_dirs(images: Path, scope: Path | None = None) -> list[Path]:
    """images（或 scope）之下的已空目录，自底向上，供回收（不含 images 根）。"""
    base = images if scope is None else scope
    if not base.is_dir():
        return []
    emptied: set[Path] = set()
    ordered: list[Path] = []
    dirs = sorted((p for p in base.rglob('*') if p.is_dir()),
                  key=lambda p: len(p.parts), reverse=True)
    for d in dirs:
        try:
            remaining = [c for c in d.iterdir() if c not in emptied]
        except OSError as exc:
            # 扫描失败不掩盖：报出来并保守跳过（保留该目录）
            print(f'warning: 无法检查目录 {d}: {exc}', file=sys.stderr)
            continue
        if not remaining:
            emptied.add(d)
            ordered.append(d)
    return ordered


def print_report(root: Path, orphans: list[Path]) -> None:
    groups: dict[Path, list[Path]] = {}
    for p in orphans:
        groups.setdefault(p.parent, []).append(p)
    total_kb = sum(p.stat().st_size for p in orphans) / 1024
    print(f'孤儿图片 {len(orphans)} 个，合计 {total_kb:.1f} KB：')
    for parent in sorted(groups):
        files = groups[parent]
        kb = sum(p.stat().st_size for p in files) / 1024
        rel_dir = parent.relative_to(root).as_posix()
        print(f'{rel_dir}/  {len(files)} 个，{kb:.1f} KB')
        for p in files:
            hint = page_hint(p)
            size_kb = p.stat().st_size / 1024
            rel = p.relative_to(root).as_posix()
            print(f"  {rel}  {hint + '  ' if hint else ''}{size_kb:.1f} KB")


def render_recycle(res: RecycleResult, label: str) -> str:
    parts: list[str] = []
    if res.trashed:
        parts.append(f'trash-put 回收 {res.trashed} 个{label}')
    if res.quarantined:
        parts.append(f'{res.quarantined} 个{label}移入 {res.quarantine_dir}')
    if res.failed:
        parts.append(f'{res.failed} 个{label}失败')
    return f'{label}：' + ('；'.join(parts) if parts else '未回收')


def main() -> int:
    ap = argparse.ArgumentParser(description='清理未被 md 引用的孤儿图片')
    ap.add_argument('root', nargs='?',
                    default=str(Path(__file__).resolve().parents[2] / 'A07电子商务'))
    ap.add_argument('--md', help='只检查/删除该 md 对应的 images/<md 名>/ 目录（须在 A07 根内且图片目录存在）')
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument('--apply', action='store_true', help='真正删除孤儿图片')
    mode.add_argument('--check', action='store_true', help='存在孤儿时返回 exit 1（全 A07 门禁，不接受 --md）')
    args = ap.parse_args()
    root = Path(args.root).resolve()
    if not root.is_dir():
        print(f'✘ 目录不存在：{root}', file=sys.stderr)
        return 2
    if args.check and args.md:
        ap.error('--check 是全 A07 门禁，不接受 --md（避免局部假绿）')
    if args.check and not (root / 'images').is_dir():
        print(f'✘ 找不到图片目录：{root}/images，--check 无法判定（fail closed）', file=sys.stderr)
        return 2
    md_filter = None
    if args.md:
        md_filter = Path(args.md).resolve()
        if not md_filter.is_file():
            print(f'✘ 找不到 md：{args.md}', file=sys.stderr)
            return 2
        if not md_filter.is_relative_to(root):
            print(f'✘ md 不在 A07 目录内：{args.md}', file=sys.stderr)
            return 2
        if not (root / 'images' / md_filter.stem).is_dir():
            print(f'✘ 找不到该 md 对应的图片目录：images/{md_filter.stem}/', file=sys.stderr)
            return 2
    orphans = unused_images(root, md_filter)
    if not orphans:
        print('无孤儿图片')
        return 0
    print_report(root, orphans)
    if args.apply:
        res = recycle(orphans, root)
        scope_dir = root / 'images' / md_filter.stem if md_filter is not None else None
        dirs = collect_empty_dirs(root / 'images', scope_dir)
        dres = recycle(dirs, root) if dirs else RecycleResult()
        print(render_recycle(res, '文件'))
        if dirs:
            print(render_recycle(dres, '空目录'))
        return 1 if res.failed or dres.failed else 0
    if args.check:
        print('✘ 存在孤儿图片：确认这些图不再需要后跑 --apply', file=sys.stderr)
        return 1
    print('提示: 确认后加 --apply 删除（优先 trash-put）')
    return 0


if __name__ == '__main__':
    sys.exit(main())
