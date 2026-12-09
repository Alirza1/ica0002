#!/bin/bash
set -Eeuo pipefail

BACKUP_DIR=/home/backup/loki
STAGING_DIR=
PREVIOUS_DIR=

# Prevent overlapping backup preparation runs.
exec 9>/run/lock/prepare-loki-backup.lock
flock -n 9 || {
    echo "Another Loki backup is already running"
    exit 1
}

cleanup() {
    local status=$?

    # Ensure Loki is restarted after a failure.
    if ! systemctl is-active --quiet loki; then
        systemctl start loki || true
    fi

    if [[ -n "$STAGING_DIR" && -d "$STAGING_DIR" ]]; then
        rm -rf -- "$STAGING_DIR"
    fi

    exit "$status"
}
trap cleanup EXIT

STAGING_DIR=$(mktemp -d /home/backup/loki-staging.XXXXXX)

# Stop writes while copying the data.
systemctl stop loki

cp -a \
    /tmp/loki/chunks \
    /tmp/loki/rules \
    /tmp/loki/tsdb-shipper-active \
    /tmp/loki/wal \
    "$STAGING_DIR/"

chown -R backup:backup "$STAGING_DIR"
chmod 0700 "$STAGING_DIR"

# Restart Loki before publishing the backup.
systemctl start loki

# Preserve the previous backup using a unique name.
PREVIOUS_DIR="/home/backup/loki-previous.$(date +%s)"

if [[ -d "$BACKUP_DIR" ]]; then
    mv -T "$BACKUP_DIR" "$PREVIOUS_DIR"
fi

# Publish the complete backup.
if ! mv -T "$STAGING_DIR" "$BACKUP_DIR"; then
    if [[ -d "$PREVIOUS_DIR" ]]; then
        mv -T "$PREVIOUS_DIR" "$BACKUP_DIR"
    fi
    echo "Failed to publish Loki backup" >&2
    exit 1
fi

STAGING_DIR=

echo "Loki backup preparation completed successfully"
