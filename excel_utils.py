import os
import re
import time
import html as _htmlmod
import pandas as pd
from bs4 import BeautifulSoup

TEN_TRUONG = "BỘ GIÁO DỤC VÀ ĐÀO TẠO\nTRƯỜNG ĐẠI HỌC KIÊN GIANG"


def _doc_dataframe(path):
    try:
        return pd.read_excel(path, header=None, dtype=str)
    except Exception:
        tables = pd.read_html(path, header=None)
        if not tables:
            raise ValueError("Không tìm thấy bảng dữ liệu nào trong file.")

        def co_mahp(t):
            return t.astype(str).apply(
                lambda c: c.str.strip().str.lower().eq("mã học phần")).any().any()
        ung_vien = [t for t in tables if co_mahp(t)]
        best = max((ung_vien or tables), key=lambda t: t.shape[0] * t.shape[1])
        return best.astype(str)


def doc_danh_sach_hoc_phan(path):
    df = _doc_dataframe(path).fillna("")

    header_row = None
    for i in range(len(df)):
        hang = [str(x).strip().lower() for x in df.iloc[i].tolist()]
        if "mã học phần" in hang:
            header_row = i
            break
    if header_row is None:
        raise ValueError("Không tìm thấy dòng tiêu đề 'Mã học phần' trong file học phần.")

    headers = [str(x).strip().lower() for x in df.iloc[header_row].tolist()]

    def cot(*ten_kha_nang):
        for ten in ten_kha_nang:
            if ten in headers:
                return headers.index(ten)
        return -1

    c_mahp = cot("mã học phần")
    c_tenhp = cot("tên học phần")
    c_makhoa = cot("mã đơn vị", "mã bộ môn")
    c_tenkhoa = cot("tên đơn vị", "tên bộ môn")

    ket_qua = []
    for i in range(header_row + 1, len(df)):
        row = df.iloc[i].tolist()
        ma_hp = str(row[c_mahp]).strip() if c_mahp >= 0 else ""
        if not ma_hp:
            continue
        ten_hp = str(row[c_tenhp]).strip() if c_tenhp >= 0 else ma_hp
        ma_khoa = str(row[c_makhoa]).strip() if c_makhoa >= 0 else "KHAC"
        ten_khoa = str(row[c_tenkhoa]).strip() if c_tenkhoa >= 0 else "Chưa rõ"
        if not ma_khoa:
            ma_khoa = "KHAC"
        ket_qua.append({
            "ma_hp": ma_hp,
            "ten_hp": ten_hp or ma_hp,
            "ma_khoa": ma_khoa,
            "ten_khoa": ten_khoa or ma_khoa,
        })
    return ket_qua


def _lam_sach(s):
    if s is None:
        return ""
    return s.replace("\xa0", " ").strip()


def _o_theo_cot(cells):
    out = []
    for c in cells:
        try:
            cs = int(c.get("colspan", 1) or 1)
        except (TypeError, ValueError):
            cs = 1
        out.append(_lam_sach(c.get_text()))
        out.extend([""] * max(0, cs - 1))
    return out


def _tach_metadata(title_text):
    t = (title_text or "").replace("\xa0", " ")
    hoc_ky = ""
    m = re.search(r"(Học kỳ.*?\d{4}\s*-\s*\d{4})", t, re.IGNORECASE)
    if m:
        hoc_ky = m.group(1).strip()

    ten_hp, ma_hp, nhom = "", "", ""
    m = re.search(r"Học phần:\s*(.*?)[.\s]*Nhóm:\s*([^\s.]+)", t, re.IGNORECASE)
    if m:
        hp_full = m.group(1).strip().rstrip(".").strip()
        nhom = m.group(2).strip()
        mcode = re.search(r"\(([^)]+)\)", hp_full)
        if mcode:
            ma_hp = mcode.group(1).strip()
            ten_hp = hp_full[:mcode.start()].strip()
        else:
            ten_hp = hp_full

    meta = {"hoc_ky": hoc_ky, "ten_hp": ten_hp, "ma_hp": ma_hp, "nhom": nhom}
    m = re.search(r"Số TC:\s*(\d+)", t, re.IGNORECASE)
    if m:
        meta["so_tc"] = m.group(1)
    m = re.search(r"Ngày thi:?\s*([0-9]{1,2}[/\-][0-9]{1,2}[/\-][0-9]{2,4})", t, re.IGNORECASE)
    if m:
        meta["ngay_thi"] = m.group(1)
    m = re.search(r"Phòng thi[:\s]+([A-Za-z0-9]+)", t, re.IGNORECASE)
    if m:
        meta["phong_thi"] = m.group(1)
    return meta


def _doc_body_tb_main(body):
    trs = body.find_all("tr")
    hr_idx, headers = None, None
    for ri, tr in enumerate(trs):
        ths = tr.find_all("th")
        if not ths:
            continue
        toks = [t.lower() for t in _o_theo_cot(ths)]
        if any(t in _TU_KHOA_COT["ma_sv"] or
               any(k in t for k in _TU_KHOA_COT["ma_sv"]) for t in toks):
            hr_idx, headers = ri, toks
            break

    sinh_vien = []
    if headers is not None:
        col = _khop_cot(headers)
        ten_idx = _ten_idx(headers)
        for tr in trs[hr_idx + 1:]:
            row = _o_theo_cot(tr.find_all("td"))
            if not row:
                continue

            def lay(key):
                k = col.get(key, -1)
                return row[k] if 0 <= k < len(row) else ""

            ma_sv = lay("ma_sv")
            if not _la_mssv(ma_sv):
                continue
            sinh_vien.append({
                "stt": lay("stt"),
                "ma_sv": ma_sv,
                "ho_va_ten": _lay_ten(headers, row, ten_idx) or ma_sv,
                "ngay_sinh": lay("ngay_sinh"),
                "lop": lay("lop"),
                "diem_kt": lay("diem_kt"),
                "diem_thi": lay("diem_thi"),
            })
        return sinh_vien

    for tr in trs:
        if "body" not in (tr.get("class") or []):
            continue
        cells = [_lam_sach(td.get_text()) for td in tr.find_all("td")]
        if len(cells) < 9 or not cells[1]:
            continue
        sinh_vien.append({
            "stt": cells[0],
            "ma_sv": cells[1],
            "ho_va_ten": (cells[2] + " " + cells[3]).strip() or cells[1],
            "ngay_sinh": cells[4] or "",
            "lop": cells[5] or "",
            "diem_kt": cells[7] or "",
            "diem_thi": cells[8] or "",
        })
    return sinh_vien


def _doc_dinh_dang_goc(soup):
    titles, bodies = {}, {}
    for tbl in soup.find_all("table"):
        tid = tbl.get("id", "")
        m = re.match(r"tb_main(\d+)_(title|body)", tid)
        if not m:
            continue
        n, loai = m.group(1), m.group(2)
        (titles if loai == "title" else bodies)[n] = tbl

    dot_list = []
    for n in sorted(bodies.keys(), key=lambda x: int(x)):
        meta = _tach_metadata(titles[n].get_text(" ", strip=True)) if n in titles \
            else {"hoc_ky": "", "ten_hp": "", "ma_hp": "", "nhom": ""}
        sinh_vien = _doc_body_tb_main(bodies[n])
        if sinh_vien:
            dot_list.append({"meta": meta, "sinh_vien": sinh_vien})
    return dot_list


_TU_KHOA_COT = {
    "stt":       ["stt", "số tt", "số thứ tự", "tt"],
    "ma_sv":     ["mã sv", "mã sinh viên", "mssv", "mã số sinh viên", "ma sv"],
    "ngay_sinh": ["ngày sinh", "ngaysinh", "ngày, tháng, năm sinh"],
    "lop":       ["lớp", "lớp học", "lop"],
    "diem_kt":   ["điểm kt", "đ.kt", "đ kt", "điểm bộ phận", "điểm quá trình",
                  "điểm thành phần", "điểm kiểm tra"],
    "diem_thi":  ["điểm thi", "đ.thi", "đ thi", "điểm thi kết thúc",
                  "thi kết thúc", "điểm kết thúc", "điểm cuối kỳ"],
}
_TEN_HO_DEM = ("họ đệm", "họ lót", "họ và đệm", "họ")
_TEN_GOP = ("họ và tên", "họ tên", "họ tên sinh viên", "họ và tên sinh viên",
            "họ và tên đệm và tên", "họ, tên")


def _khop_cot(headers):
    idx, used = {}, set()
    for key, kn in _TU_KHOA_COT.items():
        for j, h in enumerate(headers):
            if j not in used and h in kn:
                idx[key] = j; used.add(j); break
    for key, kn in _TU_KHOA_COT.items():
        if key in idx:
            continue
        for j, h in enumerate(headers):
            if j not in used and any(k in h for k in kn):
                idx[key] = j; used.add(j); break
    return idx


def _ten_idx(headers):
    j_gop = j_ho = j_ten = -1
    for j, h in enumerate(headers):
        if j_gop < 0 and h in _TEN_GOP:
            j_gop = j
        elif j_ho < 0 and h in _TEN_HO_DEM:
            j_ho = j
        elif j_ten < 0 and h == "tên":
            j_ten = j
    return j_gop, j_ho, j_ten


def _lay_ten(headers, row, ten_idx):
    j_gop, j_ho, j_ten = ten_idx

    def cell(j):
        return row[j] if 0 <= j < len(row) else ""

    if j_gop >= 0:
        ten = cell(j_gop)
        nb = j_gop + 1
        if nb < len(headers) and nb != j_ho and (headers[nb] == "" or headers[nb] == "tên"):
            ten = (ten + " " + cell(nb)).strip()
        return ten.strip()
    if j_ho >= 0 or j_ten >= 0:
        return (cell(j_ho) + " " + cell(j_ten)).strip()
    return ""


def _la_mssv(s):
    s = (s or "").strip()
    return bool(s) and " " not in s and re.search(r"\d", s) is not None


def _doc_bang_thuong(soup):
    bang, hr_idx, col, headers = None, None, None, None
    for tbl in soup.find_all("table"):
        rows = tbl.find_all("tr")
        for ri, tr in enumerate(rows):
            cells = [_lam_sach(td.get_text()).lower() for td in tr.find_all(["td", "th"])]
            if any(c in _TU_KHOA_COT["ma_sv"] or
                   any(k in c for k in _TU_KHOA_COT["ma_sv"]) for c in cells):
                col = _khop_cot(cells)
                if "ma_sv" in col:
                    bang, hr_idx, headers = tbl, ri, cells
                    break
        if bang is not None:
            break
    if bang is None:
        return []

    ten_idx = _ten_idx(headers)
    meta = _tach_metadata(soup.get_text(" ", strip=True))
    sinh_vien = []
    for tr in bang.find_all("tr")[hr_idx + 1:]:
        row = [_lam_sach(td.get_text()) for td in tr.find_all(["td", "th"])]
        if not row:
            continue

        def lay(key):
            k = col.get(key, -1)
            return row[k] if 0 <= k < len(row) else ""

        ma_sv = lay("ma_sv")
        if not _la_mssv(ma_sv):
            continue
        sinh_vien.append({
            "stt": lay("stt"),
            "ma_sv": ma_sv,
            "ho_va_ten": _lay_ten(headers, row, ten_idx) or ma_sv,
            "ngay_sinh": lay("ngay_sinh"),
            "lop": lay("lop"),
            "diem_kt": lay("diem_kt"),
            "diem_thi": lay("diem_thi"),
        })
    return [{"meta": meta, "sinh_vien": sinh_vien}] if sinh_vien else []


def _doc_excel_thuong(path):
    try:
        sheets = pd.read_excel(path, header=None, dtype=str, sheet_name=None)
    except Exception:
        sheets = {"_": _doc_dataframe(path)}

    dot_list = []
    for df in sheets.values():
        df = df.fillna("")
        header_row, headers = None, None
        for i in range(len(df)):
            cells = [str(x).strip().lower() for x in df.iloc[i].tolist()]
            if any(c in _TU_KHOA_COT["ma_sv"] or
                   any(k in c for k in _TU_KHOA_COT["ma_sv"]) for c in cells):
                headers, header_row = cells, i
                break
        if header_row is None:
            continue
        col = _khop_cot(headers)
        if "ma_sv" not in col:
            continue

        ten_idx = _ten_idx(headers)
        meta = _tach_metadata(" ".join(
            str(x) for r in range(header_row) for x in df.iloc[r].tolist()))

        sinh_vien = []
        for i in range(header_row + 1, len(df)):
            row = [str(x).strip() for x in df.iloc[i].tolist()]

            def lay(key):
                k = col.get(key, -1)
                return row[k] if 0 <= k < len(row) else ""

            ma_sv = lay("ma_sv")
            if not _la_mssv(ma_sv):
                continue
            sinh_vien.append({
                "stt": lay("stt"),
                "ma_sv": ma_sv,
                "ho_va_ten": _lay_ten(headers, row, ten_idx) or ma_sv,
                "ngay_sinh": lay("ngay_sinh"),
                "lop": lay("lop"),
                "diem_kt": lay("diem_kt"),
                "diem_thi": lay("diem_thi"),
            })
        if sinh_vien:
            dot_list.append({"meta": meta, "sinh_vien": sinh_vien})
    return dot_list


def doc_danh_sach_diem(path):
    with open(path, "rb") as f:
        sig = f.read(8)
    if sig[:2] == b"PK" or sig[:4] == b"\xD0\xCF\x11\xE0":
        return _doc_excel_thuong(path)

    with open(path, "r", encoding="utf-8", errors="replace") as f:
        html = f.read()
    soup = BeautifulSoup(html, "lxml")

    dot_list = _doc_dinh_dang_goc(soup)
    if dot_list:
        return dot_list

    frame = soup.find("frame")
    if frame is not None and frame.get("src"):
        src = frame["src"].replace("\\", "/")
        sub = os.path.join(os.path.dirname(os.path.abspath(path)), *src.split("/"))
        if os.path.exists(sub):
            with open(sub, "r", encoding="utf-8", errors="replace") as f:
                soup = BeautifulSoup(f.read(), "lxml")
        else:
            thu_muc = src.split("/")[0]
            raise ValueError(
                "File .xls này chỉ là 'khung' của Excel Web Page (frameset) - dữ liệu "
                f"thật nằm ở thư mục đi kèm '{thu_muc}' nhưng không có. "
                "Hãy tải lên file dữ liệu bên trong (vd sheet001.htm), hoặc trong Excel "
                "chọn 'Lưu dưới dạng → Sổ làm việc Excel (*.xlsx)' rồi tải lại."
            )

    return _doc_bang_thuong(soup)


_BODY_HEADER = (
    '<tr><th align="center">Stt</th><th align="center">Mã SV</th>'
    '<th align="center" colspan="2">Họ tên sinh viên</th>'
    '<th align="center">Ngày sinh</th><th align="center">Mã lớp</th>'
    '<th align="center">Ghi chú lớp</th><th align="center">Điểm bộ phận</th>'
    '<th align="center">Điểm thi kết thúc</th><th align="center">Điểm thi lại</th>'
    '<th align="center">Điểm học phần</th><th align="center">Ghi chú</th></tr>'
)


def _esc(v):
    return _htmlmod.escape("" if v is None else str(v).strip())


def _tach_ho_ten(full):
    parts = (full or "").strip().split()
    if not parts:
        return "", ""
    if len(parts) == 1:
        return "", parts[0]
    return " ".join(parts[:-1]), parts[-1]


_LA_MA_SANG_SO = {"i": "1", "ii": "2", "iii": "3", "iv": "4", "v": "5"}


def _tach_hoc_ky_nam_hoc(hoc_ky, nam_hoc=""):
    hoc_ky = str(hoc_ky or "").strip()
    nam_hoc = str(nam_hoc or "").strip()
    if not nam_hoc:
        m = re.search(r"\d{4}\s*-\s*\d{4}", hoc_ky)
        nam_hoc = m.group(0).replace(" ", "") if m else ""
    con_lai = re.sub(r"\d{4}\s*-\s*\d{4}", " ", hoc_ky)
    m = re.search(r"\d+", con_lai)
    if m:
        return m.group(0), nam_hoc
    m = re.search(r"\b(i{1,3}|iv|v)\b", con_lai, re.IGNORECASE)
    return (_LA_MA_SANG_SO.get(m.group(1).lower(), "") if m else ""), nam_hoc


def _phieu_html_danh_sach(block, meta, n):
    meta = meta or {}

    ten_hp = str(meta.get("ten_hp", "") or "").strip()
    ma_hp = str(meta.get("ma_hp", "") or "").strip()
    if ten_hp and ma_hp:
        hp = f"{_esc(ten_hp)} ({_esc(ma_hp)})"
    elif ten_hp:
        hp = _esc(ten_hp)
    elif ma_hp:
        hp = _esc(ma_hp)
    else:
        hp = ""
    nhom = _esc(str(meta.get("nhom", "") or "").strip())
    ngay_thi = _esc(str(meta.get("ngay_thi", "") or "").strip())
    phong_thi = _esc(str(meta.get("phong_thi", "") or "").strip())

    hk, nh = _tach_hoc_ky_nam_hoc(meta.get("hoc_ky"), meta.get("nam_hoc"))
    if hk and nh:
        hoc_ky_str = _esc(f"Học kỳ {hk} năm học {nh}")
    elif nh:
        hoc_ky_str = _esc(f"Năm học {nh}")
    elif hk:
        hoc_ky_str = _esc(f"Học kỳ {hk}")
    else:
        hoc_ky_str = _esc(str(meta.get("hoc_ky", "") or "").strip())

    title = (
        f'<table class="table-print-title" id="tb_main{n}_title" '
        f'name="tb_main{n}_title" style="border-collapse: collapse;" width="700">\n'
        '<thead>\n'
        '<tr><th align="center" colspan="3" nowrap="1"><span class="logo_left" nowrap="true">'
        '<font style="font-weight:normal;">BỘ GIÁO DỤC VÀ ĐÀO TẠO</font><br/>'
        'TRƯỜNG ĐẠI HỌC KIÊN GIANG</span><br/></th>'
        '<th align="center" colspan="9" nowrap="1"><span class="logo_right" nowrap="true">'
        'CỘNG HÒA XÃ HỘI CHỦ NGHĨA VIỆT NAM<br/>Độc lập - Tự do - Hạnh phúc</span><br/></th></tr>\n'
        '<tr><th align="center" class="bold main_title" colspan="12">Danh Sách Điểm Sinh Viên</th></tr>\n'
        f'<tr><th align="center" class="sub_title" colspan="12">{hoc_ky_str}</th></tr>\n'
        f'<tr><th align="left" colspan="12">Học phần: {hp}. Nhóm: {nhom}</th></tr>\n'
        f'<tr><th align="left" colspan="12">Ngày thi: {ngay_thi}   Phòng thi: {phong_thi}</th></tr>\n'
        '</thead></table>\n'
    )

    rows_html = [_BODY_HEADER]
    for i, sv in enumerate(block.get("rows", []), start=1):
        ho_dem, ten = _tach_ho_ten(sv.get("hoten", ""))
        stt = _esc(sv.get("stt") or i)
        mssv = _esc(sv.get("mssv", ""))
        ngay = _esc(sv.get("ngaysinh", ""))
        lop = _esc(sv.get("lop", ""))
        dkt = _esc(sv.get("diem_kt_chuan") or sv.get("diem_kt", ""))
        dthi = _esc(sv.get("diem_thi_chuan") or sv.get("diem_thi", ""))
        bg = ' bgcolor="#ffd6d6"' if sv.get("lech") else ''
        rows_html.append(
            '<tr class="body">'
            f'<td align="center" class="bold" width="5%"{bg}>{stt}</td>'
            f'<td align="left" nowrap="true" style="mso-number-format:\\@;" width="5%"{bg}>{mssv}</td>'
            f'<td align="left" nowrap="true" style="border-right:none" width="5%"{bg}>{_esc(ho_dem)}</td>'
            f'<td align="left" nowrap="true" style="border-left:none" width="5%"{bg}>{_esc(ten)}</td>'
            f'<td align="right" nowrap="true" style="mso-number-format:\\@;" width="5%"{bg}>{ngay}</td>'
            f'<td align="left" nowrap="true" width="10%"{bg}>{lop}</td>'
            f'<td align="left" nowrap="true" style="mso-number-format:\\@;" width="5%"{bg}></td>'
            f'<td align="center" style="mso-number-format:\\@;" width="10%"{bg}>{dkt}</td>'
            f'<td align="center" style="mso-number-format:\\@;" width="10%"{bg}>{dthi}</td>'
            f'<td align="center" width="10%"{bg}></td>'
            f'<td align="center" style="mso-number-format:\\@;" width="10%"{bg}></td>'
            f'<td align="center" width="10%"{bg}></td>'
            '</tr>'
        )
    body = (
        f'<table class="table-print-body" id="tb_main{n}_body" name="tb_main{n}_body" '
        'border="1" style="border-collapse: collapse;" width="700">\n'
        + "\n".join(rows_html) + "\n</table>\n"
    )

    today = time.strftime("Ngày %d tháng %m năm %Y")
    footer = (
        f'<table class="table-print-footer_notes" id="tb_main{n}_footer_notes" '
        f'name="tb_main{n}_footer_notes" width="700">\n'
        '<tr><td align="left" colspan="5">Cán bộ ghi điểm'
        '&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;Cán bộ kiểm tra</td>'
        f'<td align="right" class="italic" colspan="7">{today}</td></tr>\n'
        '<tr><td align="center" colspan="5"></td>'
        '<td align="right" colspan="7">TL.Hiệu Trưởng<br/>Trưởng P.Đào Tạo'
        '<br/><br/><br/></td></tr>\n'
        '</table>\n'
    )
    return title + body + footer + '<h2>&nbsp;</h2>\n'


_ROMAN = {"1": "I", "2": "II", "3": "III", "4": "IV", "5": "V",
          "6": "VI", "7": "VII", "8": "VIII", "9": "IX"}

_HEAD_PHIEU = (
    "<head>\n"
    '                <meta http-equiv="Content-type" content="text/html;charset=utf-8" />\n'
    "                <style>\n"
    "                    .bold {\n"
    "                        font-weight:bold;\n"
    "                    }\n"
    "                </style></head>"
    "<style>col {mso-width-source:auto;} table {font-family:Times New Roman;font-size:11pt}</style>"
)


def _phieu_html_phieu_ghi_diem(block, meta, n):
    meta = meta or {}

    ten_hp = str(meta.get("ten_hp", "") or "").strip()
    ma_hp = str(meta.get("ma_hp", "") or "").strip()
    if ten_hp and ma_hp:
        hp = f"{_esc(ten_hp)}({_esc(ma_hp)})"
    elif ten_hp:
        hp = _esc(ten_hp)
    elif ma_hp:
        hp = _esc(ma_hp)
    else:
        hp = ""
    nhom = _esc(str(meta.get("nhom", "") or "").strip())
    so_tc = _esc(str(meta.get("so_tc", "") or "").strip())
    ngay_thi = _esc(str(meta.get("ngay_thi", "") or "").strip())
    phong_thi = _esc(str(meta.get("phong_thi", "") or "").strip())

    hk, nh = _tach_hoc_ky_nam_hoc(meta.get("hoc_ky"), meta.get("nam_hoc"))
    hk_disp = _ROMAN.get(hk, hk)
    if hk and nh:
        dong_hk = f"HỌC KỲ {hk_disp} NĂM HỌC {nh}"
    elif nh:
        dong_hk = f"NĂM HỌC {nh}"
    elif hk:
        dong_hk = f"HỌC KỲ {hk_disp}"
    else:
        dong_hk = ""
    tieu_de_phai = "PHIẾU GHI ĐIỂM SINH VIÊN" + (f"<br>{_esc(dong_hk)}" if dong_hk else "")

    title = (
        f"<table id='tb_main{n}_title' style='border-collapse: collapse;' "
        f'name=\'tb_main{n}_title\' width=\'700\' class="table-print-title" >\n'
        "<thead>\n"
        "<tr><th width='50%' colspan='3'  align='center' valign='top' >"
        '<span class="logo_left"><font style="font-weight:normal;white-space:nowrap">'
        "BỘ GIÁO DỤC VÀ ĐÀO TẠO</font><br/>TRƯỜNG ĐẠI HỌC KIÊN GIANG</span></th>"
        "<th width='15%' align='left' valign='top' nowrap='1' ></th>"
        "<th width='15%' align='left' valign='top' nowrap='1' > </th>"
        f"<th width='23%' colspan='6'  align='center' valign='top' nowrap='1' >{tieu_de_phai}</th></tr>\n"
        "<tr><th colspan='11'  align='left' ><br></th></tr>\n"
        "<tr><th colspan='11'  align='left' ><span style='font-weight: normal'>Học phần:</span> "
        f"{hp} &nbsp;&nbsp;&nbsp; <span style='font-weight: normal'>Nhóm:</span> {nhom} "
        f"&nbsp;&nbsp;&nbsp;&nbsp;&nbsp; <span style='font-weight: normal'>Số TC:</span> {so_tc}</th></tr>\n"
        "<tr><th colspan='11'  align='left' ><br></th></tr>\n"
        "<tr><th colspan='11'  align='left' ><span style='font-weight: normal'>Ngày thi:</span> "
        f"{ngay_thi} &nbsp;&nbsp;&nbsp; <span style='font-weight: normal'>Phòng thi</span> {phong_thi} "
        "<span style='font-weight: normal'>&nbsp;&nbsp;&nbsp;%KT … CBGD: </span></th></tr>\n"
        "<tr><th colspan='11'  align='left' ><br></th></tr>\n"
        "</thead></table>"
    )

    body_header = (
        f"<table id='tb_main{n}_body' style='border-collapse: collapse;' "
        f'name=\'tb_main{n}_body\' width=\'700\' class="table-print" border="1" >\n'
        "<thead>\n"
        '<tr><th align="center" >STT</th><th align="center" >MSSV</th>'
        "<th colspan='2'  align='center' >Họ và tên</th>"
        '<th align="center" >Ngày sinh</th><th align="center" >Lớp</th>'
        '<th align="center" >Đ.KT</th><th align="center" >Đ.Thi</th>'
        '<th align="center" >Ký tên</th><th align="center" >Đề</th>'
        '<th align="center" >Số tờ</th><th align="center" >Ghi chú</th></tr>\n'
        "</thead>"
    )

    rows_html = []
    for i, sv in enumerate(block.get("rows", []), start=1):
        ho_dem, ten = _tach_ho_ten(sv.get("hoten", ""))
        stt = _esc(sv.get("stt") or i)
        mssv = _esc(sv.get("mssv", ""))
        ngay = _esc(sv.get("ngaysinh", ""))
        lop = _esc(sv.get("lop", ""))
        dkt = _esc(sv.get("diem_kt_chuan") or sv.get("diem_kt", "")) or " "
        dthi = _esc(sv.get("diem_thi_chuan") or sv.get("diem_thi", "")) or " "
        bg = ' bgcolor="#ffd6d6"' if sv.get("lech") else ""
        rows_html.append(
            '<tr class="body">\n'
            f"<td  align='center' width='3%' class = 'bold'{bg} >{stt}</td>\n"
            f"<td  nowrap='true' align='left' width='5%' style='mso-number-format:\\@;'{bg} >{mssv}</td>\n"
            f"<td  nowrap='true' align='left' style='border-right:none'{bg} >{_esc(ho_dem)}</td>\n"
            f"<td  nowrap='true' align='left' width='5%' style='border-left:none'{bg} >{_esc(ten)}</td>\n"
            f"<td  nowrap='true' align='right' width='5%' style='mso-number-format:\\@;'{bg} >{ngay}</td>\n"
            f"<td  align='left'{bg} >{lop}</td>\n"
            f"<td  align='left' style='mso-number-format:\\@;'{bg} >{dkt}</td>\n"
            f"<td  align='left' style='mso-number-format:\\@;'{bg} >{dthi}</td>\n"
            f"<td  align='left' width='7%'{bg} > </td>\n"
            f"<td  align='left' width='5%'{bg} > </td>\n"
            f"<td  align='left' width='4%'{bg} > </td>\n"
            f"<td  align='left' width='8%' colspan='2'{bg} ></td>\n"
            "</tr>"
        )
    body = body_header + "\n" + "\n".join(rows_html) + "\n</table>"

    footer = (
        f"<table id='tb_main{n}_footer_notes' name='tb_main{n}_footer_notes' width='700' "
        'class="table-print-footer_notes" >\n'
        "<tr >\n<td  align='left' style='padding-top:10px;padding-bottom:15px;' colspan='11' >"
        "<b>Ghi chú</b>: Những sinh viên chưa đóng học phí thì không đủ điều kiện dự thi.</td>\n</tr>\n"
        "<tr >\n"
        "<td  align='left' valign='top' style='font-style: italic' colspan='2' >Số SV vắng thi: ……</td>\n"
        "<td  align='center' colspan='3' ><B>CÁN BỘ COI THI 1</B></td>\n"
        "<td  align='center' colspan='3' ><B>CB CHẤM THI 1</B></td>\n"
        "<td  align='center' colspan='3' ><b>TRƯỞNG BỘ MÔN</b></td>\n</tr>\n"
        "<tr >\n"
        "<td  align='left' valign='top' style='font-style: italic' colspan='2' >Số bài thi: ……</td>\n"
        "<td  align='center' colspan='3' ><i>(Ký, ghi rõ họ tên)</i></td>\n"
        "<td  align='center' colspan='3' ><i>(Ký, ghi rõ họ tên)</i></td>\n"
        "<td  align='center' colspan='3' ><i>(Ký, ghi rõ họ tên)</i></td>\n</tr>\n"
        "<tr >\n"
        "<td  align='left' valign='top' style='font-style: italic' colspan='2' rowspan='3' >"
        "Số tờ giấy thi: ……</td>\n"
        "<td  align='center' colspan='9' ><br><br><br><br></td>\n</tr>\n"
        "<tr >\n"
        "<td  align='center' colspan='3' ><B>CÁN BỘ COI THI 2</B></td>\n"
        "<td  align='center' colspan='3' ><B>CB CHẤM THI 2</B></td>\n"
        "<td  align='center' colspan='3' ><b>TRƯỞNG KHOA</b></td>\n</tr>\n"
        "<tr >\n"
        "<td  align='center' colspan='3' ><i>(Ký, ghi rõ họ tên)</i></td>\n"
        "<td  align='center' colspan='3' ><i>(Ký, ghi rõ họ tên)</i></td>\n"
        "<td  align='center' colspan='3' ><i>(Ký, ghi rõ họ tên)</i></td>\n</tr>\n"
        "<tr >\n<td  align='center' colspan='11' ><br></td>\n</tr>\n"
        "</table><h2>&nbsp;</h2>"
    )
    return title + body + footer


def ghi_excel_nhan_dien(khoi_anh, out_path, meta=None, mau=None):
    blocks = khoi_anh or [{"rows": []}]
    if mau not in ("phieu", "danh_sach"):
        mau = "phieu" if len(blocks) <= 1 else "danh_sach"

    if mau == "phieu":
        than = "".join(_phieu_html_phieu_ghi_diem(b, b.get("meta") or meta, i)
                       for i, b in enumerate(blocks))
        html_doc = _HEAD_PHIEU + than
    else:
        than = "\n".join(_phieu_html_danh_sach(b, b.get("meta") or meta, i)
                         for i, b in enumerate(blocks))
        html_doc = (
            "<head>\n"
            '<meta content="text/html;charset=utf-8" http-equiv="Content-type"/>\n'
            "<style>\n    .bold { font-weight:bold; }\n</style></head>\n"
            "<body>\n" + than + "\n</body>"
        )
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(html_doc)
    return out_path
