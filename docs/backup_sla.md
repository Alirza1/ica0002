# Backup SLA

## Coverage

The infrastructure uses remote backups for three stateful services:

- **MySQL:** Agama application database.
- **Prometheus:** Monitoring metrics and historical time-series data.
- **Loki:** Centralized application and system logs.

MySQL runs on Alirza1-1 (primary) and Alirza1-2 (replica). MySQL backups are created on Alirza1-2.

Prometheus and Loki run on Alirza1-3.

Other services, including Nginx, HAProxy, Keepalived, Bind9, Grafana and Agama containers, are managed through Ansible and can be recreated from infrastructure configuration. Git repository availability is required for this recovery approach.

## Backup Schedule

Backup jobs are configured through Cron using Ansible templates.

| Service | Local preparation | Remote full backup | Remote incremental backup |
|---|---|---|---|
| MySQL | Every 6 hours at minute 00 | Sunday at 00:10 | Every other 6-hour interval |
| Prometheus | Every 12 hours at minute 05 | Sunday at 00:20 | Remaining scheduled uploads |
| Loki | Every 12 hours at minute 15 | Sunday at 00:30 | Remaining scheduled uploads |

MySQL uses `mysqldump` to export the Agama database.

Prometheus uses its administrative snapshot API to create TSDB snapshots.

Loki uses a preparation script that temporarily stops the service, copies its data, and restarts it. The script uses a lock to prevent overlapping preparation runs.

Duplicity transfers backups to `backup.nexora.io` using the `Alirza1` account.

The current Duplicity commands use `--no-encryption`.

## Recovery Point Objectives

The planned recovery point objectives (RPOs) are:

- MySQL: 6 hours.
- Prometheus: 12 hours.
- Loki: 12 hours.

These are objectives based on backup frequency, not guaranteed maximum data-loss periods. Preparation-to-upload delays, failed jobs, and other operational conditions may increase the actual recovery gap.

## Recovery Time Objectives

The planned recovery time objectives (RTOs) are:

- MySQL: 30 minutes.
- Prometheus: 45 minutes.
- Loki: 45 minutes.

These are recovery targets. Compliance with these targets has not been established through timed recovery testing.

## Storage

Remote backup destinations:

- `rsync://Alirza1@backup.nexora.io/mysql`
- `rsync://Alirza1@backup.nexora.io/prometheus`
- `rsync://Alirza1@backup.nexora.io/loki`

Backup metadata and recent successful backup activity are monitored through Prometheus and the Grafana Backups dashboard.

Backup transfers currently do not use Duplicity encryption. Confidentiality depends on the security of the transfer path and remote storage configuration, which must be reviewed separately.

## Retention

No automatic Duplicity retention cleanup was identified in the current backup Cron templates.

Older backup chains may therefore remain on the backup server until removed by an administrator or a separately configured server-side retention mechanism.

A seven-day retention policy is a proposed improvement, not a verified implemented feature.

Local Loki backup preparation also preserves previous backup directories. These require a controlled cleanup policy to prevent excessive disk usage.

## Backup Verification

Manual backup and restoration testing has been completed for:

- MySQL: restoring a SQL dump and verifying database contents.
- Prometheus: restoring a TSDB snapshot, starting the service and querying historical metrics.
- Loki: restoring backup files, starting the service and retrieving historical log entries.

These tests demonstrate that the tested recovery points were usable.

Automated daily restoration and integrity verification are not currently configured or verified.

## Known Limitations

- Backup preparation and remote uploading are separate Cron jobs, without a verified end-to-end dependency or shared locking mechanism.
- Automatic retention cleanup is not configured in the inspected templates.
- Automated periodic restoration testing is not configured.
- Loki backup preparation briefly interrupts log ingestion.
- Backups are uploaded without Duplicity encryption.
- Recovery objectives have not been verified through timed tests.

## Restore Procedure

See [backup_restore.md](./backup_restore.md) for the service-specific recovery instructions and verification procedures.
