# AI Software House — RC2

Controller privato per una VPS Ubuntu 24.04, 4 vCPU, 8 GB RAM. Interfaccia italiana, tre identità virtuali e integrazione con Roving Office attraverso AOP. **Release candidate locale, non una v1.0 collaudata in produzione.** Nessun account o VPS viene configurato automaticamente da ChatGPT.

## Funzioni

- Creazione di più progetti da un obiettivo, anche da un repository GitHub esistente.
- Alex elabora un piano strutturato, con 1–3 incarichi. Tre worker indipendenti eseguono gli incarichi compatibili in parallelo; un worker per ruolo.
- Clone Git separato per ogni incarico, merge locale serializzato, blocco e conservazione della bozza in caso di conflitto.
- Sam esamina il codice integrato. Esito negativo: fino a due cicli di riparazione e nuova revisione. Esito positivo: attesa approvazione umana del commit. Il risultato del reviewer è una valutazione AI, non una certificazione di correttezza.
- Database SQLite persistente: stato, dipendenze, eventi, risultati, approvazioni. Documenti PLAN e REVIEW richiesti agli agenti; i riepiloghi e i commit sono memorizzati anche se le sessioni finiscono.
- Quota condivisa: rilevazione conservativa degli errori del provider, blocco delle nuove partenze, ripresa manuale o all'ora di reset indicata dall'operatore. Gli agenti già attivi non sono forzatamente terminati. Non c'è rotazione di account. Le quote effettive non sono esposte dalla dashboard.
- Recupero delle bozze: un tentativo interrotto rimane sul disco; su richiesta o dopo un limite riconosciuto, il nuovo checkout incorpora il checkpoint precedente se non ci sono conflitti. Non è il ripristino esatto del contesto interno del modello.
- Dashboard, registro eventi, download ZIP dei file tracciati, riepilogo commit e anteprima HTML semplificata senza script, CSS del progetto, immagini esterne o backend. Per app dinamiche serve un ambiente di staging isolato, non incluso.
- Pubblicazione su GitHub **solo** da comando esplicito, dopo approvazione del commit. Crea un branch dedicato; non apre automaticamente PR, non esegue merge remoto o deploy.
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

Estrarre l'archivio in `~/ai-software-house-rc2`. Dopo aver verificato il codice e installato i prerequisiti:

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

Il setup rifiuta l'utente root, esegue i test, scarica Roving Office se assente, registra le versioni e configura due servizi systemd utente. Per mantenere i servizi attivi dopo logout è necessario il lingering dell'utente (`sudo loginctl enable-linger "$USER"`, se autorizzato). Entrambi i server ascoltano su loopback. Non pubblicare le porte 8080 e 8765. Accedi con tunnel SSH da un dispositivo autorizzato:

```
ssh -N -L 8765:127.0.0.1:8765 -L 8080:127.0.0.1:8080 utente@IP_VPS
```

Dashboard: http://127.0.0.1:8765. Il collegamento Roving appare quando il file `~/.roving-office/endpoint.json` contiene URL e keycard locali. Nell'ufficio scegli la sorgente Codex e la scena `ai-software-house`. Non configurare contemporaneamente i hook del plugin per queste sessioni, altrimenti potresti avere duplicati. In caso di problemi, controlla il debuglog di Roving Office e gli eventi ricevuti, non solo il movimento degli avatar.

## Gestione e sicurezza

- Demo e live hanno database separati in `~/.local/share/ai-software-house/{demo,live}`. Il prototipo v0.3 non è migrato automaticamente.
- Il controller è progettato per un solo operatore con accesso SSH, non per un server multiutente pubblico. In modalità live la dashboard richiede anche autenticazione HTTP Basic con password casuale generata al primo avvio, utente `office`. Leggi la password dal file `~/.local/share/ai-software-house/live/dashboard-password` (permessi 0600). Non inviare la password in chat. Il tunnel SSH rimane obbligatorio. La password protegge il controller, non il ricevitore Roving Office. Usa una VPS dedicata, non esporre via reverse proxy pubblico.
- Il runner chiede `workspace-write`, rete dei comandi disabilitata e nessuna elevazione automatica; non usare `danger-full-access`. I checkout separati non sono una sandbox di sicurezza completa. Usa solo repository affidabili e nessun segreto di produzione sul server. Controlla configurazioni Codex, MCP, plugin e permessi aziendali. I log locali possono contenere dati sensibili. Nessuna garanzia che tutti i segreti siano filtrati da ogni output.
- Se il sandbox Linux o i vincoli amministrativi impediscono l'esecuzione, correggere la configurazione secondo la documentazione ufficiale, senza disattivare le protezioni.
- Niente esecuzione automatica del codice prodotto come server pubblico. La preview mostra struttura testuale HTML; per applicazioni reali serve un ambiente di staging segregato. Non utilizzare dati clienti in fase di prova.
- GitHub: HTTPS pubblico o SSH con accesso al repo già configurato (preferibilmente una chiave dedicata con privilegi minimi). Le credenziali non si inseriscono nell'URL. Il controller disabilita configurazione Git globale e hook; HTTPS privato con credential helper non è previsto. Per push esplicito eseguito dall'operatore, dopo approvazione:

```
python3 office.py --mode live publish --project 1
```

  Ispeziona il branch e apri una pull request manualmente. Il commit approvato viene controllato nuovamente prima del push. Un progetto locale può essere esportato in ZIP (controlla eventuali segreti **tracciati** prima di condividere).
- Backup: ferma il servizio `ai-house`, salva la directory dati, poi riavvia. I checkout e log sono mantenuti e crescono; monitorare lo spazio disco, pulizia manuale dopo backup. Per consultare i log: `journalctl --user -u ai-house -u ai-roving` e `runs/<run_id>/events.jsonl`/`stderr.log`.
- Pausa agente: impedisce nuovi incarichi; non interrompe quello in corso. Stop del servizio interrompe i processi live, conservando i checkout. Se crash durante merge o salvataggio, verificare stato Git e database prima di ripetere l'incarico.

## Collaudo indipendente dei software prodotti (RC2)

In modalità live, l’approvazione è bloccata finché il commit corrente non supera un test indipendente dal verdetto dell’AI. La demo conserva il flusso precedente. Il risultato, il digest dell’immagine, il comando, il commit e il log sono registrati nel database. L’operatore sceglie il comando di test: non viene accettato un comando suggerito automaticamente dal modello. Per ora il profilo si avvia da CLI; la dashboard mostra il risultato.

Serve Podman rootless configurato e un’immagine di test attendibile, già presente localmente e identificata tramite digest SHA256. Esempio schematico (sostituire immagine e digest con quelli effettivi):

```
python3 office.py --mode live check --project 1 \
  --image 'REGISTRY/IMMAGINE@sha256:DIGEST_REALE' \
  --argv '["python", "-m", "unittest", "discover", "-s", "tests"]'
```

Il runner esporta esclusivamente i file tracciati del commit, rifiuta link e percorsi speciali, esegue il comando in container senza rete, senza privilegi aggiunti, con filesystem in sola lettura, CPU, memoria, processi e tempo limitati. Non monta il database, Git, le credenziali o il socket Podman. Il profilo deve contenere già le dipendenze richieste e il test deve poter girare senza modificare i sorgenti. Non si tratta di una VM o di una garanzia contro ogni vulnerabilità; usare immagini affidabili e verificare la configurazione rootless. Podman non è disponibile nell’ambiente in cui è stato preparato il pacchetto: i test locali verificano costruzione del comando, esportazione, blocco delle approvazioni e registrazione tramite runner sostitutivo, non l’esecuzione container effettiva.

## Collaudo eseguito e accettazione finale

`TEST-RESULTS.txt` contiene i risultati dei test locali. `python3 -m unittest discover -s tests -v` ripete i test senza servizi esterni; `node --check web/app.js` e `bash -n setup.sh` controllano la sintassi. Test eseguiti con Python 3.13, Git 2.47 e Node 22 per la sola sintassi JS; Roving Office richiede Node 24 o superiore.

Restano obbligatori prima di chiamare il prodotto v1.0: avvio su Ubuntu 24.04 con systemd, verifica sandbox e CLI Codex reale; un progetto live con 3 sessioni simultanee; verifica HTTP AOP e avatar sul server Roving reale; interruzione e ripresa autentica dopo un limite; prova clone/push autorizzata su repo di test; verifica della sicurezza sul server, esecuzione reale del profilo Podman e anteprima dinamica (non inclusa). In questo ambiente `codex` non è installato e `git ls-remote` verso GitHub non riesce a risolvere il dominio. Non sono stati verificati i servizi systemd sul server finale né le credenziali reali. Non è stata installata la tua VPS.

Fonti tecniche:
- https://developers.openai.com/blog/eval-skills
- https://therovingoffice.com/docs/developer/protocol/aop-spec.html
- https://therovingoffice.com/docs/developer/developing.html
- https://github.com/atlassian-labs/roving-office
- https://github.com/openai/symphony
- https://openai.com/policies/services-agreement/

- https://docs.podman.io/en/latest/markdown/podman-run.1.html
