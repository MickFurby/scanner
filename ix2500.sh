#!/bin/sh
# SPDX-License-Identifier: GPL-3.0-or-later
set -eu
root=$(cd "$(dirname "$0")" && pwd)
prefix=$(cat "$root/ix2500-prefix")
export SANE_CONFIG_DIR="$prefix/etc/sane.d"
export SANE_DEBUG_FUJITSU=5
if [ "$#" -eq 0 ]; then set -- -L; fi
exec "$prefix/bin/scanimage" "$@"
