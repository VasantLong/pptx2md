#!/usr/bin/env bash
# course-docs 产物闸门契约：scripts/check.sh + verify_outputs.py 外链检测 + md_sanitize
#   - 干净 fixture → check.sh exit 0
#   - 外部 URL 图片（VL 幻觉）→ verify_outputs 报 external=1 且 check.sh exit 1
#   - 缺图 → verify_outputs 报 MISSING 且 check.sh exit 1
#   - staged 含 .pptx / .pi/ → check.sh exit 1
#   - 孤儿图片（无 md 引用的 images/ 附件）→ check.sh exit 1
#   - 考点集未转 wikilink 的页码引用 → check.sh exit 1，--apply 后 exit 0
#   - md_sanitize.strip_external_images 摘掉外链图片行与占位示意图注记，保留本地图片
# 用法: bash test/check.test.sh [repo根]
set -u

HERE=$(cd "$(dirname "$0")" && pwd)
REPO=${1:-$(cd "$HERE/.." && pwd)}
CHECK="$REPO/scripts/check.sh"
VERIFY="$REPO/tools/pptx2md/verify_outputs.py"
SANITIZE="$REPO/tools/pptx2md/md_sanitize.py"
PRUNE="$REPO/tools/pptx2md/prune_images.py"
LINKS="$REPO/tools/pptx2md/md_links.py"
MD_PAGES="$REPO/tools/pptx2md/md_pages.py"
LINK_EXAM="$REPO/tools/pptx2md/link_exam_pages.py"
PY=$(command -v python3)
[ -n "$PY" ] || { printf 'FAIL all 找不到 python3\n'; exit 1; }

fails=0
ok() { printf 'ok   %s\n' "$1"; }
bad() { printf 'FAIL %s\n     %s\n' "$1" "$2"; fails=$((fails + 1)); }

[ -f "$CHECK" ] || { printf 'FAIL all 缺少 %s（预期红）\n' "$CHECK"; exit 1; }
[ -f "$SANITIZE" ] || { printf 'FAIL all 缺少 %s（预期红）\n' "$SANITIZE"; exit 1; }
[ -f "$LINKS" ] || { printf 'FAIL all 缺少 md_links.py（预期红）\n'; exit 1; }
[ -f "$MD_PAGES" ] || { printf 'FAIL all 缺少 md_pages.py（预期红）\n'; exit 1; }
[ -f "$LINK_EXAM" ] || { printf 'FAIL all 缺少 link_exam_pages.py（预期红）\n'; exit 1; }

mkdir -p "$HOME/tmp/course-docs"
tmp=$(mktemp -d "$HOME/tmp/course-docs/check-test.XXXXXX")
cleanup() {
	# 不自行 rm -rf：优先走回收站，没有 trash-cli 就留在 ~/tmp/course-docs 等清理
	if command -v trash-put >/dev/null 2>&1; then trash-put "$tmp" 2>/dev/null || true; fi
}
trap cleanup EXIT

# 造一个最小 fixture 仓库（带 tools/pptx2md/verify_outputs.py 与 scripts/check.sh）
mkfixture() {
	F="$tmp/fix$1"
	mkdir -p "$F/tools/pptx2md" "$F/scripts" "$F/A07电子商务/images/demo"
	cp "$VERIFY" "$F/tools/pptx2md/verify_outputs.py"
	cp "$LINKS" "$F/tools/pptx2md/md_links.py"
	cp "$MD_PAGES" "$F/tools/pptx2md/md_pages.py"
	cp "$LINK_EXAM" "$F/tools/pptx2md/link_exam_pages.py"
	cp "$CHECK" "$F/scripts/check.sh"
	git -C "$F" init -q
	git -C "$F" config user.email test@example.com
	git -C "$F" config user.name test
	printf 'x' >"$F/A07电子商务/images/demo/s1.jpg"
}

# 1 干净 fixture → exit 0
mkfixture 1
printf '# 第一章\n\n## page 1\n\n![s1](images/demo/s1.jpg)\n\n正文\n' >"$F/A07电子商务/第一章.md"
out=$(bash "$F/scripts/check.sh" "$F" 2>&1)
rc=$?
[ "$rc" -eq 0 ] && ok clean-passes || bad clean-passes "rc=$rc out=$out"

# 2 外部 URL 图片 → verify_outputs 报 external= 且 check.sh exit 1
mkfixture 2
printf '# 第二章\n\n## page 1\n\n![s1](https://example.com/image-url)\n\n正文\n' >"$F/A07电子商务/第二章.md"
outv=$("$PY" "$F/tools/pptx2md/verify_outputs.py" "$F/A07电子商务" 2>&1)
case "$outv" in
*external=1*) ok verify-reports-external ;; *)
	bad verify-reports-external "verify 输出缺 external=1：$outv"
	;;
esac
out=$(bash "$F/scripts/check.sh" "$F" 2>&1)
rc=$?
[ "$rc" -eq 1 ] && ok external-blocked || bad external-blocked "rc=$rc out=$out"

# 3 example.com 纯文本提及（非图片行）也拦
mkfixture 3
printf '# 第三章\n\n## page 1\n\n图见 example.com/image-url 说明\n' >"$F/A07电子商务/第三章.md"
out=$(bash "$F/scripts/check.sh" "$F" 2>&1)
rc=$?
[ "$rc" -eq 1 ] && ok example-com-blocked || bad example-com-blocked "rc=$rc out=$out"

# 4 缺图 → check.sh exit 1
mkfixture 4
printf '# 第四章\n\n## page 1\n\n![s9](images/demo/nope.jpg)\n' >"$F/A07电子商务/第四章.md"
out=$(bash "$F/scripts/check.sh" "$F" 2>&1)
rc=$?
[ "$rc" -eq 1 ] && ok missing-blocked || bad missing-blocked "rc=$rc out=$out"

# 5 staged .pptx → check.sh exit 1
mkfixture 5
printf 'clean\n' >"$F/README.md"
printf 'fake pptx\n' >"$F/第一章.pptx"
git -C "$F" add -f 第一章.pptx README.md
out=$(bash "$F/scripts/check.sh" "$F" 2>&1)
rc=$?
[ "$rc" -eq 1 ] && ok staged-pptx-blocked || bad staged-pptx-blocked "rc=$rc out=$out"

# 6 staged .pi/ → check.sh exit 1
mkfixture 6
mkdir -p "$F/.pi"
printf '{}\n' >"$F/.pi/state.json"
git -C "$F" add -f .pi/state.json
out=$(bash "$F/scripts/check.sh" "$F" 2>&1)
rc=$?
[ "$rc" -eq 1 ] && ok staged-pi-blocked || bad staged-pi-blocked "rc=$rc out=$out"

# 7 孤儿图片 → check.sh exit 1（fixture 带 prune_images.py 时才启用该步）
mkfixture 7
cp "$PRUNE" "$F/tools/pptx2md/prune_images.py"
printf '# 第七章\n\n## page 1\n\n![s1](images/demo/s1.jpg)\n' >"$F/A07电子商务/第七章.md"
printf 'x' >"$F/A07电子商务/images/demo/orphan.jpg"
out=$(bash "$F/scripts/check.sh" "$F" 2>&1)
rc=$?
[ "$rc" -eq 1 ] && ok orphan-blocked || bad orphan-blocked "rc=$rc out=$out"

# 7b 考点集页码引用未转 wikilink → check.sh exit 1；--apply 后 exit 0
mkfixture 7b
printf '# 第一章 电子商务安全\n\n## page 1\n\n正文\n' >"$F/A07电子商务/第一章 电子商务安全.md"
printf '# 考点\n\n- 已有 [[第一章 电子商务安全]]，还有未转（第一章 p1）\n' >"$F/A07电子商务/考点集中复习与论述题.md"
out=$(bash "$F/scripts/check.sh" "$F" 2>&1)
rc=$?
[ "$rc" -eq 1 ] && ok link-exam-blocked || bad link-exam-blocked "rc=$rc out=$out"
"$PY" "$F/tools/pptx2md/link_exam_pages.py" "$F/A07电子商务" --apply >/dev/null 2>&1
out=$(bash "$F/scripts/check.sh" "$F" 2>&1)
rc=$?
[ "$rc" -eq 0 ] && ok link-exam-fixed-passes || bad link-exam-fixed-passes "rc=$rc out=$out"

# 8 md_sanitize：摘外链图片行与占位示意图注记，保留本地图片与正文
res=$("$PY" - <<EOF
import sys
sys.path.insert(0, "$REPO/tools/pptx2md")
from md_sanitize import strip_external_images
text = """正文一段
![s1](images/demo/s1.jpg)
![图[重要]](images/demo/s1.jpg)
![幻觉](https://example.com/image-url)
![引用外链][ext]
<img src="https://example.com/x.jpg">
（注：图为王老吉个性化罐装示意图）
正文二段

[ext]: https://example.com/y.jpg
"""
out = strip_external_images(text)
assert out.count('images/demo/s1.jpg') == 2, out
assert 'https://example.com' not in out, out
assert '<img' not in out, out
assert '示意图' not in out, out
assert '正文一段' in out and '正文二段' in out, out
# 列表项/混合行里的外链图片也要摘掉（VL 幻觉常出现在 - 列表项中）
mixed = """- ![TikTok图标](https://example.com/tiktok.png)
  - ![Bilibili图标](https://example.com/bilibili.png)
正文 ![插图](https://example.com/a.png) 后续说明
  - 本地图标 ![本地](images/demo/s1.jpg)
"""
out2 = strip_external_images(mixed)
assert 'https://example.com' not in out2, out2
assert 'TikTok图标' not in out2 and 'Bilibili图标' not in out2, out2
assert '正文' in out2 and '后续说明' in out2, out2
assert 'images/demo/s1.jpg' in out2, out2
assert '本地图标' in out2, out2
# VL 转写文本里的任何图片引用（含幻觉相对链接）都要摘掉
from md_sanitize import strip_all_images
vl = """中国海关
![中国海关](图片)
- ![图标](https://example.com/x.png)
正文要点"""
out3 = strip_all_images(vl)
assert '](' not in out3 and '<img' not in out3, out3
assert '中国海关' in out3 and '正文要点' in out3, out3
# 残渣行：有序序号 / 空标题 / 空表格行整行丢弃；但 --- 与 * * * 不算残渣
resid = """1. ![图标](https://example.com/a.png)
#### ![图标](https://example.com/b.png)
| ![图标](https://example.com/c.png) |
---
* * *
"""
out4 = strip_external_images(resid)
assert 'example.com' not in out4, out4
assert '1.' not in out4 and '####' not in out4 and '|  |' not in out4, out4
assert '---' in out4 and '* * *' in out4, out4
# 混合行摘除后折叠多余空格、保留行首缩进
out5 = strip_external_images('  - 前文 ![x](https://example.com/d.png) 后文\n')
assert out5 == '  - 前文 后文\n', repr(out5)
print('ok')
EOF
)
[ "$res" = "ok" ] && ok sanitize-strip || bad sanitize-strip "$res"

# 9 链接变体：嵌套/转义 alt、title、引用式、HTML img → 正常识别，check 全绿
mkfixture 9
cp "$PRUNE" "$F/tools/pptx2md/prune_images.py"
printf 'x' >"$F/A07电子商务/images/demo/a b.jpg"
cat >"$F/A07电子商务/第九章.md" <<'EOF'
# 第九章

## page 1

![图1 [重要]](images/demo/s1.jpg)

![带标题](images/demo/s1.jpg "标题")

![引用式][r1]

![折叠式][]

![快捷式]

<img src="images/demo/s1.jpg" alt="html">

<img src="images/demo/a b.jpg" alt="space">

[r1]: images/demo/s1.jpg "定义标题"
[折叠式]: images/demo/s1.jpg
[快捷式]: images/demo/s1.jpg
EOF
out=$(bash "$F/scripts/check.sh" "$F" 2>&1)
rc=$?
[ "$rc" -eq 0 ] && ok link-variants-pass || bad link-variants-pass "rc=$rc out=$out"

# 10 链接变体缺图：嵌套 alt / 引用式 / HTML img → verify 报 MISSING，check exit 1
for variant in nested ref html shortcut; do
	mkfixture "10$variant"
	case "$variant" in
	nested) printf '# x\n\n## page 1\n\n![图[重要]](images/demo/nope.jpg)\n' ;;
	ref) printf '# x\n\n## page 1\n\n![引用][r]\n\n[r]: images/demo/nope.jpg\n' ;;
	html) printf '# x\n\n## page 1\n\n<img src="images/demo/nope.jpg">\n' ;;
	shortcut) printf '# x\n\n## page 1\n\n![快捷]\n\n[快捷]: images/demo/nope.jpg\n' ;;
	esac >"$F/A07电子商务/第十章.md"
	outv=$("$PY" "$F/tools/pptx2md/verify_outputs.py" "$F/A07电子商务" 2>&1)
	case "$outv" in
	*MISSING*) ok "missing-variant-$variant" ;;
	*) bad "missing-variant-$variant" "verify 未报 MISSING：$outv" ;;
	esac
done

# 11 外链变体：HTML img / 引用式外链 → verify external=1，check exit 1
mkfixture 11
printf '# x\n\n## page 1\n\n<img src="https://example.com/x.jpg">\n' >"$F/A07电子商务/第十一章.md"
outv=$("$PY" "$F/tools/pptx2md/verify_outputs.py" "$F/A07电子商务" 2>&1)
case "$outv" in
*external=1*) ok verify-external-html ;;
*) bad verify-external-html "缺 external=1：$outv" ;;
esac
mkfixture 11b
printf '# x\n\n## page 1\n\n![外链][r]\n\n[r]: https://example.com/x.jpg\n' >"$F/A07电子商务/第十一章.md"
out=$(bash "$F/scripts/check.sh" "$F" 2>&1)
rc=$?
[ "$rc" -eq 1 ] && ok external-ref-blocked || bad external-ref-blocked "rc=$rc out=$out"

# 12 空页统计：仅图片（内联/HTML）页算空页，有文字的非空
mkfixture 12
printf '# x\n\n## page 1\n\n![s1](images/demo/s1.jpg)\n\n## page 2\n\n正文\n\n## page 3\n\n<img src="images/demo/s1.jpg">\n' >"$F/A07电子商务/第十二章.md"
outv=$("$PY" "$F/tools/pptx2md/verify_outputs.py" "$F/A07电子商务" 2>&1)
case "$outv" in
*empty_pages=2*) ok verify-empty-pages ;;
*) bad verify-empty-pages "期望 empty_pages=2：$outv" ;;
esac

# 12b data: 图片计 external（与其他脚本共用判定）
mkfixture 12b
printf '# x\n\n## page 1\n\n![data](data:image/png;base64,AAAA)\n' >"$F/A07电子商务/第十二章.md"
outv=$("$PY" "$F/tools/pptx2md/verify_outputs.py" "$F/A07电子商务" 2>&1)
case "$outv" in
*external=1*) ok verify-external-data ;;
*) bad verify-external-data "data: 未计 external：$outv" ;;
esac

# 13 旧页记法 ## 第 N 页 → verify 报 OLD_PAGE_HEADING 且 check exit 1
mkfixture 13
printf '# x\n\n## 第 1 页\n\n正文\n' >"$F/A07电子商务/第十三章.md"
outv=$("$PY" "$F/tools/pptx2md/verify_outputs.py" "$F/A07电子商务" 2>&1)
case "$outv" in
*OLD_PAGE_HEADING*) ok verify-old-page-blocked ;;
*) bad verify-old-page-blocked "verify 未报 OLD_PAGE_HEADING：$outv" ;;
esac
out=$(bash "$F/scripts/check.sh" "$F" 2>&1)
rc=$?
[ "$rc" -eq 1 ] && ok old-page-check-blocked || bad old-page-check-blocked "rc=$rc out=$out"

printf '\n'
if [ "$fails" -eq 0 ]; then printf '全部用例通过\n'; exit 0; fi
printf '%d 个用例失败\n' "$fails"
exit 1
