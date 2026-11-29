#!/usr/bin/env bash
# ile-ops-monitor.sh - local health check of Italy Legal Entry, for a systemd timer (README, passo 8).
#
# Usage:  sudo bash ile-ops-monitor.sh [--domain NAME] [--socket PATH]
#   --domain  the Host header /healthz/ needs (default: ILE_DOMAIN, else the first host of DJANGO_ALLOWED_HOSTS)
#   --socket  Gunicorn's socket (default: what italylegalentry.socket listens on, else /run/italylegalentry.sock)
#
# READ-ONLY. Exit code only, silent when all is well:
#   0  /healthz/ answers 200 through the socket and no other ILE unit has failed
#   1  /healthz/ does not answer 200 (one line on stderr: the HTTP code)
#   2  /healthz/ is fine but an ILE unit has failed (one line on stderr: how many)
# Installed by «ile-ops-timers.sh install monitor», a failure shows in `systemctl --failed`. An external uptime
# monitor of https://<domain>/healthz/ is the owner's choice and is not configured here.
set -euo pipefail
. "$(dirname -- "$(readlink -f -- "$0")")/ile-ops-lib.sh"

SOCK=""
while [ $# -gt 0 ]; do
  case "$1" in
    --domain) ILE_DOMAIN=${2:?--domain NAME}; shift ;;
    --socket) SOCK=${2:?--socket PATH}; shift ;;
    -h|--help) sed -n '2,14p' "$0"; exit 0 ;;
    *) echo "ile-ops-monitor: unknown argument: $1" >&2; exit 64 ;;
  esac
  shift
done
if [ -z "${ILE_DOMAIN:-}" ]; then ile_detect_env; ile_detect_domain; fi
if [ -z "$SOCK" ]; then
  SOCK=$(systemctl show -p Listen --value "$ILE_SOCKET_UNIT" 2>/dev/null | awk '{print $1}')
  SOCK=${SOCK:-/run/italylegalentry.sock}
fi
case "$SOCK" in /run/italylegalentry*) ;; *) echo "ile-ops-monitor: not an ILE socket: $SOCK" >&2; exit 64 ;; esac

code=$(curl -sS -o /dev/null -w '%{http_code}' --max-time 10 --unix-socket "$SOCK" \
  -H "Host: $ILE_DOMAIN" -H "X-Forwarded-Proto: https" http://localhost/healthz/ 2>/dev/null || true)
if [ "$code" != 200 ]; then
  echo "ile-ops-monitor: /healthz/ answered ${code:-nothing} (expected 200)" >&2
  exit 1
fi
failed=$(systemctl list-units --failed 'italylegalentry*' --no-legend --plain --no-pager 2>/dev/null | grep -vc '^italylegalentry-monitor\.service' || true)
if [ "$failed" != 0 ]; then
  echo "ile-ops-monitor: $failed ILE unit(s) failed (systemctl --failed)" >&2
  exit 2
fi
exit 0
