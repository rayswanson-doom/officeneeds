from __future__ import annotations

from datetime import datetime
from pathlib import Path
import subprocess
import sys


def main() -> int:
    root = Path(__file__).resolve().parent
    logs_dir = root / "build_logs"
    logs_dir.mkdir(parents=True, exist_ok=True)
    log_file = logs_dir / f"pyinstaller_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log"

    spec_file = root / "OfficeNeeds.spec"
    cmd = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--clean",
        str(spec_file),
    ]

    with log_file.open("w", encoding="utf-8") as lf:
        lf.write(f"Command: {' '.join(cmd)}\n\n")
        process = subprocess.Popen(
            cmd,
            cwd=str(root),
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
        )
        assert process.stdout is not None
        for line in process.stdout:
            sys.stdout.write(line)
            lf.write(line)
        process.wait()

    print(f"\nBuild log saved to: {log_file}")
    return process.returncode


if __name__ == "__main__":
    raise SystemExit(main())