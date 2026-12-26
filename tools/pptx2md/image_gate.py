#!/usr/bin/env python3
"""图像分类准入、版面/行序异常检测与 VL 输出接受检查（pptx2md 管线共用）。

只用 stdlib + numpy/PIL（连接线检测需要像素分析）。
所有阈值都偏保守：宁可少送 VL，也不把正常单栏文字误判成版面异常。
"""
from __future__ import annotations

import math
import re
import statistics
from collections.abc import Sequence
from typing import NamedTuple

import numpy as np

CJK_RE = re.compile(r'[\u4e00-\u9fff]')
LONG_ASCII_RE = re.compile(r'[A-Za-z]{8,}')
URL_RE = re.compile(r'https?://|www\.|://|\.(?:com|cn|net)\b', re.I)
ALNUM_MIX_RE = re.compile(r'[A-Za-z]\d{2,}[A-Za-z]|\d{2,}[A-Za-z]{2,}\d')
BROWSER_RE = re.compile(r'Internet|Explorer|Chrome|Firefox|Microsoft|Edge浏览器', re.I)
_OPEN_PARENS = '（(【[「『'
_CLOSE_PARENS = '）)】]」』'
_END_PUNCT = '。！？；，、,.;:!?）)]】」』'
_START_PUNCT = '，。！？；、,.;:!?（([【「『'
UI_WORDS = (
    '关闭此网页', '确定', '取消', '返回', '登录', '注册', '搜索', '提醒您',
    '浏览器', '地址栏', '网页', '网站', '拦截', '访问', '密码', '输入框',
    '我的订单', '账号', '商户', '网银', '验证码',
)
COMMON_WORDS = (
    '的是', '我们', '一个', '可以', '这个', '进行', '以及', '或者', '但是', '因为',
    '所以', '如果', '就是', '不是', '没有', '什么', '时候', '通过', '企业', '市场',
    '营销', '电子', '商务', '网络', '安全', '信息', '系统', '技术', '服务', '管理',
    '产品', '用户', '消费者', '发展', '经济', '合作', '过程', '关系', '模式', '支付',
    '数据', '交易', '平台', '顾客', '需求', '价值', '战略', '方式', '活动', '组织',
    '社会', '国家', '世界', '问题', '方法', '研究', '分析', '个人', '不同', '相关',
    '主要', '包括', '具有', '使用', '需要', '提供', '实现', '建立', '形成', '影响',
    '产生', '出现', '开始', '继续', '已经', '正在', '不断', '同时', '此外', '因此',
    '从而', '以上', '以下', '其中', '之间', '方面', '领域', '内容', '特点', '作用',
    '意义', '目标', '功能', '结构', '类型', '分类', '阶段', '步骤', '条件', '原因',
    '结果', '效果', '优势', '劣势', '风险', '控制', '保护', '认证', '加密', '签名',
    '证书', '协议', '网站', '网页', '客户', '供应商', '竞争', '分销', '政府', '机构',
)
COMMON_BIGRAMS = frozenset(
    word[i:i + 2] for word in COMMON_WORDS for i in range(len(word) - 1)
)


class OCRStats(NamedTuple):
    avg_score: float
    lines_count: int
    med_len: float
    short_ratio: float


def stats_for(raw_boxes: Sequence[dict], lines: Sequence[str]) -> OCRStats:
    """由 OCR 原始框 + 清洗后的行构造 OCRStats（分类/VL 触发共用同一份统计口径）。"""
    raw = list(raw_boxes or [])
    avg_score = (sum(float(b.get('score', 0)) for b in raw) / len(raw)) if raw else 0.0
    lens = [_text_len(t) for t in lines if t and t.strip()]
    med_len = statistics.median(lens) if lens else 0.0
    short_ratio = (sum(1 for n in lens if n <= 6) / len(lens)) if lens else 0.0
    return OCRStats(avg_score, len(lens), med_len, short_ratio)


def fragmented(stats: OCRStats) -> bool:
    """短标签碎片判据（流程图/结构图标签）：大量短行或短行占比高。分类与 VL 触发共用。"""
    return (
        (stats.lines_count >= 3 and stats.med_len <= 10)
        or (stats.lines_count >= 4 and (stats.med_len <= 8 or stats.short_ratio > 0.25))
        or (stats.lines_count >= 2 and stats.short_ratio >= 0.6)
    )


def _text_len(text: str) -> int:
    return len(re.sub(r'\s+', '', text or ''))


def _cjk_len(text: str) -> int:
    return len(CJK_RE.findall(text or ''))


def has_unbalanced_parens(text: str) -> bool:
    depth = 0
    for ch in text:
        if ch in _OPEN_PARENS:
            depth += 1
        elif ch in _CLOSE_PARENS:
            depth -= 1
            if depth < 0:
                return True
    return depth != 0


def _horizontal_empty_gutters(boxes: Sequence[dict], image_w: float, min_gap: float) -> list[tuple[float, float]]:
    if image_w <= 0:
        return []
    n = int(math.ceil(image_w))
    diff = [0] * (n + 2)
    for b in boxes:
        a = max(0, int(math.floor(b['x1'])))
        z = min(n, int(math.ceil(b['x2'])))
        if z <= a:
            continue
        diff[a] += 1
        diff[z] -= 1
    runs: list[tuple[float, float]] = []
    cov = 0
    start = None
    for x in range(n):
        cov += diff[x]
        if cov == 0 and start is None:
            start = x
        elif cov > 0 and start is not None:
            if x - start >= min_gap:
                runs.append((float(start), float(x)))
            start = None
    if start is not None and n - start >= min_gap:
        runs.append((float(start), float(n)))
    return runs


def group_rows_by_y(boxes: Sequence[dict], row_tol: float = 14.0) -> list[dict]:
    """按 y 邻近合并 OCR 行的共用分组（每行 items 按 x 排序，y 为加权均值）。"""
    kept = sorted(boxes, key=lambda b: (b['y'], b['x']))
    rows: list[dict] = []
    for b in kept:
        if rows and abs(b['y'] - rows[-1]['y']) < row_tol:
            rows[-1]['items'].append(b)
            n = len(rows[-1]['items'])
            rows[-1]['y'] = (rows[-1]['y'] * (n - 1) + b['y']) / n
        else:
            rows.append({'y': b['y'], 'items': [b]})
    for row in rows:
        row['items'].sort(key=lambda b: b['x'])
    return rows


def _bigram_hit_rate(text: str) -> tuple[int, float]:
    cjk = ''.join(CJK_RE.findall(text or ''))
    if len(cjk) < 2:
        return len(cjk), 0.0
    bigrams = [cjk[i:i + 2] for i in range(len(cjk) - 1)]
    hits = sum(1 for bg in bigrams if bg in COMMON_BIGRAMS)
    return len(cjk), hits / len(bigrams)


def _has_lexicon_break(texts: Sequence[str]) -> bool:
    """长段中文常用二字词命中率骤降（OCR 乱码/串行近似判定）。

    以同一张图里长行（>=16 汉字）的命中率中位数为基线：整体基线极低（整页乱码）
    或某长行（>=24 字）跌到基线 1/3 以下才报，避免正常中文专有名词误报。
    """
    items: list[tuple[int, float]] = []
    total_cjk = 0
    for t in texts:
        n, rate = _bigram_hit_rate(t)
        total_cjk += n
        if n >= 16:
            items.append((n, rate))
    if not items:
        return False
    base = statistics.median(r for _n, r in items)
    if base < 0.04:
        return total_cjk >= 32
    return any(n >= 24 and r < base / 3 for n, r in items)


def layout_signals(boxes: Sequence[dict], image_w: float) -> list[str]:
    """返回命中的版面/行序异常信号名（空列表 = 正常）。

    信号：
      - gutter: 多栏垂直空白 gutter（两侧都有 >=2 个文本框且纵向重叠）
      - row_gap: 同一行内相邻文本框 x 间距过大（列被串行拼接）
      - script_break: 中英/数字边界断裂（括号不闭合夹长英文词、字母数字多段连写；不误伤 Internet网络 / 100M 等正常混排）
      - semantic_break: 同一行左右两段成句文字无标点直接拼接（半句不连贯）
      - lexicon_break: 长段中文常用二字词命中率相对同图基线骤降（轻量词表近似 n-gram 断裂）
    """
    boxes = [b for b in (boxes or []) if _text_len(b.get('text', '')) > 0]
    if not boxes:
        return []
    signals: list[str] = []

    # 1) 多栏垂直空白 gutter：忽略横跨大半幅的标题框
    if len(boxes) >= 4 and image_w > 0:
        narrow = [b for b in boxes if (b['x2'] - b['x1']) <= 0.6 * image_w]
        if len(narrow) >= 4:
            min_gap = max(12.0, 0.04 * image_w)
            for a, z in _horizontal_empty_gutters(narrow, image_w, min_gap):
                left = [b for b in narrow if b['x2'] <= a]
                right = [b for b in narrow if b['x1'] >= z]
                if len(left) < 2 or len(right) < 2:
                    continue
                ly1 = min(b['y1'] for b in left)
                ly2 = max(b['y2'] for b in left)
                ry1 = min(b['y1'] for b in right)
                ry2 = max(b['y2'] for b in right)
                if min(ly2, ry2) - max(ly1, ry1) > 0:
                    signals.append('gutter')
                    break

    # 2) 行内 x 间距跳变 + 左右半句不连贯
    row_gap = False
    semantic = False
    for row in group_rows_by_y(boxes):
        items = row['items']
        for prev, cur in zip(items, items[1:], strict=False):
            gap = cur['x1'] - prev['x2']
            if gap <= 0:
                continue
            pt = prev['text'].strip()
            ct = cur['text'].strip()
            if gap >= max(60.0, 0.08 * image_w) and _text_len(pt) >= 2 and _text_len(ct) >= 2:
                row_gap = True
            if (gap >= max(24.0, 0.04 * image_w) and _text_len(pt) >= 5 and _text_len(ct) >= 4
                    and not re.search(f'[{re.escape(_END_PUNCT)}]$', pt)
                    and not re.match(f'^[{re.escape(_START_PUNCT)}]', ct)
                    and (_cjk_len(pt) >= 6 or _cjk_len(ct) >= 6)):
                semantic = True
    if row_gap:
        signals.append('row_gap')
    if semantic:
        signals.append('semantic_break')

    # 3) 中英/数字边界断裂 + 词表命中骤降
    for b in boxes:
        t = b['text'].strip()
        if not t:
            continue
        if ((has_unbalanced_parens(t) and LONG_ASCII_RE.search(t))
                or ALNUM_MIX_RE.search(t)):
            signals.append('script_break')
            break
    if _has_lexicon_break([b['text'] for b in boxes]):
        signals.append('lexicon_break')
    return signals


def select_annotation_texts(raw_boxes: Sequence[dict], cleaned_boxes: Sequence[dict]) -> list[str]:
    """网页/界面截图只留标注性文字：按字高相对整图 OCR 中位字高筛选（红框大字/标题/印章）。

    以 raw_boxes（含被清洗掉的噪声行）的字高中位数作基准，避免清洗后只剩两三个大字时基准漂移。
    """
    raw_h = [b['y2'] - b['y1'] for b in (raw_boxes or []) if b.get('y2', 0) > b.get('y1', 0)]
    if not raw_h or not cleaned_boxes:
        return []
    med = statistics.median(raw_h)
    if med <= 0:
        return []
    threshold = med * 1.2
    kept = sorted(
        (b for b in cleaned_boxes
         if (b['y2'] - b['y1']) >= threshold and _text_len(b.get('text', '')) > 0),
        key=lambda b: (b['y'], b['x']),
    )
    return [b['text'].strip() for b in kept]


def apply_image_type(itype: str, raw_boxes: Sequence[dict], cleaned_boxes: Sequence[dict],
                     base_lines: Sequence[str]) -> tuple[str, list[str]]:
    """按图像类型决定实际写入 md 的文本：web_screenshot 只留标注文字；
    抽不到任何标注文字（字高均匀的正文页被误判时）回退 text + OCR 原文，避免整页正文丢失。"""
    if itype != 'web_screenshot':
        return itype, list(base_lines)
    ann = select_annotation_texts(raw_boxes, cleaned_boxes)
    if not ann:
        return 'text', list(base_lines)
    return itype, ann


def _scan_segments(mask, min_len: int) -> list[dict]:
    """扫描二值图里的长直线段，返回合并后的包围盒列表（x1,x2,y1,y2）。"""
    h, _w = mask.shape
    segs: list[dict] = []
    open_segs: list[dict] = []
    for y in range(h):
        row = mask[y]
        if not row.any():
            open_segs = []
            continue
        padded = np.concatenate(([0], row.astype(np.int8), [0]))
        d = np.diff(padded)
        starts = np.where(d == 1)[0]
        ends = np.where(d == -1)[0]
        runs = [(int(s), int(e)) for s, e in zip(starts, ends, strict=False) if e - s >= min_len]
        new_open: list[dict] = []
        used: set[int] = set()
        for s, e in runs:
            matched = None
            for i, seg in enumerate(open_segs):
                if i in used:
                    continue
                if seg['last_y'] >= y - 1 and not (e < seg['x1'] - 3 or s > seg['x2'] + 3):
                    matched = seg
                    used.add(i)
                    break
            if matched is not None:
                matched['x1'] = min(matched['x1'], s)
                matched['x2'] = max(matched['x2'], e)
                matched['last_y'] = y
                new_open.append(matched)
            else:
                seg = {'x1': s, 'x2': e, 'y': y, 'last_y': y}
                segs.append(seg)
                new_open.append(seg)
        open_segs = new_open
    return [{'x1': s['x1'], 'x2': s['x2'], 'y1': s['y'], 'y2': s['last_y'] + 1} for s in segs]


def _dedupe_positions(vals: Sequence[float], tol: float = 6.0) -> list[float]:
    out: list[float] = []
    for v in sorted(vals):
        if not out or v - out[-1] > tol:
            out.append(v)
    return out


def _evenly_spaced(vals: Sequence[float], min_count: int = 3) -> bool:
    if len(vals) < min_count:
        return False
    gaps = [b - a for a, b in zip(vals, vals[1:], strict=False)]
    mean = sum(gaps) / len(gaps)
    return mean > 0 and all(abs(g - mean) <= 0.35 * mean for g in gaps)


def is_table_grid(hsegs: Sequence[dict], vsegs: Sequence[dict]) -> bool:
    """规则网格（>=3 条等距横线 + >=3 条等距竖线相交）判为表格边框，不作为逻辑图连线。"""
    h_pos = _dedupe_positions([(s['y1'] + s['y2']) / 2 for s in hsegs])
    v_pos = _dedupe_positions([(s['x1'] + s['x2']) / 2 for s in vsegs])
    return _evenly_spaced(h_pos) and _evenly_spaced(v_pos)


def detect_connector_lines(im) -> bool:
    """像素级轻量检测：是否存在连成一体的长直线框线/连接线（>=5 段且横竖都有、最大连通块>=5）。"""
    gray_im = im.convert('L') if hasattr(im, 'convert') else im
    if gray_im.width > 800:
        nh = max(1, round(gray_im.height * 800 / gray_im.width))
        gray_im = gray_im.resize((800, nh))
    a = np.asarray(gray_im)
    if a.ndim != 2 or a.shape[0] < 8 or a.shape[1] < 8:
        return False
    dark = a < 170
    if dark.mean() > 0.5:
        dark = ~dark
    h, w = dark.shape
    h_min = max(16, int(0.12 * w))
    v_min = max(16, int(0.12 * h))
    hsegs = _scan_segments(dark, h_min)
    vtrans = _scan_segments(dark.T, v_min)
    vsegs = [{'x1': s['y1'], 'x2': s['y2'], 'y1': s['x1'], 'y2': s['x2']} for s in vtrans]
    segs = hsegs + vsegs
    if len(segs) < 5:
        return False
    parent = list(range(len(segs)))

    def find(i: int) -> int:
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    def union(i: int, j: int) -> None:
        ri, rj = find(i), find(j)
        if ri != rj:
            parent[ri] = rj

    def near(a1: dict, b1: dict, tol: int = 4) -> bool:
        return not (a1['x2'] + tol < b1['x1'] or b1['x2'] + tol < a1['x1']
                    or a1['y2'] + tol < b1['y1'] or b1['y2'] + tol < a1['y1'])

    for i in range(len(segs)):
        for j in range(i + 1, len(segs)):
            if near(segs[i], segs[j]):
                union(i, j)
    comps: dict[int, list[int]] = {}
    for i in range(len(segs)):
        comps.setdefault(find(i), []).append(i)
    largest = max(comps.values(), key=len)
    if len(largest) < 5:
        return False
    h_in = [segs[i] for i in largest if i < len(hsegs)]
    v_in = [segs[i] for i in largest if i >= len(hsegs)]
    if not (h_in and v_in):
        return False
    return not is_table_grid(h_in, v_in)


def classify_image(raw_boxes: Sequence[dict] | None, cleaned_lines: Sequence[str] | None,
                   image_w: float, image_h: float, colored_ratio: float = 0.0,
                   has_connectors: bool = False) -> str:
    """图像类型：decor | web_screenshot | logic_diagram | text。"""
    raw = list(raw_boxes or [])
    lines = [t for t in (cleaned_lines or []) if t and t.strip()]
    if not lines:
        return 'decor'
    raw_text = '\n'.join(b.get('text', '') for b in raw)
    url_cues = len(URL_RE.findall(raw_text))
    ui_cues = sum(1 for w in UI_WORDS if w in raw_text)
    stats = stats_for(raw, lines)
    small = 0 < image_w <= 700 and 0 < image_h <= 450
    sparse = len(lines) <= 3
    browser_cue = bool(BROWSER_RE.search(raw_text)) and len(raw) >= 8
    # UI 词本身在电商/网银课件正文里很常见：必须同时有结构线索（浏览器/URL/稀疏/低分）才判网页截图
    ui_evidence = (ui_cues >= 3
                   and (browser_cue or url_cues >= 1 or sparse or stats.avg_score < 0.86))
    if (browser_cue
            or (url_cues >= 1 and (len(raw) >= 6 or ui_cues >= 1))
            or ui_evidence
            or (small and colored_ratio >= 0.02 and sparse and stats.avg_score < 0.86 and len(raw) <= 6)):
        return 'web_screenshot'
    if has_connectors and fragmented(stats):
        return 'logic_diagram'
    return 'text'


def should_keep(image_type: str, ocr_chars: int, min_ocr_chars: int) -> bool:
    """保留判定：装饰图丢弃；文字不足但属逻辑图仍保留（短标签也要送 VL 重建骨架）。"""
    if image_type == 'decor':
        return False
    return ocr_chars >= min_ocr_chars or image_type == 'logic_diagram'


def needs_vl(vl_enabled: bool, useful: bool, image_type: str, slide_chars: int,
             stats: OCRStats, signals: Sequence[str]) -> bool:
    """视觉模型触发判定：slide_chars<30 且（低分/碎片/版面异常/逻辑图）。网页截图不送。"""
    if not (vl_enabled and useful) or slide_chars >= 30:
        return False
    if image_type == 'web_screenshot':
        return False
    if image_type == 'logic_diagram':
        return True
    return stats.avg_score < 0.88 or fragmented(stats) or bool(signals)


def accept_vl_text(vl_text: str | None, ocr_text: str | None = '') -> bool:
    """VL 输出接受检查：空/纯空白/纯标点/高度重复/远短于 OCR 视为退化，回退 OCR。"""
    if not vl_text:
        return False
    t = vl_text.strip()
    if not t:
        return False
    if re.fullmatch(r'`{3,}\w*\s*`{3,}', t):
        return False
    norm = re.sub(r'\s+', '', t)
    if len(norm) < 4:
        return False
    if not re.search(r'[\u4e00-\u9fffA-Za-z0-9]', norm):
        return False
    if len(set(norm)) <= max(1.0, len(norm) * 0.15):
        return False
    ocr_norm = re.sub(r'\s+', '', ocr_text or '')
    too_short = len(ocr_norm) >= 20 and len(norm) < max(4.0, min(20.0, len(ocr_norm) * 0.2))
    return not too_short


def choose_vl_text(vl_text: str | None, ocr_text: str | None = '') -> str | None:
    """返回可用的 VL 文本；不接受则返回 None（调用方回退 OCR 行）。"""
    return (vl_text or '').strip() if accept_vl_text(vl_text, ocr_text) else None
