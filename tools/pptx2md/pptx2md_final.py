#!/usr/bin/env python3
"""PPTX -> Markdown + 压缩图片 + 本地 OCR（RapidOCR）+ 视觉模型重建（Ollama qwen3-vl）

固定流程（每个 pptx 一个 md + images/<stem>/）：
 1. python-pptx 按视觉顺序抽文本框、讲者备注、图片（sha1 去重）
 2. RapidOCR 批量 OCR（透明通道先合成白底；缓存 ocr_cache.json 带版本号，版本不符整份作废重算）
 3. 过滤水印/噪声 → 行聚合 → XY-cut 阅读顺序
 4. 保留判定 + 图像分类：装饰图丢弃；网页/界面截图只留标注性文字；逻辑图送 VL；文字截图走 OCR
 5. 文本框少的页且 OCR 质量差/碎片多/版面行序异常（多栏、行内跳变、半句拼接、中英断裂）→ 交 Ollama 视觉模型转写；VL 输出退化则回退 OCR
 6. 输出 md：## page N + 文本 + ![] 图 + 转写文字；.report.json 记录处理明细

用法: python tools/pptx2md/pptx2md_final.py <pptx> <out_dir> [--vl/--no-vl] [--state-dir <tools/pptx2md>]
"""
import argparse
import base64
import hashlib
import io
import json
import re
import sys
import time
import unicodedata
import urllib.request
from collections import Counter
from urllib.parse import quote
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from pathlib import Path
import numpy as np
from PIL import Image
from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE_TYPE
from md_sanitize import strip_all_images, strip_external_images
from image_gate import (
    accept_vl_text, apply_image_type, choose_vl_text, classify_image, detect_connector_lines,
    group_rows_by_y, layout_signals, needs_vl, should_keep, stats_for,
)

WATERMARK_PATTERNS = [
    r'^中国大学\s*[MmＭ]?[Oo０]?[Oo０]?[Cc]?$',
    r'^中国大$', r'^中国$', r'^MOOC$', r'^M0OC$', r'^[Mm]OOC$',
]
WM_RE = re.compile('|'.join(WATERMARK_PATTERNS))
WM_TOKEN_RE = re.compile(
    r'中国[六大]?学?\s*M[O0]?[O0C]?C?|'
    r'[国大]?学?\s*M[O0]{1,2}C?|'
    r'MOOC|M0OC|MO0C|国大|学MC|大学M[O0]?|大字MOOC|中国大')
NOISE_RE = re.compile(r'^[A-Za-z0-9%$&@#!?.,:;/\\|(){}\[\]<>*+=_~^\-]{1,6}$')

def md_url(rel: str) -> str:
    """把相对路径转成 CommonMark 合法的链接目的地。

    裸空格 / & / 括号 / 非 ASCII 会被 CommonMark 解析器截断（VSCode、Gitea 预览破图，
    Typora 宽容掩盖问题），所以统一百分号编码：空格 -> %20，& -> %26。
    """
    return quote(rel, safe='/')


VL_PROMPT = (
    "你是一名严谨的课件转写员：把这张课件截图转写成 Markdown。\n"
    "只输出转写内容，不要开场白、解释，也不要用代码块包裹整个回答。\n"
    "\n"
    "## 章节识别与标题层级\n"
    "- 图中最大的章节标题（如“一、电子商务安全概述”“第2章 …”“第一节 …”）用 ###；\n"
    "- 其下一级小节标题（如“1.1”“(一)”“1）”引出的短标题）用 ####；\n"
    "- 再往下的层级一律用列表缩进表达，不要再增加更深的 # 标题；\n"
    "- 不要输出 # 一级标题，也不要输出 ## page N（文档标题与页码由外层生成）。\n"
    "\n"
    "## 正文与表格\n"
    "- 要点用无序列表 -，保留图中层级（缩进两空格一层）；并列概念逐个列出；\n"
    "- 表格必须用 Markdown 表格（含表头行与 |---|---| 分隔行），不要画成 mermaid；\n"
    "- 原文照录：保持中文原文、英文缩写、数字与单位不变，不缩写、不改写。\n"
    "\n"
    "## mermaid 使用边界（严格遵守）\n"
    "- 仅当图中存在明确的连线/箭头/连接线，把节点连成流程、阶段、层级或因果关系时，"
    "才输出 ```mermaid 代码块；\n"
    "- 方向用 flowchart LR（横向流程）或 flowchart TD（自上而下）；节点标签只放短词或短语"
    "（不超过 10 字），长句说明写到 mermaid 之后的小节正文里；\n"
    "- 只画图中真实存在的节点和连线，不要补全步骤、不要臆造节点；\n"
    "- 无连线的情况禁止使用 mermaid：并列概念、环绕中心排列的星形概念、分点列举 → "
    "用 #### 小节 + 列表或段落；\n"
    "- 只有一两个孤立方框而没有连接线、或者整块是表格 → 用列表或 Markdown 表格，不要 mermaid。\n"
    "\n"
    "## 网页 / 界面截图\n"
    "- 只转写醒目的标注文字（页面标题、红框或箭头旁标注、印章文字），"
    "不要逐字转写网页或软件界面里的正文、菜单与链接列表。\n"
    "\n"
    "## 清理\n"
    "- 忽略“中国大学MOOC”水印、页码、页眉页脚、纯装饰图片；\n"
    "- 不要编造图中没有的文字；辨认不清就跳过不写。"
)

# ---------------- OCR ----------------
_ocr = None

def get_ocr():
    global _ocr
    if _ocr is None:
        from rapidocr_onnxruntime import RapidOCR
        _ocr = RapidOCR()
    return _ocr

# 带透明通道或调色板的模式：RapidOCR 处理不了透明，压缩图也要合成到白底
FLATTEN_MODES = ('RGBA', 'LA', 'P')

def flatten_to_rgb(im):
    """把带透明通道/调色板的图合成到白底 RGB（OCR 输入与压缩图共用）。"""
    if im.mode in FLATTEN_MODES:
        bg = Image.new('RGB', im.size, (255, 255, 255))
        rgba = im.convert('RGBA')
        bg.paste(rgba, mask=rgba.split()[-1])
        return bg
    if im.mode != 'RGB':
        return im.convert('RGB')
    return im

def ocr_input_bytes(blob):
    """RapidOCR 输入修正：RGBA/LA/P 先合成到白底再送检。

    RapidOCR 1.4.4 自带的 LoadImage 对 4 通道图走 cvt_four_to_three：
    不透明区均值 > 0 时整幅反相（透明底黑字图 → 白底白字，实测 0 检出），
    P 调色板模式又被当成灰度（numpy 取到的是调色板索引）。RGBA/LA/P 这里统一合成到
    白底后再编码成 RGB PNG；其他模式原样返回，不重新编码。
    """
    im = Image.open(io.BytesIO(blob))
    if im.mode not in FLATTEN_MODES:
        return blob
    buf = io.BytesIO()
    flatten_to_rgb(im).save(buf, 'PNG')
    return buf.getvalue()

def ocr_bytes(args):
    key, data = args
    ocr = get_ocr()
    res, _ = ocr(ocr_input_bytes(data))
    lines = []
    if res:
        for box, text, score in res:
            xs = [float(p[0]) for p in box]
            ys = [float(p[1]) for p in box]
            lines.append({'text': text.strip(), 'score': float(score),
                          'x': min(xs), 'y': sum(ys) / 4,
                          'x1': min(xs), 'x2': max(xs), 'y1': min(ys), 'y2': max(ys)})
    return key, lines

def strip_watermark(t):
    return WM_TOKEN_RE.sub('', t).strip()

def cjk_count(t):
    return sum(1 for ch in t if '\u4e00' <= ch <= '\u9fff')

def dedupe_lines(lines):
    seen = set(); out = []
    for l in lines:
        k = re.sub(r'\s+', '', l['text'])
        if len(k) > 3 and k in seen:
            continue
        seen.add(k); out.append(l)
    return out

def _gap_split(boxes, axis, gap):
    lo, hi = ('y1', 'y2') if axis == 'y' else ('x1', 'x2')
    bs = sorted(boxes, key=lambda b: b[lo])
    best = None; cur_max = bs[0][hi]; cut = None
    for b in bs[1:]:
        if b[lo] - cur_max > gap and (best is None or b[lo] - cur_max > best):
            best = b[lo] - cur_max; cut = b[lo]
        cur_max = max(cur_max, b[hi])
    if cut is None:
        return None
    return [b for b in bs if b[lo] < cut], [b for b in bs if b[lo] >= cut]

def order_xy_cut(boxes, depth=0):
    if len(boxes) <= 1 or depth > 12:
        return sorted(boxes, key=lambda b: (round(b['y'] / 14), b['x']))
    sp = _gap_split(boxes, 'y', gap=22)
    if sp is None:
        sp = _gap_split(boxes, 'x', gap=40)
    if sp is None:
        return sorted(boxes, key=lambda b: (round(b['y'] / 14), b['x']))
    a, b = sp
    return order_xy_cut(a, depth + 1) + order_xy_cut(b, depth + 1)

def filter_ocr_boxes(lines):
    kept = []
    for l in lines:
        t = unicodedata.normalize('NFKC', l['text']).strip()
        if not t or l['score'] < 0.55:
            continue
        if WM_RE.match(t.replace(' ', '')):
            continue
        r = strip_watermark(t)
        if NOISE_RE.match(r):
            continue
        if cjk_count(r) == 0 and sum(ch.isalpha() for ch in r) < 3:
            continue
        if cjk_count(r) < 2 and cjk_count(t) <= 3 and len(r) < 4:
            continue
        l = dict(l); l['text'] = r if r else t
        kept.append(l)
    kept.sort(key=lambda l: (l['y'], l['x']))
    return kept

def merge_clean_lines(boxes):
    rows = group_rows_by_y(boxes)
    merged = []
    for r in rows:
        items = r['items']
        parts = []
        prev_x2 = None
        for it in items:
            parts.append((' ' if prev_x2 is not None and it['x'] - prev_x2 > 60 else '') + it['text'])
            prev_x2 = it['x2']
        text = re.sub(r'\s+', ' ', ''.join(parts)).strip()
        xs1 = min(it['x1'] for it in items)
        xs2 = max(it['x2'] for it in items)
        ys1 = min(it['y1'] for it in items)
        ys2 = max(it['y2'] for it in items)
        merged.append({'text': text, 'x1': xs1, 'x2': xs2, 'y1': ys1, 'y2': ys2,
                       'y': (ys1 + ys2) / 2, 'x': xs1})
    ded = dedupe_lines(merged)
    ordered = order_xy_cut(ded)
    return [l['text'] for l in ordered]

def image_pixel_profile(blob):
    """返回 (colored_ratio, has_connector_lines)：按 sha 缓存后每图只算一次。"""
    im = flatten_to_rgb(Image.open(io.BytesIO(blob)))
    has_conn = detect_connector_lines(im)
    thumb = im.copy()
    thumb.thumbnail((400, 400))
    arr = np.asarray(thumb).astype(int)
    colored = float(((arr.max(axis=2) - arr.min(axis=2)) > 40).mean()) if arr.ndim == 3 else 0.0
    return colored, has_conn

# ---------------- VL (Ollama) ----------------
def vl_transcribe(args):
    key, sha, jpg_bytes, model, url = args
    b64 = base64.b64encode(jpg_bytes).decode()
    payload = {'model': model, 'prompt': VL_PROMPT, 'images': [b64], 'stream': False,
               'options': {'temperature': 0, 'num_ctx': 4096, 'num_predict': 900, 'use_mmap': True},
               'keep_alive': '5m'}
    err = 'unknown error'
    for attempt in range(2):
        try:
            t0 = time.time()
            req = urllib.request.Request(url.rstrip('/') + '/api/generate',
                                         data=json.dumps(payload).encode(),
                                         headers={'Content-Type': 'application/json'})
            with urllib.request.urlopen(req, timeout=900) as r:
                out = json.load(r)
            text = (out.get('response') or '').strip()
            if text:
                return key, sha, {'text': text, 'model': model,
                                  'sec': round(time.time() - t0, 1),
                                  'tokens': out.get('eval_count')}
            err = f"empty response done_reason={out.get('done_reason')}"
        except Exception as e:
            err = f'{type(e).__name__}: {e}'
        time.sleep(3)
    return key, sha, {'error': err}

# ---------------- pptx ----------------
def iter_shapes(shapes):
    items = []
    for sh in shapes:
        try:
            top = sh.top if sh.top is not None else 0
            left = sh.left if sh.left is not None else 0
        except Exception:
            top = left = 0
        items.append((top, left, sh))
    items.sort(key=lambda t: (t[0] // 50000, t[1]))
    for _, _, sh in items:
        if sh.shape_type == MSO_SHAPE_TYPE.GROUP:
            yield from iter_shapes(sh.shapes)
        else:
            yield sh

def shape_text(sh):
    if not getattr(sh, 'has_text_frame', False):
        return ''
    paras = []
    for p in sh.text_frame.paragraphs:
        t = ''.join(r.text for r in p.runs).strip()
        if t:
            paras.append(('  ' * p.level) + t)
    return '\n'.join(paras)

def compress_jpg(blob, max_width, quality):
    im = flatten_to_rgb(Image.open(io.BytesIO(blob)))
    if im.width > max_width:
        im = im.resize((max_width, round(im.height * max_width / im.width)), Image.Resampling.LANCZOS)
    buf = io.BytesIO()
    im.save(buf, 'JPEG', quality=quality, optimize=True)
    return buf.getvalue(), im.size

def save_json(path, obj):
    p = Path(path); p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(obj, ensure_ascii=False), encoding='utf-8')

OCR_CACHE_VERSION = 2  # v2：OCR 输入修正（alpha 白底合成），旧缓存整体作废重算

def load_versioned_cache(path, version, label):
    """读版本化缓存：只认 {version, entries}。

    文件不存在返回空缓存；JSON 损坏直接报错（不静默丢整份缓存）；
    版本不符或旧裸 {sha: ...} 格式整份作废、重算。
    """
    p = Path(path)
    if not p.exists():
        return {}
    try:
        data = json.loads(p.read_text(encoding='utf-8'))
    except (ValueError, OSError) as e:
        raise SystemExit(f'{label} 缓存损坏，无法解析 {p}：{e}（修好或删掉该文件后重跑）') from e
    if not isinstance(data, dict) or data.get('version') != version:
        if data:
            print(f'{label} 缓存版本不符（{p}）：整份作废重算', file=sys.stderr)
        return {}
    entries = data.get('entries')
    return entries if isinstance(entries, dict) else {}

def load_ocr_cache(path):
    return load_versioned_cache(path, OCR_CACHE_VERSION, 'OCR')

def save_ocr_cache(path, entries):
    save_json(path, {'version': OCR_CACHE_VERSION, 'entries': entries})

VL_CACHE_VERSION = 3  # v3：VL_PROMPT 明确章节标题层级 / mermaid 边界 / 表格与网页截图规则；旧缓存整体作废重算

def load_vl_cache(path):
    return load_versioned_cache(path, VL_CACHE_VERSION, 'VL')

def save_vl_cache(path, entries):
    save_json(path, {'version': VL_CACHE_VERSION, 'entries': entries})

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('pptx'); ap.add_argument('out_dir')
    ap.add_argument('--max-width', type=int, default=1000)
    ap.add_argument('--quality', type=int, default=75)
    ap.add_argument('--workers', type=int, default=4)
    ap.add_argument('--min-ocr-chars', type=int, default=10)
    ap.add_argument('--skip-notes', action='store_true')
    ap.add_argument('--vl', dest='vl', action='store_true', default=True)
    ap.add_argument('--no-vl', dest='vl', action='store_false')
    ap.add_argument('--vl-model', default='qwen3-vl:8b-instruct-q4_K_M')
    ap.add_argument('--vl-url', default='http://127.0.0.1:11434')
    ap.add_argument('--vl-workers', type=int, default=2)
    ap.add_argument('--state-dir', default=str(Path(__file__).resolve().parent))
    args = ap.parse_args()

    src = Path(args.pptx); stem = src.stem
    out_dir = Path(args.out_dir); out_dir.mkdir(parents=True, exist_ok=True)
    img_dir = out_dir / 'images' / stem
    img_dir.mkdir(parents=True, exist_ok=True)
    state = Path(args.state_dir)
    ocr_cache_path = state / 'ocr_cache.json'
    vl_cache_path = state / 'vl_cache.json'
    ocr_cache = load_ocr_cache(ocr_cache_path)
    vl_cache = load_vl_cache(vl_cache_path)

    prs = Presentation(str(src))
    slides_data = []
    img_jobs = []    # (key, blob)
    key_meta = {}    # key -> {sha, w, h, size}

    for sno, slide in enumerate(prs.slides, 1):
        texts = []; pics = []
        for sh in iter_shapes(slide.shapes):
            if sh.shape_type == MSO_SHAPE_TYPE.PICTURE or getattr(sh, 'image', None) is not None:
                try:
                    blob = sh.image.blob; ext = (sh.image.ext or 'png').lower()
                except Exception:
                    continue
                sha = hashlib.sha1(blob).hexdigest()
                try:
                    w, h = Image.open(io.BytesIO(blob)).size
                except Exception:
                    w = h = 0
                idx = len(pics) + 1
                key = f's{sno:03d}_{idx}'
                pics.append({'key': key, 'sha': sha, 'w': w, 'h': h, 'size': len(blob)})
                key_meta[key] = {'sha': sha, 'w': w, 'h': h, 'size': len(blob)}
                img_jobs.append((key, blob))
            else:
                t = shape_text(sh)
                if t:
                    texts.append(t)
        notes = ''
        try:
            if slide.has_notes_slide and not args.skip_notes:
                tf = slide.notes_slide.notes_text_frame
                if tf is not None:
                    notes = tf.text.strip()
        except Exception:
            notes = ''
        slides_data.append({'no': sno, 'texts': texts, 'pics': pics, 'notes': notes})

    # 去掉出现在 >=40% 页面的短重复页眉/标题
    line_freq = Counter()
    for sd in slides_data:
        for ln in {ln.strip() for t in sd['texts'] for ln in t.split('\n') if ln.strip()}:
            line_freq[ln] += 1
    thresh = max(2, int(len(slides_data) * 0.4))
    repeated = {ln for ln, c in line_freq.items() if c >= thresh and len(ln) <= 15}
    for sd in slides_data:
        nt = []
        for t in sd['texts']:
            kl = [ln for ln in t.split('\n') if ln.strip() not in repeated]
            if any(l.strip() for l in kl):
                nt.append('\n'.join(kl))
        sd['texts'] = nt

    # OCR（多进程，按 sha1 缓存）
    todo = []
    seen = set()
    for key, blob in img_jobs:
        sha = key_meta[key]['sha']
        if sha in ocr_cache or sha in seen:
            continue
        seen.add(sha); todo.append((key, blob))
    if todo:
        if args.workers > 1 and len(todo) > 1:
            with ProcessPoolExecutor(max_workers=args.workers) as ex:
                for key, lines in ex.map(ocr_bytes, todo, chunksize=2):
                    ocr_cache[key_meta[key]['sha']] = lines
        else:
            for key, blob in todo:
                ocr_cache[key_meta[key]['sha']] = ocr_bytes((key, blob))[1]
        save_ocr_cache(ocr_cache_path, ocr_cache)
    print(f'OCR: {len(img_jobs)} imgs, new={len(todo)}')

    # 决定保留/丢弃 + 需要 VL 的图
    report = {'pptx': str(src), 'slides': len(slides_data), 'kept': [], 'dropped': [],
              'empty_slides': [], 'vl_used': [], 'vl_failed': [], 'vl_rejected': [], 'ocr_only': []}
    blob_by_key = dict(img_jobs)
    kept_by_sha = {}
    pixel_profile = {}  # sha -> (colored_ratio, has_connectors)
    plan = []  # per slide: list of (pic_entry, rel_path or None, decision dict)
    vl_jobs = {}   # sha -> (jpg_bytes, key)
    for sd in slides_data:
        sno = sd['no']
        slide_text = '\n'.join(sd['texts']).strip()
        slide_chars = len(re.sub(r'\s+', '', slide_text))
        for pic in sd['pics']:
            key = pic['key']; sha = pic['sha']
            raw = ocr_cache.get(sha, [])
            boxes = filter_ocr_boxes(raw)
            base_lines = merge_clean_lines(boxes)
            ocr_chars = len(re.sub(r'[\s，。、；：,.!?！？\-]', '', '\n'.join(base_lines)))
            stats = stats_for(raw, base_lines)
            if sha in pixel_profile:
                colored_ratio, has_conn = pixel_profile[sha]
            else:
                colored_ratio, has_conn = image_pixel_profile(blob_by_key[key])
                pixel_profile[sha] = (colored_ratio, has_conn)
            itype = classify_image(raw, base_lines, pic['w'], pic['h'],
                                   colored_ratio=colored_ratio, has_connectors=has_conn)
            if not should_keep(itype, ocr_chars, args.min_ocr_chars):
                report['dropped'].append({'slide': sno, 'key': key, 'kb': round(pic['size'] / 1024),
                                          'wh': [pic['w'], pic['h']], 'ocr_chars': ocr_chars,
                                          'reason': 'no_text_or_decor'})
                continue
            sigs = layout_signals(boxes, pic['w'])
            itype, lines = apply_image_type(itype, raw, boxes, base_lines)
            need_vl = needs_vl(args.vl, True, itype, slide_chars, stats, sigs)
            jpg, (nw, nh) = compress_jpg(blob_by_key[key], args.max_width, args.quality)
            if sha in kept_by_sha:
                rel = kept_by_sha[sha]
            else:
                fname = key + '.jpg'
                (img_dir / fname).write_bytes(jpg)
                rel = f'images/{stem}/{fname}'
                kept_by_sha[sha] = rel
            report['kept'].append({'slide': sno, 'key': key, 'file': rel, 'kb': round(len(jpg) / 1024),
                                   'orig': [pic['w'], pic['h']], 'new': [nw, nh],
                                   'ocr_chars': ocr_chars, 'type': itype,
                                   'layout_signals': sigs, 'vl': bool(need_vl)})
            if need_vl and sha not in vl_cache and sha not in vl_jobs:
                vl_jobs[sha] = (jpg, key)
            plan.append({'slide': sno, 'key': key, 'sha': sha, 'rel': rel, 'lines': lines,
                         'type': itype, 'need_vl': need_vl, 'slide_chars': slide_chars})

    # VL（Ollama，多线程并发）
    fresh_vl_shas = set()
    if vl_jobs:
        ocr_text_by_sha: dict[str, str] = {}
        for p in plan:
            if p['sha'] in vl_jobs:
                ocr_text_by_sha.setdefault(p['sha'], '\n'.join(x for x in p['lines'] if x.strip()))
        jobs = [(vl_jobs[sha][1], sha, vl_jobs[sha][0], args.vl_model, args.vl_url) for sha in vl_jobs]
        print(f'VL: {len(jobs)} images -> {args.vl_model} @ {args.vl_url} (workers={args.vl_workers})')
        t0 = time.time()
        with ThreadPoolExecutor(max_workers=args.vl_workers) as ex:
            for n, (key, sha, res) in enumerate(ex.map(vl_transcribe, jobs), 1):
                if 'error' in res:
                    report['vl_failed'].append({'key': key, 'sha': sha, 'error': res['error']})
                elif not accept_vl_text(res.get('text'), ocr_text_by_sha.get(sha, '')):
                    report['vl_rejected'].append({'key': key, 'sha': sha, 'reason': 'degenerate_output'})
                else:
                    vl_cache[sha] = res
                    fresh_vl_shas.add(sha)
                if n % 10 == 0 or n == len(jobs):
                    print(f'  VL {n}/{len(jobs)} elapsed={round(time.time() - t0)}s')
        save_vl_cache(vl_cache_path, vl_cache)

    # 组装 md
    md = [f'# {stem}', '',
          f'> 来源：{src.name}（{len(slides_data)} 页）｜图片已压缩（宽≤{args.max_width}px, q{args.quality}）｜'
          f'文字由本地 OCR / 视觉模型转写，可能有误差，以原图为准。', '']
    plan_by_slide = {}
    for p in plan:
        plan_by_slide.setdefault(p['slide'], []).append(p)
    for sd in slides_data:
        sno = sd['no']
        slide_text = '\n'.join(sd['texts']).strip()
        parts = []
        if slide_text:
            parts.append(slide_text)
        for p in plan_by_slide.get(sno, []):
            parts.append(f"![{p['key']}]({md_url(p['rel'])})")
            vl = vl_cache.get(p['sha']) if p['need_vl'] else None
            ocr_text = '\n'.join(x for x in p['lines'] if x.strip())
            vl_text = choose_vl_text(vl.get('text') if vl else None, ocr_text)
            if vl_text:
                vl_text = strip_all_images(vl_text).strip()
            if vl_text:
                parts.append(vl_text)
                if p['need_vl'] and vl:
                    entry = {'key': p['key'], 'model': vl.get('model'), 'sec': vl.get('sec')}
                    if p['sha'] not in fresh_vl_shas:
                        entry['cached'] = True
                    report['vl_used'].append(entry)
            else:
                if p['need_vl'] and vl:
                    reason = 'degenerate_output' if p['sha'] in fresh_vl_shas else 'cached_rejected'
                    report['vl_rejected'].append({'key': p['key'], 'sha': p['sha'], 'reason': reason})
                lines = [x for x in p['lines'] if x.strip()]
                if lines:
                    if len(lines) > 1:
                        parts.append('\n'.join('- ' + x for x in lines))
                    else:
                        parts.append(lines[0])
                if p['need_vl']:
                    report['ocr_only'].append({'key': p['key'], 'sha': p['sha']})
        notes = sd['notes']
        if notes and len(notes) > 3:
            parts.append('> 备注：' + notes.replace('\n', ' '))
        # 输出阶段就剥掉视觉模型幻觉出来的外部图片链接 / 占位示意图注记（上游拦截，不等事后清理）
        body = strip_external_images('\n\n'.join(parts)).strip()
        if not body:
            report['empty_slides'].append(sno)
            continue
        md.append(f'## page {sno}')
        md.append('')
        md.append(body)
        md.append('')

    out_md = out_dir / (stem + '.md')
    out_md.write_text('\n'.join(md), encoding='utf-8')
    save_json(state / 'reports' / (stem + '.report.json'), report)
    print(json.dumps({'slides': len(slides_data), 'md_kb': round(out_md.stat().st_size / 1024, 1),
                      'imgs': len(list(img_dir.glob('*.jpg'))),
                      'imgs_kb': round(sum(f.stat().st_size for f in img_dir.glob('*.jpg')) / 1024),
                      'kept': len(report['kept']), 'dropped': len(report['dropped']),
                      'vl': len(report['vl_used']), 'vl_failed': len(report['vl_failed'])},
                     ensure_ascii=False))

if __name__ == '__main__':
    main()
