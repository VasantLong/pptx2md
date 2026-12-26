#!/usr/bin/env bash
# outline_pages.py 契约：连续页共享大标题启发式检测
#   - 相邻页相同标题合并为 run（含删页后的相邻页）；单页标题不输出
#   - 正文句子/列表/图片/围栏代码不算标题；围栏内示例标题不参与
#   - --json 输出结构化结果
# 用法: bash test/outline.test.sh [repo根]
set -u

HERE=$(cd "$(dirname "$0")" && pwd)
REPO=${1:-$(cd "$HERE/.." && pwd)}
OUTLINE="$REPO/tools/pptx2md/outline_pages.py"
MD_PAGES="$REPO/tools/pptx2md/md_pages.py"
PY=$(command -v python3)
[ -n "$PY" ] || { printf 'FAIL all 找不到 python3\n'; exit 1; }

fails=0
ok() { printf 'ok   %s\n' "$1"; }
bad() { printf 'FAIL %s\n     %s\n' "$1" "$2"; fails=$((fails + 1)); }

[ -f "$OUTLINE" ] || { printf 'FAIL all 缺少 %s（预期红）\n' "$OUTLINE"; exit 1; }

mkdir -p "$HOME/tmp/course-docs"
tmp=$(mktemp -d "$HOME/tmp/course-docs/outline-test.XXXXXX")
cleanup() { if command -v trash-put >/dev/null 2>&1; then trash-put "$tmp" 2>/dev/null || true; fi; }
trap cleanup EXIT

F="$tmp/fix"
mkdir -p "$F/tools/pptx2md" "$F/A07电子商务"
cp "$OUTLINE" "$F/tools/pptx2md/outline_pages.py"
cp "$MD_PAGES" "$F/tools/pptx2md/md_pages.py"
cat >"$F/A07电子商务/第一章.md" <<'EOF'
# 第一章

## page 24

VPN

正文

## page 25

VPN

正文二

## page 30

现代密码

正文

## page 31

现代密码

正文

## page 32

密码学

这是一页正文句子，不是标题。

## page 33

密码学

正文

## page 34

- 列表项不应算标题

## page 35

单一标题

正文
EOF
out=$("$PY" "$F/tools/pptx2md/outline_pages.py" "$F/A07电子商务" 2>&1)
rc=$?
[ "$rc" -eq 0 ] && ok outline-exit0 || bad outline-exit0 "rc=$rc out=$out"
case "$out" in
*"page 24-25: VPN"*) ok run-vpn ;;
*) bad run-vpn "未检出 page 24-25 VPN：$out" ;;
esac
case "$out" in
*"page 30-31: 现代密码"*) ok run-modern-crypto ;;
*) bad run-modern-crypto "未检出 page 30-31 现代密码：$out" ;;
esac
case "$out" in
*"page 32-33"*) ok run-breaks-on-body ;;
*) bad run-breaks-on-body "正文页未阻断共享标题 run：$out" ;;
esac
case "$out" in
*"单一标题"*) bad single-page-shown "单页标题不应输出：$out" ;;
*) ok single-page-shown ;;
esac
case "$out" in
*"列表项"*) bad bullet-not-title "列表行被当标题：$out" ;;
*) ok bullet-not-title ;;
esac
outj=$("$PY" "$F/tools/pptx2md/outline_pages.py" "$F/A07电子商务" --json 2>&1)
case "$outj" in
*'"title": "VPN"'*'"start": 24'*'"end": 25'*) ok json-output ;;
*) bad json-output "JSON 输出不符：$outj" ;;
esac

# --md 限定且须在 root 内；非相邻同标题不合并
outmd=$("$PY" "$F/tools/pptx2md/outline_pages.py" "$F/A07电子商务" --md "$F/A07电子商务/第一章.md" 2>&1)
rc=$?
[ "$rc" -eq 0 ] && ok md-scope-exit0 || bad md-scope-exit0 "rc=$rc out=$outmd"
printf '## page 1\n\nVPN\n\n## page 2\n\n正文\n\n## page 3\n\nVPN\n' >"$F/outside.md"
out=$("$PY" "$F/tools/pptx2md/outline_pages.py" "$F/A07电子商务" --md "$F/outside.md" 2>&1)
rc=$?
[ "$rc" -eq 2 ] && ok md-outside-exits2 || bad md-outside-exits2 "rc=$rc out=$out"

printf '\n'
if [ "$fails" -eq 0 ]; then printf '全部用例通过\n'; exit 0; fi
printf '%d 个用例失败\n' "$fails"
exit 1
