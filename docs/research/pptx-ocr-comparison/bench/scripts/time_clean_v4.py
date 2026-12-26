#!/usr/bin/env python3
"""单进程干净计时（v4）：跳过并行争用，抽样每 10 张一张。"""
import json
import statistics
import time
from pathlib import Path
from rapidocr_onnxruntime import RapidOCR

import os

DATA = Path(os.environ.get('PPTX_OCR_DATA') or Path(__file__).resolve().parents[2])
OUT = DATA / 'bench'
man = json.loads((OUT / 'manifest.json').read_text())
ocr = RapidOCR()
secs = []
for im in man['images'][::10]:
    data = (OUT / im['file']).read_bytes()
    t0 = time.perf_counter()
    ocr(data)
    secs.append(round(time.perf_counter() - t0, 3))
print('rapidocr clean n', len(secs), 'mean', round(statistics.mean(secs), 2),
      'median', statistics.median(secs), 'max', max(secs))
