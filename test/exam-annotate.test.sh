#!/usr/bin/env bash
# 真题/复习说明考点标注契约（exam_annotate.py）：
#   - 真题解析：分节、题号、题型、答案行（133 题真实文件 smoke）
#   - 考点标签写回：正确答案行后 > **考点**：，幂等不重复
#   - 错题考点分布：按错题速览聚合，幂等替换
#   - 复习说明考点条目抽取 + 课件摘录检索 + 摘录页码范围校验
#   - 提示词关键规则断言
# 用法: bash test/exam-annotate.test.sh [repo根]
set -u

HERE=$(cd "$(dirname "$0")" && pwd)
REPO=${1:-$(cd "$HERE/.." && pwd)}
TOOLS="$REPO/tools/pptx2md"
PY=$(command -v python3)
[ -n "$PY" ] || { printf 'FAIL all 找不到 python3\n'; exit 1; }
for f in exam_annotate.py struct_md.py ollama_client.py json_cache.py md_pages.py md_links.py; do
	[ -f "$TOOLS/$f" ] || { printf 'FAIL all 缺少 %s（预期红）\n' "$TOOLS/$f"; exit 1; }
done

mkdir -p "$HOME/tmp/course-docs"
tmp=$(mktemp -d "$HOME/tmp/course-docs/exam-annotate-test.XXXXXX")
cleanup() {
	if command -v trash-put >/dev/null 2>&1; then trash-put "$tmp" 2>/dev/null || true; fi
}
trap cleanup EXIT

TESTTOOLS="$TOOLS" TESTTMP="$tmp" TESTREPO="$REPO" "$PY" - <<'PY' 2>&1
import json
import os
import re
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

TOOLS = os.environ['TESTTOOLS']
TMP = Path(os.environ['TESTTMP'])
REPO = Path(os.environ['TESTREPO'])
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

import exam_annotate as ea

ZHENTI = '''## 错题速览

- 一. 单选题（共2题，100分）：2（共 1 题）
- 一. 判断题（共1题，100分）：1（共 1 题）

## 一. 单选题（共2题，100分）

### 1. (单选题)某观念是(    )。

- A. 生产
- B. 产品

*我的答案:*B:产品;*正确答案:*B:产品;

*1.8*分




### 2. (单选题)"皇帝的女儿不愁嫁"是一种(    )观念。

- A. 生产
- B. 产品

*我的答案:*B:产品;*正确答案:*A:生产;

*0*分




## 一. 判断题（共1题，100分）

### 1. (判断题)微博字数限制是150字。

*我的答案:*对;*正确答案:*错;

*0*分
'''

REV = '''电商专业课考前复习与考试说明

核心信息有三点：周五考试为纸质闭卷。

一、考试安排

• 名词解释范围：集中在第一章，如数字信封、数字签名、数字证书（三者如何组合套用）、网络市场调研、关系营销

二、客观题练习与讲评

• 单选第34题：兴趣影响消费者购买行为，属于心理因素，不是文化因素。

三、论述题：AI数字人直播与AI短视频营销

• 第二问：风险识别与技术防范：先指出AI生成内容可能带来的风险，再对应说明可用哪些身份认证、加密技术来防范。
'''

def test_parse_fixture():
    qs = ea.parse_questions(ZHENTI)
    assert len(qs) == 3, [q['num'] for q in qs]
    types = [q['type'] for q in qs]
    assert types == ['单选题', '单选题', '判断题'], types
    assert qs[1]['num'] == 2
    assert '皇帝的女儿不愁嫁' in qs[1]['stem'], qs[1]['stem']
    assert qs[1]['answer'] == 'A', qs[1]['answer']

def test_parse_real_repo_smoke():
    p = REPO / 'A07电子商务' / '电子商务真题_单选判断多选.md'
    if not p.exists():
        # 独立管线仓不含课件产物，用 fixture 覆盖解析路径
        qs = ea.parse_questions(ZHENTI)
        assert len(qs) == 3, len(qs)
        return
    qs = ea.parse_questions(p.read_text(encoding='utf-8'))
    assert len(qs) == 133, len(qs)
    assert sum(1 for q in qs if q['type'] == '多选题') == 12

def test_build_batch_messages_and_parse():
    qs = ea.parse_questions(ZHENTI)
    msgs = ea.build_zhenti_messages(qs[:2])
    text = '\n'.join(m['content'] for m in msgs)
    for kw in ('考点', '2–8 字', '只输出 JSON', '同一个考点名'):
        assert kw in text, f'真题提示词缺规则：{kw}'
    assert '皇帝的女儿不愁嫁' in text, '题干应进提示词'
    tags = ea.parse_tag_json('{"1": "市场营销观念", "2": "市场营销观念"}', [1, 2])
    assert tags == {1: '市场营销观念', 2: '市场营销观念'}, tags
    assert ea.parse_tag_json('前缀 {"1": "x"} 后缀', [1]) == {1: 'x'}
    assert ea.parse_tag_json('not json', [1]) == {}
    assert ea.parse_tag_json('{"1": "过长的答案解析不应该作为标签出现超过十个字"}', [1]) == {}
    assert ea.parse_tag_json('{"1": "网络营销与传统营销关系"}', [1]) == {1: '网络营销与传统营销关系'}

def test_apply_tags_idempotent():
    qs = ea.parse_questions(ZHENTI)
    tags = {(q['type'], q['num']): '测试考点' for q in qs}
    out1 = ea.apply_tags(ZHENTI, tags)
    assert out1.count('> **考点**：测试考点') == 3, out1
    idx_ans = out1.index('*正确答案:*A:生产;')
    idx_tag = out1.index('> **考点**：测试考点', idx_ans)
    assert idx_tag > idx_ans
    out2 = ea.apply_tags(out1, tags)
    assert out2 == out1, '重复标注应幂等'
    assert out2.count('> **考点**：') == 3, '不应重复插入'

def test_apply_tags_partial_preserves_existing():
    qs = ea.parse_questions(ZHENTI)
    all_tags = {(q['type'], q['num']): '旧考点' for q in qs}
    full = ea.apply_tags(ZHENTI, all_tags)
    partial = ea.apply_tags(full, {('单选题', 2): '新考点'})
    assert partial.count('> **考点**：旧考点') == 2, partial
    assert partial.count('> **考点**：新考点') == 1, partial

def test_wrong_distribution():
    qs = ea.parse_questions(ZHENTI)
    tags = {('单选题', 2): '市场营销观念', ('判断题', 1): '微博营销'}
    sec = ea.build_wrong_distribution(ZHENTI, tags)
    assert sec.startswith('## 错题考点分布'), sec
    assert '市场营销观念' in sec and '2' in sec, sec
    assert '微博营销' in sec, sec
    out1 = ea.insert_section_after_wrong_overview(ZHENTI, sec)
    assert out1.index('## 错题速览') < out1.index('## 错题考点分布') < out1.index('## 一. 单选题'), out1
    out2 = ea.insert_section_after_wrong_overview(out1, sec)
    assert out2.count('## 错题考点分布') == 1, '重复插入应幂等'
    assert out2 == out1

def test_scope_items_and_excerpts():
    items = ea.parse_scope_items(REV)
    labels = ' '.join(it['label'] for it in items)
    for kw in ('数字信封', '数字签名', '数字证书', '关系营销', '风险识别与技术防范', '心理因素'):
        assert kw in labels, f'缺考点条目：{kw}（{labels}）'
    lecture = TMP / '第一章 电子商务安全.md'
    lecture.write_text('# 第一章\n\n## page 56\n\n数字信封是把对称密钥用接收方公钥加密后随密文一起传送的技术。\n\n## page 57\n\n无关内容。\n', encoding='utf-8')
    hits = ea.find_excerpts('数字信封', [lecture])
    assert hits and hits[0][1] == 56, hits
    assert '数字信封是把对称密钥' in hits[0][2], hits

def test_validate_scope_output():
    excerpts = [('第一章 电子商务安全.md', 56, '数字信封是把对称密钥用接收方公钥加密后随密文一起传送的技术。')]
    good = '- 第一章 电子商务安全.md（page 56）：对称密钥用接收方公钥加密后随密文传送。'
    ok_, reason = ea.validate_scope_output(good, excerpts)
    assert ok_, reason
    bad_out = '- 第一章 电子商务安全.md（page 99）：编造页码'
    ok_, _ = ea.validate_scope_output(bad_out, excerpts)
    assert not ok_, '引用摘录外页码应拒'
    assert not ea.validate_scope_output('', excerpts)[0], '空输出应拒'
    assert ea.validate_scope_output('- 课件未检索到明确表述', [])[0], '无摘录应允许未检索到'
    assert not ea.validate_scope_output('- 第一章（page 1）：乱写', [])[0], '无摘录不得引页码'
    bad_file = '- 第二章 无关.md（page 56）：编造文件名'
    ok_, _ = ea.validate_scope_output(bad_file, excerpts)
    assert not ok_, '摘录之外的课件名应拒'
    ok_, reason = ea.validate_scope_output('- 课件未检索到明确表述', excerpts)
    assert ok_, f'有摘录但不相关时应允许未检索到：{reason}'

def test_zhenti_split_retry_on_partial():
    def fake_call(messages, **kw):
        text = '\n'.join(m['content'] for m in messages)
        nums = [int(n) for n in re.findall(r'^(\d+)\. \[', text, re.M)]
        if len(nums) > 1:
            return json.dumps({str(nums[0]): '考点A'})
        return json.dumps({str(nums[0]): '考点B'})
    out, stats = ea.annotate_zhenti(ZHENTI, fake_call, {}, batch_size=2)
    assert stats['tagged'] == 3, stats
    assert out.count('> **考点**：') == 3, out
    assert stats['rejected_batches'] == 0, stats

def test_normalize_scope_output():
    assert ea.normalize_scope_output('- 课件未检索到明确表述，不要猜。') == '- 课件未检索到明确表述'
    assert ea.normalize_scope_output('- f.md（page 1）：x') == '- f.md（page 1）：x'

def test_cli_guards():
    r = subprocess.run([sys.executable, str(Path(TOOLS) / 'exam_annotate.py'),
                        '--limit', '5'], capture_output=True, text=True)
    assert r.returncode == 2, (r.returncode, r.stderr)
    r2 = subprocess.run([sys.executable, str(Path(TOOLS) / 'exam_annotate.py'),
                         '--out', str(TMP / 'x.md')], capture_output=True, text=True)
    assert r2.returncode == 2, (r2.returncode, r2.stderr)

def test_cli_apply_end_to_end():
    import traceback
    root = TMP / 'app'
    root.mkdir(parents=True, exist_ok=True)
    (root / '电子商务真题_单选判断多选.md').write_text(ZHENTI, encoding='utf-8')
    (root / '电商专业课考前复习与考试说明.md').write_text(REV, encoding='utf-8')
    (root / '第一章 电子商务安全.md').write_text(
        '# 第一章\n\n## page 56\n\n数字信封是把对称密钥用接收方公钥加密后随密文一起传送的技术。\n',
        encoding='utf-8')
    state = {'n': 0}
    class H(BaseHTTPRequestHandler):
        def do_POST(self):
            n = int(self.headers.get('Content-Length', 0))
            req = json.loads(self.rfile.read(n))
            state['n'] += 1
            sys_content = req['messages'][0]['content']
            user_content = req['messages'][-1]['content']
            if '2–8 字' in sys_content:
                reply_text = json.dumps({'1': '生产观念', '2': '市场营销观念'})
            elif '未检索到' in sys_content:
                m = re.search(r'【([^】]+) page (\d+)】', user_content)
                if m:
                    reply_text = f'- {m.group(1)}（page {m.group(2)}）：要点摘录。'
                else:
                    reply_text = '- 课件未检索到明确表述'
            else:
                reply_text = '- 未知请求'
            body = json.dumps({'message': {'role': 'assistant', 'content': reply_text}},
                              ensure_ascii=False).encode()
            self.send_response(200)
            self.send_header('Content-Type', 'application/json')
            self.send_header('Content-Length', str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        def log_message(self, *a):
            pass
    srv = HTTPServer(('127.0.0.1', 0), H)
    port = srv.server_address[1]
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        cmd = [sys.executable, str(Path(TOOLS) / 'exam_annotate.py'), '--apply',
               '--root', str(root), '--state-dir', str(TMP / 'state'),
               '--url', f'http://127.0.0.1:{port}']
        r = subprocess.run(cmd, capture_output=True, text=True)
        assert r.returncode == 0, r.stdout + r.stderr
        zt = (root / '电子商务真题_单选判断多选.md').read_text(encoding='utf-8')
        assert zt.count('> **考点**：') == 3, zt
        assert '## 错题考点分布' in zt, zt
        sc = (root / '电商专业课考前复习与考试说明.md').read_text(encoding='utf-8')
        assert '## 考点速查（对照课件）' in sc, sc
        assert '未通过校验' not in sc, sc
        assert '数字信封' in sc, sc
        n1 = state['n']
        r2 = subprocess.run(cmd, capture_output=True, text=True)
        assert r2.returncode == 0, r2.stdout + r2.stderr
        assert state['n'] == n1, '二次运行应全部命中缓存'
    finally:
        srv.shutdown()

def test_scope_prompt_rules():
    msgs = ea.build_scope_messages([{'label': '数字信封', 'query': '数字信封'}],
                                   [('f.md', 56, '摘录文本')])
    text = '\n'.join(m['content'] for m in msgs)
    for kw in ('只用摘录', '未检索到明确表述', '不要猜', '只输出 Markdown 列表'):
        assert kw in text, f'考点对照提示词缺规则：{kw}'

def test_scope_section_insert_idempotent():
    out = ea.insert_scope_section(REV, '## 考点速查（对照课件）\n\n- **数字信封** — f.md（page 56）：x')
    assert out.startswith(REV.rstrip('\n')), '原文不得改写'
    assert '## 考点速查（对照课件）' in out
    out2 = ea.insert_scope_section(out, '## 考点速查（对照课件）\n\n- 替换')
    assert out2.count('## 考点速查（对照课件）') == 1, out2
    assert '- 替换' in out2 and 'f.md（page 56）' not in out2

check('parse-fixture', test_parse_fixture)
check('parse-real-repo-smoke', test_parse_real_repo_smoke)
check('zhenti-messages-json', test_build_batch_messages_and_parse)
check('apply-tags-idempotent', test_apply_tags_idempotent)
check('apply-tags-partial-preserves', test_apply_tags_partial_preserves_existing)
check('wrong-distribution', test_wrong_distribution)
check('scope-items-excerpts', test_scope_items_and_excerpts)
check('validate-scope-output', test_validate_scope_output)
check('scope-prompt-rules', test_scope_prompt_rules)
check('scope-section-insert', test_scope_section_insert_idempotent)
check('zhenti-split-retry', test_zhenti_split_retry_on_partial)
check('normalize-scope-output', test_normalize_scope_output)
check('cli-guards', test_cli_guards)
check('cli-apply-end-to-end', test_cli_apply_end_to_end)

if fails:
    print(f'FAIL summary {fails} 项失败')
    sys.exit(1)
print('PASS exam-annotate.test.sh')
PY
rc=$?
[ "$rc" -eq 0 ] || exit 1
