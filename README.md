# AI Software House — RC4

Controller privato per una VPS Ubuntu 24.04, 4 vCPU, 8 GB RAM. Interfaccia italiana, tre identità virtuali iniziali (fino a otto profili) e integrazione con Roving Office attraverso AOP. **Release candidate locale, non una v1.0 collaudata in produzione.** Nessun account o VPS viene configurato automaticamente da ChatGPT.

## Funzioni

- Creazione di più progetti da un obiettivo, anche da un repository GitHub esistente.
- Alex elabora un piano strutturato, con 1–3 incarichi. Fino a tre worker indipendenti eseguono gli incarichi compatibili in parallelo; un incarico attivo per profilo.
- Clone Git separato per ogni incarico, merge locale serializzato, blocco e conservazione della bozza in caso di conflitto.
- Sam esamina il codice integrato. Esito negativo: fino a due cicli di riparazione e nuova revisione. Esito positivo: attesa approvazione umana del commit. Il risultato del reviewer è una valutazione AI, non una certificazione di correttezza.
- Database SQLite persistente: stato, dipendenze, eventi, risultati, approvazioni. Documenti PLAN e REVIEW richiesti agli agenti; i riepiloghi e i commit sono memorizzati anche se le sessioni finiscono.
- Quota condivisa: rilevazione conservativa degli errori del provider, blocco delle nuove partenze, ripresa manuale o all'ora di reset indicata dall'operatore. Gli agenti già attivi non sono forzatamente terminati. Non c'è rotazione di account. Le quote effettive non sono esposte dalla dashboard.
- Recupero delle bozze: un tentativo interrotto rimane sul disco; su richiesta o dopo un limite riconosciuto, il nuovo checkout incorpora il checkpoint precedente se non ci sono conflitti. Non è il ripristino esatto del contesto interno del modello.
- Dashboard, registro eventi, download ZIP dei file tracciati, riepilogo commit e anteprima HTML semplificata; la RC3 aggiunge uno staging HTTP temporaneo per applicazioni compatibili.
- Pubblicazione su GitHub **solo** da azione esplicita nella dashboard o CLI, dopo approvazione del commit. Crea un branch dedicato; non apre automaticamente PR, non esegue merge remoto o deploy.
- Adattatore AOP locale: eventi sessione, turn, heartbeat e classi di tool selezionate dalla traccia JSONL Codex; niente prompt, comandi o percorsi inviati al visualizzatore. Ogni sessione avviata ha nome e colore. Gli avatar possono lasciare la stanza quando la sessione termina: Roving Office decide la grafica. Non viene utilizzato il plugin hook, per evitare duplicazioni. L'adattatore è implementato in base alla specifica pubblica ma non provato contro il server upstream reale.

## Flusso

```
Obiettivo → Alex (piano)
              ↓
  incarichi compatibili (Alex / Max / Sam, max 3)
              ↓ merge locali serializzati
           Sam (QA)
         /          \
   correzione      approvazione umana → ZIP / branch GitHub
   max 2 cicli
```

Il controller sostituisce Symphony per questo workflow. Non è una implementazione completa della specifica Symphony e non richiede Elixir/Linear. Roving Office non è incluso nell'archivio: `setup.sh` scarica il repository ufficiale, senza redistribuire gli asset. I commit/versioni effettivi vengono registrati quando installi; prima dell'uso live verifica le versioni e il codice upstream. Non esegue aggiornamenti automatici.

## Quando deciderai di installare (non è necessario farlo ora)

Prerequisiti: utente Linux dedicato non root, Python 3.12+, Git, Node.js >=24, npm, systemd user, accesso SSH, spazio per i checkout e log. Per live serve Codex CLI ufficiale autenticato **con un unico utente autorizzato**, con workspace Business consentito. Gli account dello stesso utente non vengono alternati per superare le quote. Il controller non usa API key a pagamento per conto proprio; eventuali crediti e restrizioni dipendono dal piano e dalle impostazioni dell'organizzazione.

Estrarre l'archivio in `~/ai-software-house-rc4`. Dopo aver verificato il codice e installato i prerequisiti:

```
bash setup.sh demo
```

La demo usa file fittizi, non invia richieste AI né eventi Codex al 3D. Per live, dopo aver eseguito il collaudo di accettazione:

```
npm install -g @openai/codex
codex login --device-auth
codex login status
bash setup.sh live
```

Il setup rifiuta l'utente root, esegue i test, scarica Roving Office se assente, registra le versioni e configura due servizi systemd utente. Per mantenere i servizi attivi dopo logout è necessario il lingering dell'utente (`sudo loginctl enable-linger "$USER"`, se autorizzato). I server ascoltano su loopback. Non pubblicare le porte 8080, 8765 e 8766. Accedi con tunnel SSH da un dispositivo autorizzato:

```
ssh -N -L 8765:127.0.0.1:8765 -L 8080:127.0.0.1:8080 -L 8766:127.0.0.1:8766 utente@IP_VPS
```

Dashboard: http://127.0.0.1:8765 (usare esattamente questo host, non localhost, per la preview). Il collegamento Roving appare quando il file `~/.roving-office/endpoint.json` contiene URL e keycard locali. Nell'ufficio scegli la sorgente Codex e la scena `ai-software-house`. Non configurare contemporaneamente i hook del plugin per queste sessioni, altrimenti potresti avere duplicati. In caso di problemi, controlla il debuglog di Roving Office e gli eventi ricevuti, non solo il movimento degli avatar.

## Gestione e sicurezza

- Demo e live hanno database separati in `~/.local/share/ai-software-house/{demo,live}`. Il prototipo v0.3 non è migrato automaticamente.
- Il controller è progettato per un solo operatore con accesso SSH, non per un server multiutente pubblico. In modalità live la dashboard richiede anche autenticazione HTTP Basic con password casuale generata al primo avvio, utente `office`. Leggi la password dal file `~/.local/share/ai-software-house/live/dashboard-password` (permessi 0600). Non inviare la password in chat. Il tunnel SSH rimane obbligatorio. La password protegge il controller, non il ricevitore Roving Office. Usa una VPS dedicata, non esporre via reverse proxy pubblico.
- Il runner chiede `workspace-write`, rete dei comandi disabilitata e nessuna elevazione automatica; non usare `danger-full-access`. I checkout separati non sono una sandbox di sicurezza completa. Usa solo repository affidabili e nessun segreto di produzione sul server. Controlla configurazioni Codex, MCP, plugin e permessi aziendali. I log locali possono contenere dati sensibili. Nessuna garanzia che tutti i segreti siano filtrati da ogni output.
- Se il sandbox Linux o i vincoli amministrativi impediscono l'esecuzione, correggere la configurazione secondo la documentazione ufficiale, senza disattivare le protezioni.
- Niente esecuzione automatica del codice prodotto come server pubblico. La preview statica mostra struttura testuale HTML. Lo staging RC3 usa un container temporaneo e un gateway HTTP separato. Non è adatto a codice non fidato o a segreti di produzione. Non utilizzare dati clienti in fase di prova.
- GitHub: HTTPS pubblico o SSH con accesso al repo già configurato (preferibilmente una chiave dedicata con privilegi minimi). Le credenziali non si inseriscono nell'URL. Il controller disabilita configurazione Git globale e hook; HTTPS privato con credential helper non è previsto. Per push esplicito eseguito dall'operatore, dopo approvazione, usare il pulsante dedicato oppure:

```
python3 office.py --mode live publish --project 1
```

  Ispeziona il branch e apri una pull request manualmente. Il commit approvato viene controllato nuovamente prima del push. Un progetto locale può essere esportato in ZIP (controlla eventuali segreti **tracciati** prima di condividere).
- Backup: ferma il servizio `ai-house`, salva la directory dati, poi riavvia. I checkout e log sono mantenuti e crescono; monitorare lo spazio disco, pulizia manuale dopo backup. Per consultare i log: `journalctl --user -u ai-house -u ai-roving` e `runs/<run_id>/events.jsonl`/`stderr.log`.
- Pausa agente: impedisce nuovi incarichi; non interrompe quello in corso. Stop del servizio interrompe i processi live, conservando i checkout. Se crash durante merge o salvataggio, verificare stato Git e database prima di ripetere l'incarico.

## Collaudo indipendente dei software prodotti (RC2)

In modalità live, l’approvazione è bloccata finché il commit corrente non supera un test indipendente dal verdetto dell’AI. La demo conserva il flusso precedente. Il risultato, il digest dell’immagine, il comando, il commit e il log sono registrati nel database. L’operatore sceglie il comando di test: non viene accettato un comando suggerito automaticamente dal modello. Il profilo si avvia anche dalla dashboard; la CLI rimane disponibile.

Serve Podman rootless configurato e un’immagine di test attendibile, già presente localmente e identificata tramite digest SHA256. Esempio schematico (sostituire immagine e digest con quelli effettivi):

```
python3 office.py --mode live check --project 1 \
  --image 'REGISTRY/IMMAGINE@sha256:DIGEST_REALE' \
  --argv '["python", "-m", "unittest", "discover", "-s", "tests"]'
```

Il runner esporta esclusivamente i file tracciati del commit, rifiuta link e percorsi speciali, esegue il comando in container senza rete, senza privilegi aggiunti, con filesystem in sola lettura, CPU, memoria, processi e tempo limitati. Non monta il database, Git, le credenziali o il socket Podman. Il profilo deve contenere già le dipendenze richieste e il test deve poter girare senza modificare i sorgenti. Non si tratta di una VM o di una garanzia contro ogni vulnerabilità; usare immagini affidabili e verificare la configurazione rootless. Podman non è disponibile nell’ambiente in cui è stato preparato il pacchetto: i test locali verificano costruzione del comando, esportazione, blocco delle approvazioni e registrazione tramite runner sostitutivo, non l’esecuzione container effettiva.

## Staging HTTP temporaneo e controllo 3D (RC3)

Nessuna notifica Telegram, bot, webhook o servizio esterno è integrato. Le operazioni restano nella dashboard privata.

- Nel riquadro di un progetto in revisione o approvato, **Avvia anteprima web** apre un profilo manuale: immagine locale attendibile con digest SHA256, comando come array JSON e porta interna (1024–65535). Non vengono eseguiti comandi scelti dal modello senza approvazione dell'operatore. Serve un'immagine contenente `python3`, il runtime e le dipendenze dell'applicazione già installate. Nessun download automatico durante la prova.
- Esempio di applicazione compatibile: un'app Python che ascolta su `127.0.0.1:8000`, con HTML e API raggiunte mediante percorsi relativi come `fetch('api')`. Il comando può essere `["python3", "app.py"]` (array JSON). Per contenuti puramente statici può essere `["python3", "-m", "http.server", "8000", "--bind", "127.0.0.1"]`. Non inserire password o token nel profilo.
- Viene esportato il commit Git corrente, solo file tracciati, senza `.git`, credenziali non tracciate o directory dei worker. Un container Podman rootless con rete `none`, sorgenti in sola lettura, utente non privilegiato, capacità rimosse e limiti di risorse esegue il comando. I dati modificabili devono essere temporanei in `/tmp`. Una sessione alla volta, durata massima 30 minuti. Ferma anteprima arresta il container e rimuove lo snapshot. In caso di crash il timeout del container è un'ulteriore protezione; possono restare file temporanei da rimuovere manualmente.
- Il gateway non pubblica porte Podman: usa `podman exec` con un client HTTP fisso dentro il container per inoltrare richieste a `127.0.0.1` sulla porta interna. La porta 8766 del gateway è solo loopback e richiede un token casuale temporaneo nell'URL. GET, HEAD e POST semplici, risposta max 2 MiB, corpo POST max 256 KiB. Non inoltra cookie, Authorization o header del browser eccetto il tipo di contenuto consentito. Niente redirect, WebSocket, SSE, upload multipart, login basati su cookie, servizi esterni o percorsi assoluti. Non è un reverse proxy universale. Usare percorsi relativi; framework con router o build a percorsi assoluti richiedono adattamenti. I profili non sono salvati per scelta di sicurezza.
- L'iframe separa l'origine del controller (8765) dallo staging (8766); CSP e sandbox riducono le capacità del codice. Il JavaScript dell'app gira comunque nel browser: questo non è un isolamento di sicurezza assoluto. L'origine è riutilizzata tra sessioni, non usare dati personali o credenziali, preferire un profilo browser dedicato. L'immagine e i sorgenti devono essere affidabili; eventuali segreti **tracciati** finirebbero nello snapshot. Nessun deploy pubblico.
- **Mostra ufficio 3D** tenta di incorporare il Roving Office upstream dalla porta 8080. Se upstream vieta l'iframe o richiede funzionalità non concesse dalla sandbox, rimane il collegamento esterno ufficiale. L'integrazione visiva effettiva non è ancora collaudata. Gli eventi AOP e le animazioni rimangono gestiti dal bridge già presente in RC2.
- **Configura collaudo** invia il profilo indipendente con autenticazione e token CSRF. **Pubblica branch GitHub** richiede conferma esplicita e commit già approvato; nessun merge o pull request automatico.

La RC3 ha introdotto questi componenti ma non ha eseguito Podman reale, Roving Office o Codex autenticato. I test HTTP utilizzano un backend sostitutivo. Il test browser facoltativo `python3 tools/browser_smoke.py` richiede Playwright e Chromium locali; nell'ambiente di preparazione la navigazione a loopback è stata bloccata dalla policy del browser (`ERR_BLOCKED_BY_ADMINISTRATOR`), quindi non è superato. Non disattivare tale policy. Ripeterlo in un ambiente autorizzato.

## Collaudo eseguito e accettazione finale

`TEST-RESULTS.txt` contiene i risultati dei test locali. `python3 -m unittest discover -s tests -v` ripete i test senza servizi esterni; `node --check web/app.js` e `bash -n setup.sh` controllano la sintassi. Test eseguiti con Python 3.13 e Node 22 per la sola sintassi JS; Roving Office richiede Node 24 o superiore.

Restano obbligatori prima di chiamare il prodotto v1.0: avvio su Ubuntu 24.04 con systemd, verifica sandbox e CLI Codex reale; un progetto live con 3 sessioni simultanee; verifica HTTP AOP e avatar sul server Roving reale; interruzione e ripresa autentica dopo un limite; prova clone/push autorizzata su repo di test; verifica della sicurezza sul server, esecuzione reale del profilo Podman e anteprima dinamica RC3. In questo ambiente `codex` non è installato e `git ls-remote` verso GitHub non riesce a risolvere il dominio. Non sono stati verificati i servizi systemd sul server finale né le credenziali reali. Non è stata installata la tua VPS.

Fonti tecniche:
- https://developers.openai.com/blog/eval-skills
- https://therovingoffice.com/docs/developer/protocol/aop-spec.html
- https://therovingoffice.com/docs/developer/developing.html
- https://github.com/atlassian-labs/roving-office
- https://github.com/openai/symphony
- https://openai.com/policies/services-agreement/

- https://docs.podman.io/en/latest/markdown/podman-run.1.html


## RC4 — gestione aziendale

- **Profili:** modifica nome e specializzazione dei dipendenti oppure aggiungi profili fino a 8 totali. Max 3 incarichi simultanei e una sola autenticazione Codex. Alex conserva la pianificazione iniziale, Sam la revisione e Max le correzioni automatiche; i profili aggiuntivi possono essere scelti dal planner per lo sviluppo o contattati in chat. La pausa impedisce nuovi incarichi, non interrompe quello in corso. Non sono nuovi account o quote. Niente rimozione profili per preservare la cronologia.
- **Chat interna:** seleziona un progetto e un agente, invia una domanda. È un incarico nella stessa coda e può consumare quota in live. Il runner richiede sandbox read-only, non integra il checkout della chat e non modifica il flusso di approvazione. Le ultime cinque risposte della stessa conversazione entrano nel contesto, troncate per dimensione. Il DB conserva i messaggi; la UI mostra quelli compresi negli ultimi 300 task globali. In demo la risposta è esplicitamente fittizia. Non è una chat push in tempo reale, non invia notifiche Telegram o esterne.
- **Supervisione operativa:** pannello deterministico (non una quarta AI) per rilevare task bloccati, quote, agenti in pausa con incarichi in coda e progetti in attesa di intervento/approvazione. Non modifica da solo le autorizzazioni o le quote.
- **Versioni:** cronologia degli ultimi 40 commit. Per un progetto in revisione o approvato senza task di sviluppo aperti, puoi ripristinare il contenuto di un commit antenato creando un nuovo commit; niente reset o force-push. L'approvazione e il collaudo precedenti vengono invalidati, viene accodata una nuova revisione. Il ripristino non equivale a deploy e non ripristina dati di applicazioni esterne.
- **Backup:** manuale dalla dashboard o giornaliero opt-in quando i worker sono inattivi; il controller rifiuta il backup mentre sono in corso incarichi. Usa SQLite Backup API e bundle della branch integrata; verifica i bundle prima di pubblicare l'archivio. Limite 100 MiB, sette archivi locali, download privato. Esclude checkout delle bozze, log, file non tracciati, password dashboard e credenziali. Il contenuto tracciato e i testi del DB possono essere riservati: custodire e trasferire gli archivi in modo sicuro. Il backup locale non protegge da perdita dell'intera VPS: scarica copie su un altro dispositivo. Non sostituisce un backup completo del server.
- **Recupero backup:** da un archivio creato dal tuo controller, `python3 tools/restore_backup.py ARCHIVIO.zip NUOVA_CARTELLA --trusted-backup`. Non sovrascrive una cartella esistente, verifica l'integrità SQLite, confronta i commit Git col manifest, rimuove i riferimenti alle bozze mancanti e disattiva il backup automatico nel nuovo archivio. Il recupero non installa o avvia servizi; ripartire con `--data NUOVA_CARTELLA` e la modalità corretta solo dopo aver verificato il contenuto. Non usare archivi di terzi. I repository sono ripristinati localmente; il remote GitHub rimane nel database del progetto. Le credenziali vanno configurate separatamente.
- **Mobile:** layout a singola colonna e controlli più grandi su schermi piccoli, focus visibile. Verificata la sintassi JS, non l'interazione visiva in un browser reale.

La RC4 migra le colonne dei profili e le tabelle backup del DB RC3 quando riapre la stessa directory dati. Prima di un futuro aggiornamento effettuare comunque un backup offline completo. I test unitari includono una simulazione di recupero in nuova directory. Rimangono i collaudi reali elencati sopra, inclusi Codex, Roving Office, Podman e GitHub. Nessun servizio esterno è stato configurato.

Nuovo tentativo browser RC4: Chromium non parte perché il processo di collaudo gira come root con sandbox abilitata. Non è stato disabilitato il sandbox. Vedi `BROWSER-RESULTS.txt`; il risultato non è incluso nei 61 test unitari/HTTP. Ripetere come utente non root in ambiente autorizzato.
