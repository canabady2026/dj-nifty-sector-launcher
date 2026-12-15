#!/usr/bin/env bash
set -euo pipefail

exec flatpak run io.github.ungoogled_software.ungoogled_chromium \
  --user-data-dir="$HOME/.var/app/io.github.ungoogled_software.ungoogled_chromium/config/chromium/Nifty50" \
  --remote-debugging-port=9223 \
  --remote-allow-origins="*" \
  --new-window \
  https://charts.dhan.co/
