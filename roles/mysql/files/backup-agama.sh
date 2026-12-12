#!/usr/bin/env bash
set -Eeuo pipefail

DEST=/home/backup/mysql/agama.sql
TMP=$(mktemp /home/backup/.agama.sql.XXXXXX)

trap 'rm -f "$TMP"' EXIT

mysqldump --single-transaction --databases agama > "$TMP"

if ! grep -q '^CREATE TABLE ' "$TMP"; then
    echo "ERROR: SQL dump contains no CREATE TABLE statements" >&2
    exit 1
fi

if ! grep -q '^-- Dump completed' "$TMP"; then
    echo "ERROR: SQL dump appears incomplete" >&2
    exit 1
fi

chmod 0600 "$TMP"
mv -f "$TMP" "$DEST"

echo "Agama database backup completed successfully"
