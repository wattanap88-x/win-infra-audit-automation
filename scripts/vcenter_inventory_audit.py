import argparse
import json
import os
import ssl
from datetime import datetime, timezone

from pyVim.connect import Disconnect, SmartConnect
from pyVmomi import vim


def build_sample_audit() -> dict:
    """Return a sample VMware inventory audit payload for offline testing."""
    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "mode": "sample-dry-run",
        "summary": {
            "total_vms": 3,
            "powered_on": 2,
            "powered_off": 1,
        },
        "vms": [
            {"name": "WIN-DC01", "power_state": "poweredOn", "guest_os": "Windows Server 2022", "num_cpu": 4, "memory_gb": 16},
            {"name": "WIN-APP01", "power_state": "poweredOn", "guest_os": "Windows Server 2022", "num_cpu": 4, "memory_gb": 8},
            {"name": "WIN-TEST02", "power_state": "poweredOff", "guest_os": "Windows Server 2019", "num_cpu": 2, "memory_gb": 4},
        ],
    }


def collect_vcenter_vms(host: str, user: str, password: str, port: int = 443, insecure: bool = False) -> dict:
    """Connect to VMware vCenter via pyvmomi and collect virtual machine inventory."""
    context = None
    if insecure and hasattr(ssl, "_create_unverified_context"):
        context = ssl._create_unverified_context()

    si = SmartConnect(host=host, user=user, pwd=password, port=port, sslContext=context)
    try:
        content = si.RetrieveContent()
        container = content.viewManager.CreateContainerView(content.rootFolder, [vim.VirtualMachine], True)
        vms = []
        powered_on = 0
        powered_off = 0

        for vm in container.view:
            summary = vm.summary
            config = summary.config
            runtime = summary.runtime
            power_state = str(runtime.powerState) if runtime and runtime.powerState else "unknown"

            if power_state == "poweredOn":
                powered_on += 1
            elif power_state == "poweredOff":
                powered_off += 1

            vms.append(
                {
                    "name": config.name if config else vm.name,
                    "power_state": power_state,
                    "guest_os": config.guestFullName if config and config.guestFullName else "N/A",
                    "num_cpu": config.numCpu if config else 0,
                    "memory_gb": round((config.memorySizeMB or 0) / 1024, 2) if config else 0,
                }
            )

        container.Destroy()
        return {
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "mode": "live-vcenter",
            "vcenter_host": host,
            "summary": {
                "total_vms": len(vms),
                "powered_on": powered_on,
                "powered_off": powered_off,
            },
            "vms": vms,
        }
    finally:
        Disconnect(si)


def main() -> None:
    parser = argparse.ArgumentParser(description="VMware vCenter VM Inventory Audit Script")
    parser.add_argument("--dry-run", action="store_true", help="Run with sample data without connecting to vCenter")
    parser.add_argument("--host", default=os.getenv("VCENTER_HOST"), help="vCenter hostname or IP (or VCENTER_HOST env)")
    parser.add_argument("--user", default=os.getenv("VCENTER_USER"), help="vCenter username (or VCENTER_USER env)")
    parser.add_argument("--password", default=os.getenv("VCENTER_PASSWORD"), help="vCenter password (or VCENTER_PASSWORD env)")
    parser.add_argument("--port", type=int, default=443, help="vCenter HTTPS port (default: 443)")
    parser.add_argument("--insecure", action="store_true", help="Disable SSL certificate verification for lab/self-signed certs")
    args = parser.parse_args()

    if args.dry_run:
        report = build_sample_audit()
        print(json.dumps(report, indent=2))
        return

    if not args.host or not args.user or not args.password:
        raise SystemExit(
            "Missing vCenter credentials. Pass --host, --user, --password (or set VCENTER_HOST, VCENTER_USER, VCENTER_PASSWORD), or use --dry-run."
        )

    report = collect_vcenter_vms(
        host=args.host,
        user=args.user,
        password=args.password,
        port=args.port,
        insecure=args.insecure,
    )
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
