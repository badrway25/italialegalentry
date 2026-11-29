#!/usr/bin/env bash
# ile-ops-timers.sh - the scheduled jobs of Italy Legal Entry, ONE approved job at a time (README, passi 4-9).
#
# Usage:
#   sudo bash ile-ops-timers.sh status                 # read-only: ILE timers, last result, failed ILE units
#   sudo bash ile-ops-timers.sh list                   # read-only: the jobs this script knows (runbook step 10)
#   sudo bash ile-ops-timers.sh install JOB [--apply]  # writes italylegalentry-JOB.{service,timer}, enables that timer
#   sudo bash ile-ops-timers.sh remove JOB [--apply]   # disables that timer and deletes its two unit files
#   options of install backup:  --recipient FILE (default /etc/italylegalentry/backup-recipient.asc)
#                               --dest DIR       (default /var/backups/italylegalentry)
#   options of install monitor: --domain NAME    (default: first host of DJANGO_ALLOWED_HOSTS)
#
# Without --apply nothing changes: the unit files are printed and so are the systemctl commands. Never a wildcard
# start of timers: a unit file is installed only for a job the owner approved, and removed - not merely disabled -
# when he withdraws it, because the runbook's «start again» starts every installed italylegalentry-*.timer.
# The units are the runbook's (step 10), with EnvironmentFile= and ReadWritePaths= taken from this server.
set -euo pipefail
KIT_DIR=$(dirname -- "$(readlink -f -- "$0")")
. "$KIT_DIR/ile-ops-lib.sh"

usage() { sed -n '2,17p' "$0"; }

# The catalogue: the runbook's seven jobs (step 10, JOBS), the nightly backup and the local health check.
job_spec() {
  JOB_KIND=manage JOB_DELAY=60
  case "$1" in
    send-queued-emails)             JOB_CAL='*:0/2';                       JOB_CMD='send_queued_emails --limit 100' ;;
    notifications-scan-deadlines)   JOB_CAL='*-*-* 06:15:00 Europe/Rome';  JOB_CMD='notifications_scan_deadlines' ;;
    documents-refresh-requirements) JOB_CAL='*-*-* 02:40:00 Europe/Rome';  JOB_CMD='documents_refresh_requirements' ;;
    documents-purge-expired)        JOB_CAL='*-*-* 03:10:00 Europe/Rome';  JOB_CMD='documents_purge_expired --apply' ;;
    purge-expired-submissions)      JOB_CAL='*-*-* 03:20:00 Europe/Rome';  JOB_CMD='purge_expired_submissions --apply' ;;
    purge-orientation-sessions)     JOB_CAL='*-*-* 03:30:00 Europe/Rome';  JOB_CMD='purge_orientation_sessions' ;;
    clearsessions)                  JOB_CAL='*-*-* 03:40:00 Europe/Rome';  JOB_CMD='clearsessions' ;;
    backup)  JOB_KIND=backup  JOB_DELAY=300; JOB_CAL='*-*-* 01:30:00 Europe/Rome'; JOB_CMD='ile-ops-backup.sh' ;;
    monitor) JOB_KIND=monitor JOB_DELAY=30;  JOB_CAL='*:0/5';                      JOB_CMD='ile-ops-monitor.sh' ;;
    *) ile_die "unknown job «$1»: see «list»" ;;
  esac
}
ALL_JOBS="send-queued-emails notifications-scan-deadlines documents-refresh-requirements documents-purge-expired
purge-expired-submissions purge-orientation-sessions clearsessions backup monitor"

ACTION=${1:-}
[ -n "$ACTION" ] || { usage; exit 2; }
shift
JOB="" RECIPIENT_FILE=/etc/italylegalentry/backup-recipient.asc DEST=$ILE_BACKUP_DIR
while [ $# -gt 0 ]; do
  case "$1" in
    --apply) ILE_APPLY=1 ;;
    --recipient) RECIPIENT_FILE=${2:?--recipient FILE}; shift ;;
    --dest) DEST=${2:?--dest DIR}; shift ;;
    --domain) ILE_DOMAIN=${2:?--domain NAME}; shift ;;
    -h|--help) usage; exit 0 ;;
    -*) ile_die "unknown option: $1" ;;
    *) [ -z "$JOB" ] || ile_die "one job at a time"; JOB=$1 ;;
  esac
  shift
done

# The kit runs from a root-owned directory under /srv/italylegalentry (the checkout), never from a home directory:
# a unit runs these files as root every night.
check_kit_dir() {
  case "$KIT_DIR" in /srv/italylegalentry/*) ;; *) ile_die "the kit must run from /srv/italylegalentry/... for a timer (it is in $KIT_DIR)" ;; esac
  local f
  for f in "$KIT_DIR" "$KIT_DIR/ile-ops-lib.sh" "$KIT_DIR/$JOB_CMD"; do
    [ "$(stat -c '%U' "$f")" = root ] || ile_die "$f is not owned by root"
    [ $(( 0$(stat -c '%a' "$f") & 022 )) -eq 0 ] || ile_die "$f is writable by group or others"
  done
}

write_manage_units() {  # $1 service path, $2 job
  ile_write_file "$1" 0644 <<EOF
[Unit]
Description=Italy Legal Entry job - $JOB_CMD
After=network.target postgresql.service

[Service]
Type=oneshot
User=italylegalentry
Group=italylegalentry
WorkingDirectory=$ILE_APP_DIR
EnvironmentFile=$ILE_ENV
Environment=DJANGO_SETTINGS_MODULE=config.settings.prod PYTHONDONTWRITEBYTECODE=1
ExecStart=$ILE_VENV/bin/python manage.py $JOB_CMD
Nice=10
TimeoutStartSec=30min
UMask=0027
NoNewPrivileges=yes
PrivateTmp=yes
PrivateDevices=yes
ProtectSystem=strict
ReadWritePaths=$ILE_MEDIA $ILE_PRIVATE
ProtectHome=yes
ProtectKernelTunables=yes
ProtectKernelModules=yes
ProtectControlGroups=yes
RestrictSUIDSGID=yes
LockPersonality=yes
RestrictAddressFamilies=AF_UNIX AF_INET AF_INET6
EOF
}

write_backup_unit() {  # $1 service path
  ile_write_file "$1" 0644 <<EOF
[Unit]
Description=Italy Legal Entry - encrypted backup (deploy/ops/ile-ops-backup.sh)
After=postgresql.service

[Service]
Type=oneshot
Environment=ILE_ENV=$ILE_ENV ILE_MEDIA=$ILE_MEDIA ILE_PRIVATE=$ILE_PRIVATE
ExecStart=$KIT_DIR/ile-ops-backup.sh --apply --recipient $RECIPIENT_FILE --dest $DEST
Nice=10
IOSchedulingClass=idle
TimeoutStartSec=3h
PrivateTmp=yes
NoNewPrivileges=yes
ProtectSystem=strict
ReadWritePaths=$DEST
EOF
}

write_monitor_unit() {  # $1 service path
  ile_write_file "$1" 0644 <<EOF
[Unit]
Description=Italy Legal Entry - local health check (deploy/ops/ile-ops-monitor.sh)

[Service]
Type=oneshot
ExecStart=$KIT_DIR/ile-ops-monitor.sh --domain $ILE_DOMAIN --socket $SOCK
TimeoutStartSec=60
PrivateTmp=yes
NoNewPrivileges=yes
ProtectSystem=strict
ProtectHome=yes
EOF
}

write_timer() {  # $1 timer path
  ile_write_file "$1" 0644 <<EOF
[Unit]
Description=Schedule of italylegalentry-$JOB

[Timer]
OnCalendar=$JOB_CAL
Persistent=true
RandomizedDelaySec=$JOB_DELAY

[Install]
WantedBy=timers.target
EOF
}

# What the job will act on, before it is scheduled: the counts its own dry-run gives.
preview() {
  case "$JOB" in
    send-queued-emails)
      ile_py 'from notifications.models import EmailOutbox as E
print("ILEOPS e-mail che il primo giro inizierà a inviare (100 ogni 2 minuti):", E.objects.filter(status__in=["queued", "failed"], attempts__lt=5).count())' ;;
    notifications-scan-deadlines) ile_manage notifications_scan_deadlines --dry-run | tail -n 1 ;;
    documents-purge-expired) ile_manage documents_purge_expired ;;
    purge-expired-submissions) ile_manage purge_expired_submissions ;;
    purge-orientation-sessions) ile_manage purge_orientation_sessions --dry-run ;;
    clearsessions)
      ile_py 'from django.contrib.sessions.models import Session; from django.utils import timezone as tz
print("ILEOPS sessioni scadute da rimuovere:", Session.objects.filter(expire_date__lt=tz.now()).count())' ;;
    *) : ;;
  esac
}

do_install() {
  job_spec "$JOB"
  local svc="$ILE_UNIT_DIR/italylegalentry-$JOB.service" tmr="$ILE_UNIT_DIR/italylegalentry-$JOB.timer"
  ile_detect_env
  [ ! -e "$svc" ] && [ ! -e "$tmr" ] || ile_die "italylegalentry-$JOB is already installed: «remove $JOB» first"
  systemd-analyze calendar "$JOB_CAL" >/dev/null 2>&1 || ile_die "systemd refuses OnCalendar=$JOB_CAL (Europe/Rome unknown?): README, «da verificare»"
  case "$JOB_KIND" in
    manage)
      ile_detect_media
      [ -x "$ILE_VENV/bin/python" ] && [ -f "$ILE_APP_DIR/manage.py" ] || ile_die "no $ILE_VENV or $ILE_APP_DIR/manage.py"
      local served
      served=$(systemctl show -p ReadWritePaths --value "$ILE_SERVICE" 2>/dev/null | tr ' ' '\n' | sort | paste -sd' ')
      if [ -n "$served" ] && [ "$served" != "$(printf '%s\n' "$ILE_MEDIA" "$ILE_PRIVATE" | sort | paste -sd' ')" ]; then
        ile_die "inconsistent: the service may write «$served», the application writes «$ILE_MEDIA $ILE_PRIVATE» ($ILE_ENV) - the owner resolves it before any job is scheduled"
      fi
      ile_info "anteprima (dry-run del comando):"
      preview | sed 's/^/    /'
      write_manage_units "$svc" ;;
    backup)
      check_kit_dir
      ile_detect_media
      ile_in_scope "$DEST/" || ile_die "--dest must be an ILE path: $DEST"
      [ -s "$RECIPIENT_FILE" ] || ile_die "no public key at $RECIPIENT_FILE"
      ile_info "prima di attivarlo: «sudo bash $KIT_DIR/ile-ops-backup.sh» (dry-run) deve terminare senza STOP"
      write_backup_unit "$svc" ;;
    monitor)
      check_kit_dir
      ile_detect_domain
      SOCK=$(systemctl show -p Listen --value "$ILE_SOCKET_UNIT" 2>/dev/null | awk '{print $1}')
      SOCK=${SOCK:-/run/italylegalentry.sock}
      write_monitor_unit "$svc" ;;
  esac
  write_timer "$tmr"
  ile_do systemd-analyze verify "$svc" "$tmr"
  ile_do systemctl daemon-reload
  ile_do systemctl enable --now "italylegalentry-$JOB.timer"
  ile_do systemctl list-timers "italylegalentry-$JOB.timer" --no-pager
}

do_remove() {
  job_spec "$JOB"
  local svc="$ILE_UNIT_DIR/italylegalentry-$JOB.service" tmr="$ILE_UNIT_DIR/italylegalentry-$JOB.timer" f n=0
  for f in "$tmr" "$svc"; do
    if [ -e "$f" ]; then ile_info "da rimuovere: $f"; n=$((n + 1)); fi
  done
  ile_info "file da rimuovere: $n"
  [ "$n" -gt 0 ] || { ile_info "italylegalentry-$JOB is not installed: nothing to do"; return 0; }
  if systemctl is-active --quiet "italylegalentry-$JOB.service"; then
    ile_die "italylegalentry-$JOB.service is running now: wait for it to finish, then remove"
  fi
  ile_do systemctl disable --now "italylegalentry-$JOB.timer"
  ile_do rm -f -- "$tmr" "$svc"
  ile_do systemctl daemon-reload
  ile_do systemctl reset-failed "italylegalentry-$JOB.service"
}

do_status() {
  systemctl list-timers --all 'italylegalentry-*' --no-pager || true
  local t name
  for t in $(systemctl list-unit-files 'italylegalentry-*.timer' --no-legend --no-pager | awk '{print $1}'); do
    name=${t%.timer}
    ile_info "$name: timer $(systemctl is-enabled "$t" 2>/dev/null || true)/$(systemctl is-active "$t" 2>/dev/null || true), ultimo esito $(systemctl show -p Result --value "$name.service")"
    journalctl -u "$name.service" -n 2 -o cat --no-pager 2>/dev/null | sed 's/^/    /' || true
  done
  ile_info "unità ILE fallite: $(systemctl list-units --failed 'italylegalentry*' --no-legend --plain --no-pager | grep -c . || true)"
}

case "$ACTION" in
  -h|--help) usage ;;
  list)
    for j in $ALL_JOBS; do job_spec "$j"; printf '%-32s %-28s %s\n' "$j" "$JOB_CAL" "$JOB_CMD"; done ;;
  status) ile_require_root; do_status ;;
  install) [ -n "$JOB" ] || ile_die "install JOB"; ile_require_root; do_install ;;
  remove) [ -n "$JOB" ] || ile_die "remove JOB"; ile_require_root; do_remove ;;
  *) usage; exit 2 ;;
esac
[ "$ILE_APPLY" = 1 ] || [ "$ACTION" = status ] || [ "$ACTION" = list ] || ile_info "(dry-run: nothing changed; add --apply)"
