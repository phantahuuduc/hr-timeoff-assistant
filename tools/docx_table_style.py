"""Thêm lại định dạng bảng của nhóm vào .docx do pandoc xuất ra (HTA-61, docs/AGENTS.md mục 1).

pandoc --reference-doc chỉ lấy kiểu chữ và kiểu đoạn từ tệp mẫu, không giữ viền bảng và màu
hàng tiêu đề vốn được đặt trực tiếp trên từng bảng. Tệp này đặt lại đúng định dạng đang có
trong các bản Word của nhóm: viền 5B7C9D/AFC2D4, lề ô 60/100, hàng đầu nền 1A3A5C chữ trắng đậm.

Dùng: python tools/docx_table_style.py <tệp.docx> [<tệp.docx> ...]   (ghi đè tại chỗ, chạy lại không sao)
"""
import re
import shutil
import sys
import tempfile
import zipfile

BORDERS = ('<w:tblBorders><w:top w:val="single" w:sz="8" w:space="0" w:color="5B7C9D"/>'
           '<w:left w:val="single" w:sz="8" w:space="0" w:color="5B7C9D"/>'
           '<w:bottom w:val="single" w:sz="8" w:space="0" w:color="5B7C9D"/>'
           '<w:right w:val="single" w:sz="8" w:space="0" w:color="5B7C9D"/>'
           '<w:insideH w:val="single" w:sz="4" w:space="0" w:color="AFC2D4"/>'
           '<w:insideV w:val="single" w:sz="4" w:space="0" w:color="AFC2D4"/></w:tblBorders>'
           '<w:tblCellMar><w:top w:w="60" w:type="dxa"/><w:left w:w="100" w:type="dxa"/>'
           '<w:bottom w:w="60" w:type="dxa"/><w:right w:w="100" w:type="dxa"/></w:tblCellMar>')
HEAD_SHD = '<w:shd w:val="clear" w:color="auto" w:fill="1A3A5C"/>'
HEAD_RPR = '<w:color w:val="FFFFFF"/><w:b/>'


def _style_header_row(row: str) -> str:
    def cell(m):
        tc = m.group(0)
        if '<w:shd ' in tc:
            return tc
        if '<w:tcPr>' in tc:
            tc = tc.replace('<w:tcPr>', '<w:tcPr>' + HEAD_SHD, 1)
        elif re.search(r'<w:tcPr\s*/>', tc):
            tc = re.sub(r'<w:tcPr\s*/>', '<w:tcPr>' + HEAD_SHD + '</w:tcPr>', tc, count=1)
        else:
            tc = re.sub(r'<w:tc>', '<w:tc><w:tcPr>' + HEAD_SHD + '</w:tcPr>', tc, count=1)

        def run(r):
            text = r.group(0)
            if '<w:color w:val="FFFFFF"/>' in text:
                return text
            if '<w:rPr>' in text:
                return text.replace('<w:rPr>', '<w:rPr>' + HEAD_RPR, 1)
            if re.search(r'<w:rPr\s*/>', text):
                return re.sub(r'<w:rPr\s*/>', '<w:rPr>' + HEAD_RPR + '</w:rPr>', text, count=1)
            return re.sub(r'<w:r>', '<w:r><w:rPr>' + HEAD_RPR + '</w:rPr>', text, count=1)
        return re.sub(r'<w:r>.*?</w:r>', run, tc, flags=re.S)
    return re.sub(r'<w:tc>.*?</w:tc>', cell, row, flags=re.S)


def _style_table(tbl: str) -> str:
    if 'tblBorders' not in tbl:
        tbl = tbl.replace('<w:tblPr>', '<w:tblPr>' + BORDERS, 1)
    first = re.search(r'<w:tr[ >].*?</w:tr>', tbl, re.S)
    if first:
        tbl = tbl[:first.start()] + _style_header_row(first.group(0)) + tbl[first.end():]
    return tbl


def style(path: str) -> int:
    with zipfile.ZipFile(path) as z:
        items = [(i, z.read(i.filename)) for i in z.infolist()]
    count = 0
    out = []
    for info, data in items:
        if info.filename == 'word/document.xml':
            xml = data.decode('utf-8')
            tables = re.findall(r'<w:tbl>.*?</w:tbl>', xml, re.S)
            count = len(tables)
            xml = re.sub(r'<w:tbl>.*?</w:tbl>', lambda m: _style_table(m.group(0)), xml, flags=re.S)
            data = xml.encode('utf-8')
        out.append((info, data))
    tmp = tempfile.NamedTemporaryFile(delete=False, suffix='.docx').name
    with zipfile.ZipFile(tmp, 'w', zipfile.ZIP_DEFLATED) as z:
        for info, data in out:
            z.writestr(info, data)
    shutil.move(tmp, path)
    return count


if __name__ == '__main__':
    for p in sys.argv[1:]:
        print(p, style(p), 'bảng')
