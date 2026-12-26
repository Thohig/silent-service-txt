#!/bin/sh
# Provar k114-byt, k114-backa och k114-gemensamt i den här mappen med datorns egna verktyg, i en tillfällig mapp med låtsad tjänst och värld:
#
#   sh prova.sh
#
# Rör inget utanför den mappen: varken /opt/k114, tjänsten eller världen. installera.sh kör det innan något läggs in, för serverns
# tar, mv, find och timeout kan vara andra än de som skripten byggdes mot. Tar ungefär en halv minut. docs/SERVER.md § 5.
set -eu
cd "$(dirname "$0")"
T=$(mktemp -d)
trap 'rm -rf "${T:?}"' EXIT
trap 'exit 1' TERM INT HUP
GAMMAL=aaaaaaaaaaaa
NY=bbbbbbbbbbbb
TRASIG=cccccccccccc
export K114_DIR="$T/opt" K114_DATA="$T/data" K114_HALSA="file://$T/halsa" K114_SYSTEMCTL="$T/systemctl"

fel() { echo "Provet av skripten föll: $1. Inget är ändrat på datorn. Läget: $(cat "$T/opt/lage" 2> /dev/null || echo inget)" >&2; exit 1; }
for v in "$GAMMAL" "$NY" "$TRASIG"; do
  mkdir -p "$T/opt/utlagg/versioner/$v/.venv/bin"
  printf '#!/bin/sh\n' > "$T/opt/utlagg/versioner/$v/.venv/bin/python"
  chmod 755 "$T/opt/utlagg/versioner/$v/.venv/bin/python"
done
ln -s "$T/opt/utlagg/versioner/$GAMMAL" "$T/opt/aktuell"
mkdir -p "$T/data/omraden/kopior" "$T/data/logg"
echo "gammalt hav" > "$T/data/omraden/hav.json.gz"
echo "gammalt läge" > "$T/data/varldslaget.json"
echo "loggen" > "$T/data/logg/lobby.jsonl"
echo "saltet" > "$T/data/salt"
[ "$(id -u)" -ne 0 ] || chown -R 65534:65534 "$T/data"        # som tjänstens användare: ägaren ska följa med tillbaka
AGARE=$(ls -ln "$T/data/varldslaget.json" | awk '{print $3 ":" $4}')
echo '{"alla_rum": 0}' > "$T/halsa"
# Tjänsten: den nya versionen skriver i världen när den startar, och den trasiga svarar aldrig.
cat > "$T/systemctl" <<SLUT
#!/bin/sh
case "\$1" in
  stop) rm -f "$T/halsa" ;;
  restart) case "\$(readlink "$T/opt/aktuell")" in
      */$TRASIG) echo "trasigt" > "$T/data/varldslaget.json"; rm -f "$T/halsa" ;;
      */$NY) echo "nytt läge" > "$T/data/varldslaget.json"; echo '{"alla_rum": 0}' > "$T/halsa" ;;
      *) echo '{"alla_rum": 0}' > "$T/halsa" ;;
    esac ;;
esac
SLUT
chmod 755 "$T/systemctl"

vantar() { echo "$1 $2" > "$T/opt/utlagg/nasta"; }
gar() { [ "$(readlink "$T/opt/aktuell")" = "$T/opt/utlagg/versioner/$1" ] && [ -e "$T/halsa" ]; }
varlden() { [ "$(cat "$T/data/varldslaget.json")" = "$1" ] && [ "$(cat "$T/data/omraden/hav.json.gz")" = "gammalt hav" ]; }
antal() { find "$T/opt/kopior" -type f -name '*.tar' | wc -l | tr -d ' '; }

echo '{"alla_rum": 1}' > "$T/halsa"
vantar "$NY" 1
sh ./k114-byt > /dev/null && gar "$GAMMAL" && [ ! -e "$T/opt/kopior" ] || fel "bytet väntade inte på att rummen ska stängas"
echo '{"alla_rum": 0}' > "$T/halsa"
sh ./k114-byt > /dev/null && gar "$NY" && varlden "nytt läge" || fel "bytet gick inte igenom"
[ "$(antal)" -eq 1 ] && [ "$(ls -ld "$T/opt/kopior" | cut -c1-10)" = "drwx------" ] || fel "bytet tog ingen kopia som bara ägaren läser"
vantar "$TRASIG" 2
if sh ./k114-byt > /dev/null; then fel "en version som inte svarar räknades som utlagd"; fi
gar "$NY" && varlden "nytt läge" || fel "den förra versionen och dess värld kom inte tillbaka efter en version som inte svarar"
sh ./k114-backa --ja > /dev/null && gar "$GAMMAL" && varlden "gammalt läge" || fel "backningen gick inte igenom"
[ "$(ls -ln "$T/data/varldslaget.json" | awk '{print $3 ":" $4}')" = "$AGARE" ] || fel "världens filer bytte ägare"
[ "$(cat "$T/data/logg/lobby.jsonl")$(cat "$T/data/salt")" = "loggensaltet" ] || fel "loggen eller saltet rördes"
[ ! -e "$T/opt/flyttar" ] && [ ! -e "$T/opt/byter" ] && [ ! -e "$T/opt/backar" ] && [ ! -e "$T/opt/backning" ] || fel "något blev kvar efter backningen"
echo "Skripten provade med datorns verktyg: bytet, kopian, en trasig version och backningen."
