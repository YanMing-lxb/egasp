"""防止写入版本时丢失 Excel 核心属性中使用的命名空间，并约束 ZIP 时间戳。"""

import hashlib
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from zipfile import ZipFile

spec = spec_from_file_location(
    "spreadsheet_xlam", Path(__file__).resolve().parents[2] / "tools/build/spreadsheet_xlam.py"
)
xlam = module_from_spec(spec)
spec.loader.exec_module(xlam)


def test_xlam_core_properties_preserve_date_type(tmp_path):
    output = tmp_path / "EGASP.xlam"
    with ZipFile(output, "w") as bundle:
        bundle.writestr(
            "docProps/core.xml",
            """
<cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties"
 xmlns:dcterms="http://purl.org/dc/terms/" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">
 <dcterms:created xsi:type="dcterms:W3CDTF">2026-08-02T06:19:41Z</dcterms:created>
</cp:coreProperties>
""",
        )
    xlam.add_ribbon(output, "0.3.4")
    with ZipFile(output) as bundle:
        data = bundle.read("docProps/core.xml")
        assert b'xmlns:dcterms="http://purl.org/dc/terms/"' in data
        assert b'<dcterms:created xsi:type="dcterms:W3CDTF">' in data
        assert b"EGASP build 0.3.4" in data


def test_add_ribbon_is_byte_reproducible(tmp_path):
    source = tmp_path / "EGASP.xlam"
    with ZipFile(source, "w") as bundle:
        bundle.writestr(
            "docProps/core.xml",
            '<cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" '
            'xmlns:dcterms="http://purl.org/dc/terms/" '
            'xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">'
            '<dcterms:created xsi:type="dcterms:W3CDTF">2026-08-02T06:19:41Z</dcterms:created>'
            "</cp:coreProperties>",
        )
    first = tmp_path / "first.xlam"
    second = tmp_path / "second.xlam"
    first.write_bytes(source.read_bytes())
    second.write_bytes(source.read_bytes())

    xlam.add_ribbon(first, "0.4.2")
    xlam.add_ribbon(second, "0.4.2")

    assert hashlib.sha256(first.read_bytes()).hexdigest() == hashlib.sha256(second.read_bytes()).hexdigest()
    with ZipFile(first) as bundle:
        assert "customUI/customUI14.xml" in bundle.namelist()
        assert all(info.date_time == xlam.FIXED_ZIP_TIME for info in bundle.infolist())


def test_build_xlam_is_byte_reproducible(tmp_path):
    hashes = []
    for index in range(2):
        output = tmp_path / str(index) / "EGASP.xlam"
        output.parent.mkdir()
        xlam.build_xlam(output)
        hashes.append(hashlib.sha256(output.read_bytes()).hexdigest())

    assert hashes[0] == hashes[1]
    with ZipFile(tmp_path / "0" / "EGASP.xlam") as bundle:
        assert "customUI/customUI14.xml" in bundle.namelist()
        assert "xl/vbaProject.bin" in bundle.namelist()
