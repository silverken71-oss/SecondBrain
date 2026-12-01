#!/usr/bin/env bash
# Raccourci : sudo ./deverrouiller.sh (depuis le dossier infra/cloud)
set -euo pipefail
exec "$(dirname "${BASH_SOURCE[0]}")/scripts/deverrouiller.sh" "$@"
