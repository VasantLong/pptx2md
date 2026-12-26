#!/usr/bin/env bash
# 页记法迁移契约：## 第 N 页 -> ## page N
#   - dry-run 只报告不改文件；--apply 写回且幂等
#   - 围栏代码块内的示例行不迁移
#   - verify_outputs 拒绝旧记法（OLD_PAGE_HEADING）并接受新记法
# 用法: bash test/page-notation.test.sh [repo根]
set -u

HERE=$(cd "$(dirname "$0")" && pwd)
REPO=${1:-$(cd "$HERE/.." && pwd)}
MIGRATE="$REPO/tools/pptx2md/migrate_page_notation.py"
VERIFY="$REPO/tools/pptx2md/verify_outputs.py"
LINKS="$REPO/tools/pptx2md/md_links.py"
MD_PAGES="$REPO/tools/pptx2md/md_pages.py"
PY=$(command -v python3)
[ -n "$PY" ] || { printf 'FAIL all 找不到 python3\n'; exit 1; }

fails=0
ok() { printf 'ok   %s\n' "$1"; }
bad() { printf 'FAIL %s\n     %s\n' "$1" "$2"; fails=$((fails + 1)); }

[ -f "$MIGRATE" ] || { printf 'FAIL all 缺少 %s（预期红）\n' "$MIGRATE"; exit 1; }

mkdir -p "$HOME/tmp/course-docs"
tmp=$(mktemp -d "$HOME/tmp/course-docs/page-notation-test.XXXXXX")
cleanup() {
	if command -v trash-put >/dev/null 2>&1; then trash-put "$tmp" 2>/dev/null || true; fi
}
trap cleanup EXIT

mkfix() {
	F="$tmp/fix$1"
	mkdir -p "$F/tools/pptx2md" "$F/A07电子商务/images/demo"
	cp "$MIGRATE" "$F/tools/pptx2md/migrate_page_notation.py"
	cp "$VERIFY" "$F/tools/pptx2md/verify_outputs.py"
	cp "$LINKS" "$F/tools/pptx2md/md_links.py"
	cp "$MD_PAGES" "$F/tools/pptx2md/md_pages.py"
	printf 'x' >"$F/A07电子商务/images/demo/s1.jpg"
}

mkfix 1
cat >"$F/A07电子商务/第一章.md" <<'EOF'
# 第一章

## 第 1 页

正文 ![s1](images/demo/s1.jpg)

## 第 2 页

```
## 第 99 页
## page 98
```

## 第 3 页

正文二
EOF
out=$("$PY" "$F/tools/pptx2md/migrate_page_notation.py" "$F/A07电子商务" 2>&1)
rc=$?
[ "$rc" -eq 0 ] && ok dry-run-exit0 || bad dry-run-exit0 "rc=$rc out=$out"
grep -q '^## 第 1 页' "$F/A07电子商务/第一章.md" && ok dry-run-keeps-file || bad dry-run-keeps-file "dry-run 改动了文件：$out"
case "$out" in
*"3 处"*) ok dry-run-reports-count ;;
*) bad dry-run-reports-count "dry-run 未报告 3 处：$out" ;;
esac

out=$("$PY" "$F/tools/pptx2md/migrate_page_notation.py" "$F/A07电子商务" --apply 2>&1)
rc=$?
[ "$rc" -eq 0 ] && ok apply-exit0 || bad apply-exit0 "rc=$rc out=$out"
grep -q '^## page 1$' "$F/A07电子商务/第一章.md" && ok apply-converts-1 || bad apply-converts-1 "缺 ## page 1：$out"
grep -q '^## page 3$' "$F/A07电子商务/第一章.md" && ok apply-converts-3 || bad apply-converts-3 "缺 ## page 3：$out"
grep -q '^## 第 99 页$' "$F/A07电子商务/第一章.md" && ok fence-untouched || bad fence-untouched "围栏内示例被改了：$out"
if grep -qE '^## 第 (1|2|3) 页' "$F/A07电子商务/第一章.md"; then bad apply-no-old-heading "仍有旧记法：$out"; else ok apply-no-old-heading; fi
out=$("$PY" "$F/tools/pptx2md/migrate_page_notation.py" "$F/A07电子商务" --apply 2>&1)
rc=$?
[ "$rc" -eq 0 ] && ok idempotent-exit0 || bad idempotent-exit0 "rc=$rc out=$out"
case "$out" in
*"无需迁移"*) ok idempotent-noop ;;
*) bad idempotent-noop "二次 --apply 非幂等：$out" ;;
esac
outv=$("$PY" "$F/tools/pptx2md/verify_outputs.py" "$F/A07电子商务" 2>&1)
rc=$?
[ "$rc" -eq 0 ] && ok verify-fence-old-ignored || bad verify-fence-old-ignored "围栏内旧记法/标题不应触发失败：$outv"
case "$outv" in
*"pages=3"*) ok verify-fence-page-ignored ;;
*) bad verify-fence-page-ignored "围栏内 ## page 应不计入 pages=3：$outv" ;;
esac

# 3 CRLF 换行保留
mkfix 3
printf '# x\r\n\r\n## 第 1 页\r\n\r\n正文\r\n' >"$F/A07电子商务/crlf.md"
out=$("$PY" "$F/tools/pptx2md/migrate_page_notation.py" "$F/A07电子商务" --apply 2>&1)
res=$("$PY" - "$F/A07电子商务/crlf.md" <<'PYEOF'
import sys
from pathlib import Path
data = Path(sys.argv[1]).read_bytes()
assert b'## page 1\r\n' in data, data
assert b'\n' not in data.replace(b'\r\n', b''), data
print('ok')
PYEOF
)
[ "$res" = "ok" ] && ok crlf-preserved || bad crlf-preserved "CRLF 未保留：$out / $res"

# 4 缺目录 fail closed exit 2
out=$("$PY" "$F/tools/pptx2md/migrate_page_notation.py" "$F/does-not-exist" 2>&1)
rc=$?
[ "$rc" -eq 2 ] && ok missing-root-exits2 || bad missing-root-exits2 "rc=$rc out=$out"

mkfix 2
printf '# x\n\n## 第 1 页\n\n正文\n' >"$F/A07电子商务/旧记法.md"
outv=$("$PY" "$F/tools/pptx2md/verify_outputs.py" "$F/A07电子商务" 2>&1)
rc=$?
[ "$rc" -eq 1 ] && ok verify-rejects-old || bad verify-rejects-old "rc=$rc out=$outv"
case "$outv" in
*OLD_PAGE_HEADING*) ok verify-reports-old ;;
*) bad verify-reports-old "verify 未报 OLD_PAGE_HEADING：$outv" ;;
esac
printf '# x\n\n## page 1\n\n正文\n' >"$F/A07电子商务/旧记法.md"
outv=$("$PY" "$F/tools/pptx2md/verify_outputs.py" "$F/A07电子商务" 2>&1)
rc=$?
[ "$rc" -eq 0 ] && ok verify-accepts-new || bad verify-accepts-new "rc=$rc out=$outv"

printf '\n'
if [ "$fails" -eq 0 ]; then printf '全部用例通过\n'; exit 0; fi
printf '%d 个用例失败\n' "$fails"
exit 1
