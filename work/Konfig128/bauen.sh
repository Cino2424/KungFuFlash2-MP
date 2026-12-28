# Wird von den build.sh der Module eingelesen. Setzt HOST_ (mit Kommas), BASIS und TOKEN_.
# HOST=<Adresse> geht vor, dann SERVER aus C128.TXT. NEUTRAL=1 oder nichts davon: ohne Adresse
# und ohne Code, dann gilt nur die C128.TXT auf der KFF2-Karte. So muss die veröffentlichte Fassung sein.
kf_wert(){ PYTHONPATH=../Konfig128 python3 -B -c 'import konfig,sys;print(konfig.load().get(sys.argv[1],""))' "$1"; }
HOST_=0,0,0,0; TOKEN_=0,0,0,0,0,0,0,0; BASIS=6431
if [ -z "${NEUTRAL:-}" ]; then
 h=${HOST:-$(kf_wert server)}
 if [ -n "$h" ]; then
  HOST_=$(echo "$h" | tr . ,); p=$(kf_wert port); BASIS=${p:-6431}; t=$(kf_wert code)
  if [ -z "$t" ]; then
   if [ ! -s .env.token ]; then
    (umask 077; python3 -c 'import secrets;print(f"{secrets.randbelow(10**8):08d}")' > .env.token)
   fi
   t=$(cat .env.token)
  fi
  TOKEN_="\"$t\""
 fi
fi
[ "$HOST_" != 0,0,0,0 ] || echo "Ohne Adresse und Code gebaut, beides kommt aus C128.TXT auf der KFF2-Karte."
