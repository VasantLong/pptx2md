#!/usr/bin/env python3
"""版本化 JSON 缓存（stdlib only）：{version, entries}。

版本不符或旧裸 {key: value} 格式整份作废重算；JSON 损坏直接 SystemExit（不静默丢整份缓存）。
pptx2md_final.py 里的 OCR/VL 缓存沿用自带实现，本模块给 qwen3 文本后处理脚本共用。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path


def load_versioned_cache(path, version: int, label: str) -> dict:
    p = Path(path)
    if not p.exists():
        return {}
    try:
        data = json.loads(p.read_text(encoding='utf-8'))
    except (ValueError, OSError) as e:
        raise SystemExit(f'{label} 缓存损坏，无法解析 {p}：{e}（修好或删掉该文件后重跑）') from e
    if not isinstance(data, dict) or data.get('version') != version:
        if data:
            print(f'{label} 缓存版本不符（{p}）：整份作废重算', file=sys.stderr)
        return {}
    entries = data.get('entries')
    return entries if isinstance(entries, dict) else {}


def save_versioned_cache(path, version: int, entries: dict) -> None:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(p.suffix + '.tmp')
    tmp.write_text(json.dumps({'version': version, 'entries': entries}, ensure_ascii=False),
                   encoding='utf-8')
    tmp.replace(p)
