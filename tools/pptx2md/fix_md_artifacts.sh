#!/usr/bin/env bash
# Remove fabricated external image links / placeholder URLs produced by VL transcription.
# 只清外部 URL 图片；幻觉相对链接（如 ![x](图片)）由 verify_outputs.py 的 MISSING 拦，需重跑管线修复。
set -u
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"
cd "$REPO_ROOT/A07电子商务" || exit 1
python3 - "$SCRIPT_DIR" <<'PY'
import pathlib
import sys

sys.path.insert(0, sys.argv[1])
from md_sanitize import strip_external_images

for f in sorted(pathlib.Path('.').glob('*.md')):
    if f.name.startswith(('电商专业课', '电子商务真题')):
        continue
    text = f.read_text(encoding='utf-8')
    new = strip_external_images(text)
    if new != text:
        f.write_text(new, encoding='utf-8')
        print('cleaned', f)
PY
grep -n 'example.com\|image-url' *.md || echo 'clean'
