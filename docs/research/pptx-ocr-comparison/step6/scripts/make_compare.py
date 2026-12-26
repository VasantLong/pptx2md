#!/usr/bin/env python3
"""生成五臂逐图对照 Markdown（按课件+页序），供肉眼翻看。

样本: bench/manifest.json 234 张唯一图（第一章 电子商务安全 + 第二章 网络营销-1）
输出: step6/compare/<stem>.md + step6/compare/README.md
"""
import json
import re
import sys
from pathlib import Path
from urllib.parse import quote

import os

DATA = Path(os.environ.get('PPTX_OCR_DATA') or Path(__file__).resolve().parents[2])
REPO = Path(os.environ.get('PPTX2MD_REPO') or Path(__file__).resolve().parents[5])
REPO_IMG = Path(__file__).resolve().parents[5]  # 图片始终查本仓 A07（不受 PPTX2MD_REPO 影响）
BASE = DATA
sys.path.insert(0, str(REPO / 'tools' / 'pptx2md'))
import importlib.util
_spec = importlib.util.spec_from_file_location("pptx2md_final", REPO / "tools" / "pptx2md" / "pptx2md_final.py")
P = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(P)

OUT = BASE / 'step6' / 'compare'
OUT.mkdir(parents=True, exist_ok=True)

ARMS = [
    ('rapidocr_alpha', 'bench/ocr_cache.rapidocr_alpha.json',
     'v4 管线 OCR 轨（RapidOCR+alpha 白底），按主管线 clean_ocr_lines 清洗后逐行输出'),
    ('paddleocr_vl18', 'vl-arm/ocr_cache.paddleocr_vl18.json',
     'PaddleOCR-VL 1.8（布局+识别，img 占位为检测框）'),
    ('docling', 'step6/out/docling.json', 'docling 2.159.2 默认 PDF pipeline（CPU）'),
    ('mineru', 'step6/out/mineru.json',
     'MinerU 4.4.6 MinerUParser(tier="flash") CPU 档（内嵌 base64 图块已省略）'),
    ('marker', 'step6/out/marker.json', 'marker-pdf 2.x --mode fast（Indra ONNX）'),
]

DATA_IMG = re.compile(r'!\[[^\]]*\]\(data:image/[^)]*\)')


def fence_for(text: str) -> str:
    longest = max((len(m) for m in re.findall(r'`+', text)), default=0)
    return '`' * max(3, longest + 1)


def arm_text(name: str, rec: dict) -> str:
    if not rec:
        return ''
    if name == 'rapidocr_alpha':
        lines = rec.get('lines') or []
        kept = P.clean_ocr_lines(lines)
        return '\n'.join(kept)
    md = rec.get('md') or rec.get('text') or ''
    if name == 'mineru':
        md = DATA_IMG.sub('[内嵌图片 base64 已省略]', md)
    return md.strip()


def main():
    man = json.loads((BASE / 'bench' / 'manifest.json').read_text(encoding='utf-8'))
    arms = {name: json.loads((BASE / rel).read_text(encoding='utf-8'))['images']
            for name, rel, _ in ARMS}

    key2sha = {}
    sha2file = {}
    for im in man['images']:
        sha2file[im['sha']] = im['file']
        for o in im['occurrences']:
            key2sha[(o['stem'], o['key'])] = im['sha']

    stats = []
    index_lines = ['# 五组逐图对照索引', '',
                   '样本：234 张唯一图（第一章 电子商务安全、第二章 网络营销-1），'
                   '按课件内页码顺序排列；每张图后依次给出五组文本。', '']
    for name, rel, desc in ARMS:
        nonempty = sum(1 for rec in arms[name].values() if arm_text(name, rec))
        stats.append((name, len(arms[name]), nonempty))
        index_lines.append(f'- **{name}**（{nonempty}/{len(arms[name])} 非空）：`docs/research/pptx-ocr-comparison/{rel}` — {desc}')
    index_lines += ['', '## 对照文件', '']

    for sample in man['samples']:
        stem = sample['stem']
        lines = [f'# 五组对照 · {stem}', '',
                 '图后五组顺序：rapidocr_alpha / paddleocr_vl18 / docling / mineru / marker。'
                 '原图以实际页面为准。', '']
        seen = {}
        occs = sample.get('occurrences') or []
        # 按页排序（occurrences 已按 slide 出现顺序）
        for o in occs:
            sha = key2sha.get((stem, o['key']))
            if not sha:
                continue
            first = seen.get(sha)
            lines.append(f'## slide {o["slide"]} · {o["key"]} · `{sha[:10]}`')
            lines.append('')
            img = next(iter(sorted((REPO_IMG / 'A07电子商务' / 'images' / stem).glob(o['key'] + '.*'))), None)
            if img:
                rel_img = os.path.relpath(img, OUT).replace(os.sep, '/')
                lines.append(f'![{o["key"]}]({quote(rel_img)})')
            else:
                lines.append(f'（原图 `blobs/{sha2file[sha].split("/")[-1]}` 未入仓，仓库无对应压缩图（未保留 / 已手工删除））')
            lines.append('')
            if first:
                lines.append(f'（本页图与 slide {first[0]} · {first[1]} 为同一张原图 sha，逐臂文本见上，不重复。）')
                lines.append('')
                continue
            seen[sha] = (o['slide'], o['key'])
            for i, (name, _rel, _desc) in enumerate(ARMS, 1):
                text = arm_text(name, arms[name].get(sha, {}))
                if not text:
                    text = '（空 / 无输出）'
                f = fence_for(text)
                lines.append(f'### {i}. {name}')
                lines.append('')
                lines.append(f + 'text')
                lines.append(text)
                lines.append(f)
                lines.append('')
        fname = stem.replace('/', '_') + '.md'
        (OUT / fname).write_text('\n'.join(lines).rstrip() + '\n', encoding='utf-8')
        index_lines.append(f'- [{stem}]({quote(fname)}) — {len(seen)} 张唯一图 / {len(occs)} 次出现')
        print(fname, len(lines), 'lines')

    index_lines += ['', '## 各组计数', '', '| 组 | 记录数 | 非空 |', '| --- | --- | --- |']
    for name, n, ne in stats:
        index_lines.append(f'| {name} | {n} | {ne} |')
    (OUT / 'README.md').write_text('\n'.join(index_lines) + '\n', encoding='utf-8')
    print('README.md written')


if __name__ == '__main__':
    main()
