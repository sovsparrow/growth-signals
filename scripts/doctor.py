"""Check that the platform is ready: ClickHouse up, data downloaded and intact, dbt connects,
Dagster definitions load. Prints one line per check and a hint when something is off."""

import hashlib
import json
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "src"))

OK, FAIL = "ok  ", "FAIL"
failures = 0


def report(passed: bool, what: str, hint: str = "") -> None:
    global failures
    print(f"[{OK if passed else FAIL}] {what}")
    if not passed:
        failures += 1
        if hint:
            print(f"       -> {hint}")


def check_clickhouse() -> None:
    try:
        from growth_signals.lib.clickhouse import get_client

        version = get_client().query("SELECT version()").result_rows[0][0]
        report(True, f"ClickHouse {version} reachable")
    except Exception as e:  # noqa: BLE001
        report(False, f"ClickHouse not reachable ({type(e).__name__})", "run: make up")


def check_data() -> None:
    manifest_path = REPO_ROOT / "data" / "landing" / "MANIFEST.json"
    if not manifest_path.exists():
        report(False, "no data/landing/MANIFEST.json", "run: make data")
        return
    manifest = json.loads(manifest_path.read_text())
    for brand in ("giftware", "grocery", "marketplace"):
        files = manifest.get(brand, {}).get("files", {})
        if not files:
            report(False, f"{brand}: not downloaded", f"run: make data {brand}")
            continue
        bad = []
        for name, meta in files.items():
            path = REPO_ROOT / "data" / "landing" / brand / name
            if not path.exists():
                bad.append(f"{name} missing")
                continue
            h = hashlib.sha256(path.read_bytes()).hexdigest()
            if h != meta["sha256"]:
                bad.append(f"{name} changed since download")
        report(not bad, f"{brand}: {len(files)} files match the manifest" if not bad else
               f"{brand}: {', '.join(bad)}", "run: uv run python scripts/download_data.py --force")


def check_dbt() -> None:
    cmd = ["dbt", "debug", "--project-dir", "transform", "--profiles-dir", "transform"]
    r = subprocess.run(cmd, check=False, cwd=REPO_ROOT, capture_output=True, text=True)
    report(r.returncode == 0, "dbt connects to ClickHouse",
           "run: uv run dbt debug --project-dir transform --profiles-dir transform")


def check_dagster() -> None:
    r = subprocess.run(["dg", "check", "defs"], check=False, cwd=REPO_ROOT, capture_output=True, text=True)
    report(r.returncode == 0, "Dagster definitions load",
           (r.stderr or r.stdout).strip().splitlines()[-1] if r.returncode else "")


if __name__ == "__main__":
    check_clickhouse()
    check_data()
    check_dbt()
    check_dagster()
    print("all good" if failures == 0 else f"{failures} check(s) failed")
    sys.exit(1 if failures else 0)
