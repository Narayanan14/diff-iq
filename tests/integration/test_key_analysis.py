"""Decision 49 original diagnostics and the R07 key-selection contract."""

from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from threading import Event

import polars as pl
import pytest
from test_comparison_setup import _ingest, _session
from test_dataset_ingestion import MANUAL, SOURCE, TARGET
from test_excel_ingestion import parse, sheet

from diffiq.domain.comparison import CheckStatus, ComparisonMode
from diffiq.domain.keys import (
    InvalidKeyPolicy,
    OriginalKeySide,
    compare_original_keys,
    project_key_column,
)
from diffiq.services.ingestion_contracts import ExcelErrorPolicy, ExcelSettings
from diffiq.services.key_analysis import COMPOSITE_LIMIT, SINGLE_LIMIT, KeyAnalysis, KeyLimits


def _mapped(left=b"A,B\nx,1\nx,2\ny,1\ny,2\n", right=None):
    selection, ingestion, setup = _session()
    _ingest(selection, ingestion, SOURCE, left)
    _ingest(selection, ingestion, TARGET, left if right is None else right)
    setup.schema.refresh()
    pairs = setup.mapping().suggestions
    for pair in pairs:
        setup.save_mapping(pair)
    return selection, ingestion, setup, pairs


def test_ordered_key_and_advisory_composite_recommendations():
    _, _, setup, (first, second) = _mapped()
    assert setup.settings.key.invalid_policy is InvalidKeyPolicy.EXCLUDE
    study = setup.keys.run(recommend=True)
    assert len(study.candidates) == 3
    assert study.candidates[0].pairs == (first, second)
    assert study.candidates[0].diagnostics.source.singletons == 4
    assert all(
        item.diagnostics.source.singletons == 0 for item in study.candidates if len(item.pairs) == 1
    )
    assert setup.settings.key.pairs == ()
    setup.set_keys((second, first), invalid_policy=InvalidKeyPolicy.STRICT)
    chosen = setup.keys.run()
    assert chosen.candidates[0].pairs == (second, first)
    assert chosen.candidates[0].diagnostics.common == 4
    assert setup.keys.run() is chosen
    setup.save_mapping(first, compare=False, replacing=first)
    assert setup.keys.current() is None
    assert setup.settings.key.pairs == (second, first)
    setup.set_mode(ComparisonMode.KEYLESS)
    assert setup.settings.key.pairs == (second, first)
    with pytest.raises(ValueError, match="Key-based mode"):
        setup.set_keys((first,), invalid_policy=InvalidKeyPolicy.EXCLUDE)
    setup.set_mode(ComparisonMode.KEY_BASED)
    assert setup.settings.key.invalid_policy is InvalidKeyPolicy.STRICT
    assert setup.keys.run().candidates[0].diagnostics.common == 4
    setup.remove_mapping(first)
    assert setup.settings.key.pairs == (second, first)
    assert setup.assess().status is CheckStatus.BLOCKED
    with pytest.raises(ValueError, match="valid key pairs"):
        setup.keys.run()


def test_exact_counts_by_record_and_tuple_with_distinct_intersection():
    _, _, setup, (pair,) = _mapped(
        b'K\nA\nA\nB\n""\n" "\nNULL\n0\nFalse\n#DIV/0!\n',
        b'K\nA\nA\nA\nC\n""\n" "\nNULL\n0\nFalse\n#DIV/0!\n',
    )
    setup.set_keys((pair,), invalid_policy=InvalidKeyPolicy.EXCLUDE)
    data = setup.keys.run().candidates[0].diagnostics
    assert data.source == OriginalKeySide(9, 0, 0, 0, 9, 8, 7, 1, 2, 1)
    assert data.target == OriginalKeySide(10, 0, 0, 0, 10, 8, 7, 1, 3, 2)
    assert (data.common, data.source_only, data.target_only) == (7, 1, 1)
    assert data.source.distinct_percentage == pytest.approx(800 / 9)
    assert data.target.singleton_percentage == 70


def test_excel_null_and_error_overlap_and_kind_aware_original_values(workbook_bytes):
    head = '<row r="1"><c r="A1" t="inlineStr"><is><t>K</t></is></c><c r="B1" t="inlineStr"><is><t>Group</t></is></c></row>'

    def row(i, cell, group=True):
        other = f'<c r="B{i}" t="inlineStr"><is><t>g</t></is></c>' if group else ""
        return f'<row r="{i}">{cell}{other}</row>'

    xml = head + "".join(
        (
            row(2, '<c r="A2" t="e"><v>#DIV/0!</v></c>', False),
            row(3, ""),
            row(4, '<c r="A4" t="e"><v>#DIV/0!</v></c>'),
            row(5, '<c r="A5"><v>0</v></c>'),
            row(6, '<c r="A6"><v>0.00</v></c>'),
            row(7, '<c r="A7" t="b"><v>0</v></c>'),
            row(8, '<c r="A8" t="inlineStr"><is><t>0</t></is></c>'),
            row(9, '<c r="A9" t="inlineStr"><is><t>#DIV/0!</t></is></c>'),
        )
    )
    original = parse(sheet(workbook_bytes(), xml), ExcelSettings(errors=ExcelErrorPolicy.PRESERVE))
    cols = tuple(project_key_column(series, "1900") for series in original.values)
    result = compare_original_keys(cols, cols)
    assert result.source == OriginalKeySide(8, 2, 2, 3, 5, 4, 3, 1, 2, 1)
    assert result.common == 4
    csv = tuple(
        project_key_column(pl.Series(name, values, dtype=pl.String), "1900")
        for name, values in (("K", ["0", "#DIV/0!", None]), ("Group", ["g", "g", "g"]))
    )
    same = compare_original_keys(cols, csv)
    assert (same.common, same.source_only, same.target_only) == (2, 2, 0)
    empty = tuple(project_key_column(series.head(0), "1900") for series in original.values)
    assert compare_original_keys(empty, cols).source.distinct_percentage is None
    assert compare_original_keys(csv[:1], csv[:1]).source.invalid == 1
    no_eligible = compare_original_keys(
        tuple(
            project_key_column(pl.Series("k", [None], dtype=pl.String), "1900") for _ in range(1)
        ),
        empty[:1],
    )
    assert no_eligible.source.distinct == 0 and no_eligible.source.singleton_percentage is None


def test_recommendation_search_is_bounded_and_rejects_unadmitted_work(monkeypatch):
    header = ",".join(f"C{i}" for i in range(14))
    content = (header + "\n" + ",".join("1" for _ in range(14)) + "\n").encode()
    selection, ingestion, setup, pairs = _mapped(content)
    study = setup.keys.run(recommend=True)
    assert study.available_pairs == 14
    assert len(study.candidates) == SINGLE_LIMIT + COMPOSITE_LIMIT
    assert setup.keys.run(recommend=True) is study
    setup.set_keys((pairs[0],), invalid_policy=InvalidKeyPolicy.EXCLUDE)
    limited = KeyAnalysis(
        "test",
        selection,
        ingestion,
        lambda: setup.settings,
        setup.mapping,
        KeyLimits(component_cells=1),
    )
    assert limited.run().diagnostic.code == "KEY_LIMIT"
    assert limited.run(recommend=True).diagnostic.code == "KEY_LIMIT"
    memory = KeyAnalysis(
        "test", selection, ingestion, lambda: setup.settings, setup.mapping, KeyLimits(work_bytes=1)
    )
    assert memory.run().diagnostic.code == "KEY_LIMIT"

    def failed(*args):
        raise RuntimeError("private record contents")

    monkeypatch.setattr(setup.keys, "_evaluate", failed)
    assert setup.keys.run().diagnostic.code == "KEY_ANALYSIS_FAILED"
    assert "private record" not in setup.keys.current().diagnostic.message


def test_stale_diagnostics_discarded_and_draft_preserves_current(monkeypatch):
    selection, ingestion, setup, pairs = _mapped()
    setup.set_keys((pairs[0],), invalid_policy=InvalidKeyPolicy.EXCLUDE)
    initial = setup.keys.run()
    ingestion.set_draft(SOURCE, replace(MANUAL, footer_rows=1))
    assert setup.keys.current() is initial
    ingestion.discard_draft(SOURCE)
    started, release = Event(), Event()
    evaluate = setup.keys._evaluate

    def delay(*args):
        started.set()
        assert release.wait(5)
        return evaluate(*args)

    monkeypatch.setattr(setup.keys, "_evaluate", delay)
    with ThreadPoolExecutor(max_workers=1) as pool:
        future = pool.submit(setup.keys.run, recommend=True)
        try:
            assert started.wait(5)
            selection.remove(SOURCE)
        finally:
            release.set()
        assert future.result(timeout=5) is None
    assert setup.keys.current() is None
    assert setup.settings.key.pairs == (pairs[0],)
    assert _session("separate-key-owner")[2].keys.current() is None
