#!/bin/bash
#
# Install the WireLog container status reporter as a systemd service.
#
#   sudo ./install_status_reporter.sh            install (or update) and start it
#   sudo ./install_status_reporter.sh uninstall  stop and remove it
#
# The service runs as the user who invoked sudo. That user must be able to
# run docker commands (for example, be a member of the docker group).

set -e

cd "$(dirname "$0")"

UNIT_NAME="wirelog-status-reporter.service"
UNIT_PATH="/etc/systemd/system/$UNIT_NAME"

if [ "$(id -u)" -ne 0 ]; then
    echo "ERROR: Run this script with sudo."
    exit 1
fi

if ! command -v systemctl >/dev/null 2>&1; then
    echo "ERROR: systemd is not available on this system."
    exit 1
fi

if [ "${1:-}" = "uninstall" ]; then
    systemctl disable --now "$UNIT_NAME" 2>/dev/null || true
    rm -f "$UNIT_PATH"
    systemctl daemon-reload
    echo "Removed $UNIT_NAME."
    exit 0
fi

WIRELOG_DIR="$(pwd -P)"
WIRELOG_USER="${SUDO_USER:-}"
PYTHON="$(command -v python3 || true)"

if [ -z "$WIRELOG_USER" ] || [ "$WIRELOG_USER" = "root" ]; then
    echo "ERROR: Run this script with sudo from your normal user account,"
    echo "so the service does not run as root."
    exit 1
fi

case "$WIRELOG_DIR" in
    *[[:space:]]*|*'|'*)
        echo "ERROR: The WireLog directory path must not contain spaces or '|':"
        echo "  $WIRELOG_DIR"
        exit 1
        ;;
esac

if [ -z "$PYTHON" ]; then
    echo "ERROR: python3 is not installed."
    exit 1
fi

if ! sudo -u "$WIRELOG_USER" docker info >/dev/null 2>&1; then
    echo "ERROR: User '$WIRELOG_USER' cannot run docker commands."
    echo "Add the user to the docker group, log out and back in, then retry:"
    echo "  sudo usermod -aG docker $WIRELOG_USER"
    exit 1
fi

if ! sudo -u "$WIRELOG_USER" test -w "$WIRELOG_DIR/persistent"; then
    echo "ERROR: User '$WIRELOG_USER' cannot write to $WIRELOG_DIR/persistent."
    exit 1
fi

sed \
    -e "s|@@WIRELOG_DIR@@|$WIRELOG_DIR|g" \
    -e "s|@@WIRELOG_USER@@|$WIRELOG_USER|g" \
    -e "s|@@PYTHON@@|$PYTHON|g" \
    systemd/wirelog-status-reporter.service > "$UNIT_PATH"
chmod 644 "$UNIT_PATH"

systemctl daemon-reload
systemctl enable "$UNIT_NAME"
systemctl restart "$UNIT_NAME"

echo
echo "Installed and started $UNIT_NAME (user: $WIRELOG_USER)."
echo "Check it with:  systemctl status $UNIT_NAME"
echo "View its logs:  journalctl -u $UNIT_NAME -f"
