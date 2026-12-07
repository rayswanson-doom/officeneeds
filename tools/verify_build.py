from __future__ import annotations

import subprocess
import sys
from pathlib import Path

from openpyxl import load_workbook

ROOT = Path(__file__).resolve().parent.parent
EXE = ROOT / "dist" / "OfficeNeeds.exe"
SCRATCH = ROOT / "build_verify_output"
MAX_SIZE_MB = 300


def run(args: list[str]) -> subprocess.CompletedProcess:
    return subprocess.run([str(EXE), *args], capture_output=True, text=True,
                          timeout=300, stdin=subprocess.DEVNULL)


def check(label: str, ok: bool, detail: str = "") -> bool:
    print(f"[{'PASS' if ok else 'FAIL'}] {label}" + (f" - {detail}" if detail else ""))
    return ok


def tail(proc: subprocess.CompletedProcess) -> str:
    return (proc.stderr or proc.stdout).strip()[-300:]


def main() -> int:
    results: list[bool] = []
    results.append(check("executable exists", EXE.exists(), str(EXE)))
    if not EXE.exists():
        print("\n0/1 checks passed (build the .exe first)")
        return 1

    size_mb = EXE.stat().st_size / (1024 * 1024)
    results.append(check(f"size under {MAX_SIZE_MB} MB", size_mb < MAX_SIZE_MB, f"{size_mb:.1f} MB"))

    helped = run(["--help"])
    results.append(check("--help lists workflow subcommands",
                         helped.returncode == 0 and "run-dashboard" in helped.stdout, tail(helped)))

    selfcheck = run(["selfcheck"])
    results.append(check("bundle self-check (resources packed)",
                         selfcheck.returncode == 0 and "Bundle self-check passed" in selfcheck.stdout,
                         tail(selfcheck)))

    SCRATCH.mkdir(exist_ok=True)

    wa_out = SCRATCH / "smoke_excel.xlsx"
    wa = run(["template", "executive_table", "--source-type", "excel",
              "--path", "sample_data/sales.xlsx", "--out", str(wa_out)])
    wa_ok = wa.returncode == 0 and wa_out.exists()
    if wa_ok:
        wa_ok = "Executive_Table" in load_workbook(wa_out).sheetnames
    results.append(check("Workflow A: template -> .xlsx", wa_ok, tail(wa)))

    wb_dir = SCRATCH / "dashboard"
    wb = run(["run-dashboard", "--demo", "--out-dir", str(wb_dir)])
    html = wb_dir / "dashboard.html"
    wb_ok = wb.returncode == 0 and html.exists()
    if wb_ok:
        text = html.read_text(encoding="utf-8")
        wb_ok = 'id="documentation"' in text and "All DAX Formulas" in text
    results.append(check("Workflow B: dashboard + mandated docs", wb_ok, tail(wb)))

    wc_out = SCRATCH / "demo_deck.pptx"
    wc = run(["run-pptx", "--demo", "--out", str(wc_out)])
    results.append(check("Workflow C: .pptx deck", wc.returncode == 0 and wc_out.exists(), tail(wc)))

    print("\nManual step: disconnect from the network and repeat the commands above.")
    passed = sum(results)
    print(f"\n{passed}/{len(results)} checks passed")
    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    sys.exit(main())