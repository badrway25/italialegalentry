#!/usr/bin/env bash
# ile-ops-pgtls.sh - TLS between Italy Legal Entry and PostgreSQL (README, passo 2; runbook step 6).
#
# Usage:
#   sudo bash ile-ops-pgtls.sh status                 # read-only: sslmode/sslrootcert as written, and as the app runs
#   sudo bash ile-ops-pgtls.sh probe [--ca FILE]      # read-only: the three psql probes (managed database only)
#   sudo bash ile-ops-pgtls.sh install-ca FILE [--apply]   # the cluster's CA to /srv/italylegalentry/db-ca.crt
#   sudo bash ile-ops-pgtls.sh set-verify-full [--apply]   # DATABASE_URL gets ?sslmode=verify-full&sslrootcert=...
#
# The probes, psql -w with no password file: nothing secret is sent or printed.
#   1 wrong name, right CA  -> must fail on the certificate's name   (the name is checked)
#   2 right name, system CA -> should fail «certificate verify failed» (the CA file is what is trusted)
#   3 right name, right CA  -> must reach the password step («no password supplied»); with
#                              /etc/italylegalentry/pgpass present, a 4th probe signs in and runs «select 1»
# set-verify-full runs only if probes 1 and 3 pass; it keeps a root-only copy of the environment file, changes the
# one DATABASE_URL line (checked: exactly one line differs) and prints the restart the OWNER then runs. It never
# restarts anything, and never prints the URL.
set -euo pipefail
. "$(dirname -- "$(readlink -f -- "$0")")/ile-ops-lib.sh"

usage() { sed -n '2,18p' "$0"; }
DB_CA=/srv/italylegalentry/db-ca.crt
SYSTEM_CA=/etc/ssl/certs/ca-certificates.crt
PGPASS_FILE=/etc/italylegalentry/pgpass
ACTION=${1:-status}
[ $# -eq 0 ] || shift
CA_ARG="" FILE_ARG=""
while [ $# -gt 0 ]; do
  case "$1" in
    --apply) ILE_APPLY=1 ;;
    --ca) CA_ARG=${2:?--ca FILE}; shift ;;
    -h|--help) usage; exit 0 ;;
    -*) ile_die "unknown option: $1" ;;
    *) FILE_ARG=$1 ;;
  esac
  shift
done
case "$ACTION" in -h|--help) usage; exit 0 ;; esac
ile_require_root
ile_detect_env
ile_db_parse

show_target() {
  ile_info "DATABASE_URL (senza credenziali): tipo=$DB_KIND host=$DB_HOST porta=$DB_PORT database=$DB_NAME utente=$DB_USER"
  ile_info "  sslmode=${DB_SSLMODE:-(assente: prefer)} sslrootcert=${DB_SSLROOTCERT:-(assente)}"
  if [ -n "$DB_SSLROOTCERT" ]; then
    if [ -f "$DB_SSLROOTCERT" ]; then ile_ok "$DB_SSLROOTCERT presente"; else ile_fail "$DB_SSLROOTCERT assente"; fi
  fi
}

# One probe: psql without any password (-w, empty password file), its error matched against what is expected.
probe_one() {  # $1 label, $2 conninfo, $3 regex of the expected outcome, $4 PGPASSFILE
  local out
  out=$(env -u PGPASSWORD PGPASSFILE="$4" PGCONNECT_TIMEOUT=5 psql -w -X -tA -c 'select 1' "$2" 2>&1 || true)
  if printf '%s\n' "$out" | grep -qE "$3"; then
    ile_ok "$1"
    return 0
  fi
  ile_fail "$1 - got: $(printf '%s' "$out" | head -n 1 | cut -c1-160)"
  return 1
}

PROBE_FAILED=0
run_probes() {  # $1 CA file
  local ca=$1 ip base
  [ "$DB_KIND" = managed ] || { ile_info "database locale ($DB_HOST): il runbook non tratta il TLS su loopback, nessuna prova"; return 0; }
  ile_require_tools psql getent openssl
  [ -f "$ca" ] || ile_die "no CA file at $ca (install-ca, or --ca FILE)"
  ile_info "CA: $ca - $(openssl x509 -in "$ca" -noout -subject -enddate | paste -sd' ')"
  ip=$(getent ahostsv4 "$DB_HOST" | awk 'NR==1{print $1}')
  [ -n "$ip" ] || ile_die "$DB_HOST does not resolve"
  base="port=$DB_PORT dbname=$DB_NAME user=$DB_USER sslmode=verify-full"
  probe_one "1 nome errato: rifiutato sul nome del certificato" \
    "host=wrong-name.invalid hostaddr=$ip $base sslrootcert=$ca" 'does not match host name|certificate.*name' /dev/null || PROBE_FAILED=1
  if probe_one "2 CA di sistema: certificato non riconosciuto" \
    "host=$DB_HOST $base sslrootcert=$SYSTEM_CA" 'certificate verify failed|unable to get local issuer' /dev/null; then :; else
    ile_warn "2: the system bundle also trusts the cluster: verify-full still holds, the CA file is not what decides"
  fi
  probe_one "3 nome e CA giusti: si arriva alla password" \
    "host=$DB_HOST $base sslrootcert=$ca" 'no password supplied|fe_sendauth|password authentication' /dev/null || PROBE_FAILED=1
  if [ -f "$PGPASS_FILE" ]; then
    probe_one "4 con $PGPASS_FILE: accesso e select 1" "host=$DB_HOST $base sslrootcert=$ca" '^1$' "$PGPASS_FILE" || PROBE_FAILED=1
  fi
}

apply_set_verify_full() {
  local ts copy tmp changed
  ts=$(ile_ts)
  copy="$ILE_ENV.pre-ops01-$ts"
  cp -p -- "$ILE_ENV" "$copy"
  chmod 0600 "$copy"
  tmp=$(mktemp "$ILE_ENV.ile-ops.XXXXXX")
  ile_url_verify_full "$DB_CA" <"$ILE_ENV" >"$tmp"
  changed=$(diff -- "$ILE_ENV" "$tmp" | grep -c '^>' || true)
  if [ "$changed" != 1 ] || [ "$(wc -l <"$ILE_ENV")" != "$(wc -l <"$tmp")" ]; then
    rm -f -- "$tmp"
    ile_die "the rewrite would change $changed line(s), not 1: nothing changed"
  fi
  chown --reference="$ILE_ENV" -- "$tmp"
  chmod --reference="$ILE_ENV" -- "$tmp"
  mv -f -- "$tmp" "$ILE_ENV"
  ile_db_parse
  ile_ok "DATABASE_URL: sslmode=$DB_SSLMODE sslrootcert=$DB_SSLROOTCERT (copia precedente: $copy, root 0600)"
  ile_info "the timers and ile-manage read it at their next start; the running service at its restart (the owner):"
  ile_info "  sudo systemctl restart italylegalentry.service && sudo bash $0 status"
  ile_info "rollback: sudo install -m 0600 $copy $ILE_ENV && sudo systemctl restart italylegalentry.service"
}

case "$ACTION" in
  status)
    show_target
    ile_py 'from django.db import connection as c
o = c.settings_dict["OPTIONS"]
print("ILEOPS applicazione: sslmode", o.get("sslmode"), "sslrootcert", o.get("sslrootcert"))
c.ensure_connection()
print("ILEOPS applicazione: ssl_in_use", c.connection.pgconn.ssl_in_use)' || ile_warn "ile-manage shell non ha risposto" ;;
  probe)
    show_target
    run_probes "${CA_ARG:-${DB_SSLROOTCERT:-$DB_CA}}"
    [ "$PROBE_FAILED" = 0 ] || exit 1 ;;
  install-ca)
    [ -n "$FILE_ARG" ] && [ -f "$FILE_ARG" ] || ile_die "install-ca FILE (the CA certificate downloaded from the provider's panel)"
    ile_require_tools openssl
    openssl x509 -in "$FILE_ARG" -noout >/dev/null 2>&1 || ile_die "$FILE_ARG is not a PEM certificate"
    ile_info "certificato: $(openssl x509 -in "$FILE_ARG" -noout -subject -enddate | paste -sd' ')"
    if [ -f "$DB_CA" ]; then
      if cmp -s -- "$FILE_ARG" "$DB_CA"; then ile_ok "$DB_CA is already this certificate"; exit 0; fi
      ile_warn "$DB_CA exists and differs: a copy is kept"
      ile_do cp -p -- "$DB_CA" "$DB_CA.pre-ops01-$(ile_ts)"
    fi
    ile_do install -o root -g root -m 0644 -- "$FILE_ARG" "$DB_CA"
    [ "$ILE_APPLY" = 1 ] || ile_info "(dry-run: nothing installed; add --apply)" ;;
  set-verify-full)
    show_target
    [ "$DB_KIND" = managed ] || ile_die "local database: the runbook prescribes no TLS on loopback; nothing to change"
    if [ "$DB_SSLMODE" = verify-full ] && [ "$DB_SSLROOTCERT" = "$DB_CA" ]; then ile_ok "already verify-full with $DB_CA: nothing to do"; exit 0; fi
    [ "$(grep -cE '^[[:space:]]*DATABASE_URL[[:space:]]*=' "$ILE_ENV")" = 1 ] || ile_die "DATABASE_URL must appear exactly once in $ILE_ENV"
    run_probes "$DB_CA"
    [ "$PROBE_FAILED" = 0 ] || ile_die "the probes do not prove the CA and the name: nothing changed"
    ile_info "cambio previsto: sslmode da ${DB_SSLMODE:-(assente)} a verify-full, sslrootcert da ${DB_SSLROOTCERT:-(assente)} a $DB_CA"
    ile_do apply_set_verify_full
    [ "$ILE_APPLY" = 1 ] || ile_info "(dry-run: the environment file is unchanged; add --apply)" ;;
  *) usage; exit 2 ;;
esac
