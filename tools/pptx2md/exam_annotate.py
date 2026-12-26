#!/usr/bin/env python3
"""真题 / 复习说明考点标注（qwen3:8b，stdlib only）。

- 真题 md：每题标签（JSON 模式按题型分批）+ 每题补 > **考点**：<标签> + 文首「## 错题考点分布」聚合。
- 复习说明 md：考点条目（名词解释范围 / 客观题讲评 / 论述题三问）→ 课件 md 检索摘录 →
  只依据摘录写「文件名（page N）：要点」，文末插「## 考点速查（对照课件）」，原文不改写。
被拒/失败不写缓存、不插入（保留原有标注）；缓存版本化（改提示词必须升版）。
用法:
  python3 tools/pptx2md/exam_annotate.py --apply                  # 真题 + 复习说明
  python3 tools/pptx2md/exam_annotate.py --only zhenti --limit 15 --out ~/tmp/course-docs/trial/zhenti.md
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
from pathlib import Path

from json_cache import load_versioned_cache, save_versioned_cache
from md_links import is_standalone_image_line
from md_pages import iter_pages, lecture_md_files
from ollama_client import OLLAMA_URL, TEXT_MODEL, chat
from struct_md import text_sha

ANNOT_CACHE_VERSION = 2  # 改 ZHENTI_PROMPT / SCOPE_PROMPT / 校验规则必须同时升版（v2：文件名校验 + 摘录哈希入键）

ZHENTI_PROMPT = (
    "你是电商专业课助教。下面是一批题库题目（含题干、选项、正确答案）。\n"
    "给每题标一个「考点」标签：\n"
    "- 考点用 2–8 字的课程术语（名词或简短概念），取自题干/选项里的核心概念，不要照抄整句；\n"
    "- 同一概念的不同题必须用同一个考点名；\n"
    "- 只输出 JSON 对象：{\"题号\": \"考点\", ...}，不要其他文字。"
)

SCOPE_PROMPT = (
    "你是电商专业课助教。下面是考试范围里的一个考点条目，以及课件中检索到的对应页面摘录。\n"
    "为该考点写 1–3 行 Markdown 无序列表，每行格式固定：- 文件名（page N）：要点\n"
    "要求：\n"
    "- 文件名与 page 号只能用摘录里出现的（摘录标题【文件名 page N】给出），不要编造；\n"
    "- 要点 1–2 句，只用摘录里已有的表述，不添加摘录之外的定义或事实；\n"
    "- 每个摘录最多写一行，一般取前 1–2 条最相关的摘录；\n"
    "- 若摘录不足以支撑该考点，只输出一行：- 课件未检索到明确表述，不要猜。\n"
    "只输出 Markdown 列表行，不要考点名、不要开场白和解释。"
)

SECTION_RE = re.compile(r'^##\s+(.+?)（共\s*(\d+)\s*题')
Q_HEAD_RE = re.compile(r'^###\s+(\d+)[.、]\s*\((单选题|判断题|多选题)\)(.*)$')
Q_SPLIT_RE = re.compile(r'(?m)^(###\s+\d+[.、]\s*\((?:单选题|判断题|多选题)\).*)$')
TAG_PARA_RE = re.compile(r'\n\n>[ \t]*\*\*考点\*\*：[^\n]*')
WRONG_OVERVIEW_RE = re.compile(r'^##\s+错题速览')
WRONG_ITEM_RE = re.compile(r'^-\s+.*?(单选题|判断题|多选题).*?：(.+?)(?:（共|$)')
WRONG_DIST_SEC_RE = re.compile(r'(?ms)^## 错题考点分布[ \t]*\n.*?(?=^## )')
SHORT_TYPE = {'单选题': '单选', '多选题': '多选', '判断题': '判断'}
TYPE_ORDER = ('单选题', '多选题', '判断题')
SCOPE_MARKER_RE = re.compile(r'(?m)^## 考点速查（对照课件）[ \t]*$')
BULLET_PREFIX_RE = re.compile(r'^[•\-*]\s*')
QUESTION_LINE_RE = re.compile(r'^(?:单选|多选|判断)第(\d+)题：(.+)$')


def parse_questions(text: str) -> list[dict]:
    qs: list[dict] = []
    cur: dict | None = None
    for line in text.splitlines():
        if line.startswith('## '):
            cur = None
            continue
        qm = Q_HEAD_RE.match(line)
        if qm:
            cur = {'type': qm.group(2), 'num': int(qm.group(1)), 'stem': qm.group(3).strip(),
                   'options': [], 'answer': ''}
            qs.append(cur)
            continue
        if cur is None:
            continue
        s = line.strip()
        if not s:
            continue
        if s.startswith('- '):
            cur['options'].append(s[2:].strip())
        am = re.search(r'\*正确答案:\*(.*)', s)
        if am:
            cur['answer'] = am.group(1).split(':', 1)[0].strip(' ;*')
    return qs


def build_zhenti_messages(batch: list[dict]) -> list[dict]:
    lines: list[str] = []
    for q in batch:
        lines.append(f"{q['num']}. [{q['type']}] {q['stem']}")
        if q['options']:
            lines.append('   选项：' + '；'.join(q['options']))
        lines.append(f"   正确答案：{q['answer']}")
    return [
        {'role': 'system', 'content': ZHENTI_PROMPT},
        {'role': 'user', 'content': '题库题目：\n\n' + '\n'.join(lines)},
    ]


def parse_tag_json(raw: str, expected_nums: list[int]) -> dict[int, str]:
    m = re.search(r'\{.*\}', raw or '', re.S)
    if not m:
        return {}
    try:
        data = json.loads(m.group(0))
    except ValueError:
        return {}
    if not isinstance(data, dict):
        return {}
    out: dict[int, str] = {}
    for k, v in data.items():
        try:
            num = int(str(k).strip())
        except ValueError:
            continue
        if num not in expected_nums or not isinstance(v, str):
            continue
        tag = v.strip().strip('。；;')
        if not tag or len(tag) > 14 or '\n' in tag:
            continue
        out[num] = tag
    return out


def _insert_tag_after_answer(body: str, tag: str) -> str:
    lines = body.split('\n')
    for i, line in enumerate(lines):
        if '*正确答案:*' in line:
            lines[i] = line + '\n\n> **考点**：' + tag
            return '\n'.join(lines)
    return body


def apply_tags(text: str, tags: dict[tuple[str, int], str]) -> str:
    """每题在答案行后插 > **考点**：<标签>；只动 tags 命中的题（未命中保留旧标注），重复运行幂等。"""
    parts = Q_SPLIT_RE.split(text)
    out = [parts[0]]
    for i in range(1, len(parts), 2):
        heading, body = parts[i], parts[i + 1]
        m = Q_HEAD_RE.match(heading)
        key = (m.group(2), int(m.group(1))) if m else None
        if key in tags:
            body = TAG_PARA_RE.sub('', body)
            body = _insert_tag_after_answer(body, tags[key])
        out.append(heading + body)
    return ''.join(out)


def parse_wrong_overview(text: str) -> dict[str, list[int]]:
    wrong: dict[str, list[int]] = {}
    in_sec = False
    for line in text.splitlines():
        if line.startswith('## '):
            in_sec = bool(WRONG_OVERVIEW_RE.match(line))
            continue
        if not in_sec:
            continue
        m = WRONG_ITEM_RE.match(line.strip())
        if not m:
            continue
        nums = [int(x) for x in re.findall(r'\d+', m.group(2).split('（')[0])]
        wrong.setdefault(m.group(1), []).extend(nums)
    return wrong


def build_wrong_distribution(text: str, tags: dict[tuple[str, int], str]) -> str:
    wrong = parse_wrong_overview(text)
    groups: dict[str, list[tuple[str, int]]] = {}
    for qtype in TYPE_ORDER:
        for num in wrong.get(qtype, []):
            tag = tags.get((qtype, num), '未标注')
            groups.setdefault(tag, []).append((qtype, num))
    lines = ['## 错题考点分布', '']
    if not groups:
        lines.append('- （无错题或未标注）')
        return '\n'.join(lines)
    for tag, items in sorted(groups.items(), key=lambda kv: (-len(kv[1]), kv[0])):
        by_type: dict[str, list[int]] = {}
        for qtype, num in items:
            by_type.setdefault(qtype, []).append(num)
        parts = [
            f"{SHORT_TYPE.get(t, t)} {'、'.join(str(n) for n in sorted(ns))}"
            for t, ns in sorted(by_type.items(),
                                key=lambda kv: TYPE_ORDER.index(kv[0]) if kv[0] in TYPE_ORDER else 9)
        ]
        lines.append(f"- **{tag}**：{'；'.join(parts)}")
    return '\n'.join(lines)


def insert_section_after_wrong_overview(text: str, section: str) -> str:
    """在「错题速览」段之后插入/替换「错题考点分布」（幂等）。"""
    text = WRONG_DIST_SEC_RE.sub('', text)
    m = re.search(r'(?ms)^##\s+错题速览[ \t]*\n.*?(?=^## )', text)
    if not m:
        return section.rstrip('\n') + '\n\n' + text
    pos = m.end()
    return text[:pos] + section.rstrip('\n') + '\n\n' + text[pos:]


def parse_scope_items(text: str) -> list[dict]:
    """从复习说明抽考点条目：名词解释范围 / 客观题讲评 / 论述题三问。"""
    items: list[dict] = []
    lines = [BULLET_PREFIX_RE.sub('', ln.strip()) for ln in text.splitlines()]
    for line in lines:
        if '名词解释范围' in line:
            seg = line.split('如', 1)[1] if '如' in line else line.split('：', 1)[-1]
            for raw in seg.split('、'):
                raw = raw.strip('。 ')
                if not raw:
                    continue
                term = re.split(r'[（(]', raw, maxsplit=1)[0].strip()
                items.append({'label': f'名词解释：{raw}', 'query': term})
    for line in lines:
        m = re.match(r'^第([一二三])问：([^：]+)：', line)
        if m:
            title = m.group(2).strip()
            items.append({'label': f'论述题第{m.group(1)}问：{title}', 'query': title})
            continue
        qm = QUESTION_LINE_RE.match(line)
        if qm:
            detail = qm.group(2)
            tm = re.search(r'属于([^，。；]+)', detail)
            term = tm.group(1).strip() if tm else detail.split('，')[0].split('。')[0].strip()
            items.append({'label': f'客观题：{term}', 'query': term})
    seen: set[str] = set()
    uniq: list[dict] = []
    for it in items:
        if it['label'] in seen:
            continue
        seen.add(it['label'])
        uniq.append(it)
    return uniq


def find_excerpts(query: str, md_files: list[Path], max_pages: int = 3,
                  max_chars: int = 420) -> list[tuple[str, int, str]]:
    hits: list[tuple[int, str, int, str]] = []
    for md in md_files:
        try:
            text = md.read_text(encoding='utf-8')
        except (OSError, UnicodeDecodeError):
            continue
        for no, body in iter_pages(text):
            cnt = body.count(query)
            if cnt == 0:
                continue
            clean = '\n'.join(ln for ln in body.split('\n')
                              if not is_standalone_image_line(ln))
            idx = clean.find(query)
            start = max(0, (idx if idx >= 0 else 0) - 80)
            excerpt = re.sub(r'\n{2,}', '\n', clean[start:start + max_chars]).strip()
            hits.append((cnt, md.name, no, excerpt))
    hits.sort(key=lambda h: (-h[0], h[1], h[2]))
    return [(name, no, ex) for _cnt, name, no, ex in hits[:max_pages]]


def build_scope_messages(items: list[dict], excerpts: list[tuple[str, int, str]]) -> list[dict]:
    ex_lines = [f'【{fname} page {page}】\n{ex}' for fname, page, ex in excerpts]
    item_lines = [f"- {it['label']}" for it in items]
    user = ('考点条目：\n' + '\n'.join(item_lines) + '\n\n课件摘录：\n'
            + ('\n\n'.join(ex_lines) if ex_lines else '（无命中摘录）'))
    return [
        {'role': 'system', 'content': SCOPE_PROMPT},
        {'role': 'user', 'content': user},
    ]


def validate_scope_output(out: str, excerpts: list[tuple[str, int, str]]) -> tuple[bool, str]:
    if not out.strip():
        return False, 'empty'
    allowed_pages = {page for _f, page, _ex in excerpts}
    allowed_files = {fname for fname, _p, _ex in excerpts}
    for num in re.findall(r'page\s*(\d+)', out):
        if int(num) not in allowed_pages:
            return False, f'page_outside_excerpts:{num}'
    if not excerpts:
        if '未检索到' not in out:
            return False, 'missing_no_hits_note'
        return True, 'ok'
    for line in out.splitlines():
        s = line.strip()
        # 「未检索到」行没有定位信息，按提示词放行（有摘录但不相关也走这句）
        if not s or '未检索到' in s:
            continue
        if not any(fn in s for fn in allowed_files):
            return False, f'file_outside_excerpts:{s[:20]}'
    return True, 'ok'


def normalize_scope_output(text: str) -> str:
    """确定性规整：把模型偶发带出提示词的尾注（「未检索到明确表述，不要猜。」）收敛成标准说法。"""
    return re.sub(r'课件未检索到明确表述[，,]?\s*不要猜[。.]?', '课件未检索到明确表述', text)


def _clean_bullets(raw: str) -> str:
    lines = (raw or '').strip().splitlines()
    if lines and lines[0].strip().startswith('```'):
        lines = lines[1:]
        if lines and lines[-1].strip().startswith('```'):
            lines = lines[:-1]
    joined = '\n'.join(ln for ln in lines if ln.strip()).strip()
    return normalize_scope_output(joined)


def insert_scope_section(text: str, section: str) -> str:
    """原文不动，文末插入/替换「## 考点速查（对照课件）」（幂等）。"""
    m = SCOPE_MARKER_RE.search(text)
    if m:
        text = text[:m.start()]
    return text.rstrip('\n') + '\n\n' + section.strip() + '\n'


def annotate_zhenti(text: str, call, cache: dict, batch_size: int = 12,
                    limit: int | None = None, force: bool = False) -> tuple[str, dict]:
    qs = parse_questions(text)
    if limit:
        qs = qs[:limit]
    tags: dict[tuple[str, int], str] = {}
    stats = {'questions': len(qs), 'batches': 0, 'cached_batches': 0,
             'rejected_batches': 0, 'failed_batches': 0, 'tagged': 0, 'errors': []}

    def tag_batch(batch: list[dict], qtype: str) -> dict:
        """一批标签；模型漏标注时对半拆分重试，直到单题失败才记 rejected/failed。"""
        stats['batches'] += 1
        nums = [q['num'] for q in batch]
        sig = '|'.join(f"{q['type']}|{q['num']}|{q['stem']}|{q['answer']}" for q in batch)
        key = 'zhenti:' + text_sha(sig)
        if not force and key in cache:
            stats['cached_batches'] += 1
            return cache[key]
        try:
            raw = call(build_zhenti_messages(batch), force_json=True)
        except (RuntimeError, OSError, ValueError) as e:
            stats['failed_batches'] += 1
            if len(stats['errors']) < 3:
                stats['errors'].append(
                    f'{qtype} {nums[0]}-{nums[-1]}: {type(e).__name__}: {e}')
            return {}
        parsed = parse_tag_json(raw, nums)
        if len(parsed) == len(batch):
            batch_tags = {str(k): v for k, v in parsed.items()}
            cache[key] = batch_tags
            return batch_tags
        if len(batch) > 1:
            mid = len(batch) // 2
            merged = {}
            merged.update(tag_batch(batch[:mid], qtype))
            merged.update(tag_batch(batch[mid:], qtype))
            return merged
        stats['rejected_batches'] += 1
        if len(stats['errors']) < 3:
            stats['errors'].append(
                f'{qtype} {nums[0]}-{nums[-1]}: parsed {len(parsed)}/{len(batch)}')
        return {}

    for qtype in TYPE_ORDER:
        group = [q for q in qs if q['type'] == qtype]
        for i in range(0, len(group), batch_size):
            batch_tags = tag_batch(group[i:i + batch_size], qtype)
            for k, v in batch_tags.items():
                tags[(qtype, int(k))] = v
    stats['tagged'] = len(tags)
    out = apply_tags(text, tags)
    out = insert_section_after_wrong_overview(out, build_wrong_distribution(out, tags))
    return out, stats


def annotate_scope(text: str, lecture_files: list[Path], call, cache: dict,
                   limit: int | None = None, force: bool = False) -> tuple[str, dict]:
    items = parse_scope_items(text)
    if limit:
        items = items[:limit]
    parts: list[str] = []
    stats = {'items': len(items), 'ok': 0, 'cached': 0, 'rejected': 0,
             'failed': 0, 'no_hits': 0, 'errors': []}
    for it in items:
        hits = find_excerpts(it['query'], lecture_files)
        if not hits:
            stats['no_hits'] += 1
        sig = '|'.join(f'{f}:{p}:{text_sha(ex)}' for f, p, ex in hits)
        key = 'scope:' + text_sha(it['label'] + '|' + it['query'] + '|' + sig)
        if not force and key in cache:
            cached_out = normalize_scope_output(cache[key])
            nested = '\n'.join('  ' + ln.lstrip() if not ln.startswith('  ') else ln
                                for ln in cached_out.splitlines() if ln.strip())
            parts.append(f"- **{it['label']}**\n{nested}")
            stats['cached'] += 1
            continue
        try:
            raw = call(build_scope_messages([it], hits))
        except (RuntimeError, OSError, ValueError) as e:
            stats['failed'] += 1
            if len(stats['errors']) < 3:
                stats['errors'].append(f"{it['label']}: {type(e).__name__}: {e}")
            parts.append(f"- **{it['label']}** — （生成失败，重跑即可补）")
            continue
        out = _clean_bullets(raw)
        good, reason = validate_scope_output(out, hits)
        if not good:
            stats['rejected'] += 1
            if len(stats['errors']) < 3:
                stats['errors'].append(f"{it['label']}: {reason}")
            parts.append(f"- **{it['label']}** — （未通过校验：{reason}，重跑即可补）")
            continue
        cache[key] = out
        stats['ok'] += 1
        nested = '\n'.join('  ' + ln.lstrip() if not ln.startswith('  ') else ln
                            for ln in out.splitlines() if ln.strip())
        parts.append(f"- **{it['label']}**\n{nested}")
    section = '## 考点速查（对照课件）\n\n' + '\n'.join(parts)
    return insert_scope_section(text, section), stats


def main() -> int:
    ap = argparse.ArgumentParser(description='真题/复习说明考点标注（qwen3:8b）')
    ap.add_argument('--apply', action='store_true', help='写回原文件')
    ap.add_argument('--only', choices=['zhenti', 'scope'], help='只跑其中一个')
    ap.add_argument('--limit', type=int, help='只处理前 N 题 / 前 N 条考点（试跑，须配 --out）')
    ap.add_argument('--out', help='写到指定路径（试跑副本；须同时给 --only）')
    ap.add_argument('--force', action='store_true', help='忽略缓存重算')
    ap.add_argument('--model', default=TEXT_MODEL)
    ap.add_argument('--url', default=OLLAMA_URL)
    ap.add_argument('--state-dir', default=str(Path(__file__).resolve().parent))
    ap.add_argument('--root', default=str(Path(__file__).resolve().parents[2] / 'A07电子商务'),
                    help='含 真题/复习说明/课件 md 的目录（测试用，缺省 A07电子商务）')
    args = ap.parse_args()
    if args.limit and not args.out:
        print('✘ --limit 试跑必须配 --out <副本>（避免半量结果写回原文件）', file=sys.stderr)
        return 2
    if args.out and not args.only:
        print('✘ --out 必须同时指定 --only zhenti|scope（两个文件不能写同一路径）', file=sys.stderr)
        return 2
    root = Path(args.root)
    zhenti_path = root / '电子商务真题_单选判断多选.md'
    scope_path = root / '电商专业课考前复习与考试说明.md'
    state = Path(args.state_dir)
    cache = load_versioned_cache(state / 'annot_cache.json', ANNOT_CACHE_VERSION, 'ANNOT')

    def call(msgs, **kw):
        return chat(msgs, model=args.model, url=args.url, num_predict=1000,
                    force_json=kw.get('force_json', False))

    def write(path: Path, text: str, out_path: str | None) -> None:
        target = Path(out_path) if out_path else path
        if out_path or args.apply:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(text, encoding='utf-8')

    t0 = time.time()
    summary: dict = {}
    if args.only in (None, 'zhenti'):
        text = zhenti_path.read_text(encoding='utf-8')
        out_text, stats = annotate_zhenti(text, call, cache, limit=args.limit, force=args.force)
        summary['zhenti'] = stats
        write(zhenti_path, out_text, args.out if args.only == 'zhenti' else None)
    if args.only in (None, 'scope'):
        text = scope_path.read_text(encoding='utf-8')
        lecture_files = lecture_md_files(root)
        out_text, stats = annotate_scope(text, lecture_files, call, cache,
                                         limit=args.limit, force=args.force)
        summary['scope'] = stats
        write(scope_path, out_text, args.out if args.only == 'scope' else None)
    save_versioned_cache(state / 'annot_cache.json', ANNOT_CACHE_VERSION, cache)
    print(json.dumps({'elapsed_sec': round(time.time() - t0, 1), **summary},
                     ensure_ascii=False, indent=2))
    bad = 0
    if 'zhenti' in summary:
        bad += summary['zhenti'].get('failed_batches', 0)
        bad += summary['zhenti'].get('rejected_batches', 0)
    if 'scope' in summary:
        bad += summary['scope'].get('failed', 0)
        bad += summary['scope'].get('rejected', 0)
    if bad:
        print(f'✘ 有 {bad} 处失败/校验拒绝（见 stats.errors）', file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
