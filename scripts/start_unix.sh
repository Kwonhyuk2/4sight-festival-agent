#!/usr/bin/env sh
set -eu
python3 -m pip install .
python3 -m foursight --open --seed --schedule
