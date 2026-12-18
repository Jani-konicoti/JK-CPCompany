#!/bin/sh
set -eu
umask 077
card_file="$HOME/.roving-office/house-keycard"
if [ ! -s "$card_file" ]; then
    node --input-type=module -e 'import { mint } from "./src/office/keycard.js"; console.log(mint())' > "$card_file.tmp"
    mv "$card_file.tmp" "$card_file"
fi
card=$(cat "$card_file")
node server.cjs --publish 8080 --office "$card" &
server=$!
trap 'kill -TERM "$server"; wait "$server"' TERM INT
if [ ! -e "$HOME/.roving-office/house-initialized" ]; then
    if node /opt/initialize-roving.mjs "$card"; then
        touch "$HOME/.roving-office/house-initialized"
    else
        kill -TERM "$server"
        wait "$server" || true
        exit 1
    fi
fi
touch /tmp/office-ready
wait "$server"
