# Automated Windows Infrastructure & Security Audit

Enterprise-ready infrastructure automation lab combining **Ansible**, **Python (`pywinrm`, `pyvmomi`)**, **Ansible Vault**, and **Git** for Windows Server CIS/security baseline auditing, VMware vCenter inventory & snapshot hygiene tracking, and automated JSON reporting.

## Architecture & Project Structure

- `inventory/hosts.ini` – Target Windows Server inventory template
- `group_vars/windows_servers/vars.yml` – WinRM HTTPS connection settings referencing vaulted credentials
- `group_vars/windows_servers/vault.yml.example` – Template for encrypted WinRM service account credentials (`ansible-vault`)
- `playbooks/audit_win_baseline.yml` – PowerShell-backed Windows Server baseline & security audit (OS build, Firewall profiles, Defender status, SMBv1 check, Local Administrators audit, critical services) with per-host JSON report export
- `scripts/vcenter_inventory_audit.py` – VMware vCenter VM inventory, VMware Tools status, and stale snapshot (>7 days) detector supporting `--dry-run` and live vCenter API modes

## Setup & Prerequisites

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install ansible pywinrm pyvmomi
ansible-galaxy collection install ansible.windows

## Controlled Hardening & Remediation (`playbooks/remediate_win_hardening.yml`)

- **Check-only mode (default `enable_remediation=false`):** Collects SMBv1 status, Windows Firewall profile states, and critical service status into `reports/<host>_hardening_remediation.json` without changing target configuration.
- **Remediation mode (`-e "enable_remediation=true"`):** Disables SMBv1 when enabled, enables Domain/Private/Public firewall profiles if disabled, and ensures critical services (`WinRM`, `W32Time`, `EventLog`, `LanmanServer`) are running and set to `auto`.

## Operational Health Audit (`playbooks/audit_win_ops_health.yml`)

- **Read-only operational check:** Collects the latest 5 installed Windows HotFixes, `W32Time` synchronization status/NTP source, and logical drive free space (`disk_free_warn_percent: 20` threshold) into `reports/<host>_ops_health.json`.
