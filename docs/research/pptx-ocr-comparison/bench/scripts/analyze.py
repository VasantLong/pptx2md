#!/usr/bin/env python3
"""步骤2/3 分析：各 OCR 引擎统一走主管线 clean_ocr_lines + need_vl 判定，出对照表。

指标：
  - 耗时：秒/图（mean / median / p90 / total）
  - 噪声：raw 行数、clean 后行数、被 clean 丢掉的行占比、clean 后仍碎的行（<=6 字）占比、
          raw 低置信行占比（score<0.88）
  - 效果：有效字符（clean 后，管线口径）、kept/dropped 出现次数、need_vl 命中次数/页数
  - 相对参考：vs RapidOCR(v4) 字符差异率；vs vl_cache(qwen3-vl) 文本差异率（有 VL 参照的图）
  - 一致性：RapidOCR 口径复算是否与仓库 reports/*.report.json 对上（基线校验）
"""
import difflib
import json
import statistics
import sys
import unicodedata
from pathlib import Path
import re

import os

DATA = Path(os.environ.get('PPTX_OCR_DATA') or Path(__file__).resolve().parents[2])
REPO = Path(os.environ.get('PPTX2MD_REPO') or Path(__file__).resolve().parents[5])
sys.path.insert(0, str(REPO / 'tools' / 'pptx2md'))
import pptx2md_final as P  # noqa: E402

OUT = DATA / 'bench'
VL_CACHE = json.loads((REPO / 'tools' / 'pptx2md' / 'vl_cache.json').read_text(encoding='utf-8'))
MIN_OCR_CHARS = 10
PUNCT = re.compile(r'[\s，。、；：,.!?！？\-（）()“”"\'·…—《》<>\[\]【】]')


def norm(text):
    t = unicodedata.normalize('NFKC', text or '')
    return PUNCT.sub('', t).lower()


def cer(ref, hyp):
    if not ref and not hyp:
        return 0.0
    if not ref:
        return 1.0
    return 1 - difflib.SequenceMatcher(None, ref, hyp).ratio()


def analyze_one(raw, slide_chars):
    lines = P.clean_ocr_lines(raw)
    ocr_chars = len(re.sub(r'[\s，。、；：,.!?！？\-]', '', chr(10).join(lines)))
    avg_score = sum(l['score'] for l in raw) / len(raw) if raw else 0
    lens = [len(re.sub(r'\s+', '', l)) for l in lines]
    med_len = statistics.median(lens) if lens else 0
    short_ratio = (sum(1 for x in lens if x <= 6) / len(lens)) if lens else 0
    useful = ocr_chars >= MIN_OCR_CHARS
    structural = (len(lines) >= 4 and med_len <= 8) or (short_ratio > 0.4 and len(lines) >= 4)
    need_vl = useful and slide_chars < 30 and (avg_score < 0.88 or structural)
    need_vl_struct = useful and slide_chars < 30 and structural
    return {'lines': lines, 'text': norm(' '.join(lines)),
            'raw_n': len(raw), 'clean_n': len(lines), 'ocr_chars': ocr_chars,
            'avg_score': avg_score, 'med_len': med_len, 'short_ratio': short_ratio,
            'useful': useful, 'need_vl': need_vl, 'need_vl_struct': need_vl_struct,
            'lowconf': sum(1 for l in raw if l['score'] < 0.88) / len(raw) if raw else 0}


def per_engine(name, cache, manifest, ref_text):
    imgs = cache['images']
    per_image = {}
    occs = []
    secs = []
    for im in manifest['images']:
        rec = imgs.get(im['sha'])
        if rec is None:
            continue
        raw = rec['lines']
        secs.append(rec['sec'])
        first = None
        for o in im['occurrences']:
            a = analyze_one(raw, o['slide_chars'])
            a.update({'stem': o['stem'], 'slide': o['slide'], 'sha': im['sha']})
            occs.append(a)
            if first is None:
                first = a
        per_image[im['sha']] = first
    stats = {'coverage': {'images': len(per_image), 'of': len(manifest['images'])}}
    if secs:
        secs_sorted = sorted(secs)
        stats['seconds'] = {'total': round(sum(secs), 1), 'mean': round(statistics.mean(secs), 3),
                            'median': round(statistics.median(secs), 3),
                            'p90': round(secs_sorted[int(len(secs_sorted) * 0.9) - 1], 3),
                            'n': len(secs)}
    raw_n = sum(o['raw_n'] for o in occs)
    clean_n = sum(o['clean_n'] for o in occs)
    stats['lines'] = {'raw': raw_n, 'clean': clean_n,
                      'removed_ratio': round(1 - clean_n / raw_n, 3) if raw_n else 0}
    frag = sum(1 for o in occs for l in o['lines']
               if len(re.sub(r'\s+', '', l)) <= 6)
    stats['noise'] = {'frag_ratio': round(frag / clean_n, 3) if clean_n else 0,
                      'lowconf_ratio': round(statistics.mean([o['lowconf'] for o in occs]), 3) if occs else 0,
                      'avg_score': round(statistics.mean([o['avg_score'] for o in occs]), 3) if occs else 0}
    used = [o for o in occs if o['useful']]
    stats['effect'] = {'kept': len(used), 'dropped': len(occs) - len(used),
                       'ocr_chars_mean': round(statistics.mean([o['ocr_chars'] for o in used]), 1) if used else 0,
                       'ocr_chars_total': sum(o['ocr_chars'] for o in used),
                       'need_vl_images': len({o['sha'] for o in occs if o['need_vl']}),
                       'need_vl_pages': len({(o['stem'], o['slide']) for o in occs if o['need_vl']}),
                       'need_vl_occurrences': sum(1 for o in occs if o['need_vl']),
                       'need_vl_struct_images': len({o['sha'] for o in occs if o['need_vl_struct']}),
                       'need_vl_struct_pages': len({(o['stem'], o['slide']) for o in occs if o['need_vl_struct']})}
    stems = {}
    for o in occs:
        d = stems.setdefault(o['stem'], {'kept': 0, 'dropped': 0, 'vl_occ': 0,
                                         'vl_pages': set(), 'vl_images': set()})
        if o['useful']:
            d['kept'] += 1
            if o['need_vl']:
                d['vl_occ'] += 1
                d['vl_pages'].add(o['slide'])
                d['vl_images'].add(o['sha'])
        else:
            d['dropped'] += 1
    stats['per_stem'] = {k: {'kept': v['kept'], 'dropped': v['dropped'],
                             'vl_occurrences': v['vl_occ'],
                             'vl_pages': len(v['vl_pages']), 'vl_images': len(v['vl_images'])}
                         for k, v in stems.items()}
    if ref_text:
        diffs = []
        same = 0
        for sha, a in per_image.items():
            ref = ref_text.get(sha)
            if ref is None:
                continue
            c = cer(ref, a['text'])
            diffs.append(c)
            if c == 0:
                same += 1
        if diffs:
            stats['vs_ref'] = {'cer_mean': round(statistics.mean(diffs), 3),
                               'identical_frac': round(same / len(diffs), 3),
                               'n': len(diffs)}
    vl_refs = {sha: norm(v.get('text', '')) for sha, v in VL_CACHE.items()}
    diffs = []
    for sha, a in per_image.items():
        if sha in vl_refs and vl_refs[sha]:
            diffs.append(cer(vl_refs[sha], a['text']))
    if diffs:
        stats['vs_vl'] = {'cer_mean': round(statistics.mean(diffs), 3), 'n': len(diffs)}
    return {'meta': cache['meta'], 'stats': stats}


def parity_check(result, manifest):
    """RapidOCR 复算应与仓库 reports 一致。"""
    out = {}
    for stem in [s['stem'] for s in manifest['samples']]:
        rp = REPO / 'tools' / 'pptx2md' / 'reports' / (stem + '.report.json')
        rep = json.loads(rp.read_text(encoding='utf-8'))
        out[stem] = {'report': {'kept': len(rep['kept']), 'dropped': len(rep['dropped']),
                                'vl_flagged': sum(1 for k in rep['kept'] if k['vl']),
                                'vl_sent': len(rep['vl_used'])},
                     'bench': result['stats']['per_stem'].get(stem)}
    return out


def main():
    manifest = json.loads((OUT / 'manifest.json').read_text(encoding='utf-8'))
    caches = {}
    for p in sorted(OUT.glob('ocr_cache.*.json')):
        if p.name == 'ocr_cache.v5.json':
            continue
        caches[p.stem.split('ocr_cache.', 1)[1]] = json.loads(p.read_text(encoding='utf-8'))
    ref_text = None
    if 'rapidocr' in caches:
        ref_text = {}
        for im in manifest['images']:
            rec = caches['rapidocr']['images'].get(im['sha'])
            if rec:
                o = im['occurrences'][0]
                ref_text[im['sha']] = analyze_one(rec['lines'], o['slide_chars'])['text']
    results = {}
    for name, cache in caches.items():
        use_ref = None
        if name != 'rapidocr':
            use_ref = ref_text
        results[name] = per_engine(name, cache, manifest, use_ref)
    if 'rapidocr' in results:
        results['rapidocr']['parity'] = parity_check(results['rapidocr'], manifest)
    report = {'manifest': {'samples': [{'stem': s['stem'], 'slides': s['slides']} for s in manifest['samples']],
                           'unique_images': len(manifest['images'])},
              'engines': results}
    (OUT / 'report.json').write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding='utf-8')
    lines = ['# OCR 引擎对照（步骤2/3）', '',
             f"样本：{'、'.join(s['stem'] for s in manifest['samples'])}；唯一图片 {len(manifest['images'])} 张", '',
             '| 指标 | ' + ' | '.join(results) + ' |',
             '| --- | ' + ' | '.join(['---'] * len(results)) + ' |']
    rows = [
        ('秒/图 mean', lambda s: s['seconds']['mean']),
        ('秒/图 median', lambda s: s['seconds']['median']),
        ('总秒', lambda s: s['seconds']['total']),
        ('raw 行数', lambda s: s['lines']['raw']),
        ('clean 后行数', lambda s: s['lines']['clean']),
        ('clean 丢弃行占比', lambda s: s['lines']['removed_ratio']),
        ('碎片行占比(<=6字)', lambda s: s['noise']['frag_ratio']),
        ('低置信行占比(<0.88)', lambda s: s['noise']['lowconf_ratio']),
        ('平均置信', lambda s: s['noise']['avg_score']),
        ('kept 出现次数', lambda s: s['effect']['kept']),
        ('dropped 出现次数', lambda s: s['effect']['dropped']),
        ('有效字符均值', lambda s: s['effect']['ocr_chars_mean']),
        ('need_vl 图数', lambda s: s['effect']['need_vl_images']),
        ('need_vl 页数', lambda s: s['effect']['need_vl_pages']),
        ('need_vl 结构性触发图数', lambda s: s['effect']['need_vl_struct_images']),
        ('need_vl 结构性触发页数', lambda s: s['effect']['need_vl_struct_pages']),
        ('vs v4 字符差异率', lambda s: s.get('vs_ref', {}).get('cer_mean', '-')),
        ('vs v4 完全一致占比', lambda s: s.get('vs_ref', {}).get('identical_frac', '-')),
        ('vs qwen3-vl 差异率', lambda s: s.get('vs_vl', {}).get('cer_mean', '-')),
    ]
    for label, fn in rows:
        vals = []
        for name in results:
            try:
                vals.append(str(fn(results[name]['stats'])))
            except Exception:
                vals.append('-')
        lines.append(f'| {label} | ' + ' | '.join(vals) + ' |')
    if 'rapidocr' in results and 'parity' in results['rapidocr']:
        lines += ['', '## 基线一致性（bench vs 仓库 report）', '']
        for stem, d in results['rapidocr']['parity'].items():
            lines.append(f"- {stem}: report={d['report']} bench={d['bench']}")
    (OUT / 'report.md').write_text(chr(10).join(lines) + chr(10), encoding='utf-8')
    print(chr(10).join(lines))


if __name__ == '__main__':
    main()
