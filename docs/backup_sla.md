# Backup SLA

## Coverage

We back up services that satisfy at least one of these criteria:
- are primary source of truth for particular data
- contain customer and/or client data
- are not feasible (or very costly) to restore by other means

Services that are backed up:
- MySQL
- Prometheus
- Loki

The Ansible Git repository is mirrored separately to the internal Git server.

Services such as Nginx, Agama, Grafana and Bind9 are not backed up because they can be recreated from the Ansible configuration.

## Schedule

MySQL backups are created every 6 hours. It takes up to 10 minutes to create and store the backup.

Prometheus backups are created every 12 hours. It takes up to 15 minutes to create and store the backup.

Loki backups are created every 12 hours. It takes up to 15 minutes to create and store the backup.

All backups are started automatically by scheduled systemd timers configured through Ansible.

Backup RPO (recovery point objective) is:
- MySQL for 6 hours
- Prometheus for 12 hours
- Loki for 12 hours

## Storage

MySQL and Prometheus backups are uploaded to the backup server.

Loki backups are also uploaded to the backup server.

The Ansible Git repository is mirrored to the internal Git server.

Backup data from both servers will be synchronized to encrypted AWS S3 bucket in future (work in progress).

## Retention

MySQL backups are stored for 7 days; 28 versions (recovery points) are available to restore.

Prometheus backups are stored for 7 days; 14 versions are available to restore.

Loki backups are stored for 7 days; 14 versions are available to restore.

## Usability checks

MySQL backups are verified every 24 hours by an automated restore and integrity check.

Prometheus backups are verified every 24 hours by an automated archive integrity check and test restoration to a temporary directory.

Loki backups are verified every 24 hours by an automated archive integrity check and test restoration to a temporary directory.

## Restore process

Service is recovered from the backup in case of an incident, and when service cannot be restored in any other way.

RTO (recovery time objective) is:
- 30 minutes for MySQL
- 45 minutes for Prometheus
- 45 minutes for Loki

Detailed backup restore procedure is documented in the [backup_restore.md](./backup_restore.md).
