#!/bin/sh
cd "$(dirname "$0")" || exit 1
[ -f tool/input.py ] || git submodule update --init
if ! command -v python3 >/dev/null; then
  echo "Python 3 fehlt, siehe README."
elif [ ! -f tool/input.py ]; then
  echo "Der Ordner tool ist leer, siehe README."
else
  python3 tool/input.py
fi
printf "Enter drücken zum Schließen. "
read -r _
