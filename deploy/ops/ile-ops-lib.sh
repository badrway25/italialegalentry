# shellcheck shell=bash
# ile-ops-lib.sh - shared functions of the Italy Legal Entry operations kit (deploy/ops/README.md).
# Sourced by every ile-ops-*.sh script; never run on its own. Changes nothing by itself.
#
# The guard: ILE_APPLY is 0 unless a script saw --apply. Every command that changes something runs through
# ile_do (one command) or ile_write_file (one file); every multi-step change lives in a function named apply_*,
# called only as `ile_do apply_...`. Without --apply they print what they would do and return 0.
#
# Scope: Italy Legal Entry only. Every path a script touches must pass ile_in_scope. Nothing here reloads or
# restarts nginx or PostgreSQL, edits global configuration, or installs a package.
#
# Overridable through the environment (the runbook and the server may differ - README, «Valori»):
#   ILE_ENV         environment file            (default: the one italylegalentry.service reads)
#   ILE_MEDIA       public media directory      (default: MEDIA_ROOT of the environment file)
#   ILE_PRIVATE     private documents directory (default: PRIVATE_MEDIA_ROOT of the environment file)
#   ILE_DOMAIN      host name for /healthz/     (default: first entry of DJANGO_ALLOWED_HOSTS)
#   ILE_BACKUP_DIR  local backup directory      (default: /var/backups/italylegalentry)
#   ILE_MANAGE      management wrapper          (default: /usr/local/sbin/ile-manage)

ILE_APPLY=0   # never inherited from the environment: only a script's own --apply sets it
ILE_MANAGE=${ILE_MANAGE:-/usr/local/sbin/ile-manage}
ILE_BACKUP_DIR=${ILE_BACKUP_DIR:-/var/backups/italylegalentry}
ILE_APP_DIR=/srv/italylegalentry/app
ILE_VENV=/srv/italylegalentry/venv
ILE_SERVICE=italylegalentry.service
ILE_SOCKET_UNIT=italylegalentry.socket
ILE_UNIT_DIR=/etc/systemd/system

ile_info() { printf '%s\n' "$*"; }
ile_ok() { printf 'OK    %s\n' "$*"; }
ile_warn() { printf 'WARN  %s\n' "$*"; }
ile_fail() { printf 'FAIL  %s\n' "$*"; }
ile_die() { printf 'STOP  %s\n' "$*" >&2; exit 1; }

# The guard. One command, run only with --apply; otherwise printed, quoted as the shell would read it.
ile_do() {
  if [ "${ILE_APPLY}" = 1 ]; then
    "$@"
  else
    printf 'DRY-RUN would run:'
    printf ' %q' "$@"
    printf '\n'
  fi
}

# The guard for a file: content on stdin, written atomically with the given mode, root-owned. Dry-run prints it.
ile_write_file() {  # $1 path, $2 mode
  local target=$1 mode=$2 tmp
  ile_in_scope "$target" || ile_die "refusing to write outside the ILE paths: $target"
  if [ "${ILE_APPLY}" = 1 ]; then
    tmp=$(mktemp "$target.ile-ops.XXXXXX")
    cat >"$tmp"
    chmod "$mode" "$tmp"
    chown root:root "$tmp"
    mv -f -- "$tmp" "$target"
    ile_info "written: $target ($mode)"
  else
    ile_info "DRY-RUN would write $target (mode $mode):"
    sed 's/^/    | /'
  fi
}

ile_require_root() {
  [ "$(id -u)" -eq 0 ] || ile_die "run it with sudo (it reads the root-only environment file)"
}

# Missing tools are reported with the command that would install them; nothing is installed here.
ile_require_tools() {
  local missing=() pkgs=() t
  for t in "$@"; do
    command -v "$t" >/dev/null 2>&1 && continue
    missing+=("$t")
    case "$t" in
      gpg) pkgs+=(gnupg) ;;
      pg_dump|psql|pg_restore|createdb|dropdb) pkgs+=(postgresql-client) ;;
      sha256sum|stat|du|df) pkgs+=(coreutils) ;;
      *) pkgs+=("$t") ;;
    esac
  done
  if [ "${#missing[@]}" -gt 0 ]; then
    printf 'STOP  missing: %s\n' "${missing[*]}" >&2
    printf '      the owner decides; the command would be: sudo apt-get install %s\n' "$(printf '%s\n' "${pkgs[@]}" | sort -u | tr '\n' ' ')" >&2
    exit 3
  fi
}

# A path belongs to Italy Legal Entry. The runbook's names and the ones the owner reports for this server.
ile_in_scope() {
  case "$1" in
    *..*) return 1 ;;
    /srv/italylegalentry/*|/var/lib/italylegalentry/*|/etc/italylegalentry/*|/etc/italylegalentry.env*) return 0 ;;
    /var/backups/italylegalentry|/var/backups/italylegalentry/*) return 0 ;;
    /etc/systemd/system/italylegalentry-*.service|/etc/systemd/system/italylegalentry-*.timer) return 0 ;;
    *) return 1 ;;
  esac
}

# The environment file: ILE_ENV, else what the service reads, else the runbook's then the server's name.
ile_detect_env() {
  local from_unit candidate
  if [ -n "${ILE_ENV:-}" ]; then
    :
  else
    from_unit=$(systemctl show -p EnvironmentFiles --value "$ILE_SERVICE" 2>/dev/null | awk 'NR==1{print $1}')
    if [ -n "$from_unit" ]; then
      ILE_ENV=$from_unit
    else
      for candidate in /etc/italylegalentry/italylegalentry.env /etc/italylegalentry.env; do
        if [ -f "$candidate" ]; then ILE_ENV=$candidate; break; fi
      done
    fi
  fi
  [ -n "${ILE_ENV:-}" ] || ile_die "no environment file found: set ILE_ENV=<path>"
  ile_in_scope "$ILE_ENV" || ile_die "the environment file is not an ILE path: $ILE_ENV"
  [ -f "$ILE_ENV" ] || ile_die "environment file missing: $ILE_ENV"
}

# One NON-SECRET value of the environment file, one level of quotes removed. Secrets are refused.
ile_env_get() {
  case "$1" in
    *PASSWORD*|*SECRET*|*SALT*|*KEY*|*TOKEN*|DATABASE_URL) ile_die "ile_env_get never reads a secret ($1)" ;;
  esac
  sed -n "s/^[[:space:]]*$1[[:space:]]*=[[:space:]]*//p" "$ILE_ENV" | tail -n 1 | sed -e 's/[[:space:]]*$//' -e "s/^[\"']//" -e "s/[\"']\$//"
}

# Whether a key of the environment file has a value: prints «impostata» or «VUOTA», never the value.
ile_env_is_set() {
  awk -v k="$1" -F= '$1 == k { v = substr($0, length(k) + 2); gsub(/^["'"'"']|["'"'"']$/, "", v); s = (length(v) > 0) } END { print (s ? "impostata" : "VUOTA") }' "$ILE_ENV"
}

# The database target, read from DATABASE_URL WITHOUT the password: sed keeps only what follows the last «@»
# and the user name before the first «:». Sets DB_KIND (local|managed), DB_HOST, DB_PORT, DB_NAME, DB_USER,
# DB_SSLMODE, DB_SSLROOTCERT.
ile_db_parse() {
  local tail hostport query kv
  tail=$(sed -n -E "s#^[[:space:]]*DATABASE_URL[[:space:]]*=[[:space:]]*[\"']?[a-z0-9+]+://.*@([^/@[:space:]]*)/([^?\"'[:space:]]*)(\\?([^\"'[:space:]]*))?.*#\\1 \\2 \\4#p" "$ILE_ENV" | tail -n 1)
  [ -n "$tail" ] || ile_die "DATABASE_URL: no user@host/database found in $ILE_ENV (not printed)"
  read -r hostport DB_NAME query <<<"$tail"
  DB_USER=$(sed -n -E "s#^[[:space:]]*DATABASE_URL[[:space:]]*=[[:space:]]*[\"']?[a-z0-9+]+://([^:@/]*)[:@].*#\\1#p" "$ILE_ENV" | tail -n 1)
  case "$hostport" in
    \[*\]:*) DB_HOST=${hostport%%]:*}; DB_HOST=${DB_HOST#[}; DB_PORT=${hostport##*]:} ;;
    \[*\]) DB_HOST=${hostport#[}; DB_HOST=${DB_HOST%]}; DB_PORT=5432 ;;
    *:*) DB_HOST=${hostport%:*}; DB_PORT=${hostport##*:} ;;
    *) DB_HOST=$hostport; DB_PORT=5432 ;;
  esac
  DB_SSLMODE="" DB_SSLROOTCERT=""
  local IFS='&'
  for kv in ${query:-}; do
    case "$kv" in
      sslmode=*) DB_SSLMODE=${kv#sslmode=} ;;
      sslrootcert=*) DB_SSLROOTCERT=${kv#sslrootcert=} ;;
    esac
  done
  case "$DB_HOST" in
    ""|localhost|127.0.0.1|::1|/*) DB_KIND=local ;;
    *) DB_KIND=managed ;;
  esac
}

# The libpq connection string of the managed cluster, with the URL's own TLS options and nothing added (the app's
# behaviour): no password, libpq reads it from PGPASSFILE.
ile_db_conninfo() {
  printf 'host=%s port=%s dbname=%s user=%s' "$DB_HOST" "$DB_PORT" "$DB_NAME" "$DB_USER"
  if [ -n "$DB_SSLMODE" ]; then printf ' sslmode=%s' "$DB_SSLMODE"; fi
  if [ -n "$DB_SSLROOTCERT" ]; then printf ' sslrootcert=%s' "$DB_SSLROOTCERT"; fi
}

# Public and private media: ILE_MEDIA / ILE_PRIVATE, else the environment file. Both must be ILE paths.
ile_detect_media() {
  ILE_MEDIA=${ILE_MEDIA:-$(ile_env_get MEDIA_ROOT)}
  ILE_PRIVATE=${ILE_PRIVATE:-$(ile_env_get PRIVATE_MEDIA_ROOT)}
  [ -n "$ILE_MEDIA" ] || ile_die "MEDIA_ROOT not set in $ILE_ENV: set ILE_MEDIA=<path>"
  [ -n "$ILE_PRIVATE" ] || ile_die "PRIVATE_MEDIA_ROOT not set in $ILE_ENV: set ILE_PRIVATE=<path>"
  ILE_MEDIA=${ILE_MEDIA%/} ILE_PRIVATE=${ILE_PRIVATE%/}
  ile_in_scope "$ILE_MEDIA/" || ile_die "MEDIA_ROOT is not an ILE path: $ILE_MEDIA"
  ile_in_scope "$ILE_PRIVATE/" || ile_die "PRIVATE_MEDIA_ROOT is not an ILE path: $ILE_PRIVATE"
}

ile_detect_domain() {
  ILE_DOMAIN=${ILE_DOMAIN:-$(ile_env_get DJANGO_ALLOWED_HOSTS | cut -d, -f1 | tr -d '[:space:]')}
  [ -n "$ILE_DOMAIN" ] || ile_die "no host name: set ILE_DOMAIN=<domain>"
}

# A Django management command of ILE, through the project's wrapper (runbook step 5).
ile_manage() {
  [ -x "$ILE_MANAGE" ] || ile_die "$ILE_MANAGE not found (runbook step 5)"
  "$ILE_MANAGE" "$@"
}

# A read-only Python probe through `ile-manage shell -c`: only the lines it prints with the «ILEOPS » prefix.
ile_py() {
  ile_manage shell -c "$1" 2>/dev/null | sed -n 's/^ILEOPS //p'
}

# A run timestamp in the runbook's lower-case form.
ile_ts() { date -u +%Y%m%dt%H%M%Sz; }

# A throwaway directory (a GnuPG home, a scratch copy): created by mktemp under $TMPDIR, and removed only if its
# name is still the one mktemp gave it - a guard against removing anything else.
ile_mktemp_dir() { mktemp -d "${TMPDIR:-/tmp}/ile-ops.XXXXXXXX"; }   # same form on Linux and macOS
ile_tmp_rm() {
  case "${1:-}" in
    */ile-ops.????????) rm -rf -- "$1" ;;
    "") : ;;
    *) ile_die "refusing to remove $1: not a directory made by ile_mktemp_dir" ;;
  esac
}

# The environment file on stdin, the same on stdout with DATABASE_URL's sslmode and sslrootcert replaced by
# verify-full and $1; every other line, every other query parameter and the quotes kept. Prints nothing else.
ile_url_verify_full() {  # $1 CA path
  awk -v ca="$1" '
    /^[[:space:]]*DATABASE_URL[[:space:]]*=/ && !done {
      line = $0; q = ""
      if (match(line, /["'"'"'][[:space:]]*$/)) { q = substr(line, RSTART, 1); line = substr(line, 1, RSTART - 1) }
      n = index(line, "?")
      if (n) { base = substr(line, 1, n - 1); query = substr(line, n + 1) } else { base = line; query = "" }
      m = split(query, parts, "&"); out = ""
      for (i = 1; i <= m; i++) if (parts[i] != "" && parts[i] !~ /^(sslmode|sslrootcert)=/) out = out (out == "" ? "" : "&") parts[i]
      out = out (out == "" ? "" : "&") "sslmode=verify-full&sslrootcert=" ca
      print base "?" out q; done = 1; next
    }
    { print }'
}
