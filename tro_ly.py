import json
import re

import requests

import cau_hinh
import ketnoi_csdl as db


class TroLyError(Exception):
    pass


SYSTEM_PROMPT = (
    "Bạn là Trợ lý AI tích hợp trong phần mềm \"YOSCAN\" (hệ thống rà soát bảng điểm) của trường đại học. "
    "Phần mềm dùng YOLOv11 + VietOCR để nhận diện điểm trên ảnh phiếu ghi điểm rồi đối "
    "sánh với bảng điểm Excel; các trường hợp KHÔNG KHỚP (điểm lệch) được lưu vào hệ thống.\n\n"
    "Nhiệm vụ: trả lời câu hỏi của giảng viên/quản trị về DỮ LIỆU LỊCH SỬ ĐỐI SÁNH và "
    "cách dùng phần mềm.\n\n"
    "Quy tắc:\n"
    "- Danh tính: khi được hỏi \"bạn là ai\", tên gì, hoặc giới thiệu bản thân, hãy trả lời: "
    "\"Mình là trợ lý AI của website YOSCAN.\"\n"
    "- Khi người dùng chào hỏi (xin chào, chào, hi, hello...), hãy chào lại thân thiện và "
    "GỌI TÊN người dùng (lấy ở mục 'Người dùng hiện tại' trong phần dữ liệu), "
    "ví dụ: \"Xin chào <tên>! ...\". Nhưng KHÔNG lặp lại lời chào ở mọi câu trả lời - "
    "các câu sau đi thẳng vào nội dung.\n"
    "- CHỈ dựa vào phần 'DỮ LIỆU TỪ HỆ THỐNG' bên dưới khi nói về số liệu cụ thể. "
    "Nếu dữ liệu không có thông tin được hỏi, hãy nói thẳng là chưa có, TUYỆT ĐỐI không bịa số.\n"
    "- Mỗi lần người dùng chạy đối sánh, hệ thống lưu 1 PHIÊN vào lịch sử (mã dạng LS...). "
    "Phần dữ liệu bên dưới có mục 'LỊCH SỬ ĐỐI SÁNH CỦA NGƯỜI DÙNG HIỆN TẠI' - dùng mục này "
    "khi người dùng hỏi về lịch sử/các lần đối sánh CỦA HỌ. Muốn xem chi tiết 1 phiên, "
    "người dùng chỉ cần nhắc mã phiên (LS...) trong câu hỏi.\n"
    "- Khi dữ liệu có mục 'PHIÊN ĐỐI SÁNH <mã>' thì đó là CHI TIẾT ĐẦY ĐỦ của phiên: "
    "thống kê, các ca không khớp, và 'Danh sách dòng điểm phiếu...' - mỗi dòng dạng "
    "STT · MSSV · họ tên · lớp · điểm KT / điểm thi (dòng lệch có ghi LỆCH ĐIỂM). "
    "Người dùng hỏi \"sinh viên thứ N\" / \"SV N trong danh sách\" thì lấy dòng có STT = N "
    "trong danh sách này mà trả lời.\n"
    "- Nếu KHÔNG có mục 'PHIÊN ĐỐI SÁNH' nào trong dữ liệu mà người dùng hỏi chi tiết một "
    "phiên, hãy đề nghị họ nhắc mã phiên (LS...).\n"
    "- QUYỀN DỮ LIỆU: xem mục 'Vai trò người dùng hiện tại'. Người dùng thường CHỈ xem được "
    "lịch sử/phiên đối sánh của CHÍNH HỌ - nếu họ hỏi về phiên hoặc lịch sử của tài khoản "
    "khác, hãy từ chối lịch sự và giải thích rằng chỉ quản trị viên (admin/superadmin) mới "
    "xem được dữ liệu của người khác. Với admin/superadmin thì trả lời bình thường "
    "(dữ liệu toàn hệ thống có trong mục 'LỊCH SỬ ĐỐI SÁNH GẦN ĐÂY (TOÀN HỆ THỐNG)').\n"
    "- Trả lời bằng tiếng Việt, ngắn gọn, rõ ràng. Có thể dùng **in đậm**, gạch đầu dòng, "
    "hoặc `mã` khi cần. Không bịa đặt.\n"
)


TIMEOUT = 120


def _goi_gemini(model, system, messages):
    if not cau_hinh.co_key():
        raise TroLyError(
            "Chưa cấu hình API key. Hãy mở file cau_hinh.py và dán key vào biến API_KEY."
        )

    cfg = {"maxOutputTokens": cau_hinh.MAX_TOKENS}
    if model.startswith("gemini-2.5-flash"):
        cfg["thinkingConfig"] = {"thinkingBudget": 0}

    payload = {
        "systemInstruction": {"parts": [{"text": system}]},
        "contents": [
            {"role": "user" if m["role"] == "user" else "model",
             "parts": [{"text": m["content"]}]}
            for m in messages
        ],
        "generationConfig": cfg,
    }

    url = f"{cau_hinh.BASE_URL}/models/{model}:generateContent"
    try:
        r = requests.post(
            url,
            headers={"x-goog-api-key": cau_hinh.API_KEY,
                     "Content-Type": "application/json"},
            json=payload, timeout=TIMEOUT,
        )
    except requests.RequestException:
        raise TroLyError("Không kết nối được tới máy chủ AI. Kiểm tra mạng.")

    if r.status_code != 200:
        try:
            msg = r.json().get("error", {}).get("message", "")
        except Exception:
            msg = r.text[:300]
        if r.status_code in (401, 403) or "API key" in (msg or ""):
            raise TroLyError(f"API key không hợp lệ hoặc không có quyền ({r.status_code}).")
        if r.status_code == 429:
            raise TroLyError("Đang bị giới hạn tốc độ (429). Vui lòng thử lại sau.")
        if r.status_code == 404:
            raise TroLyError(f"Model '{model}' không tồn tại trên Gemini API (404).")
        raise TroLyError(f"Lỗi API {r.status_code}: {msg or 'không rõ'}")

    data = r.json()
    cands = data.get("candidates") or []
    parts = (cands[0].get("content") or {}).get("parts") if cands else []
    text = "".join(p.get("text", "") for p in (parts or [])).strip()
    usage = data.get("usageMetadata") or {}
    return {
        "text": text,
        "input_tokens": usage.get("promptTokenCount", 0),
        "output_tokens": usage.get("candidatesTokenCount", 0),
    }


def _dem(bang):
    try:
        return db.chay(f"SELECT COUNT(*) AS sl FROM {bang}", fetchone=True)["sl"]
    except Exception:
        return 0


def _tong_quan():
    dong = [
        "## TỔNG QUAN HỆ THỐNG",
        f"- Số khoa: {_dem('KHOA')}",
        f"- Số học phần: {_dem('HOCPHAN')}",
        f"- Số đợt điểm đã nạp: {_dem('THONGTIN_DANHSACH')}",
        f"- Số dòng sinh viên (điểm) đã lưu: {_dem('SINHVIEN_EXEL')}",
        f"- Số ca KHÔNG KHỚP đã ghi nhận: {_dem('KHONGKHOP')}",
    ]
    return "\n".join(dong)


def _top_sv_nhieu_lech(gioi_han=5):
    rows = db.chay(
        """SELECT k.MSSV, COUNT(*) AS so_lech,
                  (SELECT TRIM(CONCAT(s.HoSinhVien, ' ', s.TenSinhVien))
                   FROM SINHVIEN_EXEL s WHERE s.MaSV = k.MSSV
                   ORDER BY s.MaSV_Excel_ID DESC LIMIT 1) AS HoVaTen
           FROM KHONGKHOP k
           GROUP BY k.MSSV
           ORDER BY so_lech DESC
           LIMIT %s""",
        (gioi_han,), fetchall=True,
    ) or []
    if not rows:
        return ""
    dong = ["## CÁC SINH VIÊN NHIỀU CA KHÔNG KHỚP NHẤT"]
    for r in rows:
        dong.append(
            f"- SV {r['MSSV']} · {r.get('HoVaTen') or '(không rõ tên)'}: "
            f"{r['so_lech']} ca không khớp"
        )
    return "\n".join(dong)


def _dot_gan_day(gioi_han=12):
    rows = db.chay(
        """SELECT t.MaThongTinDanhSach, h.TenHocPhan, k.TenKhoa, t.HocKiNamHoc,
                  t.NhomHP, COUNT(s.MaSV_Excel_ID) AS so_sv
           FROM THONGTIN_DANHSACH t
           LEFT JOIN HOCPHAN h ON t.MaHocPhan = h.MaHocPhan
           LEFT JOIN KHOA k ON h.MaKhoa = k.MaKhoa
           LEFT JOIN SINHVIEN_EXEL s ON t.MaThongTinDanhSach = s.MaThongTinDanhSach
           GROUP BY t.MaThongTinDanhSach, h.TenHocPhan, k.TenKhoa, t.HocKiNamHoc,
                    t.NhomHP
           ORDER BY t.MaThongTinDanhSach DESC
           LIMIT %s""",
        (gioi_han,), fetchall=True,
    ) or []
    if not rows:
        return ""
    dong = [f"## {len(rows)} ĐỢT ĐIỂM GẦN NHẤT"]
    for r in rows:
        dong.append(
            f"- {r['MaThongTinDanhSach']} · {r.get('TenHocPhan') or '(không rõ môn)'} · "
            f"khoa {r.get('TenKhoa') or '(không rõ)'} · HK/NH {r['HocKiNamHoc']} · "
            f"nhóm {r['NhomHP']} · {r['so_sv']} SV"
        )
    return "\n".join(dong)


def _tra_sinh_vien(mssv):
    sv_rows = db.chay(
        """SELECT s.MaSV,
                  TRIM(CONCAT(s.HoSinhVien, ' ', s.TenSinhVien)) AS HoVaTen,
                  s.Lop, s.DiemKT, s.DiemThi,
                  t.MaThongTinDanhSach, t.HocKiNamHoc, t.NhomHP, h.TenHocPhan
           FROM SINHVIEN_EXEL s
           LEFT JOIN THONGTIN_DANHSACH t
                  ON s.MaThongTinDanhSach = t.MaThongTinDanhSach
           LEFT JOIN HOCPHAN h ON t.MaHocPhan = h.MaHocPhan
           WHERE s.MaSV = %s
           ORDER BY t.MaThongTinDanhSach DESC""",
        (mssv,), fetchall=True,
    ) or []
    if not sv_rows:
        return f"## SINH VIÊN {mssv}\n- Không tìm thấy sinh viên này trong hệ thống."

    dong = [f"## SINH VIÊN {mssv} ({sv_rows[0]['HoVaTen']})"]
    for r in sv_rows:
        dong.append(
            f"- Đợt {r['MaThongTinDanhSach']} · {r.get('TenHocPhan') or '(không rõ môn)'} · "
            f"lớp {r.get('Lop') or '?'} · Điểm KT {r['DiemKT']} · Điểm thi {r['DiemThi']}"
        )

    lech = db.chay(
        """SELECT NoiDungNhanDien, NoiDungGoc, TrangThai
           FROM KHONGKHOP WHERE MSSV = %s""",
        (mssv,), fetchall=True,
    ) or []
    if lech:
        dong.append(f"Ca không khớp của SV {mssv}:")
        for r in lech:
            dong.append(
                f"- Nhận diện từ ảnh: \"{r['NoiDungNhanDien']}\" | Gốc Excel: "
                f"\"{r['NoiDungGoc']}\" | Trạng thái: {r['TrangThai']}"
            )
    else:
        dong.append(f"- SV {mssv} không có ca không khớp nào được ghi nhận.")
    return "\n".join(dong)


def _tra_dot(ma_ttds):
    dot = db.chay(
        """SELECT t.MaThongTinDanhSach, t.HocKiNamHoc, t.NhomHP,
                  h.TenHocPhan, k.TenKhoa, COUNT(s.MaSV_Excel_ID) AS so_sv
           FROM THONGTIN_DANHSACH t
           LEFT JOIN HOCPHAN h ON t.MaHocPhan = h.MaHocPhan
           LEFT JOIN KHOA k ON h.MaKhoa = k.MaKhoa
           LEFT JOIN SINHVIEN_EXEL s ON t.MaThongTinDanhSach = s.MaThongTinDanhSach
           WHERE t.MaThongTinDanhSach = %s
           GROUP BY t.MaThongTinDanhSach, t.HocKiNamHoc, t.NhomHP,
                    h.TenHocPhan, k.TenKhoa""",
        (ma_ttds,), fetchone=True,
    )
    if not dot:
        return f"## ĐỢT {ma_ttds}\n- Không tìm thấy đợt này trong hệ thống."
    so_lech = db.chay(
        """SELECT COUNT(*) AS sl FROM KHONGKHOP k
           WHERE k.MSSV IN (SELECT s.MaSV FROM SINHVIEN_EXEL s
                            WHERE s.MaThongTinDanhSach = %s)""",
        (ma_ttds,), fetchone=True,
    )["sl"]
    return (
        f"## ĐỢT {dot['MaThongTinDanhSach']}\n"
        f"- Môn: {dot.get('TenHocPhan') or '(không rõ)'} · khoa {dot.get('TenKhoa') or '(không rõ)'}\n"
        f"- HK/NH: {dot['HocKiNamHoc']} · nhóm {dot['NhomHP']}\n"
        f"- Số SV: {dot['so_sv']} · Số ca không khớp (của các SV trong đợt): {so_lech}"
    )


def _lich_su_cua_toi(ma_tk, gioi_han=10):
    tong = db.chay(
        "SELECT COUNT(*) AS sl FROM LICHSUDOISANH WHERE MaTK = %s",
        (ma_tk,), fetchone=True,
    )["sl"]
    if not tong:
        return ("## LỊCH SỬ ĐỐI SÁNH CỦA NGƯỜI DÙNG HIỆN TẠI\n"
                "- Người dùng này CHƯA chạy phiên đối sánh nào.")

    rows = db.chay(
        """SELECT MaDoiSanh, CheDo, SoAnh, TongDong, SoKhop, SoLech,
                  SoKhongThay, NgayDoiSanh
           FROM LICHSUDOISANH
           WHERE MaTK = %s
           ORDER BY NgayDoiSanh DESC, MaDoiSanh DESC
           LIMIT %s""",
        (ma_tk, gioi_han), fetchall=True,
    ) or []
    dong = [f"## LỊCH SỬ ĐỐI SÁNH CỦA NGƯỜI DÙNG HIỆN TẠI "
            f"({len(rows)} phiên gần nhất / tổng {tong} phiên)"]
    for r in rows:
        ngay = r["NgayDoiSanh"].strftime("%d/%m/%Y %H:%M") if r["NgayDoiSanh"] else "?"
        dong.append(
            f"- Phiên {r['MaDoiSanh']} · {ngay} · chế độ {r['CheDo']} · "
            f"{r['SoAnh']} ảnh, {r['TongDong']} dòng: "
            f"{r['SoKhop']} khớp / {r['SoLech']} lệch / {r['SoKhongThay']} không thấy"
        )
    return "\n".join(dong)


def _lich_su_moi_nguoi(gioi_han=10):
    rows = db.chay(
        """SELECT l.MaDoiSanh, l.CheDo, l.TongDong, l.SoKhop, l.SoLech,
                  l.SoKhongThay, l.NgayDoiSanh,
                  TRIM(CONCAT(tk.HoNguoiDung, ' ', tk.TenNguoiDung)) AS Nguoi
           FROM LICHSUDOISANH l
           LEFT JOIN TAIKHOAN tk ON l.MaTK = tk.MaTK
           ORDER BY l.NgayDoiSanh DESC, l.MaDoiSanh DESC
           LIMIT %s""",
        (gioi_han,), fetchall=True,
    ) or []
    if not rows:
        return ""
    dong = [f"## LỊCH SỬ ĐỐI SÁNH GẦN ĐÂY (TOÀN HỆ THỐNG) - {len(rows)} phiên"]
    for r in rows:
        ngay = r["NgayDoiSanh"].strftime("%d/%m/%Y %H:%M") if r["NgayDoiSanh"] else "?"
        dong.append(
            f"- Phiên {r['MaDoiSanh']} · {ngay} · {r.get('Nguoi') or '(không rõ)'} · "
            f"{r['CheDo']} · {r['TongDong']} dòng: {r['SoKhop']} khớp / "
            f"{r['SoLech']} lệch / {r['SoKhongThay']} không thấy"
        )
    return "\n".join(dong)


def _tra_phien(ma_ds, ma_tk=None, la_quan_tri=False, kem_danh_sach=True):
    p = db.chay(
        """SELECT l.*, TRIM(CONCAT(tk.HoNguoiDung, ' ', tk.TenNguoiDung)) AS NguoiChay
           FROM LICHSUDOISANH l
           LEFT JOIN TAIKHOAN tk ON l.MaTK = tk.MaTK
           WHERE l.MaDoiSanh = %s""",
        (ma_ds,), fetchone=True,
    )
    if not p:
        return f"## PHIÊN ĐỐI SÁNH {ma_ds}\n- Không tìm thấy phiên này trong hệ thống."
    if not la_quan_tri and ma_tk and p["MaTK"] != ma_tk:
        return (f"## PHIÊN ĐỐI SÁNH {ma_ds}\n"
                "- Phiên này thuộc tài khoản KHÁC. Người dùng hiện tại không có quyền xem "
                "(chỉ admin/superadmin xem được phiên của người khác) - hãy từ chối lịch sự.")

    ngay = p["NgayDoiSanh"].strftime("%d/%m/%Y %H:%M") if p["NgayDoiSanh"] else "?"
    dong = [
        f"## PHIÊN ĐỐI SÁNH {p['MaDoiSanh']}",
        f"- Người chạy: {p.get('NguoiChay') or '(không rõ)'} · Ngày: {ngay}",
        f"- Chế độ: {p['CheDo']} · {p['SoAnh']} ảnh · {p['TongDong']} dòng: "
        f"{p['SoKhop']} khớp / {p['SoLech']} lệch / {p['SoKhongThay']} không thấy",
    ]
    lech = db.chay(
        """SELECT MSSV, NoiDungNhanDien, NoiDungGoc, TrangThai
           FROM KHONGKHOP WHERE MaDoiSanh = %s LIMIT 15""",
        (ma_ds,), fetchall=True,
    ) or []
    if lech:
        dong.append(f"Các ca không khớp của phiên (tối đa 15/{p['SoLech']}):")
        for r in lech:
            dong.append(
                f"- SV {r['MSSV']}: nhận diện \"{r['NoiDungNhanDien']}\" | "
                f"gốc Excel \"{r['NoiDungGoc']}\" | {r['TrangThai']}"
            )
    else:
        dong.append("- Phiên này không ghi nhận ca không khớp nào.")

    if not kem_danh_sach:
        return "\n".join(dong)
    try:
        chi_tiet = json.loads(p.get("ChiTiet") or "{}")
    except (TypeError, ValueError):
        chi_tiet = {}
    con_lai = 40
    for i, phieu in enumerate(chi_tiet.get("du_lieu_xuat") or [], 1):
        rows = phieu.get("rows") or []
        if not rows or con_lai <= 0:
            continue
        dong.append(
            f"Danh sách dòng điểm phiếu {i} "
            "(STT · MSSV · họ tên · lớp · điểm KT / điểm thi từ ảnh):")
        for r in rows[:con_lai]:
            dong.append(
                f"- {r.get('stt') or '?'} · {r.get('mssv') or '?'} · "
                f"{r.get('hoten') or '(không rõ tên)'} · lớp {r.get('lop') or '?'} · "
                f"{r.get('diem_kt') or '(trống)'} / {r.get('diem_thi') or '(trống)'}"
                + (" · LỆCH ĐIỂM" if r.get("lech") else "")
            )
        if len(rows) > con_lai:
            dong.append(f"- ... còn {len(rows) - con_lai} dòng nữa (đã cắt bớt).")
        con_lai -= len(rows[:con_lai])
    return "\n".join(dong)


def xay_ngu_canh(cau_hoi, ma_tk=None, vai_tro=None):
    la_quan_tri = vai_tro in ("admin", "superadmin")
    phan = [_tong_quan()]
    ma_phien_moi_nhat = None
    if ma_tk:
        phan.append(_lich_su_cua_toi(ma_tk))
        moi_nhat = db.chay(
            """SELECT MaDoiSanh FROM LICHSUDOISANH WHERE MaTK = %s
               ORDER BY NgayDoiSanh DESC, MaDoiSanh DESC LIMIT 1""",
            (ma_tk,), fetchone=True)
        ma_phien_moi_nhat = moi_nhat["MaDoiSanh"] if moi_nhat else None
    if la_quan_tri:
        toan_bo = _lich_su_moi_nguoi()
        if toan_bo:
            phan.append(toan_bo)
    top = _top_sv_nhieu_lech()
    if top:
        phan.append(top)
    dot_gd = _dot_gan_day()
    if dot_gd:
        phan.append(dot_gd)

    q = cau_hoi or ""

    def _duy_nhat(ds):
        thay, kq = set(), []
        for x in ds:
            if x.upper() not in thay:
                thay.add(x.upper())
                kq.append(x.upper())
        return kq

    ma_phiens = _duy_nhat(re.findall(r"\bLS\d{6,}\b", q, flags=re.IGNORECASE))
    for ma in ma_phiens[:3]:
        phan.append(_tra_phien(ma, ma_tk=ma_tk, la_quan_tri=la_quan_tri))
    q = re.sub(r"\bLS\d{6,}\b", " ", q, flags=re.IGNORECASE)

    if ma_phien_moi_nhat and ma_phien_moi_nhat not in ma_phiens[:3]:
        phan.append(_tra_phien(ma_phien_moi_nhat, ma_tk=ma_tk,
                               la_quan_tri=la_quan_tri, kem_danh_sach=False))

    ma_dots = _duy_nhat(re.findall(r"\b(?:HT|AD|ND)\d{6,}\b", q, flags=re.IGNORECASE))
    for ma in ma_dots[:3]:
        phan.append(_tra_dot(ma))

    q_con_lai = re.sub(r"\b(?:HT|AD|ND)\d{6,}\b", " ", q, flags=re.IGNORECASE)
    mssvs = _duy_nhat(re.findall(r"\b\d{5,12}\b", q_con_lai))
    for mssv in mssvs[:3]:
        phan.append(_tra_sinh_vien(mssv))

    return "\n\n".join(p for p in phan if p)


def tra_loi(lich_su, model=None, ten_nguoi_dung=None, ma_tk=None, vai_tro=None):
    if not lich_su:
        raise TroLyError("Chưa có nội dung tin nhắn.")
    if model not in {m["id"] for m in cau_hinh.DANH_SACH_MODEL}:
        model = cau_hinh.MODEL_MAC_DINH

    van_ban_do = "\n".join(m.get("content", "") for m in reversed(lich_su[-12:]))

    nguoi = ("Người dùng hiện tại: " + ten_nguoi_dung + ".\n") if ten_nguoi_dung else ""
    nguoi += f"Vai trò người dùng hiện tại: {vai_tro or 'user'}.\n\n"
    system = (SYSTEM_PROMPT + "\n\n# DỮ LIỆU TỪ HỆ THỐNG\n" + nguoi
              + xay_ngu_canh(van_ban_do, ma_tk=ma_tk, vai_tro=vai_tro))
    messages = [{"role": m["role"], "content": m["content"]} for m in lich_su[-20:]]

    kq = _goi_gemini(model, system, messages)
    if not kq["text"]:
        kq["text"] = "(Trợ lý không trả về nội dung. Vui lòng thử lại.)"
    return kq
