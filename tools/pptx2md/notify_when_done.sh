#!/usr/bin/env bash
# 等 batch.log 出现 BATCH DONE 后汇总处理结果并推飞书 p2p。
set -u
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"
LOG_DIR="${COURSE_DOCS_LOG_DIR:-$HOME/tmp/course-docs}"
LOG="$LOG_DIR/batch.log"
NLOG="$LOG_DIR/notify.log"
SUMMARY="$LOG_DIR/summary.txt"
while true; do
  if grep -q 'BATCH DONE' "$LOG" 2>/dev/null; then
    break
  fi
  if ! pgrep -f 'pptx2md_final.py' >/dev/null && ! pgrep -f 'batch.sh' >/dev/null; then
    sleep 5
    if ! grep -q 'BATCH DONE' "$LOG" 2>/dev/null; then
      echo "$(date '+%F %T') watcher: batch gone without BATCH DONE" >> "$NLOG"
      /usr/bin/python3 "$HOME/feishu/feishu-notify.py" --text "[course-docs] 批处理进程已退出但 batch.log 没有 BATCH DONE，请检查 $LOG" >> "$NLOG" 2>&1
      exit 1
    fi
  fi
  sleep 30
done
OUT_DIR="$REPO_ROOT/A07电子商务" LOG_FILE="$LOG" python3 - <<'PY' > "$SUMMARY"
from pathlib import Path
import json, os
out = Path(os.environ['OUT_DIR'])
log = Path(os.environ['LOG_FILE']).read_text(errors='replace')
names = []
for line in log.splitlines():
    if 'START ' in line and line.startswith('==='):
        names.append(line.split('START ', 1)[1].strip())
lines = [l for l in log.splitlines() if l.startswith('{"slides"')]
mds = sorted(out.glob('*.md'))
parts = ['[course-docs] A07电子商务 课件转换全部完成', f'输出目录: {out}', f'课件 md 总数: {len(mds)}']
total_slides = 0; total_vl = 0; total_fail = 0
for i, l in enumerate(lines):
    try:
        d = json.loads(l)
        total_slides += d.get('slides', 0); total_vl += d.get('vl', 0); total_fail += d.get('vl_failed', 0)
        nm = names[i] if i < len(names) else f'#{i+1}'
        parts.append(f"- {nm}: {d.get('slides')}页 md {d.get('md_kb')}KB 图 {d.get('imgs')} VL {d.get('vl')} 失败 {d.get('vl_failed')}")
    except Exception:
        pass
parts.append(f'合计: {total_slides} 页, VL 转写 {total_vl} 次, 失败 {total_fail}')
print('\n'.join(parts))
PY
/usr/bin/python3 "$HOME/feishu/feishu-notify.py" --file "$SUMMARY" --to p2p >> "$NLOG" 2>&1
echo "$(date '+%F %T') watcher: sent, rc=$?" >> "$NLOG"
