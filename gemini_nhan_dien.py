import base64
import io
import json
import os
import re
import sys
import time

import requests
from PIL import Image, ImageOps


class GeminiError(Exception):
    pass


API_KEYS = [
    os.environ.get("GEMINI_API_KEY_1", "DAN_KEY_GEMINI_CHINH"),
    os.environ.get("GEMINI_API_KEY_2", "DAN_KEY_GEMINI_DU_PHONG"),
]

MODEL = "gemini-2.5-flash"

BASE_URL = "https://generativelanguage.googleapis.com/v1beta"
TIMEOUT = 60

HEADER_KEYS = ["mon", "ma_hp", "hoc_ky", "nam_hoc", "nhom", "khoa"]
DONG_KEYS = ["stt", "mssv", "ho_ten", "ngay_sinh", "lop", "diem_kt", "diem_thi"]

_PROMPT = (
    "Đây là phần ĐẦU của một phiếu/bảng GHI ĐIỂM THI của trường đại học Việt Nam. "
    "Hãy đọc và TRÍCH XUẤT thông tin chung của phiếu, CHỈ TRẢ VỀ MỘT JSON duy nhất "
    "(không kèm giải thích, không markdown) với các khóa:\n"
    '{\n'
    '  "mon": "tên học phần",\n'
    '  "ma_hp": "mã học phần nếu có",\n'
    '  "hoc_ky": "học kỳ",\n'
    '  "nam_hoc": "năm học",\n'
    '  "nhom": "số nhóm / lớp học phần",\n'
    '  "khoa": "khoa hoặc ngành nếu có"\n'
    '}\n'
    "Khóa nào không thấy/không đọc được thì để chuỗi rỗng \"\". "
    "TUYỆT ĐỐI không viết gì ngoài JSON."
)

_PROMPT_DONG = (
    "Đây là ảnh MỘT DÒNG trong bảng ghi điểm thi của trường đại học Việt Nam. "
    "Các cột theo thứ tự: STT, MSSV (mã số sinh viên gồm nhiều chữ số), Họ và "
    "tên, Ngày sinh, Lớp (mã chữ+số như B025PT1), rồi HAI Ô ĐIỂM VIẾT TAY: "
    "Điểm kiểm tra (Đ.KT) rồi Điểm thi (Đ.Thi).\n"
    "HAI Ô ĐIỂM QUAN TRỌNG NHẤT - mỗi ô là một số từ 0 đến 10, thường có 1 chữ "
    "số thập phân (vd 5.5, 6.0, 7.5, 8.0, 10). NHÌN THẬT KỸ TỪNG NÉT chữ số "
    "viết tay, phân biệt cẩn thận các số dễ nhầm: 0/6, 5/6, 1/7, 4/9, 3/8, 2/7. "
    "Đọc đúng cả phần nguyên lẫn phần thập phân của mỗi ô.\n"
    "CHỈ TRẢ VỀ MỘT JSON duy nhất (không kèm giải thích, không markdown):\n"
    '{\n'
    '  "stt": "số thứ tự",\n'
    '  "mssv": "mã số sinh viên",\n'
    '  "ho_ten": "họ và tên",\n'
    '  "ngay_sinh": "ngày sinh dạng dd-mm-yyyy",\n'
    '  "lop": "lớp",\n'
    '  "diem_kt": "điểm kiểm tra, dạng 5.5",\n'
    '  "diem_thi": "điểm thi, dạng 3.0"\n'
    '}\n'
    "Khóa nào không thấy/không đọc được thì để chuỗi rỗng \"\". "
    "TUYỆT ĐỐI không viết gì ngoài JSON."
)


def _key_hop_le(k):
    k = (k or "").strip()
    return bool(k) and not k.upper().startswith("DAN_KEY")


def co_key():
    return any(_key_hop_le(k) for k in API_KEYS)


def san_sang():
    return co_key()


def _cau_hinh_sinh():
    cfg = {"temperature": 0, "response_mime_type": "application/json"}
    if MODEL.startswith("gemini-2.5"):
        cfg["thinkingConfig"] = {"thinkingBudget": 0}
    elif MODEL.startswith("gemini-3"):
        cfg["thinkingConfig"] = {"thinkingLevel": "low"}
    return cfg


def _payload_anh(image_b64, mime, prompt):
    return {
        "contents": [{
            "parts": [
                {"inline_data": {"mime_type": mime, "data": image_b64}},
                {"text": prompt},
            ]
        }],
        "generationConfig": _cau_hinh_sinh(),
    }


def _giay_cho_thu_lai(resp):
    try:
        for d in resp.json().get("error", {}).get("details", []):
            m = re.match(r"(\d+(?:\.\d+)?)s", str(d.get("retryDelay", "")))
            if m:
                return min(float(m.group(1)) + 1.0, 60.0)
    except Exception:
        pass
    return 25.0


def _goi_1_key(key, payload):
    url = f"{BASE_URL}/models/{MODEL}:generateContent"
    try:
        r = requests.post(
            url,
            headers={"x-goog-api-key": key, "Content-Type": "application/json"},
            json=payload, timeout=TIMEOUT,
        )
    except requests.RequestException as e:
        raise GeminiError(f"Lỗi mạng khi gọi Gemini: {e}")

    if r.status_code != 200:
        try:
            msg = r.json().get("error", {}).get("message", "")
        except Exception:
            msg = ""
        err = GeminiError(f"Gemini HTTP {r.status_code}: {msg or r.text[:200]}")
        err.status = r.status_code
        if r.status_code == 429:
            err.retry_sau = _giay_cho_thu_lai(r)
        raise err

    data = r.json()
    cands = data.get("candidates") or []
    if not cands:
        fb = data.get("promptFeedback", {})
        raise GeminiError(f"Gemini không trả kết quả (có thể bị chặn: {fb}).")
    parts = (cands[0].get("content") or {}).get("parts") or []
    text = "".join(p.get("text", "") for p in parts).strip()
    if not text:
        raise GeminiError("Gemini trả về rỗng.")
    return text


def _goi_gemini(payload, so_lan_thu=3):
    keys = [k for k in API_KEYS if _key_hop_le(k)]
    if not keys:
        raise GeminiError(
            "Chưa cấu hình API key Gemini. Hãy mở gemini_nhan_dien.py và điền "
            "API_KEYS.")
    loi = []
    for lan in range(1, so_lan_thu + 1):
        cho = 0.0
        for i, key in enumerate(keys):
            try:
                return _goi_1_key(key, payload)
            except GeminiError as e:
                nhan = "CHÍNH" if i == 0 else "DỰ PHÒNG"
                loi.append(f"key {nhan}: {e}")
                print(f"[GEMINI] Key {nhan} lỗi -> thử key kế tiếp. ({e})")
                if getattr(e, "status", 0) == 429:
                    cho = max(cho, getattr(e, "retry_sau", 25.0))
        if cho and lan < so_lan_thu:
            print(f"[GEMINI] Hết hạn mức phút (429) - chờ {cho:.0f}s rồi tự "
                  f"thử lại (vòng {lan + 1}/{so_lan_thu})...")
            time.sleep(cho)
            continue
        break
    raise GeminiError("Tất cả API key Gemini đều lỗi. " + " | ".join(loi))


def _pil_tu(anh):
    if isinstance(anh, Image.Image):
        return anh.convert("RGB")
    if not anh or not os.path.exists(anh):
        raise GeminiError(f"Không tìm thấy ảnh: {anh}")
    return ImageOps.exif_transpose(Image.open(anh)).convert("RGB")


def _doc_anh_b64(anh):
    pil = _pil_tu(anh)
    buf = io.BytesIO()
    pil.save(buf, format="JPEG", quality=92)
    return base64.b64encode(buf.getvalue()).decode(), "image/jpeg"


def _dict_theo_khoa(data, keys):
    out = {k: "" for k in keys}
    if isinstance(data, dict):
        for k in keys:
            v = data.get(k, "")
            out[k] = str(v).strip() if v is not None else ""
    return out


def _boc_json_theo_khoa(text, keys):
    m = re.search(r"\{.*\}", text or "", re.DOTALL)
    data = None
    if m:
        try:
            data = json.loads(m.group(0))
        except Exception:
            data = None
    return _dict_theo_khoa(data, keys)


def _boc_header_json(text):
    return _boc_json_theo_khoa(text, HEADER_KEYS)


def doc_header_anh(anh):
    b64, mime = _doc_anh_b64(anh)
    text = _goi_gemini(_payload_anh(b64, mime, _PROMPT))
    return _boc_header_json(text)


def doc_dong_diem_anh(anh):
    b64, mime = _doc_anh_b64(anh)
    text = _goi_gemini(_payload_anh(b64, mime, _PROMPT_DONG))
    return _boc_json_theo_khoa(text, DONG_KEYS)


def doc_nhieu_dong_diem_anh(anh_ds):
    import hang_doi as tien_do
    n = len(anh_ds)
    out = []
    for i, anh in enumerate(anh_ds, 1):
        tien_do.tien((i - 1) / max(1, n),
                     f"Gemini đang đọc lại dòng {i}/{n}…")
        try:
            out.append(doc_dong_diem_anh(anh))
        except GeminiError as e:
            print(f"[GEMINI] Đọc dòng {i}/{n} lỗi (giữ VietOCR): {e}")
            out.append(None)
    tien_do.tien(1.0)
    return out


def _kiem_tra_key():
    payload = {"contents": [{"parts": [{"text": "Trả lời đúng 1 từ: OK"}]}]}
    for i, key in enumerate(API_KEYS):
        nhan = "CHÍNH (K1)" if i == 0 else "DỰ PHÒNG (K2)"
        if not _key_hop_le(key):
            print(f"- Key {nhan}: (chưa điền)")
            continue
        try:
            text = _goi_1_key(key, payload)
            print(f"- Key {nhan}: OK -> {text[:40]!r}")
        except GeminiError as e:
            print(f"- Key {nhan}: LỖI -> {e}")


if __name__ == "__main__":
    if len(sys.argv) >= 2 and sys.argv[1] == "--check":
        print(f"Kiểm tra key Gemini (model={MODEL}):")
        _kiem_tra_key()
    elif len(sys.argv) >= 2:
        print(f"Đọc header ảnh: {sys.argv[1]} (model={MODEL})")
        print(json.dumps(doc_header_anh(sys.argv[1]), ensure_ascii=False, indent=2))
    else:
        print("Cách dùng:\n  python gemini_nhan_dien.py --check\n  python gemini_nhan_dien.py duong_dan_anh.jpg")
