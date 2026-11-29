#!/bin/sh
# Publica la web de Omnia (carpeta site/) en la rama gh-pages, que GitHub Pages sirve en
# https://wasav1.github.io/omnia-launcher/ (Settings → Pages → «Deploy from a branch», rama gh-pages, carpeta /).
# Se usa una rama aparte porque la llave de este equipo no puede subir flujos de GitHub Actions.
# Uso: tools/publicar-web.sh      (desde main, con site/ ya unido y sin cambios pendientes)
set -eu
cd "$(dirname "$0")/.."
if [ -n "$(git status --porcelain -- site)" ]; then
  echo "Hay cambios sin guardar en site/: haz commit primero." >&2
  exit 1
fi
rev=$(git subtree split --prefix site HEAD)
git push origin "$rev:refs/heads/gh-pages"
echo "Publicado: gh-pages → $rev"
