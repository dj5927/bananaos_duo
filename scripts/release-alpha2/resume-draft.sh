#!/usr/bin/env bash
# Continue only pinned existing draft. Never create, delete, or replace a release.
set -euo pipefail
work="$1"
test "$GH_REPO" = dj5927/bananaos_duo
test "$VERSION" = 0.8.0-alpha.2 && test "$TAG" = "v$VERSION"
test "$(jq -er '.otaSha256' "$work/pins.json")" = "$ACCEPTED_OTA"
test "$(jq -er '.imageSha256' "$work/pins.json")" = "$ACCEPTED_IMAGE"
git check-ref-format "refs/tags/$TAG"
remote="https://github.com/$GH_REPO.git"
tag_ref="$(git ls-remote --tags "$remote" "refs/tags/$TAG")"
test -z "$tag_ref"
rid=492168775
slug=untagged-8d05a126c47e6f3d1a5d
created=2026-12-22T02:43:59Z
title="Duo Lite 0.8.0-alpha.2 테스트 OTA"
release_api="repos/$GH_REPO/releases/$rid"
draft_url="https://github.com/$GH_REPO/releases/tag/$slug"
upload="https://uploads.github.com/repos/$GH_REPO/releases/$rid/assets"
verify_draft() {
  jq -e --argjson rid "$rid" --arg durl "$draft_url" --arg created "$created" \
    --arg title "$title" --arg tag "$TAG" --arg src "$SOURCE" --arg upload "$upload" \
    --arg origin "https://github.com/$GH_REPO/actions/runs/$BUILD_RUN" '
    .id==$rid and .html_url==$durl and .created_at==$created
    and .name==$title and .tag_name==$tag and .target_commitish==$src
    and .draft==true and .prerelease==true and .published_at==null
    and .upload_url==($upload+"{?name,label}") and (.assets|type)=="array"
    and (.body|type)=="string" and (.body|contains($origin))
    and (.body|contains("alpha.1 → alpha.2 파일 기반 A/B"))' "$1"
}
gh api "$release_api" > "$work/original-draft.json"
verify_draft "$work/original-draft.json"
jq -e '.assets == []' "$work/original-draft.json"
# Direct numeric lookup is authoritative. Some listing tokens omit drafts.
# A conflicting object visible in the list is still a hard stop.
gh api --paginate --slurp "repos/$GH_REPO/releases?per_page=100"   | jq -e --argjson rid "$rid" --arg tag "$TAG" --arg durl "$draft_url" --arg title "$title" '
    [.[][] | select(.id != $rid and (.tag_name==$tag or .html_url==$durl or .name==$title))] == []'
public_get() {
  curl --proto '=https' --proto-redir '=https' -sS --connect-timeout 20 --max-time 90 --retry 3 \
    -H 'Accept: application/vnd.github+json' -o "$2" -w '%{http_code}' "https://api.github.com/repos/$GH_REPO/$1"
}
# A preexisting stable latest release, or its absence, must be unchanged.
stable_before="$(public_get releases/latest "$work/stable-before.json")"
[[ "$stable_before" == 200 || "$stable_before" == 404 ]]
if [[ "$stable_before" == 200 ]]; then jq -e '.id and .draft==false and .prerelease==false' "$work/stable-before.json"; fi
cd "$work/dist"
ota="banana-duolite-$VERSION.update.tar"
test "$(sha256sum "$ota" | cut -d' ' -f1)" = "$ACCEPTED_OTA"
shopt -s nullglob
src=( "banana-duolite-$VERSION-sources.tar.gz".part* )
if [[ -f "banana-duolite-$VERSION-sources.tar.gz" ]]; then
  test "${#src[@]}" = 0
  src=( "banana-duolite-$VERSION-sources.tar.gz" )
else
  test "${#src[@]}" -ge 2
  for i in "${!src[@]}"; do
    printf -v suffix 'part%03d' "$i"
    [[ "${src[$i]}" == *".$suffix" ]]
  done
fi
# Test OTA only: do not publish the factory image or advertise stable.
mv -- SHA256SUMS-duolite.txt "$work/full-build-sha256.txt"
for name in "$ota" release-manifest.json "${src[@]}"; do
  awk -v f="$name" '$2==f {n++; print} END {if (n != 1) exit 1}' "$work/full-build-sha256.txt" >> SHA256SUMS-duolite.txt
done
sha256sum --strict -c SHA256SUMS-duolite.txt
files=("$ota" release-manifest.json SHA256SUMS-duolite.txt "${src[@]}")
: > "$work/inventory.tsv"
for f in "${files[@]}"; do
  printf '%s\tsha256:%s\t%s\n' "$f" "$(sha256sum -- "$f" | cut -d' ' -f1)" "$(stat -c%s -- "$f")" >> "$work/inventory.tsv"
done
tag_ref="$(git ls-remote --tags "$remote" "refs/tags/$TAG")"
test -z "$tag_ref"
for f in "${files[@]}"; do
  [[ "$f" =~ ^[A-Za-z0-9._-]+$ ]]
  # Use the exact verified draft ID, not CLI tag lookup. No redirect or retry:
  # a failed non-idempotent upload must not overwrite or duplicate a file.
  curl --proto '=https' --fail-with-body -sS --connect-timeout 20 --max-time 1400 \
    -X POST -H "Authorization: Bearer $GH_TOKEN" -H "Accept: application/vnd.github+json" \
    -H "Content-Type: application/octet-stream" -H "X-GitHub-Api-Version: 2022-11-28" --upload-file "$f" --url "$upload?name=$f" \
    -o "$work/upload-$f.json"
  jq -e --arg f "$f" --argjson size "$(stat -c%s "$f")" '
    (.id|type)=="number" and .name==$f and .size==$size and .state=="uploaded"' "$work/upload-$f.json"
done
validate_assets() {
  local json="$1" f sha size out
  local query_mode="${2:-draft}"
  jq -e --arg tag "$TAG" --arg source "$SOURCE" --argjson count "${#files[@]}" '
    .tag_name==$tag and .target_commitish==$source and .prerelease and (.assets|length)==$count' "$json" || return 1
  while IFS=$'\t' read -r f sha size; do
    out="$remote"
    out="${out%.git}/releases/download/$TAG/$f"
    jq -e --arg f "$f" --arg sha "$sha" --arg size "$size" --arg url "$out" \
      --arg drafturl "https://github.com/$GH_REPO/releases/download/$slug/$f" --arg mode "$query_mode" '
      [.assets[] | select(.name==$f and .digest==$sha and .size==($size|tonumber)
        and .state=="uploaded" and (.browser_download_url==$url
          or ($mode=="draft" and .browser_download_url==$drafturl)))] | length==1' "$json" || return 1
  done < "$work/inventory.tsv"
}
for delay in 1 2 4 8 16; do
  gh api "$release_api" > "$work/draft.json"
  verify_draft "$work/draft.json"
  if validate_assets "$work/draft.json"; then break; fi
  sleep "$delay"
done
validate_assets "$work/draft.json"
# Atomic attempt to reserve the exact tag: never force, update, or delete a ref.
# If a concurrent tag appears this POST fails; no release is edited or published.
gh api --method POST "repos/$GH_REPO/git/refs" -f ref="refs/tags/$TAG" -f sha="$SOURCE" |
  jq -e --arg tag "$TAG" --arg source "$SOURCE" '.ref==("refs/tags/"+$tag) and .object.sha==$source'
[[ "$(git ls-remote --tags "$remote" "refs/tags/$TAG")" == "$SOURCE"$'\trefs/tags/'"$TAG" ]]
gh api --method PATCH "$release_api" -F draft=false -F prerelease=true -f make_latest=false |
  jq -e --argjson id "$rid" '.id==$id and .draft==false and .prerelease==true'
for delay in 1 2 4 8 16; do
  code="$(public_get "releases/tags/$TAG" "$work/published.json")"
  [[ "$code" != 200 ]] || break
  [[ "$code" == 404 ]] || exit 1
  sleep "$delay"
done
test "$code" = 200
jq -e --argjson id "$rid" '.id==$id and .draft==false and .prerelease==true' "$work/published.json"
validate_assets "$work/published.json" public
public_url="https://github.com/$GH_REPO/releases/download/$TAG"
curl --proto '=https' --proto-redir '=https' -fsSL --retry 3 --max-time 450 \
  --max-filesize "$(stat -c%s "$ota")" "$public_url/$ota" -o "$work/public-ota.tar"
printf '%s  %s\n' "$ACCEPTED_OTA" "$work/public-ota.tar" | sha256sum --strict -c
curl --proto '=https' --proto-redir '=https' -fsSL --retry 3 --max-time 90 \
  --max-filesize "$(stat -c%s SHA256SUMS-duolite.txt)" "$public_url/SHA256SUMS-duolite.txt" -o "$work/public-sha.txt"
cmp -- "$work/public-sha.txt" SHA256SUMS-duolite.txt
stable_after="$(public_get releases/latest "$work/stable-after.json")"
test "$stable_before" = "$stable_after"
if [[ "$stable_before" == 200 ]]; then
  cmp <(jq -r '[.id,.tag_name,.draft,.prerelease]|@tsv' "$work/stable-before.json") \
      <(jq -r '[.id,.tag_name,.draft,.prerelease]|@tsv' "$work/stable-after.json")
fi
jq -er '.html_url' "$work/published.json"
