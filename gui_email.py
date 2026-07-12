import os
import smtplib
from email.mime.text import MIMEText

GMAIL_USER = os.environ.get("GMAIL_USER", "ten-cua-ban@gmail.com")
GMAIL_APP_PASSWORD = os.environ.get("GMAIL_APP_PASSWORD", "mat-khau-ung-dung-16-ky-tu")

TEN_HE_THONG = "YOSCAN"


def co_cau_hinh():
    return (
        bool(GMAIL_USER) and GMAIL_USER != "ten-cua-ban@gmail.com"
        and bool(GMAIL_APP_PASSWORD) and GMAIL_APP_PASSWORD != "mat-khau-ung-dung-16-ky-tu"
    )


def gui_ma_xac_nhan(email_nhan, ma):
    if not co_cau_hinh():
        raise RuntimeError(
            "Chưa cấu hình Gmail gửi mail - điền GMAIL_USER/GMAIL_APP_PASSWORD "
            "trong file gui_email.py.")

    noi_dung = (
        f"Mã xác nhận đặt lại mật khẩu {TEN_HE_THONG} của bạn là: {ma}\n\n"
        "Mã có hiệu lực trong 10 phút. Nếu bạn không yêu cầu đặt lại mật khẩu, "
        "vui lòng bỏ qua email này."
    )
    msg = MIMEText(noi_dung, "plain", "utf-8")
    msg["Subject"] = f"[{TEN_HE_THONG}] Mã xác nhận đặt lại mật khẩu"
    msg["From"] = GMAIL_USER
    msg["To"] = email_nhan

    with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=20) as server:
        server.login(GMAIL_USER, GMAIL_APP_PASSWORD)
        server.sendmail(GMAIL_USER, [email_nhan], msg.as_string())
