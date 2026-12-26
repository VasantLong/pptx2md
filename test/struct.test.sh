#!/usr/bin/env bash
# qwen3:8b 文本后处理契约（struct_md.py）：
#   - 图片行抽出/锚点回插：百分比编码链接原样保留、位置回到原文锚点前
#   - 结构化输出护栏：占位符/图片语法/外链/页标题/长度/数字/围栏 校验
#   - 逐页结构化：缓存命中不重复调模型、已结构化跳过、被拒回退原文、纯图片页跳过
#   - 本章大纲：索引构建、页码范围校验、幂等插入
#   - 提示词关键规则断言（mermaid 仅真流程 / 不臆造 / 讲解段 / 原文照录）
#   - 版本化缓存作废
# 用法: bash test/struct.test.sh [repo根]
set -u

HERE=$(cd "$(dirname "$0")" && pwd)
REPO=${1:-$(cd "$HERE/.." && pwd)}
TOOLS="$REPO/tools/pptx2md"
PY=$(command -v python3)
[ -n "$PY" ] || { printf 'FAIL all 找不到 python3\n'; exit 1; }
for f in struct_md.py json_cache.py md_pages.py md_links.py ollama_client.py; do
	[ -f "$TOOLS/$f" ] || { printf 'FAIL all 缺少 %s（预期红）\n' "$TOOLS/$f"; exit 1; }
done

mkdir -p "$HOME/tmp/course-docs"
tmp=$(mktemp -d "$HOME/tmp/course-docs/struct-test.XXXXXX")
cleanup() {
	if command -v trash-put >/dev/null 2>&1; then trash-put "$tmp" 2>/dev/null || true; fi
}
trap cleanup EXIT

TESTTOOLS="$TOOLS" TESTTMP="$tmp" "$PY" - <<'PY' 2>&1
import hashlib
import json
import os
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

TOOLS = os.environ['TESTTOOLS']
TMP = Path(os.environ['TESTTMP'])
sys.path.insert(0, TOOLS)

fails = 0

def ok(name):
    print(f'ok   {name}')

def bad(name, detail):
    global fails
    fails += 1
    print(f'FAIL {name}\n     {detail}')

def check(name, fn):
    try:
        fn()
        ok(name)
    except AssertionError as e:
        bad(name, str(e))
    except Exception:
        import traceback
        bad(name, traceback.format_exc())

import struct_md
import json_cache

HEADER = '# 第四章 测试\n\n> 来源：x.pptx（3 页）｜图片已压缩\n\n'
PAGE1 = '现代密码\n  对称加密体制：使用相同的密钥进行加密和解密。\n  公钥加密体制：32 位密钥，密钥不同。'
PAGE2 = '![s002_1](images/%E7%AC%AC%E5%9B%9B%E7%AB%A0%20%E6%B5%8B%E8%AF%95/s002_1.jpg)'
PAGE3 = '![s003_1](images/x/s003_1.jpg)'
DOC = HEADER + f'## page 1\n\n{PAGE1}\n\n## page 2\n\n{PAGE2}\n\n## page 3\n\n{PAGE3}\n'

def sha(s):
    return hashlib.sha256(s.encode()).hexdigest()

IMG = '![s041_1](images/%E7%AC%AC%E4%B8%80%E7%AB%A0%20%E7%94%B5%E5%AD%90%E5%95%86%E5%8A%A1%E5%AE%89%E5%85%A8/s041_1.jpg)'

def test_split_and_reinsert_images():
    # 图片在正文行之后：应插回下一锚点行之前
    body = '对称加密体制\n' + IMG + '\n### 加密与解密流程\n- 明文'
    text_only, images = struct_md.split_images(body)
    assert '![' not in text_only, text_only
    assert len(images) == 1 and images[0][0] == 1, images
    restored = struct_md.reinsert_images('### 加密与解密流程\n- 明文', images, text_only)
    assert restored.split('\n')[0] == IMG, restored
    assert '### 加密与解密流程' in restored
    # 页首图片（gap=0）
    to2, im2 = struct_md.split_images(IMG + '\n现代密码\n- a')
    r2 = struct_md.reinsert_images('### 现代密码\n- a', im2, to2)
    assert r2.startswith(IMG), r2
    # 锚点全丢：仍保留图片（兜底到末尾）
    to3, im3 = struct_md.split_images('第一行\n' + IMG + '\n第二行')
    r3 = struct_md.reinsert_images('完全改写的输出', im3, to3)
    assert IMG in r3, r3
    # 无图片时原样返回
    assert struct_md.reinsert_images('abc', [], '') == 'abc'

def test_validate_accepts_good():
    body = '现代密码\n  对称加密体制：相同的密钥加密解密。\n  公钥加密体制：密钥不同。'
    out = '### 现代密码\n- 对称加密体制：相同的密钥加密解密。\n- 公钥加密体制：密钥不同。'
    good, reason = struct_md.validate_struct_output(body, out)
    assert good, reason

def test_validate_accepts_added_mermaid_and_explanation():
    body = '明文 → 加密（公钥K）→ 密文 → 解密（私钥K）→ 明文'
    out = (
        '```mermaid\nflowchart LR\n    A[明文] --> B[加密]\n    B --> C[密文]\n'
        '    C --> D[解密]\n    D --> E[明文]\n```\n\n#### 流程说明\n- 明文经公钥加密得到密文，密文经私钥解密还原明文。'
    )
    good, reason = struct_md.validate_struct_output(body, out)
    assert good, reason

def test_validate_rejects_external_url():
    body = '正文内容比较长的一段文字说明没有外链'
    out = '- 正文内容比较长的一段文字说明没有外链 ![图标](https://example.com/x.png)'
    good, _ = struct_md.validate_struct_output(body, out)
    assert not good

def test_validate_rejects_added_image_syntax():
    body = '正文内容比较长的一段文字说明没有图片'
    out = '- 正文内容比较长的一段文字说明没有图片 ![x](图片)'
    good, _ = struct_md.validate_struct_output(body, out)
    assert not good

def test_validate_rejects_page_heading():
    body = '正文内容比较长的一段文字说明没有标题'
    out = '## page 9\n\n- 正文内容比较长的一段文字说明没有标题'
    good, _ = struct_md.validate_struct_output(body, out)
    assert not good

def test_validate_rejects_h1_h2():
    body = '正文内容比较长的一段文字说明没有标题'
    out = '## 小节\n\n- 正文内容比较长的一段文字说明没有标题'
    good, _ = struct_md.validate_struct_output(body, out)
    assert not good

def test_validate_rejects_lost_number():
    body = '公钥加密体制：32 位密钥，密钥不同，算法公开。'
    out = '- 公钥加密体制：位密钥，密钥不同，算法公开。'
    good, _ = struct_md.validate_struct_output(body, out)
    assert not good

def test_reinsert_never_inside_fence():
    out = '```mermaid\nflowchart LR\n    加密者 --> 加密\n    加密 --> 密文\n```\n\n#### 流程说明\n加密者加密得到密文。'
    orig_text = '加密者 加密\n加密 密文\n流程说明\n加密者加密得到密文。'
    restored = struct_md.reinsert_images(out, [(0, IMG)], orig_text)
    lines = restored.split('\n')
    mask = struct_md._fence_mask(lines)
    assert not mask[lines.index(IMG)], restored
    fixed = struct_md.fix_fenced_images('```mermaid\nflowchart LR\n' + IMG + '\n```\n正文')
    assert fixed.split('\n')[0] == IMG, fixed
    assert struct_md.fix_fenced_images(fixed) == fixed
    unbalanced = '```mermaid\n' + IMG + '\n未闭合'
    assert struct_md.fix_fenced_images(unbalanced) == unbalanced

def test_normalize_deep_headings():
    assert struct_md.normalize_struct_output('##### 联系邮箱\n#### 小节') == '#### 联系邮箱\n#### 小节'
    fenced = '```\n##### 保留\n```'
    assert struct_md.normalize_struct_output(fenced) == fenced
    text = struct_md.normalize_struct_output('###### 深\n正文')
    assert text.split('\n')[0] == '#### 深', text

def test_validate_accepts_leading_decimal():
    body = '3.14 是圆周率，计算圆的周长时使用。'
    out = '- 3.14 是圆周率，计算圆的周长时使用。'
    good, reason = struct_md.validate_struct_output(body, out)
    assert good, reason

def test_validate_accepts_dropped_heading_ordinals():
    body = '### 1. 粉丝服务平台\n粉丝服务平台是微博认证用户提供的平台。'
    out = '### 粉丝服务平台\n- 粉丝服务平台是微博认证用户提供的平台。'
    good, reason = struct_md.validate_struct_output(body, out)
    assert good, reason
    body2 = '### 2 网络消费者需求特征\n消费者的需求具有主观特性。'
    out2 = '### 网络消费者需求特征\n- 消费者的需求具有主观特性。'
    good2, reason2 = struct_md.validate_struct_output(body2, out2)
    assert good2, reason2

def test_image_line_boundaries():
    from md_links import is_standalone_image_line
    assert is_standalone_image_line('![s1](images/x/s1.jpg)')
    assert is_standalone_image_line('  <img src="a.png">  ')
    assert not is_standalone_image_line('![a](x.png) ![b](y.png)')
    assert not is_standalone_image_line('- 文字 ![a](x.png)')

def test_trivial_page_skipped():
    doc = HEADER + '## page 1\n\n1\n'
    def no_call(messages, **kw):
        raise AssertionError('纯页码页不应调模型')
    new_text, stats = struct_md.process_text(doc, no_call, {})
    assert stats['skipped_trivial'] == 1, stats
    assert new_text == doc

def test_normalize_cached_and_existing_page():
    body_with_deep = '##### 联系邮箱\n- renyingxue@tgu.edu.cn'
    doc = HEADER + '## page 1\n\n' + body_with_deep + '\n'
    cache = {struct_md.text_sha(body_with_deep): body_with_deep}
    def no_call(messages, **kw):
        raise AssertionError('已结构化页规整不应调模型')
    new_text, stats = struct_md.process_text(doc, no_call, cache)
    assert stats['normalized'] == 1, stats
    assert '#### 联系邮箱' in new_text and '#####' not in new_text
    assert cache[struct_md.text_sha(body_with_deep)].startswith('#### ')

def test_cli_workers_guard():
    r = subprocess.run([sys.executable, str(Path(TOOLS) / 'struct_md.py'),
                        '--workers', '2'], capture_output=True, text=True)
    assert r.returncode == 2, (r.returncode, r.stderr)

def test_validate_accepts_dropped_list_numbering():
    body = ('防火墙一般都包含以下三种基本功能：\n'
            '  2)控制对特殊站点的访问防火墙可以允许受保护网络中的一部分主机被外部网访问')
    out = ('### 基本功能\n- 控制对特殊站点的访问防火墙可以允许受保护网络中的一部分主机被外部网访问')
    good, reason = struct_md.validate_struct_output(body, out)
    assert good, reason

def test_validate_short_page_ok():
    good, reason = struct_md.validate_struct_output('甲乙丙丁戊己', '甲乙丙丁戊己')
    assert good, reason

def test_validate_rejects_too_short():
    body = '公钥加密体制：使用不同的密钥进行加密解密，算法可以公开，密钥也可以公开，二者存在惟一确定的关系。'
    out = '- 公钥加密体制。'
    good, _ = struct_md.validate_struct_output(body, out)
    assert not good

def test_validate_rejects_unbalanced_fence():
    body = '正文内容比较长的一段文字说明没有围栏'
    out = '```mermaid\nflowchart LR\n    A[正文内容比较长的一段文字说明没有围栏]\n'
    good, _ = struct_md.validate_struct_output(body, out)
    assert not good

def test_prompt_rules():
    msgs = struct_md.build_struct_messages('现代密码\n  对称加密体制：相同密钥。')
    text = '\n'.join(m['content'] for m in msgs)
    for kw in ('###', '####', 'mermaid', 'flowchart', '流程说明', '不臆造', '原文照录', '图片语法'):
        assert kw in text, f'提示词缺规则：{kw}'
    assert '不要输出 ## page N' in text

def test_process_text_struct_and_cache():
    calls = []
    def fake_call(messages, **kw):
        calls.append(messages)
        return '### 现代密码\n- 对称加密体制：使用相同的密钥进行加密和解密。\n- 公钥加密体制：32 位密钥，密钥不同。'
    cache = {}
    new_text, stats = struct_md.process_text(DOC, fake_call, cache)
    assert stats['structured'] == 1, stats
    assert stats['skipped_image_only'] == 2, stats
    assert stats['rejected'] == 0, stats
    assert '### 现代密码' in new_text
    assert '![s002_1](images/%E7%AC%AC%E5%9B%9B%E7%AB%A0%20%E6%B5%8B%E8%AF%95/s002_1.jpg)' in new_text
    assert new_text.startswith(HEADER.rstrip('\n'))
    # 缓存：同输入再跑不调模型
    n = len(calls)
    new_text2, stats2 = struct_md.process_text(DOC, fake_call, cache)
    assert len(calls) == n, '缓存命中时不应再调模型'
    assert new_text2 == new_text
    # 幂等：对已结构化的文本再跑，命中输出哈希跳过
    out_sha = sha(cache[sha(PAGE1)])
    assert out_sha in struct_md.structured_shas(cache)
    new_text3, stats3 = struct_md.process_text(new_text, fake_call, cache)
    assert len(calls) == n, '已结构化文本不应再调模型'
    assert new_text3 == new_text

def test_process_text_reject_falls_back():
    calls = []
    def fake_call(messages, **kw):
        calls.append(messages)
        return '- 丢失数字与内容的短输出'
    cache = {}
    new_text, stats = struct_md.process_text(DOC, fake_call, cache)
    assert stats['rejected'] == 1, stats
    assert PAGE1 in new_text, '被拒页应保留原文'
    assert sha(PAGE1) not in cache, '被拒不应写缓存'

def test_cache_versioning():
    p = TMP / 'cache.json'
    p.write_text(json.dumps({'version': 999, 'entries': {'a': 'b'}}, ensure_ascii=False), encoding='utf-8')
    assert json_cache.load_versioned_cache(p, 1, 'T') == {}, '版本不符应整份作废'
    p.write_text(json.dumps({'entries': {'a': 'b'}}, ensure_ascii=False), encoding='utf-8')
    assert json_cache.load_versioned_cache(p, 1, 'T') == {}, '旧裸格式应作废'
    p.write_text('{broken', encoding='utf-8')
    try:
        json_cache.load_versioned_cache(p, 1, 'T')
        raise AssertionError('损坏 JSON 应报错 SystemExit')
    except SystemExit:
        pass
    json_cache.save_versioned_cache(p, 1, {'x': 'y'})
    data = json.loads(p.read_text(encoding='utf-8'))
    assert data == {'version': 1, 'entries': {'x': 'y'}}, data

def test_outline_index_and_validate():
    idx = struct_md.build_outline_index(DOC)
    assert 'page 1' in idx and '现代密码' in idx, idx
    assert 'page 3' in idx
    good = '- 一、概述（page 1–2）\n  - 现代密码（page 1）\n- 二、图片页（page 3）'
    ok_, reason = struct_md.validate_outline(good, 3)
    assert ok_, reason
    gap = '- 一、概述（page 1–2）\n- 二、结尾（page 4）'
    ok_, _ = struct_md.validate_outline(gap, 3)
    assert not ok_, '越界应拒'
    missing_range = '- 一、概述\n- 二、图片（page 3）'
    ok_, _ = struct_md.validate_outline(missing_range, 3)
    assert not ok_, '缺页码应拒'
    gap2 = '- 一、概述（page 1）\n- 二、结尾（page 3）'
    ok_, _ = struct_md.validate_outline(gap2, 3)
    assert not ok_, '页码不连续应拒'
    assert not struct_md.validate_outline('', 3)[0]
    # 复合页码范围写法容忍 en dash / 全角括号
    ok3, r3 = struct_md.validate_outline('- 一、A（page 1-2）\n- 二、B（page 3）', 3)
    assert ok3, r3
    deep = '- 一、概述（page 1–2）\n  - 小节（page 1）\n    - 更细（page 1）\n- 二、图片（page 3）'
    okd, rd = struct_md.validate_outline(deep, 3)
    assert not okd and 'too_deep' in rd, (okd, rd)
    sub_out = '- 一、概述（page 1–2）\n  - 越界子项（page 9）\n- 二、图片页（page 3）'
    oks, rs = struct_md.validate_outline(sub_out, 3)
    assert not oks and 'out_of_range' in rs, (oks, rs)
    sub_no_parent = '  - 无父级（page 1）\n- 二、图片页（page 3）'
    okp, rp = struct_md.validate_outline(sub_no_parent, 3)
    assert not okp and 'no_top_level_before_sub' in rp, (okp, rp)
    lenient = '- 一、概述（page 1–2）\n- 二、结尾（page 4）'
    okl, rl = struct_md.validate_outline(lenient, 4, strict=False)
    assert okl, rl
    assert not struct_md.validate_outline(lenient, 4)[0]
    flat = struct_md.clean_outline('- 一、概述（page 1–2）\n    - 深层（page 1）')
    assert flat.split('\n')[1].startswith('  - '), flat

def test_insert_outline_idempotent():
    outline = '- 一、概述（page 1–2）\n- 二、图片页（page 3）'
    t1 = struct_md.insert_outline(DOC, outline)
    assert '## 本章大纲' in t1
    assert t1.index('## 本章大纲') < t1.index('## page 1')
    assert t1.index('## 本章大纲') > t1.index('> 来源：')
    assert PAGE1 in t1
    t2 = struct_md.insert_outline(t1, '- 一、概述（page 1–3）')
    assert t2.count('## 本章大纲') == 1, t2
    assert '- 一、概述（page 1–3）' in t2 and '图片页' not in t2
    assert PAGE1 in t2

def test_process_outline_cache_and_reject():
    outline_ok = '- 一、概述（page 1–2）\n- 二、图片页（page 3）'
    calls = []
    def fake_call(messages, **kw):
        calls.append(messages)
        return outline_ok
    cache = {}
    t, status = struct_md.process_outline(DOC, fake_call, cache)
    assert status == 'ok', status
    assert '## 本章大纲' in t and outline_ok in t
    n = len(calls)
    t2, status2 = struct_md.process_outline(t, fake_call, cache)
    assert len(calls) == n, '大纲缓存命中不应再调模型'
    assert t2 == t
    bad_calls = []
    def fake_bad(messages, **kw):
        bad_calls.append(messages)
        return '- 一、概述（page 9）'
    cache2 = {}
    t3, status3 = struct_md.process_outline(DOC, fake_bad, cache2)
    assert status3.startswith('rejected'), status3
    assert '## 本章大纲' not in t3, '被拒不应插入大纲'
    assert t3 == DOC

def test_process_outline_lenient_cache_replay():
    gap = '- 一、概述（page 1）\n- 二、结尾（page 3）'
    calls = []
    def fc(messages, **kw):
        calls.append(messages)
        return gap
    cache = {}
    t, st = struct_md.process_outline(DOC, fc, cache)
    assert st.startswith('ok_lenient'), st
    assert '一、概述（page 1）' in t
    n = len(calls)
    t2, st2 = struct_md.process_outline(t, fc, cache)
    assert st2.startswith('ok_lenient'), st2
    assert len(calls) == n and t2 == t

def test_outline_prompt_rules():
    msgs = struct_md.build_outline_messages('page 1 | 现代密码')
    text = '\n'.join(m['content'] for m in msgs)
    for kw in ('两级', 'page 3–17', '不要编造', '不要代码块'):
        assert kw in text, f'大纲提示词缺规则：{kw}'

def test_cli_end_to_end():
    # 本地假 Ollama：/api/chat 返回固定结构化结果，并计数
    state = {'n': 0}
    reply = {'message': {'role': 'assistant', 'content': '### 现代密码\n- 对称加密体制：使用相同的密钥进行加密和解密。\n- 公钥加密体制：32 位密钥，密钥不同。'}}
    class H(BaseHTTPRequestHandler):
        def do_POST(self):
            n = int(self.headers.get('Content-Length', 0))
            _ = self.rfile.read(n)
            state['n'] += 1
            body = json.dumps(reply, ensure_ascii=False).encode()
            self.send_response(200)
            self.send_header('Content-Type', 'application/json')
            self.send_header('Content-Length', str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        def log_message(self, *a):
            pass
    srv = HTTPServer(('127.0.0.1', 0), H)
    port = srv.server_address[1]
    th = threading.Thread(target=srv.serve_forever, daemon=True)
    th.start()
    try:
        fixture = TMP / 'A07' / '第四章 测试.md'
        fixture.parent.mkdir(parents=True, exist_ok=True)
        fixture.write_text(DOC, encoding='utf-8')
        state_dir = TMP / 'state'
        cmd = [sys.executable, str(Path(TOOLS) / 'struct_md.py'), str(fixture), '--apply',
               '--url', f'http://127.0.0.1:{port}', '--state-dir', str(state_dir), '--only-struct']
        r = subprocess.run(cmd, capture_output=True, text=True)
        assert r.returncode == 0, r.stderr + r.stdout
        txt = fixture.read_text(encoding='utf-8')
        assert '### 现代密码' in txt, txt
        assert '![s002_1]' in txt
        assert (state_dir / 'struct_cache.json').is_file(), '应写缓存'
        n1 = state['n']
        r2 = subprocess.run(cmd, capture_output=True, text=True)
        assert r2.returncode == 0, r2.stderr + r2.stdout
        assert state['n'] == n1, '二次运行不应再调模型'
    finally:
        srv.shutdown()

check('split-reinsert-images', test_split_and_reinsert_images)
check('validate-accepts-good', test_validate_accepts_good)
check('validate-accepts-mermaid-explanation', test_validate_accepts_added_mermaid_and_explanation)
check('normalize-deep-headings', test_normalize_deep_headings)
check('reinsert-never-inside-fence', test_reinsert_never_inside_fence)
check('validate-accepts-leading-decimal', test_validate_accepts_leading_decimal)
check('validate-accepts-dropped-heading-ordinals', test_validate_accepts_dropped_heading_ordinals)
check('trivial-page-skipped', test_trivial_page_skipped)
check('image-line-boundaries', test_image_line_boundaries)
check('normalize-cached-existing-page', test_normalize_cached_and_existing_page)
check('cli-workers-guard', test_cli_workers_guard)
check('validate-accepts-dropped-list-numbering', test_validate_accepts_dropped_list_numbering)
check('validate-short-page-ok', test_validate_short_page_ok)
check('validate-rejects-external-url', test_validate_rejects_external_url)
check('validate-rejects-image-syntax', test_validate_rejects_added_image_syntax)
check('validate-rejects-page-heading', test_validate_rejects_page_heading)
check('validate-rejects-h1-h2', test_validate_rejects_h1_h2)
check('validate-rejects-lost-number', test_validate_rejects_lost_number)
check('validate-rejects-too-short', test_validate_rejects_too_short)
check('validate-rejects-unbalanced-fence', test_validate_rejects_unbalanced_fence)
check('prompt-rules', test_prompt_rules)
check('process-struct-cache', test_process_text_struct_and_cache)
check('process-reject-fallback', test_process_text_reject_falls_back)
check('cache-versioning', test_cache_versioning)
check('outline-index-validate', test_outline_index_and_validate)
check('insert-outline-idempotent', test_insert_outline_idempotent)
check('process-outline-cache-reject', test_process_outline_cache_and_reject)
check('outline-prompt-rules', test_outline_prompt_rules)
check('outline-lenient-cache-replay', test_process_outline_lenient_cache_replay)
check('cli-end-to-end', test_cli_end_to_end)

if fails:
    print(f'FAIL summary {fails} 项失败')
    sys.exit(1)
print('PASS struct.test.sh')
PY
rc=$?
[ "$rc" -eq 0 ] || exit 1
