#!/usr/bin/env bash
# Add the badge (Ensenada Flow mark and name, UABC pictogram and name) to the top metal (met5) of a finished GDS.
#   docs/scripts/logo/add_logo.sh IN.gds OUT.gds
# Needs klayout (the LibreLane shell has it). Env: KLAYOUT, SVG (default docs/logo/ensenada_flow_uabc_badge.svg),
# WIDTH_UM (width of that SVG in micrometres, 98.6), CX_UM / CY_UM (centre of the badge on the die, default 122 / 66).
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
repo="$(cd "$here/../../.." && pwd)"
in="${1:?usage: add_logo.sh IN.gds OUT.gds}"; out="${2:?usage: add_logo.sh IN.gds OUT.gds}"
KLAYOUT="${KLAYOUT:-klayout}"; SVG="${SVG:-$repo/docs/logo/ensenada_flow_uabc_badge.svg}"
command -v "$KLAYOUT" >/dev/null || { echo "klayout not found: run from the LibreLane shell or set KLAYOUT"; exit 1; }
rm -f "$out"
"$KLAYOUT" -b -r "$here/add_logo.py" -rd src="$in" -rd svg="$SVG" -rd out="$out" \
  -rd width_um="${WIDTH_UM:-98.6}" -rd cx_um="${CX_UM:-122}" -rd cy_um="${CY_UM:-66}" \
  -rd report="${out%.gds}.logo.json"
[ -s "$out" ] || { echo "no output written: the drawing failed its own checks, see above"; exit 1; }
echo "wrote $out"
