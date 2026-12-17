# RC2 — modifiche rispetto a RC1

- 12 test aggiuntivi, 33 complessivi superati.
- Login HTTP Basic per tutte le risorse live del controller, password casuale privata, oltre al tunnel SSH.
- Collaudo indipendente del commit con profilo definito dall'operatore, digest immagine fisso e runner Podman rootless senza rete. Nessun comando di test viene accettato automaticamente dal modello.
- Approvazione live vincolata al commit collaudato con esito positivo. La qualità dei test resta responsabilità dell'operatore: un test insufficiente può passare anche se il software ha difetti.
- Dashboard con stato del collaudo; il profilo è ancora avviato via CLI.
- Esportazione del solo commit tracciato, rifiuto di link e percorsi speciali nel runner.
- Recupero bozze anche per task bloccati, validazione risultati più stretta e gestione eventi Codex sovradimensionati.
- Correzione della directory di lavoro dello script setup.

Non è una v1.0: il container reale, le integrazioni live, lo staging dinamico e il collaudo del server restano aperti. Il pacchetto non installa nulla sulla VPS durante la sua creazione.
