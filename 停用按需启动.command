#!/bin/sh
# macOS Finder starts .command files with a limited PATH.
cd "$(dirname "$0")" || exit 1
PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"
export PATH
for py in python3 python3.14 python3.13 python3.12 python3.11; do
    if command -v "$py" >/dev/null 2>&1 && "$py" -I -c 'import sys; sys.exit(sys.version_info < (3, 11))' >/dev/null 2>&1; then
        exec "$py" -I -B ./mac_service.py disable "$@"
    fi
done
echo '需要 Python 3.11 或更新版本。使用 Homebrew 可运行 brew install python ffmpeg。' >&2
exit 1
