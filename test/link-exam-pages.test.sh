#!/usr/bin/env bash
# link_exam_pages.py 契约：把考点集.md 里的页码引用流程化成 wikilink
#   - 显式文件引用（第一章 p56 / 网络营销-5 p3 / 第五章-1 page 1—6）与短别名（、8 p86—99）
#   - 继承上下文：同段/后续行无文件名的 p57、page 4、表格行沿用最近文件
#   - 标题里的（网络营销-5）即使不带页码也要更新上下文
#   - 已存在的 [[...]]、行内代码、围栏代码块、p? 占位不动
#   - 目标页必须存在（范围检查起止页）；解析失败 fail closed exit 1 且 --apply 不写文件
#   - dry-run 不改文件；--apply 写回并幂等；--check 有未转换引用 exit 1
# 用法: bash test/link-exam-pages.test.sh [repo根]
set -u

HERE=$(cd "$(dirname "$0")" && pwd)
REPO=${1:-$(cd "$HERE/.." && pwd)}
SCRIPT="$REPO/tools/pptx2md/link_exam_pages.py"
LINKS="$REPO/tools/pptx2md/md_links.py"
PY=$(command -v python3)
[ -n "$PY" ] || { printf 'FAIL all 找不到 python3\n'; exit 1; }

fails=0
ok() { printf 'ok   %s\n' "$1"; }
bad() { printf 'FAIL %s\n     %s\n' "$1" "$2"; fails=$((fails + 1)); }

[ -f "$SCRIPT" ] || { printf 'FAIL all 缺少 %s（预期红）\n' "$SCRIPT"; exit 1; }
[ -f "$LINKS" ] || { printf 'FAIL all 缺少 md_links.py（预期红）\n'; exit 1; }

mkdir -p "$HOME/tmp/course-docs"
tmp=$(mktemp -d "$HOME/tmp/course-docs/link-exam-test.XXXXXX")
cleanup() {
	if command -v trash-put >/dev/null 2>&1; then trash-put "$tmp" 2>/dev/null || true; fi
}
trap cleanup EXIT

mkfix() {
	F="$tmp/fix$1"
	mkdir -p "$F/tools/pptx2md" "$F/A07电子商务"
	cp "$SCRIPT" "$F/tools/pptx2md/link_exam_pages.py"
	cp "$REPO/tools/pptx2md/md_pages.py" "$F/tools/pptx2md/md_pages.py"
	cp "$LINKS" "$F/tools/pptx2md/md_links.py"
	# 第一章 1,2,56,61,68,70
	{
		printf '# 第一章 电子商务安全\n\n'
		for p in 1 2 56 61 68 70; do printf '## page %s\n\n正文\n\n' "$p"; done
	} >"$F/A07电子商务/第一章 电子商务安全.md"
	# 网络营销-5 3,4,57；网络营销-7 41,46；网络营销-8 86,88,99；第五章-1 1,6
	printf '# 第二章 网络营销-5\n\n' >"$F/A07电子商务/第二章 网络营销-5.md"
	for p in 3 4 57; do printf '## page %s\n\n正文\n\n' "$p" >>"$F/A07电子商务/第二章 网络营销-5.md"; done
	printf '# 第二章 网络营销-7\n\n' >"$F/A07电子商务/第二章 网络营销-7.md"
	for p in 41 46; do printf '## page %s\n\n正文\n\n' "$p" >>"$F/A07电子商务/第二章 网络营销-7.md"; done
	printf '# 第二章 网络营销-8\n\n' >"$F/A07电子商务/第二章 网络营销-8.md"
	for p in 86 88 99; do printf '## page %s\n\n正文\n\n' "$p" >>"$F/A07电子商务/第二章 网络营销-8.md"; done
	printf '# 第五章 跨境电子商务-1\n\n## page 1\n\n正文\n\n## page 6\n\n正文\n' >"$F/A07电子商务/第五章 跨境电子商务-1.md"
	printf '# 第三章 新商业-微信&微博营销\n\n## page 1\n\n正文\n' >"$F/A07电子商务/第三章 新商业-微信&微博营销.md"
	cat >"$F/A07电子商务/考点集中复习与论述题.md" <<'EOF'
# 考点

### 1. 数字信封

- 定义（第一章 p56）。
- 构成（p56、p61）。
- 范围（第一章 p61—68）。
- 占位（p?）与已链 [[第一章 电子商务安全#page 56|第一章 p56]]，行内 `p56` 不动。

### 3.5 网络市场（网络营销-5）

- 无文件名（page 4）继承标题上下文。
- 切文件（网络营销-7 p41—46、8 p86—99；第三章）。

### 3.6 另一个（网络营销-5）

| 列 | 依据 |
| --- | --- |
| 行一 | 第一章 p68—70 |
| 行二 | p68 |

- **第五章-1**：跨境（page 1—6）。

```md
第一章 p56 围栏内不动
```
EOF
}

# 1 dry-run：只报告不改文件；上下文/范围/短别名/表格/已有链接都正确
mkfix 1
before=$(cat "$F/A07电子商务/考点集中复习与论述题.md")
out=$("$PY" "$F/tools/pptx2md/link_exam_pages.py" "$F/A07电子商务" 2>&1)
rc=$?
[ "$rc" -eq 0 ] && ok dry-run-exit0 || bad dry-run-exit0 "rc=$rc out=$out"
[ "$(cat "$F/A07电子商务/考点集中复习与论述题.md")" = "$before" ] && ok dry-run-keeps-file || bad dry-run-keeps-file "dry-run 改了文件：$out"
case "$out" in
*"将转换"*"处"*) ok dry-run-reports-count ;;
*) bad dry-run-reports-count "未报告转换数量：$out" ;;
esac

# 2 --check 有未转换引用 exit 1
out=$("$PY" "$F/tools/pptx2md/link_exam_pages.py" "$F/A07电子商务" --check 2>&1)
rc=$?
[ "$rc" -eq 1 ] && ok check-exits1 || bad check-exits1 "rc=$rc out=$out"

# 3 --apply：写回并检查全部形态；二次 --apply 幂等
out=$("$PY" "$F/tools/pptx2md/link_exam_pages.py" "$F/A07电子商务" --apply 2>&1)
rc=$?
[ "$rc" -eq 0 ] && ok apply-exit0 || bad apply-exit0 "rc=$rc out=$out"
G="$F/A07电子商务/考点集中复习与论述题.md"
expect() { grep -Fq "$2" "$G" && ok "$1" || bad "$1" "缺：$2"; }
expect explicit "（[[第一章 电子商务安全#page 56|第一章 p56]]）"
expect inherited "（[[第一章 电子商务安全#page 56|p56]]、[[第一章 电子商务安全#page 61|p61]]）"
expect range "[[第一章 电子商务安全#page 61|第一章 p61—68]]"
expect heading-context "（[[第二章 网络营销-5#page 4|page 4]]）"
expect short-alias "[[第二章 网络营销-7#page 41|网络营销-7 p41—46]]、[[第二章 网络营销-8#page 86|8 p86—99]]"
expect table-inherit "| 行二 | [[第一章 电子商务安全#page 68|p68]] |"
expect bullet-label "（[[第五章 跨境电子商务-1#page 1|page 1—6]]）"
expect placeholder "（p?）"
expect existing-link "[[第一章 电子商务安全#page 56|第一章 p56]]"
expect code-untouched '行内 `p56` 不动'
grep -Fq '第一章 p56 围栏内不动' "$G" && ok fence-untouched || bad fence-untouched "围栏内被改"
if grep -Fq '[[[[' "$G"; then bad no-double-bracket "出现嵌套 wikilink"; else ok no-double-bracket; fi

out=$("$PY" "$F/tools/pptx2md/link_exam_pages.py" "$F/A07电子商务" --apply 2>&1)
rc=$?
[ "$rc" -eq 0 ] && ok idempotent-exit0 || bad idempotent-exit0 "rc=$rc out=$out"
case "$out" in
*"无需转换"*) ok idempotent-noop ;;
*) bad idempotent-noop "二次 --apply 非幂等：$out" ;;
esac
out=$("$PY" "$F/tools/pptx2md/link_exam_pages.py" "$F/A07电子商务" --check 2>&1)
rc=$?
[ "$rc" -eq 0 ] && ok check-clean-exit0 || bad check-clean-exit0 "rc=$rc out=$out"

# 4 目标页不存在：fail closed exit 1，--apply 不写
mkfix 4
cat >"$F/A07电子商务/考点集中复习与论述题.md" <<'EOF'
# 考点

- 第一章 p99 不存在
EOF
before=$(cat "$F/A07电子商务/考点集中复习与论述题.md")
out=$("$PY" "$F/tools/pptx2md/link_exam_pages.py" "$F/A07电子商务" --apply 2>&1)
rc=$?
[ "$rc" -eq 1 ] && ok missing-page-exit1 || bad missing-page-exit1 "rc=$rc out=$out"
case "$out" in
*"p99"*) ok missing-page-reported ;;
*) bad missing-page-reported "缺 p99 报错：$out" ;;
esac
[ "$(cat "$F/A07电子商务/考点集中复习与论述题.md")" = "$before" ] && ok missing-page-no-write || bad missing-page-no-write "失败仍写文件：$out"

# 5 无上下文文件：fail closed
mkfix 5
printf '# 考点\n\n（p56）无文件上下文\n' >"$F/A07电子商务/考点集中复习与论述题.md"
out=$("$PY" "$F/tools/pptx2md/link_exam_pages.py" "$F/A07电子商务" 2>&1)
rc=$?
[ "$rc" -eq 1 ] && ok no-context-exit1 || bad no-context-exit1 "rc=$rc out=$out"

# 6 缺 guide 文件：fail closed exit 2
mkfix 6
trash-put "$F/A07电子商务/考点集中复习与论述题.md" 2>/dev/null || mv "$F/A07电子商务/考点集中复习与论述题.md" "$tmp/gone6.md"
out=$("$PY" "$F/tools/pptx2md/link_exam_pages.py" "$F/A07电子商务" 2>&1)
rc=$?
[ "$rc" -eq 2 ] && ok missing-guide-exit2 || bad missing-guide-exit2 "rc=$rc out=$out"

[ "$fails" -eq 0 ] && printf 'ALL OK\n'
exit "$fails"
