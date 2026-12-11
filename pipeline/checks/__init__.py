"""Audit checks. Each module exposes ``run(ctx) -> Section``.

``ORDER`` fixes the order of sections in the report.
"""
from . import (
    integrity,
    coverage,
    dates,
    status,
    reissues,
    recurrence,
    categories,
    buildings,
    join,
    denominators,
    geography,
    policy,
)

ORDER = [
    integrity,
    coverage,
    dates,
    status,
    reissues,
    recurrence,
    categories,
    buildings,
    join,
    denominators,
    geography,
    policy,
]
