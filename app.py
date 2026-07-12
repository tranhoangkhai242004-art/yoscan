import os
import re
import json
import time
import random
from functools import wraps

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

from flask import (Flask, render_template, request, redirect, url_for,
                   session, flash, jsonify, send_file)
from werkzeug.utils import secure_filename
from werkzeug.security import check_password_hash

import ketnoi_csdl as db
import excel_utils
import nghiepvu
import core_model
import cau_hinh
import tro_ly
import gui_email
import hang_doi

app = Flask(__name__)
app.secret_key = os.environ.get("FLASK_SECRET_KEY", "doi-thanh-mot-chuoi-bi-mat-ngau-nhien")
app.config["MAX_CONTENT_LENGTH"] = 200 * 1024 * 1024
app.config["TEMPLATES_AUTO_RELOAD"] = True

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
UPLOAD_DIR = os.path.join(BASE_DIR, "static", "uploads")
AVATAR_DIR = os.path.join(BASE_DIR, "static", "avatars")
os.makedirs(UPLOAD_DIR, exist_ok=True)
os.makedirs(AVATAR_DIR, exist_ok=True)

ANH_EXT = {".png", ".jpg", ".jpeg", ".bmp", ".webp"}
EXCEL_EXT = {".xls", ".xlsx"}
PDF_EXT = {".pdf"}

_TEN_TRANG_RE = re.compile(r"^(\d+)\s*[_\-]\s*(\d+)$")


@app.context_processor
def _tien_ich_mau():
    def static_v(filename):
        duong_dan = os.path.join(app.static_folder, filename)
        try:
            v = int(os.path.getmtime(duong_dan))
        except OSError:
            v = 0
        return url_for("static", filename=filename, v=v)
    return {"static_v": static_v}


def dang_nhap_yeu_cau(f):
    @wraps(f)
    def wrap(*a, **k):
        if "ma_tk" not in session:
            return redirect(url_for("login", next=request.path))
        return f(*a, **k)
    return wrap


def admin_yeu_cau(f):
    @wraps(f)
    def wrap(*a, **k):
        if "ma_tk" not in session:
            return redirect(url_for("login"))
        if session.get("vai_tro") not in ("admin", "superadmin"):
            flash("Chức năng này chỉ dành cho quản trị viên.", "error")
            return redirect(url_for("home"))
        return f(*a, **k)
    return wrap


def xep_hang_ra_soat(json_loi=False):
    def deco(f):
        @wraps(f)
        def wrap(*a, **k):
            token = (request.form.get("tien_do_token") or "").strip() \
                or f"tk-{session.get('ma_tk', 'khach')}"
            try:
                with hang_doi.xep_hang(token):
                    return f(*a, **k)
            except hang_doi.HangDoiQuaTai:
                msg = ("Hệ thống đang có nhiều yêu cầu rà soát, vui lòng thử "
                       "lại sau ít phút.")
                if json_loi:
                    return jsonify({"error": msg}), 503
                flash(msg, "error")
                return redirect(url_for("doi_sanh"))
        return wrap
    return deco


@app.route("/tien-trinh/<token>")
def tien_trinh(token):
    return jsonify(hang_doi.tien_trinh(token) or {})


@app.context_processor
def bien_chung():
    return {
        "nguoi_dung": {
            "ma_tk": session.get("ma_tk"),
            "ho_ten": session.get("ho_ten"),
            "vai_tro": session.get("vai_tro"),
            "email": session.get("email"),
            "avatar": session.get("avatar"),
            "la_quan_tri": session.get("vai_tro") in ("admin", "superadmin"),
        }
    }


def _luu_file(file, thu_muc=UPLOAD_DIR):
    ten = f"{int(time.time()*1000)}_{secure_filename(file.filename)}"
    duong_dan = os.path.join(thu_muc, ten)
    file.save(duong_dan)
    return duong_dan, f"/static/uploads/{ten}"


def _luu_avatar(file, ma_tk):
    ext = os.path.splitext(file.filename or "")[1].lower()
    if ext not in ANH_EXT:
        return None
    ten = f"av_{secure_filename(str(ma_tk))}_{int(time.time()*1000)}{ext}"
    file.save(os.path.join(AVATAR_DIR, ten))
    return f"/static/avatars/{ten}"


def _xoa_avatar_cu(link):
    if not link or not link.startswith("/static/avatars/"):
        return
    ten = os.path.basename(link)
    if ten in ("", "default.png"):
        return
    try:
        os.remove(os.path.join(AVATAR_DIR, ten))
    except OSError:
        pass


@app.route("/")
def index():
    return redirect(url_for("doi_sanh") if "ma_tk" in session else url_for("home"))


def _trang_dang_nhap(email=""):
    return render_template(
        "login.html", email=email,
        qmk_show_otp=session.get("qmk_show_otp", False),
        qmk_email=session.get("qmk_email", ""),
        mat_khau_moi=session.pop("mat_khau_moi_vua_cap", None),
    )


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = (request.form.get("email") or "").strip()
        mat_khau = request.form.get("mat_khau") or ""
        tk = db.chay("SELECT * FROM TAIKHOAN WHERE Email=%s", (email,), fetchone=True)
        if not tk or not check_password_hash(tk["MatKhau"], mat_khau):
            flash("Email hoặc mật khẩu không đúng.", "error")
            return _trang_dang_nhap(email)
        if tk["TrangThai"] != "active":
            flash("Tài khoản đã bị khoá.", "error")
            return _trang_dang_nhap(email)

        session["ma_tk"] = tk["MaTK"]
        session["ho_ten"] = f"{tk['HoNguoiDung']} {tk['TenNguoiDung']}".strip()
        session["vai_tro"] = tk["VaiTro"]
        session["email"] = tk["Email"]
        session["avatar"] = tk["Link_Avatar"]
        flash(f"Xin chào {session['ho_ten']}!", "success")
        nxt = request.args.get("next")
        return redirect(nxt or url_for("home"))

    if "ma_tk" in session:
        return redirect(url_for("home"))
    return _trang_dang_nhap()


@app.route("/logout")
def logout():
    session.clear()
    flash("Đã đăng xuất.", "success")
    return redirect(url_for("login"))


@app.route("/quen-mat-khau/gui-ma", methods=["POST"])
def quen_mat_khau_gui_ma():
    email = (request.form.get("email") or "").strip()
    tk = nghiepvu.tim_tk_theo_email(email)
    if not tk:
        flash("Email không tồn tại!", "error")
        return redirect(url_for("login"))

    ma = f"{random.randint(100000, 999999)}"
    try:
        gui_email.gui_ma_xac_nhan(email, ma)
    except Exception as e:
        flash(f"Không gửi được email: {e}", "error")
        return redirect(url_for("login"))

    session["qmk_otp"] = ma
    session["qmk_email"] = email
    session["qmk_show_otp"] = True
    flash("Mã xác thực đã gửi qua Gmail.", "success")
    return redirect(url_for("login"))


@app.route("/quen-mat-khau/xac-nhan-otp", methods=["POST"])
def quen_mat_khau_xac_nhan_otp():
    ma_nhap = (request.form.get("otp_code") or "").strip()
    email = session.get("qmk_email")

    if email and ma_nhap and ma_nhap == session.get("qmk_otp"):
        mat_khau_moi = nghiepvu.tao_mat_khau_ngau_nhien()
        nghiepvu.dat_mat_khau_theo_email(email, mat_khau_moi)
        session.pop("qmk_otp", None)
        session.pop("qmk_email", None)
        session.pop("qmk_show_otp", None)
        session["mat_khau_moi_vua_cap"] = mat_khau_moi
        flash("Khôi phục thành công! Mật khẩu mới đã được cấp bên dưới.", "success")
        return redirect(url_for("login"))

    session["qmk_show_otp"] = True
    flash("Mã OTP không chính xác!", "error")
    return redirect(url_for("login"))


@app.route("/tai-khoan/cap-nhat", methods=["POST"])
@dang_nhap_yeu_cau
def tai_khoan_cap_nhat():
    ho = (request.form.get("ho") or "").strip()
    ten = (request.form.get("ten") or "").strip()
    email = (request.form.get("email") or "").strip()
    so_dt = (request.form.get("so_dien_thoai") or "").strip()
    mk_ht = request.form.get("mat_khau_hien_tai") or ""
    mk_moi = request.form.get("mat_khau_moi") or ""
    mk_xn = request.form.get("mat_khau_xac_nhan") or ""

    if not ho or not ten or not email:
        flash("Vui lòng nhập đủ họ, tên và email.", "error")
        return redirect(url_for("doi_sanh"))

    tk = nghiepvu.lay_tai_khoan(session["ma_tk"])
    if not tk:
        flash("Không tìm thấy tài khoản.", "error")
        return redirect(url_for("doi_sanh"))

    if nghiepvu.email_da_dung(email, tru_ma_tk=session["ma_tk"]):
        flash("Email này đã được tài khoản khác sử dụng.", "error")
        return redirect(url_for("doi_sanh"))

    mat_khau_moi = None
    if mk_moi or mk_xn or mk_ht:
        if not check_password_hash(tk["MatKhau"], mk_ht):
            flash("Mật khẩu hiện tại không đúng.", "error")
            return redirect(url_for("doi_sanh"))
        if len(mk_moi) < 4:
            flash("Mật khẩu mới phải có ít nhất 4 ký tự.", "error")
            return redirect(url_for("doi_sanh"))
        if mk_moi != mk_xn:
            flash("Xác nhận mật khẩu mới không khớp.", "error")
            return redirect(url_for("doi_sanh"))
        mat_khau_moi = mk_moi

    link_anh_moi = None
    file_anh = request.files.get("anh_dai_dien")
    if file_anh and file_anh.filename:
        link_anh_moi = _luu_avatar(file_anh, session["ma_tk"])
        if not link_anh_moi:
            flash("Ảnh đại diện phải là PNG, JPG, WEBP hoặc BMP.", "error")
            return redirect(url_for("doi_sanh"))

    nghiepvu.cap_nhat_tai_khoan(session["ma_tk"], ho, ten, email, so_dt,
                                mat_khau_moi, link_anh_moi)
    session["ho_ten"] = f"{ho} {ten}".strip()
    session["email"] = email
    if link_anh_moi:
        _xoa_avatar_cu(tk["Link_Avatar"])
        session["avatar"] = link_anh_moi
    flash("Đã cập nhật thông tin cá nhân." +
          (" Mật khẩu đã được đổi." if mat_khau_moi else "") +
          (" Ảnh đại diện đã được cập nhật." if link_anh_moi else ""), "success")
    return redirect(url_for("doi_sanh"))


@app.route("/home")
def home():
    if "ma_tk" in session:
        return redirect(url_for("doi_sanh"))
    return render_template("home.html")


@app.route("/admin")
@admin_yeu_cau
def admin():
    return redirect(url_for("quan_tri_hoc_phan"))


@app.route("/admin/hoc-phan")
@admin_yeu_cau
def quan_tri_hoc_phan():
    hoc_phan = nghiepvu.lay_danh_sach_hoc_phan()
    return render_template("qt_hocphan.html", danh_sach_hoc_phan=hoc_phan)


@app.route("/admin/import-hocphan", methods=["POST"])
@admin_yeu_cau
def import_hocphan():
    file = request.files.get("file_excel")
    if not file or file.filename == "":
        flash("Vui lòng chọn file Excel danh sách học phần.", "error")
        return redirect(url_for("quan_tri_hoc_phan"))
    ext = os.path.splitext(file.filename)[1].lower()
    if ext not in EXCEL_EXT:
        flash("File phải là .xls hoặc .xlsx", "error")
        return redirect(url_for("quan_tri_hoc_phan"))

    duong_dan, _ = _luu_file(file)
    try:
        records = excel_utils.doc_danh_sach_hoc_phan(duong_dan)
        so_khoa, so_hp = nghiepvu.import_hoc_phan(records)
        flash(f"Đã import {so_hp} học phần thuộc {so_khoa} khoa.", "success")
    except Exception as e:
        flash(f"Lỗi import học phần: {e}", "error")
    return redirect(url_for("quan_tri_hoc_phan"))


@app.route("/admin/bang-diem")
@admin_yeu_cau
def quan_tri_bang_diem():
    dot = nghiepvu.lay_danh_sach_dot()
    return render_template("qt_bangdiem.html", danh_sach_dot=dot)


@app.route("/admin/import-sinhvien", methods=["POST"])
@admin_yeu_cau
def import_sinhvien():
    file = request.files.get("file_excel")
    if not file or file.filename == "":
        flash("Vui lòng chọn file Excel danh sách điểm sinh viên.", "error")
        return redirect(url_for("quan_tri_bang_diem"))
    ext = os.path.splitext(file.filename)[1].lower()
    if ext not in EXCEL_EXT:
        flash("File phải là .xls hoặc .xlsx", "error")
        return redirect(url_for("quan_tri_bang_diem"))

    duong_dan, _ = _luu_file(file)
    try:
        dot_list = excel_utils.doc_danh_sach_diem(duong_dan)
        if not dot_list:
            flash("Không đọc được đợt điểm nào trong file.", "error")
            return redirect(url_for("quan_tri_bang_diem"))
        tong_dot, tong_sv = 0, 0
        for dot in dot_list:
            _, so_sv = nghiepvu.luu_dot_diem(
                dot, session["ma_tk"], session["vai_tro"],
                file_exel=duong_dan, prefix="HT")
            tong_dot += 1
            tong_sv += so_sv
        flash(f"Admin đã import {tong_dot} đợt điểm (mã HT...) với {tong_sv} sinh viên.",
              "success")
    except Exception as e:
        flash(f"Lỗi import sinh viên: {e}", "error")
    return redirect(url_for("quan_tri_bang_diem"))


@app.route("/admin/bang-diem/<ma_ttds>")
@admin_yeu_cau
def chi_tiet_bang_diem(ma_ttds):
    dot = nghiepvu.lay_chi_tiet_dot(ma_ttds)
    if not dot:
        flash("Không tìm thấy bảng điểm cần xem.", "error")
        return redirect(url_for("quan_tri_bang_diem"))
    sinh_vien = nghiepvu.lay_sinh_vien_theo_dot(ma_ttds)
    return render_template("qt_chitiet.html", dot=dot, sinh_vien=sinh_vien,
                           excel_url=nghiepvu.duong_dan_excel_dot(ma_ttds))


def _chuan_diem_nhap(v):
    s = re.sub(r"\s+", "", str(v or "")).replace(",", ".")
    if s == "":
        return ""
    if not re.fullmatch(r"\d{1,2}(\.\d{1,2})?", s):
        return None
    if float(s) > 10:
        return None
    return s


@app.route("/admin/bang-diem/<ma_ttds>/sua-diem", methods=["POST"])
@admin_yeu_cau
def sua_diem_bang_diem(ma_ttds):
    if not nghiepvu.lay_chi_tiet_dot(ma_ttds):
        return jsonify({"error": "Không tìm thấy bảng điểm."}), 404

    data = request.get_json(silent=True) or {}
    ds, so_loi = [], 0
    for r in data.get("diem") or []:
        ma_id = str(r.get("id") or "").strip()
        kt = _chuan_diem_nhap(r.get("diem_kt"))
        thi = _chuan_diem_nhap(r.get("diem_thi"))
        if not ma_id:
            continue
        if kt is None or thi is None:
            so_loi += 1
            continue
        ds.append({"id": ma_id, "diem_kt": kt, "diem_thi": thi})
    if so_loi:
        return jsonify({"error": f"Có {so_loi} dòng điểm không hợp lệ - "
                                 "điểm chỉ nhận số từ 0 đến 10 (hoặc bỏ trống)."}), 400
    if not ds:
        return jsonify({"error": "Không có thay đổi nào để lưu."}), 400
    try:
        so = nghiepvu.cap_nhat_diem_dot(ma_ttds, ds)
    except Exception as e:
        return jsonify({"error": f"Lỗi ghi CSDL: {e}"}), 500
    return jsonify({"ok": True, "updated": so})


@app.route("/admin/tai-khoan")
@admin_yeu_cau
def quan_tri_tai_khoan():
    ds = nghiepvu.lay_ds_tai_khoan()
    return render_template("qt_taikhoan.html", danh_sach_tk=ds,
                           ma_tk_hien_tai=session["ma_tk"])


@app.route("/admin/tai-khoan/them", methods=["POST"])
@admin_yeu_cau
def tai_khoan_them():
    ho = (request.form.get("ho") or "").strip()
    ten = (request.form.get("ten") or "").strip()
    email = (request.form.get("email") or "").strip()
    so_dt = (request.form.get("so_dien_thoai") or "").strip()
    mat_khau = request.form.get("mat_khau") or ""
    vai_tro = (request.form.get("vai_tro") or "user").strip()
    if vai_tro not in nghiepvu.vai_tro_duoc_gan(session.get("vai_tro")):
        vai_tro = "user"

    if not ho or not ten or not email:
        flash("Vui lòng nhập đủ họ, tên và email.", "error")
    elif len(mat_khau) < 4:
        flash("Mật khẩu phải có ít nhất 4 ký tự.", "error")
    elif nghiepvu.email_da_dung(email):
        flash("Email này đã được tài khoản khác sử dụng.", "error")
    else:
        nghiepvu.tao_tai_khoan(ho, ten, email, so_dt, mat_khau, vai_tro)
        flash(f"Đã tạo tài khoản {email}.", "success")
    return redirect(url_for("quan_tri_tai_khoan"))


@app.route("/admin/tai-khoan/sua", methods=["POST"])
@admin_yeu_cau
def tai_khoan_sua():
    ma_tk = (request.form.get("ma_tk") or "").strip()
    ho = (request.form.get("ho") or "").strip()
    ten = (request.form.get("ten") or "").strip()
    email = (request.form.get("email") or "").strip()
    so_dt = (request.form.get("so_dien_thoai") or "").strip()
    vai_tro = (request.form.get("vai_tro") or "").strip()

    tk = nghiepvu.lay_tai_khoan(ma_tk)
    if not tk:
        flash("Không tìm thấy tài khoản.", "error")
        return redirect(url_for("quan_tri_tai_khoan"))
    la_minh = (ma_tk == session["ma_tk"])
    if not la_minh and not nghiepvu.co_the_quan_ly(session.get("vai_tro"), tk["VaiTro"]):
        flash("Bạn không có quyền sửa tài khoản này.", "error")
        return redirect(url_for("quan_tri_tai_khoan"))
    if vai_tro not in nghiepvu.vai_tro_duoc_gan(session.get("vai_tro")):
        vai_tro = tk["VaiTro"]

    if not ho or not ten or not email:
        flash("Vui lòng nhập đủ họ, tên và email.", "error")
        return redirect(url_for("quan_tri_tai_khoan"))
    if nghiepvu.email_da_dung(email, tru_ma_tk=ma_tk):
        flash("Email này đã được tài khoản khác sử dụng.", "error")
        return redirect(url_for("quan_tri_tai_khoan"))
    if (tk["VaiTro"] in ("admin", "superadmin") and tk["TrangThai"] == "active"
            and vai_tro not in ("admin", "superadmin")
            and nghiepvu.dem_admin_active(tru_ma_tk=ma_tk) == 0):
        flash("Không thể hạ quyền quản trị viên đang hoạt động cuối cùng.", "error")
        return redirect(url_for("quan_tri_tai_khoan"))

    nghiepvu.admin_sua_tai_khoan(ma_tk, ho, ten, email, so_dt, vai_tro)
    if ma_tk == session["ma_tk"]:
        session["ho_ten"] = f"{ho} {ten}".strip()
        session["email"] = email
        session["vai_tro"] = vai_tro
    flash("Đã cập nhật tài khoản.", "success")
    return redirect(url_for("quan_tri_tai_khoan"))


@app.route("/admin/tai-khoan/trang-thai", methods=["POST"])
@admin_yeu_cau
def tai_khoan_trang_thai():
    ma_tk = (request.form.get("ma_tk") or "").strip()
    tk = nghiepvu.lay_tai_khoan(ma_tk)
    if not tk:
        flash("Không tìm thấy tài khoản.", "error")
        return redirect(url_for("quan_tri_tai_khoan"))
    if ma_tk == session["ma_tk"]:
        flash("Không thể tự khoá tài khoản của chính mình.", "error")
        return redirect(url_for("quan_tri_tai_khoan"))
    if not nghiepvu.co_the_quan_ly(session.get("vai_tro"), tk["VaiTro"]):
        flash("Bạn không có quyền khoá/mở tài khoản này.", "error")
        return redirect(url_for("quan_tri_tai_khoan"))

    moi = "locked" if tk["TrangThai"] == "active" else "active"
    if (moi == "locked" and tk["VaiTro"] in ("admin", "superadmin")
            and nghiepvu.dem_admin_active(tru_ma_tk=ma_tk) == 0):
        flash("Không thể khoá quản trị viên đang hoạt động cuối cùng.", "error")
        return redirect(url_for("quan_tri_tai_khoan"))

    nghiepvu.dat_trang_thai_tai_khoan(ma_tk, moi)
    flash("Đã khoá tài khoản." if moi == "locked" else "Đã mở khoá tài khoản.",
          "success")
    return redirect(url_for("quan_tri_tai_khoan"))


@app.route("/admin/tai-khoan/mat-khau", methods=["POST"])
@admin_yeu_cau
def tai_khoan_mat_khau():
    ma_tk = (request.form.get("ma_tk") or "").strip()
    mk = request.form.get("mat_khau_moi") or ""
    tk = nghiepvu.lay_tai_khoan(ma_tk)
    if not tk:
        flash("Không tìm thấy tài khoản.", "error")
    elif (ma_tk != session["ma_tk"]
            and not nghiepvu.co_the_quan_ly(session.get("vai_tro"), tk["VaiTro"])):
        flash("Bạn không có quyền đặt lại mật khẩu tài khoản này.", "error")
    elif len(mk) < 4:
        flash("Mật khẩu mới phải có ít nhất 4 ký tự.", "error")
    else:
        nghiepvu.dat_mat_khau_tai_khoan(ma_tk, mk)
        flash(f"Đã đặt lại mật khẩu cho {tk['Email']}.", "success")
    return redirect(url_for("quan_tri_tai_khoan"))


@app.route("/admin/tai-khoan/xoa", methods=["POST"])
@admin_yeu_cau
def tai_khoan_xoa():
    ma_tk = (request.form.get("ma_tk") or "").strip()
    tk = nghiepvu.lay_tai_khoan(ma_tk)
    if not tk:
        flash("Không tìm thấy tài khoản.", "error")
        return redirect(url_for("quan_tri_tai_khoan"))
    if ma_tk == session["ma_tk"]:
        flash("Không thể xoá tài khoản của chính mình.", "error")
        return redirect(url_for("quan_tri_tai_khoan"))
    if not nghiepvu.co_the_quan_ly(session.get("vai_tro"), tk["VaiTro"]):
        flash("Bạn không có quyền xoá tài khoản này.", "error")
        return redirect(url_for("quan_tri_tai_khoan"))
    if (tk["VaiTro"] in ("admin", "superadmin") and tk["TrangThai"] == "active"
            and nghiepvu.dem_admin_active(tru_ma_tk=ma_tk) == 0):
        flash("Không thể xoá quản trị viên đang hoạt động cuối cùng.", "error")
        return redirect(url_for("quan_tri_tai_khoan"))
    if nghiepvu.tai_khoan_co_du_lieu(ma_tk):
        flash("Tài khoản đang gắn dữ liệu (đợt điểm / lịch sử / trò chuyện). "
              "Hãy KHOÁ thay vì xoá để giữ dữ liệu.", "error")
        return redirect(url_for("quan_tri_tai_khoan"))
    try:
        nghiepvu.xoa_tai_khoan(ma_tk)
        flash(f"Đã xoá tài khoản {tk['Email']}.", "success")
    except Exception as e:
        flash(f"Không xoá được tài khoản: {e}", "error")
    return redirect(url_for("quan_tri_tai_khoan"))


_model_da_dong_bo = {"done": False}


def _dong_bo_model_active():
    try:
        for loai, ten_mac_dinh in (("yolo", core_model.YOLO_FILE_MAC_DINH),
                                    ("ocr", core_model.OCR_FILE_MAC_DINH)):
            if not nghiepvu.phien_ban_dang_dung(loai) and \
                    os.path.exists(os.path.join(core_model.MODEL_DIR, ten_mac_dinh)):
                nghiepvu.them_phien_ban(loai, f"/static/models/{ten_mac_dinh}",
                                         "Model khởi tạo ban đầu của hệ thống.")
        yolo_pb = nghiepvu.phien_ban_dang_dung("yolo")
        ocr_pb = nghiepvu.phien_ban_dang_dung("ocr")
        yolo = os.path.basename(yolo_pb["DuongDan"]) if yolo_pb else core_model.YOLO_FILE_MAC_DINH
        ocr = os.path.basename(ocr_pb["DuongDan"]) if ocr_pb else core_model.OCR_FILE_MAC_DINH
        core_model.chon_model(yolo=yolo, ocr=ocr)
    except Exception as e:
        print(f"[CẢNH BÁO] Không đồng bộ được model từ CSDL: {e}")


@app.before_request
def _sync_model_lan_dau():
    if not _model_da_dong_bo["done"]:
        _model_da_dong_bo["done"] = True
        _dong_bo_model_active()


@app.route("/admin/cau-hinh")
@admin_yeu_cau
def quan_tri_cau_hinh():
    _dong_bo_model_active()
    ds = core_model.liet_ke_model()
    dang_dung = core_model.model_dang_dung()
    return render_template("qt_cauhinh.html",
                           ds_yolo=ds["yolo"], ds_ocr=ds["ocr"],
                           yolo_dang_dung=dang_dung["yolo"],
                           ocr_dang_dung=dang_dung["ocr"],
                           yolo_phien_ban=nghiepvu.phien_ban_dang_dung("yolo"),
                           ocr_phien_ban=nghiepvu.phien_ban_dang_dung("ocr"),
                           lich_su_yolo=nghiepvu.liet_ke_phien_ban("yolo"),
                           lich_su_ocr=nghiepvu.liet_ke_phien_ban("ocr"),
                           ext_yolo=core_model.EXT_YOLO,
                           ext_ocr=core_model.EXT_OCR,
                           san_sang=core_model.models_san_sang())


@app.route("/admin/cau-hinh/tai-model", methods=["POST"])
@admin_yeu_cau
def cau_hinh_tai_model():
    loai = (request.form.get("loai") or "").strip()
    mota = (request.form.get("mota") or "").strip()
    file = request.files.get("file_model")
    if loai not in ("yolo", "ocr") or not file or file.filename == "":
        flash("Vui lòng chọn loại model và file để tải lên.", "error")
        return redirect(url_for("quan_tri_cau_hinh"))
    ext = os.path.splitext(file.filename)[1].lower()
    can = core_model.EXT_YOLO if loai == "yolo" else core_model.EXT_OCR
    if ext != can:
        flash(f"File model {loai.upper()} phải có đuôi {can}.", "error")
        return redirect(url_for("quan_tri_cau_hinh"))
    goc = secure_filename(file.filename)
    if not goc:
        flash("Tên file không hợp lệ.", "error")
        return redirect(url_for("quan_tri_cau_hinh"))
    ten = f"{int(time.time()*1000)}_{goc}"
    os.makedirs(core_model.MODEL_DIR, exist_ok=True)
    file.save(os.path.join(core_model.MODEL_DIR, ten))
    _, ten_phien_ban = nghiepvu.them_phien_ban(loai, f"/static/models/{ten}", mota)
    core_model.chon_model(**{loai: ten})
    flash(f"Đã tải lên và áp dụng {ten_phien_ban} ({loai.upper()}): {ten}. "
          f"Phiên bản cũ ngừng được sử dụng.", "success")
    return redirect(url_for("quan_tri_cau_hinh"))


def _dot_loc_meta(ds):
    out = []
    for d in ds or []:
        hk, nam = excel_utils._tach_hoc_ky_nam_hoc(d.get("HocKiNamHoc"))
        out.append({
            "id": d.get("MaThongTinDanhSach", ""),
            "nam": nam,
            "hk": hk,
            "khoa": (d.get("TenKhoa") or "").strip(),
        })
    return out


@app.route("/doi-sanh")
@dang_nhap_yeu_cau
def doi_sanh():
    if not core_model.models_san_sang():
        flash("Chưa có đủ model YOLO/VietOCR trong static/models.", "error")
    dot = nghiepvu.lay_danh_sach_dot()
    tai_khoan = nghiepvu.lay_tai_khoan(session["ma_tk"])
    return render_template("doisanh.html", danh_sach_dot=dot,
                           dot_loc=_dot_loc_meta(dot), tai_khoan=tai_khoan)


def _xac_thuc_header_csdl(h):
    return nghiepvu.tim_dot_khop(
        mon=h.get("mon", ""), ma_hp=h.get("ma_hp", ""),
        nam_hoc=h.get("nam_hoc", ""), hoc_ky=h.get("hoc_ky", ""),
        nhom=h.get("nhom", ""))


def _dem_thong_ke(tong, ket_qua):
    for r in ket_qua:
        tong["tong"] += 1
        if r["trang_thai"] == "KHỚP":
            tong["khop"] += 1
        elif r["trang_thai"] == "KHÔNG KHỚP":
            tong["lech"] += 1
        else:
            tong["khong_thay"] += 1


def _chay_doi_sanh_items(items, danh_sach_goc, conf, angle, xac_thuc_header=None):
    khoi_anh = []
    tong = {"tong": 0, "khop": 0, "lech": 0, "khong_thay": 0}
    tat_ca_kq = []

    nhom_phieu = _gom_phieu(items)
    tong_trang = sum(len(p) for p in nhom_phieu) or 1
    trang_da = 0
    for pages in nhom_phieu:
        la_pdf = (pages[0].get("nhom") or "").startswith("pdf:")
        header, ket_qua_phieu, trang_phieu = {}, [], []

        def _chot_phieu():
            if not trang_phieu:
                return
            if len(trang_phieu) == 1:
                for r in ket_qua_phieu:
                    r.pop("trang", None)
            _dem_thong_ke(tong, ket_qua_phieu)
            tat_ca_kq.extend(ket_qua_phieu)
            khoi_anh.append({
                "image_url": trang_phieu[0]["url"],
                "trang_urls": [p["url"] for p in trang_phieu],
                "header": header,
                "ket_qua": ket_qua_phieu,
            })

        for it in pages:
            hang_doi.dat_goc(trang_da * 90.0 / tong_trang,
                             (trang_da + 1) * 90.0 / tong_trang,
                             f"Trang {trang_da + 1}/{tong_trang}: đang tìm "
                             f"các dòng điểm…")
            dau_phieu = not trang_phieu
            kq_nhan_dien = core_model.nhan_dien_anh(
                it["path"], conf=conf, angle=angle,
                xac_thuc_header=xac_thuc_header if (dau_phieu or la_pdf) else None,
                doc_header=True if dau_phieu else ("auto" if la_pdf else False))
            it["path"] = kq_nhan_dien.get("image_path_xu_ly") or it["path"]
            if not dau_phieu and la_pdf and kq_nhan_dien.get("co_header"):
                _chot_phieu()
                header, ket_qua_phieu, trang_phieu = {}, [], []
                dau_phieu = True
            if dau_phieu:
                header = kq_nhan_dien["header"]
            trang_phieu.append(it)
            ket_qua = core_model.doi_sanh(kq_nhan_dien["rows"], danh_sach_goc)
            ket_qua = core_model.hoan_thien_ket_qua(
                it["path"], kq_nhan_dien.get("boxes", []), ket_qua, danh_sach_goc)
            ket_qua = core_model.loc_dong_rac(ket_qua, image_path=it["path"])
            for r in ket_qua:
                r["trang"] = len(trang_phieu)
            ket_qua_phieu.extend(ket_qua)
            trang_da += 1
        _chot_phieu()

    return khoi_anh, tong, tat_ca_kq


def _pdf_sang_anh(f):
    import fitz
    duong_dan, _ = _luu_file(f)
    ten_luu = os.path.splitext(os.path.basename(duong_dan))[0]
    items = []
    doc = fitz.open(duong_dan)
    try:
        for i, page in enumerate(doc):
            pix = page.get_pixmap(matrix=fitz.Matrix(200 / 72, 200 / 72))
            ten_anh = f"{ten_luu}_trang{i + 1}.jpg"
            anh_path = os.path.join(UPLOAD_DIR, ten_anh)
            pix.save(anh_path)
            items.append({
                "path": anh_path, "url": f"/static/uploads/{ten_anh}",
                "ten_goc": f.filename, "nhom": f"pdf:{ten_luu}", "trang": i + 1,
            })
    finally:
        doc.close()
    return items


def _luu_anh_hop_le(image_files):
    items = []
    for f in image_files:
        if not f or f.filename == "":
            continue
        ext = os.path.splitext(f.filename)[1].lower()
        if ext in PDF_EXT:
            items.extend(_pdf_sang_anh(f))
            continue
        if ext not in ANH_EXT:
            continue
        duong_dan, url = _luu_file(f)
        base = os.path.splitext(os.path.basename(f.filename or ""))[0].strip()
        m = _TEN_TRANG_RE.match(base)
        items.append({
            "path": duong_dan, "url": url, "ten_goc": f.filename,
            "nhom": f"ten:{int(m.group(1))}" if m else "",
            "trang": int(m.group(2)) if m else 1,
        })
    return items


def _gom_phieu(items):
    nhom_map, ds = {}, []
    for it in items:
        nhom = it.get("nhom") or ""
        if nhom:
            if nhom not in nhom_map:
                nhom_map[nhom] = []
                ds.append(nhom_map[nhom])
            nhom_map[nhom].append(it)
        else:
            ds.append([it])
    for pages in ds:
        pages.sort(key=lambda x: x.get("trang", 1))
    return ds


def _luu_batch(data):
    token = f"{int(time.time()*1000)}"
    with open(os.path.join(UPLOAD_DIR, f"batch_{token}.json"), "w",
              encoding="utf-8") as fh:
        json.dump(data, fh, ensure_ascii=False)
    return token


def _doc_batch(token):
    if not token:
        return None
    duong_dan = os.path.join(UPLOAD_DIR, f"batch_{token}.json")
    if not os.path.exists(duong_dan):
        return None
    with open(duong_dan, encoding="utf-8") as fh:
        return json.load(fh)


_kq_token_theo_tk = {}


def _luu_ket_qua_gan_nhat(kind, ctx):
    try:
        token = _luu_batch({"kind": kind, "ctx": ctx})
        session["ket_qua_token"] = token
        _kq_token_theo_tk[session.get("ma_tk") or ""] = token
    except Exception:
        session.pop("ket_qua_token", None)


def _render_ket_qua_doi_sanh(che_do, khoi_anh, thong_ke, du_lieu_xuat):
    _luu_ket_qua_gan_nhat("doisanh", {
        "che_do": che_do, "khoi_anh": khoi_anh,
        "thong_ke": thong_ke, "du_lieu_xuat": du_lieu_xuat})
    return render_template("ket_qua.html", che_do=che_do, khoi_anh=khoi_anh,
                           thong_ke=thong_ke, du_lieu_xuat=du_lieu_xuat)


def _doc_header_phieu(kq):
    h = kq.get("header", {}) or {}
    header = {
        "mon": h.get("mon") or h.get("hoc_phan", ""),
        "ma_hp": h.get("ma_hp", ""),
        "hoc_ky": h.get("hoc_ky", ""),
        "nam_hoc": h.get("nam_hoc", ""),
        "nhom": h.get("nhom", ""),
        "khoa": h.get("khoa", ""),
    }
    nguon = kq.get("nguon_header") or (
        "gemini" if kq.get("header_ocr_kha_dung") else "khong_ro")
    thong_bao = kq.get("loi_header", "")
    if nguon == "loi" and not thong_bao:
        thong_bao = "Không đọc được header bằng AI - vui lòng nhập tay."
    return header, nguon, thong_bao


def _meta_tu_dot(d):
    d = d or {}
    return {
        "hoc_ky": d.get("HocKiNamHoc", "") or "",
        "ten_hp": d.get("TenHocPhan", "") or "",
        "ma_hp": d.get("MaHocPhan", "") or "",
        "nhom": d.get("NhomHP", "") or "",
    }


@app.route("/doi-sanh/nhan-dien-header", methods=["POST"])
@dang_nhap_yeu_cau
@xep_hang_ra_soat(json_loi=True)
def doi_sanh_nhan_dien_header():
    conf = float(request.form.get("conf", 0.5) or 0.5)
    angle = float(request.form.get("angle", 0) or 0)
    try:
        items = _luu_anh_hop_le(request.files.getlist("images"))
    except Exception as e:
        return jsonify({"error": f"Lỗi đọc file tải lên: {e}"}), 400
    if not items:
        return jsonify({"error": "Vui lòng chọn ít nhất 1 ảnh hợp lệ."}), 400

    ds_phieu = []
    batch = []
    for pages in _gom_phieu(items):
        la_pdf = (pages[0].get("nhom") or "").startswith("pdf:")
        header, nguon, thong_bao, ma_goi_y = {}, "", "", ""
        so_dong, trang_ds = 0, []

        def _chot_phieu():
            if not trang_ds:
                return
            ds_phieu.append({
                "anh_url": trang_ds[0]["image_url"],
                "trang_urls": [t["image_url"] for t in trang_ds],
                "header": header,
                "nguon": nguon,
                "thong_bao": thong_bao,
                "ma_ttds_goi_y": ma_goi_y,
                "so_dong": so_dong,
            })
            batch.append({
                "image_url": trang_ds[0]["image_url"],
                "trang": trang_ds,
                "header": header,
            })

        for it in pages:
            dau_phieu = not trang_ds
            try:
                kq = core_model.nhan_dien_header_anh(
                    it["path"], conf=conf, angle=angle,
                    xac_thuc_header=_xac_thuc_header_csdl if (dau_phieu or la_pdf) else None,
                    doc_header=True if dau_phieu else ("auto" if la_pdf else False))
            except Exception as e:
                return jsonify({"error": f"Lỗi nhận diện ảnh: {e}"}), 500
            it["path"] = kq.get("image_path_xu_ly") or it["path"]
            if not dau_phieu and la_pdf and kq.get("co_header"):
                _chot_phieu()
                header, nguon, thong_bao, ma_goi_y = {}, "", "", ""
                so_dong, trang_ds = 0, []
                dau_phieu = True
            if dau_phieu:
                header, nguon, thong_bao = _doc_header_phieu(kq)
                ma_goi_y = kq.get("ma_dot_khop") or nghiepvu.tim_dot_khop(
                    mon=header.get("mon", ""), ma_hp=header.get("ma_hp", ""),
                    nam_hoc=header.get("nam_hoc", ""), hoc_ky=header.get("hoc_ky", ""),
                    nhom=header.get("nhom", ""))
            so_dong += kq.get("so_dong", 0)
            trang_ds.append({"image_url": it["url"], "image_path": it["path"],
                             "ten_goc": it.get("ten_goc", ""),
                             "boxes": kq.get("boxes", [])})
        _chot_phieu()

    session["batch_doi_sanh"] = _luu_batch(batch)
    return jsonify({"phieu": ds_phieu})


@app.route("/doi-sanh/anh-vs-hethong", methods=["POST"])
@dang_nhap_yeu_cau
@xep_hang_ra_soat()
def doi_sanh_anh_he_thong():
    token = session.get("batch_doi_sanh")
    batch = _doc_batch(token)
    if not batch:
        flash("Phiên đối sánh đã hết hạn, vui lòng tải lại ảnh.", "error")
        return redirect(url_for("doi_sanh"))

    ma_list = request.form.getlist("ma_ttds")
    if not any(ma.strip() for ma in ma_list):
        flash("Vui lòng chọn đợt điểm cho ít nhất một phiếu.", "error")
        return redirect(url_for("doi_sanh"))

    gan_list = request.form.getlist("gan_trang")
    n = len(batch)
    gan = []
    for i in range(n):
        v = (gan_list[i].strip() if i < len(gan_list) else "")
        try:
            k = int(v)
        except ValueError:
            k = -1
        gan.append(k if 0 <= k < n and k != i else -1)
    for i in range(n):
        if gan[i] >= 0 and gan[gan[i]] >= 0:
            gan[i] = -1
    def _trang_cua(bl):
        if bl.get("trang"):
            return list(bl["trang"])
        if bl.get("image_path"):
            return [{"image_url": bl.get("image_url", ""),
                     "image_path": bl["image_path"], "boxes": bl.get("boxes", [])}]
        return []

    trang_map = {i: _trang_cua(batch[i]) for i in range(n)}
    for i in range(n):
        if gan[i] >= 0:
            trang_map[gan[i]].extend(trang_map[i])

    dot_map = {d["MaThongTinDanhSach"]: d for d in nghiepvu.lay_danh_sach_dot()}

    khoi_anh = []
    thong_ke = {"tong": 0, "khop": 0, "lech": 0, "khong_thay": 0}
    tat_ca_kq = []
    cache_dot = {}
    du_lieu_xuat = []
    tong_trang = sum(
        len(trang_map[i]) for i in range(n)
        if gan[i] < 0 and (ma_list[i].strip() if i < len(ma_list) else "")) or 1
    trang_da = 0
    try:
        for i, bl in enumerate(batch):
            if gan[i] >= 0:
                continue
            pages = trang_map[i]
            ma = ma_list[i].strip() if i < len(ma_list) else ""
            if not ma:
                khoi_anh.append({"image_url": bl["image_url"],
                                 "trang_urls": [p["image_url"] for p in pages],
                                 "header": bl.get("header", {}),
                                 "ket_qua": [], "chua_chon_dot": True})
                continue
            if ma not in cache_dot:
                cache_dot[ma] = nghiepvu.lay_sinh_vien_theo_dot(ma)
            ket_qua_phieu = []
            for so_trang, pg in enumerate(pages, start=1):
                hang_doi.dat_goc(trang_da * 90.0 / tong_trang,
                                 (trang_da + 1) * 90.0 / tong_trang,
                                 f"Trang {trang_da + 1}/{tong_trang}: đang đọc "
                                 f"điểm trên phiếu…")
                rows = core_model.ocr_dong_diem(pg.get("image_path", ""),
                                                pg.get("boxes", []))
                ket_qua = core_model.doi_sanh(rows, cache_dot[ma])
                ket_qua = core_model.hoan_thien_ket_qua(
                    pg.get("image_path", ""), pg.get("boxes", []),
                    ket_qua, cache_dot[ma])
                ket_qua = core_model.loc_dong_rac(
                    ket_qua, image_path=pg.get("image_path", ""))
                if len(pages) > 1:
                    for r in ket_qua:
                        r["trang"] = so_trang
                ket_qua_phieu.extend(ket_qua)
                trang_da += 1
            _dem_thong_ke(thong_ke, ket_qua_phieu)
            tat_ca_kq.extend(ket_qua_phieu)
            khoi_anh.append({"image_url": bl["image_url"],
                             "trang_urls": [p["image_url"] for p in pages],
                             "header": bl.get("header", {}),
                             "dot": dot_map.get(ma), "ket_qua": ket_qua_phieu})
            du_lieu_xuat.append({
                "meta": _meta_tu_dot(dot_map.get(ma)),
                "rows": core_model.gop_diem_anh(cache_dot[ma], ket_qua_phieu),
            })
    except Exception as e:
        flash(f"Lỗi khi nhận diện điểm: {e}", "error")
        return redirect(url_for("doi_sanh"))

    hang_doi.diem(92, "Đang lưu kết quả vào lịch sử…")
    ma_ds = nghiepvu.luu_lich_su_doi_sanh(
        session["ma_tk"], "Ảnh ⟷ Điểm hệ thống", thong_ke, khoi_anh, du_lieu_xuat)
    thong_ke["da_luu_khongkhop"] = nghiepvu.luu_khong_khop(tat_ca_kq, ma_ds)
    nghiepvu.luu_tai_tep(ma_ds, [
        {"ten": pg.get("ten_goc") or os.path.basename(pg.get("image_url", "")),
         "duong_dan": pg.get("image_url", ""), "loai": "A"}
        for bl in batch for pg in _trang_cua(bl)])
    session.pop("batch_doi_sanh", None)
    try:
        os.remove(os.path.join(UPLOAD_DIR, f"batch_{token}.json"))
    except OSError:
        pass
    hang_doi.diem(97, "Đang dựng trang kết quả…")
    return _render_ket_qua_doi_sanh("Ảnh ⟷ Điểm hệ thống",
                                    khoi_anh, thong_ke, du_lieu_xuat)


@app.route("/doi-sanh/excel-vs-anh", methods=["POST"])
@dang_nhap_yeu_cau
@xep_hang_ra_soat()
def doi_sanh_excel_anh():
    conf = float(request.form.get("conf", 0.5) or 0.5)
    angle = float(request.form.get("angle", 0) or 0)
    file_excel = request.files.get("file_excel")
    images = request.files.getlist("images")

    if not file_excel or file_excel.filename == "":
        flash("Vui lòng chọn file Excel danh sách điểm.", "error")
        return redirect(url_for("doi_sanh"))
    ext = os.path.splitext(file_excel.filename)[1].lower()
    if ext not in EXCEL_EXT:
        flash("File điểm phải là .xls hoặc .xlsx", "error")
        return redirect(url_for("doi_sanh"))

    duong_dan_excel, url_excel = _luu_file(file_excel)
    try:
        dot_list = excel_utils.doc_danh_sach_diem(duong_dan_excel)
        if not dot_list:
            flash("Không đọc được đợt điểm nào trong file Excel.", "error")
            return redirect(url_for("doi_sanh"))
        prefix_dot = "AD" if session.get("vai_tro") in ("admin", "superadmin") else "ND"
        danh_sach_goc = []
        dot_da_luu = []
        for dot in dot_list:
            ma_ttds, _ = nghiepvu.luu_dot_diem(
                dot, session["ma_tk"], session["vai_tro"],
                file_exel=duong_dan_excel, prefix=prefix_dot)
            sv_dot = nghiepvu.lay_sinh_vien_theo_dot(ma_ttds)
            danh_sach_goc.extend(sv_dot)
            dot_da_luu.append({"meta": dot.get("meta") or {}, "sinh_vien": sv_dot})

        items = _luu_anh_hop_le(images)
        khoi_anh, thong_ke, tat_ca_kq = _chay_doi_sanh_items(
            items, danh_sach_goc, conf, angle,
            xac_thuc_header=_xac_thuc_header_csdl)
    except Exception as e:
        flash(f"Lỗi khi xử lý: {e}", "error")
        return redirect(url_for("doi_sanh"))
    if not khoi_anh:
        flash("Vui lòng chọn ít nhất 1 ảnh hợp lệ.", "error")
        return redirect(url_for("doi_sanh"))

    du_lieu_xuat = [
        {"meta": d["meta"],
         "rows": core_model.gop_diem_anh(d["sinh_vien"], tat_ca_kq)}
        for d in dot_da_luu
    ]
    hang_doi.diem(92, "Đang lưu kết quả vào lịch sử…")
    ma_ds = nghiepvu.luu_lich_su_doi_sanh(
        session["ma_tk"], "Excel ⟷ Ảnh", thong_ke, khoi_anh, du_lieu_xuat)
    thong_ke["da_luu_khongkhop"] = nghiepvu.luu_khong_khop(tat_ca_kq, ma_ds)
    nghiepvu.luu_tai_tep(
        ma_ds,
        [{"ten": file_excel.filename, "duong_dan": url_excel, "loai": "E"}]
        + [{"ten": it.get("ten_goc", ""), "duong_dan": it["url"], "loai": "A"}
           for it in items])
    hang_doi.diem(97, "Đang dựng trang kết quả…")
    return _render_ket_qua_doi_sanh("Excel ⟷ Ảnh",
                                    khoi_anh, thong_ke, du_lieu_xuat)


@app.route("/doi-sanh/anh-vs-dot", methods=["POST"])
@dang_nhap_yeu_cau
@xep_hang_ra_soat()
def doi_sanh_anh_dot():
    conf = float(request.form.get("conf", 0.5) or 0.5)
    angle = float(request.form.get("angle", 0) or 0)
    ma_ttds = (request.form.get("ma_ttds_chon") or "").strip()
    images = request.files.getlist("images")

    if not ma_ttds:
        flash("Vui lòng chọn đợt điểm trên hệ thống để đối sánh.", "error")
        return redirect(url_for("doi_sanh"))

    dot = {d["MaThongTinDanhSach"]: d
           for d in nghiepvu.lay_danh_sach_dot()}.get(ma_ttds)
    if not dot:
        flash("Đợt điểm đã chọn không tồn tại trên hệ thống.", "error")
        return redirect(url_for("doi_sanh"))

    try:
        danh_sach_goc = nghiepvu.lay_sinh_vien_theo_dot(ma_ttds)
        items = _luu_anh_hop_le(images)
        khoi_anh, thong_ke, tat_ca_kq = _chay_doi_sanh_items(
            items, danh_sach_goc, conf, angle,
            xac_thuc_header=lambda h: ma_ttds)
    except Exception as e:
        flash(f"Lỗi khi đối sánh: {e}", "error")
        return redirect(url_for("doi_sanh"))
    if not khoi_anh:
        flash("Vui lòng chọn ít nhất 1 ảnh hợp lệ.", "error")
        return redirect(url_for("doi_sanh"))

    for bl in khoi_anh:
        bl["dot"] = dot
    du_lieu_xuat = [{
        "meta": _meta_tu_dot(dot),
        "rows": core_model.gop_diem_anh(danh_sach_goc, tat_ca_kq),
    }]
    hang_doi.diem(92, "Đang lưu kết quả vào lịch sử…")
    ma_ds = nghiepvu.luu_lich_su_doi_sanh(
        session["ma_tk"], "Ảnh ⟷ Điểm hệ thống", thong_ke, khoi_anh, du_lieu_xuat)
    thong_ke["da_luu_khongkhop"] = nghiepvu.luu_khong_khop(tat_ca_kq, ma_ds)
    nghiepvu.luu_tai_tep(ma_ds, [
        {"ten": it.get("ten_goc", ""), "duong_dan": it["url"], "loai": "A"}
        for it in items])
    hang_doi.diem(97, "Đang dựng trang kết quả…")
    return _render_ket_qua_doi_sanh("Ảnh ⟷ Điểm hệ thống",
                                    khoi_anh, thong_ke, du_lieu_xuat)


@app.route("/nhan-dien")
@dang_nhap_yeu_cau
def nhan_dien():
    return redirect(url_for("doi_sanh"))


@app.route("/nhan-dien/xu-ly", methods=["POST"])
@dang_nhap_yeu_cau
@xep_hang_ra_soat()
def nhan_dien_xu_ly():
    conf = float(request.form.get("conf", 0.5) or 0.5)
    angle = float(request.form.get("angle", 0) or 0)
    images = request.files.getlist("images")

    khoi_anh, tong_dong = [], 0
    try:
        items = _luu_anh_hop_le(images)
        nhom_phieu = _gom_phieu(items)
        tong_trang = sum(len(p) for p in nhom_phieu) or 1
        trang_da = 0
        for pages in nhom_phieu:
            la_pdf = (pages[0].get("nhom") or "").startswith("pdf:")
            header, header_ok, rows_phieu, trang_phieu = {}, False, [], []

            def _chot_phieu():
                if not trang_phieu:
                    return
                if len(trang_phieu) == 1:
                    for r in rows_phieu:
                        r.pop("trang", None)
                khoi_anh.append({
                    "image_url": trang_phieu[0]["url"],
                    "trang_urls": [p["url"] for p in trang_phieu],
                    "ten_anh": trang_phieu[0].get("ten_goc")
                               or os.path.basename(trang_phieu[0]["path"]),
                    "rows": rows_phieu,
                    "header": header,
                    "header_ocr_kha_dung": header_ok,
                })

            for it in pages:
                hang_doi.dat_goc(trang_da * 92.0 / tong_trang,
                                 (trang_da + 1) * 92.0 / tong_trang,
                                 f"Trang {trang_da + 1}/{tong_trang}: đang đọc "
                                 f"phiếu điểm…")
                trang_da += 1
                dau_phieu = not trang_phieu
                kq = core_model.nhan_dien_anh(
                    it["path"], conf=conf, angle=angle,
                    xac_thuc_header=_xac_thuc_header_csdl if (dau_phieu or la_pdf) else None,
                    doc_header=True if dau_phieu else ("auto" if la_pdf else False),
                    dong_tu_luoi=True)
                it["path"] = kq.get("image_path_xu_ly") or it["path"]
                if not dau_phieu and la_pdf and kq.get("co_header"):
                    _chot_phieu()
                    header, header_ok, rows_phieu, trang_phieu = {}, False, [], []
                    dau_phieu = True
                if dau_phieu:
                    header = kq.get("header", {})
                    header_ok = kq.get("header_ocr_kha_dung", False)
                trang_phieu.append(it)
                rows = core_model.hoan_thien_rows(
                    it["path"], kq.get("boxes", []), kq["rows"])
                rows = core_model.sap_lai_rows_nhan_dien(
                    rows, image_path=it["path"])
                for r in rows:
                    r["trang"] = len(trang_phieu)
                rows_phieu.extend(rows)
                tong_dong += len(rows)
            _chot_phieu()
    except Exception as e:
        flash(f"Lỗi khi nhận diện: {e}", "error")
        return redirect(url_for("nhan_dien"))

    if not khoi_anh:
        flash("Vui lòng chọn ít nhất 1 ảnh hợp lệ.", "error")
        return redirect(url_for("nhan_dien"))

    hang_doi.diem(95, "Đang dựng bảng kết quả…")
    _luu_ket_qua_gan_nhat("nhandien",
                          {"khoi_anh": khoi_anh, "tong_dong": tong_dong})
    return render_template("nhandien_kq.html", khoi_anh=khoi_anh,
                           tong_dong=tong_dong)


@app.route("/ket-qua-gan-nhat")
@dang_nhap_yeu_cau
def ket_qua_gan_nhat():
    def _so(t):
        return int(t) if t and str(t).isdigit() else 0
    token_ss = session.get("ket_qua_token") or ""
    token_tk = _kq_token_theo_tk.get(session.get("ma_tk") or "") or ""
    token = token_ss if _so(token_ss) >= _so(token_tk) else token_tk
    if token and token != token_ss:
        session["ket_qua_token"] = token
    data = _doc_batch(token)
    if not data:
        return redirect(url_for("doi_sanh"))
    kind = data.get("kind")
    ctx = data.get("ctx") or {}
    if kind == "nhandien" and ctx.get("khoi_anh") is not None:
        return render_template("nhandien_kq.html",
                               khoi_anh=ctx.get("khoi_anh", []),
                               tong_dong=ctx.get("tong_dong", 0))
    if kind == "doisanh" and ctx.get("khoi_anh") is not None:
        return render_template("ket_qua.html",
                               che_do=ctx.get("che_do", ""),
                               khoi_anh=ctx.get("khoi_anh", []),
                               thong_ke=ctx.get("thong_ke", {}),
                               du_lieu_xuat=ctx.get("du_lieu_xuat", []))
    return redirect(url_for("doi_sanh"))


def _xuat_excel_tu_json(raw, ten_prefix):
    try:
        data = json.loads(raw) if raw else []
    except Exception:
        data = []

    khoi = []
    for b in data:
        rows = [{
            "stt": r.get("stt", ""),
            "mssv": r.get("mssv", ""),
            "hoten": r.get("hoten", ""),
            "ngaysinh": r.get("ngaysinh", ""),
            "lop": r.get("lop", ""),
            "diem_kt": r.get("diem_kt", ""),
            "diem_thi": r.get("diem_thi", ""),
            "lech": bool(r.get("lech")),
        } for r in (b.get("rows") or [])]
        khoi.append({"meta": b.get("meta") or {}, "rows": rows})

    if not khoi:
        return None
    mau = request.form.get("mau") or ""
    if mau not in ("phieu", "danh_sach"):
        mau = "phieu" if len(khoi) <= 1 else "danh_sach"
    prefix = "danhsachsinhvienduthi" if mau == "phieu" else ten_prefix
    ten_xls = f"{prefix}_{time.strftime('%Y%m%d_%H%M%S')}.xls"
    out_path = os.path.join(UPLOAD_DIR, ten_xls)
    excel_utils.ghi_excel_nhan_dien(khoi, out_path, mau=mau)
    return out_path, ten_xls


@app.route("/nhan-dien/xuat", methods=["POST"])
@dang_nhap_yeu_cau
def nhan_dien_xuat():
    kq = _xuat_excel_tu_json(request.form.get("du_lieu", ""),
                             "danhsachsinhvienduthi")
    if not kq:
        flash("Không có dữ liệu để xuất Excel.", "error")
        return redirect(url_for("nhan_dien"))
    out_path, ten_xls = kq
    return send_file(out_path, as_attachment=True, download_name=ten_xls)


@app.route("/doi-sanh/xuat", methods=["POST"])
@dang_nhap_yeu_cau
def doi_sanh_xuat():
    kq = _xuat_excel_tu_json(request.form.get("du_lieu", ""),
                             "bangdiem_doisanh")
    if not kq:
        flash("Không có dữ liệu để xuất Excel.", "error")
        return redirect(url_for("doi_sanh"))
    out_path, ten_xls = kq
    return send_file(out_path, as_attachment=True, download_name=ten_xls)


@app.route("/lich-su-doi-sanh")
@dang_nhap_yeu_cau
def lich_su():
    vai_tro = session.get("vai_tro")
    ds = nghiepvu.lay_ds_lich_su(ma_tk=session["ma_tk"], vai_tro=vai_tro)
    return render_template("lichsu.html", danh_sach=ds,
                           la_admin=(vai_tro in ("admin", "superadmin")))


@app.route("/lich-su-doi-sanh/<ma_doi_sanh>")
@dang_nhap_yeu_cau
def lich_su_chi_tiet(ma_doi_sanh):
    ls = nghiepvu.lay_lich_su(ma_doi_sanh)
    if not ls:
        flash("Không tìm thấy phiên đối sánh.", "error")
        return redirect(url_for("lich_su"))
    if session.get("vai_tro") not in ("admin", "superadmin") and ls["MaTK"] != session["ma_tk"]:
        flash("Bạn không có quyền xem phiên đối sánh này.", "error")
        return redirect(url_for("lich_su"))
    ct = ls.get("chi_tiet") or {}
    return render_template(
        "ket_qua.html",
        che_do=ct.get("che_do", ls.get("CheDo", "")),
        khoi_anh=ct.get("khoi_anh", []),
        thong_ke=ct.get("thong_ke", {}),
        du_lieu_xuat=ct.get("du_lieu_xuat", []),
        lich_su=ls,
    )


@app.route("/lich-su-doi-sanh/xuat", methods=["POST"])
@dang_nhap_yeu_cau
def lich_su_xuat():
    la_admin = session.get("vai_tro") in ("admin", "superadmin")
    ma_list = [m.strip() for m in (request.form.get("ma_ds") or "").split(",")
               if m.strip()]
    if not ma_list:
        ds = nghiepvu.lay_ds_lich_su(ma_tk=session["ma_tk"],
                                     vai_tro=session.get("vai_tro"))
        ma_list = [d["MaDoiSanh"] for d in ds]

    khoi_gop = []
    for ma in ma_list:
        ls = nghiepvu.lay_lich_su(ma)
        if not ls:
            continue
        if not la_admin and ls["MaTK"] != session["ma_tk"]:
            continue
        ct = ls.get("chi_tiet") or {}
        khoi_gop.extend(ct.get("du_lieu_xuat") or [])

    kq = _xuat_excel_tu_json(json.dumps(khoi_gop, ensure_ascii=False),
                             "lichsu_doisanh")
    if not kq:
        flash("Các phiên đã chọn không có dữ liệu để xuất Excel.", "error")
        return redirect(url_for("lich_su"))
    out_path, ten_xls = kq
    return send_file(out_path, as_attachment=True, download_name=ten_xls)


@app.route("/lich-su-doi-sanh/xoa/<ma_doi_sanh>", methods=["POST"])
@dang_nhap_yeu_cau
def lich_su_xoa(ma_doi_sanh):
    ls = nghiepvu.lay_lich_su(ma_doi_sanh)
    if not ls:
        return jsonify({"error": "Không tìm thấy phiên đối sánh."}), 404
    if session.get("vai_tro") not in ("admin", "superadmin") and ls["MaTK"] != session["ma_tk"]:
        return jsonify({"error": "Không có quyền xoá."}), 403
    nghiepvu.xoa_lich_su(ma_doi_sanh)
    return jsonify({"ok": True})


@app.route("/tro-ly-ai")
@dang_nhap_yeu_cau
def chat():
    cuoc_list = nghiepvu.lay_ds_cuoc_tc(session["ma_tk"])
    return render_template(
        "chat.html",
        cuoc_list=cuoc_list,
        models=cau_hinh.DANH_SACH_MODEL,
        model_mac_dinh=cau_hinh.MODEL_MAC_DINH,
        co_key=cau_hinh.co_key(),
    )


def _cuoc_cua_toi(ma_cuoc):
    cuoc = nghiepvu.lay_cuoc_tc(ma_cuoc)
    if cuoc and cuoc["MaTK"] == session["ma_tk"]:
        return cuoc
    return None


@app.route("/tro-ly-ai/cuoc-tro-chuyen")
@dang_nhap_yeu_cau
def chat_ds_cuoc():
    return jsonify({"ds": nghiepvu.lay_ds_cuoc_tc(session["ma_tk"])})


@app.route("/tro-ly-ai/cuoc/<ma_cuoc>")
@dang_nhap_yeu_cau
def chat_xem_cuoc(ma_cuoc):
    cuoc = _cuoc_cua_toi(ma_cuoc)
    if not cuoc:
        return jsonify({"error": "Không tìm thấy cuộc trò chuyện."}), 404
    return jsonify({
        "ma_cuoc": ma_cuoc,
        "tieu_de": cuoc["TieuDe"],
        "tin_nhan": nghiepvu.lay_tin_nhan(ma_cuoc),
    })


@app.route("/tro-ly-ai/xoa/<ma_cuoc>", methods=["POST"])
@dang_nhap_yeu_cau
def chat_xoa_cuoc(ma_cuoc):
    if not _cuoc_cua_toi(ma_cuoc):
        return jsonify({"error": "Không tìm thấy cuộc trò chuyện."}), 404
    nghiepvu.xoa_cuoc_tc(ma_cuoc)
    return jsonify({"ok": True})


@app.route("/tro-ly-ai/ghim/<ma_cuoc>", methods=["POST"])
@dang_nhap_yeu_cau
def chat_ghim_cuoc(ma_cuoc):
    if not _cuoc_cua_toi(ma_cuoc):
        return jsonify({"error": "Không tìm thấy cuộc trò chuyện."}), 404
    data = request.get_json(force=True, silent=True) or {}
    nghiepvu.dat_ghim(ma_cuoc, bool(data.get("ghim")))
    return jsonify({"ok": True})


@app.route("/tro-ly-ai/gui", methods=["POST"])
@dang_nhap_yeu_cau
def chat_gui():
    data = request.get_json(force=True, silent=True) or {}
    ma_cuoc = (data.get("ma_cuoc") or "").strip()
    noi_dung = (data.get("noi_dung") or "").strip()
    model = (data.get("model") or cau_hinh.MODEL_MAC_DINH).strip()
    tao_lai = bool(data.get("tao_lai"))

    if not cau_hinh.co_key():
        return jsonify({"error": "Chưa cấu hình API key trong file cau_hinh.py."}), 400
    if not tao_lai and not noi_dung:
        return jsonify({"error": "Chưa có nội dung tin nhắn."}), 400

    tieu_de = None
    if ma_cuoc:
        cuoc = _cuoc_cua_toi(ma_cuoc)
        if not cuoc:
            return jsonify({"error": "Không tìm thấy cuộc trò chuyện."}), 404
        tieu_de = cuoc["TieuDe"]
    else:
        tieu_de = (noi_dung[:60] or "Cuộc trò chuyện mới")
        ma_cuoc = nghiepvu.tao_cuoc_tc(session["ma_tk"], tieu_de)

    if tao_lai:
        nghiepvu.xoa_assistant_cuoi(ma_cuoc)
    else:
        nghiepvu.them_tin_nhan(ma_cuoc, "user", noi_dung)
        if tieu_de == "Cuộc trò chuyện mới":
            tieu_de = noi_dung[:60]
            nghiepvu.doi_tieu_de(ma_cuoc, tieu_de)

    lich_su = [{"role": t["VaiTro"], "content": t["NoiDung"]}
               for t in nghiepvu.lay_tin_nhan(ma_cuoc)]
    try:
        kq = tro_ly.tra_loi(lich_su, model=model,
                            ten_nguoi_dung=session.get("ho_ten"),
                            ma_tk=session.get("ma_tk"),
                            vai_tro=session.get("vai_tro"))
    except tro_ly.TroLyError as e:
        return jsonify({"error": str(e), "ma_cuoc": ma_cuoc, "tieu_de": tieu_de}), 502

    nghiepvu.them_tin_nhan(ma_cuoc, "assistant", kq["text"])
    return jsonify({
        "ma_cuoc": ma_cuoc,
        "tieu_de": tieu_de,
        "text": kq["text"],
        "usage": {"in": kq["input_tokens"], "out": kq["output_tokens"]},
    })


if __name__ == "__main__":
    print("Đang khởi tạo CSDL (tạo bảng nếu chưa có)...")
    try:
        db.khoi_tao_csdl()
        print("[OK] CSDL sẵn sàng.")
    except Exception as e:
        print(f"[CẢNH BÁO] Không khởi tạo được CSDL: {e}")
        print("  -> Hãy bật MySQL trong XAMPP rồi chạy lại.")
    debug = os.environ.get("YOSCAN_DEBUG") == "1"
    app.run(debug=debug, use_reloader=debug, port=5000, threaded=True,
            load_dotenv=False)
