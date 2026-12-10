import argparse
import json
from datetime import datetime, timezone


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


def main() -> None:
    parser = argparse.ArgumentParser(description="VMware vCenter VM Inventory Audit Script")
    parser.add_argument("--dry-run", action="store_true", help="Run with sample data without connecting to vCenter")
    args = parser.parse_args()

    if args.dry_run:
        report = build_sample_audit()
        print(json.dumps(report, indent=2))
    else:
        print("Live vCenter connection requires --host, --user, and --password arguments. Use --dry-run to test locally.")


if __name__ == "__main__":
    main()
