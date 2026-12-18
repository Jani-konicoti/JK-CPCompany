# Roadmap e stato della RC5

| Area | Stato |
| --- | --- |
| Dashboard e operazioni aziendali | Implementate dalla RC4. Progetti, incarichi, eventi, pause, profili, chat, supervisione, cronologia, download e backup. |
| Orchestrazione | Implementati piano da uno a tre task, dipendenze, tre slot, merge locale, review e due cicli di riparazione. Flusso completo verificato in demo con controller e worker distinti. |
| Dati e portabilità | Volumi Compose e directory separate demo/live. Backup SQLite e Git, rotazione locale e restore non distruttivo coperti dalla suite. Installazione nativa storica e configurazioni della VPS non applicate. |
| Distribuzione RC5 | Build, avvio, porte private e healthcheck con Docker Compose. Il job runner, lo staging e il test indipendente usano il motore Docker locale. |
| Collaudo e staging | Verificati con container effettivi. Le prove esercitano esito negativo e positivo, approvazione vincolata al commit, isolamento del job, risposta HTML e POST attraverso il gateway e stop. |
| Roving Office | Verificati avvio e ingestione AOP HTTP con eventi sintetici sul server reale, ufficio privato e sorgente Codex. L'animazione di avatar da un progetto Codex autenticato rientra nell'accettazione live. |
| Codex | CLI 0.179.0 inclusa nel worker e sandbox eseguibile localmente. Protocollo CLI e retry quota coperti con sostituti in suite. Valutazione del piano/review e quota reale richiedono un account autorizzato. |
| GitHub | Verifica locale di URL, permessi di pubblicazione nell'app e corrispondenza del commit. Clone/push privato con credenziali effettive resta da collaudare dietro approvazione. |
| CI | Workflow GitHub Actions definito per build, regressioni, sandbox, integrazione e Chromium. L'esecuzione ospitata è successiva alla pubblicazione autorizzata del ramo. |

## Prove RC5

Ambiente locale del 18 dicembre 2026 con Docker Desktop Linux, Docker Engine 29.4.3 e Compose 5.1.3. Porta Roving di collaudo 18080 perché la 8080 è occupata da un altro progetto sul PC.

- `docker compose run --rm tests` ha superato 61 test unitari/HTTP e il controllo sintattico JavaScript.
- `docker compose run --rm integration` ha superato tre prove con stack demo, runner Docker reale e Roving Office reale. Per l'API live di collaudo/staging ha usato un DB di test locale.
- La prova Chromium con sandbox ha verificato login, form operatore, iframe, POST e arresto dell'anteprima tramite la dashboard, con backend staging simulato. Il profilo di test comprende le dipendenze del browser e i permessi di namespace necessari.
- Il preflight del worker ha verificato lettura e scrittura del checkout, chat in sola lettura, esclusione dei file credenziali e assenza di accesso alla rete. Questa verifica esegue il sandbox Codex locale.
- Il passaggio demo → live → demo ha verificato Basic Auth, attesa del login Codex, separazione dei database e persistenza dei progetti e della keycard.
- Il tentativo iniziale con i due test CLI simulati ha individuato un mount temporaneo senza esecuzione. La correzione è limitata al servizio di test. L'HTTP 400 citato nel vecchio log WSL non è stato riprodotto come anomalia.

## Accettazione live ancora da eseguire

1. Verificare su Ubuntu 24.04 l'engine, il sandbox, il tunnel, i permessi dei volumi e la tenuta entro 4 vCPU e 8 GB di RAM. L'installazione sulla VPS richiede autorizzazione.
2. Eseguire un progetto realistico con un singolo account Codex autorizzato e tre sessioni simultanee, osservare gli avatar 3D e verificare review e riparazione con risultati reali.
3. Esercitare recupero dopo interruzione reale e, quando disponibile, ripresa dopo quota. Verificare la pubblicazione esplicita su un repository GitHub di prova con accesso autorizzato.
4. Provare workflow di staging con un'applicazione rappresentativa e profili browser desktop e mobile. Eseguire un backup e un ripristino di accettazione con dati del progetto di prova.

La v1.0 richiede il completamento dell'accettazione. La RC5 adotta il workflow di sviluppo attuale e conserva i risultati RC4 in `TEST-RESULTS.txt` e `BROWSER-RESULTS.txt`.
