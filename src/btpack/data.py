"""Load and validate the hand-extracted BT facts.

Every reported number lives in data/raw/*.csv with a source document and page.
This module turns them into a tidy fact table and gives one lookup function,
so no other module carries a hard-coded BT figure.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import pandas as pd
import yaml

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw"
CLEAN = ROOT / "data" / "clean"

REQUIRED_FACT_COLUMNS = ["period", "basis", "unit", "metric", "value", "uom", "source_id", "page", "note"]
UNITS_OLD = ["Consumer", "Business", "International", "Openreach"]
UNITS_CONTINUING = ["Consumer", "Business", "Openreach"]
FINANCIAL_METRICS = ["adj_revenue", "adj_ebitda", "capex", "normalised_fcf"]
METRIC_LABELS = {
    "adj_revenue": "Adjusted revenue",
    "adj_ebitda": "Adjusted EBITDA",
    "capex": "Capex (excl. spectrum)",
    "normalised_fcf": "Normalised free cash flow",
}


class DataError(ValueError):
    """Raised when the raw extraction breaks a structural rule."""


@dataclass
class Dataset:
    facts: pd.DataFrame
    guidance: pd.DataFrame
    market: pd.DataFrame
    sources: pd.DataFrame
    assumptions: dict

    def get(self, period: str, unit: str, metric: str, basis: str | None = None) -> float:
        q = (self.facts.period == period) & (self.facts.unit == unit) & (self.facts.metric == metric)
        if basis:
            q &= self.facts.basis == basis
        rows = self.facts[q]
        if len(rows) != 1:
            raise KeyError(f"Expected one fact for {period}/{unit}/{metric}/{basis}, found {len(rows)}")
        return float(rows.value.iloc[0])

    def has(self, period: str, unit: str, metric: str, basis: str | None = None) -> bool:
        q = (self.facts.period == period) & (self.facts.unit == unit) & (self.facts.metric == metric)
        if basis:
            q &= self.facts.basis == basis
        return bool(q.any())

    def market_value(self, metric: str) -> float:
        rows = self.market[self.market.metric == metric]
        if len(rows) != 1:
            raise KeyError(metric)
        return float(rows.value.iloc[0])

    def guidance_range(self, issued: str, metric: str) -> tuple[float, float]:
        rows = self.guidance[(self.guidance.issued == issued) & (self.guidance.metric == metric)]
        if len(rows) != 1:
            raise KeyError(f"{issued}/{metric}")
        return float(rows.low.iloc[0]), float(rows.high.iloc[0])


def _validate(facts: pd.DataFrame, sources: pd.DataFrame) -> None:
    missing = [c for c in REQUIRED_FACT_COLUMNS if c not in facts.columns]
    if missing:
        raise DataError(f"Missing columns: {missing}")
    dupes = facts.duplicated(["period", "basis", "unit", "metric"], keep=False)
    if dupes.any():
        raise DataError(f"Duplicate facts:\n{facts[dupes]}")
    unknown = set(facts.source_id) - set(sources.source_id)
    if unknown:
        raise DataError(f"Facts cite unknown sources: {unknown}")
    if facts.page.isna().any() or (facts.page.astype(str).str.strip() == "").any():
        raise DataError("Every fact needs a source page")
    bad_basis = facts[(facts.period.str.startswith("H1")) & (facts.basis == "old")]
    if len(bad_basis):
        raise DataError("H1 figures must be on the continuing or discontinued basis")


def load(root: Path = ROOT) -> Dataset:
    raw = root / "data" / "raw"
    facts = pd.read_csv(raw / "extracted_facts.csv", dtype={"page": str})
    facts["note"] = facts["note"].fillna("")
    sources = pd.read_csv(raw / "source_log.csv")
    guidance = pd.read_csv(raw / "guidance.csv", dtype={"page": str})
    market = pd.read_csv(raw / "market_context.csv", dtype={"page": str})
    for df in (guidance, market, sources):
        for col in df.columns:
            if not pd.api.types.is_numeric_dtype(df[col]):
                df[col] = df[col].fillna("")
    with open(root / "config" / "assumptions.yaml") as fh:
        assumptions = yaml.safe_load(fh)
    _validate(facts, sources)
    return Dataset(facts=facts, guidance=guidance, market=market, sources=sources, assumptions=assumptions)


def write_clean(ds: Dataset, root: Path = ROOT) -> Path:
    """Write the tidy fact table: period | basis | unit | metric | value | source | page."""
    out = root / "data" / "clean"
    out.mkdir(parents=True, exist_ok=True)
    clean = ds.facts.merge(ds.sources[["source_id", "document", "published"]], on="source_id", how="left")
    clean = clean.sort_values(["metric", "basis", "period", "unit"]).reset_index(drop=True)
    path = out / "fact_table.csv"
    clean.to_csv(path, index=False)
    return path
