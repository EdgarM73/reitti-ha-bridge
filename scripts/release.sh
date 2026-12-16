#!/usr/bin/env bash
# Helpers for the Beta and Release workflows.
#
#   scripts/release.sh version beta|patch|minor|major
#       Prints the next version (without "v"), based on the latest stable tag
#       vX.Y.Z. "beta" gives X.Y.(Z+1)bN, N = commits since that tag.
#       Prints nothing if HEAD has no commits since the latest stable tag.
#
#   scripts/release.sh last
#       Prints the latest stable tag (vX.Y.Z).
#
#   scripts/release.sh zip VERSION [OUT]
#       Builds the HACS zip (integration files at the zip root) with VERSION
#       written into manifest.json. OUT defaults to reitti_tracker.zip.
#
#   scripts/release.sh notes VERSION
#       Prints release notes in Markdown: the commit titles since the latest
#       stable tag and a compare link. (GitHub's generated notes only list
#       pull requests, and this repo is committed to directly.)
set -euo pipefail

INTEGRATION=custom_components/reitti_tracker

last_stable() {
  git tag --list 'v*' | grep -E '^v[0-9]+\.[0-9]+\.[0-9]+$' | sort -V | tail -n 1
}

cmd=${1:-}
case "$cmd" in
  last)
    last_stable
    ;;
  version)
    kind=${2:?usage: release.sh version beta|patch|minor|major}
    last=$(last_stable)
    last=${last:-v0.0.0}
    n=$(git rev-list --count "$last"..HEAD 2>/dev/null || git rev-list --count HEAD)
    [ "$n" -gt 0 ] || exit 0
    IFS=. read -r ma mi pa <<<"${last#v}"
    case "$kind" in
      beta)  echo "$ma.$mi.$((pa + 1))b$n" ;;
      patch) echo "$ma.$mi.$((pa + 1))" ;;
      minor) echo "$ma.$((mi + 1)).0" ;;
      major) echo "$((ma + 1)).0.0" ;;
      *) echo "unknown kind: $kind" >&2; exit 2 ;;
    esac
    ;;
  zip)
    version=${2:?usage: release.sh zip VERSION [OUT]}
    out=$(realpath -m "${3:-reitti_tracker.zip}")
    tmp=$(mktemp -d)
    trap 'rm -rf "$tmp"' EXIT
    cp -r "$INTEGRATION"/. "$tmp"/
    find "$tmp" -name __pycache__ -type d -prune -exec rm -rf {} +
    jq --arg v "$version" '.version = $v' "$INTEGRATION/manifest.json" > "$tmp/manifest.json"
    rm -f "$out"
    (cd "$tmp" && zip -qr "$out" .)
    echo "$out"
    ;;
  notes)
    version=${2:?usage: release.sh notes VERSION}
    last=$(last_stable)
    repo=${GITHUB_REPOSITORY:-$(git remote get-url origin | sed -E 's#^.*github\.com[:/]##; s#\.git$##')}
    echo "## Changes"
    echo
    # Skip the bare version commits ("v0.4.0: ..." keeps its description).
    git log --no-merges --format='%s' ${last:+"$last"..}HEAD |
      grep -vE '^v[0-9]+\.[0-9]+\.[0-9]+$' |
      sed -E 's/^v[0-9]+\.[0-9]+\.[0-9]+: //; s/^/- /' || echo "- No changes listed"
    if [ -n "$last" ]; then
      echo
      echo "**Full Changelog**: https://github.com/$repo/compare/$last...v$version"
    fi
    ;;
  *)
    echo "usage: release.sh last | version KIND | zip VERSION [OUT] | notes VERSION" >&2
    exit 2
    ;;
esac
