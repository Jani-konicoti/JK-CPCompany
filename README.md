# AI Software House v0.2
Ubuntu 24.04, Python 3.10+. Controller locale con SQLite, tre ruoli e dipendenze fra task. Nessuna libreria Python esterna. Non contiene credenziali.

## VPS
Come utente non root, estrarre in ~/ai-office-v2. Eseguire `python3 -m unittest -v` e `python3 office.py serve`. Dal PC: `ssh -L 8765:127.0.0.1:8765 utente@IP_VPS`; aprire http://127.0.0.1:8765. Non esporre la porta in Internet. Per persistenza: `mkdir -p ~/.config/systemd/user; cp deploy/office.service ~/.config/systemd/user/; systemctl --user daemon-reload; systemctl --user enable --now office.service`. L'amministratore può abilitare linger per l'utente con `sudo loginctl enable-linger NOME_UTENTE`.

## Prova senza AI
Creare un progetto nella dashboard e avviare in tre terminali `python3 office.py run alex . --demo --loop`, analogamente max e sam. Approvare ogni fase per sbloccare la successiva. La simulazione non produce file. Fermare i worker con Ctrl+C. Non riutilizzare i task demo per un progetto reale.

## Codex reale
Installare CLI da https://developers.openai.com/codex/cli/ e autenticarsi come utente autorizzato. Avviare un worker `python3 office.py run alex /percorso/repo --loop` (senza demo). Usare una copia di prova senza segreti. Questa versione usa il contesto di autenticazione locale, non implementa utenti remoti o isolamento fra identità. Per test sequenziali del progetto usare lo stesso repository di prova per le tre fasi; NON eseguire task indipendenti in parallelo sullo stesso checkout. Worktree e trasferimento dei commit fra agenti sono ancora da integrare. Non effettua push, merge o deploy automatici. Approvare solo dopo verifica degli artefatti. La pausa impedisce nuovi task, non interrompe quelli attivi. Gli errori, inclusi eventuali limiti di quota, bloccano il task; il retry è manuale e non cambia account. Dopo crash, verificare che non esista più il processo prima di recuperare un task running modificando lo stato nel DB. Non condividere il DB: può contenere dati sensibili. Non usare account multipli per aggirare quote.

## Roving Office
Installare separatamente https://github.com/atlassian-labs/roving-office secondo README upstream. Seguire https://therovingoffice.com/docs/user/sources/codex.html per installare il plugin ufficiale nello stesso ambiente utente di Codex e configurare un ufficio privato. Verificare `/hooks` e `npm run connect:codex:status` nel checkout di Roving Office. L'adattatore ufficiale è il ponte verso l'ufficio; questa release non include un bridge AOP proprio. Gli eventi generati da codex exec e la visibilità nell'ufficio devono essere verificati dal vivo. Non esporre endpoint o token AOP. Symphony non è ancora integrato: il controller locale sostituisce temporaneamente la coda.
