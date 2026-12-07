from collections.abc import Callable
from io import BytesIO

import pytest
from openpyxl import Workbook


@pytest.fixture
def workbook_bytes() -> Callable[..., bytes]:
    def create(*, layout: str = "single") -> bytes:
        with BytesIO() as stream:
            workbook = Workbook()
            if layout == "chart_only":
                workbook.remove(workbook.active)
                workbook.create_chartsheet("Chart only")
            else:
                workbook.active.title = "Visible Sheet"
                workbook.active["A1"] = "=1+1"
                if layout == "mixed":
                    workbook.create_sheet("Archive").sheet_state = "hidden"
                    workbook.create_chartsheet("Chart")
                    workbook.create_sheet("Référence").sheet_state = "veryHidden"
                if layout == "sole_hidden":
                    workbook.active.sheet_state = "veryHidden"
                    workbook.create_chartsheet("Chart")
            workbook.save(stream)
            workbook.close()
            return stream.getvalue()

    return create
