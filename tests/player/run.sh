#!/bin/bash
# lumen-player on Xvfb, driven by MPRIS and by keys: it plays a queue of music and video, one after the other, shows
# what the settings say, keeps the screen on only for a video, is one program, and comes back where it was.
#
#   tests/player/run.sh PREFIX
set -u
PREFIX=${1:-/usr/local}
if [ -z "${PLAYER_TEST_BUS:-}" ]; then PLAYER_TEST_BUS=1 exec dbus-run-session -- "$0" "$@"; fi
WORK=$(mktemp -d)
trap 'kill $(jobs -p) 2>/dev/null; wait 2>/dev/null; rm -rf "$WORK"' EXIT
unset WAYLAND_DISPLAY
export HOME=$WORK/home XDG_CONFIG_HOME=$WORK/home/.config XDG_STATE_HOME=$WORK/home/.local/state XDG_CACHE_HOME=$WORK/home/.cache
export XDG_RUNTIME_DIR=$WORK/run DISPLAY=${DISP:-:94} GDK_BACKEND=x11 NO_AT_BRIDGE=1 GTK_USE_PORTAL=0 PATH=$PREFIX/bin:$PATH
export LUMEN_TEST=1 LANGUAGE=en LC_ALL=C.UTF-8 LIBGL_ALWAYS_SOFTWARE=1
mkdir -p "$HOME"; mkdir -m 700 "$XDG_RUNTIME_DIR"
n=0 fails=0
ok() { n=$((n + 1)); if [ "$1" = 0 ]; then echo "ok $n - $2"; else fails=$((fails + 1)); echo "not ok $n - $2"; fi; }
until_() { local i; for i in $(seq 100); do "$@" && return 0; sleep 0.1; done; return 1; }
Xvfb "$DISPLAY" -screen 0 1200x800x24 -nolisten tcp >/dev/null 2>&1 &
for i in $(seq 50); do xprop -root >/dev/null 2>&1 && break; sleep 0.1; done

python3 -B -W ignore "$(dirname "$0")/window_test.py" "$PREFIX/bin/lumen-player" 2>"$WORK/window"; r=$?
[ $r = 0 ] || cat "$WORK/window"; ok $r "a slow folder shows that it is read, and buttons look pressed"
! grep -E 'CRITICAL|Gtk-WARNING' "$WORK/window"; ok $? "without a complaint from GTK"
rm -rf "$XDG_STATE_HOME"

M="$WORK/some music"; mkdir "$M"
ffmpeg -v error -f lavfi -i color=red:s=64x64 -frames:v 1 "$WORK/art.png"
ffmpeg -v error -f lavfi -i "aevalsrc='0.4*sin(2*PI*110*t)+0.2*sin(2*PI*1500*t)':d=30:s=44100" -i "$WORK/art.png" -map 0 -map 1 \
    -disposition:v attached_pic -metadata title="One & <two>" -metadata artist=Somebody -metadata album=Record "$M/1 é.mp3"
ffmpeg -v error -f lavfi -i sine=440:d=3 -metadata title=Second "$M/2.flac"
ffmpeg -v error -f lavfi -i testsrc2=s=320x180:r=25:d=20 -f lavfi -i sine=300:d=20 -c:v mpeg4 -shortest "$M/3.mkv"
echo 'not music' >"$M/4.txt"; echo broken >"$M/9.mp3"

# who asks for the screen to stay on
cat >"$WORK/saver.py" <<'P'
import sys
from gi.repository import Gio, GLib
X = """<node><interface name="org.freedesktop.ScreenSaver"><method name="Inhibit"><arg direction="in" type="s"/>
<arg direction="in" type="s"/><arg direction="out" type="u"/></method><method name="UnInhibit"><arg direction="in" type="u"/>
</method></interface></node>"""
def call(c, who, path, face, name, args, i):
    print(name, *args.unpack(), flush=True)
    i.return_value(GLib.Variant("(u)", (7,)) if name == "Inhibit" else None)
Gio.bus_own_name(Gio.BusType.SESSION, "org.freedesktop.ScreenSaver", 0, lambda c, _n: c.register_object(
    "/org/freedesktop/ScreenSaver", Gio.DBusNodeInfo.new_for_xml(X).interfaces[0], call, None, None), None, None)
GLib.MainLoop().run()
P
python3 "$WORK/saver.py" >"$WORK/saver" 2>/dev/null &

O=/org/mpris/MediaPlayer2 D=org.mpris.MediaPlayer2.lumen_player
get() { gdbus call --session -d $D -o $O -m org.freedesktop.DBus.Properties.Get org.mpris.MediaPlayer2.Player "$1" 2>/dev/null; }
put() { gdbus call --session -d $D -o $O -m org.freedesktop.DBus.Properties.Set org.mpris.MediaPlayer2.Player "$1" "$2" >/dev/null; }
do_() { gdbus call --session -d $D -o $O -m org.mpris.MediaPlayer2.Player."$@" >/dev/null; }
is() { get "$1" | grep -qF -- "$2"; }
at() { get Position | grep -o '[0-9]*' | tail -1; }
wins() { xdotool search --onlyvisible --classname '^lumen-player$' 2>/dev/null | wc -l; }
key() { xdotool key --clearmodifiers "$@"; sleep 0.4; }
start() { lumen-player "$@" 2>>"$WORK/err" & P=$!; until_ eval '[ "$(wins)" = 1 ]'; sleep 0.5
          W=$(xdotool search --onlyvisible --classname '^lumen-player$' | head -1); xdotool windowfocus --sync "$W"; }

start "$M"
ok $? "it opens a folder, a space in its name included"
until_ is PlaybackStatus Playing; ok $? "and plays"
until_ is Metadata "One & <two>"; is Metadata Somebody && is Metadata Record; ok $? "MPRIS has the tags"
until_ is Metadata mpris:artUrl; ok $? "and the cover"
tracks() { gdbus call --session -d $D -o $O -m org.freedesktop.DBus.Properties.Get org.mpris.MediaPlayer2.TrackList Tracks | grep -o track/ | wc -l; }
[ "$(tracks)" = 4 ]; ok $? "the queue has what can be played, and nothing else"
a=$(at); sleep 1; b=$(at); [ "$b" -gt "$a" ]; ok $? "the position goes on"

# the visualizer: colours other than the window's all over it, and moving
seen() { import -window "$W" "$WORK/$1.png"; }
xdotool mousemove 1190 790; sleep 0.5; seen v1; sleep 0.4; seen v2
[ "$(compare -metric AE "$WORK/v1.png" "$WORK/v2.png" null: 2>&1 | grep -o '^[0-9]*')" -gt 500 ]; ok $? "the visualizer moves"
do_ Pause; until_ is PlaybackStatus Paused; ok $? "Pause"
key space; until_ is PlaybackStatus Playing; ok $? "space plays again"
do_ Seek 10000000; until_ eval '[ "$(at)" -gt 10000000 ]'; ok $? "Seek"
put Volume "<0.5>"; until_ is Volume 0.5; ok $? "Volume"
seen=$(PYTHONPATH=$PREFIX/share/lumen-wm python3 -B -c 'import lumen_player_visual as v; print(*v.STYLES[1:], v.STYLES[0])')
do_ Pause                       # there are many, and the song is short
for s in $seen; do key v; sleep 0.2; done        # so that each is drawn
do_ Play
kill -0 $P; ok $? "V goes through the visualizers"
for k in q i l comma; do key $k; done; key Escape
kill -0 $P; ok $? "the queue, tags, lyrics and settings open"

lumen-player --enqueue "$M/2.flac"; until_ eval '[ "$(tracks)" = 5 ]'
[ "$(wins)" = 1 ]; ok $? "a second call adds to the queue of the one window"
[ ! -s "$WORK/saver" ]; ok $? "music lets the screen go off"
do_ Next; until_ is Metadata "'Second'"; ok $? "Next"
until_ is Metadata "3.mkv"; ok $? "at its end, the next one starts by itself"
until_ grep -q '^Inhibit lumen-player' "$WORK/saver"; ok $? "a video keeps the screen on"
sleep 1; seen film; [ "$(convert "$WORK/film.png" -format %k info:)" -gt 50 ]; ok $? "and is seen"
do_ Pause; until_ grep -q '^UnInhibit 7' "$WORK/saver"; ok $? "paused, it does not"
do_ Play; do_ Next; until_ is Metadata "2.flac"; ok $? "a file that can't be played is passed over"

start_w=$(xdotool getwindowgeometry "$W" | grep -o '[0-9]*x[0-9]*'); key m; sleep 0.5
[ "$(xdotool getwindowgeometry "$W" | grep -o '[0-9]*x[0-9]*')" != "$start_w" ]; ok $? "M makes it small"
big() { [ "$(xdotool getwindowgeometry "$W" | grep -o '[0-9]*x[0-9]*')" = "$start_w" ]; }
hit=0
for x in 6 18 30; do            # all of the button, with nothing over it
    set -- $(xdotool getwindowgeometry --shell "$W" | sed -n 's/^\(X\|Y\|WIDTH\)=//p')
    xdotool mousemove $(($1 + $3 - 84 + x)) $(($2 + 46)); sleep 0.2; xdotool click 1; sleep 0.5
    big && { hit=$((hit + 1)); key m; sleep 0.5; }
done
[ $hit = 3 ]; ok $? "its button gives the size back wherever it is touched"
key m; until_ eval '[ "$(xdotool getwindowgeometry "$W" | grep -o "[0-9]*x[0-9]*")" = "$start_w" ]'; ok $? "and M gives its size back"

lumen-player "$M/1 é.mp3"; until_ is Metadata "One & <two>"; do_ Seek 15000000; until_ eval '[ "$(at)" -gt 15000000 ]'
key ctrl+q; until_ eval '! kill -0 $P 2>/dev/null'; wait $P; ok $? "Ctrl+Q closes it, with nothing gone wrong"
start; until_ is Metadata "One & <two>"; until_ eval '[ "$(at)" -gt 14000000 ]'
is PlaybackStatus Paused; ok $? "opened again, it waits where it was"
gdbus call --session -d $D -o $O -m org.mpris.MediaPlayer2.Quit >/dev/null; wait $P; ok $? "Quit"
echo '{"queue": 7, "volume": "loud", "style": []}' >"$XDG_STATE_HOME/lumen/player.json"
start; ok $? "what it kept being nonsense, it opens all the same"
kill $P; wait $P 2>/dev/null
grep -v '^$\|dconf\|jack\|JackShm' "$WORK/err" | grep -i 'Traceback\|Error\|CRITICAL\|WARNING'; [ $? = 1 ]; ok $? "with nothing to complain about"
echo "1..$n"
[ $fails = 0 ]
