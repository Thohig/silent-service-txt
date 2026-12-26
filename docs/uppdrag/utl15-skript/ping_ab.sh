S=ARBETE; N=REPO; P=$N/.venv/bin/python; cd $S/an2; mkdir -p ab_gammal ab_ny
run(){ TRAD=$S/an2/gammal UT=ab_gammal PYTHONDONTWRITEBYTECODE=1 $P spela_ab.py "$@"; TRAD=$N UT=ab_ny $P spela_ab.py "$@"; }
for i in {0..15}; do for s in jagad-kort krig-kort konvoj-kort kuba-kort; do run ja:90:sc:$s:$i; done; done
for f in $S/ut6ut/snap-*.json; do run klok3:75:snap:$f ja:75:snap:$f; done
echo KLAR
