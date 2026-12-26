#!/usr/bin/env python3
"""步骤3：PaddleOCR PP-OCRv5 对照，写独立缓存 ocr_cache.ppocrv5_<variant>.json。

variant:
  server -> PP-OCRv5_mobile_det + PP-OCRv5_server_rec（主试）
  mobile -> PP-OCRv5_mobile_det + PP-OCRv5_mobile_rec（速度基线）
输出线与主管线 ocr_bytes() 同形：{text, score, x, y, x1, x2, y1, y2}
"""
import argparse
import io
import json
import time
from pathlib import Path

import numpy as np
from PIL import Image

import os

DATA = Path(os.environ.get('PPTX_OCR_DATA') or Path(__file__).resolve().parents[2])
OUT = DATA / 'bench'
VARIANTS = {
    'server': ('PP-OCRv5_mobile_det', 'PP-OCRv5_server_rec'),
    'mobile': ('PP-OCRv5_mobile_det', 'PP-OCRv5_mobile_rec'),
}


def make_ocr(variant):
    from paddleocr import PaddleOCR
    det, rec = VARIANTS[variant]
    return PaddleOCR(text_detection_model_name=det, text_recognition_model_name=rec,
                     use_doc_orientation_classify=False, use_doc_unwarping=False,
                     use_textline_orientation=False, device='cpu',
                     enable_mkldnn=False)


def load_rgb(path):
    """RGBA/P 图先合成到白底（与 compress_jpg 一致）：样本 103/234 张是 RGB 全 0、内容仅在 alpha 通道的图。"""
    raw = Image.open(path)
    if raw.mode in ('RGBA', 'LA', 'P'):
        raw = raw.convert('RGBA')
        bg = Image.new('RGBA', raw.size, (255, 255, 255, 255))
        bg.alpha_composite(raw)
        return bg.convert('RGB')
    return raw.convert('RGB')


def to_lines(res):
    """把 PaddleOCR 3.x predict 结果转成主管线行结构。"""
    out = []
    for item in res or []:
        d = None
        j = getattr(item, 'json', None)
        if isinstance(j, dict):
            d = j
        elif isinstance(j, str):
            d = json.loads(j)
        if d is None and isinstance(item, dict):
            d = item
        if d is None:
            continue
        payload = d.get('res', d)
        texts = payload.get('rec_texts') or []
        scores = payload.get('rec_scores') or []
        polys = payload.get('rec_polys') or payload.get('dt_polys') or []
        for i, text in enumerate(texts):
            t = (text or '').strip()
            if not t:
                continue
            try:
                poly = np.asarray(polys[i], dtype=float)
                xs = poly[:, 0]
                ys = poly[:, 1]
            except Exception:
                xs = ys = None
            score = float(scores[i]) if i < len(scores) else 0.0
            if xs is None:
                out.append({'text': t, 'score': score, 'x': 0.0, 'y': 0.0,
                            'x1': 0.0, 'x2': 0.0, 'y1': 0.0, 'y2': 0.0})
            else:
                out.append({'text': t, 'score': score,
                            'x': float(xs.min()), 'y': float(ys.mean()),
                            'x1': float(xs.min()), 'x2': float(xs.max()),
                            'y1': float(ys.min()), 'y2': float(ys.max())})
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('variant', choices=sorted(VARIANTS))
    ap.add_argument('--limit', type=int, default=0)
    args = ap.parse_args()

    man = json.loads((OUT / 'manifest.json').read_text(encoding='utf-8'))
    cache_path = OUT / ('ocr_cache.ppocrv5_' + args.variant + '.json')
    cache = {'meta': {'engine': 'paddleocr', 'variant': args.variant,
                      'models': list(VARIANTS[args.variant]), 'version': '3.8.0',
                      'created': time.strftime('%F %T')}, 'images': {}}
    if cache_path.exists():
        cache = json.loads(cache_path.read_text(encoding='utf-8'))
    ocr = make_ocr(args.variant)
    todo = [im for im in man['images'] if im['sha'] not in cache['images']]
    if args.limit:
        todo = todo[:args.limit]
    for n, im in enumerate(todo, 1):
        img = load_rgb(OUT / im['file'])
        arr = np.asarray(img)[:, :, ::-1].copy()
        t0 = time.perf_counter()
        res = ocr.predict(arr)
        sec = time.perf_counter() - t0
        cache['images'][im['sha']] = {'lines': to_lines(res), 'sec': round(sec, 3)}
        if n % 10 == 0 or n == len(todo):
            cache_path.write_text(json.dumps(cache, ensure_ascii=False), encoding='utf-8')
            print(f'{n}/{len(todo)}', flush=True)
    cache_path.write_text(json.dumps(cache, ensure_ascii=False), encoding='utf-8')
    print('done', len(cache['images']), 'cache', cache_path.name)


if __name__ == '__main__':
    main()
