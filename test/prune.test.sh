#!/usr/bin/env bash
# prune_images.py 契约：清理未被 md 引用的孤儿图片
#   - dry-run 只报告不删文件；按目录分组 + 页号提示；百分号编码路径正确解码
#   - --apply 只删孤儿（含空目录回收），被引用的（重复引用/跨 md 引用/编码路径）保留
#   - 回收优先走 trash-put；不可用时回退 ~/tmp/quarantine/
#   - --md 只限定该课件目录；路径不在 A07 内或图片目录不存在 → fail closed exit 2
#   - --check 全 A07 门禁：有孤儿 exit 1，不接受 --md；与 --apply 互斥
#   - 临时目录建在 ~/tmp/course-docs/，不自行 rm -rf（优先 trash-put 清理，否则留给 ~/tmp 清理）
# 用法: bash test/prune.test.sh [repo根]
set -u

HERE=$(cd "$(dirname "$0")" && pwd)
REPO=${1:-$(cd "$HERE/.." && pwd)}
PRUNE="$REPO/tools/pptx2md/prune_images.py"
LINKS="$REPO/tools/pptx2md/md_links.py"
PY=$(command -v python3)
[ -n "$PY" ] || { printf 'FAIL all 找不到 python3\n'; exit 1; }

fails=0
ok() { printf 'ok   %s\n' "$1"; }
bad() { printf 'FAIL %s\n     %s\n' "$1" "$2"; fails=$((fails + 1)); }

[ -f "$PRUNE" ] || { printf 'FAIL all 缺少 %s（预期红）\n' "$PRUNE"; exit 1; }
[ -f "$LINKS" ] || { printf 'FAIL all 缺少 md_links.py（预期红）\n'; exit 1; }

mkdir -p "$HOME/tmp/course-docs"
tmp=$(mktemp -d "$HOME/tmp/course-docs/prune-test.XXXXXX")
cleanup() {
	if command -v trash-put >/dev/null 2>&1; then trash-put "$tmp" 2>/dev/null || true; fi
}
trap cleanup EXIT

# 真实课件目录带空格，md 里是百分号编码路径
ENC_DIR='images/%E7%AC%AC%E4%BA%8C%E7%AB%A0%20%E8%90%A5%E9%94%80'   # -> images/第二章 营销

# 夹具：
#   images/第二章 营销/s001_1.jpg  被 md 重复引用（编码路径）
#   images/第二章 营销/s002_1.jpg  孤儿（page 2）
#   images/第二章 营销/s004_1.jpg  被 复习说明.md 引用（编码路径）
#   images/第二章 营销-2/s009_1.jpg 孤儿（page 9）
#   images/空课件/s003_1.jpg       孤儿（页 3），其目录删空后应被回收
mkfix() {
	F="$tmp/fix$1"
	mkdir -p "$F/tools/pptx2md" \
		"$F/A07电子商务/images/第二章 营销" \
		"$F/A07电子商务/images/第二章 营销-2" \
		"$F/A07电子商务/images/空课件" \
		"$F/A07电子商务/images/别处空目录"
	cp "$PRUNE" "$F/tools/pptx2md/prune_images.py"
	cp "$LINKS" "$F/tools/pptx2md/md_links.py"
	cp "$REPO/tools/pptx2md/md_pages.py" "$F/tools/pptx2md/md_pages.py"
	printf 'x' >"$F/A07电子商务/images/第二章 营销/s001_1.jpg"
	printf 'x' >"$F/A07电子商务/images/第二章 营销/s002_1.jpg"
	printf 'x' >"$F/A07电子商务/images/第二章 营销/s004_1.jpg"
	printf 'x' >"$F/A07电子商务/images/第二章 营销-2/s009_1.jpg"
	printf 'x' >"$F/A07电子商务/images/空课件/s003_1.jpg"
	printf '# 第二章 营销\n\n## page 1\n\n![s001_1](%s/s001_1.jpg)\n\n![s001_1](%s/s001_1.jpg)\n' \
		"$ENC_DIR" "$ENC_DIR" >"$F/A07电子商务/第二章 营销.md"
	printf '# 第二章 营销-2\n\n## page 9\n\n文字页\n' >"$F/A07电子商务/第二章 营销-2.md"
	printf '# 文字课件\n\n## page 1\n\n无图片\n' >"$F/A07电子商务/文字课件.md"
	printf '# 复习说明\n\n图：![s004_1](%s/s004_1.jpg)\n' "$ENC_DIR" >"$F/A07电子商务/复习说明.md"
	printf 'outside\n' >"$F/outside.md"
}

mk_trash_stub() {
	mkdir -p "$tmp/bin" "$2"
	cat >"$tmp/bin/trash-put" <<'EOF'
#!/usr/bin/env bash
printf '%s\n' "$@" >>"$TRASH_LOG"
for p in "$@"; do mv "$p" "$TRASHBIN/"; done
EOF
	chmod +x "$tmp/bin/trash-put"
}

# 1 dry-run：报告孤儿但不删文件；按目录分组、带页号；编码路径正确解码
mkfix 1
out=$(HOME="$tmp/home1" "$PY" "$F/tools/pptx2md/prune_images.py" "$F/A07电子商务" 2>&1)
rc=$?
[ "$rc" -eq 0 ] && ok dry-run-exit0 || bad dry-run-exit0 "rc=$rc out=$out"
[ -f "$F/A07电子商务/images/第二章 营销/s002_1.jpg" ] && ok dry-run-keeps-file || bad dry-run-keeps-file "孤儿被删了：$out"
case "$out" in
*"images/第二章 营销/  1 个"*) ok dry-run-groups-by-dir ;; *)
	bad dry-run-groups-by-dir "缺按目录分组（期望 images/第二章 营销/  1 个）：$out"
	;;
esac
case "$out" in
*"s002_1.jpg"*"page 2"*) ok dry-run-page-hint ;; *)
	bad dry-run-page-hint "缺页号提示（期望page 2）：$out"
	;;
esac
case "$out" in
*"page 9"*) ok dry-run-second-dir-orphan ;; *)
	bad dry-run-second-dir-orphan "未报 第二章 营销-2 的孤儿：$out"
	;;
esac
case "$out" in
*"s001_1.jpg"*|*"s004_1.jpg"*) bad dry-run-keeps-referenced "被引用图被报孤儿：$out" ;;
*) ok dry-run-keeps-referenced ;;
esac

# 2 --check 有孤儿 exit 1
out=$("$PY" "$F/tools/pptx2md/prune_images.py" "$F/A07电子商务" --check 2>&1)
rc=$?
[ "$rc" -eq 1 ] && ok check-exits1 || bad check-exits1 "rc=$rc out=$out"

# 3 --apply（stub trash-put）：只删孤儿；被引用保留；空目录也回收；清理后 --check 0
mkfix 3
mk_trash_stub 3 "$tmp/trashbin3"
out=$(PATH="$tmp/bin:$PATH" TRASH_LOG="$tmp/trash3.log" TRASHBIN="$tmp/trashbin3" HOME="$tmp/home3" \
	"$PY" "$F/tools/pptx2md/prune_images.py" "$F/A07电子商务" --apply 2>&1)
rc=$?
[ "$rc" -eq 0 ] && ok apply-exit0 || bad apply-exit0 "rc=$rc out=$out"
[ ! -f "$F/A07电子商务/images/第二章 营销/s002_1.jpg" ] && ok apply-deletes-orphan || bad apply-deletes-orphan "s002 还在：$out"
[ ! -f "$F/A07电子商务/images/第二章 营销-2/s009_1.jpg" ] && ok apply-deletes-orphan2 || bad apply-deletes-orphan2 "s009 还在：$out"
[ ! -d "$F/A07电子商务/images/空课件" ] && ok apply-recycles-empty-dir || bad apply-recycles-empty-dir "空课件 目录还在：$out"
for keep in "第二章 营销/s001_1.jpg" "第二章 营销/s004_1.jpg"; do
	[ -f "$F/A07电子商务/images/$keep" ] && ok "keep-$(basename "$keep")" || bad "keep-$(basename "$keep")" "$keep 被误删：$out"
done
grep -q 's002_1.jpg' "$tmp/trash3.log" && ok apply-uses-trash-put || bad apply-uses-trash-put "trash-put 未收到 s002：$(cat "$tmp/trash3.log" 2>/dev/null)"
[ ! -d "$F/A07电子商务/images/别处空目录" ] && ok apply-recycles-pre-existing-empty-dir || bad apply-recycles-pre-existing-empty-dir "别处空目录 还在：$out"
case "$out" in
*"空目录"*) ok apply-reports-empty-dir-line ;; *)
	bad apply-reports-empty-dir-line "未单独汇报空目录回收：$out"
	;;
esac
out=$("$PY" "$F/tools/pptx2md/prune_images.py" "$F/A07电子商务" --check 2>&1)
rc=$?
[ "$rc" -eq 0 ] && ok check-clean-after-apply || bad check-clean-after-apply "rc=$rc out=$out"

# 4 无 trash-put：孤儿移入 ~/tmp/quarantine/，图片目录清空后回收
mkfix 4
mkdir -p "$tmp/emptybin"
out=$(PATH="$tmp/emptybin" HOME="$tmp/home4" \
	"$PY" "$F/tools/pptx2md/prune_images.py" "$F/A07电子商务" --apply 2>&1)
rc=$?
[ "$rc" -eq 0 ] && ok quarantine-exit0 || bad quarantine-exit0 "rc=$rc out=$out"
[ ! -f "$F/A07电子商务/images/第二章 营销/s002_1.jpg" ] && ok quarantine-removes-orphan || bad quarantine-removes-orphan "s002 还在：$out"
if find "$tmp/home4/tmp/quarantine" -name 's002_1.jpg' 2>/dev/null | grep -q .; then
	ok quarantine-keeps-file
else
	bad quarantine-keeps-file "quarantine 里没有 s002：$out"
fi
[ ! -d "$F/A07电子商务/images/空课件" ] && ok quarantine-recycles-empty-dir || bad quarantine-recycles-empty-dir "空课件 目录还在：$out"
if find "$tmp/home4/tmp/quarantine" -type d -name '空课件' 2>/dev/null | grep -q .; then
	ok quarantine-keeps-empty-dir
else
	bad quarantine-keeps-empty-dir "quarantine 里没有 空课件 目录：$out"
fi
out=$("$PY" "$F/tools/pptx2md/prune_images.py" "$F/A07电子商务" --check 2>&1)
rc=$?
[ "$rc" -eq 0 ] && ok quarantine-check-clean || bad quarantine-check-clean "rc=$rc out=$out"

# 4b 回收失败要暴露：HOME 不可写导致 quarantine 建目录失败 → exit 1 且文件保留
mkfix 4b
mkdir -p "$tmp/emptybin"
out=$(PATH="$tmp/emptybin" HOME=/proc/nonexistent-home \
	"$PY" "$F/tools/pptx2md/prune_images.py" "$F/A07电子商务" --apply 2>&1)
rc=$?
[ "$rc" -eq 1 ] && ok apply-failure-exits1 || bad apply-failure-exits1 "rc=$rc out=$out"
[ -f "$F/A07电子商务/images/第二章 营销/s002_1.jpg" ] && ok apply-failure-keeps-orphan || bad apply-failure-keeps-orphan "失败后孤儿不见了：$out"

# 5 --md 限定范围：只看 第二章 营销 时不碰其他课件的孤儿
mkfix 5
mk_trash_stub 5 "$tmp/trashbin5"
out=$(PATH="$tmp/bin:$PATH" TRASH_LOG="$tmp/trash5.log" TRASHBIN="$tmp/trashbin5" HOME="$tmp/home5" \
	"$PY" "$F/tools/pptx2md/prune_images.py" "$F/A07电子商务" --md "$F/A07电子商务/第二章 营销.md" --apply 2>&1)
rc=$?
[ "$rc" -eq 0 ] && ok md-scope-exit0 || bad md-scope-exit0 "rc=$rc out=$out"
[ ! -f "$F/A07电子商务/images/第二章 营销/s002_1.jpg" ] && ok md-scope-deletes-target || bad md-scope-deletes-target "s002 还在：$out"
[ -f "$F/A07电子商务/images/第二章 营销-2/s009_1.jpg" ] && ok md-scope-keeps-other || bad md-scope-keeps-other "第二章 营销-2 被误删：$out"
[ -f "$F/A07电子商务/images/空课件/s003_1.jpg" ] && ok md-scope-keeps-empty-dir-peer || bad md-scope-keeps-empty-dir-peer "空课件 被误删：$out"
[ -d "$F/A07电子商务/images/别处空目录" ] && ok md-scope-keeps-out-of-scope-empty-dir || bad md-scope-keeps-out-of-scope-empty-dir "别处空目录 被越界回收：$out"

# 6 --md fail closed：不存在的 md / 仓外 md / 无对应图片目录的 md → exit 2
mkfix 6
out=$("$PY" "$F/tools/pptx2md/prune_images.py" "$F/A07电子商务" --md "$F/A07电子商务/nope.md" 2>&1)
rc=$?
[ "$rc" -eq 2 ] && ok md-missing-exits2 || bad md-missing-exits2 "rc=$rc out=$out"
out=$("$PY" "$F/tools/pptx2md/prune_images.py" "$F/A07电子商务" --md "$F/outside.md" 2>&1)
rc=$?
[ "$rc" -eq 2 ] && ok md-outside-root-exits2 || bad md-outside-root-exits2 "rc=$rc out=$out"
out=$("$PY" "$F/tools/pptx2md/prune_images.py" "$F/A07电子商务" --md "$F/A07电子商务/文字课件.md" 2>&1)
rc=$?
[ "$rc" -eq 2 ] && ok md-no-image-dir-exits2 || bad md-no-image-dir-exits2 "rc=$rc out=$out"

# 7 参数互斥：--check 不接受 --md；--apply 与 --check 互斥 → exit 2
mkfix 7
out=$("$PY" "$F/tools/pptx2md/prune_images.py" "$F/A07电子商务" --check --md "$F/A07电子商务/第二章 营销.md" 2>&1)
rc=$?
[ "$rc" -eq 2 ] && ok check-rejects-md || bad check-rejects-md "rc=$rc out=$out"
out=$("$PY" "$F/tools/pptx2md/prune_images.py" "$F/A07电子商务" --apply --check 2>&1)
rc=$?
[ "$rc" -eq 2 ] && ok apply-check-mutex || bad apply-check-mutex "rc=$rc out=$out"

# 8 check fail closed：--check 时缺 images/ 或 root 不存在 → exit 2
mkfix 8
mkdir -p "$F/noimages"
out=$("$PY" "$F/tools/pptx2md/prune_images.py" "$F/noimages" --check 2>&1)
rc=$?
[ "$rc" -eq 2 ] && ok check-missing-images-exits2 || bad check-missing-images-exits2 "rc=$rc out=$out"
out=$("$PY" "$F/tools/pptx2md/prune_images.py" "$F/does-not-exist" --check 2>&1)
rc=$?
[ "$rc" -eq 2 ] && ok check-missing-root-exits2 || bad check-missing-root-exits2 "rc=$rc out=$out"

# 9 链接变体与代码围栏：嵌套/转义 alt、title、尖括号、引用式、HTML img 都算引用；围栏内示例不算
mkfix 9
for n in 010 011 012 013 014 015 016 017 018 019 020 021 022 023 024; do printf 'x' >"$F/A07电子商务/images/第二章 营销/s${n}_1.jpg"; done
cat >>"$F/A07电子商务/第二章 营销.md" <<'EOF'

![图1 [重要]](images/%E7%AC%AC%E4%BA%8C%E7%AB%A0%20%E8%90%A5%E9%94%80/s010_1.jpg)

![转义 \[标签\]](images/%E7%AC%AC%E4%BA%8C%E7%AB%A0%20%E8%90%A5%E9%94%80/s011_1.jpg "标题")

![引用式][refA]

![折叠式][]

![快捷式]

<img src="images/%E7%AC%AC%E4%BA%8C%E7%AB%A0%20%E8%90%A5%E9%94%80/s015_1.jpg" alt="html">

<img alt='x' src='images/%E7%AC%AC%E4%BA%8C%E7%AB%A0%20%E8%90%A5%E9%94%80/s016_1.jpg'>

![尖括号](<images/第二章 营销/s017_1.jpg>)

```
![围栏内示例](images/%E7%AC%AC%E4%BA%8C%E7%AB%A0%20%E8%90%A5%E9%94%80/s018_1.jpg)
```

行内代码示例：`![代码内示例](images/%E7%AC%AC%E4%BA%8C%E7%AB%A0%20%E8%90%A5%E9%94%80/s019_1.jpg)`

转义示例：\![转义感叹号](images/%E7%AC%AC%E4%BA%8C%E7%AB%A0%20%E8%90%A5%E9%94%80/s020_1.jpg)

```text
![示例](images/%E7%AC%AC%E4%BA%8C%E7%AB%A0%20%E8%90%A5%E9%94%80/s021_1.jpg)
```python
![示例2](images/%E7%AC%AC%E4%BA%8C%E7%AB%A0%20%E8%90%A5%E9%94%80/s022_1.jpg)
```

~~~~
[fencedef]: images/%E7%AC%AC%E4%BA%8C%E7%AB%A0%20%E8%90%A5%E9%94%80/s023_1.jpg
~~~~
![围栏内定义][fencedef]

![转义标签][b\]c]

[refA]: images/%E7%AC%AC%E4%BA%8C%E7%AB%A0%20%E8%90%A5%E9%94%80/s012_1.jpg "定义标题"
[b\]c]: images/%E7%AC%AC%E4%BA%8C%E7%AB%A0%20%E8%90%A5%E9%94%80/s024_1.jpg
[折叠式]: images/%E7%AC%AC%E4%BA%8C%E7%AB%A0%20%E8%90%A5%E9%94%80/s013_1.jpg
[快捷式]: images/%E7%AC%AC%E4%BA%8C%E7%AB%A0%20%E8%90%A5%E9%94%80/s014_1.jpg
EOF
out=$("$PY" "$F/tools/pptx2md/prune_images.py" "$F/A07电子商务" 2>&1)
rc=$?
[ "$rc" -eq 0 ] && ok variants-dry-exit0 || bad variants-dry-exit0 "rc=$rc out=$out"
for n in 010 011 012 013 014 015 016 017 024; do
	case "$out" in
	*"s${n}_1.jpg"*) bad "variant-referenced-$n" "s${n}_1.jpg 被误报孤儿：$out" ;;
	*) ok "variant-referenced-$n" ;;
	esac
done
for n in 018 019 020 021 022 023; do
	case "$out" in
	*"s${n}_1.jpg"*) ok "not-reference-$n" ;;
	*) bad "not-reference-$n" "s${n}_1.jpg 应未被当成引用（围栏/行内代码/转义感叹号/围栏内定义）：$out" ;;
	esac
done

# 10 trash-put 存在但失败 → 回退 quarantine，文件保留，exit 0
mkfix 10
mkdir -p "$tmp/badbin"
printf '#!/usr/bin/env bash\nexit 1\n' >"$tmp/badbin/trash-put"
chmod +x "$tmp/badbin/trash-put"
out=$(PATH="$tmp/badbin:$PATH" HOME="$tmp/home10" \
	"$PY" "$F/tools/pptx2md/prune_images.py" "$F/A07电子商务" --apply 2>&1)
rc=$?
[ "$rc" -eq 0 ] && ok trash-fail-fallback-exit0 || bad trash-fail-fallback-exit0 "rc=$rc out=$out"
if find "$tmp/home10/tmp/quarantine" -name 's002_1.jpg' 2>/dev/null | grep -q .; then
	ok trash-fail-fallback-quarantine
else
	bad trash-fail-fallback-quarantine "未回退 quarantine：$out"
fi

printf '\n'
if [ "$fails" -eq 0 ]; then printf '全部用例通过\n'; exit 0; fi
printf '%d 个用例失败\n' "$fails"
exit 1
