#!/usr/bin/env bash
# Figures made with TinyTapeout's tools: the die view (21) and the 3D views (37-43).
#   docs/scripts/tt3d/render_tt.sh [run-dir]          (default: runs/final_5ns)
# Needs: git, node >= 20 with npm, Google Chrome or Chromium (CHROME=/path/to/it), klayout,
#        a python3 with Pillow (PYTHON=; the LibreLane shell's own python3 has none, so /usr/bin/python3 is tried),
#        pngquant, the sky130A PDK, and network access on the first run.
# KLayout comes with the LibreLane environment: run this inside it, or set KLAYOUT=/path/to/klayout.
# Third-party code is downloaded at pinned commits into TT3D_DIR (default: runs/tt3d), never into the repo.
set -euo pipefail
S=$(cd "$(dirname "$0")" && pwd)
ROOT=$(cd "$S/../../.." && pwd)
RUN=$(realpath "${1:-$ROOT/runs/final_5ns}")
W=$(realpath -m "${TT3D_DIR:-$ROOT/runs/tt3d}")
PDK=${PDK_ROOT:-$HOME/.ciel}/sky130A
PORT=${PORT:-5199}
VIEWER_SHA=50b04ad4fa5bcee51a8fb48c96289ad4fc6abfdb   # TinyTapeout/tinytapeout_gds_viewer
RENDERS_SHA=cea51d9c24d6ecba649d63290ad15becb5c33866  # TinyTapeout/tinytapeout-chip-renders
PUPPETEER=26.2.0
KLAYOUT=${KLAYOUT:-klayout}
die() { echo "$*" >&2; exit 1; }
command -v "$KLAYOUT" >/dev/null || die "klayout not found: enter the LibreLane shell or set KLAYOUT="
for tool in git node npm pngquant curl; do command -v "$tool" >/dev/null || die "$tool not found"; done
[ -x "${CHROME:-/usr/bin/google-chrome}" ] || die "Chrome not found: set CHROME=/path/to/chrome or chromium"
for py in ${PYTHON:-python3 /usr/bin/python3}; do
  "$py" -c 'import PIL' 2>/dev/null && PYTHON=$py && break
  py=
done
[ -n "$py" ] || die "no python3 with Pillow found: set PYTHON="
export QT_QPA_PLATFORM=${QT_QPA_PLATFORM:-offscreen}

fetch() {  # repository, directory, commit, [only this folder]
  [ -d "$2/.git" ] || git clone -q --filter=blob:none --no-checkout "https://github.com/TinyTapeout/$1" "$2"
  [ -z "${4:-}" ] || git -C "$2" sparse-checkout set "$4"
  git -C "$2" checkout -qf "$3"
}

mkdir -p "$W/out"
rm -f "$W"/out/*.png
echo "== TinyTapeout tools"
fetch tinytapeout_gds_viewer "$W/viewer" "$VIEWER_SHA"
fetch tinytapeout-chip-renders "$W/chip-renders" "$RENDERS_SHA" scripts
python3 "$S/patch_viewer.py" "$W/viewer"
(cd "$W/viewer" && npm ci --ignore-scripts --no-audit --no-fund --silent)
npm install --prefix "$W/shot" --ignore-scripts --no-audit --no-fund --silent "puppeteer-core@$PUPPETEER"

echo "== layout files"
PUB="$W/viewer/public"
cp "$RUN/final/gds/top.gds" "$PUB/top.gds"
cp "${LOGO_GDS:-$ROOT/docs/gds/cpu8_final_5ns_logo.gds}" "$PUB/logo.gds"   # the same die with the logo (docs/scripts/logo)
"$KLAYOUT" -zz -r "$S/prep_gds.py" -rd chip="$PUB/top.gds" -rd lib="$PDK/libs.ref/sky130_fd_sc_hd/gds/sky130_fd_sc_hd.gds" \
  -rd spec="$S/shots.json" -rd outdir="$PUB"

echo "== die view"
LYP="$W/chip-renders/scripts/lyp/sky130A.lyp"
"$KLAYOUT" -zz -r "$S/render_2d.py" -rd gds="$PUB/top.gds" -rd lyp="$LYP" -rd out="$W/out/21_gds_full.png"

echo "== 3D views"
(cd "$W/viewer" && exec node_modules/.bin/vite --port "$PORT" --strictPort --host 127.0.0.1) > "$W/vite.log" 2>&1 &
VITE=$!
trap 'kill "$VITE" 2>/dev/null || true' EXIT
for _ in $(seq 60); do curl -sf -o /dev/null "http://127.0.0.1:$PORT/" && break; sleep 0.5; done
kill -0 "$VITE"  # stop here if the server died (port already in use, for example)
node "$S/shots.mjs" "$W/shot" "http://127.0.0.1:$PORT" "$S/shots.json" "$W/out" ${ONLY:-}   # ONLY="44_3d_logo_die" renders just those shots

echo "== shrink and copy to docs/img"
"$PYTHON" - "$W/out" "$ROOT/docs/img" <<'PY'
import glob, os, subprocess, sys
from PIL import Image
src, dst = sys.argv[1], sys.argv[2]
for f in sorted(glob.glob(os.path.join(src, "[0-9][0-9]_*.png"))):
    name = os.path.basename(f)
    die_view = name.startswith("21_")
    im = Image.open(f).convert("RGB")
    w = 1400 if die_view else im.width // 2  # the 3D views are captured at twice the size
    out = os.path.join(dst, name)
    im.resize((w, round(im.height * w / im.width)), Image.LANCZOS).save(out, optimize=True)
    colours = ["64"] if die_view else ["--quality=60-95"]
    subprocess.run(["pngquant", "--force", "--speed=1", "--output", out, *colours, out], check=True)
    print(f"{name:32s} {os.path.getsize(out) // 1024:5d} KiB")
PY
