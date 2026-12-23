#!/bin/sh
cd "$(dirname "$0")" || exit 1
if ! command -v python3 >/dev/null; then
  echo "Python 3 fehlt, siehe README."
else
  python3 input.py
fi
printf "Enter drücken zum Schließen. "
read -r _
