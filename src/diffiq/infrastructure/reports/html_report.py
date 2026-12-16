"""Write a self-contained, read-only HTML report with a versioned data payload."""

from base64 import b64encode
from functools import lru_cache
from hashlib import sha256
from importlib.resources import files

from jinja2 import Environment, StrictUndefined

from diffiq.infrastructure.reports.encoding import MIB, invalid, reserve
from diffiq.infrastructure.reports.json_report import validate_document, write_document
from diffiq.services.export_projection import ReportPreview
from diffiq.services.export_service import Artifact, ArtifactSink, ReportInput, WriterEstimate
from diffiq.services.export_settings import ReportFormat, ReportSection

_DATA_SLOT = "<!--DIFFIQ_REPORT_DATA-->"
_SCRIPT_ESCAPES = str.maketrans(
    {"<": r"\u003c", ">": r"\u003e", "&": r"\u0026", "\u2028": r"\u2028", "\u2029": r"\u2029"}
)


def _hash(source: str) -> str:
    return b64encode(sha256(source.encode("utf-8")).digest()).decode("ascii")


@lru_cache(maxsize=1)
def _shell() -> tuple[bytes, bytes]:
    assets = files(__package__).joinpath("standalone")
    script = assets.joinpath("report.js").read_text(encoding="utf-8")
    style = assets.joinpath("report.css").read_text(encoding="utf-8")
    template = Environment(autoescape=True, undefined=StrictUndefined).from_string(
        assets.joinpath("report.html").read_text(encoding="utf-8")
    )
    prefix, suffix = template.render(
        script=script, style=style, script_hash=_hash(script), style_hash=_hash(style)
    ).split(_DATA_SLOT)
    return prefix.encode("utf-8"), suffix.encode("utf-8")


class HtmlReportWriter:
    format = ReportFormat.HTML

    def estimate(self, preview: ReportPreview) -> WriterEstimate:
        return reserve(1, working=40 * MIB)

    def write(
        self, report: ReportInput, sink: ArtifactSink
    ) -> tuple[tuple[ReportSection, int, int], ...]:
        prefix, suffix = _shell()
        with sink.file(report.filename) as emit:
            emit(prefix)

            def out(value: str) -> None:
                # Only the inert data block accepts report text. Escape every
                # HTML-significant character and both JavaScript separators.
                sink.check_working_bytes(12 * MIB + len(value) * 24)
                for start in range(0, len(value), 16384):
                    emit(value[start : start + 16384].translate(_SCRIPT_ESCAPES).encode("utf-8"))

            counts = write_document(report, out)
            emit(suffix)
        return counts

    def validate(self, report: ReportInput, artifacts: tuple[tuple[Artifact, bytes], ...]) -> None:
        if len(artifacts) != 1 or artifacts[0][0].name != report.filename:
            raise invalid()
        data = artifacts[0][1]
        prefix, suffix = _shell()
        if not data.startswith(prefix) or not data.endswith(suffix):
            raise invalid()
        payload = memoryview(data)[len(prefix) : -len(suffix)]
        document = str(payload, "utf-8")
        if any(character in document for character in "<>&\u2028\u2029"):
            raise invalid()
        validate_document(report, document)
