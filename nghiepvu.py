import os
import re
import json
import shutil
import secrets
import string
import datetime as dt

from werkzeug.security import generate_password_hash

import ketnoi_csdl as db

THU_MUC_GOC = os.path.dirname(os.path.abspath(__file__))
THU_MUC_EXCEL_DOT = os.path.join(THU_MUC_GOC, "static", "uploads", "dot")

_dem = {"n": 0}


def tao_ma(prefix):
    _dem["n"] = (_dem["n"] + 1) % 10000
    return f"{prefix}{dt.datetime.now():%Y%m%d%H%M%S}{_dem['n']:04d}"


def lay_tai_khoan(ma_tk):
    return db.chay("SELECT * FROM TAIKHOAN WHERE MaTK=%s", (ma_tk,), fetchone=True)


def email_da_dung(email, tru_ma_tk=None):
    row = db.chay("SELECT MaTK FROM TAIKHOAN WHERE Email=%s", (email,), fetchone=True)
    return bool(row) and row["MaTK"] != tru_ma_tk


def cap_nhat_tai_khoan(ma_tk, ho, ten, email, so_dt,
                       mat_khau_moi=None, link_anh_moi=None):
    cot = ["HoNguoiDung=%s", "TenNguoiDung=%s", "Email=%s", "SoDienThoai=%s"]
    tham_so = [ho, ten, email, so_dt or None]
    if mat_khau_moi:
        cot.append("MatKhau=%s")
        tham_so.append(generate_password_hash(mat_khau_moi))
    if link_anh_moi:
        cot.append("Link_Avatar=%s")
        tham_so.append(link_anh_moi)
    tham_so.append(ma_tk)
    db.chay(f"UPDATE TAIKHOAN SET {', '.join(cot)} WHERE MaTK=%s",
            tuple(tham_so), commit=True)


AVATAR_MAC_DINH = "/static/avatars/default.png"


def lay_ds_tai_khoan():
    return db.chay(
        "SELECT * FROM TAIKHOAN ORDER BY NgayTao DESC, MaTK DESC", fetchall=True
    ) or []


def dem_admin_active(tru_ma_tk=None):
    if tru_ma_tk:
        row = db.chay(
            "SELECT COUNT(*) AS sl FROM TAIKHOAN "
            "WHERE VaiTro IN ('admin','superadmin') AND TrangThai='active' AND MaTK<>%s",
            (tru_ma_tk,), fetchone=True)
    else:
        row = db.chay(
            "SELECT COUNT(*) AS sl FROM TAIKHOAN "
            "WHERE VaiTro IN ('admin','superadmin') AND TrangThai='active'", fetchone=True)
    return (row or {}).get("sl", 0)


def co_the_quan_ly(vai_tro_thao_tac, vai_tro_muc_tieu):
    if vai_tro_thao_tac == "superadmin":
        return vai_tro_muc_tieu != "superadmin"
    if vai_tro_thao_tac == "admin":
        return vai_tro_muc_tieu == "user"
    return False


def vai_tro_duoc_gan(vai_tro_thao_tac):
    if vai_tro_thao_tac == "superadmin":
        return ("superadmin", "admin", "user")
    if vai_tro_thao_tac == "admin":
        return ("user",)
    return ()


def tao_tai_khoan(ho, ten, email, so_dt, mat_khau, vai_tro):
    ma = tao_ma("TK")
    db.chay(
        "INSERT INTO TAIKHOAN (MaTK, HoNguoiDung, TenNguoiDung, Email, "
        "SoDienThoai, MatKhau, Link_Avatar, VaiTro, TrangThai, NgayTao) "
        "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
        (ma, ho, ten, email, so_dt or None, generate_password_hash(mat_khau),
         AVATAR_MAC_DINH, vai_tro, "active",
         dt.datetime.now().strftime("%Y-%m-%d")),
        commit=True)
    return ma


def admin_sua_tai_khoan(ma_tk, ho, ten, email, so_dt, vai_tro):
    db.chay(
        "UPDATE TAIKHOAN SET HoNguoiDung=%s, TenNguoiDung=%s, Email=%s, "
        "SoDienThoai=%s, VaiTro=%s WHERE MaTK=%s",
        (ho, ten, email, so_dt or None, vai_tro, ma_tk), commit=True)


def dat_trang_thai_tai_khoan(ma_tk, trang_thai):
    db.chay("UPDATE TAIKHOAN SET TrangThai=%s WHERE MaTK=%s",
            (trang_thai, ma_tk), commit=True)


def dat_mat_khau_tai_khoan(ma_tk, mat_khau_moi):
    db.chay("UPDATE TAIKHOAN SET MatKhau=%s WHERE MaTK=%s",
            (generate_password_hash(mat_khau_moi), ma_tk), commit=True)


def tim_tk_theo_email(email):
    return db.chay("SELECT * FROM TAIKHOAN WHERE Email=%s", (email,), fetchone=True)


def dat_mat_khau_theo_email(email, mat_khau_moi):
    db.chay("UPDATE TAIKHOAN SET MatKhau=%s WHERE Email=%s",
            (generate_password_hash(mat_khau_moi), email), commit=True)


def tao_mat_khau_ngau_nhien(do_dai=8):
    bang_ky_tu = string.ascii_letters + string.digits
    return "".join(secrets.choice(bang_ky_tu) for _ in range(do_dai))


def tai_khoan_co_du_lieu(ma_tk):
    for bang in ("THONGTIN_DANHSACH", "LICHSUDOISANH", "CUOCTROTRUYEN"):
        row = db.chay(f"SELECT 1 FROM {bang} WHERE MaTK=%s LIMIT 1",
                      (ma_tk,), fetchone=True)
        if row:
            return True
    return False


def xoa_tai_khoan(ma_tk):
    db.chay("DELETE FROM TAIKHOAN WHERE MaTK=%s", (ma_tk,), commit=True)


_PREFIX_PHIEN_BAN = {"yolo": "PY", "ocr": "PO"}
TT_DANG_DUNG = "Đang dùng"
TT_NGUNG_DUNG = "Ngừng dùng"


def dem_phien_ban(loai):
    prefix = _PREFIX_PHIEN_BAN[loai]
    row = db.chay("SELECT COUNT(*) AS n FROM PHIENBAN WHERE MaPhienBan LIKE %s",
                  (f"{prefix}%",), fetchone=True)
    return (row or {}).get("n") or 0


def them_phien_ban(loai, duong_dan, mota=None):
    prefix = _PREFIX_PHIEN_BAN[loai]
    db.chay(
        "UPDATE PHIENBAN SET TrangThai=%s, NgayDungDung=NOW() "
        "WHERE MaPhienBan LIKE %s AND TrangThai=%s",
        (TT_NGUNG_DUNG, f"{prefix}%", TT_DANG_DUNG), commit=True)
    ten = f"Version {dem_phien_ban(loai) + 1}"
    ma = tao_ma(prefix)
    db.chay(
        "INSERT INTO PHIENBAN (MaPhienBan, TenPhienBan, DuongDan, Mota, "
        "NgayBatDauDung, NgayDungDung, TrangThai) VALUES (%s,%s,%s,%s,NOW(),NULL,%s)",
        (ma, ten, duong_dan, (mota or "").strip(), TT_DANG_DUNG), commit=True)
    return ma, ten


def phien_ban_dang_dung(loai):
    prefix = _PREFIX_PHIEN_BAN[loai]
    return db.chay(
        "SELECT * FROM PHIENBAN WHERE MaPhienBan LIKE %s AND TrangThai=%s "
        "ORDER BY NgayBatDauDung DESC, MaPhienBan DESC LIMIT 1",
        (f"{prefix}%", TT_DANG_DUNG), fetchone=True)


def liet_ke_phien_ban(loai):
    prefix = _PREFIX_PHIEN_BAN[loai]
    return db.chay(
        "SELECT * FROM PHIENBAN WHERE MaPhienBan LIKE %s "
        "ORDER BY NgayBatDauDung DESC, MaPhienBan DESC",
        (f"{prefix}%",), fetchall=True)


def import_hoc_phan(records):
    khoa_map = {}
    for r in records:
        khoa_map.setdefault(r["ma_khoa"], r["ten_khoa"])

    if khoa_map:
        db.chay_nhieu(
            "INSERT IGNORE INTO KHOA (MaKhoa, TenKhoa) VALUES (%s, %s)",
            [(k, v) for k, v in khoa_map.items()],
        )

    hp_rows = [(r["ma_hp"], r["ten_hp"], r["ma_khoa"]) for r in records]
    if hp_rows:
        db.chay_nhieu(
            "INSERT IGNORE INTO HOCPHAN (MaHocPhan, TenHocPhan, MaKhoa) "
            "VALUES (%s, %s, %s)",
            hp_rows,
        )
    return len(khoa_map), len(hp_rows)


def bao_dam_hoc_phan(ma_hp, ten_hp):
    if not ma_hp:
        ma_hp = "HP_KHAC"
        ten_hp = ten_hp or "Học phần khác"
    co = db.chay("SELECT MaHocPhan FROM HOCPHAN WHERE MaHocPhan=%s",
                 (ma_hp,), fetchone=True)
    if co:
        return ma_hp
    db.chay("INSERT IGNORE INTO KHOA (MaKhoa, TenKhoa) VALUES (%s, %s)",
            ("KHAC", "Chưa phân khoa"), commit=True)
    db.chay(
        "INSERT IGNORE INTO HOCPHAN (MaHocPhan, TenHocPhan, MaKhoa) "
        "VALUES (%s, %s, %s)",
        (ma_hp, ten_hp or ma_hp, "KHAC"), commit=True,
    )
    return ma_hp


def _tach_ho_ten(ho_va_ten):
    phan = str(ho_va_ten or "").split()
    if not phan:
        return "", ""
    return " ".join(phan[:-1]), phan[-1]


def _chep_excel_dot(ma_ttds, duong_dan_excel):
    if not duong_dan_excel or not os.path.exists(duong_dan_excel):
        return
    ext = os.path.splitext(duong_dan_excel)[1].lower() or ".xls"
    os.makedirs(THU_MUC_EXCEL_DOT, exist_ok=True)
    try:
        shutil.copy2(duong_dan_excel, os.path.join(THU_MUC_EXCEL_DOT, f"{ma_ttds}{ext}"))
    except OSError:
        pass


def duong_dan_excel_dot(ma_ttds):
    for ext in (".xlsx", ".xls"):
        if os.path.exists(os.path.join(THU_MUC_EXCEL_DOT, f"{ma_ttds}{ext}")):
            return f"/static/uploads/dot/{ma_ttds}{ext}"
    return None


def luu_dot_diem(dot, ma_tk, vai_tro, file_exel=None, prefix=None):
    meta = dot["meta"]
    ma_hp = bao_dam_hoc_phan(meta.get("ma_hp", ""), meta.get("ten_hp", ""))

    if not prefix:
        prefix = "HT" if vai_tro == "admin" else "ND"
    ma_ttds = tao_ma(prefix)

    db.chay(
        """INSERT INTO THONGTIN_DANHSACH
           (MaThongTinDanhSach, HocKiNamHoc, NhomHP, MaTK, MaHocPhan)
           VALUES (%s,%s,%s,%s,%s)""",
        (ma_ttds, meta.get("hoc_ky", "") or "(không rõ)",
         meta.get("nhom", "") or "(không rõ)", ma_tk, ma_hp),
        commit=True,
    )
    _chep_excel_dot(ma_ttds, file_exel)

    sv_rows = []
    for i, sv in enumerate(dot["sinh_vien"]):
        try:
            stt = int(re.sub(r"\D", "", str(sv.get("stt", "")) or "0") or (i + 1))
        except Exception:
            stt = i + 1
        ho, ten = _tach_ho_ten(sv.get("ho_va_ten", "") or sv.get("ma_sv", ""))
        sv_rows.append((
            tao_ma("SV"),
            sv.get("ma_sv", ""),
            stt,
            ho,
            ten,
            sv.get("ngay_sinh", "") or "",
            sv.get("lop", "") or "",
            sv.get("diem_kt", "") or "",
            sv.get("diem_thi", "") or "",
            ma_ttds,
        ))
    if sv_rows:
        db.chay_nhieu(
            """INSERT INTO SINHVIEN_EXEL
               (MaSV_Excel_ID, MaSV, STT, HoSinhVien, TenSinhVien, NgaySinh,
                Lop, DiemKT, DiemThi, MaThongTinDanhSach)
               VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
            sv_rows,
        )
    return ma_ttds, len(sv_rows)


def lay_danh_sach_dot():
    return db.chay(
        """SELECT t.MaThongTinDanhSach, t.HocKiNamHoc, t.NhomHP, t.MaHocPhan,
                  h.TenHocPhan, h.MaKhoa, k.TenKhoa,
                  COUNT(s.MaSV_Excel_ID) AS so_sv,
                  GROUP_CONCAT(DISTINCT NULLIF(s.Lop, '') SEPARATOR ', ') AS cac_lop
           FROM THONGTIN_DANHSACH t
           LEFT JOIN HOCPHAN h ON t.MaHocPhan = h.MaHocPhan
           LEFT JOIN KHOA k ON h.MaKhoa = k.MaKhoa
           LEFT JOIN SINHVIEN_EXEL s ON t.MaThongTinDanhSach = s.MaThongTinDanhSach
           GROUP BY t.MaThongTinDanhSach, t.HocKiNamHoc, t.NhomHP, t.MaHocPhan,
                    h.TenHocPhan, h.MaKhoa, k.TenKhoa
           ORDER BY t.MaThongTinDanhSach DESC""",
        fetchall=True,
    ) or []


def _chuan(s):
    return re.sub(r"\s+", " ", str(s or "").strip().lower())


def tim_dot_khop(mon="", ma_hp="", nam_hoc="", hoc_ky="", nhom=""):
    ds = lay_danh_sach_dot()
    mon_c, mahp_c, nhom_c = _chuan(mon), _chuan(ma_hp), _chuan(nhom)
    nam_c, hk_c = _chuan(nam_hoc), _chuan(hoc_ky)
    best, best_diem = "", 0
    for d in ds:
        diem = 0
        tenhp = _chuan(d.get("TenHocPhan"))
        mahp = _chuan(d.get("MaHocPhan"))
        hknh = _chuan(d.get("HocKiNamHoc"))
        nh = _chuan(d.get("NhomHP"))
        if mahp_c and mahp and mahp_c == mahp:
            diem += 5
        if mon_c and tenhp and (mon_c in tenhp or tenhp in mon_c):
            diem += 3
        if nhom_c and nh and nhom_c == nh:
            diem += 2
        if nam_c and nam_c in hknh:
            diem += 1
        if hk_c and hk_c in hknh:
            diem += 1
        if diem > best_diem:
            best_diem, best = diem, d.get("MaThongTinDanhSach", "")
    return best if best_diem >= 3 else ""


def lay_danh_sach_hoc_phan():
    return db.chay(
        """SELECT h.MaHocPhan, h.TenHocPhan, h.MaKhoa, k.TenKhoa,
                  COUNT(t.MaThongTinDanhSach) AS so_dot
           FROM HOCPHAN h
           LEFT JOIN KHOA k ON h.MaKhoa = k.MaKhoa
           LEFT JOIN THONGTIN_DANHSACH t ON h.MaHocPhan = t.MaHocPhan
           GROUP BY h.MaHocPhan, h.TenHocPhan, h.MaKhoa, k.TenKhoa
           ORDER BY k.TenKhoa, h.MaHocPhan""",
        fetchall=True,
    ) or []


def lay_sinh_vien_theo_dot(ma_ttds):
    return db.chay(
        """SELECT MaSV_Excel_ID, MaSV, STT,
                  TRIM(CONCAT(HoSinhVien, ' ', TenSinhVien)) AS HoVaTen,
                  NgaySinh, Lop, DiemKT, DiemThi
           FROM SINHVIEN_EXEL WHERE MaThongTinDanhSach=%s ORDER BY STT""",
        (ma_ttds,), fetchall=True,
    ) or []


def cap_nhat_diem_dot(ma_ttds, ds_diem):
    if not ds_diem:
        return 0
    return db.chay_nhieu(
        "UPDATE SINHVIEN_EXEL SET DiemKT=%s, DiemThi=%s "
        "WHERE MaSV_Excel_ID=%s AND MaThongTinDanhSach=%s",
        [(r["diem_kt"], r["diem_thi"], r["id"], ma_ttds) for r in ds_diem])


def lay_chi_tiet_dot(ma_ttds):
    return db.chay(
        """SELECT t.MaThongTinDanhSach, t.HocKiNamHoc, t.NhomHP, t.MaHocPhan,
                  h.TenHocPhan, h.MaKhoa, k.TenKhoa,
                  CONCAT(tk.HoNguoiDung, ' ', tk.TenNguoiDung) AS NguoiTao,
                  tk.VaiTro AS VaiTroNguoiTao,
                  COUNT(s.MaSV_Excel_ID) AS so_sv
           FROM THONGTIN_DANHSACH t
           LEFT JOIN HOCPHAN h ON t.MaHocPhan = h.MaHocPhan
           LEFT JOIN KHOA k ON h.MaKhoa = k.MaKhoa
           LEFT JOIN TAIKHOAN tk ON t.MaTK = tk.MaTK
           LEFT JOIN SINHVIEN_EXEL s ON t.MaThongTinDanhSach = s.MaThongTinDanhSach
           WHERE t.MaThongTinDanhSach = %s
           GROUP BY t.MaThongTinDanhSach, t.HocKiNamHoc, t.NhomHP, t.MaHocPhan,
                    h.TenHocPhan, h.MaKhoa, k.TenKhoa,
                    tk.HoNguoiDung, tk.TenNguoiDung, tk.VaiTro""",
        (ma_ttds,), fetchone=True,
    )


def luu_khong_khop(ket_qua, ma_doi_sanh):
    if not ma_doi_sanh:
        return 0
    so = 0
    for r in ket_qua:
        if r.get("trang_thai") != "KHÔNG KHỚP":
            continue
        mssv = (r.get("mssv_goc") or "").strip()
        if not mssv:
            continue
        db.chay(
            """INSERT INTO KHONGKHOP
               (MaKhongKhop, DuongDanAnh, NoiDungNhanDien, NoiDungGoc,
                TrangThai, MSSV, MaDoiSanh)
               VALUES (%s,%s,%s,%s,%s,%s,%s)""",
            (tao_ma("KK"), r.get("crop_url", "")[:500],
             r.get("noi_dung_nhan_dien", "")[:1000],
             r.get("noi_dung_goc", "")[:1000],
             "Chưa xử lý", mssv[:50], ma_doi_sanh),
            commit=True,
        )
        so += 1
    return so


def luu_lich_su_doi_sanh(ma_tk, che_do, thong_ke, khoi_anh, du_lieu_xuat=None):
    ma = tao_ma("LS")
    chi_tiet = json.dumps({
        "che_do": che_do,
        "khoi_anh": khoi_anh,
        "du_lieu_xuat": du_lieu_xuat or [],
        "thong_ke": thong_ke,
    }, ensure_ascii=False)
    db.chay(
        """INSERT INTO LICHSUDOISANH
           (MaDoiSanh, MaTK, CheDo, SoAnh, TongDong, SoKhop, SoLech,
            SoKhongThay, ChiTiet, NgayDoiSanh)
           VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
        (ma, ma_tk, che_do, len(khoi_anh),
         thong_ke.get("tong", 0), thong_ke.get("khop", 0),
         thong_ke.get("lech", 0), thong_ke.get("khong_thay", 0),
         chi_tiet, _bay_gio()),
        commit=True,
    )
    return ma


def luu_tai_tep(ma_doi_sanh, ds_tep):
    if not ma_doi_sanh:
        return 0
    rows = []
    for t in ds_tep or []:
        duong_dan = (t.get("duong_dan") or "").strip()
        if not duong_dan:
            continue
        loai = "E" if t.get("loai") == "E" else "A"
        ten = (t.get("ten") or os.path.basename(duong_dan))[:255]
        rows.append((tao_ma(loai), ten, duong_dan[:500], ma_doi_sanh))
    if rows:
        db.chay_nhieu(
            "INSERT INTO TAITEP (MaTep, TenTep, DuongDan, MaDoiSanh) "
            "VALUES (%s,%s,%s,%s)", rows)
    return len(rows)


def lay_ds_lich_su(ma_tk=None, vai_tro=None):
    sql = """SELECT l.MaDoiSanh, l.CheDo, l.SoAnh, l.TongDong, l.SoKhop,
                    l.SoLech, l.SoKhongThay, l.NgayDoiSanh, l.MaTK,
                    CONCAT(tk.HoNguoiDung, ' ', tk.TenNguoiDung) AS NguoiDoiSanh,
                    tk.VaiTro AS VaiTroNguoi
             FROM LICHSUDOISANH l
             LEFT JOIN TAIKHOAN tk ON l.MaTK = tk.MaTK"""
    if vai_tro in ("admin", "superadmin"):
        return db.chay(sql + " ORDER BY l.NgayDoiSanh DESC, l.MaDoiSanh DESC",
                       fetchall=True) or []
    return db.chay(
        sql + " WHERE l.MaTK=%s ORDER BY l.NgayDoiSanh DESC, l.MaDoiSanh DESC",
        (ma_tk,), fetchall=True) or []


def lay_lich_su(ma_doi_sanh):
    row = db.chay(
        """SELECT l.*, CONCAT(tk.HoNguoiDung, ' ', tk.TenNguoiDung) AS NguoiDoiSanh
           FROM LICHSUDOISANH l
           LEFT JOIN TAIKHOAN tk ON l.MaTK = tk.MaTK
           WHERE l.MaDoiSanh=%s""",
        (ma_doi_sanh,), fetchone=True)
    if not row:
        return None
    try:
        row["chi_tiet"] = json.loads(row.get("ChiTiet") or "{}")
    except Exception:
        row["chi_tiet"] = {}
    return row


def xoa_lich_su(ma_doi_sanh):
    teps = db.chay("SELECT DuongDan FROM TAITEP WHERE MaDoiSanh=%s",
                   (ma_doi_sanh,), fetchall=True) or []
    for t in teps:
        link = (t.get("DuongDan") or "").lstrip("/")
        if not link.startswith("static/uploads/"):
            continue
        try:
            os.remove(os.path.join(THU_MUC_GOC, *link.split("/")))
        except OSError:
            pass
    db.chay("DELETE FROM LICHSUDOISANH WHERE MaDoiSanh=%s",
            (ma_doi_sanh,), commit=True)


def _bay_gio():
    return dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def tao_cuoc_tc(ma_tk, tieu_de="Cuộc trò chuyện mới"):
    ma = tao_ma("CTC")
    now = _bay_gio()
    db.chay(
        """INSERT INTO CUOCTROTRUYEN
           (MaCuocTroTruyen, TieuDe, MaTK, NgayTao, NgayCapNhat)
           VALUES (%s,%s,%s,%s,%s)""",
        (ma, tieu_de[:255], ma_tk, now, now), commit=True,
    )
    return ma


def lay_cuoc_tc(ma_cuoc):
    return db.chay(
        "SELECT MaCuocTroTruyen, TieuDe, MaTK FROM CUOCTROTRUYEN "
        "WHERE MaCuocTroTruyen=%s",
        (ma_cuoc,), fetchone=True,
    )


def lay_ds_cuoc_tc(ma_tk):
    return db.chay(
        """SELECT MaCuocTroTruyen, TieuDe, NgayCapNhat, Ghim
           FROM CUOCTROTRUYEN WHERE MaTK=%s
           ORDER BY Ghim DESC, NgayCapNhat DESC, MaCuocTroTruyen DESC""",
        (ma_tk,), fetchall=True,
    ) or []


def dat_ghim(ma_cuoc, ghim):
    db.chay("UPDATE CUOCTROTRUYEN SET Ghim=%s WHERE MaCuocTroTruyen=%s",
            (1 if ghim else 0, ma_cuoc), commit=True)


def lay_tin_nhan(ma_cuoc):
    return db.chay(
        """SELECT VaiTro, NoiDung FROM TINNHAN
           WHERE MaCuocTroTruyen=%s ORDER BY NgayTao, MaTinNhan""",
        (ma_cuoc,), fetchall=True,
    ) or []


def them_tin_nhan(ma_cuoc, vai_tro, noi_dung):
    ma = tao_ma("TN")
    now = _bay_gio()
    db.chay(
        """INSERT INTO TINNHAN (MaTinNhan, MaCuocTroTruyen, VaiTro, NoiDung, NgayTao)
           VALUES (%s,%s,%s,%s,%s)""",
        (ma, ma_cuoc, vai_tro, noi_dung, now), commit=True,
    )
    db.chay("UPDATE CUOCTROTRUYEN SET NgayCapNhat=%s WHERE MaCuocTroTruyen=%s",
            (now, ma_cuoc), commit=True)
    return ma


def doi_tieu_de(ma_cuoc, tieu_de):
    db.chay("UPDATE CUOCTROTRUYEN SET TieuDe=%s WHERE MaCuocTroTruyen=%s",
            (tieu_de[:255], ma_cuoc), commit=True)


def xoa_assistant_cuoi(ma_cuoc):
    db.chay(
        """DELETE FROM TINNHAN WHERE MaTinNhan = (
               SELECT x.MaTinNhan FROM (
                   SELECT MaTinNhan FROM TINNHAN
                   WHERE MaCuocTroTruyen=%s AND VaiTro='assistant'
                   ORDER BY NgayTao DESC, MaTinNhan DESC LIMIT 1
               ) x
           )""",
        (ma_cuoc,), commit=True,
    )


def xoa_cuoc_tc(ma_cuoc):
    db.chay("DELETE FROM TINNHAN WHERE MaCuocTroTruyen=%s", (ma_cuoc,), commit=True)
    db.chay("DELETE FROM CUOCTROTRUYEN WHERE MaCuocTroTruyen=%s",
            (ma_cuoc,), commit=True)
