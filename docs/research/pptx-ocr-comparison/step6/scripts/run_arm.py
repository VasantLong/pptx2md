#!/usr/bin/env python3
"""步骤6：docling / MinerU / marker 整页解析对照臂（同步骤1样本 234 图）。

用法: python run_arm.py <docling|mineru|marker> [--limit N]
输入: ~/tmp/course-docs/bench/manifest.json（234 唯一图）
预处理: RGBA/LA/P 合成白底 -> step6/prep/<sha>.png（非透明图用 blobs 原文件）
产出: step6/out/<engine>.json {meta: {...}, images: {sha: {sec, md, text, error?}}}
断点续跑: docling 逐图已存在 sha 跳过；mineru/marker 批量臂整批跑完再落盘。
强制 CPU（不抢 Ollama 显存）: 由外层环境 CUDA_VISIBLE_DEVICES="" 控制。
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

from PIL import Image

import os

DATA = Path(os.environ.get('PPTX_OCR_DATA') or Path(__file__).resolve().parents[2])
BENCH = DATA / 'bench'
OUT = DATA / 'step6'
PREP = OUT / 'prep'
RESULT = OUT / 'out'
FLATTEN = ('RGBA', 'LA', 'P')


def load_manifest():
    return json.loads((BENCH / 'manifest.json').read_text(encoding='utf-8'))


def prep_inputs(man, limit=None):
    """生成统一输入文件: 返回 [(sha, input_path)]；透明图先白底合成。"""
    PREP.mkdir(parents=True, exist_ok=True)
    items = []
    for im in man['images']:
        sha = im['sha']
        blob = BENCH / im['file']
        out = PREP / (sha + '.png')
        if not out.exists():
            with Image.open(blob) as pim:
                if pim.mode in FLATTEN:
                    rgba = pim.convert('RGBA')
                    bg = Image.new('RGB', rgba.size, (255, 255, 255))
                    bg.paste(rgba, mask=rgba.split()[-1])
                    bg.save(out)
                else:
                    # 非透明图直接用原 blob 路径，避免无谓转码
                    if pim.mode != 'RGB':
                        pim.convert('RGB').save(out)
                    else:
                        out = blob
        items.append((sha, out))
        if limit and len(items) >= limit:
            break
    return items


def save_json(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix('.tmp')
    tmp.write_text(json.dumps(obj, ensure_ascii=False), encoding='utf-8')
    tmp.replace(path)


def load_cache(path, meta):
    if path.exists():
        data = json.loads(path.read_text(encoding='utf-8'))
        data.setdefault('meta', meta)
        data.setdefault('images', {})
        return data
    return {'meta': meta, 'images': {}}


def norm_text(text):
    return text or ''


def run_docling(items, cache, cache_path):
    import docling
    from docling.document_converter import DocumentConverter
    cache['meta']['version'] = getattr(docling, '__version__', 'unknown')
    conv = DocumentConverter()
    for i, (sha, inp) in enumerate(items, 1):
        if sha in cache['images']:
            continue
        t = time.time()
        try:
            res = conv.convert(str(inp))
            doc = res.document
            md = doc.export_to_markdown()
            try:
                text = doc.export_to_text()
            except Exception:
                text = md
            cache['images'][sha] = {'sec': round(time.time() - t, 2), 'md': md, 'text': text}
        except Exception as e:
            cache['images'][sha] = {'sec': round(time.time() - t, 2), 'error': f'{type(e).__name__}: {e}'}
        if i % 5 == 0 or i == len(items):
            save_json(cache_path, cache)
            print(f'docling {i}/{len(items)}', flush=True)
    save_json(cache_path, cache)


def collect_md(raw_out, shas):
    """把批量 CLI 输出目录映射回 sha -> md 文本。"""
    found = {}
    for md in raw_out.rglob('*.md'):
        stem = md.stem
        for sha in shas:
            if stem == sha or md.parent.name == sha or sha in md.parts:
                found[sha] = md.read_text(encoding='utf-8', errors='replace')
                break
    return found


def run_batch_cli(engine, cmd, items, cache, cache_path, raw_name):
    raw_out = OUT / raw_name
    if raw_out.exists():
        shutil.rmtree(raw_out)
    raw_out.mkdir(parents=True, exist_ok=True)
    work_in = OUT / (raw_name + '_in')
    if work_in.exists():
        shutil.rmtree(work_in)
    work_in.mkdir(parents=True, exist_ok=True)
    shas = []
    for sha, inp in items:
        shas.append(sha)
        # 统一文件名为 <sha>.<ext>，便于回收结果映射
        dst = work_in / (sha + inp.suffix)
        os.symlink(inp, dst)
    env = dict(os.environ)
    env['CUDA_VISIBLE_DEVICES'] = ''
    env.setdefault('HF_HOME', str(OUT / 'hf-cache'))
    t = time.time()
    cmd = [c.replace('{IN}', str(work_in)).replace('{OUT}', str(raw_out)) for c in cmd]
    print('RUN', ' '.join(cmd), flush=True)
    p = subprocess.run(cmd, env=env)
    wall = round(time.time() - t, 1)
    found = collect_md(raw_out, shas)
    cache['meta']['total_sec'] = wall
    cache['meta']['returncode'] = p.returncode
    for sha in shas:
        if sha in found:
            md = found[sha]
            cache['images'][sha] = {'sec': None, 'md': md, 'text': md}
        else:
            cache['images'][sha] = {'sec': None, 'error': 'no output md'}
    save_json(cache_path, cache)
    print(f'{engine} done wall={wall}s mapped={len(found)}/{len(shas)} rc={p.returncode}', flush=True)
    if p.returncode != 0:
        sys.exit(p.returncode)


def run_mineru(items, cache, cache_path, tier='flash'):
    import mineru
    from mineru.parser.mineru_parser import MinerUParser
    cache['meta']['version'] = getattr(mineru, '__version__', 'unknown')
    cache['meta']['tier'] = tier
    parser = MinerUParser(tier=tier)
    for i, (sha, inp) in enumerate(items, 1):
        if sha in cache['images'] and not cache['images'][sha].get('error'):
            continue
        t = time.time()
        try:
            res = parser.parse(str(inp))
            md = res.markdown()
            cache['images'][sha] = {'sec': round(time.time() - t, 2), 'md': md, 'text': md}
        except Exception as e:
            cache['images'][sha] = {'sec': round(time.time() - t, 2), 'error': f'{type(e).__name__}: {e}'}
        if i % 5 == 0 or i == len(items):
            save_json(cache_path, cache)
            print(f'mineru {i}/{len(items)}', flush=True)
    save_json(cache_path, cache)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('engine', choices=['docling', 'mineru', 'marker'])
    ap.add_argument('--limit', type=int, default=0)
    ap.add_argument('--tier', default='flash')
    args = ap.parse_args()
    RESULT.mkdir(parents=True, exist_ok=True)
    man = load_manifest()
    items = prep_inputs(man, args.limit or None)
    cache_path = RESULT / f'{args.engine}.json'
    meta = {'engine': args.engine, 'n_images': len(items), 'alpha_composite': True,
            'input': 'bench/manifest.json', 'device': 'cpu'}
    cache = load_cache(cache_path, meta)
    if args.engine == 'docling':
        run_docling(items, cache, cache_path)
    elif args.engine == 'mineru':
        run_mineru(items, cache, cache_path, tier=args.tier)
    else:
        run_batch_cli('marker',
                      ['marker', '{IN}', '--output_dir', '{OUT}', '--workers', '2', '--mode', 'fast'],
                      items, cache, cache_path, 'raw_marker')


if __name__ == '__main__':
    main()
