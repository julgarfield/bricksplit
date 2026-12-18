#!/bin/zsh
set -eu
cd "${0:A:h}"
export PATH="$HOME/.local/bin:/opt/homebrew/bin:/usr/local/bin:$PATH"
url=http://localhost:8787
if curl -fsS "$url/manifest.webmanifest" 2>/dev/null | grep -q 'BrickSplit'; then
    open "$url"
    exit 0
fi
(
    for attempt in {1..300}; do
        if curl -fsS "$url/manifest.webmanifest" 2>/dev/null | grep -q 'BrickSplit'; then
            open "$url"
            break
        fi
        sleep 1
    done
) &
exec ./launch.sh
