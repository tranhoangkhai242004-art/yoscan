import ketnoi_csdl as db

BANG = ["KHONGKHOP", "TAITEP", "LICHSUDOISANH", "SINHVIEN_EXEL",
        "THONGTIN_DANHSACH"]


def dem(bang):
    try:
        return db.chay(f"SELECT COUNT(*) AS sl FROM {bang}", fetchone=True)["sl"]
    except Exception:
        return "?"


def main():
    try:
        db.chay("SELECT 1 AS x", fetchone=True)
    except Exception as e:
        print("[LỖI] Không kết nối được CSDL. Hãy bật MySQL trong XAMPP rồi chạy lại.")
        print("Chi tiết:", e)
        raise SystemExit(1)

    print("Trước khi xóa:")
    for b in BANG:
        print(f"  - {b}: {dem(b)} dòng")

    for b in BANG:
        db.chay(f"DELETE FROM {b}", commit=True)

    print("Sau khi xóa:")
    for b in BANG:
        print(f"  - {b}: {dem(b)} dòng")

    print("\n[OK] Đã xóa sạch dữ liệu bảng điểm (đợt + sinh viên + không khớp).")
    print("Giữ nguyên: tài khoản, khoa, học phần. Bạn có thể import lại.")


if __name__ == "__main__":
    main()
