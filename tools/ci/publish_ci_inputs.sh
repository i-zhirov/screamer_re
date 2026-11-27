#!/bin/sh
# Seal, publish, and wire the encrypted CI inputs.
#
# Usage:
#   SCREAMER_CI_PASSPHRASE=... sh tools/ci/publish_ci_inputs.sh \
#     --linux-bin PATH --macos-bin PATH [--repo OWNER/REPO] \
#     [--release TAG] [--out-dir DIR] [--game PATH] [--data-root PATH] \
#     [--setup PATH] [--extender PATH] [--dry-run] [--watch]
#
# --linux-bin and --macos-bin each hold the platform `dosker`.  The Linux
# directory also holds `dosbox-x` and its data as `share/dosbox-x`.  The macOS
# job does not need DOSBox-X, because the asset already holds the extender.
# The script seals the Linux and macOS assets, publishes them to one release,
# sets the SCREAMER_CI_PASSPHRASE secret and the four bundle variables, and
# prints the trigger.  --watch waits for a pushed pipeline run and downloads
# the dosker-parity artifact.  The passphrase is never printed.

set -eu

usage() {
    echo "usage: SCREAMER_CI_PASSPHRASE=... sh tools/ci/publish_ci_inputs.sh --linux-bin PATH --macos-bin PATH [--repo OWNER/REPO] [--release TAG] [--out-dir DIR] [--game PATH] [--data-root PATH] [--setup PATH] [--extender PATH] [--dry-run] [--watch]" >&2
    exit 2
}

repo=""
release="ci-inputs"
out_dir="work/ci"
game="$HOME/Documents/Screamer.app/Contents/Resources/game"
data_root="work/dosker/root"
setup="work/dosker/setup.json"
extender="work/dosker/DOS4GW.EXE"
linux_bin=""
macos_bin=""
dry_run=0
watch=0

while [ $# -gt 0 ]; do
    case "$1" in
        --linux-bin)
            [ $# -ge 2 ] || usage
            linux_bin=$2
            shift 2
            ;;
        --macos-bin)
            [ $# -ge 2 ] || usage
            macos_bin=$2
            shift 2
            ;;
        --repo)
            [ $# -ge 2 ] || usage
            repo=$2
            shift 2
            ;;
        --release)
            [ $# -ge 2 ] || usage
            release=$2
            shift 2
            ;;
        --out-dir)
            [ $# -ge 2 ] || usage
            out_dir=$2
            shift 2
            ;;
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
        --dry-run)
            dry_run=1
            shift
            ;;
        --watch)
            watch=1
            shift
            ;;
        --help)
            usage
            ;;
        *)
            echo "unknown argument: $1" >&2
            usage
            ;;
    esac
done

[ -n "$linux_bin" ] || usage
[ -n "$macos_bin" ] || usage

pass="${SCREAMER_CI_PASSPHRASE:-}"
[ -n "$pass" ] || { echo "set SCREAMER_CI_PASSPHRASE" >&2; exit 2; }

for path in "$game" "$data_root" "$setup" "$extender" "$linux_bin" "$macos_bin"; do
    [ -e "$path" ] || { echo "missing $path" >&2; exit 2; }
done
for name in dosker dosbox-x; do
    [ -f "$linux_bin/$name" ] || { echo "missing $linux_bin/$name" >&2; exit 2; }
done
[ -f "$macos_bin/dosker" ] || { echo "missing $macos_bin/dosker" >&2; exit 2; }

if [ -z "$repo" ]; then
    command -v gh >/dev/null 2>&1 || { echo "gh is missing; pass --repo" >&2; exit 2; }
    repo=$(gh repo view --json nameWithOwner --jq .nameWithOwner)
fi
[ -n "$repo" ] || { echo "set --repo" >&2; exit 2; }

linux_asset="$out_dir/screamer-ci-linux.tar.gz.enc"
macos_asset="$out_dir/screamer-ci-macos.tar.gz.enc"
linux_name=$(basename "$linux_asset")
macos_name=$(basename "$macos_asset")
linux_url="https://github.com/$repo/releases/download/$release/$linux_name"
macos_url="https://github.com/$repo/releases/download/$release/$macos_name"

digest() {
    if command -v sha256sum >/dev/null 2>&1; then
        sha256sum "$1" | cut -d ' ' -f 1
    else
        shasum -a 256 "$1" | cut -d ' ' -f 1
    fi
}

seal() {
    sh tools/ci/seal_ci_inputs.sh \
        --game "$game" \
        --data-root "$data_root" \
        --setup "$setup" \
        --extender "$extender" \
        --bin "$1" \
        --out "$2"
}

if [ "$dry_run" -eq 1 ]; then
    echo "dry run: repo $repo, release $release"
    echo "seal $linux_name from $linux_bin"
    echo "seal $macos_name from $macos_bin"
    echo "publish $release with both assets"
    echo "printf '%s' \"\$SCREAMER_CI_PASSPHRASE\" | gh secret set SCREAMER_CI_PASSPHRASE --repo $repo"
    echo "gh variable set SCREAMER_CI_BUNDLE_URL --repo $repo --body $linux_url"
    echo "gh variable set SCREAMER_CI_BUNDLE_SHA256 --repo $repo --body <linux sha>"
    echo "gh variable set SCREAMER_CI_BUNDLE_URL_MACOS --repo $repo --body $macos_url"
    echo "gh variable set SCREAMER_CI_BUNDLE_SHA256_MACOS --repo $repo --body <macos sha>"
    echo "push the branch to start dosker-linux; the macOS job runs at 03:00 UTC"
    exit 0
fi

command -v gh >/dev/null 2>&1 || { echo "gh is missing" >&2; exit 2; }
gh auth status >/dev/null 2>&1 || { echo "gh is not authenticated" >&2; exit 2; }
mkdir -p "$out_dir"

seal "$linux_bin" "$linux_asset"
seal "$macos_bin" "$macos_asset"
linux_sha=$(digest "$linux_asset")
macos_sha=$(digest "$macos_asset")

if gh release view "$release" --repo "$repo" >/dev/null 2>&1; then
    gh release upload "$release" "$linux_asset" "$macos_asset" --clobber --repo "$repo"
else
    gh release create "$release" "$linux_asset" "$macos_asset" --repo "$repo" \
        --title "$release" --notes "Encrypted CI inputs for the Dosker jobs."
fi

printf '%s' "$pass" | gh secret set SCREAMER_CI_PASSPHRASE --repo "$repo"
gh variable set SCREAMER_CI_BUNDLE_URL --repo "$repo" --body "$linux_url"
gh variable set SCREAMER_CI_BUNDLE_SHA256 --repo "$repo" --body "$linux_sha"
gh variable set SCREAMER_CI_BUNDLE_URL_MACOS --repo "$repo" --body "$macos_url"
gh variable set SCREAMER_CI_BUNDLE_SHA256_MACOS --repo "$repo" --body "$macos_sha"

echo "published $linux_name ($linux_sha)"
echo "published $macos_name ($macos_sha)"
echo "set the secret and the four variables for $repo"
echo "push the branch to start dosker-linux; the macOS job runs at 03:00 UTC"

if [ "$watch" -eq 1 ]; then
    head=$(git rev-parse HEAD)
    echo "waiting for a pushed pipeline run for $head"
    while :; do
        run=$(gh run list --repo "$repo" --workflow pipeline --event push --limit 20 --json databaseId,headSha --jq ".[] | select(.headSha == \"$head\") | .databaseId" 2>/dev/null | head -n 1)
        [ -n "$run" ] && break
        sleep 30
    done
    gh run watch "$run" --repo "$repo" || echo "the run did not succeed"
    gh run download "$run" --repo "$repo" -n dosker-parity -D "$out_dir" || true
    echo "downloaded dosker-parity to $out_dir"
fi
