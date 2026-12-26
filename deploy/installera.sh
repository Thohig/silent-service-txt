#!/bin/sh
# Ställer in servern för K-114:s flerspel. Körs en gång som root och går att köra igen:
#
#   sh installera.sh "<publik nyckel för utläggningen>"
#
# Filerna k114.service, k114-byt.service, k114-byt.timer, k114-deploy, k114-byt, k114-gemensamt, k114-backa, k114-admin och prova.sh
# ska ligga i samma mapp som skriptet. Servern ska redan vara uppsatt med cloud-init.yaml från serverrepot (thohig-server-hetzner),
# där Caddy skickar /k114* till 127.0.0.1:8802. Skriptet rör inte Caddy, ufw eller de andra spelen. uv
# (fast version, kontrollsumman nedan) och spelets egen Python ligger under /opt/k114. Själva servern
# kommer med första utläggningen från GitHub Actions. docs/SERVER.md § 5.
#
# Rör aldrig tjänsten, världen eller pekarna, och startar inte om något: det går att köra medan servern går. Gränserna i k114.service
# (MemoryMax, CPUQuota) gäller däremot genast, också för den som går.
set -eu
cd "$(dirname "$0")"

UV_VERSION=0.13.15
case "$(uname -m)" in
  x86_64)  UV_ARCH=x86_64;  UV_SHA=0bfe1e1319fcf977189b2cae1e39de6525f9412714a580b5c6d209d03e7dceab ;;
  aarch64) UV_ARCH=aarch64; UV_SHA=9c7ffc5ef480251577f6388ef1c09b5d717a61df5b23bdbd03ebf63ee9102767 ;;
  *) echo "Okänd processor: $(uname -m)." >&2; exit 1 ;;
esac

KEY="${1:-}"
case "$KEY" in
  *"
"*) echo "Bara en nyckel, på en rad: en andra rad hade blivit en nyckel utan spärrar." >&2; exit 1 ;;
  ssh-ed25519\ *) ;;
  *) echo "Ange den publika nyckeln (ssh-ed25519 …) som första argument." >&2; exit 1 ;;
esac
[ "$(id -u)" -eq 0 ] || { echo "Kör som root." >&2; exit 1; }
for c in curl flock timeout tar; do
  command -v "$c" > /dev/null || { echo "$c saknas." >&2; exit 1; }
done
for f in k114.service k114-byt.service k114-byt.timer k114-deploy k114-byt k114-gemensamt k114-backa k114-admin prova.sh; do
  [ -f "$f" ] || { echo "$f saknas bredvid skriptet." >&2; exit 1; }
done
sh -n k114-deploy
sh -n k114-byt
sh -n k114-gemensamt
sh -n k114-backa
sh -n k114-admin
sh -n prova.sh
# Klarar datorns egna verktyg bytet och backningen? I en tillfällig mapp; faller det är inget ändrat.
sh ./prova.sh || exit 1

# Filen $2 till $3 med rättigheterna $1, i ett steg: timern och en utläggning kan köra skripten medan de byts, och en som redan kör
# läser klart sin gamla fil.
lagg() { install -m "$1" "$2" "$3.ny" && mv -f "$3.ny" "$3"; }

# 1. Användaren som lägger ut. Får bara köra k114-deploy och starta bytet.
if ! id k114-deploy > /dev/null 2>&1; then
  useradd --system --create-home --shell /bin/sh k114-deploy
fi
passwd -l k114-deploy > /dev/null
# Hemmet och nyckelfilen ägs av root: k114-deploy kör paketets kod (importkontrollen) och ska inte kunna
# skriva bort restrict, byta ut .ssh eller lägga till en egen nyckel. uv får utlagg som hem (k114-deploy).
chown root:root /home/k114-deploy
chmod 755 /home/k114-deploy
install -d -m 755 -o root -g root /home/k114-deploy/.ssh
NYCKLAR=/home/k114-deploy/.ssh/authorized_keys
printf 'restrict,command="/usr/local/bin/k114-deploy" %s\n' "$KEY" > "$NYCKLAR.ny"
chown root:root "$NYCKLAR.ny"
chmod 644 "$NYCKLAR.ny"
mv -f "$NYCKLAR.ny" "$NYCKLAR"

# Enheterna före skripten: timern kan köra k114-byt mitt i installationen, och det nya skriptet behöver den nya enhetens
# skrivrätt i datamappen och dess längre tidsgräns. Det gamla skriptet går lika bra under den nya enheten.
lagg 644 k114.service /etc/systemd/system/k114.service
lagg 644 k114-byt.service /etc/systemd/system/k114-byt.service
lagg 644 k114-byt.timer /etc/systemd/system/k114-byt.timer
systemctl daemon-reload
lagg 755 k114-deploy /usr/local/bin/k114-deploy
# Det gemensamma före de två som läser in det: timern kan köra k114-byt mitt i installationen.
lagg 644 k114-gemensamt /usr/local/bin/k114-gemensamt
lagg 755 k114-byt /usr/local/bin/k114-byt
# Backningen, med världen som den var före bytet: bara root kör den, för hand (docs/SERVER.md § 5).
lagg 755 k114-backa /usr/local/bin/k114-backa
# Administratörsverktyget (server/admin.py): bara root kör det, som tjänstens användare (docs/SERVER.md § 7).
lagg 755 k114-admin /usr/local/bin/k114-admin
# /opt/k114 (pekarna aktuell och forra, läget) och uv ägs av root. k114-deploy skriver bara i utlagg, där
# versionerna, Python och paketen ligger: den kör paketets kod, och root skriver aldrig där (docs/SERVER.md § 5).
install -d -m 755 -o root -g root /opt/k114 /opt/k114/bin
install -d -m 755 -o k114-deploy -g k114-deploy /opt/k114/utlagg

SUDOERS=/etc/sudoers.d/k114-deploy
printf 'k114-deploy ALL=(root) NOPASSWD: /usr/bin/systemctl start k114-byt.service\n' > "$SUDOERS.tmp"
chmod 440 "$SUDOERS.tmp"
visudo -cf "$SUDOERS.tmp" > /dev/null
mv "$SUDOERS.tmp" "$SUDOERS"

# 2. uv i spelets egen mapp. Python 3.12 och paketen hämtar k114-deploy med den vid första utläggningen,
#    under /opt/k114/utlagg.
if [ "$(/opt/k114/bin/uv --version 2> /dev/null | cut -d' ' -f2)" != "$UV_VERSION" ]; then
  T=$(mktemp -d)
  F="uv-$UV_ARCH-unknown-linux-gnu.tar.gz"
  curl -fsSL -o "$T/$F" "https://github.com/astral-sh/uv/releases/download/$UV_VERSION/$F"
  echo "$UV_SHA  $T/$F" | sha256sum -c - > /dev/null || { echo "uv: fel kontrollsumma." >&2; rm -rf "$T"; exit 1; }
  tar -xzf "$T/$F" -C "$T"
  install -m 755 "$T/uv-$UV_ARCH-unknown-linux-gnu/uv" /opt/k114/bin/uv
  rm -rf "$T"
fi
echo "uv $UV_VERSION i /opt/k114/bin."

# 3. Tjänsten (startar först när en version finns) och bytet varje minut. Enhetsfilerna lades in i steg 1.
systemctl enable k114 > /dev/null
systemctl enable --now k114-byt.timer > /dev/null

# 4. Caddy hör till serverrepot och har vägen /k114*. Kontrollera bara att den finns.
if curl -fsS -m 3 "${CADDY_ADMIN:-http://127.0.0.1:2019}/config/" 2> /dev/null | grep -q '127.0.0.1:8802'; then
  echo "Caddy skickar /k114 till tjänsten."
else
  echo "Obs: Caddy skickar inte /k114 till 127.0.0.1:8802. Lägg ut Caddyfile från serverrepot" >&2
  echo "(caddy/installera.sh där); det här skriptet rör inte Caddy." >&2
fi

if [ -L /opt/k114/aktuell ]; then echo "Klart. Tjänsten är inte omstartad; nästa byte tar en kopia av världen först."
else echo "Klart. Tjänsten startar vid första utläggningen."; fi
