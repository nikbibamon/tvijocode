#!/usr/bin/env bash
# Embed the pinned Tvijo extensions into a packed app tree as built-ins.
#
# Runs after gulp "*-min-packing" and before prepare_assets.sh, i.e. on the
# folder the installers are made from. Copying into the packed tree (instead of
# vscode/extensions/) keeps gulp from trying to rebuild a prebuilt extension;
# it is the same layout the Tvijo Code 0.1.0 repack shipped with.
#
# usage: tvijo/embed_extensions.sh ../VSCode-win32-x64

set -euo pipefail

APP_DIR="${1:?usage: embed_extensions.sh <VSCode-platform-arch dir>}"
LOCK="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )/extensions.lock.json"

if [[ "${SHOULD_DEPLOY:-}" == no && -n "${TVIJO_CANDIDATE_LOCK:-}" ]]; then
  LOCK="${TVIJO_CANDIDATE_LOCK}"
fi

EXT_ROOT="$( find "${APP_DIR}" -maxdepth 6 -type d -ipath '*/resources/app/extensions' | head -1 )"
if [[ -z "${EXT_ROOT}" ]]; then
  echo "no resources/app/extensions under ${APP_DIR}" >&2
  exit 1
fi

sha256() {
  if command -v sha256sum >/dev/null; then sha256sum "$1" | cut -d' ' -f1; else shasum -a 256 "$1" | cut -d' ' -f1; fi
}

WORK="$( mktemp -d )"
echo "Extension extraction evidence retained in ${WORK}"
if [[ -n "${GITHUB_ENV:-}" ]]; then
  EVIDENCE_PATH="${WORK}"
  if command -v cygpath >/dev/null; then EVIDENCE_PATH="$( cygpath -w "${WORK}" )"; fi
  echo "TVIJO_EMBED_WORK=${EVIDENCE_PATH}" >> "${GITHUB_ENV}"
fi

# Index loop, not mapfile: macOS runners may still start bash 3.2.
COUNT="$( jq 'length' "${LOCK}" )"
if [[ "${COUNT}" -eq 0 ]]; then
  echo "empty ${LOCK}" >&2
  exit 1
fi

for (( i = 0; i < COUNT; i++ )); do
  ENTRY="$( jq -c ".[${i}]" "${LOCK}" )"
  DIR="$( jq -r '.dir' <<< "${ENTRY}" )"
  URL="$( jq -r '.url' <<< "${ENTRY}" )"
  WANT_SHA="$( jq -r '.sha256' <<< "${ENTRY}" )"
  WANT_VERSION="$( jq -r '.version' <<< "${ENTRY}" )"

  curl -fsSL --retry 3 -o "${WORK}/${DIR}.vsix" "${URL}"
  GOT_SHA="$( sha256 "${WORK}/${DIR}.vsix" )"
  if [[ "${GOT_SHA}" != "${WANT_SHA}" ]]; then
    echo "sha256 mismatch for ${URL}: ${GOT_SHA}" >&2
    exit 1
  fi

  # Some Windows runners no longer include Info-ZIP. Use the same Python
  # toolchain as the file manifest check and preserve nested lib/media paths.
  python3 - "${WORK}/${DIR}.vsix" "${WORK}/${DIR}" <<'PY_EXTRACT'
from pathlib import Path
import sys, zipfile

root = Path(sys.argv[2])
root.mkdir()
with zipfile.ZipFile(sys.argv[1]) as source:
    for member in source.infolist():
        if not member.filename.startswith('extension/') or member.is_dir():
            continue
        parts = member.filename.split('/')
        if any(part in ('', '.', '..') or ':' in part or chr(92) in part for part in parts):
            raise SystemExit('Invalid extension member path')
        destination = root.joinpath(*parts)
        destination.parent.mkdir(exist_ok=True, parents=True)
        with destination.open('xb') as target:
            target.write(source.read(member))
PY_EXTRACT
  if [[ -e "${EXT_ROOT}/${DIR}" ]]; then
    echo "Refusing to replace existing ${EXT_ROOT}/${DIR}; preserve and reconcile" >&2
    exit 1
  fi
  mkdir -p "${EXT_ROOT}/${DIR}"
  cp -R "${WORK}/${DIR}/extension/." "${EXT_ROOT}/${DIR}/"

  python3 - "${WORK}/${DIR}.vsix" "${EXT_ROOT}/${DIR}" "${WORK}/${DIR}-files.json" <<'PY_VERIFY'
from pathlib import Path
import hashlib, json, sys, zipfile
archive, target, receipt = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
with zipfile.ZipFile(archive) as source:
    expected = {i.filename[len('extension/'):]: hashlib.sha256(source.read(i)).hexdigest()
                for i in source.infolist() if i.filename.startswith('extension/') and not i.is_dir()}
actual = {p.relative_to(target).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
          for p in target.rglob('*') if p.is_file()}
result = {'files': len(expected), 'missing': sorted(set(expected) - set(actual)),
          'unexpected': sorted(set(actual) - set(expected)),
          'changed': sorted(p for p in expected.keys() & actual.keys() if expected[p] != actual[p]),
          'expected': expected, 'actual': actual}
with receipt.open('x', encoding='utf-8') as output:
    json.dump(result, output, indent=2)
assert expected == actual, 'Embedded extension differs from the pinned VSIX: ' + str(receipt)
PY_VERIFY

  GOT_VERSION="$( jq -r '.version' "${EXT_ROOT}/${DIR}/package.json" )"
  if [[ "${GOT_VERSION}" != "${WANT_VERSION}" ]]; then
    echo "${DIR}: expected ${WANT_VERSION}, unpacked ${GOT_VERSION}" >&2
    exit 1
  fi
  echo "embedded ${DIR} ${GOT_VERSION} into ${EXT_ROOT}"
done
