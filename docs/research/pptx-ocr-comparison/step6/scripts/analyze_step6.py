#!/usr/bin/env python3
"""步骤6 分析：docling / MinerU / marker 四臂统一对照表。

口径：沿用 bench/analyze.py 与 vl-arm/analyze_vl.py —— norm()/cer() 一致，
文本清洗走主管线 clean_ocr_lines（markdown 行当 OCR 行给 score=1.0）。
参照：qwen3-vl（仓库 vl_cache.json）、rapidocr+alpha（bench/ocr_cache.rapidocr_alpha.json）、
      PaddleOCR-VL 1.8（vl-arm/ocr_cache.paddleocr_vl18.json）。
输出：step6/report_step6.json 与 report_step6.md
"""
import difflib
import json
import re
import statistics
import sys
import unicodedata
from pathlib import Path

import os

DATA = Path(os.environ.get('PPTX_OCR_DATA') or Path(__file__).resolve().parents[2])
REPO = Path(os.environ.get('PPTX2MD_REPO') or Path(__file__).resolve().parents[5])
sys.path.insert(0, str(REPO / 'tools' / 'pptx2md'))
import pptx2md_final as P  # noqa: E402

BENCH = DATA / 'bench'
STEP6 = DATA / 'step6'
VLARM = DATA / 'vl-arm'
VL_CACHE = json.loads((REPO / 'tools' / 'pptx2md' / 'vl_cache.json').read_text(encoding='utf-8'))
PUNCT = re.compile(r'[\s，。、；：,.!?！？\-（）()“”"\'·…—《》<>\[\]【】]')
MD_IMG = re.compile(r'<div[^>]*>.*?</div>|!\[[^\]]*\]\([^)]*\)', re.S)


def norm(text):
    t = unicodedata.normalize('NFKC', text or '')
    return PUNCT.sub('', t).lower()


def cer(ref, hyp):
    if not ref and not hyp:
        return 0.0
    if not ref:
        return 1.0
    return 1 - difflib.SequenceMatcher(None, ref, hyp).ratio()


def ocr_arm_stats(name, recs, man, total_sec=None):
    """recs: {sha: {'md'|'text', 'sec'}} -> 指标 dict。"""
    chars = []
    clean_ratio = []
    frag_ratio = []
    heading = 0
    table = 0
    placeholder = 0
    normed = {}
    for sha, rec in recs.items():
        if rec.get('error'):
            continue
        md = rec.get('md') or rec.get('text') or ''
        text = rec.get('text') or MD_IMG.sub('', md)
        body = MD_IMG.sub('', md)
        n_chars = len(re.sub(r'\s', '', body))
        chars.append(n_chars)
        normed[sha] = norm(body)
        lines = [l.strip('#> -*').strip() for l in md.splitlines() if l.strip()]
        clean_lines = [l for l in lines if len(re.sub(r'\s', '', l)) >= 2]
        if lines:
            clean_ratio.append(len(clean_lines) / len(lines))
        if clean_lines:
            frag = sum(1 for l in clean_lines if len(re.sub(r'\s+', '', l)) <= 6)
            frag_ratio.append(frag / len(clean_lines))
        if re.search(r'^#{1,6} ', md, re.M):
            heading += 1
        if '<table' in md or re.search(r'^\|', md, re.M):
            table += 1
        if '<img' in md or re.search(r'!\[', md):
            placeholder += 1
    n = len(normed)
    secs = [r['sec'] for r in recs.values() if r.get('sec')]
    total_sec = sum(secs) if secs else (total_sec or 0)
    empty_body = sum(1 for v in normed.values() if not v)
    all_diffs = [cer(norm(VL_CACHE[s]['text']), v) for s, v in normed.items()
                 if s in VL_CACHE and VL_CACHE[s].get('text')]
    stats = {
        'coverage': n,
        'empty_body': empty_body,
        'chars_mean': round(statistics.mean(chars), 1) if chars else 0,
        'chars_total': sum(chars),
        'clean_line_ratio': round(statistics.mean(clean_ratio), 3) if clean_ratio else 0,
        'frag_line_ratio': round(statistics.mean(frag_ratio), 3) if frag_ratio else 0,
        'has_heading': heading, 'has_table': table, 'has_placeholder': placeholder,
        'sec_total': round(total_sec, 1) if total_sec else None,
        'sec_mean': round(statistics.mean(secs), 3) if secs else None,
        'sec_median': round(statistics.median(secs), 3) if secs else None,
    }
    # vs qwen3-vl 文本差异率
    qdiffs = [cer(norm(VL_CACHE[s]['text']), v) for s, v in normed.items()
              if s in VL_CACHE and VL_CACHE[s].get('text') and v]
    if qdiffs:
        stats['vs_qwen_cer_mean'] = round(statistics.mean(qdiffs), 3)
        stats['vs_qwen_n'] = len(qdiffs)
    if all_diffs:
        stats['vs_qwen_cer_all'] = round(statistics.mean(all_diffs), 3)
        stats['vs_qwen_all_n'] = len(all_diffs)
    return stats, normed


def main():
    man = json.loads((BENCH / 'manifest.json').read_text(encoding='utf-8'))
    arms = {}
    # 既有臂：rapidocr+alpha / paddleocr-vl18
    ralpha = json.loads((BENCH / 'ocr_cache.rapidocr_alpha.json').read_text(encoding='utf-8'))
    recs = {sha: {'sec': rec.get('sec'), 'text': chr(10).join(P.clean_ocr_lines(rec.get('lines', []))), 'md': ''}
            for sha, rec in ralpha.get('images', ralpha).items()}
    arms['rapidocr_alpha'], _ = ocr_arm_stats('rapidocr_alpha', recs, man)
    vlp = VLARM / 'ocr_cache.paddleocr_vl18.json'
    if vlp.exists():
        d = json.loads(vlp.read_text(encoding='utf-8'))
        recs = {sha: {'sec': r.get('sec'), 'md': r.get('md', ''), 'text': r.get('text', '')}
                for sha, r in d.get('images', {}).items()}
        arms['paddleocr_vl18'], _ = ocr_arm_stats('paddleocr_vl18', recs, man)
    # 步骤6 三臂
    for eng in ['docling', 'mineru', 'marker']:
        p = STEP6 / 'out' / f'{eng}.json'
        if not p.exists():
            continue
        d = json.loads(p.read_text(encoding='utf-8'))
        recs = dict(d.get('images', {}))
        stats, _ = ocr_arm_stats(eng, recs, man, total_sec=d.get('meta', {}).get('total_sec'))
        stats['meta'] = d.get('meta', {})
        arms[eng] = stats

    out = {'sample': 'bench 234 unique images (第一章 + 第二章 网络营销-1)', 'arms': arms}
    (STEP6 / 'report_step6.json').write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding='utf-8')

    rows = [
        ('coverage', '图数'),
        ('chars_mean', '有效字符均值'),
        ('clean_line_ratio', 'clean 行保留占比'),
        ('frag_line_ratio', '碎片行占比(<=6字)'),
        ('has_heading', '含标题图数'),
        ('has_table', '含表格图数'),
        ('has_placeholder', '含<img>占位图数'),
        ('empty_body', '无正文图数'),
        ('vs_qwen_cer_all', 'vs qwen3-vl 差异率(含空=1)'),
        ('vs_qwen_cer_mean', 'vs qwen3-vl 差异率(非空)'),
        ('sec_total', '总耗时(s)'),
        ('sec_median', '单图秒 median'),
    ]
    cols = list(arms.keys())
    lines = ['| 指标 | ' + ' | '.join(cols) + ' |', '| --- | ' + ' | '.join(['---'] * len(cols)) + ' |']
    for k, label in rows:
        lines.append('| ' + label + ' | ' + ' | '.join(str(arms[c].get(k, '-')) for c in cols) + ' |')
    md = '# 步骤 6 对照结果（docling / MinerU / marker）\n\n' + '\n'.join(lines) + '\n'
    (STEP6 / 'report_step6.md').write_text(md, encoding='utf-8')
    print(md)


if __name__ == '__main__':
    main()
