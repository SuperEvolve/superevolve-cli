#!/usr/bin/env bash
# Publishes the archives in a directory as the release of the version in pyproject.toml: on GitHub,
# and in the store in China that se and the website's installer download from as well. Runs in
# .github/workflows/plugin-binaries.yml, on main. The store comes first, so that whoever learns of
# the release finds it in both places. A version is published once: another build of it has other
# digests, and installers pin them.
set -euo pipefail
cd "$1"
root=$(git rev-parse --show-toplevel)
version=$(python3 -c 'import sys, tomllib; print(tomllib.load(open(sys.argv[1], "rb"))["project"]["version"])' "$root/pyproject.toml")
bucket=superevolve-releases
role=trn:iam::2134684832:role/SuperEvolveCliRelease
if gh release view "v$version" -R "$GITHUB_REPOSITORY" >/dev/null 2>&1; then echo "v$version is released already" >&2; exit 1; fi

files=(se-"$version"-{macos-arm64,macos-x86_64,linux-arm64,linux-x86_64}.tar.gz se-"$version"-windows-x86_64.zip)
for file in "${files[@]}"; do sha256sum --check "$file.sha256"; done
notes=$(awk -v head="## $version" '$0 == head {on = 1; next} /^## / {on = 0} on' "$root/CHANGELOG.md")
[ -n "$notes" ] || { echo "CHANGELOG.md says nothing about $version" >&2; exit 1; }

token=$(curl -fsS -H "Authorization: bearer $ACTIONS_ID_TOKEN_REQUEST_TOKEN" "$ACTIONS_ID_TOKEN_REQUEST_URL&audience=volcengine" | jq -r .value)
echo "::add-mask::$token"
answer=$(curl -sS --data-urlencode "OIDCToken=$token" --data-urlencode "RoleTrn=$role" --data-urlencode "RoleSessionName=superevolve-cli-release" \
  --data-urlencode "DurationSeconds=3600" "https://sts.cn-beijing.volcengineapi.com/?Action=AssumeRoleWithOIDC&Version=2018-01-01")
AWS_ACCESS_KEY_ID=$(jq -r '.Result.Credentials.AccessKeyId // empty' <<<"$answer")
AWS_SECRET_ACCESS_KEY=$(jq -r '.Result.Credentials.SecretAccessKey // empty' <<<"$answer")
AWS_SESSION_TOKEN=$(jq -r '.Result.Credentials.SessionToken // empty' <<<"$answer")
[ -n "$AWS_SESSION_TOKEN" ] || { echo "the store gave no credential: $(jq -c '.ResponseMetadata.Error' <<<"$answer")" >&2; exit 1; }
echo "::add-mask::$AWS_SECRET_ACCESS_KEY"; echo "::add-mask::$AWS_SESSION_TOKEN"
export AWS_ACCESS_KEY_ID AWS_SECRET_ACCESS_KEY AWS_SESSION_TOKEN AWS_DEFAULT_REGION=cn-beijing
export AWS_REQUEST_CHECKSUM_CALCULATION=when_required AWS_RESPONSE_CHECKSUM_VALIDATION=when_required
AWS_CONFIG_FILE=$(mktemp); export AWS_CONFIG_FILE
# From GitHub's machines one connection to the store carries some 30 KB/s, so every file goes in
# parts, all at once. Each part is signed with its SHA-256, which the store checks.
printf '[default]\ns3 =\n  addressing_style = virtual\n  payload_signing_enabled = true\n  multipart_threshold = 5MB\n  multipart_chunksize = 5MB\n  max_concurrent_requests = 10\n' > "$AWS_CONFIG_FILE"

upload() {
  aws s3 cp --no-progress --acl public-read --endpoint-url https://tos-s3-cn-beijing.volces.com "$1" "s3://$bucket/se/v$version/$1"
  # As anyone finds it.
  held=$(curl -fsSI --retry 3 "https://$bucket.tos-cn-beijing.volces.com/se/v$version/$1" | tr -d '\r' | awk 'tolower($1) == "content-length:" {print $2}')
  [ "$held" = "$(stat -c %s "$1")" ] || { echo "$1: the store holds ${held:-nothing}" >&2; return 1; }
}
uploads=()
for each in "${files[@]}" "${files[@]/%/.sha256}"; do upload "$each" & uploads+=($!); done
for each in "${uploads[@]}"; do wait "$each"; done
gh release create "v$version" -R "$GITHUB_REPOSITORY" --target "$GITHUB_SHA" --title "SE $version" --notes "$notes" "${files[@]}" "${files[@]/%/.sha256}"

# What is out now, for whoever follows the releases without asking GitHub. Last, so that it never names a
# release that is not in both places.
jq -n --arg version "$version" --arg commit "$GITHUB_SHA" '{version: $version, commit: $commit}' > latest.json
aws s3 cp --no-progress --acl public-read --cache-control no-cache --content-type application/json \
  --endpoint-url https://tos-s3-cn-beijing.volces.com latest.json "s3://$bucket/se/latest.json"
[ "$(curl -fsS --retry 3 "https://$bucket.tos-cn-beijing.volces.com/se/latest.json" | jq -r .commit)" = "$GITHUB_SHA" ] \
  || { echo "v$version is out, but latest.json does not name it" >&2; exit 1; }

# Tell the site's test deployment, which takes the release from there. The address is a secret: whoever has it can start that deployment.
if [ -z "${RELEASE_WEBHOOK:-}" ]; then echo "RELEASE_WEBHOOK is not set: nobody is told about v$version"; exit 0; fi
printf 'url = "%s"\n' "$RELEASE_WEBHOOK" | curl -fsS --max-time 30 -o /dev/null -K - -H 'Content-Type: application/json' -d @latest.json 2>/dev/null \
  || { echo "v$version is out, but the test deployment was not told; start it by hand" >&2; exit 1; }
