# RC3 — modifiche rispetto a RC2

- Staging temporaneo via Podman rootless, gateway HTTP separato e token effimero, una sola preview per volta.
- Comandi GET/HEAD/POST limitati, nessun accesso di rete dal container, snapshot immutabile e durata massima 30 minuti. Non è un proxy universale; vedi README.
- Interfaccia web: tentativo di incorporare Roving Office (con link esterno alternativo), anteprima dinamica, profilo collaudo, log del risultato e pubblicazione GitHub esplicita.
- Limiti e flag Podman rafforzati per il collaudo indipendente.
- 13 nuovi test automatici (46 complessivi). Test Chromium predisposto, bloccato dalla policy dell'ambiente. Podman, Codex e Roving Office reali non verificati.
- Nessuna integrazione Telegram, nessuna notifica esterna.

La RC3 non è una v1.0 certificata. Non è stata installata sulla VPS del proprietario.
