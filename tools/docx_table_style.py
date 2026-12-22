"""Thêm lại định dạng bảng của nhóm vào .docx do pandoc xuất ra (HTA-61, docs/AGENTS.md mục 1).

pandoc --reference-doc chỉ lấy kiểu chữ và kiểu đoạn từ tệp mẫu, không giữ viền bảng và màu
hàng tiêu đề vốn được đặt trực tiếp trên từng bảng. Tệp này đặt lại đúng định dạng đang có
trong các bản Word của nhóm: viền 5B7C9D/AFC2D4, lề ô 60/100, hàng đầu nền 1A3A5C chữ trắng đậm.

Word chỉ đọc các thẻ con của ``tblPr``, ``tcPr``, ``rPr`` khi chúng đứng đúng thứ tự trong lược đồ
WordprocessingML (ISO/IEC 29500, wml.xsd); thẻ sai chỗ bị bỏ qua mà không báo gì. Bản đầu của
script chèn viền lên đầu ``tblPr``, trước ``tblStyle``, nên Word không hiện viền (Đô phát hiện ở
PR #35); pandoc cũng tự đặt ``jc`` sau ``tblLook``. Vì vậy mỗi thẻ được xóa bản cũ, chèn lại, rồi
các thẻ con được xếp đúng thứ tự theo danh sách bên dưới; chạy lại trên tệp đã xuất trước đây
cũng sửa được.

Chỉ dùng thư viện chuẩn của Python, để máy thành viên nào cũng chạy được.

Dùng: python tools/docx_table_style.py <tệp.docx> [<tệp.docx> ...]   (ghi đè tại chỗ, chạy lại không sao)
"""
import re
import shutil
import sys
import tempfile
import zipfile
from xml.dom import minidom

W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"

# Thứ tự thẻ con lấy từ wml.xsd: CT_TblPrBase, CT_TcPrBase (+ phần đuôi của CT_TcPr), EG_RPrBase.
TBL_PR_ORDER = ["tblStyle", "tblpPr", "tblOverlap", "bidiVisual", "tblStyleRowBandSize",
                "tblStyleColBandSize", "tblW", "jc", "tblCellSpacing", "tblInd", "tblBorders", "shd",
                "tblLayout", "tblCellMar", "tblLook", "tblCaption", "tblDescription", "tblPrChange"]
TC_PR_ORDER = ["cnfStyle", "tcW", "gridSpan", "hMerge", "vMerge", "tcBorders", "shd", "noWrap",
               "tcMar", "textDirection", "tcFitText", "vAlign", "hideMark", "headers", "cellIns",
               "cellDel", "cellMerge", "tcPrChange"]
R_PR_ORDER = ["rStyle", "rFonts", "b", "bCs", "i", "iCs", "caps", "smallCaps", "strike", "dstrike",
              "outline", "shadow", "emboss", "imprint", "noProof", "snapToGrid", "vanish", "webHidden",
              "color", "spacing", "w", "kern", "position", "sz", "szCs", "highlight", "u", "effect",
              "bdr", "shd", "fitText", "vertAlign", "rtl", "cs", "em", "lang", "eastAsianLayout",
              "specVanish", "oMath", "rPrChange"]

BORDERS = ('<w:tblBorders><w:top w:val="single" w:sz="8" w:space="0" w:color="5B7C9D"/>'
           '<w:left w:val="single" w:sz="8" w:space="0" w:color="5B7C9D"/>'
           '<w:bottom w:val="single" w:sz="8" w:space="0" w:color="5B7C9D"/>'
           '<w:right w:val="single" w:sz="8" w:space="0" w:color="5B7C9D"/>'
           '<w:insideH w:val="single" w:sz="4" w:space="0" w:color="AFC2D4"/>'
           '<w:insideV w:val="single" w:sz="4" w:space="0" w:color="AFC2D4"/></w:tblBorders>')
CELL_MARGINS = ('<w:tblCellMar><w:top w:w="60" w:type="dxa"/><w:left w:w="100" w:type="dxa"/>'
                '<w:bottom w:w="60" w:type="dxa"/><w:right w:w="100" w:type="dxa"/></w:tblCellMar>')
HEAD_SHD = '<w:shd w:val="clear" w:color="auto" w:fill="1A3A5C"/>'
HEAD_BOLD = '<w:b/>'
HEAD_COLOR = '<w:color w:val="FFFFFF"/>'


def _fragment(doc, xml: str):
    """Dựng một phần tử từ chuỗi XML, đưa vào tài liệu đang sửa."""
    wrapper = minidom.parseString(f'<x xmlns:w="{W}">{xml}</x>')
    return doc.importNode(wrapper.documentElement.firstChild, True)


def _children(parent, name=None):
    return [c for c in parent.childNodes
            if c.nodeType == c.ELEMENT_NODE and c.namespaceURI == W and (name is None or c.localName == name)]


def _first_child(doc, parent, name):
    """Thẻ ``name`` phải là con đầu của ``parent`` (tblPr của tbl, tcPr của tc, rPr của r)."""
    found = _children(parent, name)
    if found:
        return found[0]
    node = doc.createElementNS(W, "w:" + name)
    parent.insertBefore(node, parent.firstChild)
    return node


def _put(parent, node, order):
    """Xóa thẻ cùng tên, thêm ``node``, rồi xếp lại mọi thẻ con theo ``order``.

    Xếp lại cả các thẻ có sẵn vì pandoc tự đặt ``jc`` sau ``tblLook``, cũng sai lược đồ.
    """
    for old in _children(parent, node.localName):
        parent.removeChild(old)
    parent.appendChild(node)
    known = [c for c in _children(parent) if c.localName in order]
    for child in known:
        parent.removeChild(child)
    # Thẻ lạ (nếu có) giữ chỗ cũ; thẻ đã biết đặt lên trước, đúng thứ tự lược đồ.
    anchor = parent.firstChild
    for child in sorted(known, key=lambda c: order.index(c.localName)):
        parent.insertBefore(child, anchor)


def _style_table(doc, tbl) -> None:
    tbl_pr = _first_child(doc, tbl, "tblPr")
    _put(tbl_pr, _fragment(doc, BORDERS), TBL_PR_ORDER)
    _put(tbl_pr, _fragment(doc, CELL_MARGINS), TBL_PR_ORDER)
    rows = _children(tbl, "tr")
    if not rows:
        return
    for tc in _children(rows[0], "tc"):
        _put(_first_child(doc, tc, "tcPr"), _fragment(doc, HEAD_SHD), TC_PR_ORDER)
        for run in tc.getElementsByTagNameNS(W, "r"):
            r_pr = _first_child(doc, run, "rPr")
            _put(r_pr, _fragment(doc, HEAD_BOLD), R_PR_ORDER)
            _put(r_pr, _fragment(doc, HEAD_COLOR), R_PR_ORDER)


def style_xml(xml: str) -> tuple[str, int]:
    """Trả ``(document.xml đã sửa, số bảng)``. Giữ nguyên dòng khai báo XML của tệp gốc."""
    match = re.match(r"\s*<\?xml[^>]*\?>", xml)
    declaration = match.group(0).strip() if match else '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
    doc = minidom.parseString(xml.encode("utf-8"))
    tables = doc.getElementsByTagNameNS(W, "tbl")
    for tbl in tables:
        _style_table(doc, tbl)
    return declaration + "\n" + doc.documentElement.toxml(), len(tables)


def style(path: str) -> int:
    with zipfile.ZipFile(path) as z:
        items = [(i, z.read(i.filename)) for i in z.infolist()]
    count = 0
    out = []
    for info, data in items:
        if info.filename == "word/document.xml":
            xml, count = style_xml(data.decode("utf-8"))
            data = xml.encode("utf-8")
        out.append((info, data))
    tmp = tempfile.NamedTemporaryFile(delete=False, suffix=".docx").name
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as z:
        for info, data in out:
            z.writestr(info, data)
    shutil.move(tmp, path)
    return count


if __name__ == "__main__":
    for p in sys.argv[1:]:
        print(p, style(p), "bảng")
