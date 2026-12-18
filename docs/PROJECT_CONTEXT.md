# Contesto di AI Software House

AI Software House è un ambiente di sviluppo privato per un singolo titolare. Il titolare descrive un progetto in linguaggio naturale, segue lavoro e blocchi dalla dashboard italiana e osserva le sessioni reali nell'ufficio 3D di Roving Office. Può consultare risultati, chat e cronologia, provare le applicazioni compatibili e approvare il commit prima di una pubblicazione esplicita. Il contesto persistente comprende obiettivi, piani, risultati, conversazioni, eventi e storia Git.

## Origine e storia verificata

La fonte storica è `docs/conversazione.pdf`, esportazione locale di 38 pagine intitolata «Agenti AI in ufficio 3D», datata 18 dicembre 2026. La ricerca iniziale considerava Tiny Office, Roving Office, Agent Office, AgentVerse e Pixel Agents. La scelta è caduta su Roving per gli avatar alle scrivanie e sullo sviluppo di un controller separato. Le stime di prezzo, le schermate dimostrative e le proposte iniziali di stack descrivono quella fase esplorativa.

| Versione | Commit | Cosa ha introdotto |
| --- | --- | --- |
| v0.1 | `2b9ac0e` | Dashboard, tre ruoli, SQLite, task, pausa e prova demo. |
| v0.2 | `e4cdf50` | Coordinamento dei compiti e dipendenze. |
| v0.3 | `c9118be` | Esecuzione sequenziale, persistenza, gestione iniziale della quota e script VPS. |
| RC1 | `1e27d05` | Progetti, piano strutturato, clone per incarico, worker paralleli, revisione, approvazione e bridge AOP. |
| RC2 | `c9849eb` | Basic Auth live, collaudo indipendente per commit e recupero delle bozze. Il PDF riporta 33 prove locali. |
| RC3 | `4771adb` | Staging HTTP temporaneo, possibilità di incorporare l'ufficio, pubblicazione GitHub dalla dashboard e 46 prove locali riferite. |
| RC4 | `67e34d3` | Otto profili configurabili, chat, supervisione, cronologia e ripristino, backup, layout mobile. Lo snapshot contiene 61 esiti unitari/HTTP storici e una prova browser fallita. |
| RC5 | `rc5-docker` | Distribuzione Compose, servizi distinti, runner Docker per check/staging e verifiche ripetibili in container. |

Il JSON di importazione ha conservato il bundle delle sette versioni. Il ramo applicativo di partenza è `ai-software-house` del repository `Jani-konicoti/JK-CPCompany`. Il ramo locale `main` contiene il JSON di importazione. La conversazione registra diversi tentativi di trasferimento, un 403 del connettore e un tentativo con password Git rifiutato. Il clone locale conferma la storia, il riferimento `origin/ai-software-house` al punto di partenza e i sette tag locali. La pubblicazione dei tag è riportata nella conversazione.

## Requisiti attuali

- Uso privato da PC e smartphone. La VPS finale prevista è Ubuntu 24.04 con 4 vCPU e 8 GB di RAM. Questa fase si svolge in locale.
- Alex architetto e planner, Max sviluppatore e responsabile delle riparazioni, Sam revisore. Il titolare può rinominare i profili, cambiarne i ruoli, aggiungerne fino a otto e metterli in pausa. Il tetto simultaneo è tre e ogni profilo usa al massimo uno slot.
- Un solo utente Codex autorizzato. La quota è condivisa: quando il controller riconosce un limite blocca nuove partenze, conserva il tentativo e accetta una ripresa manuale o programmata. Stato e consumo effettivo dell'abbonamento sono informazioni distinte.
- Progetti locali o da GitHub, incarichi con dipendenze, integrazione serializzata, revisione e fino a due correzioni automatiche. Risultati scaricabili, test indipendente live legato al commit corrente, approvazione del titolare e pubblicazione GitHub su branch dedicato con conferma esplicita.
- Chat progetto/agente nella stessa coda, supervisione deterministica di pause e blocchi, anteprime HTML e staging privato, backup manuale e automatico opt-in e ripristino verificabile. Telegram e notifiche esterne sono esclusi.
- Modalità demo operativa senza credenziali. Il flusso live richiede autenticazione Codex autorizzata. Roving Office è un visualizzatore AOP, con avatar associati alle sessioni e scena controllata a valle.
- La RC5 si avvia con Compose e si collauda in container. Il titolare richiede un'approvazione esplicita prima di ogni push. L'installazione e il deploy sulla VPS sono fuori dall'attività corrente.

## Come interpretare lo stato

Il piano v0.4–v0.9 del PDF era una previsione. I checkpoint effettivi successivi sono RC1–RC4. Il ramo applicativo usa Python e SQLite, clone Git per incarico e AOP HTTP. Previsioni come Symphony, più account, il supervisore AI e i servizi nativi hanno avuto esiti diversi, elencati in [DECISIONS](DECISIONS.md). Per le prove correnti e l'accettazione ancora aperta, vedi [ROADMAP](ROADMAP.md).
