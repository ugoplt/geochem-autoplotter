#!/bin/sh
# Puts the site in a folder: sh web/build.sh public
set -e
mkdir -p "$1"
cp web/index.html web/site.css web/site.js web/work.js web/worker.js web/exemples.js web/logo.svg web/logo.png web/partage.png \
   web/archivo.woff2 web/archivo-LICENSE.txt "$1"
cp -r web/vues "$1"
tar czf "$1/app.tar.gz" --exclude=__pycache__ web/studio.py geochem \
    examples/published examples/zircon_alaska.py examples/usgs_yukon_tanana
