"""Headless delimited adapter coverage for R02 and Decisions 39–40."""

import codecs
from dataclasses import replace
from uuid import uuid4

import polars as pl
import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from diffiq.domain.dataset import DatasetIdentity
from diffiq.domain.sources import Side, SourceFormat
from diffiq.ingestion.delimited import inspect_delimited
from diffiq.ingestion.delimited_parser import parse_delimited
from diffiq.services.dataset_selection import SelectionError
from diffiq.services.ingestion_contracts import (
    DelimitedSettings,
    DelimiterMethod,
    Encoding,
    IngestionError,
    IngestionLimits,
)

MANUAL = DelimitedSettings(delimiter_method=DelimiterMethod.MANUAL, delimiter=",")
TINY_CHUNKS = IngestionLimits(decode_chunk_bytes=1, batch_rows=1)
MULTILINGUAL = "name,value\r\ncafé,漢字 😀\r\n"


def parse(content, settings=MANUAL, *, limits=TINY_CHUNKS):
    identity = DatasetIdentity(
        uuid4(),
        Side.SOURCE,
        SourceFormat.DELIMITED,
        "fixture",
        "digest",
        "synthetic.dat",
        len(content),
        1,
        1,
        None,
    )
    return parse_delimited(content, identity, settings, limits=limits)


@pytest.mark.parametrize(
    ("encoding", "marker", "codec", "text"),
    [
        (Encoding.UTF8, b"", "utf-8", MULTILINGUAL),
        (Encoding.UTF8_BOM, codecs.BOM_UTF8, "utf-8", MULTILINGUAL),
        (Encoding.UTF16_LE, codecs.BOM_UTF16_LE, "utf-16-le", MULTILINGUAL),
        (Encoding.UTF16_BE, codecs.BOM_UTF16_BE, "utf-16-be", MULTILINGUAL),
        (Encoding.UTF32_LE, codecs.BOM_UTF32_LE, "utf-32-le", MULTILINGUAL),
        (Encoding.UTF32_BE, codecs.BOM_UTF32_BE, "utf-32-be", MULTILINGUAL),
        (Encoding.WINDOWS_1252, b"", "cp1252", "name,value\ncafé,€\n"),
        (Encoding.ISO_8859_1, b"", "iso8859-1", "name,value\ncafé,ñ\n"),
        (Encoding.ASCII, b"", "ascii", "name,value\nalpha,123\n"),
    ],
)
def test_curated_encodings_preserve_text(encoding, marker, codec, text):
    blob = marker + text.encode(codec)
    assert inspect_delimited(blob) == ()
    explicit = parse(blob, replace(MANUAL, encoding=encoding))
    assert explicit.effective_settings.encoding == encoding
    assert explicit.effective_settings.byte_order_mark == (encoding if marker else None)
    assert explicit.values.rows() == [tuple(text.splitlines()[1].split(","))]
    if marker:
        automatic = parse(blob)
        assert automatic.values.equals(explicit.values)
        assert [w.code for w in automatic.warnings] == ["BOM_ENCODING"]
        assert automatic.effective_settings.byte_order_mark == encoding


@pytest.mark.parametrize(
    "encoding", [Encoding.UTF16_LE, Encoding.UTF16_BE, Encoding.UTF32_LE, Encoding.UTF32_BE]
)
def test_non_ascii_bomless_wide_candidates_reach_explicit_decoding(encoding):
    blob = MULTILINGUAL.encode(encoding)
    assert inspect_delimited(blob) == ()
    assert parse(blob, replace(MANUAL, encoding=encoding)).values.rows() == [("café", "漢字 😀")]


@pytest.mark.parametrize(
    "binary",
    [
        b"PK\x03\x04\x00sample",
        b"%PDF-1.7\n",
        b"\x7fELF\x02\x01\x01\x00",
        b"\x89PNG\r\n\x1a\n",
        b"\x00\x81\xfe\x02\x00\xff",
    ],
)
def test_r01_retains_binary_rejection(binary):
    with pytest.raises(SelectionError, match="binary"):
        inspect_delimited(binary)


@pytest.mark.parametrize(
    ("data", "encoding", "code", "fragment"),
    [
        (b"a,b\n1,\xff\n", None, "INVALID_ENCODING", "byte 7"),
        (b"a,\xe2\x82", None, "INVALID_ENCODING", "byte 3"),
        (b"\xff\xfea\x00\x7f", None, "INVALID_ENCODING", "byte 5"),
        (codecs.BOM_UTF32_LE + b"a\x00\x00", None, "INVALID_ENCODING", "byte 5"),
        (
            codecs.BOM_UTF32_LE + "a,b\nc,d\n".encode("utf-32-le"),
            Encoding.UTF16_LE,
            "BOM_CONFLICT",
            "utf-32-le",
        ),
    ],
)
def test_encoding_failures_never_fall_back(data, encoding, code, fragment):
    with pytest.raises(IngestionError) as failure:
        parse(data, replace(MANUAL, encoding=encoding))
    assert failure.value.diagnostic.code == code
    assert fragment in failure.value.diagnostic.message


@pytest.mark.parametrize("encoding", list(Encoding))
def test_decoded_nul_reports_actual_line_even_in_quoted_or_excluded_content(encoding):
    text = 'header,value\r\nx,"first\r\nsecond\x00tail"\r\n'
    with pytest.raises(IngestionError) as result:
        parse(text.encode(encoding), replace(MANUAL, encoding=encoding, footer_rows=1))
    diag = result.value.diagnostic
    assert diag.code == "DECODED_NUL"
    assert "physical line 3" in diag.message
    assert diag.location.record == 2
    assert diag.location.line_start == 2
    assert diag.location.line_end is None


def test_delimited_parser_also_rejects_recognized_binary_signatures():
    with pytest.raises(IngestionError) as result:
        parse(b"%PDF-1.7\n", replace(MANUAL, delimiter=None))
    assert result.value.diagnostic.code == "BINARY_FORMAT"


@pytest.mark.parametrize("separator", [",", "\t", "|", ";"])
def test_auto_detects_supported_common_dialects_from_logical_records(separator):
    text = f'name{separator}value\r\nalpha{separator}"two\r\nlines"\r\nlast{separator}1\r\n'
    dataset = parse(text.encode(), DelimitedSettings())
    assert dataset.effective_settings.delimiter == separator
    assert dataset.effective_settings.detected_delimiter == separator
    assert dataset.effective_settings.detection_reliable
    assert dataset.values.rows() == [("alpha", "two\r\nlines"), ("last", "1")]
    assert dataset.lineage.select("original_record", "line_start", "line_end").rows() == [
        (2, 2, 3),
        (3, 4, 4),
    ]


@pytest.mark.parametrize("data", [b"a,b;c\n1,2;3\n", b"a,b\n", b"single\n"])
def test_inconclusive_or_ambiguous_detection_requires_review(data):
    with pytest.raises(IngestionError) as error:
        parse(data, DelimitedSettings())
    assert error.value.diagnostic.code == "DELIMITER_REVIEW"


def test_manual_custom_and_none_override_automatic_evidence():
    data = b"a,b;c\n1,2;3\n"
    ds = parse(data, replace(MANUAL, delimiter=";"))
    assert ds.effective_settings.detected_delimiter is None
    assert ds.effective_settings.delimiter_method is DelimiterMethod.MANUAL
    assert ds.values.rows() == [("1,2", "3")]
    custom = parse("a§b\n1§2\n".encode(), replace(MANUAL, delimiter="§"))
    assert custom.values.rows() == [("1", "2")]
    single = parse(b"a,b\n1,2\n", replace(MANUAL, delimiter=None))
    assert single.effective_settings.detected_delimiter == ","
    assert single.effective_settings.delimiter is None
    assert single.values.rows() == [("1,2",)]
    automatic_single = parse(b"header\nalpha\nbeta\n", DelimitedSettings())
    assert automatic_single.effective_settings.detection_reliable
    assert automatic_single.values.rows() == [("alpha",), ("beta",)]


def test_detection_cannot_bypass_malformed_records_after_sample():
    data = b"a,b\n1,2\n3,4\nx,y,z\n"
    with pytest.raises(IngestionError) as failure:
        parse(data, DelimitedSettings(), limits=IngestionLimits(detection_records=3))
    diag = failure.value.diagnostic
    assert (diag.code, diag.expected_fields, diag.actual_fields) == ("RECORD_WIDTH", 2, 3)
    assert (diag.location.record, diag.location.line_start, diag.location.line_end) == (4, 4, 4)


@pytest.mark.parametrize(
    ("text", "options", "expected"),
    [
        ('a,b\nx,"a""b"\n', MANUAL, ("x", 'a"b')),
        ("a,b\nx,~a,b~\n", replace(MANUAL, quote="~"), ("x", "a,b")),
        ('a,b\nx,"a\\"b"\n', replace(MANUAL, escape="\\", double_quote=False), ("x", 'a"b')),
        ('a,b\nx,a"b\n', replace(MANUAL, quote=None), ("x", 'a"b')),
        ("a,b\nx,a\\,b\n", replace(MANUAL, escape="\\"), ("x", "a,b")),
        ("a,b\nx,\\\ny\n", replace(MANUAL, escape="\\"), ("x", "\ny")),
        ("a,b\nx,\n", MANUAL, ("x", None)),
    ],
)
def test_grammar_preserves_values(text, options, expected):
    assert parse(text.encode(), options).values.rows() == [expected]


@pytest.mark.parametrize(
    ("data", "options", "code"),
    [
        (b'a,b\nx,"unterminated', MANUAL, "UNCLOSED_QUOTE"),
        (b'a,b\nx,b"are\n', MANUAL, "INVALID_QUOTE"),
        (b'a,b\nx,"a"z\n', MANUAL, "INVALID_QUOTE"),
        (b'a,b\nx,"a""b"\n', replace(MANUAL, double_quote=False), "INVALID_QUOTE"),
        (b'a,b\nx,"a\\q"\n', replace(MANUAL, escape="\\"), "INVALID_ESCAPE"),
        (b"a,b\nx,a\\", replace(MANUAL, escape="\\"), "INVALID_ESCAPE"),
        (b"a,b\nx\n", MANUAL, "RECORD_WIDTH"),
        (b"a,b\nx,a,b\n", MANUAL, "RECORD_WIDTH"),
        (b'a,b\nx,y\n"footer', replace(MANUAL, footer_rows=1), "UNCLOSED_QUOTE"),
        (b'title"x\na,b\nx,y\n', replace(MANUAL, header_row=2), "INVALID_QUOTE"),
        (b"a,b\n", replace(MANUAL, header_row=2), "HEADER_NOT_FOUND"),
        (b"a,b\n", replace(MANUAL, footer_rows=1), "FOOTER_NOT_FOUND"),
        (b"a,b\n", replace(MANUAL, delimiter='"'), "INVALID_DIALECT"),
        (b"a,b\n", replace(MANUAL, header_row=0), "INVALID_ROW_SCOPE"),
    ],
)
def test_invalid_records_and_settings_are_blocking(data, options, code):
    with pytest.raises(IngestionError) as failure:
        parse(data, options)
    assert failure.value.diagnostic.code == code


def test_original_text_and_true_null_are_not_normalized():
    ds = parse(b'a,b,c,d,e,f,g,h\n00123,"",, ,N/A,NaN,false,2026-12-08\nx,y,z,1,2,3,NULL,1.3e7\n')
    assert ds.values.rows() == [
        ("00123", "", None, " ", "N/A", "NaN", "false", "2026-12-08"),
        ("x", "y", "z", "1", "2", "3", "NULL", "1.3e7"),
    ]
    assert ds.values.dtypes == [pl.String] * 8


@pytest.mark.parametrize("ending", ["\r", "\n", "\r\n"])
def test_positional_scope_and_decision_39_distinguish_blank_records(ending):
    text = ending.join(
        [
            "title",
            "",
            "a,b",
            "",
            ",",
            'x,"' + ending + '"',
            '"", ',
            "summary",
            "",
            "",
        ]
    )
    settings = replace(MANUAL, header_row=3, footer_rows=2, ignore_empty_rows=False)
    all_rows = parse(text.encode(), settings)
    assert all_rows.values.rows() == [(None, None), (None, None), ("x", ending), ("", " ")]
    assert all_rows.lineage.rows() == [
        (4, 4, 4, 4, 1, True),
        (5, 5, 5, 5, 2, False),
        (6, 6, 6, 7, 3, False),
        (7, 7, 8, 8, 4, False),
    ]
    filtered = parse(text.encode(), replace(settings, ignore_empty_rows=True))
    assert filtered.values.rows() == [("x", ending), ("", " ")]
    assert filtered.lineage["record_id"].to_list() == [6, 7]


def test_keep_leading_blank_records_only_when_usable_width_is_established():
    options = replace(MANUAL, header_row=None, ignore_empty_rows=False)
    data = parse(b"\n\r\n42,thing\n\n", options)
    assert data.values.rows() == [(None, None), (None, None), ("42", "thing"), (None, None)]
    assert data.lineage["physically_blank"].to_list() == [True, True, False, True]
    for text in (b"\n\n", b",\n\n"):
        with pytest.raises(IngestionError, match="no usable"):
            parse(text, options)


def test_column_identity_survives_duplicate_and_generated_labels():
    result = parse(b"column_3,,\n,,kept\n")
    assert [(c.position, c.label, c.original_label, c.generated) for c in result.columns] == [
        (1, "column_3", "column_3", False),
        (3, "column_3", None, True),
    ]
    assert result.values.columns == ["column_1", "column_3"]
    assert result.values.rows() == [(None, "kept")]
    assert [w.code for w in result.warnings] == ["AMBIGUOUS_COLUMNS"]
    assert [c.label for c in parse(b"dup,dup\n1,2\n").columns] == ["dup", "dup"]


def test_header_only_dataset_has_schema_and_warning():
    result = parse(b"a,b\n")
    assert result.values.shape == (0, 2)
    assert result.values.dtypes == [pl.String, pl.String]
    assert result.lineage.height == 0
    assert [w.code for w in result.warnings] == ["HEADER_ONLY"]


@pytest.mark.parametrize(
    ("data", "options", "bounds", "error"),
    [
        (b"a\n1234\n", replace(MANUAL, delimiter=None), {"field_characters": 3}, "FIELD_LIMIT"),
        (b"a,b\n123,456\n", MANUAL, {"record_characters": 6}, "RECORD_LIMIT"),
        (b"a,b,c\n", MANUAL, {"columns": 2}, "COLUMN_LIMIT"),
        (b"a,b\n1,2\n3,4\n", MANUAL, {"rows": 1}, "DATASET_LIMIT"),
        (b"a,b\n1,2\n3,4\n", MANUAL, {"cells": 3}, "DATASET_LIMIT"),
        (b"a,b\n\n1,2\n", MANUAL, {"scan_records": 2}, "SCAN_LIMIT"),
        (b"a,b\n,\n,\n", MANUAL, {"scan_cells": 5}, "SCAN_CELL_LIMIT"),
        (
            b"a,b\nwide,footer\n",
            replace(MANUAL, footer_rows=1),
            {"footer_characters": 5},
            "FOOTER_LIMIT",
        ),
        (b"a,b\n1,2\n3,4\n", replace(MANUAL, footer_rows=2), {"footer_cells": 3}, "FOOTER_LIMIT"),
    ],
)
def test_provisional_bounds_reject_without_publishing(data, options, bounds, error):
    with pytest.raises(IngestionError) as failure:
        parse(data, options, limits=IngestionLimits(**bounds))
    assert failure.value.diagnostic.code == error


def test_detection_budget_never_treats_cut_record_as_complete():
    limits = IngestionLimits(detection_characters=8, decode_chunk_bytes=1)
    with pytest.raises(IngestionError) as failure:
        parse(b'a,b\nx,"long\nquoted"\nlast,value\n', DelimitedSettings(), limits=limits)
    assert failure.value.diagnostic.code == "DELIMITER_REVIEW"


@settings(max_examples=30, deadline=None)
@given(
    st.lists(
        st.tuples(
            st.one_of(st.none(), st.text(alphabet='ab,ü漢\n\r" \t', max_size=12)),
            st.one_of(st.none(), st.text(alphabet='cd,é😀\n\r" \t', max_size=12)),
        ),
        min_size=1,
        max_size=8,
    ),
    st.sampled_from(["\r\n", "\n", "\r"]),
    st.integers(min_value=1, max_value=40),
)
def test_explicit_quote_oracle_is_invariant_across_byte_and_frame_chunks(rows, ending, chunk):
    # The oracle encodes every string explicitly, including empty strings.
    def encoded_field(value):
        return "" if value is None else '"' + value.replace('"', '""') + '"'

    serialized = (
        "a,b" + ending + ending.join(",".join(map(encoded_field, row)) for row in rows) + ending
    )
    options = replace(MANUAL, ignore_empty_rows=False, encoding=Encoding.UTF16_BE)
    content = serialized.encode("utf-16-be")
    reference = parse(content, options, limits=IngestionLimits())
    chunked = parse(
        content, options, limits=IngestionLimits(decode_chunk_bytes=chunk, batch_rows=1)
    )
    assert reference.values.rows() == rows
    assert chunked.values.equals(reference.values)
    assert chunked.lineage.equals(reference.lineage)


def test_automatic_detection_keeps_decoded_nul_diagnostic_when_width_is_unknown():
    with pytest.raises(IngestionError) as failure:
        parse(b"title\r\n\x00\n", DelimitedSettings())
    assert failure.value.diagnostic.code == "DECODED_NUL"
    assert "physical line 2" in failure.value.diagnostic.message
    assert failure.value.diagnostic.location is None


def test_nul_after_the_detection_prefix_still_blocks_publication():
    data = b"a,b\n1,2\n3,4\n5,\x00\n"
    limits = IngestionLimits(detection_characters=12, decode_chunk_bytes=3)
    with pytest.raises(IngestionError) as failure:
        parse(data, DelimitedSettings(), limits=limits)
    assert failure.value.diagnostic.code == "DECODED_NUL"
    assert failure.value.diagnostic.location.record == 4


def test_retained_blank_lines_inside_quotes_are_content_under_default_removal():
    data = b'a,b\r\nx,"one\r\n\r\nthree"\r\n'
    dataset = parse(data)
    assert dataset.values.rows() == [("x", "one\r\n\r\nthree")]
    assert dataset.lineage.rows() == [(2, 2, 2, 4, 1, False)]
