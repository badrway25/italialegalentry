# Kit operativo ILE-OPS-01 — server di produzione

Script che il proprietario esegue sul server, uno per volta, in quest'ordine. Nessuno è mai stato eseguito su
un server: chi li ha scritti non ha accesso al server. Riferimento: `docs/deployment/PRODUCTION_DEPLOYMENT_RUNBOOK.md`
(R), `PRODUCTION_CHECKLIST.md` (C), `ROLLBACK.md` (RB).

Regole comuni:
- **Senza `--apply` nessuno script cambia nulla**: stampa i comandi e i file che scriverebbe (`DRY-RUN would run: …`).
  Gli script di sola lettura (`inventory`, `logs`, `monitor`, `status`, `probe`, `backlog`) non hanno `--apply`.
- Solo unità e percorsi ILE. Nessuno script ricarica o riavvia nginx o PostgreSQL, modifica logrotate o journald,
  installa pacchetti: se manca uno strumento stampa il comando `apt-get` per il proprietario ed esce con 3.
- Mai stampati: `DATABASE_URL`, password, chiavi. Del database si vedono tipo, host, porta, nome, utente, `sslmode`.
- Ogni cancellazione stampa prima il conteggio.
- `--help` su ogni script mostra l'uso.

## Valori: runbook e server non coincidono

Gli script **rilevano** i valori reali e accettano questi override (variabili d'ambiente, `sudo VAR=… bash …`):

| variabile | predefinito rilevato | runbook | segnalato dal proprietario |
|---|---|---|---|
| `ILE_ENV` | il file che legge `italylegalentry.service` (`EnvironmentFiles`), poi i due nomi a destra | `/etc/italylegalentry/italylegalentry.env` | `/etc/italylegalentry.env` |
| `ILE_MEDIA`, `ILE_PRIVATE` | `MEDIA_ROOT`, `PRIVATE_MEDIA_ROOT` del file d'ambiente | `/var/lib/italylegalentry/{media,private}` | `/srv/italylegalentry/{media,private_media}` |
| sito nginx | il primo file `italylegalentry*` di `sites-enabled`, poi `sites-available` | `italylegalentry` | `italylegalentry.com` |
| database | `DATABASE_URL`: locale (127.0.0.1, localhost, socket) o gestito | locale | DigitalOcean Managed |
| `ILE_DOMAIN` | il primo host di `DJANGO_ALLOWED_HOSTS` | — | — |
| `ILE_BACKUP_DIR` | `/var/backups/italylegalentry` | uguale | — |

Un percorso fuori da `/srv/italylegalentry`, `/var/lib/italylegalentry`, `/etc/italylegalentry*`,
`/var/backups/italylegalentry` è rifiutato.

## 0. Dove sta il kit

Il kit vive nel checkout: `/srv/italylegalentry/app/deploy/ops`, dopo il rilascio che lo contiene (il deployment
resta del proprietario). I timer `backup` e `monitor` eseguono gli script da lì come root: `install` rifiuta un
kit fuori da `/srv/italylegalentry/`, non di root o scrivibile dal gruppo o da altri.

```bash
K=/srv/italylegalentry/app/deploy/ops
sudo -v; for f in "$K"/*.sh; do bash -n "$f" || echo "ERRORE $f"; done     # atteso: nessuna riga
```

## 1. Inventario e log (sola lettura)

```bash
sudo bash "$K/ile-ops-inventory.sh"
sudo bash "$K/ile-ops-logs.sh"; echo "uscita $?"
sudo bash "$K/ile-ops-timers.sh" status
```

Tutto bene se: `ile-manage legge lo stesso file`; i due media presenti; `sslmode=verify-full` (database gestito);
una riga `posta:` per stato; i dry-run delle purge stampano i loro conteggi; `fuso Europe/Rome accettato`;
`ile-ops-logs.sh` termina con `controlli non superati: 0` e `uscita 0`.
Oggi atteso: `timer ILE installati: 0` (constatazione del proprietario, **da verificare sul server**).

## 2. TLS verso PostgreSQL

```bash
sudo bash "$K/ile-ops-pgtls.sh" status        # «sslmode=verify-full», «ssl_in_use True»
sudo bash "$K/ile-ops-pgtls.sh" probe         # 1 OK, 2 OK (o WARN), 3 OK, 4 OK se esiste pgpass; uscita 0
```

Solo se `sslmode` non è `verify-full` (decisione del proprietario: serve un riavvio). CA scaricata dal pannello
DigitalOcean, copiata sul server come `ca-certificate.crt`:

```bash
sudo bash "$K/ile-ops-pgtls.sh" probe --ca ca-certificate.crt         # prima di installarla: 1 e 3 OK
sudo bash "$K/ile-ops-pgtls.sh" install-ca ca-certificate.crt          # dry-run, poi:
sudo bash "$K/ile-ops-pgtls.sh" install-ca ca-certificate.crt --apply
sudo bash "$K/ile-ops-pgtls.sh" set-verify-full                        # dry-run: ripete le prove, mostra il cambio
sudo bash "$K/ile-ops-pgtls.sh" set-verify-full --apply                # copia 0600 del file, una riga cambiata
sudo systemctl restart italylegalentry.service                         # il proprietario; il socket resta aperto
sudo bash "$K/ile-ops-pgtls.sh" status && sudo bash "$K/ile-ops-monitor.sh"; echo "uscita $?"   # uscita 0
```

`set-verify-full` stampa la riga di rollback con il nome della copia.

## 3. Backup cifrati

La coppia di chiavi si crea sulla macchina del proprietario (R step 10, «The owner's key»); sul server va solo la
parte pubblica. Uno script che riceve una chiave privata si ferma.

```bash
sudo install -d -o root -g root -m 0700 /etc/italylegalentry /var/backups/italylegalentry
sudo install -o root -g root -m 0644 backup-recipient.asc /etc/italylegalentry/backup-recipient.asc
sudo install -o root -g root -m 0600 /dev/null /etc/italylegalentry/pgpass && sudoedit /etc/italylegalentry/pgpass   # solo database gestito, R step 6
sudo bash "$K/ile-ops-backup.sh"            # dry-run
```

Tutto bene se: `chiave pubblica: <impronta>` uguale a quella del proprietario; `database managed … server N, pg_dump M`
con M ≥ N; le due directory con dimensione e numero di file; l'elenco `configurazione:` contiene il file d'ambiente,
`etc/italylegalentry`, le unità `italylegalentry*`, il sito nginx ILE e nient'altro.

```bash
sudo bash "$K/ile-ops-backup.sh" --apply    # «rows: …», «written: …», poi «copied off the server»
```

Finché manca `/etc/italylegalentry/backup-offsite` (R step 10, punto 3: destinazione UE, decisione del proprietario)
termina con `NOT COPIED OFF THE SERVER` e uscita 2, di proposito. Poi il timer notturno:

```bash
sudo bash "$K/ile-ops-timers.sh" install backup            # mostra le due unità
sudo bash "$K/ile-ops-timers.sh" install backup --apply    # «Created symlink …», la prossima esecuzione alle 01:30
```

Non archiviati, diversamente dal runbook: le chiavi TLS del server (appartengono a tutti i siti) e il server
«catch-all» di nginx. Il certificato ILE si riemette con certbot. Prima di un aggiornamento (R step 15), se
`/usr/local/sbin/ile-backup` non esiste: `sudo bash "$K/ile-ops-backup.sh" --apply` al suo posto.

## 4. Prova di ripristino (C-6) — sulla macchina del proprietario

Con la chiave privata, `gpg` e un PostgreSQL locale di versione ≥ quella del cluster; lo script rifiuta di girare
sul server. Dal proprio clone del repository (`REPO` = la sua cartella), nella cartella del set copiato:

```bash
bash "$REPO/deploy/ops/ile-ops-restore-drill.sh" --dir . --ts 20261020t013000z      # dry-run: «four checksums match»
bash "$REPO/deploy/ops/ile-ops-restore-drill.sh" --dir . --ts 20261020t013000z --apply \
     --expect-rows 'migrations=N users=N documents=N' --expect-media N           # i valori stampati dal backup
```

`--expect-media`: `sudo find "$ILE_MEDIA" -type f | wc -l` sul server. Tutto bene se: `database restored`,
`rows: within the line ile-backup printed`, `every document row has its file, byte for byte` (o `no document yet`),
`the environment file is in the configuration`, `C-6: the set restores`; poi la rimozione del database e della
directory temporanei.

## 5. Primi timer (nessuna decisione)

```bash
sudo bash "$K/ile-ops-timers.sh" list
sudo bash "$K/ile-ops-timers.sh" install documents-refresh-requirements          # dry-run
sudo bash "$K/ile-ops-timers.sh" install documents-refresh-requirements --apply
sudo bash "$K/ile-ops-timers.sh" install clearsessions --apply                   # dopo averne letto il dry-run
```

Ogni `install` lavora su un solo job, mostra prima il conteggio del suo dry-run, rifiuta un job già installato e un
`ReadWritePaths` diverso da quello del servizio. Tutto bene: `systemctl list-timers` mostra la prossima esecuzione.

## 6. Posta in coda

```bash
sudo bash "$K/ile-ops-mail.sh" status       # conteggi per stato; le variabili SMTP «impostata»
sudo bash "$K/ile-ops-mail.sh" backlog      # in coda per giorno e per tipo: decidere se inviarle
sudo bash "$K/ile-ops-mail.sh" test --to <indirizzo-del-proprietario> --apply   # deve arrivare, non nello spam
```

Se il proprietario decide di non inviare l'arretrato più vecchio (le e-mail restano, segnate `cancelled`):

```bash
sudo bash "$K/ile-ops-mail.sh" cancel --before AAAA-MM-GG            # il conteggio
sudo bash "$K/ile-ops-mail.sh" cancel --before AAAA-MM-GG --apply
```

Poi un giro limitato e il timer:

```bash
sudo bash "$K/ile-ops-mail.sh" send --limit 10 --apply               # «sent=N failed=0»
sudo bash "$K/ile-ops-timers.sh" install send-queued-emails --apply  # 100 ogni 2 minuti
sudo bash "$K/ile-ops-mail.sh" status                                # due minuti dopo: queued non cresce
```

## 7. Scadenze e conservazione

```bash
sudo bash "$K/ile-ops-timers.sh" install notifications-scan-deadlines --apply     # dopo il passo 6
sudo bash "$K/ile-ops-retention.sh" status                                        # i quattro conteggi
sudo bash "$K/ile-ops-retention.sh" run orientation                               # «[dry-run] deleted=N anonymised=N»
sudo bash "$K/ile-ops-retention.sh" run orientation --apply
sudo bash "$K/ile-ops-timers.sh" install purge-orientation-sessions --apply      # termine di 30 giorni: decisione
```

Documenti e moduli sono irreversibili: dopo un set verificato al passo 4 e i termini confermati dal proprietario
(24 mesi per i moduli). `run … --apply` rifiuta se in `/var/backups/italylegalentry` non c'è un set di meno di 26 ore.

```bash
sudo bash "$K/ile-ops-retention.sh" run documents --apply       # «purged: N expired, N soft-deleted»
sudo bash "$K/ile-ops-timers.sh" install documents-purge-expired --apply
sudo bash "$K/ile-ops-retention.sh" run submissions --apply     # «N submission(s) deleted»
sudo bash "$K/ile-ops-timers.sh" install purge-expired-submissions --apply
```

## 8. Monitoraggio

```bash
sudo bash "$K/ile-ops-monitor.sh"; echo "uscita $?"            # silenzioso, uscita 0
sudo bash "$K/ile-ops-timers.sh" install monitor --apply       # ogni 5 minuti; un errore compare in systemctl --failed
```

Il monitor esterno di `https://<dominio>/healthz/` e della scadenza del certificato resta una scelta del proprietario.

## 9. Rollback

- un timer: `sudo bash "$K/ile-ops-timers.sh" remove <job> --apply` — disabilita e **cancella** le due unità: lo
  «start again» del runbook (R step 14) avvia ogni `italylegalentry-*.timer` installato, anche se disabilitato.
- posta annullata: stesso filtro, `update(status='queued')` (lo script lo ricorda); le e-mail inviate non tornano.
- purge: i dati tornano solo dal set dello stesso istante (RB §4).
- TLS: la riga stampata da `set-verify-full`, poi il riavvio del servizio.
- backup: `remove backup --apply`; i set restano.

## Da verificare sul server

Ogni punto con il comando di sola lettura che lo verifica (anche `ile-ops-inventory.sh` li stampa tutti):

| fatto | comando |
|---|---|
| file d'ambiente del servizio e di `ile-manage` | `systemctl show -p EnvironmentFiles italylegalentry.service; grep -n EnvironmentFile /usr/local/sbin/ile-manage` |
| percorsi dei media e scritture del servizio | `systemctl show -p ReadWritePaths italylegalentry.service` |
| nome del sito nginx | `ls /etc/nginx/sites-enabled/ \| grep italylegalentry` |
| socket di Gunicorn | `systemctl show -p Listen italylegalentry.socket` |
| nessun timer ILE oggi | `systemctl list-unit-files 'italylegalentry-*.timer' --no-legend` |
| database gestito e `sslmode` | `sudo bash "$K/ile-ops-pgtls.sh" status` |
| versione del cluster ≤ `pg_dump` | `pg_dump --version` e la riga `server_version` dell'inventario |
| CA DigitalOcean non nel bundle di sistema | prova 2 di `ile-ops-pgtls.sh probe` |
| `Europe/Rome` accettato da systemd | `systemd-analyze calendar '*-*-* 06:15:00 Europe/Rome'` |
| formato mascherato e rotazione 14 giorni | `sudo bash "$K/ile-ops-logs.sh"` |
| conservazione di journald | `systemd-analyze cat-config systemd/journald.conf \| grep -E '^(SystemMaxUse\|MaxRetentionSec)='` |
| `runuser`, `systemd-run` e le unità sandbox con il backup e il monitor | primo `systemctl start italylegalentry-backup.service`, poi `journalctl -u italylegalentry-backup -n 20 -o cat` |
| strumenti presenti | `command -v gpg pg_dump psql tar sha256sum curl openssl` |

## Gli script

| script | cosa fa | cambia qualcosa |
|---|---|---|
| `ile-ops-lib.sh` | funzioni comuni, la guardia `ile_do` / `ile_write_file`, il rilevamento dei valori | no (incluso dagli altri) |
| `ile-ops-inventory.sh` | inventario: unità, file d'ambiente, percorsi, nginx (nomi), strumenti, database, posta, purge | no |
| `ile-ops-logs.sh` | formato dei log nginx ILE, logrotate, journald, conteggi di errori e indirizzi | no |
| `ile-ops-pgtls.sh` | stato TLS, tre prove psql, installazione della CA, `verify-full` nell'URL | con `--apply` |
| `ile-ops-backup.sh` | un set cifrato con `gpg` verso la chiave pubblica, copia fuori dal server | con `--apply` |
| `ile-ops-restore-drill.sh` | C-6 in un database e una directory temporanei, sulla macchina del proprietario | con `--apply` |
| `ile-ops-timers.sh` | stato, installazione e rimozione di un timer approvato alla volta | con `--apply` |
| `ile-ops-mail.sh` | stato e arretrato della coda, invio limitato, prova SMTP, annullamento deciso | con `--apply` |
| `ile-ops-retention.sh` | il conteggio di ogni purge, poi quella purge | con `--apply` |
| `ile-ops-monitor.sh` | `/healthz/` via socket e unità ILE fallite, solo codice di uscita | no |

Test: `tests/deployment/test_ops_kit.py` (sintassi, guardia `--apply`, ambito, segreti, questo README).
