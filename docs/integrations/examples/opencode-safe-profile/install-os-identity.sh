#!/usr/bin/env bash
# install-os-identity.sh - optional least-privilege OS identity for OpenCode.
#
# NOT executed during the P0 review. Creating an OS user and granting a worktree
# is a server change that needs the owner's explicit approval.
#
# Result:
#   user:      ocdev (no sudo, own HOME)
#   profile:   /srv/oc-dev/.config/opencode/opencode.json  (safe profile)
#   worktree:  /srv/oc-dev/worktrees (empty; clone repositories here)
#   binary:    /usr/local/lib/opencode/opencode (copy, mode 0755)
#
# Credentials are NOT copied. The operator logs in once as ocdev:
#   runuser -u ocdev -- env HOME=/srv/oc-dev \
#     /usr/local/lib/opencode/opencode auth login deepinfra
#   runuser -u ocdev -- env HOME=/srv/oc-dev \
#     /usr/local/lib/opencode/opencode auth login openrouter
set -euo pipefail

USER_NAME=${OC_USER:-ocdev}
BASE=${OC_BASE:-/srv/oc-dev}
SRC_BIN=${OPENCODE_BIN:-/root/.opencode/bin/opencode}
PROFILE_SRC="$(cd "$(dirname "$0")" && pwd)/opencode.json"

if ! id "$USER_NAME" >/dev/null 2>&1; then
  useradd --create-home --home-dir "$BASE" --shell /bin/bash "$USER_NAME"
fi

install -d -m 0750 -o "$USER_NAME" -g "$USER_NAME" \
  "$BASE/worktrees" "$BASE/.config/opencode" "$BASE/.local/share" "$BASE/.local/state"
install -m 0644 -o "$USER_NAME" -g "$USER_NAME" "$PROFILE_SRC" \
  "$BASE/.config/opencode/opencode.json"

# The root-owned binary lives under /root (mode 0700 home), so copy it to a
# location the service account can execute.
install -d -m 0755 /usr/local/lib/opencode
install -m 0755 "$SRC_BIN" /usr/local/lib/opencode/opencode

cat <<EOF
Prepared:
  user:     $USER_NAME
  profile:  $BASE/.config/opencode/opencode.json
  worktree: $BASE/worktrees
  binary:   /usr/local/lib/opencode/opencode

Next (operator):
  1. clone the repository under $BASE/worktrees as $USER_NAME
  2. log in provider credentials once as $USER_NAME (see header)
  3. run:
     runuser -u $USER_NAME -- env HOME=$BASE \\
       /usr/local/lib/opencode/opencode --standalone
EOF
