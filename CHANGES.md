# RC5 — modifiche rispetto a RC4

- Avvio Compose con controller, worker Codex, Roving Office e runner Docker distinti.
- Dipendenze applicative in immagini con versioni controllate, volumi persistenti, healthcheck, accesso locale e separazione della rete.
- Collaudo indipendente e staging su job Docker dedicati, con canale Unix privato e socket dell'engine confinato al runner.
- Ufficio privato Roving con keycard persistente e sorgente Codex configurata. Sandbox del worker verificabile senza autenticazione.
- Suite offline, integrazione Docker/AOP, prova Chromium e workflow GitHub Actions di collaudo.
- Contesto, architettura, decisioni e roadmap documentati in `docs/`. Il collaudo live con account autorizzato resta un passaggio di accettazione.

# RC4 — modifiche rispetto a RC3

- Chat per progetto/agente, persistente, in coda, senza merge dei file della conversazione.
- Profili personalizzabili, fino a otto identità virtuali e massimo tre sessioni concorrenti; una sola autenticazione autorizzata.
- Supervisione deterministica dei blocchi, pause e approvazioni.
- Cronologia e ripristino non distruttivo di commit, nuova revisione obbligatoria.
- Backup locale manuale o giornaliero opt-in, sette archivi, limite 100 MiB; recupero in una nuova directory verificato localmente.
- Miglioramenti mobile e accessibilità di base; prova visiva non verificata.
- Nessuna notifica Telegram o esterna.
- Orchestratore locale conservato; nessun servizio esterno configurato.

La RC4 non è ancora una versione 1.0 collaudata in produzione. Vedi TEST-RESULTS.txt e README.md.
