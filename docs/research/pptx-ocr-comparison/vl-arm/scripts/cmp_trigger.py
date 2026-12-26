#!/usr/bin/env python3
"""碎片页对照转储：rapidocr+alpha 结构性 need_vl 触发的 37 图，三引擎文本并排。"""
import json, sys
from pathlib import Path

import os

DATA = Path(os.environ.get('PPTX_OCR_DATA') or Path(__file__).resolve().parents[2])
REPO = Path(os.environ.get('PPTX2MD_REPO') or Path(__file__).resolve().parents[5])
BENCH = DATA / 'bench'
OUT = DATA / 'vl-arm'
sys.path.insert(0, str(REPO / 'tools' / 'pptx2md'))
sys.path.insert(0, str(BENCH))
sys.path.insert(0, str(BENCH / 'scripts'))
import pptx2md_final as P  # noqa
from analyze import analyze_one  # noqa

FENCE = chr(96) * 3
man = json.loads((BENCH / 'manifest.json').read_text(encoding='utf-8'))
vl = json.loads((OUT / 'ocr_cache.paddleocr_vl18.json').read_text(encoding='utf-8'))['images']
rap = json.loads((BENCH / 'ocr_cache.rapidocr_alpha.json').read_text(encoding='utf-8'))['images']
qwen = json.loads((REPO / 'tools' / 'pptx2md' / 'vl_cache.json').read_text(encoding='utf-8'))

rows = []
for im in man['images']:
    sha = im['sha']
    r = rap.get(sha)
    if not r:
        continue
    for o in im['occurrences']:
        a = analyze_one(r['lines'], o['slide_chars'])
        if a['need_vl_struct']:
            rows.append((o['stem'], o['slide'], o['key'], sha, im['w'], im['h'], o['slide_chars']))
            break

rows.sort()
lines = []
for stem, slide, key, sha, w, h, sc in rows:
    d = vl.get(sha, {})
    blocks = ['[%s] %s' % (b['label'], b['content']) for b in d.get('blocks', [])]
    rtext = chr(10).join(l['text'] for l in rap[sha]['lines'])
    qtext = (qwen.get(sha) or {}).get('text', '')
    lines.append('## %s page %s (%s) %s %dx%d slide_chars=%d vl_sec=%s\n' % (stem, slide, key, sha[:10], w, h, sc, d.get('sec')))
    lines.append('**VL blocks:**\n' + (chr(10).join(blocks) or '(none)') + '\n')
    lines.append('**VL md:**\n' + FENCE + '\n' + (d.get('md') or '')[:1200] + '\n' + FENCE + '\n')
    lines.append('**qwen3-vl ref:**\n' + FENCE + '\n' + qtext[:800] + '\n' + FENCE + '\n')
    lines.append('**rapidocr+alpha lines:**\n' + FENCE + '\n' + rtext[:800] + '\n' + FENCE + '\n')
    lines.append('---\n')
(OUT / 'cmp_trigger.md').write_text(chr(10).join(lines), encoding='utf-8')
print('wrote', len(rows), 'trigger pages')
