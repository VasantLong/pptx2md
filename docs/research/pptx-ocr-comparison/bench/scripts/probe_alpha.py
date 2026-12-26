import json
from pathlib import Path
import numpy as np
from PIL import Image

import os

DATA = Path(os.environ.get('PPTX_OCR_DATA') or Path(__file__).resolve().parents[2])
OUT = DATA / 'bench'
man = json.loads((OUT/'manifest.json').read_text())
# 1) 统计有多少 blob 是 RGBA / 有 alpha
alpha_cnt = {}
for im in man['images']:
    p = OUT/im['file']
    m = Image.open(p).mode
    alpha_cnt[m] = alpha_cnt.get(m, 0) + 1
print('MODES', alpha_cnt)

sha = [im['sha'] for im in man['images'] if im['w'] == 1852 and im['h'] == 286][0]
imrec = [im for im in man['images'] if im['sha'] == sha][0]
raw = Image.open(OUT/imrec['file'])
arr = np.asarray(raw)
print('SHA', sha[:8], 'mode', raw.mode, 'shape', arr.shape, 'rgbmean', arr[..., :3].mean().round(2),
      'alphamean', round(float(arr[..., 3].mean()), 1) if arr.shape[-1] == 4 else None)
# 合成到白底
if raw.mode == 'RGBA':
    bg = Image.new('RGB', raw.size, (255, 255, 255))
    comp = Image.alpha_composite(bg.convert('RGBA'), raw).convert('RGB')
    ca = np.asarray(comp.convert('L')).astype(float)
    print('WHITE-COMPOSITE mean', round(ca.mean(), 1), 'dark_frac', round(float((ca < 128).mean()), 3))
    comp.save(OUT/'probe_composite.png')

v4 = json.loads((OUT/'ocr_cache.rapidocr.json').read_text())['images'][sha]
print('V4 lines', len(v4['lines']), [l['text'] for l in v4['lines']][:3])
