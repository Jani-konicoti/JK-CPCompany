# Istruzioni operative per Codex

- Lavora sul ramo indicato dal titolare. La RC5 parte da `67e34d3` sul ramo locale `rc5-docker`. Conserva la storia e le modifiche locali dell'utente.
- Usa [PROJECT_CONTEXT](docs/PROJECT_CONTEXT.md) per i requisiti, [ARCHITECTURE](docs/ARCHITECTURE.md) per i confini dei servizi, [DECISIONS](docs/DECISIONS.md) per le scelte e [ROADMAP](docs/ROADMAP.md) per lo stato verificato. Il PDF locale `docs/conversazione.pdf` è la fonte storica. Confronta le affermazioni con il codice e verifica le decisioni più recenti.
- Sviluppa ed esegui il collaudo con Docker Compose. Parti da `docker compose run --rm --build tests`. Per modifiche a servizi, staging, collaudo o worker usa anche le prove d'integrazione del [README](README.md).
- Riporta il comando, il risultato effettivo e la natura della prova. Indica esplicitamente le integrazioni simulate, i servizi reali provati e i collaudi ancora da eseguire.
- Nessun push, deploy o intervento sulla VPS senza autorizzazione esplicita per l'operazione. Anche la pubblicazione dei progetti generati richiede un'azione esplicita del titolare dopo l'approvazione.
- Mantieni l'accesso privato, le credenziali fuori dal repository e dalle immagini, i dati demo/live distinti, un solo utente Codex autorizzato, massimo otto profili e tre sessioni simultanee. Telegram e le notifiche esterne sono esclusi.
- Mantieni il socket Docker confinato al runner. I profili operatore eseguono snapshot tracciati, senza rete e con risorse limitate. Il worker usa approvazione `never` e un profilo Codex distinto per la chat in sola lettura.
- Preserva dati e compatibilità esistenti. Aggiorna la documentazione quando cambia una decisione o lo stato di un collaudo. Conserva localmente il PDF e tieni dati, token, archivi e file di ambiente effettivi fuori da Git.
