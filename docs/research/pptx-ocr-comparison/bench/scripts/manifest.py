#!/usr/bin/env python3
"""步骤1：对照脚手架 —— 样本清单 + 图片提取。

样本 = 第一章 电子商务安全（管线 VL=0）+ 第二章 网络营销-1（管线 VL=29）。
与主管线 pptx2md_final.py 用同一套解析函数（iter_shapes/shape_text/重复页眉去除），
保证 slide_chars、图片 sha、key 与管线一致；不改动仓库内任何文件。

输出：
  ~/tmp/course-docs/bench/manifest.json   页级上下文 + 唯一图片清单
  ~/tmp/course-docs/bench/blobs/<sha>.<ext>
"""
import hashlib
import io
import json
import re
import sys
from collections import Counter
from pathlib import Path

from PIL import Image
from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE_TYPE

import os

DATA = Path(os.environ.get('PPTX_OCR_DATA') or Path(__file__).resolve().parents[2])
REPO = Path(os.environ.get('PPTX2MD_REPO') or Path(__file__).resolve().parents[5])
sys.path.insert(0, str(REPO / 'tools' / 'pptx2md'))
import pptx2md_final as P  # noqa: E402

STEMS = ['第一章 电子商务安全', '第二章 网络营销-1']
OUT = DATA / 'bench'


def collect(stem):
    src = REPO / 'A07电子商务' / (stem + '.pptx')
    prs = Presentation(str(src))
    slides = []
    for sno, slide in enumerate(prs.slides, 1):
        texts = []
        pics = []
        for sh in P.iter_shapes(slide.shapes):
            if sh.shape_type == MSO_SHAPE_TYPE.PICTURE or getattr(sh, 'image', None) is not None:
                try:
                    blob = sh.image.blob
                    ext = (sh.image.ext or 'png').lower()
                except Exception:
                    continue
                sha = hashlib.sha1(blob).hexdigest()
                try:
                    w, h = Image.open(io.BytesIO(blob)).size
                except Exception:
                    w = h = 0
                pics.append({'key': f's{sno:03d}_{len(pics) + 1}', 'sha': sha,
                             'w': w, 'h': h, 'size': len(blob), 'ext': ext, 'blob': blob})
            else:
                t = P.shape_text(sh)
                if t:
                    texts.append(t)
        slides.append({'no': sno, 'texts': texts, 'pics': pics})

    line_freq = Counter()
    for sd in slides:
        for ln in {ln.strip() for t in sd['texts'] for ln in t.split(chr(10)) if ln.strip()}:
            line_freq[ln] += 1
    thresh = max(2, int(len(slides) * 0.4))
    repeated = {ln for ln, c in line_freq.items() if c >= thresh and len(ln) <= 15}
    for sd in slides:
        nt = []
        for t in sd['texts']:
            kl = [ln for ln in t.split(chr(10)) if ln.strip() not in repeated]
            if any(l.strip() for l in kl):
                nt.append(chr(10).join(kl))
        sd['texts'] = nt
        sd['slide_chars'] = len(re.sub(r'\s+', '', chr(10).join(sd['texts']).strip()))
    return {'stem': stem, 'pptx': str(src), 'slides': slides}


def main():
    blobs = OUT / 'blobs'
    blobs.mkdir(parents=True, exist_ok=True)
    samples = []
    images = {}
    occ_by_sha = {}
    for stem in STEMS:
        data = collect(stem)
        occ = []
        for sd in data['slides']:
            for pic in sd['pics']:
                sha = pic['sha']
                if sha not in images:
                    (blobs / (sha + '.' + pic['ext'])).write_bytes(pic['blob'])
                    images[sha] = {'sha': sha, 'w': pic['w'], 'h': pic['h'],
                                   'bytes': pic['size'], 'file': 'blobs/' + sha + '.' + pic['ext']}
                o = {'stem': stem, 'slide': sd['no'], 'key': pic['key'],
                     'slide_chars': sd['slide_chars']}
                occ.append(o)
                occ_by_sha.setdefault(sha, []).append(o)
        samples.append({'stem': stem, 'pptx': data['pptx'], 'slides': len(data['slides']),
                        'occurrences': occ})
    for sha, im in images.items():
        im['occurrences'] = occ_by_sha.get(sha, [])
    manifest = {'samples': samples, 'images': list(images.values())}
    (OUT / 'manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=1),
                                       encoding='utf-8')
    print(json.dumps({'samples': [{'stem': s['stem'], 'slides': s['slides'],
                                   'images': len(s['occurrences'])} for s in samples],
                      'unique_images': len(images),
                      'blobs_mb': round(sum(im['bytes'] for im in images.values()) / 1e6, 1)},
                     ensure_ascii=False))


if __name__ == '__main__':
    main()
