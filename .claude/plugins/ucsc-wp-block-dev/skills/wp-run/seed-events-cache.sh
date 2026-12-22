#!/bin/bash
# implements: ADR-095-RUN-WP-EVAL
# seed-events-cache.sh — seed the ucsc/events transient so the block renders
# offline. The PHP (helpers/seed-events-cache.php) runs in the container via
# wp-cli over STDIN — no host PHP, no inline PHP in a shell string.
set -uo pipefail

HERE="$(cd "$(dirname "$0")" && pwd)"
PHP="$HERE/helpers/seed-events-cache.php"
SOURCE_BASE="$HERE/../wp-develop/scripts/source-base.sh"

case "${1:-}" in
  --help|-h|help) echo "Usage: seed-events-cache.sh   # seed ucsc/events transient"; exit 0 ;;
esac

ROOT="$(bash "$SOURCE_BASE" repo-root 2>/dev/null || true)"
[ -n "$ROOT" ] || { echo "ERROR: cannot locate wp-dev.ucsc root (set WP_DEV_ROOT=)" >&2; exit 2; }
cd "$ROOT" || exit 2

docker compose exec -T wpcli wp eval-file - < "$PHP"
