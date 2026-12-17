# AI Software House v0.3 — VPS privata
Assunzioni: Ubuntu/Linux con systemd, Python 3.10+, utente dedicato non root. Un solo account Codex autorizzato; tre ruoli logici, un worker sequenziale per evitare scritture concorrenti nello stesso checkout. Nessun cambio account. Il controller locale sostituisce Symphony per questa versione.

## Installazione
Dal PC: `scp ai-software-house-v0.3.zip UTENTE@IP_VPS:~/`.
Sulla VPS, come utente non root:
```
unzip ai-software-house-v0.3.zip -d ~
cd ~/ai-office-v3
bash install.sh
```
Dal PC, in un terminale separato:
```
ssh -N -L 8765:127.0.0.1:8765 -L 8080:127.0.0.1:8080 UTENTE@IP_VPS
```
Apri http://127.0.0.1:8765. Non aprire 8765 o 8080 nel firewall pubblico. Limitare l'accesso SSH a utenti fidati; il controller non ha autenticazione applicativa. Non usare su server multiutente non fidato. Per persistenza dopo logout l'amministratore può eseguire `sudo loginctl enable-linger UTENTE`.

## Test senza AI
`systemctl --user start office-worker` avvia il worker in modalità demo. Crea un progetto e approva le tre fasi; nessun codice viene prodotto. `systemctl --user stop office-worker` lo ferma. Tenere separati dati demo e reali: a worker e dashboard fermi archiviare office.db prima di passare al reale (non cancellare i dati senza backup).

## Codex reale
Installare Node e Codex secondo https://developers.openai.com/codex/cli/; autenticarsi personalmente con `codex login --device-auth` se supportato, verificare `codex login status`. Installare il CLI in un PATH accessibile al servizio systemd (verificare PATH, non presupporre nvm). Non inserire password o token nella dashboard. Creare un clone Git di prova senza segreti, con privilegi minimi e branch dedicato. Configurare worker.env con PROJECT_DIR=/percorso/assoluto/clone e DEMO_FLAG= (vuoto). Avviare il worker solo dopo aver verificato sandbox, accesso al repo e autenticazione. Verificare sempre diff e test prima di approvare. Nessun push/deploy automatico richiesto; i prompt non sono una barriera di sicurezza, perciò non fornire credenziali di scrittura al worker. La pausa impedisce nuovi task, non interrompe uno in corso. Gli errori di quota riconosciuti per testo bloccano tutta la coda; riprovare manualmente solo dopo disponibilità e verifica delle modifiche. Il retry crea una nuova esecuzione, non riprende la sessione originale. Per crash: fermare worker, verificare assenza di processi Codex residui, poi `python3 office.py recover` e controllare il checkout. Limiti e messaggi reali ancora da collaudare.

## Roving Office (integrazione ufficiale da collaudare)
Seguire https://therovingoffice.com/docs/user/install.html e https://therovingoffice.com/docs/user/sources/codex.html. Nel checkout upstream, con Node compatibile, eseguire `npm run serve` e, in un altro terminale dello stesso utente, `npm run connect:codex:dry`, `npm run connect:codex`, `npm run connect:codex:status`. Verificare i comandi hook in una nuova sessione Codex tramite /hooks e autorizzare solo quelli attesi. Verificare bind e firewall prima di avviare: non esporre il servizio o endpoint AOP su Internet. Usare il tunnel già indicato e il link nella dashboard. Avviare un task di prova, verificare la comparsa di una sessione reale nell'ufficio. Roving Office rappresenta sessioni, non ruoli permanenti; non garantiamo tre avatar fissi o eventi da codex exec fino a test live. Non include server upstream né installazione automatica di terze parti. Per persistenza di Roving Office usare il metodo upstream o un servizio dedicato dopo aver verificato configurazione e sicurezza.

## Limiti
Test locali con mock, non autenticazione reale; niente Symphony, worktree paralleli, ripresa thread, monitoraggio quote numeriche, push GitHub automatico o deploy live. Un solo progetto/checkout per worker; non riusare la stessa coda per progetti diversi. Non esporre dashboard, DB o log; possono contenere dati sensibili. Nessuna rotazione credenziali.
