#!/usr/bin/env bash
# GitHub hosted write job only, after the two constituent firmware pins pass.
set -euo pipefail
work="$1"
test "$GH_REPO" = dj5927/bananaos_duo
test "$VERSION" = 0.8.0-alpha.2 && test "$TAG" = "v$VERSION"
test "$(jq -er '.otaSha256' "$work/pins.json")" = "$ACCEPTED_OTA"
test "$(jq -er '.imageSha256' "$work/pins.json")" = "$ACCEPTED_IMAGE"
git check-ref-format "refs/tags/$TAG"
remote="https://github.com/$GH_REPO.git"
test -z "$(git ls-remote --tags "$remote" "refs/tags/$TAG")"
# This listing includes drafts for the write token. Do not replace or resume any.
if ! exists="$(gh api --paginate "repos/$GH_REPO/releases?per_page=100" --jq ".[] | select(.tag_name == \"$TAG\") | .id")"; then
  echo "Cannot verify that the release tag is unused." >&2; exit 1
fi
test -z "$exists"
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
cat > "$work/release-note.md" <<NOTES
Retroid Pocket Duo Lite 전용 테스트 OTA입니다. 다른 바나나 기종에는 설치하지 마세요.

설정 → 시스템 → 업데이트에서 테스트 버전을 켜면 표시됩니다. 현재 게임을 정상 종료하고 저장한 뒤 업데이트하세요. 기존 SD의 비활성 슬롯에 설치하며 Android 내장 저장소와 OpenABL은 변경하지 않습니다.

alpha.1 → alpha.2 파일 기반 A/B 설치, 양쪽 슬롯의 복귀 및 쓰기 실패 검증을 통과했습니다. 실기 부팅, Wi-Fi 연결, 게임 구동은 아직 확인되지 않았습니다.

원본 GitHub Actions 빌드: https://github.com/dj5927/bananaos_duo/actions/runs/$BUILD_RUN
SHA256SUMS-duolite.txt로 OTA 및 대응 소스를 확인할 수 있습니다. 대응 소스에 part 파일이 있으면 번호 순서대로 이어 붙여 tar.gz를 복원하세요.
NOTES
title="Duo Lite $VERSION 테스트 OTA"
test -z "$(git ls-remote --tags "$remote" "refs/tags/$TAG")"
gh release create "$TAG" --target "$SOURCE" --draft --prerelease --latest=false \
  --title "$title" --notes-file "$work/release-note.md"
rid="$(gh api --paginate "repos/$GH_REPO/releases?per_page=100" --jq ".[] | select(.tag_name == \"$TAG\") | .id")"
[[ "$rid" =~ ^[0-9]+$ ]]
release_api="repos/$GH_REPO/releases/$rid"
gh api "$release_api" | jq -e --arg tag "$TAG" --arg source "$SOURCE" '
    .tag_name==$tag and .target_commitish==$source and .draft and .prerelease and (.assets|length)==0'
gh release upload "$TAG" "${files[@]}"
validate_assets() {
  local json="$1" f sha size out
  jq -e --arg tag "$TAG" --arg source "$SOURCE" --argjson count "${#files[@]}" '
    .tag_name==$tag and .target_commitish==$source and .prerelease and (.assets|length)==$count' "$json"
  while IFS=$'\t' read -r f sha size; do
    out="$remote"
    out="${out%.git}/releases/download/$TAG/$f"
    jq -e --arg f "$f" --arg sha "$sha" --arg size "$size" --arg url "$out" '
      [.assets[] | select(.name==$f and .digest==$sha and .size==($size|tonumber)
        and .state=="uploaded" and .browser_download_url==$url)] | length==1' "$json"
  done < "$work/inventory.tsv"
}
gh api "$release_api" > "$work/draft.json"
jq -e '.draft==true' "$work/draft.json"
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
validate_assets "$work/published.json"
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
