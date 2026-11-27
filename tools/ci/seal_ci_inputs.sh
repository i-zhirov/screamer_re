#!/bin/sh
# Seal the CI inputs into one encrypted release asset.
#
# Usage:
#   SCREAMER_CI_PASSPHRASE=... sh tools/ci/seal_ci_inputs.sh \
#     --game PATH --data-root PATH --setup PATH --extender PATH \
#     --bin PATH --out FILE
#
# The plaintext bundle holds game/STARTH.EXE, game/DOS4GW.EXE, the prepared
# image store as dosker/root/, dosker/setup.json, dosker/DOS4GW.EXE, and the
# pinned tools and their data as bin/.  The passphrase comes from
# SCREAMER_CI_PASSPHRASE and
# is never printed.  The helper prints the output path and its SHA-256.
#
# The workflow decrypts the asset with the same iteration count:
#   openssl enc -d -aes-256-cbc -pbkdf2 -iter 200000 \
#     -pass env:SCREAMER_CI_PASSPHRASE

set -eu

usage() {
    echo "usage: SCREAMER_CI_PASSPHRASE=... sh tools/ci/seal_ci_inputs.sh --game PATH --data-root PATH --setup PATH --extender PATH --bin PATH --out FILE" >&2
    exit 2
}

game=""
data_root=""
setup=""
extender=""
bin=""
out=""

while [ $# -gt 0 ]; do
    case "$1" in
        --game)
            [ $# -ge 2 ] || usage
            game=$2
            shift 2
            ;;
        --data-root)
            [ $# -ge 2 ] || usage
            data_root=$2
            shift 2
            ;;
        --setup)
            [ $# -ge 2 ] || usage
            setup=$2
            shift 2
            ;;
        --extender)
            [ $# -ge 2 ] || usage
            extender=$2
            shift 2
            ;;
        --bin)
            [ $# -ge 2 ] || usage
            bin=$2
            shift 2
            ;;
        --out)
            [ $# -ge 2 ] || usage
            out=$2
            shift 2
            ;;
        *)
            echo "unknown argument: $1" >&2
            usage
            ;;
    esac
done

[ -n "$game" ] || usage
[ -n "$data_root" ] || usage
[ -n "$setup" ] || usage
[ -n "$extender" ] || usage
[ -n "$bin" ] || usage
[ -n "$out" ] || usage

pass="${SCREAMER_CI_PASSPHRASE:-}"
[ -n "$pass" ] || { echo "set SCREAMER_CI_PASSPHRASE" >&2; exit 2; }

[ -f "$game/STARTH.EXE" ] || { echo "missing $game/STARTH.EXE" >&2; exit 2; }
[ -f "$game/DOS4GW.EXE" ] || { echo "missing $game/DOS4GW.EXE" >&2; exit 2; }
[ -d "$data_root" ] || { echo "missing data root: $data_root" >&2; exit 2; }
[ -f "$setup" ] || { echo "missing setup record: $setup" >&2; exit 2; }
[ -f "$extender" ] || { echo "missing extender: $extender" >&2; exit 2; }
[ -d "$bin" ] || { echo "missing bin directory: $bin" >&2; exit 2; }
out_dir=$(dirname "$out")
[ -d "$out_dir" ] || { echo "missing output directory: $out_dir" >&2; exit 2; }

work=$(mktemp -d "${TMPDIR:-/tmp}/seal.XXXXXX")
trap 'rm -rf "$work"' EXIT HUP INT TERM

mkdir -p "$work/bundle/dosker"
cp -R "$game" "$work/bundle/game"
cp -R "$data_root" "$work/bundle/dosker/root"
cp "$setup" "$work/bundle/dosker/setup.json"
cp "$extender" "$work/bundle/dosker/DOS4GW.EXE"
cp -R "$bin" "$work/bundle/bin"

tar -C "$work/bundle" -czf "$work/inputs.tar.gz" .
openssl enc -aes-256-cbc -pbkdf2 -salt -iter 200000 \
    -in "$work/inputs.tar.gz" -out "$out" \
    -pass env:SCREAMER_CI_PASSPHRASE

if command -v sha256sum >/dev/null 2>&1; then
    digest=$(sha256sum "$out" | cut -d ' ' -f 1)
else
    digest=$(shasum -a 256 "$out" | cut -d ' ' -f 1)
fi
printf 'sealed %s\nsha256 %s\n' "$out" "$digest"
