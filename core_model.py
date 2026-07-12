import os
import re
import time
import warnings
import unicodedata

import torch
from PIL import Image, ImageOps

os.environ.setdefault("YOLO_AUTOINSTALL", "false")
from ultralytics import YOLO
from vietocr.tool.predictor import Predictor
from vietocr.tool.config import Cfg

import gemini_nhan_dien as gemini_header

import hang_doi as tien_do

try:
    import can_chinh
except Exception as _e_cc:
    can_chinh = None
    print(f"[CAN_CHINH] Không nạp được module căn chỉnh (bỏ qua): {_e_cc}")

warnings.filterwarnings("ignore")

ROOT_DIR = os.path.dirname(os.path.abspath(__file__))
MODEL_DIR = os.path.join(ROOT_DIR, "static", "models")
CROP_DIR = os.path.join(ROOT_DIR, "static", "crops")
os.makedirs(CROP_DIR, exist_ok=True)

YOLO_FILE_MAC_DINH = "yolo_model.pt"
OCR_FILE_MAC_DINH = "ocr_model.pth"
EXT_YOLO = ".pt"
EXT_OCR = ".pth"

_yolo_file = YOLO_FILE_MAC_DINH
_ocr_file = OCR_FILE_MAC_DINH

CLASS_HOC_KY = 0
CLASS_HOC_PHAN = 1
CLASS_NHOM = 2
CLASS_DONG = 3

THIET_BI = "cuda:0" if torch.cuda.is_available() else "cpu"

_yolo_model = None
_ocr_predictor = None


def duong_dan_yolo():
    return os.path.join(MODEL_DIR, _yolo_file)


def duong_dan_ocr():
    return os.path.join(MODEL_DIR, _ocr_file)


def liet_ke_model():
    ds_yolo, ds_ocr = [], []
    try:
        for f in sorted(os.listdir(MODEL_DIR)):
            low = f.lower()
            if low.endswith(EXT_OCR):
                ds_ocr.append(f)
            elif low.endswith(EXT_YOLO):
                ds_yolo.append(f)
    except FileNotFoundError:
        pass
    return {"yolo": ds_yolo, "ocr": ds_ocr}


def model_dang_dung():
    return {"yolo": _yolo_file, "ocr": _ocr_file}


def chon_model(yolo=None, ocr=None):
    global _yolo_file, _ocr_file, _yolo_model, _ocr_predictor
    if yolo and yolo != _yolo_file and os.path.exists(os.path.join(MODEL_DIR, yolo)):
        _yolo_file = yolo
        _yolo_model = None
    if ocr and ocr != _ocr_file and os.path.exists(os.path.join(MODEL_DIR, ocr)):
        _ocr_file = ocr
        _ocr_predictor = None


def lay_yolo():
    global _yolo_model
    if _yolo_model is None:
        p = duong_dan_yolo()
        if not os.path.exists(p):
            raise FileNotFoundError(f"Thiếu model YOLO: {p}")
        _yolo_model = YOLO(p)
        print(f"[MODEL] Đã nạp YOLO '{_yolo_file}' ({THIET_BI})")
    return _yolo_model


def lay_ocr():
    global _ocr_predictor
    if _ocr_predictor is None:
        p = duong_dan_ocr()
        if not os.path.exists(p):
            raise FileNotFoundError(f"Thiếu model VietOCR: {p}")
        config = Cfg.load_config_from_name("vgg_transformer")
        custom_vocab = "0123456789., " + config["vocab"]
        config["vocab"] = "".join(dict.fromkeys(custom_vocab))
        config["cnn"].pop("pretrained", None)
        config["cnn"]["pretrained"] = False
        config["weights"] = p
        config["device"] = THIET_BI
        _ocr_predictor = Predictor(config)
        print(f"[MODEL] Đã nạp VietOCR '{_ocr_file}' ({THIET_BI})")
    return _ocr_predictor


def models_san_sang():
    return os.path.exists(duong_dan_yolo()) and os.path.exists(duong_dan_ocr())


def _do_chong_lan(b1, b2):
    x_left, y_top = max(b1[0], b2[0]), max(b1[1], b2[1])
    x_right, y_bottom = min(b1[2], b2[2]), min(b1[3], b2[3])
    if x_right < x_left or y_bottom < y_top:
        return 0.0
    inter = (x_right - x_left) * (y_bottom - y_top)
    a1 = (b1[2] - b1[0]) * (b1[3] - b1[1])
    a2 = (b2[2] - b2[0]) * (b2[3] - b2[1])
    return inter / min(a1, a2) if min(a1, a2) > 0 else 0.0


def _loc_trung(boxes):
    keep = [True] * len(boxes)
    for i in range(len(boxes)):
        if not keep[i]:
            continue
        for j in range(i + 1, len(boxes)):
            if not keep[j]:
                continue
            if _do_chong_lan(boxes[i], boxes[j]) >= 0.8:
                ai = (boxes[i][2] - boxes[i][0]) * (boxes[i][3] - boxes[i][1])
                aj = (boxes[j][2] - boxes[j][0]) * (boxes[j][3] - boxes[j][1])
                if ai < aj:
                    keep[i] = False
                    break
                else:
                    keep[j] = False
    return [boxes[i] for i in range(len(boxes)) if keep[i]]


_DIEM_RE = re.compile(r"^\d{1,2}[.,\-]\d$")
_MSSV_RE = re.compile(r"^[A-Za-z]?\d{6,}$")
_NGAYSINH_RE = re.compile(r"^\d{1,2}[-/]\d{1,2}[-/]\d{2,4}$")
_LOP_RE = re.compile(r"^B\d{2}[A-Za-zĐđ]{2}\d$")
_TU_GHI_CHU = {"đạt", "vắng", "trượt", "k.", "k.đạt", "thi"}


def _text_co_nghia(s):
    s = (s or "").strip()
    if len(s) < 4:
        return False
    chu = sum(ch.isalpha() for ch in s)
    if chu / max(1, len(s)) < 0.5:
        return False
    tu = [t for t in s.split() if sum(c.isalpha() for c in t) >= 2]
    return len(tu) >= 2


def chuan_hoa_diem(s):
    if s is None:
        return ""
    s = str(s).strip().replace(",", ".").replace("-", ".").replace(" ", "")
    if re.fullmatch(r"\d{2}", s):
        s = "10.0" if s == "10" else f"{s[0]}.{s[1]}"
    try:
        return f"{float(s):.1f}"
    except ValueError:
        return ""


def tach_dong(text):
    tokens = text.split()

    mssv, mssv_idx = "", -1
    for i, t in enumerate(tokens):
        if _MSSV_RE.match(t):
            mssv, mssv_idx = t.upper(), i
            break

    dob, dob_idx = "", -1
    for i, t in enumerate(tokens):
        if _NGAYSINH_RE.match(t):
            dob, dob_idx = t, i
            break

    score_idx = [i for i, t in enumerate(tokens) if _DIEM_RE.match(t)]
    diem_kt = tokens[score_idx[-2]] if len(score_idx) >= 2 else ""
    diem_thi = tokens[score_idx[-1]] if len(score_idx) >= 1 else ""

    stt = tokens[0] if tokens and re.fullmatch(r"\d{1,3}", tokens[0]) else ""

    hoten = ""
    if mssv_idx >= 0:
        end = dob_idx if dob_idx > mssv_idx else (score_idx[0] if score_idx else len(tokens))
        name_tokens = []
        for t in tokens[mssv_idx + 1:end]:
            if t.lower() in _TU_GHI_CHU:
                break
            name_tokens.append(t)
        hoten = " ".join(name_tokens)

    lop = ""
    if dob_idx >= 0 and dob_idx + 1 < len(tokens):
        cand = tokens[dob_idx + 1]
        if _LOP_RE.match(cand) or not _DIEM_RE.match(cand):
            lop = cand
    if not lop:
        lop = next((t for t in tokens if _LOP_RE.match(t)), "")

    return {
        "stt": stt,
        "mssv": mssv,
        "hoten": hoten,
        "ngaysinh": dob,
        "lop": lop,
        "diem_kt": diem_kt,
        "diem_thi": diem_thi,
        "diem_kt_chuan": chuan_hoa_diem(diem_kt),
        "diem_thi_chuan": chuan_hoa_diem(diem_thi),
    }


def _khong_dau_giu_vi_tri(s):
    out = []
    for ch in str(s or ""):
        if ch == "đ":
            out.append("d")
            continue
        if ch == "Đ":
            out.append("D")
            continue
        d = unicodedata.normalize("NFD", ch)
        out.append(d[0] if d else ch)
    return "".join(out)


_ROMAN_HK = {"i": "1", "ii": "2", "iii": "3", "iv": "4", "v": "5"}


def tach_header_vietocr(text_hoc_ky, text_hoc_phan, text_nhom):
    h = {"mon": "", "ma_hp": "", "hoc_ky": "", "nam_hoc": "", "nhom": "", "khoa": ""}
    t_hk = str(text_hoc_ky or "").strip()
    t_hp = str(text_hoc_phan or "").strip()
    t_nh = str(text_nhom or "").strip()

    m = re.search(r"(20\d{2})\s*[-–-]\s*(20\d{2})", t_hk + " " + t_hp)
    if m:
        h["nam_hoc"] = f"{m.group(1)}-{m.group(2)}"

    khd_hk = _khong_dau_giu_vi_tri(t_hk).lower()
    m = re.search(r"hoc\s*k[iy]\w*\s*[:.]?\s*(\d|iv|v|i{1,3})\b", khd_hk)
    if m:
        so = m.group(1)
        h["hoc_ky"] = _ROMAN_HK.get(so, so)

    khd_hp = _khong_dau_giu_vi_tri(t_hp)
    vi_tri_ma = len(t_hp)
    for m in re.finditer(r"\(([A-Za-z0-9][A-Za-z0-9 .\-]{2,14})\)", khd_hp):
        ruot = m.group(1).replace(" ", "")
        if re.search(r"[A-Za-z]", ruot) and re.search(r"\d", ruot):
            h["ma_hp"] = ruot.upper()
            vi_tri_ma = m.start()

    khd_low = khd_hp.lower()
    cuoi = vi_tri_ma if h["ma_hp"] else len(t_hp)
    vt_nhom = khd_low.find("nhom")
    if vt_nhom > 0:
        cuoi = min(cuoi, vt_nhom)
    mon = t_hp[:cuoi]
    m = re.match(r"\s*hoc\s*phan\s*[:.]?\s*", _khong_dau_giu_vi_tri(mon).lower())
    if m:
        mon = mon[m.end():]
    mon = re.sub(r"\s+", " ", mon).strip(" :.-…")
    if _text_co_nghia(mon):
        h["mon"] = mon

    m = re.search(r"\d{1,3}", t_nh)
    if not m:
        m = re.search(r"nhom\s*[:.]?\s*(\d{1,3})", khd_low)
    if m:
        h["nhom"] = m.group(1) if m.lastindex else m.group(0)
    return h


_LUOI_PAD = 6


def _boxes_dong_tu_luoi(image_path, bang_box=None):
    if can_chinh is None:
        return None
    img = can_chinh.doc_anh_unicode(image_path)
    if img is None:
        return None
    if bang_box is None:
        bang_box = can_chinh.do_khung_bang(img)
    if bang_box is None:
        return None

    h_img, w_img = img.shape[:2]
    x, y, w, h = bang_box
    x0, y0 = max(0, x - _LUOI_PAD), max(0, y - _LUOI_PAD)
    x9, y9 = min(w_img, x + w + _LUOI_PAD), min(h_img, y + h + _LUOI_PAD)
    dai = can_chinh.tim_dai_dong(img, box=(x0, y0, x9 - x0, y9 - y0))
    if not dai or not dai.get("bands"):
        return None

    bands = [(int(y1), int(y2)) for (y1, y2) in dai["bands"] if y2 - y1 >= 8]
    if not bands:
        return None
    cao = sorted(y2 - y1 for (y1, y2) in bands)
    h_med = cao[len(cao) // 2]
    if len(bands) >= 5:
        bands = [(y1, y2) for (y1, y2) in bands
                 if 0.55 * h_med <= (y2 - y1) <= 1.8 * h_med]
    if not bands:
        return None

    y_tieu_de = bands[0][0] if bands[0][0] - y < 0.5 * h_med else None

    bx, _by, bw, _bh = dai["box"]
    boxes = [[int(bx), y1, int(bx + bw), y2, 1.0, CLASS_DONG] for (y1, y2) in bands]
    return boxes, y_tieu_de


def _bo_dai_trong(rows):
    return [r for r in rows
            if len((r.get("raw_text") or "").strip()) >= 8
            or chuan_mssv(r.get("mssv", ""))]


def _header_vietocr_khop(h):
    if not h.get("ma_hp") or not _text_co_nghia(h.get("mon", "")):
        return False
    return bool(h.get("nam_hoc") or h.get("hoc_ky"))


def _doc_header_vietocr(pil_goc, boxes):
    ocr = lay_ocr()
    texts = {CLASS_HOC_KY: "", CLASS_HOC_PHAN: "", CLASS_NHOM: ""}
    for b in boxes:
        x1, y1, x2, y2, _conf, cls_id = b
        cls_id = int(cls_id)
        if cls_id not in texts or texts[cls_id]:
            continue
        crop = pil_goc.crop((int(x1), int(y1), int(x2), int(y2)))
        try:
            texts[cls_id] = (ocr.predict(crop) or "").strip()
        except Exception:
            texts[cls_id] = ""
    return tach_header_vietocr(
        texts[CLASS_HOC_KY], texts[CLASS_HOC_PHAN], texts[CLASS_NHOM])


def nhan_dien_header_anh(image_path, conf=0.5, angle=0.0, luu_crop=True,
                         xac_thuc_header=None, doc_header=True,
                         dong_tu_luoi=False):
    yolo = lay_yolo()

    pil = Image.open(image_path)
    pil = ImageOps.exif_transpose(pil)
    if angle:
        pil = pil.rotate(-angle, expand=True, fillcolor=(255, 255, 255))
    pil = pil.convert("RGB")
    pil.save(image_path)

    bang_box, da_can_chinh = None, False
    if can_chinh is not None:
        try:
            _anh = can_chinh.doc_anh_unicode(image_path)
            if _anh is not None:
                _anh_thang, da_can_chinh, bang_box = can_chinh.nan_thang_trang(_anh)
                if da_can_chinh:
                    _goc, _duoi = os.path.splitext(image_path)
                    duong_dan_nan = f"{_goc}_nan{_duoi or '.jpg'}"
                    can_chinh.ghi_anh_unicode(duong_dan_nan, _anh_thang, quality=95)
                    image_path = duong_dan_nan
                    print("[CAN_CHINH] Đã nắn thẳng trang theo lưới bảng "
                          f"(homography) -> {os.path.basename(duong_dan_nan)}.")
        except Exception as _e:
            bang_box, da_can_chinh = None, False
            print(f"[CAN_CHINH] Bỏ qua nắn thẳng (không ảnh hưởng luồng): {_e}")

    results = yolo.predict(source=image_path, conf=conf, verbose=False)
    raw = []
    for result in results:
        for box in result.boxes:
            x1, y1, x2, y2 = box.xyxy[0].cpu().numpy().tolist()
            cls_id = int(box.cls[0].cpu().numpy())
            conf_v = float(box.conf[0].cpu().numpy())
            raw.append([x1, y1, x2, y2, conf_v, cls_id])

    boxes = _loc_trung(raw)
    boxes.sort(key=lambda b: b[1])

    co_header = len({int(b[5]) for b in boxes if int(b[5]) != CLASS_DONG}) >= 2
    if doc_header == "auto":
        doc_header = co_header

    y_dong_tieu_de = None
    if dong_tu_luoi:
        dai = _boxes_dong_tu_luoi(image_path, bang_box)
        if dai:
            dong_luoi, y_dong_tieu_de = dai
            boxes = [b for b in boxes if int(b[5]) != CLASS_DONG] + dong_luoi
            boxes.sort(key=lambda b: b[1])
            print(f"[LUOI] Dòng điểm cắt theo lưới kẻ: {len(dong_luoi)} dải "
                  f"(không dùng hộp dòng của YOLO).")
        else:
            print("[LUOI] Không dò được lưới kẻ -> dùng lại hộp dòng của YOLO.")

    pil_goc = Image.open(image_path).convert("RGB")
    W, H = pil_goc.size
    base = os.path.splitext(os.path.basename(image_path))[0]
    header = {"hoc_ky": "", "hoc_phan": "", "nhom": "",
              "mon": "", "ma_hp": "", "nam_hoc": "", "khoa": ""}

    hop_header = [b for b in boxes if int(b[5]) != CLASS_DONG]

    nguon_header, loi_header, ma_dot_khop = "gemini", "", ""
    h_ocr = {}
    if not doc_header:
        nguon_header = "trang_phu"
    if doc_header and hop_header:
        try:
            h_ocr = _doc_header_vietocr(pil_goc, boxes)
        except Exception as e:
            h_ocr = {}
            print(f"[HEADER] VietOCR đọc header lỗi (bỏ qua, dùng Gemini): {e}")
    co_du_lieu_ocr = any(h_ocr.get(k) for k in ("ma_hp", "mon", "hoc_ky", "nam_hoc"))
    if co_du_lieu_ocr:
        if xac_thuc_header is not None:
            try:
                ma_dot_khop = str(xac_thuc_header(h_ocr) or "")
            except Exception as e:
                ma_dot_khop = ""
                print(f"[HEADER] Xác thực header VietOCR lỗi: {e}")
            if ma_dot_khop:
                header.update(h_ocr)
                header["hoc_phan"] = header["mon"]
                nguon_header = "vietocr"
        elif _header_vietocr_khop(h_ocr):
            header.update(h_ocr)
            header["hoc_phan"] = header["mon"]
            nguon_header = "vietocr"

    dong_ys = [b[1] for b in boxes if int(b[5]) == CLASS_DONG]
    if dong_ys:
        y_cat = int(min(dong_ys))
    elif bang_box is not None:
        y_cat = int(bang_box[1])
    else:
        y_cat = int(H * 0.4)
    y_cat = max(1, min(y_cat, H))
    y_cat_header = y_cat
    if hop_header:
        y_duoi_header = int(max(b[3] for b in hop_header)) + 12
        if 0 < y_duoi_header < y_cat:
            y_cat_header = y_duoi_header
    header_crop_pil = pil_goc.crop((0, 0, W, y_cat_header))
    header_crop_path, header_crop_url = "", ""
    if luu_crop and doc_header:
        fname_h = f"{base}_{int(time.time()*1000)}_header.jpg"
        header_crop_path = os.path.join(CROP_DIR, fname_h)
        header_crop_pil.save(header_crop_path, "JPEG", quality=90)
        header_crop_url = f"/static/crops/{fname_h}"

    if doc_header and nguon_header == "gemini":
        try:
            g = gemini_header.doc_header_anh(header_crop_pil)
            header.update({
                "mon": g.get("mon", ""), "ma_hp": g.get("ma_hp", ""),
                "hoc_ky": g.get("hoc_ky", ""), "nam_hoc": g.get("nam_hoc", ""),
                "nhom": g.get("nhom", ""), "khoa": g.get("khoa", ""),
            })
            header["hoc_phan"] = header["mon"]
            if xac_thuc_header is not None:
                try:
                    ma_dot_khop = str(xac_thuc_header(header) or "")
                except Exception:
                    ma_dot_khop = ""
        except Exception as e:
            nguon_header, loi_header = "loi", str(e)
            print(f"[GEMINI] Đọc header lỗi: {e}")
            if co_du_lieu_ocr:
                header.update(h_ocr)
                header["hoc_phan"] = header["mon"]
                nguon_header = "vietocr"

    header_ocr_kha_dung = bool(header.get("mon") or header.get("ma_hp")
                               or header.get("hoc_ky") or header.get("nhom"))
    so_dong = sum(1 for b in boxes if int(b[5]) == CLASS_DONG)

    return {
        "header": header,
        "header_crop_path": header_crop_path,
        "header_crop_url": header_crop_url,
        "header_ocr_kha_dung": header_ocr_kha_dung,
        "nguon_header": nguon_header,
        "loi_header": loi_header,
        "boxes": boxes,
        "so_dong": so_dong,
        "ma_dot_khop": ma_dot_khop,
        "da_can_chinh": da_can_chinh,
        "image_path_xu_ly": image_path,
        "co_header": co_header,
        "y_dong_tieu_de": y_dong_tieu_de,
    }


def ocr_dong_diem(image_path, boxes, luu_crop=True):
    ocr = lay_ocr()
    pil_goc = Image.open(image_path).convert("RGB")
    base = os.path.splitext(os.path.basename(image_path))[0]
    rows = []
    tong_dong = sum(1 for b in boxes if int(b[5]) == CLASS_DONG)
    tien_do.pha(0.15, 0.60, f"Đang đọc {tong_dong} dòng điểm trên phiếu…")
    for idx, b in enumerate(boxes):
        x1, y1, x2, y2, _conf, cls_id = b
        if int(cls_id) != CLASS_DONG:
            continue
        crop = pil_goc.crop((int(x1), int(y1), int(x2), int(y2))).convert("RGB")
        try:
            text = (ocr.predict(crop) or "").strip()
        except Exception:
            text = ""

        info = tach_dong(text)
        crop_path = ""
        crop_url = ""
        if luu_crop:
            fname = f"{base}_{int(time.time()*1000)}_{idx}.jpg"
            crop_path = os.path.join(CROP_DIR, fname)
            crop.save(crop_path, "JPEG", quality=90)
            crop_url = f"/static/crops/{fname}"
        rows.append({
            "index": idx,
            "raw_text": text,
            "crop_path": crop_path,
            "crop_url": crop_url,
            "bbox": [int(x1), int(y1), int(x2), int(y2)],
            **info,
        })
        tien_do.tien(len(rows) / max(1, tong_dong))
    return rows


def nhan_dien_anh(image_path, conf=0.5, angle=0.0, luu_crop=True,
                  xac_thuc_header=None, doc_header=True, dong_tu_luoi=False):
    tien_do.pha(0.0, 0.15, "Đang tìm các dòng điểm và đọc thông tin phiếu…")
    kq = nhan_dien_header_anh(image_path, conf=conf, angle=angle,
                              luu_crop=luu_crop, xac_thuc_header=xac_thuc_header,
                              doc_header=doc_header, dong_tu_luoi=dong_tu_luoi)
    image_path = kq.get("image_path_xu_ly") or image_path
    rows = ocr_dong_diem(image_path, kq["boxes"], luu_crop=luu_crop)
    if dong_tu_luoi:
        y_td = kq.get("y_dong_tieu_de")
        if y_td is not None:
            rows = [r for r in rows if (r.get("bbox") or [0, None])[1] != y_td]
        rows = _bo_dai_trong(rows)
    return {
        "header": kq["header"],
        "header_crop_path": kq["header_crop_path"],
        "header_crop_url": kq["header_crop_url"],
        "header_ocr_kha_dung": kq["header_ocr_kha_dung"],
        "rows": rows,
        "boxes": kq["boxes"],
        "image_path_xu_ly": image_path,
        "co_header": kq.get("co_header", False),
    }


def chuan_mssv(s):
    return re.sub(r"[^A-Z0-9]", "", str(s).upper())


def _dat_diem_mot_so(diem_kt, diem_thi, diem_kt_chuan, diem_thi_chuan, sv):
    co_kt = bool(diem_kt_chuan)
    co_thi = bool(diem_thi_chuan)
    if co_kt == co_thi:
        return diem_kt, diem_thi, diem_kt_chuan, diem_thi_chuan

    so_raw = diem_kt if co_kt else diem_thi
    so_chuan = diem_kt_chuan if co_kt else diem_thi_chuan

    dat_vao_thi = False
    if sv:
        kt_goc = chuan_hoa_diem(sv.get("DiemKT", ""))
        thi_goc = chuan_hoa_diem(sv.get("DiemThi", ""))
        if kt_goc and thi_goc:
            dat_vao_thi = (so_chuan == thi_goc and so_chuan != kt_goc)
        elif thi_goc and not kt_goc:
            dat_vao_thi = True

    if dat_vao_thi:
        return "", so_raw, "", so_chuan
    return so_raw, "", so_chuan, ""


def doi_sanh(rows, danh_sach_goc):
    def _khong_dau(s):
        s = unicodedata.normalize("NFD", str(s))
        s = "".join(c for c in s if unicodedata.category(c) != "Mn")
        return s.replace("đ", "d").replace("Đ", "D")

    def chuan_ten(s):
        s = re.sub(r"[^A-Z0-9 ]", " ", _khong_dau(s).upper())
        return re.sub(r"\s+", " ", s).strip()

    def chuan_ns(s):
        nums = re.findall(r"\d+", str(s))
        if len(nums) >= 3:
            return f"{int(nums[0]):02d}/{int(nums[1]):02d}/{nums[2]}"
        return "".join(nums)

    def chuan_lop(s):
        return re.sub(r"[^A-Z0-9]", "", _khong_dau(s).upper())

    goc_map = {}
    phu_map = {}
    for sv in danh_sach_goc:
        key = chuan_mssv(sv.get("MaSV", ""))
        if key:
            goc_map[key] = sv
        k2 = (chuan_ten(sv.get("HoVaTen", "")), chuan_ns(sv.get("NgaySinh", "")),
              chuan_lop(sv.get("Lop", "")))
        if all(k2):
            phu_map.setdefault(k2, []).append(sv)

    ket_qua = []
    for r in rows:
        key = chuan_mssv(r.get("mssv", ""))
        sv = goc_map.get(key)
        cach_khop = "mssv" if sv else ""

        if not sv:
            k2 = (chuan_ten(r.get("hoten", "")), chuan_ns(r.get("ngaysinh", "")),
                  chuan_lop(r.get("lop", "")))
            if all(k2):
                ds = phu_map.get(k2, [])
                if len(ds) == 1:
                    sv = ds[0]
                    cach_khop = "ten_ns_lop"

        diem_kt, diem_thi, diem_kt_chuan, diem_thi_chuan = _dat_diem_mot_so(
            r.get("diem_kt", ""), r.get("diem_thi", ""),
            r.get("diem_kt_chuan", ""), r.get("diem_thi_chuan", ""), sv)

        if not sv:
            trang_thai = "KHÔNG TÌM THẤY SV"
            noi_dung_goc = ""
            sv_excel_id = ""
        else:
            kt_goc = chuan_hoa_diem(sv.get("DiemKT", ""))
            thi_goc = chuan_hoa_diem(sv.get("DiemThi", ""))
            khop = (kt_goc == diem_kt_chuan) and (thi_goc == diem_thi_chuan)
            trang_thai = "KHỚP" if khop else "KHÔNG KHỚP"
            noi_dung_goc = f"MSSV {sv.get('MaSV','')} | KT={sv.get('DiemKT','')} | Thi={sv.get('DiemThi','')}"
            sv_excel_id = sv.get("MaSV_Excel_ID", "")

        noi_dung_nd = (
            f"MSSV {r.get('mssv','?')} | KT={diem_kt or '?'} | "
            f"Thi={diem_thi or '?'}"
        )
        ket_qua.append({
            **r,
            "diem_kt": diem_kt,
            "diem_thi": diem_thi,
            "diem_kt_chuan": diem_kt_chuan,
            "diem_thi_chuan": diem_thi_chuan,
            "trang_thai": trang_thai,
            "cach_khop": cach_khop,
            "noi_dung_nhan_dien": noi_dung_nd,
            "noi_dung_goc": noi_dung_goc,
            "ma_sv_excel_id": sv_excel_id,
            "mssv_goc": sv.get("MaSV", "") if sv else "",
            "ten_goc": sv.get("HoVaTen", "") if sv else "",
            "ngaysinh_goc": sv.get("NgaySinh", "") if sv else "",
            "lop_goc": sv.get("Lop", "") if sv else "",
            "diem_kt_goc": sv.get("DiemKT", "") if sv else "",
            "diem_thi_goc": sv.get("DiemThi", "") if sv else "",
        })
    return ket_qua


GEMINI_DONG_TOI_DA = float("inf")
_HANG_TRANG_THAI = {"KHỚP": 2, "KHÔNG KHỚP": 1, "KHÔNG TÌM THẤY SV": 0}


def _dong_tu_gemini(g, index, bbox, crop_path="", crop_url=""):
    raw = " ".join(v for v in [
        g.get("stt", ""), g.get("mssv", ""), g.get("ho_ten", ""),
        g.get("ngay_sinh", ""), g.get("lop", ""),
        g.get("diem_kt", ""), g.get("diem_thi", ""),
    ] if v)
    return {
        "index": index,
        "raw_text": raw,
        "crop_path": crop_path,
        "crop_url": crop_url,
        "bbox": [int(v) for v in bbox],
        "stt": g.get("stt", ""),
        "mssv": (g.get("mssv", "") or "").upper(),
        "hoten": g.get("ho_ten", ""),
        "ngaysinh": g.get("ngay_sinh", ""),
        "lop": g.get("lop", ""),
        "diem_kt": g.get("diem_kt", ""),
        "diem_thi": g.get("diem_thi", ""),
        "diem_kt_chuan": chuan_hoa_diem(g.get("diem_kt", "")),
        "diem_thi_chuan": chuan_hoa_diem(g.get("diem_thi", "")),
    }


def _cac_key_da_khop(ket_qua, bo_qua_idx=None):
    keys = set()
    for i, r in enumerate(ket_qua):
        if i == bo_qua_idx:
            continue
        k = chuan_mssv(r.get("mssv_goc", ""))
        if k:
            keys.add(k)
    return keys


def _ra_soat_dong_gemini(pil_goc, ket_qua, danh_sach_goc, con_han_muc,
                         luoi=None, image_path="", luu_crop=True):
    base = os.path.splitext(os.path.basename(image_path))[0] if image_path else "dong"

    def _tot_len_va_khong_gianh(kq_moi, r_cu, i):
        if (_HANG_TRANG_THAI.get(kq_moi.get("trang_thai"), 0)
                <= _HANG_TRANG_THAI.get(r_cu.get("trang_thai"), 0)):
            return False
        key = chuan_mssv(kq_moi.get("mssv_goc", ""))
        return not (key and key != chuan_mssv(r_cu.get("mssv_goc", ""))
                    and key in _cac_key_da_khop(ket_qua, bo_qua_idx=i))

    cho_gemini = []
    for i, r in enumerate(ket_qua):
        if r.get("trang_thai") == "KHỚP":
            continue
        bbox = [int(v) for v in (r.get("bbox") or [])]
        if len(bbox) != 4:
            continue
        crop_path_ht = r.get("crop_path", "")
        crop_url_ht = r.get("crop_url", "")

        bbox2 = _bbox_cat_lai_theo_luoi(bbox, luoi)
        if bbox2:
            bbox = bbox2
            crop = pil_goc.crop(tuple(bbox))
            if luu_crop:
                try:
                    fname = f"{base}_{int(time.time()*1000)}_cl{i}.jpg"
                    p = os.path.join(CROP_DIR, fname)
                    crop.save(p, "JPEG", quality=90)
                    crop_path_ht, crop_url_ht = p, f"/static/crops/{fname}"
                except Exception:
                    pass
            try:
                text = (lay_ocr().predict(crop) or "").strip()
            except Exception:
                text = ""
            row_v = {"index": r.get("index", i), "raw_text": text,
                     "crop_path": crop_path_ht, "crop_url": crop_url_ht,
                     "bbox": list(bbox), **tach_dong(text)}
            kq_v = doi_sanh([row_v], danh_sach_goc)[0]
            if _tot_len_va_khong_gianh(kq_v, r, i):
                kq_v["nguon_dong"] = "cat_lai"
                kq_v["raw_text_vietocr"] = r.get("raw_text", "")
                if r.get("dong_bo_sung"):
                    kq_v["dong_bo_sung"] = True
                ket_qua[i] = kq_v
                r = kq_v
                if r.get("trang_thai") == "KHỚP":
                    continue
        else:
            crop = pil_goc.crop(tuple(bbox))

        if con_han_muc[0] <= 0 or not gemini_header.san_sang():
            continue
        con_han_muc[0] -= 1
        cho_gemini.append((i, crop, bbox, crop_path_ht, crop_url_ht))

    if not cho_gemini:
        return ket_qua

    print(f"[RA_SOAT] {len(cho_gemini)} dòng chưa khớp -> Gemini đọc lại "
          f"(từng dòng riêng)")
    try:
        doc_duoc = gemini_header.doc_nhieu_dong_diem_anh(
            [c[1] for c in cho_gemini])
    except Exception as e:
        print(f"[RA_SOAT] Gemini đọc lô dòng sai lỗi (giữ VietOCR): {e}")
        return ket_qua

    for (i, _crop, bbox, crop_path_ht, crop_url_ht), g in zip(cho_gemini,
                                                              doc_duoc):
        if not g:
            continue
        r = ket_qua[i]
        row2 = _dong_tu_gemini(g, r.get("index", i), bbox,
                               crop_path=crop_path_ht, crop_url=crop_url_ht)
        kq2 = doi_sanh([row2], danh_sach_goc)[0]
        if not _tot_len_va_khong_gianh(kq2, r, i):
            continue
        kq2["nguon_dong"] = "gemini"
        kq2["raw_text_vietocr"] = r.get("raw_text", "")
        if r.get("dong_bo_sung"):
            kq2["dong_bo_sung"] = True
        ket_qua[i] = kq2
    return ket_qua


def _dai_nghi_sot(image_path, dong_boxes):
    if can_chinh is None or not dong_boxes:
        return None
    img = can_chinh.doc_anh_unicode(image_path)
    if img is None:
        return None
    dai = can_chinh.tim_dai_dong(img)
    if not dai or not dai.get("bands"):
        return None

    cao = sorted(float(b[3]) - float(b[1]) for b in dong_boxes)
    h_med = cao[len(cao) // 2]
    if h_med <= 0:
        return None
    x_trai = int(min(float(b[0]) for b in dong_boxes))
    x_phai = int(max(float(b[2]) for b in dong_boxes))

    ung_vien = []
    for (y1, y2) in dai["bands"]:
        cao_dai = float(y2 - y1)
        if not (0.55 * h_med <= cao_dai <= 1.8 * h_med):
            continue
        phu = 0.0
        for b in dong_boxes:
            giao = min(float(y2), float(b[3])) - max(float(y1), float(b[1]))
            if cao_dai > 0:
                phu = max(phu, giao / cao_dai)
        if phu < 0.45:
            ung_vien.append((int(y1), int(y2)))
    if not ung_vien:
        return None
    return x_trai, x_phai, ung_vien


def _luoi_bang(image_path):
    if can_chinh is None:
        return None
    img = can_chinh.doc_anh_unicode(image_path)
    if img is None:
        return None
    dai = can_chinh.tim_dai_dong(img)
    if not dai or not dai.get("bands"):
        return None
    x, _y, w, _h = dai["box"]
    return int(x), int(x + w), dai["bands"]


def _bbox_cat_lai_theo_luoi(bbox, luoi):
    if luoi is None:
        return None
    x1b, x2b, bands = luoi
    x1, y1, x2, y2 = [float(v) for v in bbox]
    rong_bang = float(x2b - x1b)
    if rong_bang <= 0:
        return None

    yc = (y1 + y2) / 2.0
    band = next(((b1, b2) for (b1, b2) in bands if b1 <= yc <= b2), None)

    can_sua = (x2 - x1) < rong_bang * 0.92
    if band and not can_sua:
        cao_dai = float(band[1] - band[0])
        giao = min(y2, float(band[1])) - max(y1, float(band[0]))
        if cao_dai > 0 and giao < cao_dai * 0.75:
            can_sua = True
    if not can_sua:
        return None

    ny1, ny2 = (float(band[0]), float(band[1])) if band else (y1, y2)
    pad = 2
    return [int(x1b), int(max(0, ny1 - pad)), int(x2b), int(ny2 + pad)]


def _bo_sung_dong_thieu(pil_goc, image_path, boxes, ket_qua, danh_sach_goc,
                        con_han_muc, luu_crop=True):
    if can_chinh is None or not danh_sach_goc:
        return ket_qua
    thieu = {chuan_mssv(sv.get("MaSV", "")) for sv in danh_sach_goc
             if chuan_mssv(sv.get("MaSV", ""))} - _cac_key_da_khop(ket_qua)
    if not thieu:
        return ket_qua
    dong_boxes = [b for b in boxes if int(b[5]) == CLASS_DONG]
    ds = _dai_nghi_sot(image_path, dong_boxes)
    if ds is None:
        return ket_qua
    x_trai, x_phai, ung_vien = ds
    ung_vien = ung_vien[: min(len(thieu) + 2, 10)]

    ocr = lay_ocr()
    base = os.path.splitext(os.path.basename(image_path))[0]

    ung = []
    cho_gemini = []
    for (y1, y2) in ung_vien:
        bbox = [x_trai, y1, x_phai, y2]
        crop = pil_goc.crop(tuple(bbox))
        try:
            text = (ocr.predict(crop) or "").strip()
        except Exception:
            text = ""
        row = {"index": -1, "raw_text": text, "crop_path": "", "crop_url": "",
               "bbox": bbox, **tach_dong(text)}
        tot = doi_sanh([row], danh_sach_goc)[0]
        if (tot.get("trang_thai") != "KHỚP" and con_han_muc[0] > 0
                and gemini_header.san_sang()):
            con_han_muc[0] -= 1
            cho_gemini.append(len(ung))
        ung.append((y1, bbox, crop, tot))

    doc_duoc = {}
    if cho_gemini:
        try:
            ds_g = gemini_header.doc_nhieu_dong_diem_anh(
                [ung[j][2] for j in cho_gemini])
            doc_duoc = {j: g for j, g in zip(cho_gemini, ds_g) if g}
        except Exception as e:
            print(f"[RA_SOAT] Gemini đọc lô dòng bổ sung lỗi (bỏ qua): {e}")

    them = []
    for j, (y1, bbox, crop, tot) in enumerate(ung):
        g = doc_duoc.get(j)
        if g:
            try:
                kq2 = doi_sanh([_dong_tu_gemini(g, -1, bbox)],
                               danh_sach_goc)[0]
                if (_HANG_TRANG_THAI.get(kq2.get("trang_thai"), 0)
                        > _HANG_TRANG_THAI.get(tot.get("trang_thai"), 0)):
                    kq2["nguon_dong"] = "gemini"
                    tot = kq2
            except Exception as e:
                print(f"[RA_SOAT] Gemini đọc dòng bổ sung lỗi (bỏ qua): {e}")
        key = chuan_mssv(tot.get("mssv_goc", ""))
        if not key or key not in thieu:
            continue
        thieu.discard(key)
        tot["dong_bo_sung"] = True
        tot.setdefault("nguon_dong", "luoi_ke")
        if luu_crop:
            try:
                fname = f"{base}_{int(time.time()*1000)}_bs{y1}.jpg"
                crop_path = os.path.join(CROP_DIR, fname)
                crop.save(crop_path, "JPEG", quality=90)
                tot["crop_path"] = crop_path
                tot["crop_url"] = f"/static/crops/{fname}"
            except Exception:
                pass
        them.append(tot)

    if them:
        ket_qua = ket_qua + them
        ket_qua.sort(key=lambda r: (r.get("bbox") or [0, 0])[1])
    return ket_qua


def hoan_thien_ket_qua(image_path, boxes, ket_qua, danh_sach_goc, luu_crop=True):
    if not ket_qua and not danh_sach_goc:
        return ket_qua
    try:
        pil_goc = Image.open(image_path).convert("RGB")
    except Exception:
        return ket_qua
    con_han_muc = [GEMINI_DONG_TOI_DA]
    ket_qua = list(ket_qua)
    try:
        luoi = _luoi_bang(image_path)
    except Exception:
        luoi = None
    try:
        tien_do.pha(0.62, 0.88, "Đang kiểm tra kỹ lại những dòng chưa khớp…")
        ket_qua = _ra_soat_dong_gemini(pil_goc, ket_qua, danh_sach_goc,
                                       con_han_muc, luoi=luoi,
                                       image_path=image_path, luu_crop=luu_crop)
    except Exception as e:
        print(f"[RA_SOAT] Đọc lại dòng sai lỗi (giữ kết quả cũ): {e}")
    try:
        tien_do.pha(0.88, 1.0, "Đang bổ sung các dòng bị bỏ sót…")
        ket_qua = _bo_sung_dong_thieu(pil_goc, image_path, boxes, ket_qua,
                                      danh_sach_goc, con_han_muc,
                                      luu_crop=luu_crop)
    except Exception as e:
        print(f"[RA_SOAT] Vá dòng thiếu lỗi (giữ kết quả cũ): {e}")
    return ket_qua


_TU_KHOA_TIEU_DE_MANH = (
    "hovaten", "hovatensinhvien", "hotensinhvien", "ngaysinh", "kyten",
    "ghichu", "masv", "mssv", "diembophan", "diemthiketthuc", "diemhocphan")
_TU_KHOA_TIEU_DE_PHU = ("stt", "malop", "dkt", "dthi", "diemkt", "diemthi",
                        "soto", "de")


def _la_dong_tieu_de(r):
    txt = _khong_dau_giu_vi_tri(r.get("raw_text", "") or "").lower()
    goc = re.sub(r"[^a-z]", "", txt)
    if len(goc) < 3:
        return False
    if any(k in goc for k in _TU_KHOA_TIEU_DE_MANH):
        return True
    if _MSSV_RE.match(str(r.get("mssv", "") or "")):
        return False
    return sum(1 for k in _TU_KHOA_TIEU_DE_PHU if k in goc) >= 2


def _bbox_ngoai_bang(bbox, box_bang):
    if not bbox or len(bbox) != 4 or not box_bang:
        return False
    x1, y1, x2, y2 = [float(v) for v in bbox]
    bx, by, bw, bh = [float(v) for v in box_bang]
    bx2, by2 = bx + bw, by + bh
    cao = max(1.0, y2 - y1)
    giao_doc = min(y2, by2) - max(y1, by)
    ngoai_doc = giao_doc < 0.5 * cao
    cx = (x1 + x2) / 2.0
    ngoai_ngang = cx < bx or cx > bx2
    return ngoai_doc or ngoai_ngang


def loc_dong_rac(ket_qua, image_path=None):
    ket_qua = [r for r in ket_qua if not _la_dong_tieu_de(r)]

    ket_qua = [r for r in ket_qua
               if r.get("trang_thai") != "KHÔNG TÌM THẤY SV"
               or chuan_mssv(r.get("mssv", ""))]

    if image_path and can_chinh is not None:
        try:
            img = can_chinh.doc_anh_unicode(image_path)
            box_bang = can_chinh.do_khung_bang(img) if img is not None else None
        except Exception as e:
            print(f"[LOC_RAC] Bỏ qua dò khung bảng (không ảnh hưởng): {e}")
            box_bang = None
        if box_bang:
            ket_qua = [r for r in ket_qua
                       if r.get("trang_thai") != "KHÔNG TÌM THẤY SV"
                       or not _bbox_ngoai_bang(r.get("bbox"), box_bang)]

    return ket_qua


def sap_lai_rows_nhan_dien(rows, image_path=None):
    out = []
    for r in rows:
        kt, thi, ktc, thic = _dat_diem_mot_so(
            r.get("diem_kt", ""), r.get("diem_thi", ""),
            r.get("diem_kt_chuan", ""), r.get("diem_thi_chuan", ""), None)
        r = {**r, "diem_kt": kt, "diem_thi": thi,
             "diem_kt_chuan": ktc, "diem_thi_chuan": thic}
        if _la_dong_tieu_de(r):
            continue
        out.append(r)

    if image_path and can_chinh is not None:
        try:
            img = can_chinh.doc_anh_unicode(image_path)
            box_bang = can_chinh.do_khung_bang(img) if img is not None else None
        except Exception as e:
            print(f"[LOC_RAC] Bỏ qua dò khung bảng (không ảnh hưởng): {e}")
            box_bang = None
        if box_bang:
            out = [r for r in out
                   if _MSSV_RE.match(str(r.get("mssv", "") or ""))
                   or not _bbox_ngoai_bang(r.get("bbox"), box_bang)]
    return out


def _diem_day_du_dong(r):
    diem = 0
    if _MSSV_RE.match(str(r.get("mssv", "") or "")):
        diem += 3
    if r.get("diem_thi_chuan"):
        diem += 2
    if r.get("diem_kt_chuan"):
        diem += 2
    if (r.get("hoten") or "").strip():
        diem += 1
    if _NGAYSINH_RE.match(str(r.get("ngaysinh", "") or "")):
        diem += 1
    if (r.get("lop") or "").strip():
        diem += 1
    return diem


def hoan_thien_rows(image_path, boxes, rows, luu_crop=True):
    try:
        pil_goc = Image.open(image_path).convert("RGB")
    except Exception:
        return rows
    rows = list(rows)
    con_han_muc = [GEMINI_DONG_TOI_DA]
    tien_do.pha(0.62, 1.0, "Đang đọc lại những dòng còn thiếu thông tin…")
    try:
        luoi = _luoi_bang(image_path)
    except Exception:
        luoi = None
    base = os.path.splitext(os.path.basename(image_path))[0]

    try:
        cho_gemini = []
        for i, r in enumerate(rows):
            du_cu = _diem_day_du_dong(r)
            bbox = [int(v) for v in (r.get("bbox") or [])]
            if len(bbox) != 4:
                continue
            crop_path_ht = r.get("crop_path", "")
            crop_url_ht = r.get("crop_url", "")

            bbox2 = _bbox_cat_lai_theo_luoi(bbox, luoi)
            if bbox2:
                bbox = bbox2
                crop = pil_goc.crop(tuple(bbox))
                if luu_crop:
                    try:
                        fname = f"{base}_{int(time.time()*1000)}_cl{i}.jpg"
                        p = os.path.join(CROP_DIR, fname)
                        crop.save(p, "JPEG", quality=90)
                        crop_path_ht, crop_url_ht = p, f"/static/crops/{fname}"
                    except Exception:
                        pass
                try:
                    text = (lay_ocr().predict(crop) or "").strip()
                except Exception:
                    text = ""
                row_v = {"index": r.get("index", i), "raw_text": text,
                         "crop_path": crop_path_ht, "crop_url": crop_url_ht,
                         "bbox": list(bbox), **tach_dong(text)}
                if _diem_day_du_dong(row_v) > du_cu:
                    row_v["nguon_dong"] = "cat_lai"
                    row_v["raw_text_vietocr"] = r.get("raw_text", "")
                    rows[i] = row_v
                    r = row_v
                    du_cu = _diem_day_du_dong(r)
                    if du_cu >= 7:
                        continue
            else:
                crop = pil_goc.crop(tuple(bbox))

            if du_cu >= 7 or con_han_muc[0] <= 0 or not gemini_header.san_sang():
                continue
            con_han_muc[0] -= 1
            cho_gemini.append((i, crop, bbox, crop_path_ht, crop_url_ht))

        if cho_gemini:
            print(f"[RA_SOAT] {len(cho_gemini)} dòng thiếu trường -> Gemini "
                  f"đọc lại (từng dòng riêng)")
            doc_duoc = gemini_header.doc_nhieu_dong_diem_anh(
                [c[1] for c in cho_gemini])
            for (i, _crop, bbox, crop_path_ht, crop_url_ht), g in zip(
                    cho_gemini, doc_duoc):
                if not g:
                    continue
                r = rows[i]
                row2 = _dong_tu_gemini(g, r.get("index", i), bbox,
                                       crop_path=crop_path_ht,
                                       crop_url=crop_url_ht)
                if _diem_day_du_dong(row2) > _diem_day_du_dong(r):
                    row2["nguon_dong"] = "gemini"
                    row2["raw_text_vietocr"] = r.get("raw_text", "")
                    rows[i] = row2
    except Exception as e:
        print(f"[RA_SOAT] Đọc lại dòng thiếu trường lỗi (giữ rows cũ): {e}")

    try:
        dong_boxes = [b for b in boxes if int(b[5]) == CLASS_DONG]
        ds = _dai_nghi_sot(image_path, dong_boxes)
        if ds is not None:
            x_trai, x_phai, ung_vien = ds
            ung_vien = ung_vien[:10]
            ocr = lay_ocr()
            base = os.path.splitext(os.path.basename(image_path))[0]
            mssv_da_co = {chuan_mssv(r.get("mssv", "")) for r in rows
                          if chuan_mssv(r.get("mssv", ""))}
            ung = []
            cho_gemini = []
            for (y1, y2) in ung_vien:
                bbox = [x_trai, y1, x_phai, y2]
                crop = pil_goc.crop(tuple(bbox))
                try:
                    text = (ocr.predict(crop) or "").strip()
                except Exception:
                    text = ""
                row = {"index": -1, "raw_text": text, "crop_path": "",
                       "crop_url": "", "bbox": bbox, **tach_dong(text)}
                if (not _MSSV_RE.match(row.get("mssv", "") or "")
                        and len(text) >= 8 and con_han_muc[0] > 0
                        and gemini_header.san_sang()):
                    con_han_muc[0] -= 1
                    cho_gemini.append(len(ung))
                ung.append((y1, bbox, crop, row))
            doc_duoc = {}
            if cho_gemini:
                try:
                    ds_g = gemini_header.doc_nhieu_dong_diem_anh(
                        [ung[j][2] for j in cho_gemini])
                    doc_duoc = {j: g for j, g in zip(cho_gemini, ds_g) if g}
                except Exception as e:
                    print(f"[RA_SOAT] Gemini đọc lô dòng bổ sung lỗi (bỏ qua): {e}")
            for j, (y1, bbox, crop, row) in enumerate(ung):
                g = doc_duoc.get(j)
                if g:
                    row2 = _dong_tu_gemini(g, -1, bbox)
                    if _diem_day_du_dong(row2) > _diem_day_du_dong(row):
                        row2["nguon_dong"] = "gemini"
                        row = row2
                key = chuan_mssv(row.get("mssv", ""))
                if (not _MSSV_RE.match(row.get("mssv", "") or "")
                        or key in mssv_da_co):
                    continue
                mssv_da_co.add(key)
                row["dong_bo_sung"] = True
                row.setdefault("nguon_dong", "luoi_ke")
                if luu_crop:
                    try:
                        fname = f"{base}_{int(time.time()*1000)}_bs{y1}.jpg"
                        crop_path = os.path.join(CROP_DIR, fname)
                        crop.save(crop_path, "JPEG", quality=90)
                        row["crop_path"] = crop_path
                        row["crop_url"] = f"/static/crops/{fname}"
                    except Exception:
                        pass
                rows.append(row)
            rows.sort(key=lambda r: (r.get("bbox") or [0, 0])[1])
    except Exception as e:
        print(f"[RA_SOAT] Vá dòng sót (xuất Excel) lỗi (giữ rows cũ): {e}")
    return rows


def gop_diem_anh(sinh_vien_goc, ket_qua):
    diem_theo_sv = {}
    lech_theo_sv = {}
    for r in ket_qua:
        goc = r.get("mssv_goc", "")
        if not goc:
            continue
        key = chuan_mssv(goc)
        diem_theo_sv[key] = (
            r.get("diem_kt_chuan") or r.get("diem_kt", ""),
            r.get("diem_thi_chuan") or r.get("diem_thi", ""),
        )
        lech_theo_sv[key] = (r.get("trang_thai") == "KHÔNG KHỚP")

    rows = []
    for sv in sinh_vien_goc:
        key = chuan_mssv(sv.get("MaSV", ""))
        kt, thi = diem_theo_sv.get(key, ("", ""))
        rows.append({
            "stt": sv.get("STT", "") or "",
            "mssv": sv.get("MaSV", ""),
            "hoten": sv.get("HoVaTen", ""),
            "ngaysinh": sv.get("NgaySinh", ""),
            "lop": sv.get("Lop", ""),
            "diem_kt": kt,
            "diem_thi": thi,
            "lech": lech_theo_sv.get(key, False),
        })
    return rows
