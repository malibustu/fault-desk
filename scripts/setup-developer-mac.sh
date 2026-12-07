#!/usr/bin/env bash
# Clone or update hdr-router under ~/Developer and switch to fault_desk block 0 branch.
set -eu
export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"

DEV_ROOT="${HOME}/Developer"
REPO_NAME="hdr-router"
REPO_URL="${REPO_URL:-https://github.com/malibustu/hdr-router.git}"
BRANCH="${BRANCH:-cursor/fault-desk-block-0-39b2}"
TARGET="${DEV_ROOT}/${REPO_NAME}"

mkdir -p "${DEV_ROOT}"

if [ -d "${TARGET}/.git" ]; then
  echo "Updating ${TARGET} …"
  git -C "${TARGET}" fetch origin
  git -C "${TARGET}" checkout "${BRANCH}"
  git -C "${TARGET}" pull --ff-only origin "${BRANCH}" || true
else
  echo "Cloning into ${TARGET} …"
  git clone --branch "${BRANCH}" "${REPO_URL}" "${TARGET}"
fi

cd "${TARGET}/fault_desk"
echo "Repo ready at ${TARGET} (branch ${BRANCH})"
echo "Next:"
echo "  cd ${TARGET}/fault_desk"
echo "  make setup"
echo "  python3 -m fault_desk init"
echo "  make doctor && make test"