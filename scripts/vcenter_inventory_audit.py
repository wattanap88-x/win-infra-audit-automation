#!/usr/bin/env python3
"""VMware vCenter VM Inventory & Snapshot Hygiene Audit Script."""

import argparse
import datetime as dt
import json
import os
import ssl
from typing import Any, Dict, List

from pyVim import connect
from pyVmomi import vim


def get_sample_report(snapshot_max_days: int) -> Dict[str, Any]:
    """Return realistic sample data for dry-run demonstrations."""
    return {
        "mode": "dry-run",
        "generated_at_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "snapshot_threshold_days": snapshot_max_days,
        "summary": {
            "total_vms": 3,
            "powered_on": 2,
            "powered_off": 1,
            "stale_snapshots_found": 1,
        },
        "vms": [
            {
                "name": "WIN-DC01-PROD",
                "power_state": "poweredOn",
                "guest_os": "Microsoft Windows Server 2022 (64-bit)",
                "vcpu": 4,
                "memory_gb": 16,
                "ip_address": "10.10.10.11",
                "vmware_tools": "toolsOk",
                "snapshots": [],
            },
            {
                "name": "WIN-APP01-PROD",
                "power_state": "poweredOn",
                "guest_os": "Microsoft Windows Server 2022 (64-bit)",
                "vcpu": 8,
                "memory_gb": 32,
                "ip_address": "10.10.10.21",
                "vmware_tools": "toolsOld",
                "snapshots": [
                    {
                        "name": "Pre-Patch-2026-11",
                        "age_days": 19,
                        "stale": True,
                    }
                ],
            },
            {
                "name": "WIN-UAT02-LAB",
                "power_state": "poweredOff",
                "guest_os": "Microsoft Windows Server 2019 (64-bit)",
                "vcpu": 2,
                "memory_gb": 8,
                "ip_address": None,
                "vmware_tools": "toolsNotRunning",
                "snapshots": [],
            },
        ],
    }


def collect_snapshots(
    snapshot_list: List[vim.vm.SnapshotTree],
    now_utc: dt.datetime,
    max_days: int,
) -> List[Dict[str, Any]]:
    """Recursively flatten VM snapshot tree and flag stale snapshots."""
    results: List[Dict[str, Any]] = []
    for snap in snapshot_list:
        created = snap.createTime
        if created.tzinfo is None:
            created = created.replace(tzinfo=dt.timezone.utc)
        age_days = (now_utc - created).days
        results.append(
            {
                "name": snap.name,
                "created_utc": created.isoformat(),
                "age_days": age_days,
                "stale": age_days > max_days,
            }
        )
        if snap.childSnapshotList:
            results.extend(collect_snapshots(snap.childSnapshotList, now_utc, max_days))
    return results


def audit_live_vcenter(snapshot_max_days: int) -> Dict[str, Any]:
    """Connect to live vCenter using environment variables and audit all VMs."""
    host = os.getenv("VCENTER_HOST")
    user = os.getenv("VCENTER_USER")
    password = os.getenv("VCENTER_PASSWORD")
    if not all([host, user, password]):
        raise RuntimeError(
            "Missing required environment variables: VCENTER_HOST, VCENTER_USER, VCENTER_PASSWORD"
        )

    context = ssl._create_unverified_context()
    si = connect.SmartConnect(host=host, user=user, pwd=password, sslContext=context)
    try:
        content = si.RetrieveContent()
        view = content.viewManager.CreateContainerView(
            content.rootFolder, [vim.VirtualMachine], True
        )
        now_utc = dt.datetime.now(dt.timezone.utc)
        vms_data: List[Dict[str, Any]] = []
        stale_count = 0

        for vm in view.view:
            summary = vm.summary
            snaps: List[Dict[str, Any]] = []
            if vm.snapshot and vm.snapshot.rootSnapshotList:
                snaps = collect_snapshots(
                    vm.snapshot.rootSnapshotList, now_utc, snapshot_max_days
                )
                stale_count += sum(1 for s in snaps if s["stale"])

            vms_data.append(
                {
                    "name": vm.name,
                    "power_state": str(summary.runtime.powerState),
                    "guest_os": summary.config.guestFullName,
                    "vcpu": summary.config.numCpu,
                    "memory_gb": round(summary.config.memorySizeMB / 1024, 1),
                    "ip_address": summary.guest.ipAddress,
                    "vmware_tools": str(summary.guest.toolsStatus),
                    "snapshots": snaps,
                }
            )

        view.Destroy()
        powered_on = sum(1 for v in vms_data if v["power_state"] == "poweredOn")
        return {
            "mode": "live",
            "vcenter_host": host,
            "generated_at_utc": now_utc.isoformat(),
            "snapshot_threshold_days": snapshot_max_days,
            "summary": {
                "total_vms": len(vms_data),
                "powered_on": powered_on,
                "powered_off": len(vms_data) - powered_on,
                "stale_snapshots_found": stale_count,
            },
            "vms": vms_data,
        }
    finally:
        connect.Disconnect(si)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="VMware vCenter VM Inventory & Snapshot Audit"
    )
    parser.add_argument(
        "--dry-run", action="store_true", help="Output realistic sample audit JSON"
    )
    parser.add_argument(
        "--snapshot-max-days",
        type=int,
        default=7,
        help="Flag snapshots older than N days (default: 7)",
    )
    parser.add_argument(
        "--output",
        type=str,
        default="",
        help="Optional output file path (e.g., reports/vcenter_audit.json)",
    )
    args = parser.parse_args()

    report = (
        get_sample_report(args.snapshot_max_days)
        if args.dry_run
        else audit_live_vcenter(args.snapshot_max_days)
    )
    rendered = json.dumps(report, indent=2)

    if args.output:
        os.makedirs(os.path.dirname(args.output) or ".", exist_ok=True)
        with open(args.output, "w", encoding="utf-8") as fh:
            fh.write(rendered + "\n")
        print(f"Audit report saved to {args.output}")
    else:
        print(rendered)


if __name__ == "__main__":
    main()
