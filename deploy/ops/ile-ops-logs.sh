#!/usr/bin/env bash
# ile-ops-logs.sh - READ-ONLY checks of the logs of Italy Legal Entry (README, passo 1; runbook step 13).
#
# Usage:  sudo bash ile-ops-logs.sh
#
# Prints findings and changes nothing - no option changes that. It reads: the ILE nginx site file (its log_format,
# access_log and error_log lines only), the ILE access log (a count of client addresses that are NOT masked),
# nginx's logrotate rule, journald's disk usage and retention settings, and the ILE units' journal (counts of
# error lines and of e-mail-shaped strings). nginx, logrotate and journald are shared by every site of this
# server: a change there is the owner's decision, made by hand - this script only reports.
# Exit 0 when every check passes, 1 when one does not.
set -euo pipefail
. "$(dirname -- "$(readlink -f -- "$0")")/ile-ops-lib.sh"

case "${1:-}" in
  -h|--help) sed -n '2,12p' "$0"; exit 0 ;;
  "") ;;
  *) ile_die "unknown argument: $1 (read-only script, no options)" ;;
esac
ile_require_root
FAILS=0
bad() { ile_fail "$*"; FAILS=$((FAILS + 1)); }

ile_info "== nginx: file del sito ILE"
SITE=""
for f in /etc/nginx/sites-enabled/italylegalentry* /etc/nginx/sites-available/italylegalentry*; do
  if [ -f "$f" ]; then SITE=$(readlink -f -- "$f"); break; fi
done
if [ -z "$SITE" ]; then
  bad "no italylegalentry* site file in sites-enabled or sites-available"
else
  ile_info "file: $SITE"
  grep -nE '^[[:space:]]*(log_format|access_log|error_log)\b' "$SITE" | sed 's/^/    /' || true
  if grep -qE 'log_format[[:space:]]+italylegalentry\b' "$SITE" && grep -qE 'access_log[^;]*[[:space:]]italylegalentry;' "$SITE"; then
    ile_ok "formato mascherato «italylegalentry» definito e usato (runbook step 11)"
  else
    bad "the access log does not use the masked format «italylegalentry» (runbook step 11)"
  fi
  if grep -A2 -E 'log_format[[:space:]]+italylegalentry\b' "$SITE" | grep -q '\$request_uri\|\$request '; then
    bad "the log format writes the query string (\$request or \$request_uri instead of \$uri)"
  fi
fi

ile_info "== nginx: indirizzi non mascherati nel log di accesso ILE"
ACCESS=/var/log/nginx/italylegalentry.access.log
if [ -n "$SITE" ]; then
  from_site=$(grep -oE 'access_log[[:space:]]+/var/log/nginx/italylegalentry[^[:space:];]*' "$SITE" | awk 'NR==1{print $2}')
  ACCESS=${from_site:-$ACCESS}
fi
if [ -f "$ACCESS" ]; then
  lines=$(wc -l <"$ACCESS")
  raw=$(awk '{print $1}' "$ACCESS" | grep -cvE '\.0$|::$|^-$' || true)
  ile_info "$ACCESS: $lines righe, $raw indirizzi non mascherati"
  if [ "$raw" = 0 ]; then ile_ok "nessun indirizzo in chiaro"; else bad "$raw lines carry an unmasked client address"; fi
else
  ile_warn "$ACCESS absent (no traffic yet, or another name)"
fi

ile_info "== logrotate (globale, sola lettura)"
if [ -f /etc/logrotate.d/nginx ]; then
  grep -nE '^[[:space:]]*(/|daily|weekly|monthly|rotate|maxage|compress)' /etc/logrotate.d/nginx | sed 's/^/    /' || true
  days=$(awk '/^[[:space:]]*rotate[[:space:]]+[0-9]+/{print $2; exit}' /etc/logrotate.d/nginx)
  if grep -qE '^[[:space:]]*daily' /etc/logrotate.d/nginx && [ "${days:-0}" -le 14 ] && [ "${days:-0}" -gt 0 ]; then
    ile_ok "rotazione giornaliera, $days file (runbook: 14 giorni)"
  else
    ile_warn "not daily with at most 14 files (rotate ${days:-?}): the retention of the tokens in paths is longer - owner's decision"
  fi
else
  ile_warn "/etc/logrotate.d/nginx absent"
fi

ile_info "== journald (globale, sola lettura)"
journalctl --disk-usage 2>/dev/null | sed 's/^/    /' || true
settings=$(systemd-analyze cat-config systemd/journald.conf 2>/dev/null | grep -E '^(Storage|SystemMaxUse|SystemKeepFree|MaxRetentionSec|MaxFileSec)=' || true)
if [ -n "$settings" ]; then printf '%s\n' "$settings" | sed 's/^/    /'; else ile_info "    nessuna impostazione esplicita: valori predefiniti di systemd (nessun limite di tempo)"; fi
printf '%s\n' "$settings" | grep -q '^MaxRetentionSec=' || ile_warn "no MaxRetentionSec: journald keeps lines until the disk limit - owner's policy (runbook step 13)"

ile_info "== journal delle unità ILE (conteggi)"
errors=$(journalctl -u "$ILE_SERVICE" --since -1h -o cat --no-pager 2>/dev/null | grep -cE '"level": "(ERROR|CRITICAL)"|\[(ERROR|CRITICAL)\]' || true)
if [ "$errors" = 0 ]; then ile_ok "errori dell'ultima ora: 0"; else bad "error lines in the last hour: $errors (sudo journalctl -u italylegalentry --since -1h -o cat)"; fi
emails=$(journalctl -u 'italylegalentry*' --since -24h -o cat --no-pager 2>/dev/null | grep -cE '[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+\.[A-Za-z]{2,}' || true)
if [ "$emails" = 0 ]; then ile_ok "righe con un indirizzo e-mail nelle ultime 24 h: 0"; else bad "lines with an e-mail-shaped string in 24 h: $emails (the count only; read them by hand)"; fi

ile_info ""
ile_info "controlli non superati: $FAILS (nulla è stato modificato)"
[ "$FAILS" = 0 ]
