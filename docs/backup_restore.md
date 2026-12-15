# Backup and Restore Procedure

Backups are stored on `backup.nexora.io` using Duplicity. The local backup user is `backup`; the remote account is `Alirza1`. The backup files are not encrypted by Duplicity.

## Infrastructure

| VM | Services | Backup responsibility |
|---|---|---|
| Alirza1-1 | MySQL primary, Agama, HAProxy, Keepalived, secondary DNS | MySQL restoration |
| Alirza1-2 | MySQL replica, Agama, HAProxy, Keepalived, secondary DNS | MySQL dump and upload |
| Alirza1-3 | Prometheus, Loki, Grafana, primary DNS | Prometheus and Loki backup and restoration |

Run each procedure on the indicated VM. For a test, start with the live service healthy. Run the initial `sudo -i` separately, then paste each Bash block in order in the same root session. Do not reuse variables from another service. The root shell uses `set -euo pipefail` so an unexpected command failure stops the procedure. If it exits, reconnect, inspect the error and use the explicit rollback commands where applicable; do not delete any preserved data. Do not run tests during scheduled backup preparation or upload (see `docs/backup_sla.md`). Check free space before downloading and again before copying data. For a real incident, keep the recovered data active instead of performing the test rollback.

## 1. MySQL restoration

MySQL dumps are prepared on Alirza1-2 by `/usr/local/sbin/backup-agama` and uploaded to `rsync://Alirza1@backup.nexora.io/mysql`. Restore directly on Alirza1-1.

### Download and inspect the backup

On Alirza1-1:

First run `sudo -i` and then run:

```bash
set -euo pipefail
df -h /
DIR=$(mktemp -d /home/backup/mysql-restore.XXXXXX)
chown backup:backup "$DIR"
printf 'Download directory: %s\n' "$DIR"
sudo -u backup duplicity --no-encryption --no-restore-ownership restore \
  rsync://Alirza1@backup.nexora.io/mysql "$DIR"
ls -lh "$DIR/agama.sql"
grep -nEi 'CREATE DATABASE|DROP DATABASE|^USE |CREATE TABLE|DROP TABLE|INSERT INTO|Dump completed' "$DIR/agama.sql"
```

Check that the dump is complete, contains the `item` table and refers to `agama`. The tested dump contained unqualified table names and separate `CREATE DATABASE` and `USE` statements. Stop if a different dump contains other database-changing statements or qualified production table names; review it before importing.

### Test restoration without overwriting production

Record the production row count and checksum:

```bash
mysql -e 'SELECT COUNT(*) FROM agama.item; CHECKSUM TABLE agama.item;'
```

Create a new test database (stop if it already exists). Remove the database creation and selection statements from the inspected dump so that the import targets only the test database:

```bash
mysql -e 'CREATE DATABASE agama_restore_test;'
set -o pipefail
sed -e '/^CREATE DATABASE /d' -e '/^USE /d' "$DIR/agama.sql" | mysql agama_restore_test
mysql -e 'SHOW TABLES FROM agama_restore_test; SELECT COUNT(*) FROM agama_restore_test.item;'
mysql -e 'SELECT COUNT(*) FROM agama.item; CHECKSUM TABLE agama.item;'
```

The `item` table must exist and its record count must match the inspected backup, not necessarily the current production count. Live application writes can change the production count or checksum during the test.

On Alirza1-2, verify replication:

```bash
sudo mysql -e 'SHOW REPLICA STATUS\G' | grep -E 'Replica_IO_Running:|Replica_SQL_Running:|Seconds_Behind_Source:|Last_IO_Errno:|Last_SQL_Errno:'
sudo mysql -e 'SELECT COUNT(*) FROM agama.item; CHECKSUM TABLE agama.item;'
```

Both replication threads should report `Yes`, lag should return to zero and both error numbers should be zero. Compare production checksums once concurrent writes have settled. On either web server, verify the local HAProxy Agama frontend:

```bash
curl -fsS -o /dev/null -w 'HTTP %{http_code}\n' http://localhost:88/
```

Expect HTTP 200. Also verify the application through its usual external access URL.

On Alirza1-1, remove only the test database and downloaded test copy:

```bash
mysql -e 'DROP DATABASE agama_restore_test;'
rm -rf -- "$DIR"
```

On each database server verify that the test database is gone:

```bash
sudo mysql -e "SHOW DATABASES LIKE 'agama_restore_test';"
```

The command should return no database after replication catches up.

### Production recovery (only if the database is missing)

This is an incident recovery procedure, not part of the non-destructive restoration test. Perform it only after confirming the production database is missing and selecting a backup from before the incident. Stop application writes on **both** Alirza1-1 and Alirza1-2. On each web server run:

```bash
sudo bash -euo pipefail -c '
  umask 077
  test ! -e /root/agama-before-recovery.txt
  docker ps --format "{{.Names}}" | awk "/^agama-[0-9]+$/" > /root/agama-before-recovery.txt
  cat /root/agama-before-recovery.txt
  xargs -r docker stop < /root/agama-before-recovery.txt
'
```

On Alirza1-1, inspect the database state with `sudo mysql -e 'SHOW DATABASES;'`. Do not import over a populated database. If the database exists, investigate and choose a suitable recovery procedure first. Do not start application containers until the restored database and replication are healthy.

Download into a fresh directory using the download commands above. If the newest backup is after the incident, first inspect the chain using `sudo -u backup duplicity --no-encryption collection-status rsync://Alirza1@backup.nexora.io/mysql`. Use the same download commands but add `--time` followed by the chosen recovery point (for example `--time 2026-12-14T18:10:02Z`) before the `restore` action. The example is not a permanent recovery point; select a valid time before the actual incident. Inspect the dump before importing. If `agama` has been completely dropped, import the original, unfiltered dump as root:

```bash
test -z "$(mysql -NBe "SHOW DATABASES LIKE 'agama';")"
mysql < "$DIR/agama.sql"
mysql -e 'SHOW TABLES FROM agama; SELECT COUNT(*) FROM agama.item;'
```

Verify replication on Alirza1-2 using the commands above. Once the database is healthy, on **both** web servers run:

```bash
sudo bash -euo pipefail -c '
  test -f /root/agama-before-recovery.txt
  xargs -r docker start < /root/agama-before-recovery.txt
  docker ps
'
```

Verify application access and recovered records before deleting `/root/agama-before-recovery.txt` on both hosts. Alternatively use `ansible-playbook infra.yaml --tags agama` on the controller to restore the desired container configuration. Do not reset replication or overwrite existing data as part of this procedure.

## 2. Prometheus restoration

Prometheus runs on Alirza1-3. Scheduled snapshots are created through the administrative API and uploaded from `/var/lib/prometheus/metrics2/snapshots/` to `rsync://Alirza1@backup.nexora.io/prometheus`.

### Download and inspect the snapshot

On Alirza1-3:

First run `sudo -i` and then run:

```bash
set -euo pipefail
df -h /
DIR=$(mktemp -d /home/backup/prometheus-restore.XXXXXX)
chown backup:backup "$DIR"
printf 'Download directory: %s\n' "$DIR"
sudo -u backup duplicity --no-encryption --no-restore-ownership restore \
  rsync://Alirza1@backup.nexora.io/prometheus "$DIR"
du -sh "$DIR"
df -h /
ls -lah "$DIR"
SNAPSHOT=$(python3 - "$DIR" <<'PYTHON'
import json, sys
from pathlib import Path
for snapshot in sorted(Path(sys.argv[1]).iterdir(), reverse=True):
    if snapshot.is_dir() and any(
        json.loads(p.read_text()).get('stats', {}).get('numSamples', 0) > 0
        for p in snapshot.glob('*/meta.json')
    ):
        print(snapshot)
        break
else:
    raise SystemExit('No snapshot containing TSDB samples found')
PYTHON
)
test -d "$SNAPSHOT"
printf 'Selected snapshot: %s\n' "$SNAPSHOT"
find "$SNAPSHOT" -name meta.json
```

Inspect block time ranges and sample counts:

```bash
python3 - "$SNAPSHOT" <<'PY'
import json, sys
from pathlib import Path
from datetime import datetime, timezone
for p in sorted(Path(sys.argv[1]).rglob('meta.json')):
    d = json.loads(p.read_text())
    start = datetime.fromtimestamp(d['minTime']/1000, timezone.utc)
    end = datetime.fromtimestamp(d['maxTime']/1000, timezone.utc)
    print(p.parent.name, start, end, 'samples:', d['stats']['numSamples'])
PY
```

Confirm the selected snapshot contains TSDB blocks with samples. If it does not, inspect another valid snapshot. Confirm the effective service storage path:

```bash
curl -fsS http://localhost:9090/prometheus/api/v1/status/flags | python3 -c 'import json,sys; print(json.load(sys.stdin)["data"]["storage.tsdb.path"])'
```

The expected path is `/var/lib/prometheus/metrics2/`.

### Establish a historical query baseline

Choose a timestamp automatically from the middle of the latest nonempty TSDB block. The baseline may already contain data if the current service has been collecting since before the backup. Record the baseline; the restored service must return actual historical data from the same time.

```bash
QUERY_TIME=$(python3 - "$SNAPSHOT" <<'PYTHON'
import json, sys
from pathlib import Path
from datetime import datetime, timezone
blocks = [json.loads(p.read_text()) for p in Path(sys.argv[1]).glob('*/meta.json')]
blocks = [b for b in blocks if b['stats']['numSamples'] > 0 and b['maxTime'] > b['minTime']]
b = max(blocks, key=lambda x: x['maxTime'])
t = (b['minTime'] + b['maxTime']) // 2
print(datetime.fromtimestamp(t/1000, timezone.utc).isoformat())
PYTHON
)
printf 'Historical query time: %s\n' "$QUERY_TIME"
curl -fsSG http://localhost:9090/prometheus/api/v1/query \
  --data-urlencode 'query=count(up)' --data-urlencode "time=$QUERY_TIME"
```

### Restore the service

Preserve the current TSDB. Stop if the rollback directory already exists. Run each command successfully before proceeding to the next:

```bash
test ! -e /var/lib/prometheus/metrics2-before-restore
test ! -e /var/lib/prometheus/metrics2-restoration-test
systemctl stop prometheus
if [ -d /var/lib/prometheus/metrics2 ]; then
  mv /var/lib/prometheus/metrics2 /var/lib/prometheus/metrics2-before-restore
fi
install -d -o prometheus -g prometheus -m 0755 /var/lib/prometheus/metrics2
cp -a "$SNAPSHOT/." /var/lib/prometheus/metrics2/
chown -R prometheus:prometheus /var/lib/prometheus/metrics2
systemctl start prometheus
```

### Verify recovery

```bash
systemctl is-active prometheus
curl -fsS --retry 30 --retry-delay 2 --retry-connrefused http://localhost:9090/prometheus/-/ready
curl -fsSG http://localhost:9090/prometheus/api/v1/query \
  --data-urlencode 'query=count(up)' --data-urlencode "time=$QUERY_TIME" | \
  python3 -c 'import json,sys; d=json.load(sys.stdin); r=d["data"]["result"]; assert d["status"]=="success" and r and float(r[0]["value"][1])>0, "No historical series"; print("PASS: historical series restored:",r[0]["value"][1])'
```

The historical query must return data from the selected backup interval. A successful service start alone is not proof of data recovery. `count(up)` counts series, not healthy targets.

### Return original data after a test, or roll back a failed restore

Keep the recovered TSDB active for an actual incident recovery. For a test, return the original TSDB to preserve newer metrics. If recovery fails, the same procedure can return the original TSDB (provided it was successfully moved to the rollback path).

```bash
set -euo pipefail
test -d /var/lib/prometheus/metrics2-before-restore
test ! -e /var/lib/prometheus/metrics2-restoration-test
systemctl stop prometheus
if [ -d /var/lib/prometheus/metrics2 ]; then
  mv /var/lib/prometheus/metrics2 /var/lib/prometheus/metrics2-restoration-test
fi
mv /var/lib/prometheus/metrics2-before-restore /var/lib/prometheus/metrics2
systemctl start prometheus
systemctl is-active prometheus
curl -fsS --retry 30 --retry-delay 2 --retry-connrefused http://localhost:9090/prometheus/-/ready
curl -fsSG http://localhost:9090/prometheus/api/v1/query --data-urlencode 'query=sum(up)'
```

The conditional move also handles an interrupted restore where the replacement data directory was never created. If the original data was missing before an incident, there is no original directory to roll back to; keep the restored data and investigate any recovery error. Once the original service and its monitoring targets are verified healthy, remove only the temporary test copies (use the same root session, or recover the exact download path from the previous output):

```bash
rm -rf -- /var/lib/prometheus/metrics2-restoration-test "$DIR"
```

## 3. Loki restoration

Loki runs on Alirza1-3. `/usr/local/sbin/prepare-loki-backup` stops Loki briefly, copies its data, restarts the service and publishes the prepared backup under `/home/backup/loki`. Duplicity uploads it to `rsync://Alirza1@backup.nexora.io/loki`.

### Download and inspect the backup

On Alirza1-3:

First run `sudo -i` and then run:

```bash
set -euo pipefail
df -h /
DIR=$(mktemp -d /home/backup/loki-restore.XXXXXX)
chown backup:backup "$DIR"
printf 'Download directory: %s\n' "$DIR"
sudo -u backup duplicity --no-encryption --no-restore-ownership restore \
  rsync://Alirza1@backup.nexora.io/loki "$DIR"
du -sh "$DIR"
df -h /
ls -lah "$DIR"
for d in chunks rules tsdb-shipper-active wal; do
  test -d "$DIR/$d" || { echo "Missing: $d" >&2; exit 1; }
done
```

Check that all four expected directories are present before proceeding. The service storage path is `/tmp/loki`, with ownership `loki:nogroup`.

### Establish a historical query baseline

Use the modification time of the restored backup root, which Duplicity preserved in the previous restoration test. Query the preceding 12 hours, ending at backup preparation time. If no historical logs are returned after restoration, inspect the available labels and the backup timestamps, then select an appropriate interval. The baseline may contain data when the active service already covers the backup period.

```bash
BACKUP_EPOCH=$(stat -c %Y "$DIR")
START=$(date -u -d "@$((BACKUP_EPOCH - 43200))" +%Y-%m-%dT%H:%M:%SZ)
END=$(date -u -d "@$BACKUP_EPOCH" +%Y-%m-%dT%H:%M:%SZ)
printf 'Historical query: %s to %s\n' "$START" "$END"
curl -fsSG http://localhost:3100/loki/api/v1/query_range \
  --data-urlencode 'query={job="syslog"}' \
  --data-urlencode "start=$START" --data-urlencode "end=$END" \
  --data-urlencode 'limit=5'
```

### Restore the service

Stop if the rollback directory already exists. Run each command successfully before proceeding to the next:

```bash
test ! -e /tmp/loki-before-restore
test ! -e /tmp/loki-restoration-test
systemctl stop loki
if [ -d /tmp/loki ]; then
  mv /tmp/loki /tmp/loki-before-restore
fi
install -d -o loki -g nogroup -m 0755 /tmp/loki
cp -a "$DIR/." /tmp/loki/
chown -R loki:nogroup /tmp/loki
systemctl start loki
```

### Verify recovery

```bash
systemctl is-active loki
curl -fsS --retry 30 --retry-delay 3 --retry-connrefused http://localhost:3100/ready
curl -sS -i http://localhost:3100/ready
curl -fsS http://localhost:3100/loki/api/v1/labels
curl -fsSG http://localhost:3100/loki/api/v1/query_range \
  --data-urlencode 'query={job="syslog"}' \
  --data-urlencode "start=$START" --data-urlencode "end=$END" \
  --data-urlencode 'limit=5' | \
  python3 -c 'import json,sys; d=json.load(sys.stdin); n=sum(len(s["values"]) for s in d["data"]["result"]); assert d["status"]=="success" and n>0, "No historical logs"; print("PASS: historical log entries restored:",n)'
```

Temporary HTTP 503 responses during startup are possible. The final readiness response must be HTTP 200 with `ready`. If readiness continues failing, inspect `journalctl -u loki -n 40 --no-pager` and roll back if necessary. The historical query must return actual log entries; inspect labels and the selected time range if it is empty.

### Return original data after a test, or roll back a failed restore

Keep recovered data active for an actual incident recovery. For a test, preserve recent logs by returning the original data. If recovery fails, use the same procedure, provided the original directory was successfully preserved.

```bash
set -euo pipefail
test -d /tmp/loki-before-restore
test ! -e /tmp/loki-restoration-test
systemctl stop loki
if [ -d /tmp/loki ]; then
  mv /tmp/loki /tmp/loki-restoration-test
fi
mv /tmp/loki-before-restore /tmp/loki
systemctl start loki
systemctl is-active loki
curl -fsS --retry 30 --retry-delay 3 --retry-connrefused http://localhost:3100/ready
curl -fsS http://localhost:3100/loki/api/v1/labels
```

The conditional move also handles an interrupted restore where the replacement data directory was never created. If the original data was missing before an incident, there is no original directory to roll back to; keep the restored data and investigate any recovery error. Once the original service is verified healthy, remove only the temporary test copies (use the same root session, or recover the exact download path from the previous output):

```bash
rm -rf -- /tmp/loki-restoration-test "$DIR"
```

## 4. Restoration test results

Manual restoration tests were completed on December 9 and repeated on December 14, 2026 (UTC), against the three-VM infrastructure. The results below describe those tests, not a subsequent verbatim execution of this revised procedure.

| Service | December 14 verification | Result |
|---|---|---|
| MySQL | Latest remote dump imported into isolated database; 9 records restored; production database remained operational | Passed |
| Prometheus | Historical `count(up)` at 2026-12-12 19:00 UTC changed from empty to 21 series after restoration | Passed |
| Loki | Historical syslog query for 2026-12-12 18:00–19:00 UTC changed from empty to 5 returned entries; readiness eventually HTTP 200 | Passed |

Original Prometheus and Loki data were returned after the tests. The MySQL test database was removed on the primary and replica. Both MySQL services were active, Agama returned HTTP 200 through the VIP, and Prometheus `sum(up)` returned 21 after the tests. Test data directories were cleaned up.

The MySQL production checksum changed during testing, but both servers had matching checksums and row counts afterwards. The test did not intentionally overwrite the production database. Full production database loss recovery was not simulated in this test.

## 5. Important notes

- Never delete live data before confirming a usable backup and preserving the original data where possible.
- Duplicity backup recovery points depend on the available backup chains; use `collection-status` to inspect them.
- Use fresh download directories and check that rollback paths are not already occupied.
- Do not reboot while relying on rollback directories under `/tmp`; system cleanup can remove them.
- During a live Prometheus or Loki restoration, monitoring or log ingestion may be interrupted.
- Automated periodic restoration testing has not been configured or verified.
