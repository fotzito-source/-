#!/bin/bash
# lance.sh <A|B> <dossier> <K> <échantillons> [poses.npz] : toutes les images, 4 processus, reprise automatique.
# Ordre : une image sur 8 d'abord, puis les intermédiaires, pour pouvoir contrôler tout le plan très tôt.
ICI="$(cd "$(dirname "$0")" && pwd)"; cd "${PROJET:-.}"; mkdir -p $2; P=${5:-poses.npz}
for i in 0 1 2 3; do
  L=""; for o in 0 4 2 6 1 5 3 7; do L="$L $((i*8+o)):286:32"; done
  K=$3 ECH=$4 FILS=1 nice -n 5 python "$ICI/rendu.py" $1 $P $2 $L > $2/log$1$i 2>&1 &
done; wait; echo "fini $1 : $(ls $2/$1*.exr | wc -l) images"; grep -h "rror:" $2/log$1* | head
