"""Synthetic R02 adapter and service checks. XML edits model documented OOXML shapes."""

from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from hashlib import sha256
from io import BytesIO
from threading import Event
from uuid import uuid4
from zipfile import ZIP_DEFLATED, ZipFile

import pytest

from diffiq.domain.dataset import DatasetIdentity
from diffiq.domain.sources import Side, SourceFormat
from diffiq.infrastructure.session_resources import SessionResources
from diffiq.ingestion.delimited import inspect_delimited
from diffiq.ingestion.delimited_parser import parse_delimited
from diffiq.ingestion.excel import ArchiveLimits, inspect_excel
from diffiq.ingestion.excel_parser import parse_excel
from diffiq.services.dataset_ingestion import AttemptStatus, DatasetIngestion
from diffiq.services.dataset_selection import DatasetSelection, UploadLimits
from diffiq.services.ingestion_contracts import (
    DelimitedSettings,
    DelimiterMethod,
    ExcelErrorPolicy,
    ExcelIngestionLimits,
    ExcelSettings,
    FormulaMode,
    IngestionError,
)

MAIN = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
STRICT = "http://purl.oclc.org/ooxml/spreadsheetml/main"
REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
STRICT_REL = "http://purl.oclc.org/ooxml/officeDocument/relationships"
SHEET = "xl/worksheets/sheet1.xml"
CACHELESS = '<c r="B2"><f>1+2</f></c>'
MAIN_SHEET = "Visible Sheet"


def rewrite(original, changes, *, strict=False):
    with BytesIO() as output:
        with (
            ZipFile(BytesIO(original)) as source,
            ZipFile(output, "w", compression=ZIP_DEFLATED) as sink,
        ):
            for name in sorted(set(source.namelist()) | set(changes)):
                data = changes[name] if name in changes else source.read(name)
                if strict and name.endswith((".xml", ".rels")):
                    data = data.replace(MAIN.encode(), STRICT.encode())
                    data = data.replace(REL.encode(), STRICT_REL.encode())
                sink.writestr(name, data)
        return output.getvalue()


def sheet(workbook, rows, extra="", *, dimension="A1:A1", dtd=""):
    xml = (
        f'{dtd}<worksheet xmlns="{MAIN}"><dimension ref="{dimension}"/>'
        f"<sheetData>{rows}</sheetData>{extra}</worksheet>"
    )
    return rewrite(workbook, {SHEET: xml.encode()})


def identity(content, name=MAIN_SHEET):
    return DatasetIdentity(
        uuid4(),
        Side.TARGET,
        SourceFormat.EXCEL,
        "synthetic-upload",
        sha256(content).hexdigest(),
        "synthetic.xlsx",
        len(content),
        2,
        3,
        name,
        4,
    )


def parse(content, settings=ExcelSettings(), **limits):
    return parse_excel(content, identity(content), settings, **limits)


def header(text="Label"):
    return f'<row r="1"><c r="A1" t="inlineStr"><is><t>{text}</t></is></c></row>'


def warnings(dataset):
    return {warning.code for warning in dataset.warnings}


def diagnostic(content, expected, *, cell=None, settings=ExcelSettings(), **limits):
    with pytest.raises(IngestionError) as error:
        parse(content, settings, **limits)
    result = error.value.diagnostic
    assert result.code == expected
    assert (result.side, result.worksheet) == (Side.TARGET, MAIN_SHEET)
    if cell:
        assert result.location.cell == cell
    return result


def test_default_excel_fidelity_and_exact_cell_lineage(workbook_bytes):
    content = sheet(
        workbook_bytes(),
        header()
        + '<row r="2"><c r="A2" t="inlineStr"><is><t xml:space="preserve"> 00123 </t></is></c>'
        '<c r="C2"><v>0.12345678901234567890123456789</v></c></row>'
        '<row r="3"/>'
        '<row r="5"><c r="A5" t="b"><v>0</v></c>'
        '<c r="C5"><v>123456789012345678901234567890123456789</v></c></row>'
        '<row r="8"><c r="A8"><v>-0</v></c>'
        '<c r="C8"><v>1.234567890123456789E-19</v></c></row>',
    )
    result = parse(content)
    assert [(c.position, c.label, c.kind) for c in result.columns] == [
        (1, "Label", None),
        (3, "column_3", None),
    ]
    assert result.lineage.rows() == [(2, 2, 1), (5, 5, 2), (8, 8, 3)]
    rows = result.values.rows()
    assert rows[0][0]["text"] == " 00123 "
    assert rows[1][0]["boolean"] is False
    assert rows[2][0]["lexical"] == "-0"
    assert [row[1]["lexical"] for row in rows] == [
        "0.12345678901234567890123456789",
        "123456789012345678901234567890123456789",
        "1.234567890123456789E-19",
    ]
    frame = result.values
    frame.drop_in_place("c3")
    assert result.values.columns == ["c1", "c3"]


@pytest.mark.parametrize("retain", [True, False])
def test_positional_header_footer_and_empty_rows(workbook_bytes, retain):
    content = sheet(
        workbook_bytes(),
        '<row r="1"><c r="A1" t="e"><v>#REF!</v></c></row>'
        '<row r="3"><c r="C3" t="inlineStr"><is><t>First</t></is></c></row>'
        '<row r="5"><c r="A5" t="inlineStr"><is><t/></is></c></row>'
        '<row r="6"><c r="C6" t="b"><v>0</v></c></row>'
        '<row r="7"><c r="C7"><f>1+2</f></c></row><row r="8"/>',
    )
    config = ExcelSettings(header_row=3, footer_rows=2, ignore_empty_rows=not retain)
    result = parse(content, config, limits=ExcelIngestionLimits(batch_rows=1))
    assert [column.label for column in result.columns] == ["column_1", "First"]
    assert result.lineage["worksheet_row"].to_list() == ([4, 5, 6] if retain else [5, 6])
    values = result.values.rows()
    if retain:
        assert values[0] == (None, None)
    assert values[-2][0]["text"] == ""
    assert values[-1][1]["boolean"] is False


def test_outline_uses_stored_rows_noncontiguous_columns_and_labels(workbook_bytes):
    content = sheet(
        workbook_bytes(),
        '<row r="1"><c r="A1" t="str"><v>Repeat</v></c>'
        '<c r="C1" t="str"><v>repeat</v></c><c r="D1" t="str"><v>column_5</v></c></row>'
        '<row r="2"><c r="E2" t="str"><v>survives</v></c></row>',
    )
    dataset = parse(content)
    assert dataset.values.columns == ["c1", "c3", "c4", "c5"]
    assert [c.label for c in dataset.columns] == ["Repeat", "repeat", "column_5", "column_5"]
    assert [c.generated for c in dataset.columns] == [False, False, False, True]
    assert "DUPLICATE_LABELS" in warnings(dataset)
    headerless = parse(content, ExcelSettings(header_row=None))
    assert headerless.row_count == 2
    assert headerless.columns[1].label == "column_3"


def test_header_only_preserves_schema_and_blank_worksheet_is_blocked(workbook_bytes):
    book = workbook_bytes()
    content = sheet(book, header(), dimension="A1:XFD1048576")
    dataset = parse(content)
    assert dataset.row_count == 0 and dataset.column_count == 1
    assert dataset.values.columns == ["c1"]
    assert "HEADER_ONLY" in warnings(dataset)
    blank = sheet(book, '<row r="1"><c r="A1" s="0" /></row>')
    diagnostic(blank, "EMPTY_DATASET")
    diagnostic(blank, "EMPTY_DATASET", settings=ExcelSettings(ignore_empty_rows=False))
    diagnostic(content, "INVALID_HEADER", settings=ExcelSettings(header_row=2))
    diagnostic(content, "INVALID_FOOTER", settings=ExcelSettings(footer_rows=1))


@pytest.mark.parametrize("_epoch", ["0", "1"])
def test_temporal_serials_epoch_and_separate_number_formats(workbook_bytes, _epoch):
    book = workbook_bytes()
    styles = (
        f'<styleSheet xmlns="{MAIN}"><numFmts>'
        '<numFmt numFmtId="164" formatCode="00000"/></numFmts><cellXfs>'
        '<xf numFmtId="0"/><xf numFmtId="14"/><xf numFmtId="21"/>'
        '<xf numFmtId="22"/><xf numFmtId="46"/><xf numFmtId="164"/></cellXfs></styleSheet>'
    ).encode()
    with ZipFile(BytesIO(book)) as archive:
        from xml.etree import ElementTree as ET

        root = ET.fromstring(archive.read("xl/workbook.xml"))
    root.find(f"{{{MAIN}}}workbookPr").set("date1904", _epoch)
    content = rewrite(book, {"xl/styles.xml": styles, "xl/workbook.xml": ET.tostring(root)})
    cells = (
        '<c r="A2" s="1"><v>59</v></c><c r="B2" s="1"><v>60</v></c>'
        '<c r="C2" s="2"><v>0.125</v></c><c r="D2" s="3"><v>61.25</v></c>'
        '<c r="E2" s="4"><v>1.125</v></c><c r="F2" s="5"><v>123</v></c>'
        '<c r="G2" t="d"><v>2024-02-29T06:07:08</v></c>'
    )
    dataset = parse(sheet(content, header() + f'<row r="2">{cells}</row>'))
    native = dataset.values.row(0)
    assert [value["kind"] for value in native] == [
        "date",
        "date",
        "time",
        "datetime",
        "duration",
        "integer",
        "datetime",
    ]
    assert [value["lexical"] for value in native] == [
        "59",
        "60",
        "0.125",
        "61.25",
        "1.125",
        "123",
        "2024-02-29T06:07:08",
    ]
    evidence = dataset.effective_settings.evidence
    assert evidence.epoch == ("1904" if _epoch == "1" else "1900")
    assert evidence.styles[native[5]["style_id"]].number_format == "00000"


@pytest.mark.parametrize(
    ("stored", "expected"),
    [
        ('<c r="B2"><f>1+2</f></c>', "MISSING_FORMULA_CACHE"),
        ('<c r="B2" t="str"><f>1+2</f></c>', "MISSING_FORMULA_CACHE"),
        ('<c r="B2"><f>1+2</f><v/></c>', "INDETERMINATE_FORMULA_CACHE"),
        ('<c r="B2" t="b"><f>1+2</f><v>2</v></c>', "INDETERMINATE_FORMULA_CACHE"),
        ('<c r="B2" t="n"><f>1+2</f><v>1,2</v></c>', "INDETERMINATE_FORMULA_CACHE"),
    ],
)
def test_missing_and_indeterminate_caches_still_validate_before_empty_row_policy(
    workbook_bytes, stored, expected
):
    content = sheet(workbook_bytes(), header() + f'<row r="2">{stored}</row>')
    result = diagnostic(content, expected, cell="B2")
    assert "Recalculate" in result.message


def test_cached_values_and_formula_text_preserve_genuine_null_and_empty_string(workbook_bytes):
    content = sheet(
        workbook_bytes(),
        header() + '<row r="2"><c r="A2"><v>0</v></c>'
        '<c r="B2" t="str"><f>IF(FALSE(),7,"")</f><v/></c>'
        '<c r="C2"/><c r="D2" t="b"><f>TRUE()</f><v>1</v></c></row>'
        '<row r="3"><c r="C3" t="str"><v>literal</v></c></row>',
    )
    cached = parse(content)
    assert "CACHED_VALUES_MAY_BE_STALE" in warnings(cached)
    values = cached.values.row(0)
    assert values[0]["lexical"] == "0" and values[1]["text"] == ""
    assert values[2] is None and values[3]["boolean"] is True
    formula = parse(content, ExcelSettings(formula_mode=FormulaMode.FORMULA_TEXT))
    assert "CACHED_VALUES_MAY_BE_STALE" not in warnings(formula)
    assert formula.values.row(0)[1]["text"] == '=IF(FALSE(),7,"")'
    assert formula.values.row(0)[1]["kind"] == "formula_text"
    assert formula.effective_settings.evidence.formulas[0].cache_lexical == ""


def test_formula_text_keeps_an_unneeded_indeterminate_cache_separate(workbook_bytes):
    content = sheet(
        workbook_bytes(),
        header() + '<row r="2"><c r="A2" t="b"><f>TRUE()</f><v>2</v></c></row>',
    )
    dataset = parse(content, ExcelSettings(formula_mode=FormulaMode.FORMULA_TEXT))
    assert dataset.values.row(0)[0]["text"] == "=TRUE()"
    formula = dataset.effective_settings.evidence.formulas[0]
    assert (formula.cache_state, formula.cache_lexical) == ("indeterminate", "2")


def test_formula_text_accepts_cacheless_formula_inertly(workbook_bytes):
    content = sheet(
        workbook_bytes(),
        header() + '<row r="2"><c r="B2"><f>WEBSERVICE("https://example.invalid")</f></c></row>',
    )
    dataset = parse(content, ExcelSettings(formula_mode=FormulaMode.FORMULA_TEXT))
    assert dataset.values.row(0)[1]["text"] == '=WEBSERVICE("https://example.invalid")'
    assert dataset.effective_settings.evidence.formulas[0].cache_state == "missing"


@pytest.mark.parametrize("mode", list(FormulaMode))
@pytest.mark.parametrize("policy", list(ExcelErrorPolicy))
@pytest.mark.parametrize("formula", ["", "<f>0/0</f>"])
def test_decision_41_always_rejects_a_typed_header_error(workbook_bytes, mode, policy, formula):
    content = sheet(
        workbook_bytes(),
        f'<row r="1"><c r="C1" t="e">{formula}<v>#DIV/0!</v></c></row>'
        '<row r="2"><c r="C2"><v>1</v></c></row>',
    )
    result = diagnostic(
        content,
        "EXCEL_HEADER_ERROR",
        cell="C1",
        settings=ExcelSettings(formula_mode=mode, errors=policy),
    )
    assert "another header row" in result.message and "no header" in result.message
    recovered = parse(content, ExcelSettings(header_row=2, formula_mode=mode, errors=policy))
    assert recovered.columns[0].label == "1"
    headerless = parse(
        content, ExcelSettings(header_row=None, formula_mode=mode, errors=ExcelErrorPolicy.PRESERVE)
    )
    assert headerless.values.row(0)[0]["kind"] == "excel_error"


def test_preserve_error_policy_keeps_typed_errors_and_literal_lookalikes_distinct(workbook_bytes):
    content = sheet(
        workbook_bytes(),
        header("#REF!") + '<row r="2"><c r="A2" t="e"><v>#REF!</v></c>'
        '<c r="B2" t="str"><v>#REF!</v></c><c r="C2" t="e"><f>1/0</f><v>#DIV/0!</v></c>'
        '<c r="D2"/></row>',
    )
    error = diagnostic(content, "EXCEL_CELL_ERROR", cell="A2")
    assert "#REF!" in error.message
    dataset = parse(content, ExcelSettings(errors=ExcelErrorPolicy.PRESERVE))
    assert dataset.columns[0].label == "#REF!"
    assert [value["kind"] for value in dataset.values.row(0)] == [
        "excel_error",
        "text",
        "excel_error",
    ]
    assert dataset.values.row(0)[1]["text"] == "#REF!"
    recovered = parse(content, ExcelSettings(header_row=None, errors=ExcelErrorPolicy.PRESERVE))
    assert recovered.values.row(0)[0]["text"] == "#REF!"
    assert "EXCEL_ERRORS_PRESERVED" in warnings(dataset)


def test_shared_absolute_relative_and_array_member_reading(workbook_bytes):
    content = sheet(
        workbook_bytes(),
        header() + '<row r="2"><c r="B2"><f t="shared" si="9" ref="B2:B3">A2+$D$1</f>'
        '<v>11</v></c></row><row r="3"><c r="B3"><f t="shared" si="9"/><v>12</v></c></row>'
        '<row r="4"><c r="B4"><f t="array" ref="B4:B5">ROW(B4:B5)</f><v>4</v></c></row>'
        '<row r="5"><c r="B5"><v>5</v></c></row>',
    )
    cached = parse(content)
    assert [row[1]["lexical"] for row in cached.values.rows()] == ["11", "12", "4", "5"]
    formulas = parse(content, ExcelSettings(formula_mode=FormulaMode.FORMULA_TEXT))
    evidence = formulas.effective_settings.evidence.formulas
    assert [(f.kind, f.anchor, f.range_ref, f.expression) for f in evidence] == [
        ("shared", "B2", "B2:B3", "=A2+$D$1"),
        ("shared_member", "B2", "B2:B3", "=A3+$D$1"),
        ("array", "B4", "B4:B5", "=ROW(B4:B5)"),
        ("array_member", "B4", "B4:B5", None),
    ]
    assert formulas.values.rows()[-1][1]["kind"] == "integer"


@pytest.mark.parametrize(
    "raw",
    [
        '<f t="shared" si="2"/>',
        '<f t="array">ROW()</f>',
        '<f t="vendorOpaque">ROW()</f>',
        "<f/>",
    ],
)
def test_unsupported_formula_shapes_do_not_succeed_on_numeric_cache_alone(workbook_bytes, raw):
    content = sheet(workbook_bytes(), header() + f'<row r="2"><c r="B2">{raw}<v>7</v></c></row>')
    diagnostic(content, "EXCEL_FORMULA_UNSUPPORTED", cell="B2")


def test_absent_array_member_cache_blocked_and_scope_respected(workbook_bytes):
    content = sheet(
        workbook_bytes(),
        header() + '<row r="2"><c r="B2"><f t="array" ref="B2:B3">ROW()</f><v>2</v></c></row>',
    )
    diagnostic(content, "MISSING_FORMULA_CACHE", cell="B3")
    config = ExcelSettings(footer_rows=1)
    assert parse(content, config).row_count == 1
    text = parse(content, ExcelSettings(formula_mode=FormulaMode.FORMULA_TEXT))
    assert text.effective_settings.evidence.formulas[0].range_ref == "B2:B3"
    assert text.row_count == 1


def test_dynamic_spill_uses_metadata_and_keeps_member_relationship(workbook_bytes):
    book = workbook_bytes()
    relations = "xl/_rels/workbook.xml.rels"
    with ZipFile(BytesIO(book)) as package:
        related = package.read(relations)
    additional = f'<Relationship Id="rIdMeta" Type="{REL}/sheetMetadata" Target="metadata.xml"/>'
    related = related.replace(b"</Relationships>", additional.encode() + b"</Relationships>")
    metadata = (
        f'<metadata xmlns="{MAIN}" xmlns:d="http://schemas.microsoft.com/office/spreadsheetml/2017/dynamicarray">'
        '<metadataTypes><metadataType name="XLDAPR"/></metadataTypes>'
        '<futureMetadata name="XLDAPR"><bk><extLst><ext><d:dynamicArrayProperties fDynamic="1"/>'
        '</ext></extLst></bk></futureMetadata><cellMetadata><bk><rc t="1" v="0"/>'
        "</bk></cellMetadata></metadata>"
    ).encode()
    content = rewrite(book, {relations: related, "xl/metadata.xml": metadata})
    content = sheet(
        content,
        header() + '<row r="2"><c r="B2" cm="1"><f t="array" ref="B2:B3">_xlfn.SEQUENCE(2)</f>'
        '<v>1</v></c></row><row r="3"><c r="B3"><v>2</v></c></row>',
    )
    dataset = parse(content, ExcelSettings(formula_mode=FormulaMode.FORMULA_TEXT))
    anchor, member = dataset.effective_settings.evidence.formulas
    assert (anchor.kind, anchor.expression) == ("spill", "=_xlfn.SEQUENCE(2)")
    assert (member.kind, member.anchor, member.expression) == ("spill_member", "B2", None)
    assert dataset.values.rows()[-1][1]["lexical"] == "2"


def test_qualified_what_if_table_caches_and_no_synthesized_expression(workbook_bytes):
    content = sheet(
        workbook_bytes(),
        header() + '<row r="2"><c r="B2"><f t="dataTable" ref="B2:B3" dt2D="0" dtr="0" r1="D1"/>'
        '<v>20</v></c></row><row r="3"><c r="B3"><v>22</v></c></row>',
    )
    dataset = parse(content)
    assert [row[1]["lexical"] for row in dataset.values.rows()] == ["20", "22"]
    anchor, member = dataset.effective_settings.evidence.formulas
    assert anchor.kind == "data_table" and dict(anchor.attributes)["r1"] == "D1"
    assert member.kind == "data_table_member" and member.anchor == "B2"
    with ZipFile(BytesIO(content)) as archive:
        invalid = archive.read(SHEET).replace(b'r1="D1"', b'r1="Invalid"')
    diagnostic(rewrite(content, {SHEET: invalid}), "EXCEL_FORMULA_UNSUPPORTED", cell="B2")
    diagnostic(
        content,
        "EXCEL_FORMULA_UNSUPPORTED",
        cell="B2",
        settings=ExcelSettings(formula_mode=FormulaMode.FORMULA_TEXT),
    )


def test_merges_preserve_nulls_and_reject_inconsistent_non_anchor_storage(workbook_bytes):
    book = workbook_bytes()
    merges = '<mergeCells count="1"><mergeCell ref="A2:B2"/></mergeCells>'
    rows = (
        '<row r="1"><c r="A1" t="str"><v>Anchor</v></c><c r="B1" t="str"><v>Member</v></c></row>'
        '<row r="2"><c r="A2" t="str"><v>original</v></c><c r="B2"/></row>'
    )
    good = parse(sheet(book, rows, merges))
    assert good.values.row(0)[0]["text"] == "original" and good.values.row(0)[1] is None
    assert good.effective_settings.evidence.merged_ranges == ("A2:B2",)
    assert "MERGED_RANGES" in warnings(good)
    inconsistent = sheet(book, rows.replace('<c r="B2"/>', '<c r="B2"><v>99</v></c>'), merges)
    diagnostic(inconsistent, "EXCEL_MERGE_INCONSISTENT", cell="B2")


def test_strict_and_transitional_exact_sheet_choice_matches_r01(workbook_bytes):
    original = workbook_bytes(layout="mixed")
    book = sheet(original, header() + '<row r="2"><c r="A2"><f>2+3</f><v>5</v></c></row>')
    for content, namespace in ((book, MAIN), (rewrite(book, {}, strict=True), STRICT)):
        worksheets = inspect_excel(content)
        assert [part.name for part in worksheets] == [MAIN_SHEET, "Archive", "Référence"]
        primary = parse_excel(content, identity(content, worksheets[0].name), ExcelSettings())
        assert primary.effective_settings.evidence.namespace == namespace
        assert primary.values.row(0)[0]["lexical"] == "5"
        with pytest.raises(IngestionError) as error:
            parse_excel(content, identity(content, "visible sheet"), ExcelSettings())
        assert error.value.diagnostic.code == "WORKSHEET_UNAVAILABLE"


@pytest.mark.parametrize(
    ("kwargs", "rows", "cell"),
    [
        ({"column_coordinate": 10}, '<row r="2"><c r="Z2"><v>8</v></c></row>', "Z2"),
        ({"row_coordinate": 100}, '<row r="101"><c r="C101"><v>8</v></c></row>', None),
        ({"scanned_cells": 1}, '<row r="2"><c r="A2"><v>8</v></c></row>', None),
        (
            {"output_cells": 1},
            '<row r="2"><c r="A2"><v>8</v></c><c r="C2"><v>9</v></c></row>',
            None,
        ),
        ({"worksheet_bytes": 100}, "", None),
        ({"xml_nodes": 5}, "", None),
        ({"xml_depth": 4}, "", None),
    ],
)
def test_actual_sheet_resource_bounds_ignore_false_dimensions(workbook_bytes, kwargs, rows, cell):
    content = sheet(workbook_bytes(), header() + rows)
    result = diagnostic(content, "EXCEL_LIMIT", cell=cell, limits=ExcelIngestionLimits(**kwargs))
    if "row_coordinate" in kwargs:
        assert result.location.worksheet_row == 101
        assert result.location.cell is None


def test_dtd_and_malformed_coordinate_after_selected_scope_are_rejected(workbook_bytes):
    book = workbook_bytes()
    dtd = '<!DOCTYPE worksheet [<!ENTITY authored "no processing">]>'
    rejected = sheet(book, header(), dtd=dtd)
    diagnostic(rejected, "INVALID_EXCEL")
    trailing = '<row r="2"><c r="A3"><v>7</v></c></row>'
    diagnostic(
        sheet(book, header() + trailing),
        "INVALID_EXCEL_CELL",
        cell="A3",
        settings=ExcelSettings(footer_rows=1),
    )


def test_positionally_excluded_unknown_cache_does_not_become_null(workbook_bytes):
    content = sheet(
        workbook_bytes(),
        header() + '<row r="2"><c r="A2"><v>1</v></c></row>'
        '<row r="3"><c r="B3" t="str"><f>""</f></c></row>',
    )
    result = parse(content, ExcelSettings(footer_rows=1))
    assert result.row_count == 1 and result.values.row(0)[0]["lexical"] == "1"


def test_supporting_parts_are_bounded_and_external_targets_are_never_followed(workbook_bytes):
    book = workbook_bytes()
    relationships = "xl/_rels/workbook.xml.rels"
    with ZipFile(BytesIO(book)) as archive:
        rels = archive.read(relationships)
    shared = (
        f'<Relationship Id="rIdStrings" Type="{REL}/sharedStrings" Target="sharedStrings.xml"/>'
    ).encode()
    data = rels.replace(b"</Relationships>", shared + b"</Relationships>")
    content = rewrite(
        book,
        {
            relationships: data,
            "xl/sharedStrings.xml": (
                f'<sst xmlns="{MAIN}"><si><t>long text</t></si><si><t>second</t></si></sst>'
            ).encode(),
        },
    )
    content = sheet(content, header() + '<row r="2"><c r="A2" t="s"><v>1</v></c></row>')
    assert parse(content).values.row(0)[0]["text"] == "second"
    diagnostic(content, "EXCEL_LIMIT", limits=ExcelIngestionLimits(shared_strings=1))
    diagnostic(content, "EXCEL_LIMIT", limits=ExcelIngestionLimits(support_part_bytes=100))
    external = data.replace(
        b'Target="sharedStrings.xml"', b'Target="https://example.invalid/a" TargetMode="External"'
    )
    diagnostic(rewrite(content, {relationships: external}), "INVALID_EXCEL")
    diagnostic(content, "EXCEL_ARCHIVE", archive_limits=ArchiveLimits(entries=2))


def make_excel_session(excel_parser=parse_excel):
    owner = "excel-owner"
    originals = SessionResources(owner)
    selection = DatasetSelection(
        owner,
        originals,
        {SourceFormat.EXCEL: inspect_excel, SourceFormat.DELIMITED: inspect_delimited},
        UploadLimits(),
    )
    service = DatasetIngestion(owner, selection, originals, parse_delimited, excel_parser)
    return owner, originals, selection, service


def test_cross_format_lifecycle_recovery_and_owner_cleanup(workbook_bytes):
    owner, originals, selection, service = make_excel_session()
    book = sheet(workbook_bytes(), header() + f'<row r="2">{CACHELESS}</row>')
    selection.submit(Side.SOURCE, SourceFormat.EXCEL, "input.xlsx", book)
    selection.submit(Side.TARGET, SourceFormat.DELIMITED, "target.csv", b"first\nsecond\n")
    assert isinstance(service.get(Side.SOURCE).draft, ExcelSettings)
    assert service.get(Side.SOURCE).attempt is None
    wrong_format = DelimitedSettings(delimiter_method=DelimiterMethod.MANUAL)
    with pytest.raises(IngestionError, match="selected format"):
        service.set_draft(Side.SOURCE, wrong_format)
    service.set_draft(Side.TARGET, wrong_format)
    assert service.ingest(Side.TARGET).status is AttemptStatus.SUCCEEDED
    target = service.get(Side.TARGET).dataset
    failure = service.ingest(Side.SOURCE)
    assert (
        failure.status is AttemptStatus.FAILED
        and failure.diagnostic.code == "MISSING_FORMULA_CACHE"
    )
    assert service.retry(Side.SOURCE).diagnostic.code == "MISSING_FORMULA_CACHE"
    assert originals.read(owner, selection.get(Side.SOURCE).upload.handle) is book
    service.set_draft(Side.SOURCE, ExcelSettings(formula_mode=FormulaMode.FORMULA_TEXT))
    actual = service.apply_and_reingest(Side.SOURCE)
    assert actual.status is AttemptStatus.SUCCEEDED and service.ready
    assert service.get(Side.TARGET).dataset is target
    assert actual.identity.version != failure.identity.version
    assert actual.identity.applied_revision == failure.identity.applied_revision + 1
    selection.remove(Side.SOURCE)
    assert not service.ready and originals.size_bytes == len(b"first\nsecond\n")


def test_switching_excel_sheet_fences_inflight_completion(workbook_bytes):
    started = Event()
    release = Event()

    def slow(content, descriptor, settings):
        actual = parse_excel(content, descriptor, settings)
        started.set()
        if not release.wait(5):
            raise RuntimeError("Test worker release timed out")
        return actual

    _, _, selection, service = make_excel_session(slow)
    content = sheet(workbook_bytes(layout="mixed"), header())
    selection.submit(Side.SOURCE, SourceFormat.EXCEL, "input.xlsx", content)
    revision = selection.get(Side.SOURCE).revision
    selection.choose_worksheet(Side.SOURCE, revision, MAIN_SHEET)
    with ThreadPoolExecutor(max_workers=1) as executor:
        pending = executor.submit(service.ingest, Side.SOURCE)
        try:
            assert started.wait(5)
            selection.choose_worksheet(Side.SOURCE, revision, "Archive")
            assert service.get(Side.SOURCE).dataset is None
        finally:
            release.set()
        attempt = pending.result(5)
    assert attempt.status is AttemptStatus.SUPERSEDED
    assert attempt.identity.worksheet == MAIN_SHEET
    assert service.get(Side.SOURCE).attempt is None


@pytest.mark.parametrize("field", ["header_row", "footer_rows"])
def test_unsupported_positional_types_are_diagnosed(workbook_bytes, field):
    content = sheet(workbook_bytes(), header())
    settings = replace(ExcelSettings(), **{field: True})
    diagnostic(
        content, "INVALID_HEADER" if field == "header_row" else "INVALID_FOOTER", settings=settings
    )
