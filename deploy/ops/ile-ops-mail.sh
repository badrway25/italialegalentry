#!/usr/bin/env bash
# ile-ops-mail.sh - the e-mail outbox of Italy Legal Entry (EmailOutbox) (README, passo 6; runbook step 10).
#
# Usage:
#   sudo bash ile-ops-mail.sh status                        # read-only: counts by status, oldest, SMTP set/empty
#   sudo bash ile-ops-mail.sh backlog                       # read-only: queued/failed by day and by kind of
#                                                           #   reference - counts only, never an address or subject
#   sudo bash ile-ops-mail.sh send --limit N [--apply]      # send_queued_emails --limit N, once
#   sudo bash ile-ops-mail.sh test --to ADDRESS [--apply]   # sendtestemail to the owner's own address
#   sudo bash ile-ops-mail.sh cancel --before YYYY-MM-DD [--apply]
#                                                           # the owner's decision on an old backlog: marks the
#                                                           #   QUEUED e-mails created before that day «cancelled»
#                                                           #   (nothing deleted; the count is printed first)
#
# Account e-mails (allauth) leave during the request and are not in the outbox. Nothing is ever deleted here, and
# nothing is sent or cancelled without --apply.
set -euo pipefail
. "$(dirname -- "$(readlink -f -- "$0")")/ile-ops-lib.sh"

usage() { sed -n '2,17p' "$0"; }
ACTION=${1:-}
[ -n "$ACTION" ] || { usage; exit 2; }
shift
LIMIT="" TO="" BEFORE=""
while [ $# -gt 0 ]; do
  case "$1" in
    --apply) ILE_APPLY=1 ;;
    --limit) LIMIT=${2:?--limit N}; shift ;;
    --to) TO=${2:?--to ADDRESS}; shift ;;
    --before) BEFORE=${2:?--before YYYY-MM-DD}; shift ;;
    -h|--help) usage; exit 0 ;;
    *) ile_die "unknown argument: $1" ;;
  esac
  shift
done
case "$ACTION" in -h|--help) usage; exit 0 ;; esac
ile_require_root
ile_detect_env

eligible() {
  ile_py 'from notifications.models import EmailOutbox as E
print("ILEOPS", E.objects.filter(status__in=["queued", "failed"], attempts__lt=5).count())'
}

do_status() {
  ile_py 'from django.conf import settings as s
from django.db.models import Count, Min, Max
from notifications.models import EmailOutbox as E
print("ILEOPS NOTIFICATIONS_SEND_IMMEDIATELY =", s.NOTIFICATIONS_SEND_IMMEDIATELY, "| EMAIL_BACKEND =", s.EMAIL_BACKEND)
for r in E.objects.values("status").annotate(n=Count("id"), oldest=Min("created_at"), newest=Max("created_at")).order_by("status"):
    print("ILEOPS", r["status"], r["n"], "dal", r["oldest"], "al", r["newest"])
print("ILEOPS inviabili ora (queued+failed, tentativi<5):", E.objects.filter(status__in=["queued", "failed"], attempts__lt=5).count())
print("ILEOPS fallite definitivamente (5 tentativi):", E.objects.filter(status="failed", attempts__gte=5).count())'
  local key
  for key in EMAIL_HOST EMAIL_PORT EMAIL_HOST_USER EMAIL_HOST_PASSWORD EMAIL_USE_TLS DEFAULT_FROM_EMAIL; do
    ile_info "$key: $(ile_env_is_set "$key")"
  done
}

do_backlog() {
  ile_py 'from collections import Counter
from django.db.models import Count
from django.db.models.functions import TruncDate
from notifications.models import EmailOutbox as E
pending = E.objects.filter(status__in=["queued", "failed"])
for r in pending.annotate(day=TruncDate("created_at")).values("day", "status").annotate(n=Count("id")).order_by("day", "status"):
    print("ILEOPS giorno", r["day"], r["status"], r["n"])
kinds = Counter((ref.split(":")[0] or "-") for ref in pending.values_list("reference", flat=True))
for kind, n in sorted(kinds.items()):
    print("ILEOPS tipo", kind, n)'
}

case "$ACTION" in
  status) do_status ;;
  backlog) do_backlog ;;
  send)
    case "$LIMIT" in ''|*[!0-9]*|0) ile_die "send needs --limit N (1-1000): a bounded batch, never the whole backlog by surprise" ;; esac
    [ "$LIMIT" -le 1000 ] || ile_die "--limit at most 1000"
    ile_info "inviabili ora: $(eligible); questo giro ne invia al massimo $LIMIT, dalle più vecchie"
    ile_do ile_manage send_queued_emails --limit "$LIMIT" ;;
  test)
    [ -n "$TO" ] || ile_die "test needs --to ADDRESS (the owner's own address; it is not printed)"
    ile_info "e-mail di prova all'indirizzo indicato (non stampato)"
    if [ "$ILE_APPLY" = 1 ]; then ile_do ile_manage sendtestemail "$TO"; else ile_info "DRY-RUN would run: ile-manage sendtestemail <indirizzo>"; fi ;;
  cancel)
    printf '%s' "$BEFORE" | grep -qxE '[0-9]{4}-[0-9]{2}-[0-9]{2}' || ile_die "cancel needs --before YYYY-MM-DD"
    ile_info "e-mail in coda create prima del $BEFORE (verrebbero segnate «cancelled», non cancellate):"
    ile_py "from notifications.models import EmailOutbox as E
print('ILEOPS', E.objects.filter(status='queued', created_at__date__lt='$BEFORE').count())"
    ile_do ile_manage shell -c "from notifications.models import EmailOutbox as E; print('cancelled:', E.objects.filter(status='queued', created_at__date__lt='$BEFORE').update(status='cancelled'))"
    ile_info "per annullare la decisione: lo stesso filtro su status='cancelled' con update(status='queued')" ;;
  *) usage; exit 2 ;;
esac
[ "$ILE_APPLY" = 1 ] || [ "$ACTION" = status ] || [ "$ACTION" = backlog ] || ile_info "(dry-run: nothing sent or changed; add --apply)"
