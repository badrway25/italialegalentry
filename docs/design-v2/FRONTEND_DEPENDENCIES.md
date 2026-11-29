# REGISTRO DELLE DIPENDENZE FRONTEND — design V2

Stato: **APERTO** · Regola: nessuna dipendenza entra senza una riga qui, e nessuna riga qui
descrive una dipendenza che non è stata misurata.

---

## 0. Perché questo registro esiste

Fino al 23 settembre 2026 il frontend non aveva dipendenze: 21 KB di moduli ES scritti a mano,
nessun bundler, nessun `package.json`. La direttiva di rebase visivo chiede motion, componenti
studiati su 21st.dev e — dove lo meritano — isole React. Ognuna di queste cose porta pacchetti,
e la stessa direttiva vieta il caos: «non installare 3 librerie di animazione, 4 di icone, 2
framework UI». Questo file è il freno: prima di `npm install`, si legge; dopo, si scrive.

Vincoli che nessuna dipendenza può violare:

- **CSP** `script-src 'self'; style-src 'self'` — niente inline, niente CDN, tutto servito da
  `static/`. Un componente che «funziona solo con lo `<style>` inline» non funziona qui.
- **Nessuna risorsa remota**: font, immagini e script vivono nel repository.
- **Django resta il nucleo**: server-rendered, progressive enhancement. Una dipendenza che
  presuppone una SPA è fuori.
- **Budget** (§ 3): il bundle pubblico non supera la cifra scritta qui sotto senza una riga che
  spieghi perché.

---

## 1. Dipendenze di runtime (spedite al browser)

| Pacchetto | Versione | Licenza | Scopo | Peso misurato | Manutenzione |
|---|---|---|---|---|---|
| ~~`motion`~~ | — (era 13.4.1) | MIT | **Rimosso il 16 ottobre 2026 (design V5, W4-B; piano V5.4 §1.5 «Engine», §2.3).** I suoi ultimi chiamanti — il reveal `[data-reveal]` di `shell.js` (`inView`, `animate`, `stagger`) e il cambio di domanda di «Ma situation» (`animate`) — sono passati alla piattaforma: la Web Animations API attraverso il cancello di `static/js/src/motion.js` (`play()`), le transizioni CSS sui token; le molle restano come gemelle `linear()` in `static/css/v5/tokens.css`. `npm uninstall motion --package-lock-only` ha tolto anche `framer-motion`, `motion-dom`, `motion-utils` e `tslib`. | Il chunk che pesava 26,5 KB gzip su ogni pagina non esiste più: lo script della home 51 249 → 24 138 B gzip. | — |
| `motion` | 14.14.0 (fissata; dichiarata in `devDependencies` perché esbuild la incorpora, non si spedisce da `node_modules`) | MIT | **Tornata il 29 novembre 2026 (ILE-7.0, mandato correttivo del titolare: «scegli un solo motore di animazione principale», «verifica rapidamente il motivo tecnico della rimozione», nuove dipendenze frontend gratuite autorizzate).** Importata da UN solo modulo, `static/js/src/moto/engine.js`, che chiede il cancello (`reducedMotion()` di `static/js/src/motion.js`) prima di `animate` (build mini, WAAPI), `inView` e `scroll`; `motion.js` non importa nessuna libreria. L'unico ingresso che usa il motore è la home (`static/js/src/hero.js`, incorporato in `static/js/dist/home.js`): solo `home.js` porta il codice della libreria — nessun chunk condiviso, nessun altro bundle. Le tre ragioni della rimozione del 16 ottobre trovano risposta nell'intestazione di `engine.js`. | 9,2 KB gzip per le cinque funzioni esposte (misurato con esbuild); il resto della libreria è escluso dal tree-shaking | Attiva; versione fissata. |

Punti d'ingresso verificati (`node --input-type=module`):

- `motion` esporta `animate scroll inView stagger spring hover press animateView`;
- `motion/mini` esporta **solo** `animate` — `scroll` e `inView` non ci sono, contrariamente a
  quanto una lettura frettolosa della documentazione fa credere. La prima prova di bundle è
  fallita esattamente lì.

Decisione d'uso (fino al 16 ottobre 2026): un solo modulo `static/js/src/motion.js` ri-esportava ciò che il
progetto usava, così ogni pagina importava dallo stesso posto e il registro sapeva cosa era in gioco. Da W4-B il
frontend **non ha dipendenze di runtime**: `motion.js` è il cancello del moto e i suoi aiuti, sulla piattaforma. Dal 29 novembre 2026 (ILE-7.0) la libreria è di nuovo in `package.json`: un solo modulo, `static/js/src/moto/engine.js`, la importa; il cancello `motion.js` resta senza libreria.

React e `motion/react`: **non installati**. Entrano solo con una isola che si giustifica per
iscritto (§ 51 della direttiva: scopo, perché Django/vanilla non bastava, dimensione, entry
point, fallback, accessibilità, reduced-motion). Finché quella riga non esiste, non esistono.

## 2. Dipendenze di sviluppo (mai spedite)

| Pacchetto | Versione | Licenza | Scopo | Manutenzione |
|---|---|---|---|---|
| `esbuild` | 0.28.2 (fissata) | MIT | Bundling ESM tree-shaken di `static/js/src/*` → `static/js/dist/*`, minificazione, sourcemap. Scelto al posto di Vite perché non c'è React da servire in dev e un solo binario senza plugin basta; se arriverà un'isola React, Vite si valuta allora, non prima. | Attiva. |
| `@fontsource/ibm-plex-sans`, `@fontsource/ibm-plex-mono` | 5.3.0 (fissate, devDependencies) | OFL 1.1 (i font), MIT (il pacchetto) | Sorgente dei woff2 di IBM Plex Sans 400/500/600 + 400 corsivo e di IBM Plex Mono 400 (latin, latin-ext), copiati in `static/fonts/` da `scripts/fetch_fonts.py --from-fontsource` (design V4, `DESIGN_SYSTEM_V4.md` §4.1). **Non entrano in nessun bundle** e non sono richiesti a runtime: sono una sorgente di file, come l'API di Google per le altre famiglie. | Attive dal 24/09/2026. Aggiornarle = rieseguire `--from-fontsource` e rileggere §6.2 del design system. |
| `@fontsource/plus-jakarta-sans` | 5.3.0 (fissata, devDependencies) | OFL 1.1 (il font), MIT (il pacchetto) | Sorgente di `static/fonts/v5-jakarta-600.woff2` (12 188 B): il sottoinsieme latino statico 600 dell'editore, copiato SENZA modifiche (ruolo display di ILE-7.0; vedi `docs/design-v5/FONTS_V5.md`). Nessun Reserved Font Name. Non si spedisce da `node_modules`. | Attiva; versione fissata. |

`node_modules/` è ignorato da git; si ripristina con `npm ci` dal `package-lock.json`, che invece
è versionato. Il prodotto del bundle (`static/js/dist/`) **è versionato**: il server di produzione
non ha Node e `collectstatic` deve trovare i file già pronti. Un test verifica che il dist non sia
più vecchio del src.

## 3. Budget

Fissato prima di aggiungere un effetto, come la direttiva chiede (§ 49, § 80):

| Misura | Oggi (prima del rebase) | Budget V2 | Nota |
|---|---:|---:|---|
| JS pubblico, home, trasferito (gzip) | 5,3 KB (`head.js` 0,2 + `main.js` 5,1, misurati) | **≤ 45 KB** | comprende Motion completo (24 KB) + il codice delle firme visive. Oltre, si spiega qui. |
| JS piattaforma, cruscotto (gzip) | 5,3 KB | **≤ 45 KB** | stesso modulo condiviso, caricato una volta. |
| CSS totale (gzip) | da misurare in fase 7 | **≤ 1,25 × oggi** | il nuovo sistema sostituisce `register.css`, non gli si somma. |
| Font | 5 famiglie self-hosted | **≤ 3 famiglie latine + 2 arabe** | vedi DESIGN_SYSTEM_V2. |
| Immagini hero | 0 | AVIF/WebP, ≤ 120 KB per viewport | solo dove la composizione ne guadagna. |
| LCP / CLS / INP | misurati in `docs/STAGING_PERFORMANCE.md` | non peggiori di prima su staging | confronto prima/dopo obbligatorio (§ 79). |

Regole di carico: Motion e le firme visive sono `type="module"` differiti; gli effetti sotto la
piega si caricano al bisogno (`inView`); le animazioni fuori schermo si mettono in pausa;
`prefers-reduced-motion` porta allo stato finale senza transizione.

## 4. Da 21st.dev

Nessun componente installato finora. Ogni componente che entra passa da
`21ST_COMPONENT_DECISIONS.md` e, se porta pacchetti, da una riga qui. Regola della direttiva
§ 70: un componente che chiede pacchetti sproporzionati a un beneficio visivo piccolo si adatta
a mano, non si installa.

## 5. Cronologia

| Data | Cambiamento |
|---|---|
| 2026-09-23 | Creato `package.json`; `motion` 13.4.1 e `esbuild` 0.28.2 fissati; pesi misurati; budget fissato. |
| 2026-09-24 | `@fontsource/ibm-plex-sans` e `@fontsource/ibm-plex-mono` 5.3.0 come devDependencies: sorgente dei font dell'interfaccia V4 (dieci woff2, 184 KB); Fira Sans e Fira Mono ritirati (dieci woff2, 310 KB). `SPRING_SOFT` / `SPRING_SNAPPY` esportate da `static/js/src/motion.js`. |
| 2026-11-29 | ILE-7.0 (mandato correttivo del titolare, «PREMIUM LEGALTECH 2027»): `motion` 14.14.0 torna come devDependency (un solo motore, importato solo da `static/js/src/moto/engine.js`, presente solo in `home.js`) e `@fontsource/plus-jakarta-sans` 5.3.0 come sorgente del font display (`v5-jakarta-600.woff2`); «ILE Serif» ritirato. |
