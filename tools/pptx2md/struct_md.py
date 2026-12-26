#!/usr/bin/env python3
"""qwen3:8b 文本后处理：逐页结构化（层级/列表/mermaid/讲解段）+ 每课件本章大纲（stdlib only）。

在 OCR/VL 产物（md）之上工作，不回看图片；Ollama 调用见 ollama_client.chat（think:false）。
- 结构化：图片行经 split_images() 抽出、不进模型输入（8b 会丢/搬走/编造图片行），
  文本过 validate_struct_output() 护栏（无新图片语法/外链、无 #/## 标题、数字不丢、
  长度 max(min(oc,8), 0.6*oc)–oc*6+800、围栏闭合、mermaid 不丢），
  再用 reinsert_images() 按原文锚点回插图片行、normalize_struct_output() 把越级标题压回 ####；
  被拒/出错回退原文且不写缓存；按页原文 sha256 缓存（struct_cache.json，版本化，改提示词必须升版）。
- 大纲：按页索引（page N | 标题/首句）生成两级大纲，validate_outline() 校验列表格式、
  每条带（page a–b）、缩进 ≤2（clean_outline 先把 >2 级压成二级）、一级条目从 1 连续覆盖 1..max_page；
  严格校验连拒 3 次后降级宽松校验（ok_lenient：每条带页码且在范围内即可），仍不过才不插入；
  缓存命中走同样两级校验（ok_lenient 重放仍 ok_lenient）；大纲段插在文件头之后（幂等替换）。
用法:
  python3 tools/pptx2md/struct_md.py A07电子商务 --apply
  python3 tools/pptx2md/struct_md.py "A07电子商务/第一章 电子商务安全.md" --only-struct --pages 40-42,67 --apply
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import time
from pathlib import Path

from json_cache import load_versioned_cache, save_versioned_cache
from md_links import is_standalone_image_line
from md_pages import iter_fenced_lines, iter_pages, lecture_md_files, page_headings
from ollama_client import OLLAMA_URL, TEXT_MODEL, chat

STRUCT_MODEL = TEXT_MODEL
STRUCT_CACHE_VERSION = 1  # 改 STRUCT_PROMPT / 校验规则必须同时升版（旧缓存整份作废）
OUTLINE_CACHE_VERSION = 2  # 改 OUTLINE_PROMPT 必须同时升版（v2：显式末页 + 每条必带页码）

STRUCT_PROMPT = (
    "你是课件 Markdown 排版整理员：把一页课件转写文本整理成层级清晰、列表化的 Markdown。\n"
    "输入是流水线已经转写好的页面正文（OCR + 视觉模型产物），图片行由外层脚本另行处理。"
    "你只做结构重排，不重写内容。\n"
    "\n"
    "## 输出格式\n"
    "- 只输出整理后的 Markdown 正文：不要开场白、解释、注释，也不要用代码块包裹整段回答"
    "（页面里原有的 mermaid 代码块原样保留）。\n"
    "- 不要输出 # 标题、不要输出 ## page N（文件头与页码标题由外层脚本管理）。\n"
    "- 不要输出任何图片语法（![...](...) 或 <img>）；> 备注：... 原样保留。\n"
    "\n"
    "## 层级与列表\n"
    "- 顶级主题/概念标题用 ###，下一级小节用 ####，不要用更深的 # 标题；\n"
    "- 已有的 ### / #### 标题保留（必要时按上述层级归位），更细的层次用列表缩进（每层两空格）；\n"
    "- 并列概念、并列要点统一用无序列表 - ；\n"
    "- 形如「名称：说明」的条目写成 - **名称**：说明；\n"
    "- 分类下含子项时用嵌套列表：父项后跟两空格缩进的子项；\n"
    "- 原文自带编号（①②③ / 1. 2. 3. / (1)(2)）时保留编号；\n"
    "- 表格用 Markdown 表格（表头 + |---|---| 分隔行），不要拆成列表。\n"
    "\n"
    "## 流程图与讲解段（最高优先级，严格遵守，不许臆造）\n"
    "- 页面已有 mermaid 代码块：原样保留，不要改写；\n"
    "- 出现下列任一情形，必须输出 mermaid 代码块：\n"
    "  1) 带箭头的步骤链（如「明文 → 加密 → 密文」「hash函数 → 消息摘要」）；\n"
    "  2) 按发送方/接收方（或甲/乙）分行列出环节（如各自列出 明文、加密操作、密文）；\n"
    "  3) 按「输入/操作/输出」分项列出流程；\n"
    "  4) 图上标注的步骤文字（如「加密者 加密」「加密(公钥K) 密文」）；\n"
    "  5) 标题含「流程」「示意图」「过程图」「原理图」且正文有加密/解密、发送/接收、签名/验证这类成对环节；\n"
    "- 画法：flowchart LR（横向流程）或 flowchart TD（自上而下）；节点标签只用原文出现过的词，≤10 字；"
    "长句说明留在列表正文，不放进节点；只画原文真实出现的环节与方向，不补全步骤、不臆造节点；\n"
    "- 发送方与接收方可写进同一个 flowchart：用 subgraph 发送方 ... end 与 subgraph 接收方 ... end，"
    "中间用 传输/Internet 节点连接；\n"
    "- 只要输出了 mermaid 代码块且节点数 ≥4，必须紧跟一段「#### 流程说明」：2–4 句，只用原文已有术语和事实，"
    "按原文把整体流向与各环节作用串讲一遍，不添新概念；\n"
    "- mermaid 之后仍保留原有要点列表（列表与 mermaid 并用，不互相替代）；\n"
    "- 并列式、表格式、星形式概念（无先后顺序，且无上述 1–5 情形）禁止用 mermaid，用列表或小节；\n"
    "- 示例 1：输入「发送方：输入明文 → 加密 → 输出密文；接收方：输入密文 → 解密 → 输出明文」"
    "应输出 flowchart LR：明文 --> 加密 --> 密文 --> 解密 --> 明文。\n"
    "- 示例 2：输入「对称加密原理示意图 / 发送方（mary）：明文、加密操作、密文 / 接收方（tom）：密文、解密操作、明文」"
    "应输出 mermaid：明文 --> 加密操作 --> 密文 --> 解密操作 --> 明文，并附 #### 流程说明。\n"
    "\n"
    "## 原文照录\n"
    "- 保持中文原文、英文缩写、数字、单位不变；不改写、不缩写、不概括、不增删要点，"
    "不得改动词句用字（仅允许下列 OCR 形近错字修正）；\n"
    "- 仅允许：为便于阅读补必要的标点/连接符（→、：、；）；修正上下文能确定的明显 OCR 形近错字"
    "（如「私朝K」→「私钥K」）；删除水印/页码/页眉页脚噪声；\n"
    "- 本页没有任何文字时输出空。先按上面的流程图规则判断本页有没有流程，再整理层级与列表。"
)

OUTLINE_PROMPT = (
    "你是课程助教，正在给一份按「## page N」分页的课件 Markdown 写本章大纲。\n"
    "\n"
    "输入是该课件每页的页码与标题/首行索引（形如 page 12 | 标题或首句）。\n"
    "请输出一份两级大纲，方便复习时快速定位页面：\n"
    "\n"
    "- 只用无序列表 - ，最多两级：一级为「一、二、三…」式章节/大主题，二级为小节；\n"
    "- 每一条（含二级条目）都必须以页码范围结尾：（page 3–17），单页写（page 5）；缺页码的行算错；\n"
    "- 一级条目按课件本身顺序覆盖全文所有页：从 page 1 开始，最后一条结束页必须等于末页页码，"
    "各条页码连续、不重叠、不跳页；\n"
    "- 名称取自课件的标题或主题词（简洁，≤14 字）；索引里没有的主题不要编造；\n"
    "- 只输出大纲列表本身，不要「本章大纲」标题、不要开场白和解释、不要代码块。"
)

_URL_RE = re.compile(r'https?://\S+')
_NUM_RE = re.compile(r'\d+(?:\.\d+)?')
_PAGE_HEADING_RE = re.compile(r'^[ \t]*##\s+page\s+\d+', re.M)
_BAD_HEADING_RE = re.compile(r'^#{1,2}(?!#)[ \t]', re.M)
_FENCE_OPEN_RE = re.compile(r'^[ \t]{0,3}(`{3,}|~{3,})')
_BULLET_RE = re.compile(r'^(\s*)[-*+]\s+(.+?)\s*$')
_PAGE_RANGE_RE = re.compile(r'[（(]\s*page\s*(\d+)(?:\s*[–—-]\s*(\d+))?\s*[）)]\s*$')


def text_sha(s: str) -> str:
    """内容指纹（缓存键，非安全用途）：sha256。"""
    return hashlib.sha256(s.encode('utf-8')).hexdigest()


def split_images(body: str) -> tuple[str, list[tuple[int, str]]]:
    """抽出独立成行的图片行：返回 (纯文本, [(gap, 图片行)])，gap = 该图片之前的正文行数。"""
    text_lines: list[str] = []
    images: list[tuple[int, str]] = []
    for line in body.split('\n'):
        if is_standalone_image_line(line):
            images.append((len(text_lines), line.strip()))
        elif line.strip():
            text_lines.append(line.rstrip())
    return '\n'.join(text_lines), images


def _anchor_core(s: str) -> str:
    return re.sub(r'[\s#*_`>\-]+', '', s)


def _fence_mask(lines: list[str]) -> list[bool]:
    """逐行标记该行是否落在围栏代码块里（含围栏行本身）。"""
    mask: list[bool] = []
    in_f = False
    ch = ''
    length = 0
    for line in lines:
        m = _FENCE_OPEN_RE.match(line)
        if m:
            marker = m.group(1)
            if not in_f:
                in_f = True
                ch = marker[0]
                length = len(marker)
            elif marker[0] == ch and len(marker) >= length and line[m.end():].strip() == '':
                in_f = False
            mask.append(True)
        else:
            mask.append(in_f)
    return mask


def fix_fenced_images(text: str) -> str:
    """把误插进围栏代码块里的图片行挪到该围栏之前（修历史产物/缓存，幂等）；围栏不闭合原样返回。"""
    if not _fences_balanced(text):
        return text
    out: list[str] = []
    stack: list[tuple[int, list[str]]] = []
    in_f = False
    ch = ''
    length = 0
    for line in text.split('\n'):
        if in_f and stack and is_standalone_image_line(line):
            stack[-1][1].append(line.strip())
            continue
        m = _FENCE_OPEN_RE.match(line)
        if m:
            marker = m.group(1)
            if not in_f:
                in_f = True
                ch = marker[0]
                length = len(marker)
                stack.append((len(out), []))
            elif marker[0] == ch and len(marker) >= length and line[m.end():].strip() == '':
                in_f = False
                opener_idx, moved = stack.pop()
                if moved:
                    out[opener_idx:opener_idx] = moved + ['']
        out.append(line)
    return '\n'.join(out)


def reinsert_images(out: str, images: list[tuple[int, str]], orig_text: str) -> str:
    """把图片行按原相对位置插回模型输出：用原文前后正文行做锚点定位，锚点找不到则兜底；不插进围栏代码块。"""
    if not images:
        return out
    out_lines = out.split('\n')
    orig_lines = [ln for ln in orig_text.split('\n') if ln.strip()]
    norm_out = [_anchor_core(ln) for ln in out_lines]
    mask = _fence_mask(out_lines)

    def find(anchor: str) -> int:
        core = _anchor_core(anchor)[:16]
        if len(core) < 2:
            return -1
        for j, nl in enumerate(norm_out):
            if not mask[j] and core in nl:
                return j
        return -1

    groups: dict[int, list[str]] = {}
    for gap, img in images:
        pos = -1
        if gap < len(orig_lines):
            pos = find(orig_lines[gap])
        if pos < 0 and gap > 0:
            j = find(orig_lines[gap - 1])
            if j >= 0:
                pos = j + 1
        if pos < 0:
            pos = 0 if gap == 0 else len(out_lines)
        # 插入点不能落在围栏内部（否则图片会被当代码、变成孤儿图）
        while pos < len(out_lines) and mask[pos] and pos > 0:
            pos -= 1
        groups.setdefault(pos, []).append(img)
    new_lines: list[str] = []
    for j, line in enumerate(out_lines):
        if j in groups:
            for img in groups[j]:
                new_lines.append(img)
            new_lines.append('')
        new_lines.append(line)
    if len(out_lines) in groups:
        for img in groups[len(out_lines)]:
            if new_lines and new_lines[-1].strip():
                new_lines.append('')
            new_lines.append(img)
    return '\n'.join(new_lines).strip()


def _fences_balanced(text: str) -> bool:
    in_fence = False
    ch = ''
    length = 0
    for line in text.splitlines():
        m = _FENCE_OPEN_RE.match(line)
        if not m:
            continue
        marker = m.group(1)
        if not in_fence:
            in_fence = True
            ch = marker[0]
            length = len(marker)
        elif marker[0] == ch and len(marker) >= length and line[m.end():].strip() == '':
            in_fence = False
    return not in_fence


def _nonspace_len(s: str) -> int:
    return len(re.sub(r'\s+', '', s))


def _orig_numbers(src: str) -> set[str]:
    """原文数字集合：先剥掉行首 markdown 前缀与列表/标题序号，避免重排时丢序号被误判 number_lost。"""
    text = re.sub(r'(?m)^([ \t]*#{1,6}[ \t]+)\d{1,2}[ \t]+', r'\1', src)
    text = re.sub(r'(?m)^[ \t]*(?:#{1,6}[ \t]+|[-*+][ \t]+|>[ \t]+)+', '', text)
    text = re.sub(r'(?m)^[ \t]*(?:\d+[.)、](?!\d)|\(\d+\))[ \t]*', '', text)
    return set(_NUM_RE.findall(text))


def validate_struct_output(orig: str, out: str) -> tuple[bool, str]:
    """结构化输出护栏：不过关就回退原文（不写缓存）。orig/out 都是去掉图片行的正文。"""
    if not out.strip():
        return (not orig.strip()), 'empty'
    if '![' in out or '<img' in out.lower():
        return False, 'image_syntax'
    if _PAGE_HEADING_RE.search(out):
        return False, 'page_heading'
    if _BAD_HEADING_RE.search(out):
        return False, 'bad_heading'
    if not _fences_balanced(out):
        return False, 'unbalanced_fence'
    if out.count('```mermaid') < orig.count('```mermaid'):
        return False, 'mermaid_dropped'
    orig_urls = set(_URL_RE.findall(orig))
    if any(u not in orig_urls for u in _URL_RE.findall(out)):
        return False, 'external_url'
    oc = _nonspace_len(orig)
    nc = _nonspace_len(out)
    if oc > 0 and nc < max(min(oc, 8), 0.6 * oc):
        return False, 'too_short'
    if oc > 0 and nc > oc * 6 + 800:
        return False, 'too_long'
    if not _orig_numbers(orig) <= set(_NUM_RE.findall(out)):
        return False, 'number_lost'
    return True, 'ok'


_DEEP_HEADING_RE = re.compile(r'^#{5,}[ \t]+', re.M)


def normalize_struct_output(text: str) -> str:
    """确定性规整：模型偶发越级标题（##### 起）压到 ####（层级上限：### / #### / 列表）；跳过围栏代码块。"""
    lines = text.split('\n')
    mask = _fence_mask(lines)
    out = [line if mask[i] else _DEEP_HEADING_RE.sub('#### ', line)
           for i, line in enumerate(lines)]
    return fix_fenced_images('\n'.join(out))


def build_struct_messages(text_only: str) -> list[dict]:
    return [
        {'role': 'system', 'content': STRUCT_PROMPT},
        {'role': 'user', 'content': '下面是课件页面正文：\n\n' + text_only},
    ]


def build_outline_index(text: str, per_page: int = 70) -> str:
    """每页一行索引：page N | 标题 / 首句（取 ###、#### 标题与首个正文行）。"""
    lines: list[str] = []
    for no, body in iter_pages(text):
        parts: list[str] = []
        first_text = ''
        for _off, line, is_code in iter_fenced_lines(body):
            s = line.strip()
            if not s or is_code or s.startswith(('![', '<img')):
                continue
            if s.startswith('#### '):
                parts.append(s[5:].strip())
            elif s.startswith('### '):
                parts.append(s[4:].strip())
            elif not first_text:
                first_text = re.sub(r'^[-*+>]\s*', '', s)
            if len(parts) >= 2 and first_text:
                break
        if first_text:
            parts.append(first_text)
        info = ' / '.join(dict.fromkeys(p for p in parts if p))[:per_page]
        lines.append(f'page {no} | {info or "（无文字）"}')
    return '\n'.join(lines)


def build_outline_messages(index_text: str, max_page: int | None = None,
                           feedback: str | None = None) -> list[dict]:
    hint = f'本课件共 {max_page} 页：最后一条的结束页必须写 page {max_page}。\n\n' if max_page else ''
    tail = f'\n\n{feedback}' if feedback else ''
    return [
        {'role': 'system', 'content': OUTLINE_PROMPT},
        {'role': 'user', 'content': hint + '课件每页索引：\n\n' + index_text + tail},
    ]


def clean_outline(raw: str) -> str:
    text = (raw or '').strip()
    lines = text.splitlines()
    if lines and lines[0].strip().startswith('```'):
        lines = lines[1:]
        if lines and lines[-1].strip().startswith('```'):
            lines = lines[:-1]
    out: list[str] = []
    for line in lines:
        line = re.sub(r'^(\s*)[*+] ', r'\1- ', line.rstrip())
        if not line.strip() or line.lstrip().startswith(('#', '```')):
            continue
        im = re.match(r'^(\s*)', line)
        indent = im.group(1) if im else ''
        if len(indent.expandtabs(2)) > 2:
            line = '  ' + line.lstrip()  # 超过两级的大纲压平到二级
        out.append(line)
    return '\n'.join(out).strip()


def validate_outline(outline: str, max_page: int, strict: bool = True) -> tuple[bool, str]:
    """大纲校验：列表行、每条都带（page a–b）、页码范围合法；strict 还要求一级条目从 1 连续覆盖到 max_page。"""
    top: list[tuple[int, int]] = []
    n_bullets = 0
    parent: tuple[int, int] | None = None
    for line in outline.splitlines():
        if not line.strip():
            continue
        m = _BULLET_RE.match(line)
        if not m:
            return False, f'not_bullet:{line.strip()[:20]}'
        indent = len(m.group(1).expandtabs(2))
        if indent > 2:
            return False, f'too_deep:{line.strip()[:20]}'
        rm = _PAGE_RANGE_RE.search(m.group(2))
        if not rm:
            return False, f'missing_page_range:{line.strip()[:20]}'
        start = int(rm.group(1))
        end = int(rm.group(2) or rm.group(1))
        if start < 1 or end > max_page or start > end:
            return False, f'page_out_of_range:{start}-{end}'
        n_bullets += 1
        if indent == 0:
            top.append((start, end))
            parent = (start, end)
        elif parent is None:
            return False, 'no_top_level_before_sub'
    if n_bullets == 0:
        return False, 'empty'
    if not top:
        return False, 'no_top_level'
    if not strict:
        return True, 'ok_lenient'
    expect = 1
    for start, end in top:
        if start != expect:
            return False, f'page_gap:{start}!={expect}'
        expect = end + 1
    if expect != max_page + 1:
        return False, f'page_uncovered:{expect - 1}!={max_page}'
    return True, 'ok'


def insert_outline(text: str, outline: str) -> str:
    """把「## 本章大纲」段插在文件头之后、首页标题之前；重跑时整段替换（幂等）。"""
    headers = page_headings(text)
    cut = headers[0][1] if headers else len(text)
    head = text[:cut]
    rest = text[cut:]
    m = re.search(r'(?m)^## 本章大纲[ \t]*$', head)
    if m:
        head = head[:m.start()]
    head = head.rstrip('\n') + '\n\n'
    return head + '## 本章大纲\n\n' + outline.strip() + '\n\n' + rest.lstrip('\n')


def structured_shas(cache: dict[str, str]) -> set[str]:
    return {text_sha(v) for v in cache.values()}


def _new_stats() -> dict:
    return {'pages': 0, 'structured': 0, 'cached': 0, 'already': 0, 'normalized': 0,
            'rejected': 0, 'failed': 0, 'skipped_image_only': 0, 'skipped_empty': 0,
            'skipped_trivial': 0, 'reject_reasons': {}, 'errors': []}


def process_text(text: str, call, cache: dict[str, str],
                 pages: set[int] | None = None, force: bool = False) -> tuple[str, dict]:
    """逐页结构化：未变的页保持原字节；被拒/失败回退原文。call(messages) -> str。"""
    # 缓存里的旧结果先做确定性规整（越级标题压回 ####），避免重跑漏命中
    for ck in list(cache.keys()):
        nv = normalize_struct_output(cache[ck])
        if nv != cache[ck]:
            cache[ck] = nv
    out_shas = structured_shas(cache)
    stats = _new_stats()
    headers = page_headings(text)
    res: list[str] = []
    cur = 0
    for i, (no, _off, line_end) in enumerate(headers):
        end = headers[i + 1][1] if i + 1 < len(headers) else len(text)
        res.append(text[cur:line_end])
        cur = end
        body_raw = text[line_end:end]
        if pages is not None and no not in pages:
            res.append(body_raw)
            continue
        stats['pages'] += 1
        m = re.match(r'^(\s*)(.*?)(\s*)$', body_raw, re.S)
        lead, body, trail = (m.group(1), m.group(2), m.group(3)) if m else ('', body_raw, '')
        if not body.strip():
            stats['skipped_empty'] += 1
            res.append(body_raw)
            continue
        text_only, images = split_images(body)
        if not text_only.strip():
            stats['skipped_image_only'] += 1
            res.append(body_raw)
            continue
        if len(re.sub(r'\s+', '', text_only)) <= 2:
            # 纯页码/残片噪声页（如 "1"）：不送模型
            stats['skipped_trivial'] += 1
            res.append(body_raw)
            continue
        body_norm = normalize_struct_output(body)
        key = text_sha(body)
        key_norm = text_sha(body_norm)
        if not force and (key in out_shas or key_norm in out_shas):
            if body_norm.strip() != body.strip():
                stats['normalized'] += 1
                res.append(lead + body_norm + trail)
            else:
                stats['already'] += 1
                res.append(body_raw)
            continue
        if not force and (key in cache or key_norm in cache):
            new_body = cache[key] if key in cache else cache[key_norm]
            stats['cached'] += 1
        else:
            try:
                raw_out = call(build_struct_messages(text_only))
            except (RuntimeError, OSError, ValueError) as e:
                stats['failed'] += 1
                if len(stats['errors']) < 3:
                    stats['errors'].append(f'page {no}: {type(e).__name__}: {e}')
                res.append(body_raw)
                continue
            cleaned = (raw_out or '').strip()
            good, reason = validate_struct_output(text_only, cleaned)
            if not good:
                stats['rejected'] += 1
                rk = reason.split(':', 1)[0]
                reasons = stats['reject_reasons']
                reasons[rk] = reasons.get(rk, 0) + 1
                res.append(body_raw)
                continue
            new_body = normalize_struct_output(reinsert_images(cleaned, images, text_only))
            cache[key] = new_body
            out_shas.add(text_sha(new_body))
            stats['structured'] += 1
        new_body = normalize_struct_output(new_body)
        if new_body.strip() == body.strip():
            stats['already'] += 1
            res.append(body_raw)
        else:
            res.append(lead + new_body + trail)
    res.append(text[cur:])
    return ''.join(res), stats


def process_outline(text: str, call, cache: dict[str, str],
                    force: bool = False) -> tuple[str, str]:
    headers = page_headings(text)
    if not headers:
        return text, 'skipped_no_pages'
    max_page = max(no for no, _off, _le in headers)
    index = build_outline_index(text)
    key = 'outline:' + text_sha(index)
    if not force and key in cache:
        outline = cache[key]
        good, reason = validate_outline(outline, max_page)
        if not good:
            lenient_ok, _ = validate_outline(outline, max_page, strict=False)
            if not lenient_ok:
                cache.pop(key, None)  # 过期缓存逐出，下次重试模型
                return text, f'rejected:cached_{reason}'
            return insert_outline(text, outline), f'ok_lenient:{reason}'
        return insert_outline(text, outline), 'ok'
    outline = ''
    reason = ''
    good = False
    for attempt in range(3):
        feedback = (f'上一次输出被拒（{reason}），请修正后重新输出完整大纲。' if attempt else None)
        try:
            raw = call(build_outline_messages(index, max_page, feedback))
        except (RuntimeError, OSError, ValueError) as e:
            return text, f'failed:{type(e).__name__}: {e}'
        outline = clean_outline(raw)
        good, reason = validate_outline(outline, max_page)
        if good:
            break
    if not good:
        lenient_ok, _ = validate_outline(outline, max_page, strict=False)
        if not lenient_ok:
            return text, f'rejected:{reason}'
        cache[key] = outline
        return insert_outline(text, outline), f'ok_lenient:{reason}'
    cache[key] = outline
    return insert_outline(text, outline), 'ok'


def default_targets() -> list[Path]:
    root = Path(__file__).resolve().parents[2] / 'A07电子商务'
    return lecture_md_files(root)


def parse_pages_arg(s: str) -> set[int]:
    out: set[int] = set()
    for part in s.split(','):
        part = part.strip()
        if not part:
            continue
        if '-' in part:
            a, b = part.split('-', 1)
            out.update(range(int(a), int(b) + 1))
        else:
            out.add(int(part))
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description='qwen3:8b 逐页结构化 + 本章大纲')
    ap.add_argument('paths', nargs='*', help='课件 md 或目录（缺省 = A07 目录下非手写 md）')
    ap.add_argument('--apply', action='store_true', help='写回 md（缺省只统计，不写文件）')
    ap.add_argument('--only-struct', action='store_true')
    ap.add_argument('--only-outline', action='store_true')

    ap.add_argument('--pages', help='只处理指定页，如 40-42,67（隐含不跑大纲）')
    ap.add_argument('--force', action='store_true', help='忽略缓存/已结构化标记重算')
    ap.add_argument('--model', default=STRUCT_MODEL)
    ap.add_argument('--url', default=OLLAMA_URL)
    ap.add_argument('--state-dir', default=str(Path(__file__).resolve().parent))
    ap.add_argument('--workers', type=int, default=1,
                    help='已禁用并发：只允许 1（qwen3:8b 并发 2 路会卡死 Ollama 且缓存非线程安全）')
    args = ap.parse_args()
    if args.only_struct and args.only_outline:
        print('✘ --only-struct 与 --only-outline 不能同时给', file=sys.stderr)
        return 2
    if args.workers > 1:
        print('✘ --workers > 1 已禁用：qwen3:8b 并发 2 路会把 Ollama 卡死，且共享缓存非线程安全',
              file=sys.stderr)
        return 2
    args.do_struct = not args.only_outline
    args.do_outline = not args.only_struct
    args.pages = parse_pages_arg(args.pages) if args.pages else None
    if args.pages is not None:
        args.do_outline = False
    targets: list[Path] = []
    if args.paths:
        for p in map(Path, args.paths):
            if p.is_dir():
                targets.extend(lecture_md_files(p))
            elif p.is_file():
                targets.append(p)
            else:
                print(f'✘ 找不到 {p}', file=sys.stderr)
                return 2
    else:
        targets = default_targets()
    if not targets:
        print('✘ 没有目标 md', file=sys.stderr)
        return 2
    state = Path(args.state_dir)
    struct_cache = load_versioned_cache(state / 'struct_cache.json', STRUCT_CACHE_VERSION, 'STRUCT')
    outline_cache = load_versioned_cache(state / 'outline_cache.json', OUTLINE_CACHE_VERSION, 'OUTLINE')

    def call_struct(msgs, **_kw):
        return chat(msgs, model=args.model, url=args.url, num_ctx=8192, num_predict=900)

    def call_outline(msgs, **_kw):
        return chat(msgs, model=args.model, url=args.url, num_ctx=12288, num_predict=900)

    def work(p: Path):
        text = p.read_text(encoding='utf-8')
        new_text = text
        fstats: dict = {}
        if args.do_struct:
            new_text, st = process_text(new_text, call_struct, struct_cache,
                                        pages=args.pages, force=args.force)
            fstats['struct'] = st
        if args.do_outline:
            new_text, status = process_outline(new_text, call_outline, outline_cache,
                                               force=args.force)
            fstats['outline'] = status
        changed = new_text != text
        if changed and args.apply:
            p.write_text(new_text, encoding='utf-8')
        return p.name, {'stats': fstats, 'changed': changed}

    t0 = time.time()
    results: dict = {}

    def report(name: str, info: dict) -> None:
        results[name] = info
        # 每份课件完成即落盘缓存（中断不丢已完成进度）
        save_versioned_cache(state / 'struct_cache.json', STRUCT_CACHE_VERSION, struct_cache)
        save_versioned_cache(state / 'outline_cache.json', OUTLINE_CACHE_VERSION, outline_cache)
        print(f"[{len(results)}/{len(targets)}] {name} {json.dumps(info['stats'], ensure_ascii=False)}",
              file=sys.stderr, flush=True)

    for p in targets:
        name, info = work(p)
        report(name, info)
    save_versioned_cache(state / 'struct_cache.json', STRUCT_CACHE_VERSION, struct_cache)
    save_versioned_cache(state / 'outline_cache.json', OUTLINE_CACHE_VERSION, outline_cache)
    print(json.dumps({'targets': len(targets), 'apply': args.apply,
                      'elapsed_sec': round(time.time() - t0, 1), 'files': results},
                     ensure_ascii=False, indent=2))
    bad = 0
    for name, info in results.items():
        st = info['stats'].get('struct') or {}
        bad += st.get('failed', 0) + st.get('rejected', 0)
        if st.get('reject_reasons'):
            print(f"✘ {name} 结构化被拒：{json.dumps(st['reject_reasons'], ensure_ascii=False)}",
                  file=sys.stderr)
        out_status = info['stats'].get('outline')
        if isinstance(out_status, str) and out_status.startswith(('failed:', 'rejected:')):
            bad += 1
            print(f'✘ {name} 大纲：{out_status}', file=sys.stderr)
    if bad:
        print(f'✘ 有 {bad} 处失败/拒绝（详见上方 stats）', file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
