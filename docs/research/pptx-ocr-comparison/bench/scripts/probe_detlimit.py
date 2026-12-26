import json, time
from pathlib import Path
import numpy as np
from PIL import Image
from paddleocr import PaddleOCR

import os

DATA = Path(os.environ.get('PPTX_OCR_DATA') or Path(__file__).resolve().parents[2])
OUT = DATA / 'bench'
man = json.loads((OUT/'manifest.json').read_text())
v4 = json.loads((OUT/'ocr_cache.rapidocr.json').read_text())['images']
v5 = json.loads((OUT/'ocr_cache.ppocrv5_server.json').read_text())['images']
targets = [im for im in man['images'] if v4[im['sha']]['lines'] and not v5[im['sha']]['lines']]
print('targets', len(targets), [(im['w'], im['h']) for im in targets])

def run(limit):
    ocr = PaddleOCR(text_detection_model_name='PP-OCRv5_mobile_det',
                    text_recognition_model_name='PP-OCRv5_server_rec',
                    use_doc_orientation_classify=False, use_doc_unwarping=False,
                    use_textline_orientation=False, device='cpu', enable_mkldnn=False,
                    text_det_limit_side_len=limit, text_det_limit_type='max')
    rec, tot = [], 0.0
    for im in targets:
        arr = np.asarray(Image.open(OUT/im['file']).convert('RGB'))[:, :, ::-1].copy()
        t0 = time.perf_counter()
        res = ocr.predict(arr)
        tot += time.perf_counter() - t0
        n = 0
        for it in res:
            d = it.json.get('res', it.json)
            n += len(d.get('rec_texts') or [])
        rec.append(n)
    print('limit', limit, 'recovered', sum(1 for n in rec if n > 0), '/', len(targets), 'lines', rec, 'sec/图', round(tot/len(targets), 2))

for limit in (1536, 1920):
    run(limit)
