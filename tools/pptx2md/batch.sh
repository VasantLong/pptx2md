#!/usr/bin/env bash
# 逐课件批处理：遍历 <repo>/A07电子商务/*.pptx，产出 md + images/<stem>/。
# 运行时日志写 $COURSE_DOCS_LOG_DIR（默认 ~/tmp/course-docs/batch.log）。
set -u
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"
SRC="$REPO_ROOT/A07电子商务"
OUT="$SRC"
LOG_DIR="${COURSE_DOCS_LOG_DIR:-$HOME/tmp/course-docs}"
LOG="$LOG_DIR/batch.log"
mkdir -p "$LOG_DIR"
run_py() {
  if [ -n "${COURSE_DOCS_PYTHON:-}" ]; then "$COURSE_DOCS_PYTHON" "$@"; else uv run --directory "$SCRIPT_DIR" python "$@"; fi
}
for f in "$SRC"/*.pptx; do
  echo "=== $(date +%H:%M:%S) START $(basename "$f")" >> "$LOG"
  run_py -u "$SCRIPT_DIR/pptx2md_final.py" "$f" "$OUT" --workers 4 >> "$LOG" 2>&1 | grep -v RapidOCR
  echo "=== $(date +%H:%M:%S) END   $(basename "$f")" >> "$LOG"
done
echo "=== $(date +%H:%M:%S) BATCH DONE" >> "$LOG"
