# Sheets of our own pictures, to judge by. bash sheets.sh
cd /d/code/OpenNV/local/films/ours; T=../../crew-models/desert/look
ffmpeg -loglevel error -y -framerate 1 -i 1-cathexp/cathexp-%03d.jpg -vf "scale=640:-2,tile=4x5" -frames:v 1 $T/w_cathexp.jpg
for f in walkm walkw; do ffmpeg -loglevel error -y -framerate 1 -i 1-$f/$f-%03d.jpg -vf "select='not(mod(n,4))',scale=960:-2,tile=2x4" -frames:v 1 $T/w_$f.jpg; done
for f in boil1 boil2 boil3; do ffmpeg -loglevel error -y -i 1-$f/$f-000.jpg -i 1-$f/$f-004.jpg -i 1-$f/$f-007.jpg -filter_complex "[0]scale=760:-2[a];[1]scale=760:-2[b];[2]scale=760:-2[c];[a][b][c]hstack=3" $T/wb_$f.jpg; done
ffmpeg -loglevel error -y -i $T/wb_boil1.jpg -i $T/wb_boil2.jpg -i $T/wb_boil3.jpg -filter_complex vstack=3 $T/w_boil.jpg; rm -f $T/wb_*
