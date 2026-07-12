<div align="center">

<img src="static/img/yoscan.png" alt="YOSCAN" width="220" />

# YOSCAN - Phần mềm Rà soát Bảng điểm

**Nhận diện & rà soát phiếu ghi điểm sinh viên bằng Thị giác máy tính + AI**

Hệ thống web tự động **đọc phiếu/bảng ghi điểm viết tay** bằng **YOLOv11 + VietOCR** kết hợp API Gemini đọc lại khi VietOCR chưa khớp, rồi **đối sánh** với dữ liệu điểm trong Excel hoặc trong hệ thống để phát hiện sai lệch.

![Python](https://img.shields.io/badge/Python-3.10+-3776AB?logo=python&logoColor=white)
![Flask](https://img.shields.io/badge/Flask-Web-000000?logo=flask&logoColor=white)
![MySQL](https://img.shields.io/badge/MySQL%20/%20MariaDB-XAMPP-4479A1?logo=mysql&logoColor=white)
![YOLO](https://img.shields.io/badge/YOLOv11-Ultralytics-00FFFF?logo=yolo&logoColor=black)
![VietOCR](https://img.shields.io/badge/VietOCR-Handwriting-FF6F00)
![Gemini](https://img.shields.io/badge/Gemini-API-8E75B2?logo=googlegemini&logoColor=white)

<sub>Đề tài Khóa luận tốt nghiệp • Tác giả: Trần Hoàng Khải</sub>

</div>

---

## 📌 Giới thiệu

**YOSCAN** giải quyết bài toán rà soát điểm thủ công vốn tốn thời gian và dễ sai:
giảng viên chỉ cần **chụp/scan phiếu điểm** và tải lên, hệ thống sẽ tự động nhận
diện từng dòng điểm, ghép theo **MSSV** và **so sánh** với bảng điểm chuẩn, sau đó
liệt kê chính xác những dòng **không khớp** để kiểm tra lại.

- 🧠 **YOLOv11** khoanh vị trí phần header và từng dòng điểm trên phiếu.
- ✍️ **VietOCR** đọc chữ viết tay ở các vùng đã khoanh: phần **header** (tên môn, mã môn, học kỳ, năm học, nhóm) và **dòng điểm** (STT, MSSV, họ tên, ngày sinh, lớp, điểm kiểm tra, điểm thi).
- 🤖 **Gemini API** là lớp **dự phòng**: đọc lại phần header hoặc dòng điểm khi VietOCR đọc chưa khớp được với dữ liệu.
- 🔎 **Đối sánh tự động**, ghi lại sai lệch, lưu **lịch sử** từng phiên để xem lại nguyên trạng.
- 💬 **Trợ lý AI (RAG)** hỏi đáp trên dữ liệu trong CSDL.

---

## 🔄 Quy trình đối sánh

```mermaid
flowchart LR
    A[Tải ảnh phiếu điểm] --> B[Căn chỉnh ảnh<br/>SIFT theo form mẫu]
    B --> C[YOLOv11<br/>khoanh vị trí header<br/>và từng dòng điểm]
    C --> D[VietOCR<br/>đọc header và dòng điểm<br/>MSSV, họ tên, điểm KT/thi]
    D --> F[Ghép theo MSSV]
    D -. đọc chưa khớp .-> E[Gemini đọc lại<br/>dự phòng]
    E -.-> F
    G[(Bảng điểm chuẩn<br/>Excel / Hệ thống)] --> F
    F --> H{So sánh<br/>Điểm KT và Điểm thi}
    H -->|Khớp| I[✔ Khớp]
    H -->|Lệch| J[✘ Ghi vào KHONGKHOP]
    I --> K[Lưu lịch sử phiên]
    J --> K
```

---

## ✨ Tính năng

| Nhóm | Chi tiết |
|------|----------|
| 👤 **Tài khoản & phân quyền** | 3 vai trò `superadmin` / `admin` / `user`; đăng nhập, đăng xuất, **quên mật khẩu** (OTP qua Gmail); trang cá nhân (đổi thông tin, ảnh đại diện, mật khẩu). |
| 🗂️ **Quản trị** | Import **học phần** & **danh sách điểm** từ Excel/HTML; **quản lý tài khoản** theo cấp quyền; **cấu hình model AI** (YOLO/VietOCR). |
| 🔍 **Đối sánh điểm** | 2 chế độ: **Ảnh ⟷ Điểm hệ thống** và **Excel ⟷ Ảnh**. Ghép theo MSSV, so sánh Điểm KT/Điểm thi, đánh dấu sai lệch. |
| 🕘 **Lịch sử đối sánh** | Mỗi phiên lưu snapshot JSON toàn bộ kết quả + tệp đã tải lên để xem lại. |
| 🤖 **Trợ lý AI** | Chatbox hỏi đáp về dữ liệu trong CSDL (RAG) qua Gemini. |

---

## 🛠️ Công nghệ

| Nhóm | Thành phần |
|------|-----------|
| Backend | Python 3.10+, **Flask**, mysql-connector-python |
| CSDL | **MySQL / MariaDB** (XAMPP) - database `phanmemrasoat` |
| Thị giác máy tính | **Ultralytics YOLOv11** (khoanh vị trí header/dòng điểm), **VietOCR** (đọc chữ viết tay) |
| AI ngoài | **Gemini API** (đọc lại dự phòng + Trợ lý AI) |
| Xử lý Excel | pandas, openpyxl, beautifulsoup4, lxml *(file `.xls` thực chất là HTML)* |
| Xử lý ảnh | Pillow, OpenCV, NumPy; PyMuPDF (đọc PDF) |

---

## 🚀 Cài đặt & chạy

> Yêu cầu: **Python 3.10+**, **XAMPP** (bật MySQL). Khuyến nghị GPU CUDA - không có vẫn chạy bằng CPU (chậm hơn).

```bash
# 1. Cài thư viện
pip install -r requirements.txt

# 2. Tạo file cấu hình từ mẫu rồi điền API key (xem phần Cấu hình)
cp .env.example .env

# 3. Tải model AI đặt vào static/models/ (xem phần Model AI)

# 4. Bật MySQL trong XAMPP Control Panel, rồi chạy:
python app.py
```

Mở trình duyệt tại **<http://localhost:5000>**.

Lần chạy đầu, ứng dụng **tự tạo bảng** (theo `schema.sql`) và **3 tài khoản mẫu**:

| Vai trò | Email | Mật khẩu |
|---------|-------|----------|
| `superadmin` | `admin@truong.edu.vn` | `admin123` |
| `admin` | `quantri@truong.edu.vn` | `quantri123` |
| `user` | `user@truong.edu.vn` | `user123` |

> ⚠️ **Đổi mật khẩu các tài khoản mẫu ngay** sau lần đăng nhập đầu tiên.

---

## 🔑 Cấu hình

Mỗi tính năng AI độc lập - thiếu key nào thì **chỉ tính năng đó tạm tắt**, phần còn
lại vẫn chạy bình thường. Có 2 cách cấu hình (chọn 1):

**Cách 1 - Biến môi trường (khuyến nghị):** điền vào file `.env`

| Biến | Dùng cho |
|------|----------|
| `FLASK_SECRET_KEY` | Khoá bí mật phiên đăng nhập Flask |
| `GEMINI_API_KEY` | Trợ lý AI (chatbox) |
| `GEMINI_API_KEY_1`, `GEMINI_API_KEY_2` | Gemini đọc lại header/dòng điểm khi VietOCR chưa khớp (key chính + dự phòng) |
| `GMAIL_USER`, `GMAIL_APP_PASSWORD` | Gửi OTP quên mật khẩu qua Gmail |

**Cách 2 - Sửa trực tiếp** trong `cau_hinh.py`, `gemini_nhan_dien.py`, `gui_email.py`.

- 🔗 Lấy **Gemini API key** tại **Google AI Studio**.
- 📧 **Gmail App Password**: bật *Xác minh 2 bước* rồi tạo *Mật khẩu ứng dụng* (16 ký tự) tại <https://myaccount.google.com/apppasswords>.
- 🗄️ **CSDL**: mặc định `host=localhost, user=root, password=(trống)` theo XAMPP - đổi trong `ketnoi_csdl.py` nếu khác.

---

## 🧩 Model AI

App cần **2 file model** đặt trong thư mục `static/models/`:

| File | Kích thước | Vai trò |
|------|-----------|---------|
| `yolo_model.pt` | ~5 MB | YOLOv11 - khoanh vị trí header/dòng điểm |
| `ocr_model.pth` | ~145 MB | VietOCR - đọc chữ viết tay |

Model **không kèm trong repo** (file OCR ~145 MB vượt giới hạn 100 MB của GitHub).

> 📥 **Tải model:** [Google Drive - YOSCAN models](https://drive.google.com/drive/folders/1WOCtOpqgQ-Q3bYhUsgmqofym352Gzrh4?usp=sharing)

Tải xong đặt đúng tên 2 file vào `static/models/`. Chưa có model thì giao diện web
vẫn chạy được, nhưng chức năng nhận diện/đối sánh sẽ báo lỗi khi sử dụng.

---

## 📁 Cấu trúc thư mục

```
yoscan/
├── app.py                 # Flask: route đăng nhập, trang chủ, admin, đối sánh, trợ lý
├── ketnoi_csdl.py         # Kết nối MySQL + tạo bảng + tài khoản mẫu
├── schema.sql             # Lược đồ các bảng CSDL
├── core_model.py          # Lõi: YOLO + VietOCR + bóc tách + đối sánh dòng điểm
├── can_chinh.py           # Căn chỉnh ảnh phiếu theo form mẫu (SIFT)
├── gemini_nhan_dien.py    # Gemini đọc lại header/dòng điểm khi VietOCR chưa khớp (2 key)
├── excel_utils.py         # Đọc Excel học phần & danh sách điểm
├── nghiepvu.py            # Nghiệp vụ CSDL (import, tài khoản, KHONGKHOP, lịch sử…)
├── tro_ly.py              # Trợ lý AI (RAG trên CSDL, gọi Gemini)
├── cau_hinh.py            # Cấu hình Trợ lý AI (API key, model)
├── gui_email.py           # Gửi OTP quên mật khẩu (Gmail SMTP)
├── hang_doi.py            # Hàng đợi báo tiến độ xử lý
├── xoa_du_lieu.py         # Tiện ích xoá dữ liệu (giữ TAIKHOAN, KHOA, HOCPHAN)
├── ve_anh_mau_landing.py  # Sinh ảnh minh hoạ cho trang chủ
├── requirements.txt
├── .env.example           # Mẫu biến môi trường
├── templates/             # base, login, home, doisanh, ket_qua, lichsu, qt_* (quản trị)…
└── static/
    ├── css/ · fonts/ · img/ · videos/   # giao diện
    ├── mau/               # ảnh phiếu mẫu (form căn chỉnh)
    ├── models/            # model AI (tải riêng - .gitignore)
    ├── uploads/ · crops/  # dữ liệu runtime (.gitignore)
    └── avatars/           # ảnh đại diện (giữ default.png)
```

---

## 🗄️ Cơ sở dữ liệu

Các bảng chính (chi tiết trong `schema.sql`, app tự tạo khi khởi động):

| Bảng | Vai trò |
|------|---------|
| `TAIKHOAN` | Người dùng, vai trò, ảnh đại diện, trạng thái |
| `KHOA`, `HOCPHAN` | Danh mục khoa & học phần |
| `THONGTIN_DANHSACH` | Mỗi đợt điểm (mã `HT…`/`ND…`) gắn học phần + người tải |
| `SINHVIEN_EXEL` | Từng sinh viên + Điểm KT/Thi trong một đợt |
| `KHONGKHOP` | Từng dòng sai lệch của một phiên đối sánh |
| `LICHSUDOISANH` | Snapshot JSON kết quả mỗi phiên đối sánh |
| `TAITEP` | Tệp Excel/ảnh tải lên trong một phiên |
| `PHIENBAN` | Phiên bản model AI đang dùng |
| `CUOCTROTRUYEN`, `TINNHAN` | Lịch sử trò chuyện với Trợ lý AI |

---

## 🖼️ Giao diện

| Quy trình nhận diện | Đối sánh điểm |
|:---:|:---:|
| ![Quy trình](static/img/landing/quytrinh-1.png) | ![Đối sánh](static/img/landing/tinhnang-doisanh.png) |
| **Lịch sử đối sánh** | **Trợ lý AI** |
| ![Lịch sử](static/img/landing/tinhnang-lichsu.png) | ![Trợ lý](static/img/landing/tinhnang-troly.png) |

---

<div align="center">
<sub>© 2026 YOSCAN - Trần Hoàng Khải</sub>
</div>
