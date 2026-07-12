import os
import mysql.connector
from mysql.connector import Error
from werkzeug.security import generate_password_hash

TEN_DB = "phanmemrasoat"

DB_CONFIG = {
    "host": "localhost",
    "port": 3306,
    "user": "root",
    "password": "",
    "database": TEN_DB,
}

THU_MUC = os.path.dirname(os.path.abspath(__file__))
SCHEMA_FILE = os.path.join(THU_MUC, "schema.sql")


def tao_db_neu_chua_co():
    cfg = {k: v for k, v in DB_CONFIG.items() if k != "database"}
    conn = mysql.connector.connect(**cfg)
    cursor = conn.cursor()
    cursor.execute(
        f"CREATE DATABASE IF NOT EXISTS `{TEN_DB}` "
        "CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;"
    )
    cursor.close()
    conn.close()


def ket_noi():
    try:
        tao_db_neu_chua_co()
        conn = mysql.connector.connect(**DB_CONFIG)
        if conn.is_connected():
            return conn
    except Error as e:
        print(f"[LOI] Khong the ket noi: {e}")
        return None


def chay(sql, params=None, fetchone=False, fetchall=False, commit=False,
         dictionary=True):
    conn = ket_noi()
    if conn is None:
        raise RuntimeError("Không kết nối được CSDL. Đã bật MySQL trong XAMPP chưa?")
    cur = conn.cursor(dictionary=dictionary)
    try:
        cur.execute(sql, params or ())
        kq = None
        if fetchone:
            kq = cur.fetchone()
        elif fetchall:
            kq = cur.fetchall()
        if commit:
            conn.commit()
        return kq
    finally:
        cur.close()
        conn.close()


def chay_nhieu(sql, danh_sach_params):
    conn = ket_noi()
    if conn is None:
        raise RuntimeError("Không kết nối được CSDL.")
    cur = conn.cursor()
    try:
        cur.executemany(sql, danh_sach_params)
        conn.commit()
        return cur.rowcount
    finally:
        cur.close()
        conn.close()


def _chay_schema():
    conn = ket_noi()
    if conn is None:
        raise RuntimeError("Không kết nối được CSDL khi khởi tạo schema.")
    cur = conn.cursor()
    with open(SCHEMA_FILE, "r", encoding="utf-8") as f:
        sql_text = f.read()
    for stmt in sql_text.split(";"):
        if stmt.strip():
            try:
                cur.execute(stmt)
            except Exception:
                pass
    conn.commit()
    cur.close()
    conn.close()


def khoi_tao_csdl():
    _sao_luu_truoc_di_tru()
    _doi_ten_bang_cu()
    _chay_schema()
    _di_tru()
    _chay_schema()
    _tao_tai_khoan_mau()


def _thu(sql):
    try:
        chay(sql, commit=True)
        return True
    except Exception:
        return False


def _co_cot(bang, cot):
    try:
        row = chay(
            "SELECT COUNT(*) AS sl FROM information_schema.COLUMNS "
            "WHERE TABLE_SCHEMA=DATABASE() AND TABLE_NAME=%s AND COLUMN_NAME=%s",
            (bang, cot), fetchone=True)
        return bool(row and row["sl"])
    except Exception:
        return False


def _xoa_moi_khoa_ngoai(bang):
    try:
        rows = chay(
            "SELECT CONSTRAINT_NAME AS ten FROM information_schema.TABLE_CONSTRAINTS "
            "WHERE TABLE_SCHEMA=DATABASE() AND TABLE_NAME=%s "
            "AND CONSTRAINT_TYPE='FOREIGN KEY'",
            (bang,), fetchall=True) or []
    except Exception:
        rows = []
    for r in rows:
        _thu(f"ALTER TABLE {bang} DROP FOREIGN KEY `{r['ten']}`")


def _doi_ten_bang_cu():
    _thu("RENAME TABLE LICHSU_DOISANH TO LICHSUDOISANH")
    _thu("RENAME TABLE CUOCTROCHUYEN TO CUOCTROTRUYEN")


def _di_tru():
    _thu("ALTER TABLE HOCPHAN CHANGE MaHP MaHocPhan VARCHAR(50) NOT NULL")
    _thu("ALTER TABLE HOCPHAN CHANGE TenHP TenHocPhan VARCHAR(255) NOT NULL")

    _thu("ALTER TABLE TAIKHOAN CHANGE LinkAnhDaiDien Link_Avatar VARCHAR(500) NOT NULL")
    if _co_cot("TAIKHOAN", "NgayTao"):
        _thu("ALTER TABLE TAIKHOAN MODIFY NgayTao DATE NOT NULL")
    _thu("ALTER TABLE TAIKHOAN MODIFY SoDienThoai VARCHAR(20) NULL AFTER TenNguoiDung")

    _thu("ALTER TABLE THONGTIN_DANHSACH CHANGE MaTT_DS MaThongTinDanhSach "
         "VARCHAR(50) NOT NULL")
    _thu("ALTER TABLE THONGTIN_DANHSACH CHANGE Hocki_NamHoc HocKiNamHoc "
         "VARCHAR(50) NOT NULL")
    _thu("ALTER TABLE THONGTIN_DANHSACH CHANGE NhomHocPhan NhomHP "
         "VARCHAR(50) NOT NULL")
    _thu("ALTER TABLE THONGTIN_DANHSACH CHANGE MaHP MaHocPhan VARCHAR(50) NOT NULL")
    _chep_file_excel_dot()
    _thu("ALTER TABLE THONGTIN_DANHSACH DROP COLUMN Fileexel")
    _thu("ALTER TABLE THONGTIN_DANHSACH DROP COLUMN AnhTaiLen")

    _thu("ALTER TABLE SINHVIEN_EXEL CHANGE MaTT_DS MaThongTinDanhSach "
         "VARCHAR(50) NOT NULL")
    if _co_cot("SINHVIEN_EXEL", "HoVaTen"):
        _thu("ALTER TABLE SINHVIEN_EXEL ADD COLUMN HoSinhVien VARCHAR(255) "
             "NOT NULL DEFAULT '' AFTER STT")
        _thu("ALTER TABLE SINHVIEN_EXEL ADD COLUMN TenSinhVien VARCHAR(255) "
             "NOT NULL DEFAULT '' AFTER HoSinhVien")
        _thu("UPDATE SINHVIEN_EXEL SET "
             "TenSinhVien = SUBSTRING_INDEX(TRIM(HoVaTen), ' ', -1), "
             "HoSinhVien = TRIM(SUBSTRING_INDEX(TRIM(HoVaTen), ' ', "
             "CHAR_LENGTH(TRIM(HoVaTen)) - CHAR_LENGTH(REPLACE(TRIM(HoVaTen), ' ', ''))))")
        _thu("ALTER TABLE SINHVIEN_EXEL DROP COLUMN HoVaTen")
        _thu("ALTER TABLE SINHVIEN_EXEL MODIFY HoSinhVien VARCHAR(255) NOT NULL")
        _thu("ALTER TABLE SINHVIEN_EXEL MODIFY TenSinhVien VARCHAR(255) NOT NULL")

    if _co_cot("LICHSUDOISANH", "NgayDoiSanh"):
        _thu("ALTER TABLE LICHSUDOISANH MODIFY NgayDoiSanh DATETIME NOT NULL")

    if _co_cot("KHONGKHOP", "MaSV_Excel_ID"):
        _thu("ALTER TABLE KHONGKHOP ADD COLUMN MSSV VARCHAR(50) NOT NULL "
             "DEFAULT '' AFTER TrangThai")
        _thu("UPDATE KHONGKHOP k JOIN SINHVIEN_EXEL s "
             "ON k.MaSV_Excel_ID = s.MaSV_Excel_ID SET k.MSSV = s.MaSV")
        _gom_khong_khop_mo_coi()
        _xoa_moi_khoa_ngoai("KHONGKHOP")
        _thu("ALTER TABLE KHONGKHOP DROP COLUMN MaSV_Excel_ID")
        _thu("ALTER TABLE KHONGKHOP DROP COLUMN NgayTao")
        _thu("ALTER TABLE KHONGKHOP MODIFY MSSV VARCHAR(50) NOT NULL")
        _thu("ALTER TABLE KHONGKHOP ADD INDEX idx_kk_mssv (MSSV)")
        _thu("ALTER TABLE KHONGKHOP MODIFY MaDoiSanh VARCHAR(50) NOT NULL")
        _thu("ALTER TABLE KHONGKHOP ADD CONSTRAINT fk_kk_doisanh "
             "FOREIGN KEY (MaDoiSanh) REFERENCES LICHSUDOISANH(MaDoiSanh) "
             "ON DELETE CASCADE")

    if _co_cot("PHIENBAN", "NgayBD"):
        row = None
        try:
            row = chay("SELECT COUNT(*) AS sl FROM PHIENBAN", fetchone=True)
        except Exception:
            pass
        if not row or not row["sl"]:
            _thu("DROP TABLE PHIENBAN")
    if _co_cot("PHIENBAN", "TenPhienBan"):
        _thu("ALTER TABLE PHIENBAN MODIFY TenPhienBan VARCHAR(255) NOT NULL")
        _thu("ALTER TABLE PHIENBAN MODIFY DuongDan VARCHAR(500) NOT NULL")
        _thu("UPDATE PHIENBAN SET Mota='' WHERE Mota IS NULL")
        _thu("ALTER TABLE PHIENBAN MODIFY Mota VARCHAR(1000) NOT NULL")
        _thu("ALTER TABLE PHIENBAN MODIFY TrangThai VARCHAR(50) NOT NULL")
        _thu("UPDATE PHIENBAN SET TrangThai='Đang dùng' WHERE TrangThai='1'")
        _thu("UPDATE PHIENBAN SET TrangThai='Ngừng dùng' WHERE TrangThai='0'")

    _thu("ALTER TABLE CUOCTROTRUYEN ADD COLUMN Ghim INT NOT NULL DEFAULT 0")
    _thu("ALTER TABLE CUOCTROTRUYEN CHANGE MaCuocTC MaCuocTroTruyen "
         "VARCHAR(50) NOT NULL")
    if _co_cot("CUOCTROTRUYEN", "NgayTao"):
        _thu("ALTER TABLE CUOCTROTRUYEN MODIFY NgayTao DATETIME NOT NULL")
        _thu("ALTER TABLE CUOCTROTRUYEN MODIFY NgayCapNhat DATETIME NOT NULL")
    _thu("ALTER TABLE TINNHAN CHANGE MaCuocTC MaCuocTroTruyen VARCHAR(50) NOT NULL")
    if _co_cot("TINNHAN", "NgayTao"):
        _thu("ALTER TABLE TINNHAN MODIFY NgayTao DATETIME NOT NULL")

    for bang in ("CAUHINH", "MAXACNHAN"):
        try:
            row = chay(f"SELECT COUNT(*) AS sl FROM {bang}", fetchone=True)
            if row is not None and not row["sl"]:
                _thu(f"DROP TABLE {bang}")
        except Exception:
            pass


def _sao_luu_truoc_di_tru():
    cau_truc_cu = (_co_cot("SINHVIEN_EXEL", "HoVaTen")
                   or _co_cot("KHONGKHOP", "MaSV_Excel_ID")
                   or _co_cot("TAIKHOAN", "LinkAnhDaiDien"))
    try:
        cau_truc_cu = cau_truc_cu or bool(chay(
            "SELECT COUNT(*) AS sl FROM information_schema.TABLES "
            "WHERE TABLE_SCHEMA=DATABASE() AND TABLE_NAME IN "
            "('LICHSU_DOISANH','CUOCTROCHUYEN')", fetchone=True)["sl"])
    except Exception:
        pass
    if not cau_truc_cu:
        return
    import json
    import datetime
    try:
        bang_rows = chay(
            "SELECT TABLE_NAME AS ten FROM information_schema.TABLES "
            "WHERE TABLE_SCHEMA=DATABASE()", fetchall=True) or []
        du_lieu = {}
        for b in bang_rows:
            ten = b["ten"]
            rows = chay(f"SELECT * FROM `{ten}`", fetchall=True) or []
            du_lieu[ten] = [
                {k: (str(v) if isinstance(v, (datetime.date, datetime.datetime,
                                              datetime.timedelta, bytes)) else v)
                 for k, v in r.items()} for r in rows]
        thu_muc = os.path.join(THU_MUC, "sao_luu")
        os.makedirs(thu_muc, exist_ok=True)
        ten_file = os.path.join(
            thu_muc,
            f"csdl_truoc_di_tru_{datetime.datetime.now():%Y%m%d_%H%M%S}.json")
        with open(ten_file, "w", encoding="utf-8") as f:
            json.dump(du_lieu, f, ensure_ascii=False, indent=1)
        print(f"[OK] Da sao luu du lieu truoc di tru: {ten_file}")
    except Exception as e:
        raise RuntimeError(f"Khong sao luu duoc du lieu truoc di tru: {e}")


def _gom_khong_khop_mo_coi():
    try:
        row = chay(
            "SELECT COUNT(*) AS sl FROM KHONGKHOP WHERE MaDoiSanh IS NULL "
            "OR MaDoiSanh NOT IN (SELECT MaDoiSanh FROM LICHSUDOISANH)",
            fetchone=True)
        if not row or not row["sl"]:
            return
        tk = chay(
            "SELECT MaTK FROM TAIKHOAN "
            "ORDER BY (VaiTro='superadmin') DESC, (VaiTro='admin') DESC, MaTK "
            "LIMIT 1", fetchone=True)
        if not tk:
            return
        chay("INSERT IGNORE INTO LICHSUDOISANH "
             "(MaDoiSanh, MaTK, CheDo, SoAnh, TongDong, SoKhop, SoLech, "
             " SoKhongThay, ChiTiet, NgayDoiSanh) "
             "VALUES ('LSLUUTRU', %s, 'Lưu trữ (di trú)', 0, 0, 0, 0, 0, NULL, NOW())",
             (tk["MaTK"],), commit=True)
        chay("UPDATE KHONGKHOP SET MaDoiSanh='LSLUUTRU' WHERE MaDoiSanh IS NULL "
             "OR MaDoiSanh NOT IN (SELECT MaDoiSanh FROM LICHSUDOISANH)",
             commit=True)
    except Exception:
        pass


def _chep_file_excel_dot():
    import shutil
    try:
        rows = chay("SELECT MaThongTinDanhSach, Fileexel FROM THONGTIN_DANHSACH "
                    "WHERE Fileexel IS NOT NULL AND Fileexel <> ''",
                    fetchall=True) or []
    except Exception:
        return
    if not rows:
        return
    thu_muc = os.path.join(THU_MUC, "static", "uploads", "dot")
    os.makedirs(thu_muc, exist_ok=True)
    for r in rows:
        link = (r["Fileexel"] or "").lstrip("/")
        nguon = os.path.join(THU_MUC, *link.split("/"))
        ext = os.path.splitext(nguon)[1] or ".xls"
        dich = os.path.join(thu_muc, f"{r['MaThongTinDanhSach']}{ext}")
        try:
            if os.path.exists(nguon) and not os.path.exists(dich):
                shutil.copy2(nguon, dich)
        except OSError:
            pass


def _tao_tai_khoan_mau():
    so_tk = chay("SELECT COUNT(*) AS sl FROM TAIKHOAN", fetchone=True)["sl"]
    if so_tk and so_tk > 0:
        return

    mau = [
        ("ADMIN001", "Quản Trị", "Hệ Thống", "admin@truong.edu.vn", "0900000001",
         generate_password_hash("admin123"), "/static/avatars/default.png",
         "superadmin", "active", "2026-06-11"),
        ("ADMIN002", "Nguyễn Văn", "A", "quantri@truong.edu.vn", "0900000002",
         generate_password_hash("quantri123"), "/static/avatars/default.png",
         "admin", "active", "2026-06-11"),
        ("USER0001", "Nguyễn Văn", "B", "user@truong.edu.vn", "0900000003",
         generate_password_hash("user123"), "/static/avatars/default.png",
         "user", "active", "2026-06-11"),
    ]
    chay_nhieu(
        """INSERT INTO TAIKHOAN
           (MaTK, HoNguoiDung, TenNguoiDung, Email, SoDienThoai, MatKhau,
            Link_Avatar, VaiTro, TrangThai, NgayTao)
           VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
        mau,
    )
    print("[OK] Da tao tai khoan mau: admin@truong.edu.vn / admin123 (superadmin), "
          "quantri@truong.edu.vn / quantri123 (admin), "
          "user@truong.edu.vn / user123")


if __name__ == "__main__":
    conn = ket_noi()
    if conn:
        print(f"[OK] Ket noi thanh cong toi CSDL '{TEN_DB}'")
        khoi_tao_csdl()
        cur = conn.cursor()
        cur.execute("SHOW TABLES;")
        bang = cur.fetchall()
        print("Cac bang hien co:", [b[0] for b in bang] or "(chua co bang nao)")
        cur.close()
        conn.close()
        print("Da khoi tao xong.")
