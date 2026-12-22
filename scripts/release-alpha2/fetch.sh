#!/usr/bin/env bash
# Download only the original immutable CI ZIP, no builds.
set -euo pipefail
work="$1"
test "$GH_REPO" = dj5927/bananaos_duo
mkdir -m 700 "$work"
gh api "repos/$GH_REPO/actions/runs/$BUILD_RUN" |
  jq -e --arg head "$SOURCE" --arg repo "$GH_REPO" '
    .status == "completed" and .conclusion == "success" and .head_sha == $head
    and .repository.full_name == $repo and .head_repository.full_name == $repo
    and .head_branch == "fix/duolite-alpha1-hardware-regressions" and .path == ".github/workflows/firmware-alpha2-qa.yml"'
gh api "repos/$GH_REPO/actions/jobs/$BUILD_JOB" |
  jq -e --arg run "$BUILD_RUN" --arg head "$SOURCE" '
    .run_id == ($run | tonumber) and .conclusion == "success" and .head_sha == $head
    and any(.steps[]; .name == "Build, verify and package firmware with corresponding sources" and .conclusion == "success")
    and any(.steps[]; .name == "Verify complete staged artifact hashes" and .conclusion == "success")
    and any(.steps[]; .name == "Upload QA-only branch artifact" and .conclusion == "success")'
gh api "repos/$GH_REPO/actions/artifacts/$ARTIFACT" |
  jq -e --arg run "$BUILD_RUN" --arg head "$SOURCE" --arg digest "sha256:$ZIP_SHA" --arg size "$ZIP_SIZE" '
    .workflow_run.id == ($run | tonumber) and .workflow_run.head_sha == $head
    and .size_in_bytes == ($size | tonumber) and .name == "duolite-firmware"
    and .digest == $digest and .expired == false'
test "$(df -PB1 "$work" | awk 'NR==2 {print $4}')" -ge 11000000000
curl --proto '=https' --proto-redir '=https' -fsSL --retry 3 --retry-all-errors --max-time 900   --max-filesize "$ZIP_SIZE" -H "Authorization: Bearer $GH_TOKEN" -H 'Accept: application/vnd.github+json'   "https://api.github.com/repos/$GH_REPO/actions/artifacts/$ARTIFACT/zip" -o "$work/build.zip"
python3 -B scripts/release-alpha2/stage_artifact.py "$work/build.zip" "$work/dist" | tee "$work/pins.json"
rm -- "$work/build.zip"
