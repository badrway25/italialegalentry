#!/usr/bin/env bash
# ile-ops-restore-drill.sh - restore drill C-6 of one backup set, into a SCRATCH database and directory
# (README, passo 4; checklist C-6). Runs on the OWNER'S machine - the one holding the private key - never on the
# server: it refuses to run where the ILE environment file or checkout exists.
#
# Usage:
#   bash ile-ops-restore-drill.sh --dir SETDIR --ts TS [--expect-rows 'migrations=N users=N documents=N']
#                                 [--expect-media N] [--apply]
#     SETDIR  the directory the set was copied to (db-TS.dump.gpg, private-, media-, config-, SHA256SUMS-TS)
#     TS      the set's timestamp, as ile-backup printed it (e.g. 20261020t013000z)
#     --expect-rows   the «rows:» line ile-backup printed for that set: the restored counts must not exceed it
#     --expect-media  the number of public media files on the server: the archive must hold as many
#   The scratch database is created on the local PostgreSQL (PG* variables; PGHOST, if set, must be local) under a
#   new name, ile_restore_drill_<TS>; it must not exist. gpg asks for the key's passphrase.
#
# Without --apply: checks the set's files and checksums and prints the plan. With --apply: decrypts and restores
# into the scratch copies, checks the row counts, every document's file byte for byte, the media count and the
# environment file in the configuration, then drops the scratch database and removes the scratch directory
# (printed first) - also when a check fails. The set's files are only read.
set -euo pipefail
KIT_DIR=$(dirname -- "$(readlink -f -- "$0")")
. "$KIT_DIR/ile-ops-lib.sh"

SET_DIR="" TS="" EXPECT_ROWS="" EXPECT_MEDIA=""
while [ $# -gt 0 ]; do
  case "$1" in
    --apply) ILE_APPLY=1 ;;
    --dir) SET_DIR=${2:?--dir SETDIR}; shift ;;
    --ts) TS=${2:?--ts TS}; shift ;;
    --expect-rows) EXPECT_ROWS=${2:?--expect-rows LINE}; shift ;;
    --expect-media) EXPECT_MEDIA=${2:?--expect-media N}; shift ;;
    -h|--help) sed -n '2,21p' "$0"; exit 0 ;;
    *) ile_die "unknown argument: $1" ;;
  esac
  shift
done
[ -n "$SET_DIR" ] && [ -n "$TS" ] || ile_die "--dir SETDIR and --ts TS are required"
case "$TS" in *[!0-9a-z]*) ile_die "--ts: lower-case letters and digits only ($TS)" ;; esac
case "$EXPECT_MEDIA" in ''|*[!0-9]*) [ -z "$EXPECT_MEDIA" ] || ile_die "--expect-media: a number" ;; esac

# Never on the server: the restored copy holds personal data, and the private key must never go there.
for marker in /etc/italylegalentry /etc/italylegalentry.env /srv/italylegalentry/app; do
  [ ! -e "$marker" ] || ile_die "$marker exists: this looks like the server. C-6 runs on a machine that is not the server"
done
case "${PGHOST:-}" in
  ""|localhost|127.0.0.1|::1|/*) ;;
  *) ile_die "PGHOST=$PGHOST is not local: the scratch database goes on a local or throwaway PostgreSQL" ;;
esac
ile_require_tools gpg psql createdb dropdb pg_restore tar gzip
if command -v sha256sum >/dev/null 2>&1; then SHA=(sha256sum); else SHA=(shasum -a 256); fi
SCRATCH_DB="ile_restore_drill_$TS"

cd -- "$SET_DIR"
for f in "db-$TS.dump.gpg" "private-$TS.tar.gz.gpg" "media-$TS.tar.gz.gpg" "config-$TS.tar.gz.gpg" "SHA256SUMS-$TS"; do
  [ -s "$f" ] || ile_die "missing in $SET_DIR: $f"
done
"${SHA[@]}" -c "SHA256SUMS-$TS" || ile_die "checksums do not match: the copy is damaged"
ile_ok "four checksums match"
if psql -tAc "select 1 from pg_database where datname = '$SCRATCH_DB'" -d postgres | grep -q 1; then
  ile_die "database $SCRATCH_DB already exists: drop it or check what it is"
fi
ile_info "piano: database temporaneo $SCRATCH_DB, directory temporanea sotto ${TMPDIR:-la cartella temporanea}; entrambi rimossi alla fine"

FAILED=0
check() { if "$@"; then :; else FAILED=$((FAILED + 1)); fi; }

apply_cleanup() {
  local n
  if [ "${DB_CREATED:-0}" = 1 ]; then
    echo "rimozione del database temporaneo $SCRATCH_DB"
    dropdb -- "$SCRATCH_DB" || echo "WARN  dropdb $SCRATCH_DB failed: drop it by hand" >&2
  fi
  if [ -n "${SCRATCH:-}" ] && [ -d "$SCRATCH" ]; then
    n=$(find "$SCRATCH" -type f | wc -l)
    echo "rimozione della directory temporanea $SCRATCH ($n file)"
    ile_tmp_rm "$SCRATCH"
  fi
}

rows_le_expected() {  # every count of the restored line <= the same count of ile-backup's line
  local got=$1 want=$2 k v w
  for kv in $got; do
    k=${kv%%=*} v=${kv#*=}
    w=$(printf '%s\n' $want | sed -n "s/^$k=//p")
    [ -n "$w" ] || { ile_fail "rows: $k missing from --expect-rows"; return 1; }
    [ "$v" -le "$w" ] || { ile_fail "rows: $k=$v restored, ile-backup printed $w"; return 1; }
  done
  ile_ok "rows: within the line ile-backup printed ($want)"
}

apply_drill() {
  SCRATCH=$(ile_mktemp_dir)
  DB_CREATED=0
  trap apply_cleanup EXIT
  gpg --decrypt --output "$SCRATCH/db.dump" "db-$TS.dump.gpg"
  createdb -- "$SCRATCH_DB"
  DB_CREATED=1
  pg_restore --no-owner --no-acl --exit-on-error -d "$SCRATCH_DB" "$SCRATCH/db.dump"
  ile_ok "database restored"
  local rows top
  rows=$(psql -d "$SCRATCH_DB" -tAc "select 'migrations=' || (select count(*) from django_migrations) || ' users=' || (select count(*) from accounts_user) || ' documents=' || (select count(*) from documents_privatedocument)")
  ile_info "rows: $rows"
  if [ -n "$EXPECT_ROWS" ]; then check rows_le_expected "$rows" "${EXPECT_ROWS#rows: }"; fi
  mkdir -- "$SCRATCH/files"
  gpg --decrypt "private-$TS.tar.gz.gpg" | tar -C "$SCRATCH/files" -xzf -
  top=""
  for top in "$SCRATCH/files"/*; do top=${top##*/}; break; done   # private (runbook) or private_media (this server)
  [ "$top" != "*" ] || top=""
  [ -n "$top" ] || { ile_fail "the private archive is empty"; FAILED=$((FAILED + 1)); top=private; }
  psql -d "$SCRATCH_DB" -tAc "select sha256 || '  $top/' || owner_id || '/' || stored_name from documents_privatedocument where file_removed_at is null" >"$SCRATCH/documents.sha256"
  if [ -s "$SCRATCH/documents.sha256" ]; then
    if (cd "$SCRATCH/files" && "${SHA[@]}" -c --quiet "$SCRATCH/documents.sha256"); then
      ile_ok "every document row has its file, byte for byte ($(wc -l <"$SCRATCH/documents.sha256") file)"
    else
      ile_fail "a document row has no file, or a different one"; FAILED=$((FAILED + 1))
    fi
  else
    ile_ok "no document yet"
  fi
  local media
  gpg --decrypt "media-$TS.tar.gz.gpg" | tar -tzf - >"$SCRATCH/media.list"
  media=$(grep -vc '/$' "$SCRATCH/media.list" || true)
  ile_info "public media files in the set: $media"
  if [ -n "$EXPECT_MEDIA" ] && [ "$media" != "$EXPECT_MEDIA" ]; then ile_fail "media: $media in the set, $EXPECT_MEDIA on the server"; FAILED=$((FAILED + 1)); fi
  gpg --decrypt "config-$TS.tar.gz.gpg" | tar -tzf - >"$SCRATCH/config.list"
  if grep -qxE 'etc/italylegalentry/italylegalentry\.env|etc/italylegalentry\.env' "$SCRATCH/config.list"; then
    ile_ok "the environment file is in the configuration"
  else
    ile_fail "no environment file in the configuration"; FAILED=$((FAILED + 1))
  fi
  apply_cleanup
  DB_CREATED=0 SCRATCH=""
  trap - EXIT
  if [ "$FAILED" -gt 0 ]; then ile_fail "C-6: $FAILED check(s) failed"; exit 1; fi
  ile_ok "C-6: the set restores"
}

ile_do apply_drill
[ "$ILE_APPLY" = 1 ] || ile_info "(dry-run: nothing decrypted, nothing created; add --apply)"
