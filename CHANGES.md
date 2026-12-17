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
