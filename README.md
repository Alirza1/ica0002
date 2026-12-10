# ICA0002 — IT Infrastructure Services Final Lab

An Ansible-managed, three-node infrastructure deployed on Ubuntu virtual machines.

The project includes application hosting, database replication, DNS, high availability, monitoring, centralized logging, and scheduled off-site backups.

## Architecture

| Node | Services |
| --- | --- |
| Alirza1-1 | MySQL primary, Agama, Docker, Nginx, HAProxy, Keepalived, secondary DNS |
| Alirza1-2 | MySQL replica, Agama, Docker, Nginx, HAProxy, Keepalived, secondary DNS, MySQL backups |
| Alirza1-3 | Primary DNS, Prometheus, Loki, Grafana, Nginx, monitoring backups |

All nodes also run Node Exporter and Grafana Alloy.

### High availability

- Agama runs in two Docker containers on each application node.
- HAProxy distributes requests between application instances.
- Keepalived manages a virtual IP (VIP) between the two application nodes.
- MySQL uses primary-replica replication.
- DNS is deployed across three nodes.

The VIP is derived from the VM environment and should not be assumed to have a fixed address.

## Repository structure

- `infra.yaml` — main infrastructure deployment playbook.
- `inventory.sh` — dynamic inventory.
- `ansible.cfg` — Ansible configuration.
- `group_vars/` and `host_vars/` — configuration variables.
- `roles/` — service installation and configuration.
- `mysql-replication-bootstrap.yaml` — MySQL replication initialization.
- `docs/` — service objectives and backup documentation.

## Deployment

Requirements:

- Three accessible Ubuntu VMs.
- Ansible on the control machine.
- Required Ansible collections and roles.
- SSH access to the target VMs.
- Ansible Vault password for encrypted variables.
- Access to the course infrastructure and inventory endpoint.

From the project directory:

```bash
ansible all -m ping
ansible-playbook infra.yaml
```

The main playbook configures the infrastructure, including MySQL replication initialization.

After a successful deployment, run the playbook again to check idempotency:

```bash
ansible-playbook infra.yaml
```

A stable deployment should report `changed=0` and `failed=0` on all nodes.

Do not run `mysql-replication-restore.yaml` as part of normal fresh deployment. Replication initialization is handled by the main playbook.

## Verification

### MySQL replication

On the replica:

```bash
sudo mysql -e "SHOW REPLICA STATUS\G"
```

Verify that both replication threads are running and replication lag is acceptable.

### Application availability

Test the application through HAProxy:

```bash
curl -I http://localhost:88/
```

The virtual IP can also be used to verify application accessibility from both web nodes.

### Monitoring and logging

- Prometheus collects metrics from infrastructure services.
- Node Exporter provides host metrics.
- Grafana provides monitoring dashboards.
- Alloy forwards logs to Loki.

Grafana health:

```bash
curl http://localhost:3001/api/health
```

Loki readiness:

```bash
curl http://localhost:3100/ready
```

These commands should be executed on the relevant monitoring node.

## Backups and recovery

Scheduled backups cover:

- MySQL database dumps from the replica.
- Prometheus TSDB snapshots.
- Loki data prepared using a consistent backup procedure.

Duplicity transfers backup data to the remote backup server.

Backup configuration, schedules, limitations, and recovery procedures are documented separately:

- [Backup SLA](docs/backup_sla.md)
- [Backup and restore procedures](docs/backup_restore.md)
- [Service level objectives](docs/slo.md)

## Validation

The infrastructure was tested using:

- Fresh deployment on three reset VMs.
- Repeat deployment with zero Ansible changes.
- MySQL replication health checks.
- Application requests through HAProxy and Keepalived VIP.
- Application and service recovery tests.
- Monitoring and logging health checks.
- Backup preparation, remote uploads, and restoration tests.

The full deployment and idempotency checks completed with zero failed or unreachable hosts.

## Security notes

Sensitive configuration variables are stored using Ansible Vault.

The project uses SSH keys for remote backup access.

The backup configuration uses Duplicity with `--no-encryption`; backup data is therefore not encrypted by Duplicity. See `docs/backup_sla.md` for documented limitations.
