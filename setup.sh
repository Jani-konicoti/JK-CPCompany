#!/usr/bin/env bash
# Install only when the owner decides to deploy. No root, no public listeners.
set -euo pipefail
umask 077
mode=${1:-demo}
[[ $mode == demo || $mode == live ]] || { echo 'Uso: bash setup.sh [demo|live]'; exit 2; }
[[ $(id -u) != 0 ]] || { echo 'Usare un utente Linux dedicato, non root.'; exit 1; }
root=$(cd "$(dirname "$0")" && pwd)
cd "$root"
[[ $root == "$HOME/ai-software-house-rc3" ]] || { echo 'Estrarre il pacchetto in ~/ai-software-house-rc3'; exit 1; }
for c in python3 git node npm systemctl; do command -v "$c" >/dev/null || { echo "Manca $c"; exit 1; }; done
node -e 'if (+process.versions.node.split(".")[0]<24) process.exit(1)' || { echo 'Serve Node.js >=24'; exit 1; }
python3 -m unittest discover -s tests -v
if [[ $mode == live ]]; then
 command -v podman >/dev/null || { echo 'Serve Podman rootless per collaudo e staging'; exit 1; }
 [[ $(podman info --format '{{.Host.Security.Rootless}}') == true ]] || { echo 'Podman deve essere rootless'; exit 1; }
 command -v codex >/dev/null || { echo 'Installare Codex CLI ufficiale: npm install -g @openai/codex'; exit 1; }
 codex login status || { echo 'Autenticare il proprio utente autorizzato: codex login --device-auth'; exit 1; }
fi
upstream="$root/roving-office"
if [[ ! -d "$upstream/.git" ]]; then git clone https://github.com/atlassian-labs/roving-office.git "$upstream"; fi
[[ $(git -C "$upstream" remote get-url origin) == https://github.com/atlassian-labs/roving-office.git ]] || { echo 'Controllare origin del checkout Roving Office'; exit 1; }
[[ -f "$upstream/server.cjs" ]] || { echo 'Versione Roving Office non compatibile'; exit 1; }
mkdir -p "$HOME/.config/systemd/user"
# Record selected binaries and revision. No automatic upgrades.
{ printf 'PATH=%s\n' "$PATH"; printf 'OFFICE_MODE=%s\n' "$mode"; } > "$root/runtime.env"
{ git -C "$upstream" rev-parse HEAD; node --version; python3 --version; if command -v codex >/dev/null; then codex --version; fi; } > "$root/installed-versions.txt"
cp deploy/*.service "$HOME/.config/systemd/user/"
systemctl --user daemon-reload
systemctl --user enable --now ai-roving.service
systemctl --user restart ai-roving.service
systemctl --user enable --now ai-house.service
systemctl --user restart ai-house.service
printf '\nModalità %s. Verificare i servizi con systemctl --user status ai-house ai-roving.\n' "$mode"
echo 'Accesso privato tramite SSH forwarding delle porte 8765, 8080 e 8766. Leggere README.md.'
