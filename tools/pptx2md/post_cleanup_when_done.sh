#!/usr/bin/env bash
# 等 batch.log 出现 BATCH DONE 后跑 fix_md_artifacts.sh（清理 VL 幻觉外链）。
set -u
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
LOG_DIR="${COURSE_DOCS_LOG_DIR:-$HOME/tmp/course-docs}"
LOG="$LOG_DIR/batch.log"
PLOG="$LOG_DIR/post_cleanup.log"
while ! grep -q 'BATCH DONE' "$LOG" 2>/dev/null; do
  sleep 30
done
bash "$SCRIPT_DIR/fix_md_artifacts.sh" >> "$PLOG" 2>&1
echo "$(date '+%F %T') post cleanup done rc=$?" >> "$PLOG"
