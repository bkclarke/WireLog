#!/bin/sh
# Rebuild static/js/echarts.wirelog.min.js, WireLog's cut-down Apache ECharts.
# Needs Node.js. Add chart types or components to entry.js, then run:
#   sh tools/echarts/build.sh
set -e
VERSION=6.1.0
HERE=$(cd "$(dirname "$0")" && pwd)
ROOT=$(cd "$HERE/../.." && pwd)
WORK=$(mktemp -d)
trap 'rm -rf "$WORK"' EXIT
cp "$HERE/entry.js" "$WORK/"
cd "$WORK"
npm init -y >/dev/null
npm install --silent "echarts@$VERSION" esbuild
npx esbuild entry.js --bundle --minify --format=iife --legal-comments=none \
  --banner:js="/*! Apache ECharts $VERSION (https://echarts.apache.org), Apache License 2.0. Custom WireLog build: line, scatter and gauge charts; grid, tooltip, legend, brush, toolbox, markLine, markArea, markPoint, graphic and title components; canvas renderer. See echarts-LICENSE.txt and echarts-NOTICE.txt. */" \
  --outfile="$ROOT/static/js/echarts.wirelog.min.js"
cp node_modules/echarts/LICENSE "$ROOT/static/js/echarts-LICENSE.txt"
cp node_modules/echarts/NOTICE "$ROOT/static/js/echarts-NOTICE.txt"
echo "Built static/js/echarts.wirelog.min.js"
