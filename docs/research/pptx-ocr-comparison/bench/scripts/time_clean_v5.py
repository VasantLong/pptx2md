#!/usr/bin/env python3
"""单进程干净计时（v5 server/mobile）：抽样每 10 张一张，alpha 合成白底。"""
import json
import statistics
import sys
import time
from pathlib import Path
import numpy as np
from PIL import Image
from paddleocr import PaddleOCR

import os

DATA = Path(os.environ.get('PPTX_OCR_DATA') or Path(__file__).resolve().parents[2])
OUT = DATA / 'bench'
VARIANTS = {'server': ('PP-OCRv5_mobile_det', 'PP-OCRv5_server_rec'),
            'mobile': ('PP-OCRv5_mobile_det', 'PP-OCRv5_mobile_rec')}
variant = sys.argv[1]
det, rec = VARIANTS[variant]
man = json.loads((OUT / 'manifest.json').read_text())
ocr = PaddleOCR(text_detection_model_name=det, text_recognition_model_name=rec,
                use_doc_orientation_classify=False, use_doc_unwarping=False,
                use_textline_orientation=False, device='cpu', enable_mkldnn=False)
secs = []
for im in man['images'][::10]:
    raw = Image.open(OUT / im['file'])
    if raw.mode in ('RGBA', 'LA', 'P'):
        raw = raw.convert('RGBA')
        bg = Image.new('RGBA', raw.size, (255, 255, 255, 255))
        bg.alpha_composite(raw)
        raw = bg.convert('RGB')
    else:
        raw = raw.convert('RGB')
    arr = np.asarray(raw)[:, :, ::-1].copy()
    t0 = time.perf_counter()
    ocr.predict(arr)
    secs.append(round(time.perf_counter() - t0, 3))
print('ppocrv5_' + variant, 'clean n', len(secs), 'mean', round(statistics.mean(secs), 2),
      'median', statistics.median(secs), 'max', max(secs))
