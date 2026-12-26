#!/usr/bin/env python3
"""步骤5 分析：PaddleOCR-VL 1.8 臂 vs rapidocr+alpha / qwen3-vl 参照。

统一口径：主管线 clean_ocr_lines / need_vl 启发式；文本归一 norm() 与 cer() 沿用 analyze.py。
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
OUT = DATA / 'vl-arm'
VL_CACHE = json.loads((REPO / 'tools' / 'pptx2md' / 'vl_cache.json').read_text(encoding='utf-8'))
MIN_OCR_CHARS = 10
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


def clean_vl_text(rec):
    """VL blocks -> 纯文本（按读序，block content 以换行连接；去掉 markdown 图片占位）。"""
    txt = rec.get('text') or ''
    if not txt:
        md = MD_IMG.sub('', rec.get('md') or '')
        txt = md
    return txt


def rapid_lines(rec):
    return [l['text'] for l in rec.get('lines', [])] if rec else []


def main():
    man = json.loads((BENCH / 'manifest.json').read_text(encoding='utf-8'))
    vl = json.loads((OUT / 'ocr_cache.paddleocr_vl18.json').read_text(encoding='utf-8'))
    rap = json.loads((BENCH / 'ocr_cache.rapidocr_alpha.json').read_text(encoding='utf-8'))
    qwen = VL_CACHE
    imgs = vl['images']
    print('VL images', len(imgs), 'errors', sum(1 for r in imgs.values() if 'error' in r))
    secs = sorted(r.get('sec', 0) for r in imgs.values())
    print('sec total', round(sum(secs), 1), 'mean', round(statistics.mean(secs), 2),
          'median', round(statistics.median(secs), 2), 'p90', round(secs[int(len(secs) * 0.9) - 1], 2),
          'max', max(secs))

    # per-image stats
    vl_norm = {}
    vl_clean = {}
    info = {}
    for sha, rec in imgs.items():
        txt = clean_vl_text(rec)
        lines = [l for l in txt.split(chr(10)) if l.strip()]
        kept = P.clean_ocr_lines([{'text': l, 'score': 1.0, 'x': 0, 'y': i * 20, 'x1': 0, 'x2': 100,
                                    'y1': i * 20, 'y2': i * 20 + 10}
                                   for i, l in enumerate(lines)]) if lines else []
        # clean_ocr_lines expects dicts with text/score? handle str/fallback
        chars = len(re.sub(r'\s', '', txt))
        n_chars = len(norm(txt))
        vl_norm[sha] = norm(txt)
        info[sha] = {'chars': chars, 'lines': len(lines), 'n_blocks': len(rec.get('blocks', [])),
                     'composite': rec.get('composite'), 'mode': rec.get('mode'), 'sec': rec.get('sec', 0),
                     'md_len': len(rec.get('md', '')), 'clean_lines': len(kept) if isinstance(kept, list) else None}

    # occurrence-level (use manifest occurrences for page context)
    def page_stats(sha, occ):
        d = imgs[sha]
        txt = clean_vl_text(d)
        lines = [l for l in txt.split(chr(10)) if l.strip()]
        lens = [len(re.sub(r'\s+', '', l)) for l in lines]
        frag = sum(1 for x in lens if x <= 6)
        return {'slide': occ['slide'], 'stem': occ['stem'], 'slide_chars': occ['slide_chars'],
                'chars': len(re.sub(r'\s', '', txt)), 'lines': len(lines),
                'frag_ratio': (frag / len(lines)) if lines else 0}

    occs = []
    for im in man['images']:
        if im['sha'] not in imgs:
            continue
        for o in im['occurrences']:
            occs.append(page_stats(im['sha'], o))

    # vs qwen3-vl reference (text parity)
    cers_q = []
    cers_r = []
    both_q = 0
    for sha, rec in imgs.items():
        v = vl_norm[sha]
        q = qwen.get(sha)
        if q and q.get('text'):
            c = cer(norm(q['text']), v)
            cers_q.append(c)
            both_q += 1
        r = rap['images'].get(sha)
        if r:
            rtxt = chr(10).join(rapid_lines(r))
            cers_r.append(cer(norm(rtxt), v))
    print('vs qwen3-vl CER mean', round(statistics.mean(cers_q), 3) if cers_q else None, 'n', both_q)
    print('vs rapidocr_alpha CER mean', round(statistics.mean(cers_r), 3) if cers_r else None, 'n', len(cers_r))

    useful = sum(1 for sha in imgs if info[sha]['chars'] >= MIN_OCR_CHARS)
    empty = [sha for sha in imgs if info[sha]['chars'] < MIN_OCR_CHARS]
    print('VL useful images (>=10 chars)', useful, '/', len(imgs), 'empty/short', len(empty))
    print('composite images', sum(1 for sha in imgs if imgs[sha].get('composite')))
    comp = [sha for sha in imgs if imgs[sha].get('composite')]
    print('composite useful', sum(1 for sha in comp if info[sha]['chars'] >= MIN_OCR_CHARS), '/', len(comp))
    noncomp = [sha for sha in imgs if not imgs[sha].get('composite')]
    print('non-composite useful', sum(1 for sha in noncomp if info[sha]['chars'] >= MIN_OCR_CHARS), '/', len(noncomp))
    frag = [o for o in occs if o['lines'] >= 4]
    print('occurrence frag_ratio>0.4', sum(1 for o in frag if o['frag_ratio'] > 0.4), '/', len(frag))
    print('avg lines/occ', round(statistics.mean([o['lines'] for o in occs]), 1))

    # structural-trigger pages from rapidocr_alpha: how well VL reconstructs them
    sys.path.insert(0, str(BENCH))
    sys.path.insert(0, str(BENCH / 'scripts'))
    from analyze import analyze_one  # noqa: E402
    trig = []
    for im in man['images']:
        r = rap['images'].get(im['sha'])
        if not r:
            continue
        for o in im['occurrences']:
            a = analyze_one(r['lines'], o['slide_chars'])
            if a['need_vl_struct']:
                trig.append((im['sha'], o['stem'], o['slide']))
    trig_shas = sorted({t[0] for t in trig})
    print('rapidocr_alpha structural trigger images', len(trig_shas), 'pages', len({(t[1], t[2]) for t in trig}))
    trig_vl = [(sha, info[sha]['chars'], info[sha]['lines']) for sha in trig_shas]
    print('VL text on trigger images: >=10 chars', sum(1 for _, c, _ in trig_vl if c >= 10), '/', len(trig_vl),
          'avg chars', round(statistics.mean([c for _, c, _ in trig_vl]), 1))
    # trigger images also in qwen ref
    tq = [cer(norm(qwen[sha]['text']), vl_norm[sha]) for sha in trig_shas if sha in qwen and qwen[sha].get('text')]
    tr = [cer(norm(chr(10).join(rapid_lines(rap['images'][sha]))), vl_norm[sha]) for sha in trig_shas if sha in rap['images']]
    print('trigger imgs: VL vs qwen CER', round(statistics.mean(tq), 3) if tq else None, 'n', len(tq),
          '| VL vs rapid_alpha CER', round(statistics.mean(tr), 3) if tr else None, 'n', len(tr))

    # markdown structure
    md = [rec.get('md', '') for rec in imgs.values()]
    print('md headings(###)', sum(1 for m in md if '###' in m), 'tables(<table>)', sum(1 for m in md if '<table' in m),
          'img placeholders', sum(1 for m in md if '<img' in m))

    out = {'vl_sec': {'total': round(sum(secs), 1), 'mean': round(statistics.mean(secs), 2),
                      'median': round(statistics.median(secs), 2), 'max': max(secs), 'n': len(secs)},
           'vs_qwen_cer': round(statistics.mean(cers_q), 3) if cers_q else None,
           'vs_rapid_cer': round(statistics.mean(cers_r), 3) if cers_r else None,
           'useful': useful, 'of': len(imgs), 'empty': empty,
           'trigger': {'images': len(trig_shas), 'vl_useful': sum(1 for _, c, _ in trig_vl if c >= 10),
                       'vl_vs_qwen_cer': round(statistics.mean(tq), 3) if tq else None,
                       'vl_vs_rapid_cer': round(statistics.mean(tr), 3) if tr else None},
           'per_image': info}
    (OUT / 'report_vl.json').write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding='utf-8')
    print('wrote report_vl.json')


if __name__ == '__main__':
    main()
