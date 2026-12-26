#!/usr/bin/env bash
# OCR 输入修正 + 缓存版本化契约：
#   - RGBA/LA/P 图片在 ocr_bytes() 入口合成到白底后再送 RapidOCR
#     （RapidOCR 对 RGBA 的 cvt_four_to_three 在 mean>0 时整幅反相、P 模式按调色板索引当灰度，
#      实测透明底黑字图 raw 读 0 字，白底合成后正常读出）
#   - 不带透明通道的图片原样返回，不重新编码
#   - ocr_cache.json 带版本号 {version, entries}；旧格式（裸 {sha: lines}）整体作废重算，
#     JSON 损坏直接报错（不静默丢缓存）
# 用法: bash test/ocr-input.test.sh [repo根]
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
tmp=$(mktemp -d "$HOME/tmp/course-docs/ocr-input-test.XXXXXX")
cleanup() {
	if command -v trash-put >/dev/null 2>&1; then trash-put "$tmp" 2>/dev/null || true; fi
}
trap cleanup EXIT

out=$(TESTTOOLS="$TOOLS" TESTTMP="$tmp" run_py - <<'PY' 2>&1
import io
import json
import os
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
    from PIL import Image, ImageDraw, ImageFont
except Exception:
    print('FAIL import 无法导入 pptx2md_final 或 PIL：' + traceback.format_exc(limit=2).replace('\n', ' | '))
    sys.exit(1)

def font(size):
    for path in ('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf',
                 '/usr/share/fonts/TTF/DejaVuSans-Bold.ttf'):
        if Path(path).exists():
            return ImageFont.truetype(path, size)
    return ImageFont.load_default(size=size)

def rgba_fixture():
    """透明底 + 不透明黑字 + 一块灰色（让 mask 后 mean>0，触发 RapidOCR 反相分支）。"""
    im = Image.new('RGBA', (620, 260), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.text((20, 30), 'HELLO 12345', fill=(0, 0, 0, 255), font=font(52))
    d.text((20, 120), 'WORLD 67890', fill=(0, 0, 0, 255), font=font(52))
    d.rectangle([520, 20, 610, 100], fill=(128, 128, 128, 255))
    buf = io.BytesIO(); im.save(buf, 'PNG')
    return buf.getvalue()

def palette_fixture():
    """P 调色板模式图（透明底黑字）。"""
    im = Image.new('RGBA', (420, 160), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.text((10, 40), 'PALETTE 42', fill=(0, 0, 0, 255), font=font(40))
    pi = im.convert('P', palette=Image.ADAPTIVE, colors=8)
    buf = io.BytesIO(); pi.save(buf, 'PNG')
    return buf.getvalue()

def rgb_jpeg_fixture():
    im = Image.new('RGB', (120, 60), (250, 250, 250))
    d = ImageDraw.Draw(im)
    d.text((8, 12), 'RGB 7', fill=(0, 0, 0), font=font(28))
    buf = io.BytesIO(); im.save(buf, 'JPEG', quality=80)
    return buf.getvalue()

def la_fixture():
    im = Image.new('LA', (80, 40), (0, 0))
    d = ImageDraw.Draw(im)
    d.rectangle([10, 10, 40, 30], fill=(0, 255))
    buf = io.BytesIO(); im.save(buf, 'PNG')
    return buf.getvalue()

def as_rgb(blob):
    im = Image.open(io.BytesIO(blob))
    assert im.mode == 'RGB', f'mode={im.mode}（期望 RGB）'
    return im

def detect_palette_garbage():
    # P 模式原始字节喂 RapidOCR 会按调色板索引当灰度（0 检出是典型现象）——作为背景信息记录
    raw = palette_fixture()
    ocr = P.get_ocr()
    res, _ = ocr(raw)
    print('     (info) P 模式 raw 检出行数=%d' % len(res or []))

# ---------- 1. 输入修正：RGBA / P / LA / RGB ----------

def t_rgba_helper():
    blob = rgba_fixture()
    out = P.ocr_input_bytes(blob)
    assert out != blob, 'RGBA 输入应被转换'
    im = as_rgb(out)
    assert im.getpixel((5, 5)) == (255, 255, 255), f'透明区未合成到白底: {im.getpixel((5, 5))}'
    assert im.getpixel((560, 60)) == (128, 128, 128), f'不透明区颜色被改: {im.getpixel((560, 60))}'

def t_palette_helper():
    blob = palette_fixture()
    im = as_rgb(P.ocr_input_bytes(blob))
    assert im.getpixel((5, 5)) == (255, 255, 255), f'P 模式透明区未合成到白底: {im.getpixel((5, 5))}'

def t_la_helper():
    im = as_rgb(P.ocr_input_bytes(la_fixture()))
    assert im.getpixel((2, 2)) == (255, 255, 255), f'LA 透明区未合成到白底: {im.getpixel((2, 2))}'
    assert im.getpixel((20, 20)) == (0, 0, 0), f'LA 不透明区颜色被改: {im.getpixel((20, 20))}'

def t_rgb_passthrough():
    blob = rgb_jpeg_fixture()
    out = P.ocr_input_bytes(blob)
    assert out == blob, 'RGB 输入应原样返回（不重新编码）'

def t_rgba_ocr_e2e():
    blob = rgba_fixture()
    lines = P.ocr_bytes(('s001_1', blob))[1]
    text = ''.join(l['text'] for l in lines)
    assert 'HELLO' in text and '67890' in text, f'白底合成后应读出两行文字，实际 lines={text!r}'

def t_palette_ocr_e2e():
    blob = palette_fixture()
    lines = P.ocr_bytes(('s001_2', blob))[1]
    text = ''.join(l['text'] for l in lines)
    assert 'PALETTE' in text, f'P 模式白底合成后应读出文字，实际 lines={text!r}'

# ---------- 2. 缓存版本化 ----------

def t_cache_legacy_discarded():
    p = TMP / 'legacy.json'
    p.write_text(json.dumps({'abc': [{'text': '旧缓存', 'score': 0.9, 'x': 0, 'y': 0,
                                      'x1': 0, 'x2': 1, 'y1': 0, 'y2': 1}]}), encoding='utf-8')
    got = P.load_ocr_cache(p)
    assert got == {}, f'旧格式应整体作废，实际 {got!r}'

def t_cache_roundtrip():
    p = TMP / 'cache.json'
    entries = {'abc': [{'text': '新缓存', 'score': 0.9, 'x': 0, 'y': 0,
                        'x1': 0, 'x2': 1, 'y1': 0, 'y2': 1}]}
    P.save_ocr_cache(p, entries)
    doc = json.loads(p.read_text(encoding='utf-8'))
    assert doc.get('version') == P.OCR_CACHE_VERSION, f'缺版本号: {doc.get("version")}'
    assert doc.get('entries') == entries, f'entries 不一致: {doc!r}'
    assert P.load_ocr_cache(p) == entries, 'roundtrip 读回不一致'

def t_cache_wrong_version():
    p = TMP / 'wrongver.json'
    p.write_text(json.dumps({'version': P.OCR_CACHE_VERSION + 1, 'entries': {'k': []}}), encoding='utf-8')
    assert P.load_ocr_cache(p) == {}, '版本不符应作废重算'

def t_cache_missing_file():
    assert P.load_ocr_cache(TMP / 'nope.json') == {}, '缺文件应返回空缓存'

def t_cache_corrupt_raises():
    p = TMP / 'broken.json'
    p.write_text('{not json', encoding='utf-8')
    try:
        P.load_ocr_cache(p)
    except SystemExit:
        return
    raise AssertionError('JSON 损坏应直接报错，不能静默丢整份缓存')

# ---------- 3. compress_jpg 行为不回归（与合成共用） ----------

def t_compress_jpg_white_bg():
    jpg, (w, h) = P.compress_jpg(rgba_fixture(), 1000, 75)
    im = Image.open(io.BytesIO(jpg))
    assert im.mode == 'RGB' and (w, h) == (620, 260), f'mode/size 异常: {im.mode} {(w, h)}'
    r, g, b = im.getpixel((5, 5))
    assert r > 245 and g > 245 and b > 245, f'透明区未合成到白底: {(r, g, b)}'

check('rgba-helper', t_rgba_helper)
check('palette-helper', t_palette_helper)
check('la-helper', t_la_helper)
check('rgb-passthrough', t_rgb_passthrough)
detect_palette_garbage()
check('rgba-ocr-e2e', t_rgba_ocr_e2e)
check('palette-ocr-e2e', t_palette_ocr_e2e)
check('cache-legacy-discarded', t_cache_legacy_discarded)
check('cache-roundtrip', t_cache_roundtrip)
check('cache-wrong-version', t_cache_wrong_version)
check('cache-missing-file', t_cache_missing_file)
check('cache-corrupt-raises', t_cache_corrupt_raises)
check('compress-jpg-white-bg', t_compress_jpg_white_bg)
sys.exit(1 if fails else 0)
PY
)
rc=$?
printf '%s\n' "$out"
if [ "$rc" -ne 0 ]; then
	printf 'FAIL all ocr-input 契约未通过 (rc=%d)\n' "$rc"
	exit 1
fi
exit 0
