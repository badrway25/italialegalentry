#!/usr/bin/env bash
# ile-ops-inventory.sh - READ-ONLY inventory of Italy Legal Entry on this server (deploy/ops/README.md, passo 1).
#
# Usage:  sudo bash ile-ops-inventory.sh
#
# Prints what exists today: ILE units and timers, the environment file the service and ile-manage read, the code
# and media paths, the ILE nginx site file NAMES, the backup tooling, the database target (local or managed, and
# sslmode as written in DATABASE_URL - never the credentials), the e-mail outbox by status, and what each purge
# would remove (through the commands' own dry-run modes). Changes nothing, and has no option that would.
set -euo pipefail
. "$(dirname -- "$(readlink -f -- "$0")")/ile-ops-lib.sh"

case "${1:-}" in
  -h|--help) sed -n '2,10p' "$0"; exit 0 ;;
  "") ;;
  *) ile_die "unknown argument: $1 (read-only script, no options)" ;;
esac
ile_require_root

section() { printf '\n== %s\n' "$1"; }

section "unità systemd di ILE"
systemctl list-unit-files 'italylegalentry*' --no-legend --no-pager || true
ile_info "timer ILE installati: $(systemctl list-unit-files 'italylegalentry-*.timer' --no-legend --no-pager | grep -c . || true)"
systemctl list-timers --all 'italylegalentry-*' --no-pager || true
ile_info "unità ILE fallite: $(systemctl list-units --failed 'italylegalentry*' --no-legend --plain --no-pager | grep -c . || true)"
ile_info "servizio: EnvironmentFiles=$(systemctl show -p EnvironmentFiles --value "$ILE_SERVICE" | awk '{print $1}' | paste -sd' ')"
ile_info "servizio: ReadWritePaths=$(systemctl show -p ReadWritePaths --value "$ILE_SERVICE")"
ile_info "servizio: worker Gunicorn=$(systemctl show -p ExecStart --value "$ILE_SERVICE" | grep -oE -- '--workers [0-9]+' | awk '{print $2}' || true)"
ile_info "socket: $(systemctl show -p Listen --value "$ILE_SOCKET_UNIT")"

section "file d'ambiente"
ile_detect_env
ile_info "file letto: $ILE_ENV ($(stat -c '%U:%G %a' "$ILE_ENV"))"
if [ -x "$ILE_MANAGE" ]; then
  wrapper_env=$(grep -oE 'EnvironmentFile=[^ \\]+' "$ILE_MANAGE" | head -n 1 | cut -d= -f2 || true)
  if [ "$wrapper_env" = "$ILE_ENV" ]; then ile_ok "ile-manage legge lo stesso file"; else ile_warn "ile-manage legge «${wrapper_env:-?}», il servizio «$ILE_ENV»"; fi
else
  ile_warn "$ILE_MANAGE assente"
fi
for key in MEDIA_ROOT PRIVATE_MEDIA_ROOT EMAIL_BACKEND NOTIFICATIONS_SEND_IMMEDIATELY DJANGO_ALLOWED_HOSTS; do
  ile_info "$key=$(ile_env_get "$key")"
done
for key in DJANGO_SECRET_KEY IP_HASH_SALT EMAIL_HOST EMAIL_HOST_USER EMAIL_HOST_PASSWORD; do
  ile_info "$key: $(ile_env_is_set "$key")"
done

section "codice e media"
if [ -d "$ILE_APP_DIR/.git" ]; then
  ile_info "checkout: $ILE_APP_DIR $(git -C "$ILE_APP_DIR" describe --tags --always 2>/dev/null || echo '?') $(git -C "$ILE_APP_DIR" rev-parse --short=12 HEAD 2>/dev/null || echo '?')"
else
  ile_warn "nessun checkout git in $ILE_APP_DIR"
fi
if [ -x "$ILE_VENV/bin/python" ]; then ile_ok "venv: $ILE_VENV"; else ile_warn "venv assente: $ILE_VENV"; fi
ILE_MEDIA=${ILE_MEDIA:-$(ile_env_get MEDIA_ROOT)}
ILE_PRIVATE=${ILE_PRIVATE:-$(ile_env_get PRIVATE_MEDIA_ROOT)}
for d in "$ILE_MEDIA" "$ILE_PRIVATE"; do
  if [ -z "$d" ]; then
    ile_warn "MEDIA_ROOT o PRIVATE_MEDIA_ROOT assente nel file d'ambiente (l'applicazione usa allora una cartella del checkout)"
  elif ! ile_in_scope "$d/"; then
    ile_warn "$d: non è un percorso ILE"
  elif [ -d "$d" ]; then
    ile_info "$d: $(stat -c '%U:%G %a' "$d"), $(du -sh "$d" 2>/dev/null | cut -f1), $(find "$d" -type f | wc -l) file"
  else
    ile_warn "$d: assente"
  fi
done
df -h "$ILE_MEDIA" "$ILE_PRIVATE" 2>/dev/null | awk 'NR==1 || !seen[$0]++' || true

section "nginx: soli NOMI dei file del sito ILE"
for f in /etc/nginx/sites-available/italylegalentry* /etc/nginx/sites-enabled/italylegalentry*; do
  if [ -e "$f" ]; then ile_info "$f"; fi
done
ile_info "(nessun altro file nginx letto)"

section "strumenti di backup"
for t in gpg pg_dump psql tar sha256sum rsync openssl curl; do
  if command -v "$t" >/dev/null 2>&1; then ile_ok "$t"; else ile_warn "$t assente"; fi
done
if command -v pg_dump >/dev/null 2>&1; then ile_info "$(pg_dump --version)"; fi
for f in /usr/local/sbin/ile-backup /etc/italylegalentry/backup-recipient.asc /etc/italylegalentry/backup-offsite /etc/italylegalentry/pgpass /srv/italylegalentry/db-ca.crt; do
  if [ -e "$f" ]; then ile_info "presente: $f ($(stat -c '%U:%G %a' "$f"))"; else ile_info "assente:  $f"; fi
done
if [ -d "$ILE_BACKUP_DIR" ]; then
  ile_info "$ILE_BACKUP_DIR: $(stat -c '%U:%G %a' "$ILE_BACKUP_DIR"), set: $(find "$ILE_BACKUP_DIR" -maxdepth 1 -name 'SHA256SUMS-*' | wc -l), ultimo: $(find "$ILE_BACKUP_DIR" -maxdepth 1 -name 'SHA256SUMS-*' -printf '%f\n' | sort | tail -n 1)"
else
  ile_info "assente:  $ILE_BACKUP_DIR"
fi

section "database (da DATABASE_URL, senza credenziali)"
if (ile_db_parse) >/dev/null 2>&1; then
  ile_db_parse
  ile_info "tipo=$DB_KIND host=$DB_HOST porta=$DB_PORT database=$DB_NAME utente=$DB_USER"
  ile_info "sslmode=${DB_SSLMODE:-(assente: libpq usa prefer)} sslrootcert=${DB_SSLROOTCERT:-(assente)}"
  if [ "$DB_KIND" = managed ] && [ "$DB_SSLMODE" != verify-full ]; then ile_warn "cluster gestito senza verify-full: vedere ile-ops-pgtls.sh"; fi
else
  ile_warn "DATABASE_URL non letto (forma user@host/database non trovata; il valore non è stampato)"
fi

section "applicazione (ile-manage, sola lettura)"
ile_py '
from django.conf import settings as s
from django.db import connection as c
from django.db.models import Count, Min
from django.contrib.sessions.models import Session
from django.utils import timezone as tz
from notifications.models import EmailOutbox as E
c.ensure_connection()
print("ILEOPS db: server_version", c.connection.info.server_version, "ssl_in_use", c.connection.pgconn.ssl_in_use)
print("ILEOPS media: MEDIA_ROOT", s.MEDIA_ROOT, "PRIVATE_MEDIA_ROOT", s.PRIVATE_MEDIA_ROOT)
print("ILEOPS posta: NOTIFICATIONS_SEND_IMMEDIATELY", s.NOTIFICATIONS_SEND_IMMEDIATELY, "EMAIL_BACKEND", s.EMAIL_BACKEND)
for row in E.objects.values("status").annotate(n=Count("id"), oldest=Min("created_at")).order_by("status"):
    print("ILEOPS posta:", row["status"], row["n"], "dal", row["oldest"])
print("ILEOPS posta: inviabili (queued+failed, tentativi<5)", E.objects.filter(status__in=["queued", "failed"], attempts__lt=5).count())
print("ILEOPS sessioni scadute (clearsessions)", Session.objects.filter(expire_date__lt=tz.now()).count())
' || ile_warn "ile-manage shell non ha risposto"

section "purge: conteggi dai dry-run dei comandi (nulla viene cancellato)"
ile_manage documents_purge_expired 2>&1 | grep -v '^$' || true
ile_manage purge_expired_submissions 2>&1 | grep -v '^$' || true
ile_manage purge_orientation_sessions --dry-run 2>&1 | grep -v '^$' || true
ile_manage notifications_scan_deadlines --dry-run 2>&1 | tail -n 3 || true

section "calendario systemd"
if systemd-analyze calendar '*-*-* 06:15:00 Europe/Rome' >/dev/null 2>&1; then ile_ok "fuso Europe/Rome accettato"; else ile_warn "Europe/Rome rifiutato: i timer vanno espressi in UTC"; fi
ile_info ""
ile_info "fine dell'inventario: nulla è stato modificato"
