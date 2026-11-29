#!/usr/bin/env bash
# ile-ops-retention.sh - the retention purges of Italy Legal Entry, one command at a time (README, passo 7).
#
# Usage:
#   sudo bash ile-ops-retention.sh status              # read-only: every purge's own dry-run count
#   sudo bash ile-ops-retention.sh run NAME [--apply]  # NAME's dry-run count, then - with --apply - NAME itself
#   NAME:  documents    documents_purge_expired      private files past retention_until (irreversible)
#          submissions  purge_expired_submissions    form submissions past 24 months (irreversible)
#          orientation  purge_orientation_sessions   anonymous orientation sessions past 30 days
#          sessions     clearsessions                expired Django sessions
#   --without-recent-backup   documents and submissions refuse --apply unless a backup set younger than 26 hours
#                             is in /var/backups/italylegalentry (ILE_BACKUP_DIR); this lifts that refusal
#
# The count always comes first; without --apply nothing is removed. A removed datum comes back only from a set
# taken before it (ROLLBACK.md §4): take and verify a set first (ile-ops-backup.sh, ile-ops-restore-drill.sh).
set -euo pipefail
. "$(dirname -- "$(readlink -f -- "$0")")/ile-ops-lib.sh"

usage() { sed -n '2,15p' "$0"; }
ACTION=${1:-}
[ -n "$ACTION" ] || { usage; exit 2; }
shift
NAME="" NO_BACKUP_CHECK=0
while [ $# -gt 0 ]; do
  case "$1" in
    --apply) ILE_APPLY=1 ;;
    --without-recent-backup) NO_BACKUP_CHECK=1 ;;
    -h|--help) usage; exit 0 ;;
    -*) ile_die "unknown option: $1" ;;
    *) [ -z "$NAME" ] || ile_die "one purge at a time"; NAME=$1 ;;
  esac
  shift
done
case "$ACTION" in -h|--help) usage; exit 0 ;; esac

expired_sessions() {
  ile_py 'from django.contrib.sessions.models import Session; from django.utils import timezone as tz
print("ILEOPS sessioni scadute:", Session.objects.filter(expire_date__lt=tz.now()).count())'
}

dry_run() {  # the command's own dry-run mode: it counts and changes nothing
  case "$1" in
    documents) ile_manage documents_purge_expired ;;
    submissions) ile_manage purge_expired_submissions ;;
    orientation) ile_manage purge_orientation_sessions --dry-run ;;
    sessions) expired_sessions ;;
    *) ile_die "unknown purge «$1»: documents, submissions, orientation, sessions" ;;
  esac
}

recent_backup() {
  [ -d "$ILE_BACKUP_DIR" ] && [ -n "$(find "$ILE_BACKUP_DIR" -maxdepth 1 -name 'SHA256SUMS-*' -mmin -1560 -print -quit)" ]
}

ile_require_root
ile_detect_env
case "$ACTION" in
  status)
    for n in documents submissions orientation sessions; do
      ile_info "== $n"
      dry_run "$n" 2>&1 | sed 's/^/    /'
    done ;;
  run)
    [ -n "$NAME" ] || ile_die "run NAME"
    ile_info "conteggio (dry-run del comando):"
    dry_run "$NAME" 2>&1 | sed 's/^/    /'
    if [ "$ILE_APPLY" = 1 ] && [ "$NO_BACKUP_CHECK" = 0 ]; then
      case "$NAME" in documents|submissions)
        recent_backup || ile_die "no backup set younger than 26 h in $ILE_BACKUP_DIR: take one first (or --without-recent-backup)" ;;
      esac
    fi
    case "$NAME" in
      documents) ile_do ile_manage documents_purge_expired --apply ;;
      submissions) ile_do ile_manage purge_expired_submissions --apply ;;
      orientation) ile_do ile_manage purge_orientation_sessions ;;
      sessions) ile_do ile_manage clearsessions ;;
    esac
    [ "$ILE_APPLY" = 1 ] || ile_info "(dry-run: nothing removed; add --apply)" ;;
  *) usage; exit 2 ;;
esac
