from __future__ import annotations

from pathlib import Path

from openpyxl import Workbook

from app.templates_loader import TEMPLATE_NAMES, load_template

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "templates" / "excel"


def main() -> None:
    for name in TEMPLATE_NAMES:
        tpl = load_template(name)
        cols = tpl["target_table"]["columns"]
        wb = Workbook()
        ws = wb.active
        ws.title = tpl["target_table"]["sheet_name"]
        ws.append(cols)
        wb.save(OUT / f"{name}_template.xlsx")
        print(f"Wrote {OUT / (name + '_template.xlsx')}")


if __name__ == "__main__":
    main()