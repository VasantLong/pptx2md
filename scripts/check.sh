#!/usr/bin/env bash
# course-docs 产物闸门（入库前必跑；.githooks/pre-commit 已接）：
#   1. verify_outputs.py：页数 / 本地图片可解析 / 外链图片（VL 幻觉）
#   1b. prune_images.py --check：images/ 下不得留未被 md 引用的孤儿图
#   1c. link_exam_pages.py --check：考点集页码引用必须是 wikilink
#   2. A07 md 里不得出现外部 URL 图片或 example.com 占位（非转换产物两份 md 豁免）
#   3. staged 含 .pptx 或 .pi/ → 拦截（源 PPTX 与运行态不进库）
# 用法: bash scripts/check.sh [repo根]    （默认本仓库根）
set -u

ROOT=${1:-$(cd "$(dirname "$0")/.." && pwd)}
fail=0

# 1 产物验收（verify_outputs.py 仅用标准库，不需要 uv 环境）
if [ -d "$ROOT/A07电子商务" ] && [ -f "$ROOT/tools/pptx2md/verify_outputs.py" ]; then
	if ! python3 "$ROOT/tools/pptx2md/verify_outputs.py" "$ROOT/A07电子商务"; then
		fail=1
	fi
fi

# 1b 孤儿图片（手删 md 图文后未清理的附件；无 prune 脚本的 fixture 跳过）
if [ -d "$ROOT/A07电子商务" ] && [ -f "$ROOT/tools/pptx2md/prune_images.py" ]; then
	if ! prune_out=$(python3 "$ROOT/tools/pptx2md/prune_images.py" "$ROOT/A07电子商务" --check 2>&1); then
		printf '%s\n' "$prune_out" | head -20
		echo "✘ 存在未被 md 引用的孤儿图片——跑 python3 tools/pptx2md/prune_images.py --apply" >&2
		fail=1
	fi
fi

# 1c 考点集页码引用必须是 wikilink（link_exam_pages.py --check）
if [ -f "$ROOT/A07电子商务/考点集中复习与论述题.md" ] && [ -f "$ROOT/tools/pptx2md/link_exam_pages.py" ]; then
	if ! link_out=$(python3 "$ROOT/tools/pptx2md/link_exam_pages.py" "$ROOT/A07电子商务" --check 2>&1); then
		printf '%s\n' "$link_out" | head -20
		echo "✘ 考点集存在未转为 wikilink 的页码引用——跑 python3 tools/pptx2md/link_exam_pages.py --apply" >&2
		fail=1
	fi
fi

# 2 幻觉外链 / 占位 URL（跳过非转换产物的复习说明与真题）
ext_hits=$(grep -rnE '^!\[[^]]*\]\(https?://|example\.com|image-url' "$ROOT/A07电子商务" \
	--include='*.md' 2>/dev/null \
	| grep -vE '/(电商专业课[^/]*|电子商务真题[^/]*)\.md:' || true)
if [ -n "$ext_hits" ]; then
	printf '%s\n' "$ext_hits" | head -20
	echo "✘ 外部图片链接 / 占位 URL（视觉模型幻觉）——跑 tools/pptx2md/fix_md_artifacts.sh" >&2
	fail=1
fi

# 3 staged 大文件拦截（只在 git 仓里有意义；fixture 测试会走到）
if git -C "$ROOT" rev-parse --git-dir >/dev/null 2>&1; then
	staged=$(git -C "$ROOT" -c core.quotePath=false diff --cached --name-only --diff-filter=ACM \
		| grep -E '\.pptx$|^\.pi/' || true)
	if [ -n "$staged" ]; then
		printf '%s\n' "$staged" | head -20
		echo "✘ staged 含 .pptx 或 .pi/：源 PPTX 与运行态不进库" >&2
		fail=1
	fi
fi

exit "$fail"
