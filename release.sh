#!/bin/bash
# Fork-only: publish a version that the HA marketplace (HACS) can install.
#
#   ./release.sh 1.5.0 "kort beskrivelse"
#
# The marketplace only offers GitHub *releases*; a bare tag (like v1.4.0 on
# 2026-11-13) can be installed by name but never shows up as the latest version.
# So: never push a version tag without a release. This script refuses unless the
# tree is clean, the branch is reconnect-rsn, manifest.json has the same version
# and the tests pass; then it pushes the branch, tags v<version> and creates the
# GitHub release on that tag.
set -euo pipefail
cd "$(dirname "$0")"

version="${1:?usage: ./release.sh <version> <title>}"
title="${2:?usage: ./release.sh <version> <title>}"
tag="v$version"

[ "$(git branch --show-current)" = "reconnect-rsn" ] || { echo "Not on reconnect-rsn"; exit 1; }
[ -z "$(git status --porcelain)" ] || { echo "Working tree not clean"; exit 1; }
manifest=$(python3 -c 'import json; print(json.load(open("custom_components/eopt_home/manifest.json"))["version"])')
[ "$manifest" = "$version" ] || { echo "manifest.json has $manifest, not $version"; exit 1; }
git rev-parse -q --verify "refs/tags/$tag" >/dev/null && { echo "Tag $tag exists already"; exit 1; }

.venv-test/bin/python -m pytest -q

git push origin reconnect-rsn
git tag -a "$tag" -m "$tag (fork): $title"
git push origin "$tag"
gh release create "$tag" -R kjetilanders1/Eopt_Home --verify-tag --title "$tag (fork): $title" \
    --notes "$title. See README.md (sections marked \"this fork\")."
echo "Released $tag. Install it from the marketplace in Home Assistant (update.eopt_home_update)."
