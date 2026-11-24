# Backup Restore Procedure

## MySQL

### Prerequisites

Deploy and configure the infrastructure with Ansible:

```bash
ansible-playbook infra.yaml
```

Verify that MySQL is running on the database server:

```bash
sudo systemctl status mysql
```

### Download the backup

Remove the previous restore directory if it exists:

```bash
sudo rm -rf /home/backup/restore
```

Download the latest MySQL backup from the backup server as user `backup`:

```bash
sudo -u backup duplicity --no-encryption restore \
  rsync://Alirza1@backup.nexora.io/mysql \
  /home/backup/restore
```

Verify that the SQL dump is present:

```bash
sudo -u backup ls -lah /home/backup/restore
```

The directory should contain:

```text
agama.sql
```

### Restore the database

Restore the Agama database as root:

```bash
sudo sh -c 'mysql agama < /home/backup/restore/agama.sql'
```

The restore must be performed as root because the MySQL `backup` user only has read permissions.

### Verify the restore

Verify that the Agama application is accessible and that previously stored data is present.

The database can also be checked directly:

```bash
sudo mysql agama
```

Then inspect the tables:

```sql
SHOW TABLES;
```

If the expected Agama tables and data are present, the restore was successful.


## Prometheus

### Prerequisites

Deploy and configure the infrastructure with Ansible:

```bash
ansible-playbook infra.yaml
```

Verify that Prometheus is running:

```bash
sudo systemctl status prometheus
```

### Download the backup

Remove the previous restore directory if it exists:

```bash
sudo rm -rf /home/backup/restore
```

Restore the latest Prometheus backup from the backup server as user `backup`:

```bash
sudo -u backup duplicity --no-encryption --no-restore-ownership restore \
  rsync://Alirza1@backup.nexora.io/prometheus \
  /home/backup/restore
```

The `--no-restore-ownership` option is required because user `backup` cannot restore the original `prometheus:prometheus` ownership.

Verify that a Prometheus snapshot directory was restored:

```bash
sudo find /home/backup/restore -maxdepth 2
```

### Restore Prometheus data

Stop Prometheus:

```bash
sudo systemctl stop prometheus
```

Remove the existing Prometheus data while keeping the `metrics2` directory itself:

```bash
sudo find /var/lib/prometheus/metrics2 \
  -mindepth 1 -maxdepth 1 \
  -exec rm -rf {} +
```

Copy the restored snapshot contents into the Prometheus data directory:

```bash
sudo cp -a /home/backup/restore/<snapshot-directory>/. \
  /var/lib/prometheus/metrics2/
```

Replace `<snapshot-directory>` with the actual restored snapshot directory name.

Restore ownership:

```bash
sudo chown -R prometheus:prometheus /var/lib/prometheus/metrics2
```

Start Prometheus:

```bash
sudo systemctl start prometheus
```

### Verify the restore

Check that Prometheus is running:

```bash
sudo systemctl status prometheus
```

Open Grafana and increase the dashboard time range to at least 2 days.

Verify that historical Prometheus metrics from the backup are visible. If the older metrics are present, the restore was successful.


## Loki

### Prerequisites

Deploy and configure the infrastructure with Ansible:

```bash
ansible-playbook infra.yaml
```

Verify that Loki is running:

```bash
sudo systemctl status loki
```

### Download the backup

Remove the previous restore directory:

```bash
sudo rm -rf /home/backup/restore
```

Restore the latest Loki backup from the backup server:

```bash
sudo -u backup duplicity --no-encryption --no-restore-ownership restore \
  rsync://Alirza1@backup.nexora.io/loki \
  /home/backup/restore
```

Verify that the restored directory contains:

```text
tsdb-shipper-active
wal
```

### Restore Loki data

Stop Loki:

```bash
sudo systemctl stop loki
```

Remove existing Loki operational data while keeping `/tmp/loki` itself:

```bash
sudo find /tmp/loki -mindepth 1 -maxdepth 1 -exec rm -rf {} +
```

Copy the restored backup into Loki's data directory:

```bash
sudo cp -a /home/backup/restore/. /tmp/loki/
```

Restore the required ownership:

```bash
sudo chown -R loki:nogroup /tmp/loki
```

Start Loki again:

```bash
sudo systemctl start loki
```

### Verify the restore

Check that Loki is running:

```bash
sudo systemctl status loki
```

Check readiness:

```bash
curl http://127.0.0.1:3100/ready
```

Loki may need a short initialization period before returning:

```text
ready
```

Open Grafana and increase the time range to at least 2 days.

Verify that log entries from before the restore are visible. If the historical logs are present, the restore was successful.
