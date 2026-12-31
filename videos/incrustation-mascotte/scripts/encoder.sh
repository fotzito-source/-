#!/bin/bash
# encoder.sh <dossier .yuv> <nom de sortie> : 4K + 1080p, son d'origine recopié tel quel, aucune métadonnée (pas de position GPS)
set -e; D=$1; O=$2; C="-colorspace bt709 -color_primaries bt709 -color_trc bt709 -color_range tv"; IN="-f rawvideo -pix_fmt yuv420p -s 2160x3840 -framerate 30 $C -i -"
PROP="-map 0:v:0 -map 1:a:0 -map_metadata -1 -map_chapters -1 -fflags +bitexact -flags:v +bitexact -movflags +faststart"
cat $D/*.yuv | ffmpeg -v error -y $IN -i video.mov $PROP -c:v libx264 -profile:v high -preset ${PRE:-slow} -crf ${CRF4:-18} -pix_fmt yuv420p $C -c:a copy ${O}-4k.mp4 &
cat $D/*.yuv | ffmpeg -v error -y $IN -i video.mov $PROP -vf scale=1080:1920:flags=lanczos+accurate_rnd+full_chroma_int -c:v libx264 -profile:v high -preset ${PRE:-slow} -crf ${CRF1:-16} -pix_fmt yuv420p $C -c:a copy ${O}-1080p.mp4 &
wait; for f in ${O}-4k.mp4 ${O}-1080p.mp4; do echo "$f $(du -m $f | cut -f1) Mo $(ffprobe -v error -select_streams v:0 -count_packets -show_entries stream=nb_read_packets,width,height,avg_frame_rate -of csv=p=0 $f) position:$(grep -a -c -i 'ISO6709\|com.apple' $f)"; done
