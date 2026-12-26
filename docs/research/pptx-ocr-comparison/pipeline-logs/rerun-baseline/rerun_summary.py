#!/usr/bin/env python3
"""对比重跑前后 reports：kept/dropped/vl、type 分布、mermaid 块数、vl_failed/vl_rejected/ocr_only、页数。"""
import json, re, sys
from pathlib import Path

import os

DATA = Path(os.environ.get('PPTX_OCR_DATA') or Path(__file__).resolve().parents[2])
REPO = Path(os.environ.get('PPTX2MD_REPO') or Path(__file__).resolve().parents[5])
BASE = DATA / 'pipeline-logs' / 'rerun-baseline' / 'reports-before' / 'reports'
CUR = REPO / 'tools/pptx2md/reports'

def load_all(d):
    out = {}
    for p in sorted(d.glob('*.json')):
        try:
            out[p.stem.replace('.report', '')] = json.loads(p.read_text(encoding='utf-8'))
        except Exception as e:
            out[p.stem] = {'_err': str(e)}
    return out

before = load_all(BASE)
cur = load_all(CUR)

def fenced_mermaid(md_text):
    return len(re.findall(r'^```mermaid\b', md_text, re.M))

tot = {'b_kept': 0, 'b_drop': 0, 'b_vl': 0, 'c_kept': 0, 'c_drop': 0, 'c_vl': 0,
       'vl_failed': 0, 'vl_rej': 0, 'ocr_only': 0}
print(f"{'课件':<28} {'kept前→后':>12} {'drop前→后':>11} {'vl前→后':>10} {'failed':>6} {'rej':>4} {'ocr':>4} {'mermaid':>7}")
for name in sorted(set(before) | set(cur)):
    b = before.get(name, {}); c = cur.get(name, {})
    bk, bd, bv = len(b.get('kept', [])), len(b.get('dropped', [])), len(b.get('vl_used', []))
    ck, cd, cv = len(c.get('kept', [])), len(c.get('dropped', [])), len(c.get('vl_used', []))
    vf, vr, oo = len(c.get('vl_failed', [])), len(c.get('vl_rejected', [])), len(c.get('ocr_only', []))
    md = REPO / 'A07电子商务' / (name + '.md')
    mm = fenced_mermaid(md.read_text(encoding='utf-8')) if md.exists() else -1
    tot['b_kept'] += bk; tot['b_drop'] += bd; tot['b_vl'] += bv
    tot['c_kept'] += ck; tot['c_drop'] += cd; tot['c_vl'] += cv
    tot['vl_failed'] += vf; tot['vl_rej'] += vr; tot['ocr_only'] += oo
    print(f'{name:<28} {bk:>5}→{ck:<6} {bd:>4}→{cd:<5} {bv:>4}→{cv:<5} {vf:>6} {vr:>4} {oo:>4} {mm:>7}')
print('-' * 100)
print('合计:', 'kept %d→%d' % (tot['b_kept'], tot['c_kept']), 'drop %d→%d' % (tot['b_drop'], tot['c_drop']),
      'vl %d→%d' % (tot['b_vl'], tot['c_vl']), 'vl_failed=%d vl_rejected=%d ocr_only=%d' % (tot['vl_failed'], tot['vl_rej'], tot['ocr_only']))
from collections import Counter
tc = Counter(); sig = Counter()
for c in cur.values():
    for k in c.get('kept', []):
        tc[k.get('type', '?')] += 1
        for s in k.get('layout_signals', []) or []:
            sig[s] += 1
print('type 分布:', dict(tc))
print('layout_signals 命中:', dict(sig))
failed = [(n, x) for n, c in cur.items() for x in c.get('vl_failed', [])]
if failed:
    print('vl_failed 明细（前 10）:')
    for n, x in failed[:10]:
        print(' ', n, x)
