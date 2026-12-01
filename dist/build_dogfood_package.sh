#!/usr/bin/env bash
# Build an emailable AILang CAD test-drive zip (Linux x86_64).
# Same program as ./CAD/scripts/run_cad_app.sh: Gtk shell + cad_app.x.
# Output: dist/AILang-CAD-dogfood-YYYYMMDD.zip
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
STAMP="${DOGFOOD_STAMP:-$(date +%Y%m%d)}"
NAME="AILang-CAD-dogfood-${STAMP}"
OUT="$ROOT/dist/${NAME}"
ZIP="$ROOT/dist/${NAME}.zip"

echo "== dogfood package: $NAME =="

# X11 hosts are the CAD_UI=x11 fallback. Gtk is the window the launcher opens.
if [[ ! -x CAD/host/cad_host_x11 ]] || [[ CAD/host/cad_host_x11 -ot CAD/host/cad_host_x11.c ]]; then
  cc -O2 -o CAD/host/cad_host_x11 CAD/host/cad_host_x11.c -lX11 -lm
fi
if [[ ! -x CAD/host/cad_panel_x11 ]] || [[ CAD/host/cad_panel_x11 -ot CAD/host/cad_panel_x11.c ]]; then
  cc -O2 -o CAD/host/cad_panel_x11 CAD/host/cad_panel_x11.c -lX11
fi
if [[ ! -x CAD/host/cad_shell_gtk ]] || [[ CAD/host/cad_shell_gtk -ot CAD/host/cad_shell_gtk.cxx ]] \
   || [[ CAD/host/cad_shell_gtk -ot CAD/host/tree_eye.h ]]; then
  make -C CAD/host gtk
fi

rm -rf "$OUT"
mkdir -p "$OUT/bin" "$OUT/scripts" "$OUT/samples" "$OUT/docs" "$OUT/sql"

# Rebuild the kernel when CAD sources are newer than ./cad_app.x.
# Write the new binary only into the zip staging dir.
need_app=0
if [[ ! -x cad_app.x ]]; then
  need_app=1
fi
if [[ "$need_app" -eq 0 ]]; then
  for src in CAD/*.ailang CAD/*/*.ailang Librarys/Cad/*.ailang Librarys/Cad/*/*.ailang; do
    if [[ -f "$src" && cad_app.x -ot "$src" ]]; then
      need_app=1
      break
    fi
  done
fi
if [[ "$need_app" -eq 1 ]]; then
  echo "building cad_app.x from current source into the package..."
  ./ailang.x CAD/cad_app.ailang "$OUT/bin/cad_app.x"
else
  cp -f cad_app.x "$OUT/bin/cad_app.x"
fi
chmod +x "$OUT/bin/cad_app.x"

cp -f dist/dogfood/README.md "$OUT/README.md"
cp -f install_dogfood.sh "$OUT/install.sh"
chmod +x "$OUT/install.sh"
cp -f LICENSE "$OUT/LICENSE" 2>/dev/null || cp -f License.md "$OUT/LICENSE"
cp -f WORKSPACE.md "$OUT/WORKSPACE.md" 2>/dev/null || true
cp -f docs/cad/CAD_UI_PLAN.md "$OUT/docs/CAD_UI_PLAN.md" 2>/dev/null || true

cp -f CAD/host/cad_shell_gtk "$OUT/bin/cad_shell_gtk"
cp -f CAD/host/cad_host_x11 "$OUT/bin/cad_host_x11"
cp -f CAD/host/cad_panel_x11 "$OUT/bin/cad_panel_x11"
cp -f CAD/sql/cad_schema.sql CAD/sql/cad_ui_catalog.sql "$OUT/sql/"
chmod +x "$OUT/bin/"*

# Kit scripts use /tmp/cad_app, the directory the kernel hardcodes.
if [[ -f dist/dogfood/scripts/cad_cmd.sh ]]; then
  cp -f dist/dogfood/scripts/cad_cmd.sh dist/dogfood/scripts/cad_shot.sh \
    dist/dogfood/scripts/frame_to_png.py dist/dogfood/scripts/run_dogfood.sh "$OUT/scripts/"
else
  cp -f CAD/scripts/cad_cmd.sh CAD/scripts/cad_shot.sh CAD/scripts/frame_to_png.py \
    dist/dogfood/scripts/run_dogfood.sh "$OUT/scripts/"
fi
chmod +x "$OUT/scripts/"*.sh

# sample DXF if present
for f in test-stl/test-dxf-files/diamond.dxf test-stl/test-dxf-files/bridge.dxf \
         test-stl/sample_fusion_sketch.dxf; do
  [[ -f "$f" ]] && cp -f "$f" "$OUT/samples/" && break
done

# one viewport shot if we have a recent smoke image
for f in /tmp/cad_ang.png /tmp/cad_restored.png /tmp/cad_ui_smoke.png; do
  if [[ -f "$f" ]]; then
    cp -f "$f" "$OUT/docs/viewport_sample.png"
    break
  fi
done

cat > "$OUT/GITHUB.txt" <<'EOF'
AILang Self-Hosting monorepo
https://github.com/AiLang-Author/Ailang-Self-Hosting-

This zip is a CAD test-drive kit (Linux x86_64).
Unzip, then: bash install.sh
Launch:      bash scripts/run_dogfood.sh
That is the same program as ./CAD/scripts/run_cad_app.sh in the repo.
EOF

rm -f "$ZIP"
( cd "$ROOT/dist" && zip -r -9 "${NAME}.zip" "$NAME" -x '*.DS_Store' )
SIZE=$(du -h "$ZIP" | awk '{print $1}')
echo "Wrote $ZIP ($SIZE)"
ls -la "$ZIP"
