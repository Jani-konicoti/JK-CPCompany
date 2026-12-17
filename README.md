# AI Software House — prototipo 0.1

Python 3.10+; nessuna dipendenza Python esterna. Avvio: `python office.py serve`, poi http://127.0.0.1:8765.
Aggiungi task dalla dashboard. Prova senza AI: `python office.py run alex . --demo`.

## Codex reale
Installa Codex seguendo https://developers.openai.com/codex/cli/ e accedi con il tuo account autorizzato (`codex login`). Usa una copia di prova di un repository Git senza segreti. Crea worktree indipendenti prima di eseguire task in parallelo. Ogni utente autorizzato deve avviare Codex con le proprie credenziali; questa versione non gestisce identità remote o credenziali multiple. Esempio: `python office.py run max /percorso/worktree-max`.
Il comando esegue un solo task e salva l'esito in SQLite. I risultati sono locali, possono includere output sensibili: non pubblicare office.db. La pausa impedisce nuovi task, non interrompe un processo già avviato. Gli errori bloccano il task; non vengono interpretati automaticamente come esaurimento quota. In caso di interruzione forzata lo stato running può richiedere recupero manuale. Non vengono effettuati retry, switch di account, push, merge o deploy automatici. Revisiona sempre il codice.

## Roving Office (separato)
Segui https://therovingoffice.com/docs/user/connect-your-agents.html e https://therovingoffice.com/docs/user/sources/codex.html per installare l'adattatore ufficiale e collegare le sessioni reali a un ufficio non dimostrativo. La compatibilità degli eventi con codex exec va verificata. La dashboard inclusa è 2D, non è Roving Office e non invia eventi AOP.

## Evoluzione
Integrare protocollo AOP, app-server Codex e/o Symphony (https://github.com/openai/symphony), autenticazione dei worker, gestione robusta delle quote con pausa per identità, checkpoint e ripresa, GitHub Issues e approvazione umana. Non usare più account per aggirare limiti. Nessuna integrazione live è stata verificata in questo ambiente.
