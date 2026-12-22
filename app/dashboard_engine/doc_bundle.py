from __future__ import annotations

import html
import json
from dataclasses import dataclass, field
from typing import Dict, List

from app.dashboard_engine.dax_generator import DaxMeasure
from app.dashboard_engine.logic_register import LogicEntry
from app.dashboard_engine.relationships import Relationship


class IncompleteDocumentationError(RuntimeError):
    """Raised when a dashboard is about to ship without one of the mandatory sections."""


@dataclass
class DocBundle:
    title: str
    measures: List[DaxMeasure]
    relationships: List[Relationship]
    logic: List[LogicEntry]
    generated_at: str = ""
    extra_notes: List[str] = field(default_factory=list)
    relationship_statement: str = ""


def assert_complete(bundle: DocBundle) -> None:
    """Every export path calls this first. Missing sections raise; nothing ships partially."""
    missing = []
    if not bundle.measures:
        missing.append("All DAX Formulas (no measures)")
    if not bundle.relationships and not (bundle.relationship_statement or "").strip():
        missing.append("All Connections / Relationships (none recorded and no statement given)")
    if not bundle.logic:
        missing.append("All Applied Business & Analytical Logics (no logic entries)")
    if missing:
        raise IncompleteDocumentationError("Dashboard documentation incomplete: " + "; ".join(missing))


def to_markdown(bundle: DocBundle) -> str:
    assert_complete(bundle)
    lines = [f"# {bundle.title} - Documentation", ""]
    if bundle.generated_at:
        lines += [f"Generated: {bundle.generated_at}", ""]

    lines += ["## 1. All DAX Formulas", ""]
    for m in bundle.measures:
        lines += [f"### {m.name}  _({m.category})_", "", "```dax", m.dax, "```", "", m.explanation, ""]

    lines += ["## 2. All Connections / Relationships", ""]
    lines += ["| From | To | Cardinality | Cross-filter | Status | Note |", "|---|---|---|---|---|---|"]
    for r in bundle.relationships:
        status = "Active" if r.active else "Inactive"
        lines.append(f"| {r.from_table}[{r.from_column}] | {r.to_table}[{r.to_column}] | "
                     f"{r.cardinality} | {r.cross_filter} | {status} | {r.note} |")
    if bundle.relationship_statement:
        lines += ["", bundle.relationship_statement]
    lines += [""]

    lines += ["## 3. All Applied Business & Analytical Logics", ""]
    lines += ["| Category | Rule | Applies to | Rationale |", "|---|---|---|---|"]
    for e in bundle.logic:
        lines.append(f"| {e.category} | {e.rule} | {e.where} | {e.rationale} |")
    lines += [""]

    if bundle.extra_notes:
        lines += ["## Notes", ""] + [f"- {n}" for n in bundle.extra_notes] + [""]
    return "\n".join(lines)


def to_json(bundle: DocBundle) -> str:
    assert_complete(bundle)
    payload: Dict = {
        "title": bundle.title,
        "dax_formulas": [m.__dict__ for m in bundle.measures],
        "relationships": [r.__dict__ for r in bundle.relationships],
        "relationship_statement": bundle.relationship_statement,
        "logic": [e.__dict__ for e in bundle.logic],
    }
    return json.dumps(payload, indent=2)


def to_html_section(bundle: DocBundle) -> str:
    """Documentation block embedded in the dashboard page. Same content as Markdown, HTML-escaped."""
    assert_complete(bundle)
    e = lambda v: html.escape("" if v is None else str(v))

    dax = "".join(
        f'<details open><summary><b>{e(m.name)}</b> <span class="tag">{e(m.category)}</span></summary>'
        f'<pre><code>{e(m.dax)}</code></pre><p>{e(m.explanation)}</p></details>'
        for m in bundle.measures
    )
    rel_rows = "".join(
        f"<tr><td>{e(r.from_table)}[{e(r.from_column)}]</td><td>{e(r.to_table)}[{e(r.to_column)}]</td>"
        f"<td>{e(r.cardinality)}</td><td>{e(r.cross_filter)}</td>"
        f"<td>{'Active' if r.active else 'Inactive'}</td><td>{e(r.note)}</td></tr>"
        for r in bundle.relationships
    )
    rel_note = f"<p>{e(bundle.relationship_statement)}</p>" if bundle.relationship_statement else ""
    logic_rows = "".join(
        f"<tr><td>{e(x.category)}</td><td>{e(x.rule)}</td><td>{e(x.where)}</td><td>{e(x.rationale)}</td></tr>"
        for x in bundle.logic
    )
    return f"""
<section class="docs" id="documentation">
  <h2>Documentation</h2>
  <h3>1. All DAX Formulas</h3>{dax}
  <h3>2. All Connections / Relationships</h3>
  <table><thead><tr><th>From</th><th>To</th><th>Cardinality</th><th>Cross-filter</th><th>Status</th><th>Note</th></tr></thead>
  <tbody>{rel_rows}</tbody></table>{rel_note}
  <h3>3. All Applied Business &amp; Analytical Logics</h3>
  <table><thead><tr><th>Category</th><th>Rule</th><th>Applies to</th><th>Rationale</th></tr></thead>
  <tbody>{logic_rows}</tbody></table>
</section>"""