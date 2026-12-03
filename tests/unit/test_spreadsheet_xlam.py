"""防止写入版本时丢失 Excel 核心属性中使用的命名空间。"""

from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from zipfile import ZipFile

spec = spec_from_file_location("spreadsheet_xlam", Path(__file__).resolve().parents[2] / "tools/build/spreadsheet_xlam.py")
xlam = module_from_spec(spec)
spec.loader.exec_module(xlam)


def test_xlam_core_properties_preserve_date_type(tmp_path):
    output = tmp_path / "EGASP.xlam"
    with ZipFile(output, "w") as bundle:
        bundle.writestr("docProps/core.xml", """
<cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties"
 xmlns:dcterms="http://purl.org/dc/terms/" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">
 <dcterms:created xsi:type="dcterms:W3CDTF">2026-08-02T06:19:41Z</dcterms:created>
</cp:coreProperties>
""")
    xlam.add_ribbon(output, "0.3.4")
    with ZipFile(output) as bundle:
        data = bundle.read("docProps/core.xml")
        assert b'xmlns:dcterms="http://purl.org/dc/terms/"' in data
        assert b'<dcterms:created xsi:type="dcterms:W3CDTF">' in data
        assert b"EGASP build 0.3.4" in data
