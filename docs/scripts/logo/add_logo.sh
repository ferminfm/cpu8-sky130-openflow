#!/usr/bin/env bash
# Add the Ensenada Flow lockup to the top metal (met5) of a finished GDS.
#   docs/scripts/logo/add_logo.sh IN.gds OUT.gds
# Needs klayout (the LibreLane shell has it). Env: KLAYOUT, SVG (default docs/logo/ensenada_flow_lockup_mono.svg),
# WIDTH_UM (width of the name "Ensenada" in micrometres, default 145), CX_UM / CY_UM (centre of the logo, default 92.7 / 105.7).
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
repo="$(cd "$here/../../.." && pwd)"
in="${1:?usage: add_logo.sh IN.gds OUT.gds}"; out="${2:?usage: add_logo.sh IN.gds OUT.gds}"
KLAYOUT="${KLAYOUT:-klayout}"; SVG="${SVG:-$repo/docs/logo/ensenada_flow_lockup_mono.svg}"
command -v "$KLAYOUT" >/dev/null || { echo "klayout not found: run from the LibreLane shell or set KLAYOUT"; exit 1; }
rm -f "$out"
"$KLAYOUT" -b -r "$here/add_logo.py" -rd src="$in" -rd svg="$SVG" -rd out="$out" \
  -rd width_um="${WIDTH_UM:-145}" -rd cx_um="${CX_UM:-92.7}" -rd cy_um="${CY_UM:-105.7}" \
  -rd report="${out%.gds}.logo.json"
[ -s "$out" ] || { echo "no output written: the drawing failed its own checks, see above"; exit 1; }
echo "wrote $out"
