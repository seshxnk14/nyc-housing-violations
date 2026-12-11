"""Condition categories: can HPD's own order numbers carry a category scheme?"""
from __future__ import annotations

import csv
import re

from ..report import Context, Section, Table, pct

SECTION = re.compile(r"27-\s?(\d{4}(?:\.\d+)?)")
TOP = 150


def load_glossary(ctx: Context) -> dict:
    path = ctx.reference_dir / "order_numbers_unofficial.csv"
    if not path.exists():
        return {}
    with path.open(encoding="utf-8", newline="") as handle:
        return {row["ordernumber"]: row["description"] for row in csv.DictReader(handle)}


def run(ctx: Context) -> Section:
    s = Section("categories", "Condition categories",
                "Go/no-go for building condition categories from order numbers instead of keyword matching.")
    glossary = load_glossary(ctx)

    _, rows = ctx.query(
        "SELECT ordernumber, COUNT(*) n, SUM(class='A'), SUM(class='B'), SUM(class='C'), SUM(class='I'), "
        "SUM(violationstatus='Open'), SUM(inspectiondate >= :base), MAX(id) FROM v GROUP BY 1 ORDER BY n DESC",
        {"base": ctx.base})
    total = sum(r[1] for r in rows)
    examples = {
        r[0]: ctx.scalar("SELECT novdescription FROM vtext WHERE id = ?", (r[8],)) or "" for r in rows[:TOP]
    }

    body, running = [], 0
    for order, n, a, b, c, i, open_n, since, _ in rows[:TOP]:
        running += n
        example = examples[order]
        match = SECTION.search(example)
        classes = {"A": a, "B": b, "C": c, "I": i}
        main_class = max(classes, key=classes.get)
        body.append([order, n, pct(n, total), pct(running, total), main_class, pct(classes[main_class], n, 1),
                     a, b, c, i, open_n, since, match.group(1) if match else None,
                     glossary.get(order, "")[:120], example[:140]])
    s.add(Table("order_numbers", f"The {TOP} most common order numbers",
                ["order", "records", "pct", "cumulative_pct", "main_class", "main_class_pct", "a", "b", "c", "i",
                 "open", "since_base", "section_cited", "glossary_text_unofficial", "example_description"], body,
                max_rows=40,
                note="The example is the most recent record's description; the glossary text is from an unofficial transcription."))

    def coverage(k: int) -> float:
        return pct(sum(r[1] for r in rows[:k]), total)

    mixed = [r for r in rows if r[0] is not None and max(r[2:6]) < 0.99 * r[1]]
    in_glossary = sum(r[1] for r in rows if r[0] in glossary)
    s.facts.update(
        distinct_order_numbers=len(rows),
        records_without_order_number=sum(r[1] for r in rows if r[0] is None),
        coverage_pct_top_10=coverage(10), coverage_pct_top_25=coverage(25), coverage_pct_top_50=coverage(50),
        coverage_pct_top_100=coverage(100), coverage_pct_top_150=coverage(TOP),
        order_numbers_split_across_classes=len(mixed),
        records_in_split_order_numbers_pct=pct(sum(r[1] for r in mixed), total),
        glossary_entries=len(glossary),
        records_whose_order_is_in_unofficial_glossary_pct=pct(in_glossary, total),
    )
    s.notes.append(
        f"{len(rows):,} distinct order numbers. The top 25 cover {coverage(25)}% of records, the top 50 "
        f"{coverage(50)}%, the top 100 {coverage(100)}% and the top {TOP} {coverage(TOP)}%.")
    s.notes.append(
        f"{len(mixed)} order numbers are issued in more than one class (largest class under 99% of their records); "
        f"they hold {pct(sum(r[1] for r in mixed), total)}% of all records. A category scheme must keep class separate.")

    sections = {}
    for order, n, *_ in rows[:TOP]:
        match = SECTION.search(examples[order])
        key = match.group(1) if match else "(none found)"
        sections[key] = sections.get(key, 0) + n
    top_total = sum(sections.values())
    s.add(Table("code_sections", "Code sections cited by the top order numbers",
                ["section_27_", "records", "pct_of_top_orders"],
                [[k, n, pct(n, top_total)] for k, n in sorted(sections.items(), key=lambda kv: -kv[1])[:20]],
                note="Shows how coarse code sections are compared with order numbers."))
    return s
