#!/usr/bin/env bash
# Rend les plans 3D en parallèle (un processus par cœur). Les images déjà présentes sont gardées :
# on peut donc relancer la commande après une interruption.
#   ./rendre_tout.sh                    tous les plans
#   ./rendre_tout.sh 3-apparition       un seul plan
set -u
cd "$(dirname "$0")"
JOBS=${JOBS:-4}
PLANS=("$@")
[ ${#PLANS[@]} -eq 0 ] && PLANS=(3-apparition 4a-saut 4b-plongeon 2a-mot 6a-relit 1-accroche 2b-soupir 6b-appel)
for i in $(seq 0 $((JOBS - 1))); do
  ( for p in "${PLANS[@]}"; do THREADS=1 nice -n 10 python rendre.py "$p" --part "$i/$JOBS" 2>&1 | grep -E "images en|Error|Traceback"; done ) &
done
wait
