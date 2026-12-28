rm -f local/bench/out/films2.txt
MOVIE=1 LIMIT=700 bash local/bench/wild12.sh 1 150 "567,585;600,540;654,495;540,500"
MOVIE=1 LIMIT=700 bash local/bench/wild12.sh 2 150 "1089,765;1125,735;1060,800;1089,690"
