#!/usr/bin/env bash
set -euo pipefail
umask 077
[[ $(id -u) != 0 ]] || { echo 'Eseguire come utente non root'; exit 1; }
cd "$(dirname "$0")"
[[ "$PWD" == "$HOME/ai-office-v3" ]] || { echo 'Estrarre in ~/ai-office-v3'; exit 1; }
python3 -m unittest -v
mkdir -p "$HOME/.config/systemd/user" "$HOME/ai-office-demo"
if [[ ! -e worker.env ]]; then
 printf 'PROJECT_DIR=%s\nDEMO_FLAG=--demo\n' "$HOME/ai-office-demo" > worker.env
fi
cp deploy/*.service "$HOME/.config/systemd/user/"
systemctl --user daemon-reload
systemctl --user enable --now office.service
printf '%s\n' 'Dashboard avviata. Worker non avviato: leggere README.md.'
