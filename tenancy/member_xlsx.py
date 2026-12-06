"""Small, bounded XLSX writer for member-list exports, with no formula cells."""
from io import BytesIO
import re
from xml.etree import ElementTree as ET
from zipfile import ZipFile, ZIP_DEFLATED

NS = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
PKG = "http://schemas.openxmlformats.org/package/2006/relationships"
CT = "http://schemas.openxmlformats.org/package/2006/content-types"
INVALID_XML = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff\ufffe\uffff]")
ET.register_namespace("", NS)
ET.register_namespace("r", REL)


def tag(name):
    return f"{{{NS}}}{name}"


def xml(element):
    return ET.tostring(element, encoding="utf-8", xml_declaration=True)


def worksheet(rows):
    root = ET.Element(tag("worksheet"))
    sheet = ET.SubElement(root, tag("sheetData"))
    for index, values in enumerate(rows, 1):
        row = ET.SubElement(sheet, tag("row"), r=str(index))
        for col, value in enumerate(values):
            if value is None:
                continue
            # Our fixed projection is shorter than 26 columns.
            cell = ET.SubElement(row, tag("c"), r=f"{chr(65+col)}{index}")
            if type(value) is int:
                ET.SubElement(cell, tag("v")).text = str(value)
            else:
                # Explicit inline string, never an executable formula even if
                # the text begins with =, +, -, @, whitespace or a tab.
                cell.set("t", "inlineStr")
                text = ET.SubElement(ET.SubElement(cell, tag("is")), tag("t"))
                text.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
                text.text = INVALID_XML.sub("\ufffd", str(value))
    return xml(root)


def member_workbook(columns, rows, metadata, *, sheet_name="Tín Hữu"):
    content = ET.Element("Types", xmlns=CT)
    ET.SubElement(content, "Default", Extension="rels", ContentType="application/vnd.openxmlformats-package.relationships+xml")
    ET.SubElement(content, "Default", Extension="xml", ContentType="application/xml")
    ET.SubElement(content, "Override", PartName="/xl/workbook.xml",
                  ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml")
    book = ET.Element(tag("workbook"))
    sheets = ET.SubElement(book, tag("sheets"))
    package = ET.Element("Relationships", xmlns=PKG)
    ET.SubElement(package, "Relationship", Id="rId1", Type=REL+"/officeDocument", Target="xl/workbook.xml")
    bookrels = ET.Element("Relationships", xmlns=PKG)
    for i, name in enumerate((sheet_name, "Thông tin"), 1):
        ET.SubElement(sheets, tag("sheet"), {"name":name, "sheetId":str(i), f"{{{REL}}}id":f"rId{i}"})
        ET.SubElement(bookrels, "Relationship", Id=f"rId{i}", Type=REL+"/worksheet", Target=f"worksheets/sheet{i}.xml")
        ET.SubElement(content, "Override", PartName=f"/xl/worksheets/sheet{i}.xml",
                      ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml")
    output = BytesIO()
    with ZipFile(output, "w", compression=ZIP_DEFLATED) as archive:
        archive.writestr("[Content_Types].xml", xml(content))
        archive.writestr("_rels/.rels", xml(package))
        archive.writestr("xl/workbook.xml", xml(book))
        archive.writestr("xl/_rels/workbook.xml.rels", xml(bookrels))
        archive.writestr("xl/worksheets/sheet1.xml", worksheet(
            [[label for _, label in columns]] + [[row.get(key) for key, _ in columns] for row in rows]))
        archive.writestr("xl/worksheets/sheet2.xml", worksheet(metadata))
    return output.getvalue()
