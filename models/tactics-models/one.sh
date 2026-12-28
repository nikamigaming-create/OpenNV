# one.sh script name sprite sequence step directions mode
cd /d/code/OpenNV/local/tactics-models; [ $1 = man ] && exec bash man.sh $7
python run.py $1.py $7 && python pair.py $3 $4 $5 $6 out/$2_a.png,out/$2_b.png,out/$2_c.png out/$2_pair.jpg out/$2_e.png && rm -f out/$2_[abce].png
