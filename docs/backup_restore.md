# Backup and Restore Procedure

This document describes how to recover MySQL, Prometheus, and Loki using backups stored on `backup.nexora.io`.

## Infrastructure

| VM | Services |
|---|---|
| Alirza1-1 | MySQL primary, Agama, HAProxy, Keepalived |
| Alirza1-2 | MySQL replica, Agama, HAProxy, Keepalived |
| Alirza1-3 | Prometheus, Loki, Grafana |

All infrastructure is managed using Ansible.

The backup account is `backup`. Remote backups use the `Alirza1` account.

## 1. MySQL Restoration

### Backup source

MySQL backups are prepared on Alirza1-2 using `mysqldump` and uploaded using Duplicity.

Remote destination:

`rsync://Alirza1@backup.nexora.io/mysql`

### Download the backup

Run on Alirza1-2:

```bash
sudo install -d -o backup -g backup -m 0700 /home/backup/restore/mysql-test

sudo -u backup duplicity --no-encryption --no-restore-ownership restore \
  rsync://Alirza1@backup.nexora.io/mysql \
  /home/backup/restore/mysql-test
```

The restored directory should contain `agama.sql`.

Verify:

```bash
sudo ls -lh /home/backup/restore/mysql-test/agama.sql
```

### Test database restoration

For a non-destructive test, import the backup into a separate database:

```bash
sudo mysql -e "CREATE DATABASE agama_restore_test"
sudo mysql agama_restore_test < /home/backup/restore/mysql-test/agama.sql
```

Inspect the restored data:

```bash
sudo mysql -e "SHOW TABLES FROM agama_restore_test"
sudo mysql -e "SELECT COUNT(*) FROM agama_restore_test.item"
```

The table names and contents should match the database backup.

After verification, the temporary test database can be removed:

```bash
sudo mysql -e "DROP DATABASE agama_restore_test"
```

### Production recovery

To recover the production database, restore the verified SQL dump on the intended primary database server, Alirza1-1.

Before importing, stop application writes and preserve the current database state.

Do not import directly into the live database during a routine restoration test.

After recovery, verify the application and confirm MySQL replication status on Alirza1-2.

## 2. Prometheus Restoration

### Backup source

Prometheus runs on Alirza1-3.

A scheduled API request creates Prometheus TSDB snapshots.

The snapshot directory is:

`/var/lib/prometheus/metrics2/snapshots/`

Remote destination:

`rsync://Alirza1@backup.nexora.io/prometheus`

### Download the backup

Run on Alirza1-3:

```bash
sudo install -d -o backup -g backup -m 0700 /home/backup/restore/prometheus-test

sudo -u backup duplicity --no-encryption --no-restore-ownership restore \
  rsync://Alirza1@backup.nexora.io/prometheus \
  /home/backup/restore/prometheus-test
```

Verify the restored snapshot:

```bash
sudo ls -lah /home/backup/restore/prometheus-test/
```

Identify the timestamped snapshot directory.

### Restore the service

Stop Prometheus:

```bash
sudo systemctl stop prometheus
```

Preserve the existing TSDB directory:

```bash
sudo mv /var/lib/prometheus/metrics2 \
  /var/lib/prometheus/metrics2-before-restore
```

Create a new data directory:

```bash
sudo install -d -o prometheus -g prometheus \
  /var/lib/prometheus/metrics2
```

Copy the restored snapshot contents:

```bash
sudo cp -a /home/backup/restore/prometheus-test/<snapshot-id>/. \
  /var/lib/prometheus/metrics2/
```

Replace `<snapshot-id>` with the actual restored snapshot directory name.

Restore ownership:

```bash
sudo chown -R prometheus:prometheus /var/lib/prometheus/metrics2
```

Start Prometheus:

```bash
sudo systemctl start prometheus
```

### Verify recovery

Check the service:

```bash
sudo systemctl is-active prometheus
```

Check readiness:

```bash
curl -fsS http://localhost:9090/prometheus/-/ready
```

Verify historical metrics using the Prometheus API or Grafana.

A successful service start alone does not prove that historical metrics were restored.

### Rollback

If restoration fails:

```bash
sudo systemctl stop prometheus

sudo mv /var/lib/prometheus/metrics2 \
  /var/lib/prometheus/metrics2-failed-restore

sudo mv /var/lib/prometheus/metrics2-before-restore \
  /var/lib/prometheus/metrics2

sudo systemctl start prometheus
```

Confirm that the service returns to a healthy state.

## 3. Loki Restoration

### Backup source

Loki runs on Alirza1-3.

The backup preparation script is:

`/usr/local/sbin/prepare-loki-backup`

The script temporarily stops Loki, copies its data, and restarts the service.

The local backup contains:

- `chunks`
- `rules`
- `tsdb-shipper-active`
- `wal`

Remote destination:

`rsync://Alirza1@backup.nexora.io/loki`

### Download the backup

Run on Alirza1-3:

```bash
sudo install -d -o backup -g backup -m 0700 /home/backup/restore/loki-test

sudo -u backup duplicity --no-encryption --no-restore-ownership restore \
  rsync://Alirza1@backup.nexora.io/loki \
  /home/backup/restore/loki-test
```

Verify:

```bash
sudo ls -lah /home/backup/restore/loki-test/
```

Compare the restored files with the local backup, if that backup is still available:

```bash
sudo diff -qr /home/backup/loki /home/backup/restore/loki-test
```

### Restore the service

Stop Loki:

```bash
sudo systemctl stop loki
```

Preserve the current data:

```bash
sudo mv /tmp/loki /tmp/loki-before-restore
```

Create a new directory:

```bash
sudo install -d -o loki -g nogroup -m 0755 /tmp/loki
```

Copy the restored backup:

```bash
sudo cp -a /home/backup/restore/loki-test/. /tmp/loki/
sudo chown -R loki:nogroup /tmp/loki
```

Start Loki:

```bash
sudo systemctl start loki
```

### Verify recovery

Check service status:

```bash
sudo systemctl is-active loki
```

Check readiness:

```bash
curl -i http://localhost:3100/ready
```

Loki may initially return HTTP 503 while its ingester initializes.

The expected final response is HTTP 200 with `ready`.

Check available log labels:

```bash
curl -fsS http://localhost:3100/loki/api/v1/labels
```

Query historical logs using the Loki API or Grafana.

For a meaningful restoration test, query logs with timestamps preceding the backup.

### Rollback

If restoration fails:

```bash
sudo systemctl stop loki

sudo mv /tmp/loki /tmp/loki-failed-restore

sudo mv /tmp/loki-before-restore /tmp/loki

sudo systemctl start loki
```

Verify readiness again.

## 4. Restoration Test Results

Manual restoration tests were completed on December 9, 2026.

| Service | Verification | Result |
|---|---|---|
| MySQL | SQL import and table verification | Passed |
| Prometheus | TSDB restoration and historical metrics | Passed |
| Loki | Service restoration and historical log query | Passed |

All three services were returned to their original working state after testing.

## 5. Important Notes

- Do not delete existing production data before confirming that a backup is usable.
- Use separate restore directories for testing.
- Preserve rollback directories until recovery is verified.
- Duplicity uses `--no-encryption` in the current implementation.
- Restoration commands should run on the appropriate VM.
- Local paths under `/tmp` may be removed by system cleanup or reboot.
- Use Ansible to restore service configurations where possible.
- Automated periodic restoration testing has not been configured or verified.
