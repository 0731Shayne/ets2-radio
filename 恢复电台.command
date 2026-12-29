#!/bin/sh
cd "$(dirname "$0")" || exit 1
exec /bin/sh "./欧卡电台稳定版.command" --restore "$@"
