#!/bin/bash
set -eu
cd "$KLART_SOURCE"
trap 'labwc --exit' EXIT
python3 -B tests/office_probe.py
touch evidence/done
