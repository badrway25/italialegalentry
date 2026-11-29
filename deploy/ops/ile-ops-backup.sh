#!/usr/bin/env bash
# ile-ops-backup.sh - one encrypted backup set of Italy Legal Entry (README, passo 3; runbook step 10).
#
# Usage:
#   sudo bash ile-ops-backup.sh [--recipient FILE] [--dest DIR] [--offsite FILE] [--keep-local-days N] [--apply]
#     --recipient  the owner's PUBLIC key (default /etc/italylegalentry/backup-recipient.asc). A file holding a
#                  private key is refused: the server must never be able to decrypt its own backups.
#     --dest       local directory of the sets (default /var/backups/italylegalentry)
#     --offsite    the owner's copy command, called as FILE DIR TS (default /etc/italylegalentry/backup-offsite)
#     --keep-local-days  local copies kept, in days (default 7); the off-server copy keeps the retention
#
# Without --apply: checks the key, the tools, the database versions, the sizes and the free space, and prints the
# set it would write. With --apply: pg_dump -Fc, then the private documents, the public media and the ILE
# configuration, each streamed through gpg to the public key (nothing in clear on disk); SHA256SUMS-<TS> by
# relative name; local sets older than N days pruned (count printed first); then the off-server copy - exit 2
# «NOT COPIED OFF THE SERVER» while that command does not exist. Same files and messages as the runbook's
# ile-backup, with the paths of THIS server: the environment file the service reads, MEDIA_ROOT and
# PRIVATE_MEDIA_ROOT from it, the ILE nginx site file whatever its name, a managed database through
# /etc/italylegalentry/pgpass. Never archives the TLS keys of the server (they belong to every site on it), nor any
# file of another site.
set -euo pipefail
KIT_DIR=$(dirname -- "$(readlink -f -- "$0")")
. "$KIT_DIR/ile-ops-lib.sh"

RECIPIENT_FILE=/etc/italylegalentry/backup-recipient.asc
DEST=$ILE_BACKUP_DIR
OFFSITE=/etc/italylegalentry/backup-offsite
PGPASS_FILE=/etc/italylegalentry/pgpass
KEEP_LOCAL_DAYS=7
while [ $# -gt 0 ]; do
  case "$1" in
    --apply) ILE_APPLY=1 ;;
    --recipient) RECIPIENT_FILE=${2:?--recipient FILE}; shift ;;
    --dest) DEST=${2:?--dest DIR}; shift ;;
    --offsite) OFFSITE=${2:?--offsite FILE}; shift ;;
    --keep-local-days) KEEP_LOCAL_DAYS=${2:?--keep-local-days N}; shift ;;
    -h|--help) sed -n '2,21p' "$0"; exit 0 ;;
    *) ile_die "unknown argument: $1" ;;
  esac
  shift
done
DEST=${DEST%/}
case "$KEEP_LOCAL_DAYS" in ''|*[!0-9]*|0) ile_die "--keep-local-days: a whole number of days, at least 1" ;; esac

ile_require_root
ile_require_tools gpg pg_dump psql tar gzip sha256sum find
ile_in_scope "$DEST/" || ile_die "--dest must be an ILE path (/var/backups/italylegalentry...): $DEST"
ile_detect_env
ile_detect_media
ile_db_parse

# The database, as the runbook does it: the local cluster through its socket as postgres, or the managed cluster
# with the password read by libpq from the root-only pgpass file (never on a command line).
pg() {
  local prog=$1
  shift
  if [ "$DB_KIND" = local ]; then
    runuser -u postgres -- "$prog" "$@" -d "$DB_NAME"
  else
    PGPASSFILE=$PGPASS_FILE "$prog" "$@" -d "$(ile_db_conninfo)"
  fi
}

# 1. The key: a public key only, and its fingerprint for the owner to compare with his own.
GNUPGHOME=$(ile_mktemp_dir)
export GNUPGHOME
trap 'ile_tmp_rm "$GNUPGHOME"' EXIT
[ -s "$RECIPIENT_FILE" ] || ile_die "no public key at $RECIPIENT_FILE (runbook step 10, «The owner's key»)"
if gpg --batch --show-keys --with-colons "$RECIPIENT_FILE" 2>/dev/null | grep -q '^sec'; then
  ile_die "$RECIPIENT_FILE holds a PRIVATE key: remove it from the server; only the public part belongs here"
fi
fingerprint=$(gpg --batch --show-keys --with-colons "$RECIPIENT_FILE" 2>/dev/null | awk -F: '$1 == "fpr" {print $10; exit}')
[ -n "$fingerprint" ] || ile_die "$RECIPIENT_FILE is not an OpenPGP public key"
ile_ok "chiave pubblica: $fingerprint (confrontarla con quella del proprietario)"

# 2. The database: reachable, and pg_dump at least the cluster's major version.
if [ "$DB_KIND" = managed ]; then
  [ -f "$PGPASS_FILE" ] || ile_die "managed database: $PGPASS_FILE missing (runbook step 6)"
  [ "$(stat -c '%U %a' "$PGPASS_FILE")" = "root 600" ] || ile_die "$PGPASS_FILE must be root 0600 (libpq ignores it otherwise)"
  [ "$DB_SSLMODE" = verify-full ] || ile_warn "sslmode=${DB_SSLMODE:-prefer}: the dump travels without verify-full (ile-ops-pgtls.sh)"
fi
server_num=$(pg psql -w -tAc 'show server_version_num') || ile_die "the database does not answer ($DB_KIND, host $DB_HOST)"
server_major=$((server_num / 10000))
dump_major=$(pg_dump --version | awk '{print $NF}' | cut -d. -f1)
if [ "$dump_major" -lt "$server_major" ]; then
  ile_die "pg_dump $dump_major is older than the cluster ($server_major): a newer postgresql-client is a package change - the owner's decision"
fi
ile_ok "database $DB_KIND $DB_HOST:$DB_PORT/$DB_NAME, server $server_major, pg_dump $dump_major"

# 3. What goes in: the two media directories and the ILE configuration, nothing of another site.
for d in "$ILE_MEDIA" "$ILE_PRIVATE"; do
  [ -d "$d" ] || ile_die "missing directory: $d"
  ile_info "da archiviare: $d ($(du -sh "$d" | cut -f1), $(find "$d" -type f | wc -l) file)"
done
CONFIG=()
case "$ILE_ENV" in /etc/italylegalentry/*) ;; *) CONFIG+=("${ILE_ENV#/}") ;; esac
for p in /etc/italylegalentry /etc/systemd/system/italylegalentry* /etc/nginx/sites-available/italylegalentry* \
         /etc/nginx/snippets/italylegalentry* /usr/local/sbin/ile-manage /usr/local/sbin/ile-backup; do
  if [ -e "$p" ]; then CONFIG+=("${p#/}"); fi
done
ile_info "configurazione: ${CONFIG[*]}"
if [ -d "$DEST" ]; then
  ile_info "destinazione: $DEST ($(stat -c '%U:%G %a' "$DEST"), liberi $(df -h --output=avail "$DEST" | tail -n 1 | tr -d ' '))"
  ile_info "set locali oltre $KEEP_LOCAL_DAYS giorni (da rimuovere dopo il nuovo set): $(find "$DEST" -maxdepth 1 -type f \( -name '*.gpg' -o -name 'SHA256SUMS-*' -o -name 'pre-update-*.dump' \) -mtime +"$KEEP_LOCAL_DAYS" | wc -l) file"
else
  ile_info "destinazione: $DEST (da creare, root 0700)"
fi
if [ -x "$OFFSITE" ]; then ile_ok "copia fuori dal server: $OFFSITE"; else ile_warn "$OFFSITE assente: il set resterà solo qui (uscita 2)"; fi

archive() { tar "$@" || [ $? -eq 1 ]; }   # tar 1 = a file changed while read (an upload): tolerated, as the runbook
apply_encrypt() { gpg --batch --no-tty --quiet --recipient-file "$RECIPIENT_FILE" --output "$WORK/$1.gpg" --encrypt; }

apply_discard() {
  if [ -n "${WORK:-}" ] && [ -d "$WORK" ]; then rm -rf -- "$WORK"; fi
  ile_tmp_rm "$GNUPGHOME"
}

apply_backup() {
  umask 077
  [ -d "$DEST" ] || install -d -o root -g root -m 0700 "$DEST"
  TS=$(ile_ts)
  WORK=$(mktemp -d "$DEST/.partial-$TS.XXXXXX")
  trap apply_discard EXIT
  # The database first: one consistent snapshot while the site runs; then the files, so every row has its file.
  pg pg_dump -w -Fc | apply_encrypt "db-$TS.dump"
  pg psql -w -tAc "select 'ile-backup: $TS rows: migrations=' || (select count(*) from django_migrations) || ' users=' || (select count(*) from accounts_user) || ' documents=' || (select count(*) from documents_privatedocument)"
  archive -C "$(dirname -- "$ILE_PRIVATE")" -czf - "$(basename -- "$ILE_PRIVATE")" | apply_encrypt "private-$TS.tar.gz"
  archive -C "$(dirname -- "$ILE_MEDIA")" -czf - "$(basename -- "$ILE_MEDIA")" | apply_encrypt "media-$TS.tar.gz"
  tar -C / -czf - "${CONFIG[@]}" | apply_encrypt "config-$TS.tar.gz"
  (cd "$WORK" && sha256sum -- *.gpg >"SHA256SUMS-$TS")
  mv -- "$WORK"/* "$DEST"/
  rmdir -- "$WORK"
  echo "ile-backup: $TS written: $(cd "$DEST" && echo *-"$TS".*.gpg "SHA256SUMS-$TS")"
  # Local retention: the count first, then the removal; only the set files of this directory.
  local old
  old=$(find "$DEST" -maxdepth 1 -type f \( -name '*.gpg' -o -name 'SHA256SUMS-*' -o -name 'pre-update-*.dump' \) -mtime +"$KEEP_LOCAL_DAYS" | wc -l)
  echo "ile-backup: $TS local files older than $KEEP_LOCAL_DAYS days, removed: $old"
  find "$DEST" -maxdepth 1 -type f \( -name '*.gpg' -o -name 'SHA256SUMS-*' -o -name 'pre-update-*.dump' \) -mtime +"$KEEP_LOCAL_DAYS" -delete
  find "$DEST" -maxdepth 1 -type d -name '.partial-*' -mmin +720 -exec rm -rf -- {} +
  if [ ! -x "$OFFSITE" ]; then
    echo "ile-backup: $TS NOT COPIED OFF THE SERVER - install $OFFSITE (runbook, step 10)" >&2
    exit 2
  fi
  "$OFFSITE" "$DEST" "$TS"
  echo "ile-backup: $TS copied off the server"
}

ile_info "set che verrebbe scritto in $DEST: db-<TS>.dump.gpg private-<TS>.tar.gz.gpg media-<TS>.tar.gz.gpg config-<TS>.tar.gz.gpg SHA256SUMS-<TS>"
ile_do apply_backup
[ "$ILE_APPLY" = 1 ] || ile_info "(dry-run: nothing written; add --apply)"
