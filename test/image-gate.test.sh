#!/usr/bin/env bash
# 图像分类准入 + 版面行序检测 + VL 输出接受检查 + mermaid 围栏放行契约：
#   - 图像先分类（文字截图 / 逻辑图 / 网页截图 / 装饰），网页截图只留标注性文字
#   - 版面/行序异常（多栏 gutter、行内 x 跳变、中英边界断裂、左右半句不连贯）命中即送 VL（slide_chars<30）
#   - 视觉模型输出为空/退化则回退 OCR，不直接覆盖
#   - VL_PROMPT 仅在明显连线/箭头逻辑图才允许 mermaid；无连线并列概念用 #### 小节 + 列表或段落
#   - verify_outputs.py / md_sanitize.strip_external_images 放行 mermaid 围栏
# 用法: bash test/image-gate.test.sh [repo根]
set -u

HERE=$(cd "$(dirname "$0")" && pwd)
REPO=${1:-$(cd "$HERE/.." && pwd)}
TOOLS="$REPO/tools/pptx2md"
[ -f "$TOOLS/pptx2md_final.py" ] || { printf 'FAIL all 缺少 %s\n' "$TOOLS/pptx2md_final.py"; exit 1; }

if [ -n "${COURSE_DOCS_PYTHON:-}" ]; then
	run_py() { "$COURSE_DOCS_PYTHON" "$@"; }
elif command -v uv >/dev/null 2>&1 && [ -d "$TOOLS/.venv" ]; then
	run_py() { uv run --directory "$TOOLS" python "$@"; }
else
	run_py() { python3 "$@"; }
fi

mkdir -p "$HOME/tmp/course-docs"
tmp=$(mktemp -d "$HOME/tmp/course-docs/image-gate-test.XXXXXX")
cleanup() {
	# Best-effort cleanup：临时目录在 ~/tmp/course-docs 下，回收失败不影响测试结论（豁免理由）。
	if command -v trash-put >/dev/null 2>&1; then trash-put "$tmp" 2>/dev/null || true; fi
}
trap cleanup EXIT

out=$(TESTTOOLS="$TOOLS" TESTTMP="$tmp" run_py - <<'PY' 2>&1
import io
import json
import os
import subprocess
import sys
import traceback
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
    except AssertionError as e:
        bad(name, str(e))
    except Exception:
        bad(name, traceback.format_exc(limit=2).replace('\n', ' | '))
    else:
        ok(name)

try:
    import pptx2md_final as P
    import image_gate as G
    from PIL import Image, ImageDraw
except Exception:
    print('FAIL import 无法导入 pptx2md_final / image_gate / PIL：' + traceback.format_exc(limit=2).replace('\n', ' | '))
    sys.exit(1)


def box(text, x1, y1, x2, y2, score=0.99):
    return {'text': text, 'score': score, 'x1': x1, 'y1': y1, 'x2': x2, 'y2': y2,
            'x': x1, 'y': (y1 + y2) / 2}


# ---------- 1. 版面/行序信号 ----------

def t_gutter_and_row_gap():
    # 两栏排版（类似 s020_1 星形五概念：左右两列文字，中间大 gutter）
    boxes = [
        box('关系营销观念（relationshipmarketing', 100, 100, 400, 130),
        box('concept）认为企业营销是一个过程', 100, 140, 400, 170),
        box('竞争者供应商分销商政府机构', 100, 180, 400, 210),
        box('进入21世纪经济全球化进程加快', 800, 105, 1100, 135),
        box('全球经济一体化市场全球化格局形成', 800, 145, 1100, 175),
        box('任何企业都可以借助现代信息技术', 800, 185, 1100, 215),
    ]
    sigs = G.layout_signals(boxes, 1200)
    assert 'gutter' in sigs, f'应检出多栏垂直空白 gutter，实际 {sigs}'
    assert 'row_gap' in sigs, f'应检出同行 x 间距跳变，实际 {sigs}'

def t_script_break():
    boxes = [box('关系营销观念（relationshipmarketing', 100, 100, 500, 130)]
    sigs = G.layout_signals(boxes, 1200)
    assert 'script_break' in sigs, f'未闭合长英文词应判中英边界断裂，实际 {sigs}'
    boxes_ok = [box('大市场营销观念（megamarketingconcept）是', 100, 100, 500, 130)]
    sigs_ok = G.layout_signals(boxes_ok, 1200)
    assert 'script_break' not in sigs_ok, f'成对括号内的中英术语不应误报，实际 {sigs_ok}'
    boxes_num = [box('产品型号A12345B接口', 100, 100, 500, 130)]
    assert 'script_break' in G.layout_signals(boxes_num, 1200), '字母数字多段连写应报 script_break'
    for normal in ('使用Internet网络进行电子支付', '带宽为100M的企业专线', '采用Windows系统部署'):
        assert 'script_break' not in G.layout_signals([box(normal, 100, 100, 700, 130)], 1200), \
            f'正常中英混排术语不应误报 script_break：{normal}'

def t_lexicon_break():
    good = [box('企业营销是一个与顾客建立长期互利关系的过程', 100, 100, 700, 130)]
    assert 'lexicon_break' not in G.layout_signals(good, 1000), '正常中文长句不应报词表命中骤降'
    bad_boxes = [box('龘靐齉爩麤灪籲齾龖龗龘靐齉爩麤灪籲齾龖龗龘靐齉爩麤灪籲齾龖龗龘靐齉爩麤', 100, 100, 700, 130)]
    assert 'lexicon_break' in G.layout_signals(bad_boxes, 1000), '长段生僻乱码应报 lexicon_break'
    # 命中率骤降（不是只看命中为 0）：50 字乱码里恰好含 1 个常用二字词也应报
    one_hit = [box('龘靐齉爩麤灪籲齾龖龗龘靐齉爩麤灪籲齾龖龗龘靐齉爩麤灪籲齾龖龗龘靐齉爩麤灪籲齾企业龘靐齉爩麤灪', 100, 100, 700, 130)]
    assert 'lexicon_break' in G.layout_signals(one_hit, 1000), '长段乱码命中率骤降应报 lexicon_break'
    # 多行正常中文里混一行乱码：相对同图基线骤降才报
    mixed = [
        box('企业营销谋求与顾客建立长期互利共赢的合作关系', 100, 100, 700, 130),
        box('电子商务的安全问题关系到交易各方的切身利益', 100, 145, 700, 175),
        box('龘靐齉爩麤灪籲齾龖龗龘靐齉爩麤灪籲齾龖龗龘靐齉爩麤灪籲齾龖龗龘靐齉爩麤', 100, 190, 700, 220),
    ]
    assert 'lexicon_break' in G.layout_signals(mixed, 1000), '正常多行中夹的乱码长行应报 lexicon_break'
    clean_multi = [
        box('企业营销谋求与顾客建立长期互利共赢的合作关系', 100, 100, 700, 130),
        box('电子商务的安全问题关系到交易各方的切身利益', 100, 145, 700, 175),
        box('海关审核出口退税负责人的签章需要加盖验讫章备案', 100, 190, 700, 220),
    ]
    assert 'lexicon_break' not in G.layout_signals(clean_multi, 1000), '正常多行长句即使词表命中偏低也不应误报'

def t_semantic_break():
    # 同一行两段成句文字，中间有间距但无标点衔接 → 左右半句不连贯
    boxes = [
        box('企业营销谋求与顾客建立长期互利关系', 100, 100, 500, 130),
        box('消费者凭借发达的信息网络全面搜集信息', 545, 102, 900, 132),
    ]
    sigs = G.layout_signals(boxes, 1000)
    assert 'semantic_break' in sigs, f'应检出左右半句不连贯，实际 {sigs}'

def t_clean_single_column():
    boxes = [
        box('安全性问题是电子商务开展过程中的焦点', 100, 100, 900, 130),
        box('影响电子商务广泛应用的首要问题就是安全问题', 100, 140, 900, 170),
        box('防火墙与加密技术用于保障交易数据安全', 100, 180, 900, 210),
    ]
    sigs = G.layout_signals(boxes, 1000)
    assert sigs == [], f'正常单栏文字不应报版面异常，实际 {sigs}'


# ---------- 2. 图像分类与网页截图标注提取 ----------

def t_classify_s005_1_like():
    raw = [
        box('支付宝', 48, 33, 81, 46, 0.79),
        box('SRRIT:', 74, 59, 94, 66, 0.58),
        box('192', 164, 60, 174, 65, 0.55),
        box('套取银行卡敏感信息', 105, 128, 215, 141, 1.0),
    ]
    boxes = P.filter_ocr_boxes(raw)
    lines = P.merge_clean_lines(boxes)
    itype = G.classify_image(raw, lines, 372, 254, colored_ratio=0.09, has_connectors=False)
    assert itype == 'web_screenshot', f's005_1 类似低分辨率标注截图应判 web_screenshot，实际 {itype}'
    ann = G.select_annotation_texts(raw, boxes)
    joined = '|'.join(ann)
    assert '支付宝' in joined and '套取银行卡敏感信息' in joined, f'应保留标注文字，实际 {ann}'
    assert 'SRRIT' not in joined and '192' not in joined, f'不应保留噪声，实际 {ann}'

def t_classify_s005_2_like():
    raw = [
        box('全山连提服', 19, 4, 78, 13, 0.69),
        box('[网购保镖]您访问的是钓鱼、欺诈类网站', 72, 41, 354, 55, 0.93),
        box('金山毒霸提醒您', 210, 75, 275, 85, 0.90),
        box('您要访问的网站：hut://.ehin', 26, 87, 175, 98, 0.84),
        box('金山毒翁提醒您：', 26, 106, 98, 117, 0.92),
        box('成功拦截网页挂马攻击', 215, 99, 322, 110, 0.99),
        box('这是一个假冒的银行网站，可能会盗窃您的', 26, 125, 177, 135, 0.93),
        box('测览器正在访问的钢页含有挂马网址：', 191, 124, 324, 134, 0.90),
        box('信息', 25, 140, 48, 151, 0.87),
        box('http://ww.grqingwn.c/aboet/Dow', 190, 137, 326, 147, 0.79),
        box('该网页含有恶意攻击代码，会通过测器属同', 191, 148, 345, 158, 0.85),
        box('拦截假冒网银和网页挂马', 25, 163, 211, 180, 0.99),
        box('运行木马。可能会盗取您额产及隐私', 213, 161, 344, 170, 0.86),
        box('关闭此网页', 118, 215, 168, 227, 0.98),
        box('确定', 308, 214, 331, 226, 1.0),
    ]
    boxes = P.filter_ocr_boxes(raw)
    lines = P.merge_clean_lines(boxes)
    itype = G.classify_image(raw, lines, 362, 246, colored_ratio=0.386, has_connectors=False)
    assert itype == 'web_screenshot', f's005_2 类似网页截图应判 web_screenshot，实际 {itype}'
    ann = G.select_annotation_texts(raw, boxes)
    joined = ''.join(ann)
    assert '拦截假冒网银和网页挂马' in joined, f'应保留大字标题/标注，实际 {ann}'
    assert '全山连提服' not in joined and '恶意攻击代码' not in joined, f'不应转写网页正文乱码，实际 {ann}'
    assert len(''.join(ann)) < 60, f'标注文字应远少于整页正文，实际 {ann}'

def t_classify_logic_diagram():
    im = Image.new('RGB', (600, 360), (255, 255, 255))
    d = ImageDraw.Draw(im)
    d.rectangle([60, 60, 220, 130], outline=(0, 0, 0), width=3)
    d.rectangle([360, 60, 540, 130], outline=(0, 0, 0), width=3)
    d.rectangle([60, 230, 220, 300], outline=(0, 0, 0), width=3)
    d.line([220, 95, 360, 95], fill=(0, 0, 0), width=3)
    d.line([140, 130, 140, 230], fill=(0, 0, 0), width=3)
    has = G.detect_connector_lines(im)
    assert has, '带方框+连线的流程图应检出连接线'
    raw = [box('开始', 90, 80, 150, 110), box('判断', 400, 80, 500, 110),
           box('结束', 90, 250, 150, 280)]
    boxes = P.filter_ocr_boxes(raw)
    lines = P.merge_clean_lines(boxes)
    itype = G.classify_image(raw, lines, 600, 360, colored_ratio=0.0, has_connectors=has)
    assert itype == 'logic_diagram', f'带连接线+短标签碎片应判 logic_diagram，实际 {itype}'
    plain = Image.new('RGB', (600, 360), (255, 255, 255))
    dp = ImageDraw.Draw(plain)
    dp.rectangle([40, 40, 560, 320], outline=(230, 230, 230), width=1)
    for i in range(5):
        dp.line([80, 80 + i * 40, 130, 80 + i * 40], fill=(0, 0, 0), width=1)
    assert not G.detect_connector_lines(plain), '普通文字横线不应误判为逻辑图连接线'
    underlines = Image.new('RGB', (600, 360), (255, 255, 255))
    du = ImageDraw.Draw(underlines)
    du.line([40, 100, 540, 100], fill=(0, 0, 0), width=2)
    du.line([40, 220, 540, 220], fill=(0, 0, 0), width=2)
    assert not G.detect_connector_lines(underlines), '两条不相连下划线不应判逻辑图'
    box_only = Image.new('RGB', (600, 360), (255, 255, 255))
    db = ImageDraw.Draw(box_only)
    db.rectangle([60, 60, 220, 130], outline=(0, 0, 0), width=3)
    assert not G.detect_connector_lines(box_only), '单独一个方框（无连线/层级）不应判逻辑图'


# ---------- 3. need_vl 判定树 ----------

def t_fragmented_shared():
    assert G.fragmented(G.OCRStats(0.99, 5, 6, 0.6)), '多行短标签应判碎片'
    assert not G.fragmented(G.OCRStats(0.99, 5, 20, 0.0)), '长句整段不应判碎片'


def t_classify_ui_words_text_page():
    # 电商/网银课件正文页：UI 词命中多、字高均匀、行数多 → 不能误判 web_screenshot
    raw = [
        box('电子商务安全中的网银支付风险分析', 80, 40, 620, 64, 0.99),
        box('用户登录网站后输入账号和密码完成支付', 80, 90, 700, 112, 0.99),
        box('浏览器与商户服务器之间通过加密协议传输', 80, 130, 700, 152, 0.99),
        box('验证码用于确认访问者是本人而非机器程序', 80, 170, 700, 192, 0.99),
        box('账号被盗会导致资金损失和信息泄露风险', 80, 210, 700, 232, 0.99),
        box('商户需要对交易数据进行签名与安全审计', 80, 250, 700, 272, 0.99),
    ]
    boxes = P.filter_ocr_boxes(raw)
    lines = P.merge_clean_lines(boxes)
    itype = G.classify_image(raw, lines, 800, 450, colored_ratio=0.0, has_connectors=False)
    assert itype != 'web_screenshot', f'密集正文页命中 UI 词也不能判 web_screenshot，实际 {itype}'


def t_apply_image_type_fallback():
    # 字高均匀的正文页即使被判 web_screenshot，抽不到标注文字也必须回退原文（不能整页丢字）
    raw = [box('防火墙用于隔离内外网并过滤非法访问', 50, 50, 400, 74, 0.99),
           box('加密技术保障交易数据在传输中不被窃听', 50, 90, 400, 114, 0.99)]
    boxes = P.filter_ocr_boxes(raw)
    lines = P.merge_clean_lines(boxes)
    itype, out = G.apply_image_type('web_screenshot', raw, boxes, lines)
    assert itype == 'text', f'抽不到标注文字应回退 text，实际 {itype}'
    assert out == lines, f'回退后应保留 OCR 原文，实际 {out}'
    itype2, out2 = G.apply_image_type('web_screenshot', raw[:1], boxes[:1], lines[:1])
    assert itype2 == 'web_screenshot' or out2 == lines[:1], '保留标注或在无标注时回退原文'


def t_logic_diagram_requires_fragmented():
    # 有连接线但文字是成句长文（不是短标签碎片）→ 不算逻辑图，避免强制送 VL
    raw = [box('企业通过供应链金融为上下游提供融资服务', 80, 80, 520, 104, 0.86),
           box('平台利用交易数据评估中小企业的信用风险水平', 80, 140, 520, 164, 0.86),
           box('银行据此向符合条件的企业发放短期流动资金贷款', 80, 200, 520, 224, 0.86)]
    boxes = P.filter_ocr_boxes(raw)
    lines = P.merge_clean_lines(boxes)
    itype = G.classify_image(raw, lines, 600, 360, colored_ratio=0.0, has_connectors=True)
    assert itype != 'logic_diagram', f'无短标签碎片时不应判 logic_diagram，实际 {itype}'


def t_table_grid_not_logic_diagram():
    im = Image.new('RGB', (600, 360), (255, 255, 255))
    d = ImageDraw.Draw(im)
    for x in (80, 240, 400, 560):
        d.line([x, 60, x, 300], fill=(0, 0, 0), width=2)
    for y in (60, 140, 220, 300):
        d.line([80, y, 560, y], fill=(0, 0, 0), width=2)
    assert not G.detect_connector_lines(im), '规则表格网格（等距横竖线相交）不应判为逻辑图连接线'


def t_should_keep_logic_diagram():
    assert G.should_keep('logic_diagram', 6, 10), '短标签逻辑图即使 OCR 字数 < min_ocr_chars 也应保留送 VL'
    assert not G.should_keep('text', 6, 10), '文字不足的普通图应丢弃'
    assert not G.should_keep('decor', 100, 10), '装饰图无论 OCR 多少都丢弃'
    assert G.should_keep('text', 12, 10), '文字足够的文字图应保留'


def t_need_vl_layout_anomaly():
    good = G.OCRStats(0.99, 6, 20, 0.0)
    assert G.needs_vl(True, True, 'text', 0, good, ['gutter', 'row_gap']), \
        '行序异常且 slide_chars<30 应送 VL（即使 avg_score 高、行很长）'
    assert not G.needs_vl(True, True, 'text', 80, good, ['gutter']), 'slide_chars>=30 不应送 VL'
    assert not G.needs_vl(True, True, 'text', 0, good, []), '无任何异常不应送 VL'
    low = G.OCRStats(0.70, 4, 4, 0.8)
    assert not G.needs_vl(True, True, 'web_screenshot', 0, low, ['gutter']), \
        '网页截图不送 VL（只抽标注文字）'
    short = G.OCRStats(0.99, 3, 3, 1.0)
    assert G.needs_vl(True, True, 'logic_diagram', 0, short, []), '逻辑图应送 VL 转写'


# ---------- 4. VL 输出接受检查 / 回退 ----------

def t_vl_accept():
    assert not P.accept_vl_text('', ''), '空输出应拒绝'
    assert not P.accept_vl_text('   \n  ', '一段正常 OCR 文本用于回退'), '纯空白应拒绝'
    assert not P.accept_vl_text('。。。！？', '一段正常 OCR 文本'), '纯标点退化输出应拒绝'
    assert not P.accept_vl_text('同一行' * 12, '一段正常 OCR 文本'), '重复退化输出应拒绝'
    assert not P.accept_vl_text('啊', '这是一段很长很长的 OCR 识别结果用来测试退化回退判断'), '远短于 OCR 的退化输出应拒绝'
    good = '### 标题\n\n#### 概念一\n- 要点说明文字'
    assert P.accept_vl_text(good, '一些 OCR 文本'), '正常 Markdown 应接受'
    mermaid = '```mermaid\nflowchart LR\n  A[开始] --> B[结束]\n```'
    assert P.accept_vl_text(mermaid, '开始 结束'), '纯 mermaid 骨架应接受'
    assert P.choose_vl_text('', 'OCR 原文') is None, '空 VL 应回退 OCR'
    assert P.choose_vl_text(good, 'OCR 原文') == good.strip(), '有效 VL 应返回正文'


def t_vl_cache_versioned():
    p = TMP / 'vl_legacy.json'
    p.write_text(json.dumps({'abc': {'text': '旧提示词结果'}}), encoding='utf-8')
    assert P.load_vl_cache(p) == {}, '旧裸 {sha: res} VL 缓存应整体作废重算'
    p2 = TMP / 'vl.json'
    entries = {'abc': {'text': '新提示词结果'}}
    P.save_vl_cache(p2, entries)
    doc = json.loads(p2.read_text(encoding='utf-8'))
    assert doc.get('version') == P.VL_CACHE_VERSION, f'VL 缓存缺版本号: {doc}'
    assert doc.get('entries') == entries
    assert P.load_vl_cache(p2) == entries, 'VL 缓存 roundtrip 不一致'
    p3 = TMP / 'vl_broken.json'
    p3.write_text('{bad json', encoding='utf-8')
    try:
        P.load_vl_cache(p3)
    except SystemExit:
        return
    raise AssertionError('VL 缓存 JSON 损坏应直接报错，不能静默丢整份缓存')

# ---------- 5. 提示词与 mermaid 围栏放行 ----------

def t_prompt():
    p = P.VL_PROMPT
    assert 'mermaid' in p, 'VL_PROMPT 应包含 mermaid 规则'
    assert '连线' in p and '箭头' in p, 'VL_PROMPT 应限制仅在明显连线/箭头时用 mermaid'
    assert '无连线' in p, 'VL_PROMPT 应说明无连线并列概念走小节+段落'
    assert '```mermaid' in p and 'flowchart' in p, 'VL_PROMPT 应给出 mermaid 围栏与 flowchart 写法'
    assert '节点标签' in p and '短' in p, 'VL_PROMPT 应要求 mermaid 节点只放短标签'
    assert '章节' in p and '###' in p and '####' in p, 'VL_PROMPT 应说明章节标题层级识别（### / ####）'
    assert 'Markdown 表格' in p, 'VL_PROMPT 应要求表格用 Markdown 表格'
    assert '只输出' in p, 'VL_PROMPT 应要求只输出转写内容'
    assert '编造' in p, 'VL_PROMPT 应禁止编造图中没有的文字'
    assert '水印' in p and '页码' in p, 'VL_PROMPT 应要求忽略水印与页码'
    assert '网页' in p, 'VL_PROMPT 应说明网页/界面截图只转写标注'


def t_prompt_version_bumped():
    p = P.VL_PROMPT
    assert P.VL_CACHE_VERSION >= 3, ('VL_PROMPT 已改（章节标题/mermaid 边界/表格）',
        f'VL_CACHE_VERSION 必须升到 >=3 以作废旧提示词缓存，当前 {P.VL_CACHE_VERSION}')

def t_strip_external_keeps_mermaid():
    text = '### 标题\n\n```mermaid\nflowchart LR\n  A[开始] --> B[结束]\n```\n\n正文'
    out = P.strip_external_images(text)
    assert '```mermaid' in out and 'flowchart LR' in out, f'mermaid 围栏不应被清理：{out!r}'

def t_verify_accepts_mermaid():
    root = TMP / 'A07mermaid'
    (root / 'images' / 'demo').mkdir(parents=True)
    # 1x1 png
    Image.new('RGB', (2, 2), (255, 255, 255)).save(root / 'images' / 'demo' / 's001_1.jpg')
    md = ('# demo\n\n## page 1\n\n![s001_1](images/demo/s001_1.jpg)\n\n'
          '```mermaid\nflowchart LR\n  A[开始] --> B[结束]\n'
          '  %% ![not-an-image](https://example.com/inside-fence.png)\n```\n')
    (root / 'demo.md').write_text(md, encoding='utf-8')
    proc = subprocess.run([sys.executable, str(Path(TOOLS) / 'verify_outputs.py'), str(root)],
                          capture_output=True, text=True)
    assert proc.returncode == 0, f'verify_outputs 应放行 mermaid 围栏：rc={proc.returncode} {proc.stdout} {proc.stderr}'


check('layout-gutter-row-gap', t_gutter_and_row_gap)
check('layout-script-break', t_script_break)
check('layout-lexicon-break', t_lexicon_break)
check('layout-semantic-break', t_semantic_break)
check('layout-clean-single-column', t_clean_single_column)
check('classify-s005-1-web-annotation', t_classify_s005_1_like)
check('classify-s005-2-web-annotation', t_classify_s005_2_like)
check('classify-logic-diagram-connectors', t_classify_logic_diagram)
check('fragmented-shared', t_fragmented_shared)
check('should-keep-logic-diagram', t_should_keep_logic_diagram)
check('classify-ui-words-text-page', t_classify_ui_words_text_page)
check('apply-image-type-fallback', t_apply_image_type_fallback)
check('logic-diagram-requires-fragmented', t_logic_diagram_requires_fragmented)
check('table-grid-not-logic-diagram', t_table_grid_not_logic_diagram)
check('need-vl-layout-anomaly', t_need_vl_layout_anomaly)
check('vl-accept-fallback', t_vl_accept)
check('vl-cache-versioned', t_vl_cache_versioned)
check('vl-prompt-mermaid-rules', t_prompt)
check('vl-prompt-version-bumped', t_prompt_version_bumped)
check('strip-external-keeps-mermaid', t_strip_external_keeps_mermaid)
check('verify-outputs-accepts-mermaid', t_verify_accepts_mermaid)
sys.exit(1 if fails else 0)
PY
)
rc=$?
printf '%s\n' "$out"
if [ "$rc" -ne 0 ]; then
	printf 'FAIL all image-gate 契约未通过 (rc=%d)\n' "$rc"
	exit 1
fi
exit 0
