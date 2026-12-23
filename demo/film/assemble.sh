#!/bin/zsh
# Joins the rendered frames and the mix into the film, and turns each recorded clip into its own video. usage: assemble.sh <frames folder> <clips folder>
set -e; F=${1:A}; C=${2:A}; cd ${0:A:h:h}; mkdir -p final recording
T=$(python3 -c "import json; print(json.load(open('film/timeline.json'))['total'])")
ffmpeg -v error -y -framerate 30 -i $F/%05d.jpg -i audio/final_mix.wav -map 0:v -map 1:a -t $T -vf "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p" -c:v libx264 -preset medium -crf 19 -profile:v high -g 60 \
  -colorspace bt709 -color_primaries bt709 -color_trc bt709 -color_range tv -c:a aac -b:a 256k -ar 48000 -movflags +faststart -metadata title="Satyapan" final/SATYAPAN_DEMO.mp4
[[ -n $C ]] || exit 0
clip() {   # one link per film frame, so every still is held for exactly as long as it was filmed
  local d=$(mktemp -d); python3 -c "
import json, os, sys
for i, n in enumerate(json.load(open(sys.argv[1] + '/clip.json'))['map']): os.symlink(f'{sys.argv[1]}/{n}.jpg', f'{sys.argv[2]}/{i:05d}.jpg')" $C/$1 $d
  ffmpeg -v error -y -framerate 30 -i $d/%05d.jpg -vf "scale=1920:1080:flags=lanczos:out_color_matrix=bt709:out_range=tv,format=yuv420p" -c:v libx264 -preset veryfast -crf 19 -threads 3 -movflags +faststart recording/$1.mp4; rm -r $d
}
for n in dashboard extraction validation difficult_case evidence; do clip $n & done; wait
A=$(python3 -c "import json; s=[x for x in json.load(open('film/timeline.json'))['scenes'] if x['id']=='s7'][0]; print('-ss', s['start'], '-to', s['end'])")
ffmpeg -v error -y ${=A} -i final/SATYAPAN_DEMO.mp4 -an -c:v libx264 -preset veryfast -crf 18 recording/evaluation.mp4
