cd D:/code/OpenNV/local/vault-model; [ -n "$NAMES" ] && { python run.py relabel.py || exit 1; }
python run.py look_map.py ${WIDE:-1280} $VIEWS
