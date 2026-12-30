#!/bin/sh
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
device=${IX2500_DEVICE:-}
if [ -z "$device" ]; then
  devices=$(sh ix2500.sh -f '%d%n' 2>"$run/discovery.log")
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
IX2500_SEQUENTIAL_DUPLEX=1 sh ix2500.sh -d "$device" \
  --source 'ADF Duplex' --mode Color --resolution 300 \
  --page-width 210 --page-height 297 -x 210 -y 297 \
  --format=png --batch="$run/side-%04d.png" --batch-print 2>"$run/scan.log" || {
  tail -n 12 "$run/scan.log" >&2
  exit 1
}
grep 'iX2500: duplex pixels' "$run/scan.log" || {
  echo "No duplex comparison recorded. Check $run/scan.log." >&2
  exit 1
}
set -- "$run"/side-*.png
while [ "$#" -gt 0 ]; do
  if [ "$#" -lt 2 ] || [ ! -s "$1" ] || [ ! -s "$2" ]; then
    echo "Incomplete front/back pair in $run." >&2
    exit 1
  fi
  if cmp -s "$1" "$2"; then
    echo "Duplicate images: $1 and $2" >&2
    exit 1
  fi
  shift 2
done
if grep -q 'duplex pixels IDENTICAL' "$run/scan.log"; then exit 1; fi
