#!/usr/bin/env python3
"""步骤5：PaddleOCR-VL 1.8 臂 —— 对步骤1样本 234 图逐图跑 vLLM-server 后端管线的整页解析。

- 预处理：RGBA/LA/P 先合成白底再送管线（与步骤4决定的 alpha 修正口径一致；raw 对照另跑）
- 输出：~/tmp/course-docs/vl-arm/ocr_cache.paddleocr_vl18.json
  结构 {meta, images: {sha: {sec, mode, composite, md, blocks:[{label, content, bbox}], text}}}
- 断点续跑：已存在的 sha 跳过
"""
import io
import json
import sys
import time
from pathlib import Path
from PIL import Image
from paddleocr import PaddleOCRVL

import os

DATA = Path(os.environ.get('PPTX_OCR_DATA') or Path(__file__).resolve().parents[2])
BENCH = DATA / 'bench'
OUT = DATA / 'vl-arm'
PREP = OUT / 'prep'
CACHE = OUT / 'ocr_cache.paddleocr_vl18.json'
SERVER = 'http://127.0.0.1:8118/v1'


def main():
    PREP.mkdir(parents=True, exist_ok=True)
    man = json.loads((BENCH / 'manifest.json').read_text(encoding='utf-8'))
    cache = {'meta': {'engine': 'paddleocr-vl', 'pipeline': 'PaddleOCRVL', 'pipeline_version': 'v1.8',
                      'model': 'PaddleOCR-VL-1.8-0.9B', 'backend': 'vllm-server', 'server': SERVER,
                      'use_doc_orientation_classify': False, 'use_doc_unwarping': False,
                      'use_ocr_for_image_block': True, 'alpha_composite': True,
                      'layout_model': 'PP-DocLayoutV4'},
             'images': {}}
    if CACHE.exists():
        cache = json.loads(CACHE.read_text(encoding='utf-8'))

    images = man['images']
    todo = [im for im in images if im['sha'] not in cache['images']]
    print(f'total {len(images)} todo {len(todo)}', flush=True)

    import threading
    lock = threading.Lock()

    def save():
        tmp = CACHE.with_suffix('.tmp')
        tmp.write_text(json.dumps(cache, ensure_ascii=False), encoding='utf-8')
        tmp.replace(CACHE)

    if not todo:
        print('nothing to do', flush=True)
        return

    t0 = time.time()
    pipe = PaddleOCRVL(
        vl_rec_backend='vllm-server',
        vl_rec_server_url=SERVER,
        use_doc_orientation_classify=False,
        use_doc_unwarping=False,
        use_ocr_for_image_block=True,
    )
    print('init sec', round(time.time() - t0, 1), flush=True)

    n = 0
    for im in todo:
        sha = im['sha']
        blob = BENCH / im['file']
        with Image.open(blob) as pim:
            mode = pim.mode
            if mode in ('RGBA', 'LA', 'P'):
                rgba = pim.convert('RGBA')
                bg = Image.new('RGB', rgba.size, (255, 255, 255))
                bg.paste(rgba, mask=rgba.split()[-1])
                inp = PREP / (sha + '.png')
                bg.save(inp)
                composite = True
            else:
                inp = blob
                composite = False
        t = time.time()
        try:
            res = pipe.predict(str(inp))[0]
            sec = round(time.time() - t, 2)
            j = res.json['res']
            blocks = [{'label': b.get('block_label'), 'content': b.get('block_content', ''),
                       'bbox': b.get('block_bbox')}
                      for b in j.get('parsing_res_list', [])]
            md = res.markdown.get('markdown_texts', '')
            text = chr(10).join(b['content'] for b in blocks if b['content'])
            rec = {'sec': sec, 'mode': mode, 'composite': composite, 'w': im['w'], 'h': im['h'],
                   'md': md, 'blocks': blocks, 'text': text}
        except Exception as e:
            rec = {'sec': round(time.time() - t, 2), 'mode': mode, 'composite': composite,
                   'error': repr(e)}
            print('ERR', sha, repr(e), flush=True)
        cache['images'][sha] = rec
        n += 1
        if n % 5 == 0:
            save()
            el = time.time() - t0
            print(f'[{n}/{len(todo)}] {sha[:10]} sec={rec.get("sec")} blocks={len(rec.get("blocks", []))} '
                  f'elapsed={el:.0f}s eta={el / n * (len(todo) - n):.0f}s', flush=True)
    save()
    print('DONE', len(cache['images']), flush=True)


if __name__ == '__main__':
    main()
