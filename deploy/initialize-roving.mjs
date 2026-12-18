import { setTimeout as sleep } from 'node:timers/promises';

const office = 'http://127.0.0.1:8080/office/' + process.argv[2] + '/api';
let response;
for (let remaining = 30; remaining > 0; remaining--) {
  try {
    response = await fetch(office, { signal: AbortSignal.timeout(1000) });
    if (response.ok) break;
  } catch {
    // The pinned receiver creates the office as it starts listening.
  }
  await sleep(500);
}
if (!response?.ok) throw new Error('Ufficio Roving non disponibile');
const { scenes } = await response.json();
const firstScene = scenes[0];
const updated = await fetch(office + '/scenes/' + encodeURIComponent(firstScene.id), {
  method: 'PATCH',
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify({ name: 'AI Software House', sources: ['codex-cli'] }),
  signal: AbortSignal.timeout(3000),
});
if (!updated.ok) throw new Error('Configurazione della scena Codex rifiutata da Roving');
