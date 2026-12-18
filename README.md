# AI Software House — RC5

Dashboard privata in italiano per assegnare progetti ad agenti Codex, seguire il lavoro in Roving Office, collaudare una consegna e approvarne il commit. Include fino a otto profili, tre sessioni simultanee, chat interna, staging e backup.

## Avvio locale in modalità demo

Usa Docker con container Linux e Docker Compose. Dalla root del repository:

```sh
docker compose up -d --build --wait
docker compose ps
```

Apri **http://127.0.0.1:8765**. Crea un progetto per avviare pianificazione, esecuzione e revisione dimostrative. Il collegamento Roving Office apre l'ufficio privato sulla porta 8080. Per distinguere l'attività demo da quella reale, il controller invia eventi AOP solo in live.

Le porte 8765, 8766 e 8080 sono pubblicate su loopback. Se 8080 è già occupata, copia `.env.example` in `.env` e cambia `OFFICE_ROVING_PORT`, ad esempio a `18080`. Per accesso remoto privato, inoltra le tre porte su SSH. Con la porta Roving predefinita:

```sh
ssh -N -L 8765:127.0.0.1:8765 -L 8766:127.0.0.1:8766 -L 8080:127.0.0.1:8080 utente@server
```

Usa l'indirizzo `127.0.0.1` per mantenere coerenti le origini di dashboard, iframe e staging. `docker compose down` ferma lo stack conservando i volumi. `docker compose logs -f controller worker runner roving` mostra i log dei servizi.

## Modalità live

Da **Ufficio operativo → Profili dei dipendenti virtuali** puoi scegliere modello e ragionamento per ogni agente. Il valore iniziale è GPT-6.2 Sol (`gpt-6.2-sol`) con Light (`low`). Usa identificativi e livelli disponibili nel tuo account Codex. Le modifiche si applicano dal prossimo incarico avviato.

Imposta `OFFICE_MODE=live` in `.env`. Autentica un solo utente Codex autorizzato nel volume dedicato e avvia i servizi:

```sh
docker compose run --rm --no-deps --build worker codex login --device-auth
docker compose run --rm --no-deps worker codex login status
docker compose up -d --build --wait
```

La dashboard richiede l'utente `office` e la password salvata al primo avvio. Per leggerla in un terminale privato usa `docker compose exec controller cat /data/live/dashboard-password`. Il worker resta in attesa finché Codex non risulta autenticato e verifica il sandbox prima di prelevare un task. `docker compose exec -T worker python codex_policy.py` verifica il sandbox senza invocare un modello. Il kernel Linux deve consentire i namespace utente non privilegiati per Bubblewrap e il profilo AppArmor del worker, predefinito a `unconfined`, può essere sostituito con uno compatibile tramite `OFFICE_WORKER_APPARMOR`.

La quota Codex è condivisa. Una rilevazione di limite sospende nuove partenze. Dopo il reset effettivo, riprendi la coda dalla dashboard o indica l'orario. Le bozze restano nei checkout, consultabili in `/data/live/runs`. Pause e ripresa operano anche sui profili aggiuntivi.

Con il worker live attivo, i profili restano visibili in Roving Office tra gli incarichi. Roving decide le attività di pausa e può farli passeggiare, bere o sedere sul divano se c’è posto. La presenza inattiva non avvia sessioni Codex.

Un incarico di sviluppo bloccato al primo tentativo viene riprovato una volta con la sua bozza quando gli altri incarichi paralleli hanno terminato e il codice integrato è cambiato. La revisione distingue i difetti dalle prove di rete da eseguire nello staging o nel collaudo Docker.

Per repository GitHub pubblici usa un URL HTTPS. Per accesso privato usa un URL SSH e configura `id_ed25519` e `known_hosts` verificato nel volume `git-ssh` del controller con permessi privati e proprietario UID 1000. Il nome predefinito del volume è `ai-software-house_git-ssh`. Per importare i file da una directory privata esterna al checkout, usa un container temporaneo con la directory in sola lettura e il volume di destinazione in scrittura:

```sh
docker compose run --rm --no-deps -v ai-software-house_git-ssh:/keys -v /percorso/ssh-privato:/import:ro controller sh -ec 'umask 077; install -m 600 /import/id_ed25519 /keys/id_ed25519; install -m 600 /import/known_hosts /keys/known_hosts'
```

Usa il nome del volume del tuo progetto se passi `-p`. Verifica il fingerprint di GitHub attraverso la documentazione ufficiale prima di popolare `known_hosts`. I repo dei progetti possono essere pubblicati su un branch dedicato con il pulsante **Pubblica branch GitHub** dopo approvazione e conferma esplicita. Le PR e il merge remoto restano a carico del titolare.

## Collaudo e staging dei software generati

In live seleziona **Configura collaudo** quando un progetto è in revisione. Fornisci un'immagine attendibile, già scaricata nel motore Docker locale, con nome e digest SHA256 e senza direttive `VOLUME`. Fornisci il comando come array JSON, ad esempio `["python3","-B","-m","unittest","discover","-s","tests"]`. L'approvazione richiede che il collaudo passi sul commit corrente.

Per **Avvia anteprima web**, l'immagine deve contenere il runtime, le dipendenze e `python3` per il client HTTP interno. Un esempio è `["python3","-m","http.server","8000","--bind","127.0.0.1"]` su porta interna 8000. La sessione dura al massimo 30 minuti. Il gateway privato usa un token temporaneo e supporta link relativi, GET, HEAD, POST semplici e risposte fino a 2 MiB. Le richieste POST hanno un limite di 256 KiB. File temporanei scrivibili vanno in `/tmp`. Il codice JavaScript dell'app gira nel browser dell'operatore.

Il runner è l'unico servizio a cui Compose monta il socket Docker. Usa un canale locale distinto per accettare gli snapshot dal controller. I job sono privi di rete e ricevono solo il volume dello snapshot in sola lettura. Usa immagini e progetti affidabili e tieni i segreti fuori dai sorgenti tracciati. Per i confini di fiducia e le limitazioni vedi [ARCHITECTURE](docs/ARCHITECTURE.md).

## Backup, ripristino e portabilità

La dashboard scarica gli archivi creati manualmente o con il backup giornaliero opt-in durante l'inattività del worker. Conserva fino a sette archivi locali di massimo 100 MiB. Ogni archivio contiene SQLite e un bundle Git per progetto con la branch integrata. Password, credenziali, bozze, log e file non tracciati sono esclusi. Custodisci copie private fuori dallo stack.

Per un archivio RC4 o RC5 fidato e una modalità ancora priva di dati nel volume, ferma controller e worker. Monta la directory dell'archivio in sola lettura e ripristina in una nuova directory coerente con la modalità del manifest. Esempio per un archivio live:

```sh
docker compose stop controller worker
docker compose run --rm --no-deps -v /percorso/backup:/backup:ro controller \
  python tools/restore_backup.py /backup/backup.zip /data/live --trusted-backup
```

Se `/data/live` esiste, usa un volume nuovo o una directory alternativa e verifica il contenuto prima di adottarla. Per una migrazione offline con log e bozze, conserva una copia completa della directory RC4, trasferiscila nel volume dati sotto la modalità corretta e verifica proprietà UID 1000, permessi e riferimenti Git. Le credenziali si configurano separatamente. La cronologia dalla dashboard ripristina invece il contenuto di un commit antenato creando un nuovo commit da revisionare.

## Test della RC5

```sh
docker compose run --rm --build tests
docker compose up -d --build --wait
docker compose exec -T worker python codex_policy.py
docker pull python:3.12-slim-bookworm@sha256:44cf1793efa7c7a476bb0f2cff81443f4a072c90c1cb127e2924933daa3e8c64
docker compose run --rm --build integration
docker compose run --rm --build browser
```

`tests` copre le regressioni RC1–RC4 e controlla la sintassi JavaScript. `integration` richiede la modalità demo e aggiunge un progetto di prova al suo database. Esegue anche collaudo e staging sul motore Docker reale con un database live temporaneo e invia eventi AOP al server Roving reale. `browser` esegue Chromium con sandbox per la dashboard e un backend staging simulato. Il percorso di accettazione live e i risultati verificati sono nella [ROADMAP](docs/ROADMAP.md).

Per il contesto storico e le scelte, vedi [PROJECT_CONTEXT](docs/PROJECT_CONTEXT.md) e [DECISIONS](docs/DECISIONS.md). Gli script systemd e i risultati storici RC4 sono conservati per riferimento. L'avvio RC5 usa Compose.
