#!/usr/bin/env bash
set -e
cd "$(dirname "$0")"
if [ ! -x ".venv/bin/python" ]; then
  echo "Ambiente virtual nao encontrado."
  echo "Execute primeiro: python3 -m venv .venv"
  exit 1
fi
.venv/bin/python executar.py
