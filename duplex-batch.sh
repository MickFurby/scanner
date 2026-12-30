#!/bin/sh
# SPDX-License-Identifier: GPL-3.0-or-later
set -eu
umask 077
cd "$(dirname "$0")"
if [ "$#" -eq 0 ]; then
  run=$(mktemp -d "duplex-batch-$(date +%Y%m%d-%H%M%S).XXXXXX")
else
  run=$1
  mkdir "$run"
fi
echo "Saving both sides and log in $run"
# The end-of-batch check parses scanimage's English status lines.
export LC_ALL=C
device=${IX2500_DEVICE:-}
if [ -z "$device" ]; then
  devices=$(sh ix2500.sh -f '%d%n' 2>"$run/discovery.log") || {
    echo "Discovery failed. Check USB and the local discovery log before retrying." >&2
    exit 1
  }
  set --
  while IFS= read -r id; do
    case "$id" in
      "fujitsu:ScanSnap iX2500:"*) set -- "$@" "$id" ;;
    esac
  done <<EOF
$devices
EOF
  if [ "$#" -ne 1 ]; then
    echo "Expected one iX2500. Check USB or set IX2500_DEVICE." >&2
    exit 1
  fi
  device=$1
fi
interrupted() {
  echo "Batch incomplete. Files retained in $run. Check the local scan.log and match completed pairs to the paper." >&2
  echo "Clear any jam and wait for the home screen. Reload the batch in order and retry in a new run." >&2
  exit 1
}
trap interrupted HUP INT TERM
IX2500_SEQUENTIAL_DUPLEX=1 sh ix2500.sh -d "$device" \
  --source 'ADF Duplex' --mode Color --resolution 300 \
  --page-width 210 --page-height 297 -x 210 -y 297 \
  --format=png --batch="$run/side-%04d.png" --batch-print 2>"$run/scan.log" || interrupted
python3 reliability.py --check "$run" || interrupted
