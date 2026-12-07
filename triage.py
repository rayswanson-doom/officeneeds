from __future__ import annotations

from datetime import datetime
from pathlib import Path
import subprocess
import sys

STEPS = [
    ("01_generate_samples", [sys.executable, "-m", "app.main", "generate-samples"]),
    ("02_pytest", [sys.executable, "-m", "pytest", "-q"]),
    ("03_workflow_a_excel", [sys.executable, "-m", "app.main", "run-excel", "--demo"]),
    ("04_workflow_b_dashboard", [sys.executable, "-m", "app.main", "run-dashboard", "--demo"]),
    ("05_workflow_c_pptx", [sys.executable, "-m", "app.main", "run-pptx", "--demo"]),
    ("06_pyinstaller_exe", [sys.executable, "build_exe.py"]),
    ("07_verify_build", [sys.executable, "tools/verify_build.py"]),
]


def run_step(name: str, cmd: list[str], cwd: Path, logs_dir: Path) -> tuple[bool, Path]:
    log_path = logs_dir / f"{name}.log"
    proc = subprocess.run(cmd, cwd=str(cwd), capture_output=True, text=True)
    combined = (
        f"STEP: {name}\n"
        f"COMMAND: {' '.join(cmd)}\n"
        f"EXIT_CODE: {proc.returncode}\n"
        f"--- STDOUT ---\n{proc.stdout}\n"
        f"--- STDERR ---\n{proc.stderr}\n"
    )
    log_path.write_text(combined, encoding="utf-8")
    return proc.returncode == 0, log_path


def main() -> int:
    root = Path(__file__).resolve().parent
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    logs_dir = root / "build_logs" / f"triage_{stamp}"
    logs_dir.mkdir(parents=True, exist_ok=True)

    results: list[tuple[str, bool, Path]] = []
    for name, cmd in STEPS:
        ok, log_path = run_step(name, cmd, root, logs_dir)
        results.append((name, ok, log_path))
        print(f"[{'PASS' if ok else 'FAIL'}] {name} -> {log_path}")

    summary = logs_dir / "summary.txt"
    summary.write_text(
        "\n".join(f"{'PASS' if ok else 'FAIL'}  {name}" for name, ok, _ in results) + "\n",
        encoding="utf-8",
    )
    print(f"\nLogs written to: {logs_dir}")
    print(f"Summary: {summary}")

    failures = [(name, path) for name, ok, path in results if not ok]
    if not failures:
        print("ALL TRIAGE STEPS PASSED.")
        return 0

    print(f"\nFAILED STEPS ({len(failures)}):")
    for name, log_path in failures:
        print(f"=== {name} ({log_path.name}) ===")
        lines = log_path.read_text(encoding="utf-8").splitlines()
        print("\n".join(lines[-60:]))
    return 1


if __name__ == "__main__":
    raise SystemExit(main())