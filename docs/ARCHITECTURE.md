# Architettura tecnica

## Servizi Compose

| Servizio | Responsabilità | Accessi |
| --- | --- | --- |
| `controller` | Dashboard italiana, API, Git operatore, backup, gateway staging | Loopback host 8765 e 8766. Dati SQLite/Git, directory SSH privata, endpoint Roving in lettura, socket Unix del runner. |
| `worker` | Scheduler, massimo tre thread Codex o demo, merge locale, review e riparazioni | Dati condivisi col controller, volume di autenticazione Codex, endpoint Roving in lettura. Rete in uscita del worker. |
| `roving` | Server AOP e UI 3D upstream fissato a un commit | Loopback host 8080 configurabile. Volume con keycard, endpoint e stato 3D. Rete interna per gli eventi. |
| `runner` | Esegue esclusivamente le operazioni Docker previste dal protocollo interno | Rete disabilitata. Socket Docker e socket Unix privato condiviso col controller. |
| `tests`, `integration` | Suite Python/JS offline e verifica dei servizi reali | Nessun socket Docker. La suite d'integrazione usa dashboard, AOP e protocollo privato per collaudare il runner. |

Le immagini applicative eseguono Python 3.12. Node 24 è usato da Roving, dal pacchetto Codex e dal controllo sintattico JS. I servizi ordinari hanno filesystem radice in sola lettura e capacità Linux rimosse. Controller, worker, Roving e test eseguono come UID 1000. Il runner accede al daemon locale e va amministrato come componente di fiducia con privilegi equivalenti a quelli dell'engine. Gli agenti e i container di progetto sono privi di quel socket.

## Moduli e flussi

- `office.py` contiene API HTTP, autenticazione, CSRF, controller dei progetti, SQLite, scheduler, Git, driver Codex, bridge AOP e sanitizzazione HTML. Il frontend è HTML/CSS/JavaScript nativo e aggiorna lo stato via polling. Live usa Basic Auth con password generata nel volume. Host e Origin sono verificati e le mutazioni richiedono un token CSRF.
- `management.py` contiene migrazione profili, chat, avvisi deterministici, versioni e backup. `tools/restore_backup.py` verifica il manifest, SQLite e i bundle prima di pubblicare una directory nuova.
- La coda SQLite usa WAL e transazioni per riservare gli incarichi. Il worker usa un lock esclusivo sul volume. Un secondo lock serializza le mutazioni dei repository tra processi. A partire dal branch `ai-office-integration`, il worker clona il progetto in `runs/<id>/work`, esegue il task, valida la risposta strutturata e integra il risultato locale. I conflitti conservano la bozza. Dopo il piano in parallelo si esegue la revisione integrata e si ripara al massimo due volte. Il restore aggiunge un nuovo commit e riapre la revisione.
- Il worker esegue Codex con un profilo filesystem limitato al checkout e ai percorsi di sistema richiesti, rete del sandbox disattivata ed esecuzione senza richieste di escalation. La chat usa il profilo in lettura e il suo checkout resta fuori dal merge. Il profilo seccomp del worker abilita le operazioni richieste da Bubblewrap nei namespace utente, conservando il resto della allowlist Docker. Un preflight locale verifica letture, scritture, rete e isolamento prima che il worker live prenda incarichi.
- Il bridge invia eventi AOP con metadati consentiti. Legge il file endpoint in sola lettura, usa il nome DNS interno di Roving per gli eventi e restituisce alla dashboard un URL pubblico solo su loopback. La keycard dell'ufficio privato persiste e il ricevitore viene fissato a quell'ufficio. Le sessioni demo del controller rimangono nella dashboard.
- `quality.py` esporta con `git archive` il commit esplicito, rifiuta link e percorsi speciali e limita la dimensione. `docker_jobs.py` invia snapshot e parametri a `job_runner.py` via socket Unix. Il runner popola un volume per job, avvia un container senza rete, non-root, senza capacità, con `/src` e root in sola lettura, tmpfs limitato e quote CPU/memoria/PID. L'immagine locale è fissata per digest, il comando è un array, il collaudo ha timeout e log limitati. Un esito positivo si applica al commit verificato.
- `staging.py` espone l'anteprima tramite token di sessione su origine separata. Il gateway consente GET, HEAD e POST con limiti, rimuove le credenziali in transito e inoltra solo al loopback interno del job, tramite un client HTTP fisso avviato con `docker exec`. L'applicazione deve fornire Python 3 per il client, link relativi e una porta supportata. C'è una sola anteprima attiva per stack, con durata massima di 30 minuti. Il runner ripulisce le risorse con la propria etichetta all'avvio o alla chiusura.

## Dati e separazione

Il volume `data` contiene `/data/demo` e `/data/live` con DB, repository, bozze, log, password e backup secondo la modalità. `codex` appartiene al worker, `git-ssh` al controller e `roving` al visualizzatore. `exchange` contiene il socket del runner. I job hanno solo il proprio volume temporaneo. I backup RC4/RC5 includono il DB e la branch integrata di ciascun progetto. Escludono credenziali, bozze, log e file non tracciati.

Per motivazione e limiti, vedi [DECISIONS](DECISIONS.md). Fonti upstream del [server Roving Office](https://github.com/atlassian-labs/roving-office/tree/19e70dc631e43365a7718e40c66987a2fcf64e78), [AOP](https://therovingoffice.com/docs/developer/protocol/aop-spec.html) e [profilo seccomp Docker](https://docs.docker.com/engine/security/seccomp).
