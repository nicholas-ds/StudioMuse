#!/bin/bash
# StudioMuse installer: copies the GIMP 3 plugin from this repo into GIMP's
# per-user plug-ins folder. Never starts or kills GIMP.

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
SOURCE="$REPO_ROOT/studiomuse"

if [[ -n "${GIMP_PLUGIN_DIR:-}" ]]; then
    DEST="$GIMP_PLUGIN_DIR"
else
    case "$(uname -s)" in
        MINGW*|MSYS*|CYGWIN*)
            DEST="$APPDATA/GIMP/3.0/plug-ins/studiomuse"
            ;;
        Darwin)
            DEST="$HOME/Library/Application Support/GIMP/3.0/plug-ins/studiomuse"
            ;;
        *)
            DEST="${XDG_CONFIG_HOME:-$HOME/.config}/GIMP/3.0/plug-ins/studiomuse"
            ;;
    esac
fi

ITEMS=(studiomuse.py __init__.py app core gui tools ui)

if [[ "${1:-}" == "--dry-run" ]]; then
    echo "Destination: $DEST"
    for item in "${ITEMS[@]}"; do
        echo "copy $item"
    done
    exit 0
fi

case "$(uname -s)" in
    MINGW*|MSYS*|CYGWIN*)
        if tasklist 2>/dev/null | grep -qi gimp; then
            echo "Close GIMP before installing StudioMuse." >&2
            exit 1
        fi
        ;;
    *)
        if pgrep -i gimp >/dev/null 2>&1; then
            echo "Close GIMP before installing StudioMuse." >&2
            exit 1
        fi
        ;;
esac

rm -rf "$DEST"
mkdir -p "$DEST"

for item in "${ITEMS[@]}"; do
    cp -R "$SOURCE/$item" "$DEST/"
done

find "$DEST" \( -type d -name '__pycache__' -o -type f \( -name '*.pyc' -o -name '*~' \) \) -exec rm -rf {} +

chmod +x "$DEST/studiomuse.py"

echo "Installed StudioMuse to $DEST"
echo "Your StudioMuse user data lives in the GIMP user folder under studiomuse/ and is not touched by this install."
