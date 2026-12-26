#!/usr/bin/env python3
"""v4 + alpha 合成（白底）对照：与本次发现一致地预先把 RGBA 合成到白底，再喂 RapidOCR。"""
import io
import json
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from PIL import Image

import os

DATA = Path(os.environ.get('PPTX_OCR_DATA') or Path(__file__).resolve().parents[2])
OUT = DATA / 'bench'
_ocr = None


def composite_png(path):
    raw = Image.open(path)
    if raw.mode in ('RGBA', 'LA', 'P'):
        raw = raw.convert('RGBA')
        bg = Image.new('RGBA', raw.size, (255, 255, 255, 255))
        bg.alpha_composite(raw)
        raw = bg.convert('RGB')
    else:
        raw = raw.convert('RGB')
    buf = io.BytesIO()
    raw.save(buf, 'PNG')
    return buf.getvalue()


def work(path):
    global _ocr
    if _ocr is None:
        from rapidocr_onnxruntime import RapidOCR
        _ocr = RapidOCR()
    data = composite_png(path)
    t0 = time.perf_counter()
    res, _ = _ocr(data)
    sec = time.perf_counter() - t0
    lines = []
    if res:
        for box, text, score in res:
            xs = [float(p[0]) for p in box]
            ys = [float(p[1]) for p in box]
            lines.append({'text': text.strip(), 'score': float(score),
                          'x': min(xs), 'y': sum(ys) / 4,
                          'x1': min(xs), 'x2': max(xs), 'y1': min(ys), 'y2': max(ys)})
    return path, {'lines': lines, 'sec': round(sec, 3)}


def main():
    man = json.loads((OUT / 'manifest.json').read_text(encoding='utf-8'))
    items = [(im['sha'], str(OUT / im['file'])) for im in man['images']]
    out = {'meta': {'engine': 'rapidocr_onnxruntime+alpha_composite',
                    'models': ['ch_PP-OCRv4_det_infer', 'ch_PP-OCRv4_rec_infer',
                               'ch_ppocr_mobile_v2.0_cls'],
                    'version': '1.4.4', 'workers': 4, 'created': time.strftime('%F %T')},
           'images': {}}
    with ProcessPoolExecutor(max_workers=4) as ex:
        for n, (path, rec) in enumerate(ex.map(work, [p for _, p in items], chunksize=2), 1):
            out['images'][items[n - 1][0]] = rec
            if n % 20 == 0 or n == len(items):
                print(f'{n}/{len(items)}', flush=True)
    (OUT / 'ocr_cache.rapidocr_alpha.json').write_text(json.dumps(out, ensure_ascii=False), encoding='utf-8')
    print('done', len(out['images']))


if __name__ == '__main__':
    main()
