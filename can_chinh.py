import os

import cv2
import numpy as np


class AlignError(Exception):
    pass


def doc_anh_unicode(path, flags=cv2.IMREAD_COLOR):
    try:
        data = np.fromfile(path, dtype=np.uint8)
    except (OSError, IOError):
        return None
    if data.size == 0:
        return None
    return cv2.imdecode(data, flags)


def ma_hoa_anh_bytes(img, ext=".jpg", quality=95):
    ext = ext.lower()
    if ext in (".jpg", ".jpeg"):
        params = [int(cv2.IMWRITE_JPEG_QUALITY), int(quality)]
    elif ext == ".png":
        params = [int(cv2.IMWRITE_PNG_COMPRESSION), 3]
    else:
        params = []
    ok, buf = cv2.imencode(ext, img, params)
    if not ok:
        raise AlignError("Không mã hóa được ảnh kết quả.")
    return buf.tobytes()


def ghi_anh_unicode(path, img, quality=95):
    ext = "." + path.rsplit(".", 1)[-1].lower() if "." in path else ".jpg"
    data = ma_hoa_anh_bytes(img, ext=ext, quality=quality)
    with open(path, "wb") as f:
        f.write(data)


def _ve_xam(img):
    if img.ndim == 3:
        return cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    return img


def nhi_phan_dao(image):
    gray = _ve_xam(image)
    return cv2.adaptiveThreshold(
        gray, 255,
        cv2.ADAPTIVE_THRESH_MEAN_C,
        cv2.THRESH_BINARY_INV,
        31, 15,
    )


def lay_mat_na_duong_ke(image):
    h_img, w_img = image.shape[:2]
    th = nhi_phan_dao(image)

    horizontal_kernel = cv2.getStructuringElement(
        cv2.MORPH_RECT, (max(25, w_img // 55), 1))
    vertical_kernel = cv2.getStructuringElement(
        cv2.MORPH_RECT, (1, max(25, h_img // 75)))

    horizontal = cv2.morphologyEx(th, cv2.MORPH_OPEN, horizontal_kernel, iterations=1)
    vertical = cv2.morphologyEx(th, cv2.MORPH_OPEN, vertical_kernel, iterations=1)
    return horizontal, vertical


def do_khung_bang(image):
    h_img, w_img = image.shape[:2]
    horizontal, vertical = lay_mat_na_duong_ke(image)

    close_h = cv2.getStructuringElement(cv2.MORPH_RECT, (max(15, w_img // 30), 1))
    close_v = cv2.getStructuringElement(cv2.MORPH_RECT, (1, max(15, h_img // 30)))
    horizontal = cv2.morphologyEx(horizontal, cv2.MORPH_CLOSE, close_h)
    vertical = cv2.morphologyEx(vertical, cv2.MORPH_CLOSE, close_v)

    max_thick = max(20, h_img // 50)
    _, _, stats, _ = cv2.connectedComponentsWithStats(horizontal, connectivity=8)
    h_lines = [s for s in stats[1:]
               if s[2] >= w_img * 0.45
               and s[3] <= max_thick
               and s[1] > 2 and s[1] + s[3] < h_img - 2]
    if len(h_lines) < 3:
        return None

    tol = w_img * 0.03
    clusters = []
    for s in sorted(h_lines, key=lambda s: s[1]):
        x1, x2 = float(s[0]), float(s[0] + s[2])
        for c in clusters:
            if (abs(c["sx1"] / c["n"] - x1) <= tol
                    and abs(c["sx2"] / c["n"] - x2) <= tol):
                c["sx1"] += x1
                c["sx2"] += x2
                c["n"] += 1
                c["lines"].append(s)
                break
        else:
            clusters.append({"sx1": x1, "sx2": x2, "n": 1, "lines": [s]})

    grid = max(clusters, key=lambda c: c["n"])["lines"]
    if len(grid) < 3:
        return None

    med_x1 = float(np.median([s[0] for s in grid]))
    med_x2 = float(np.median([s[0] + s[2] for s in grid]))
    tol2 = w_img * 0.02
    grid = [s for s in grid
            if abs(s[0] - med_x1) <= tol2
            and abs(s[0] + s[2] - med_x2) <= tol2]
    if len(grid) < 3:
        return None

    grid.sort(key=lambda s: s[1])
    if len(grid) >= 4:
        ys = [s[1] for s in grid]
        med_gap = float(np.median([ys[i + 1] - ys[i] for i in range(len(ys) - 1)]))
        if med_gap > 0:
            while len(grid) > 3 and grid[1][1] - grid[0][1] > 3 * med_gap:
                grid.pop(0)
            while len(grid) > 3 and grid[-1][1] - grid[-2][1] > 3 * med_gap:
                grid.pop()

    top = min(s[1] for s in grid)
    bottom = max(s[1] + s[3] for s in grid)
    left = min(s[0] for s in grid)
    right = max(s[0] + s[2] for s in grid)

    band_h = bottom - top
    max_thick_v = max(20, w_img // 50)
    xtol = w_img * 0.02
    _, _, stats2, _ = cv2.connectedComponentsWithStats(vertical, connectivity=8)
    v_lines = [s for s in stats2[1:]
               if s[3] >= band_h * 0.5
               and s[2] <= max_thick_v
               and s[0] >= left - xtol and s[0] + s[2] <= right + xtol
               and s[1] < bottom and s[1] + s[3] > top]
    if v_lines:
        left = min(left, min(s[0] for s in v_lines))
        right = max(right, max(s[0] + s[2] for s in v_lines))
        top = min(top, min(s[1] for s in v_lines))
        bottom = max(bottom, max(s[1] + s[3] for s in v_lines))

    pad = 3
    x1 = max(0, int(left) - pad)
    y1 = max(0, int(top) - pad)
    x2 = min(w_img, int(right) + pad)
    y2 = min(h_img, int(bottom) + pad)
    return x1, y1, x2 - x1, y2 - y1


def tim_4_goc_bang(image, box):
    h_img, w_img = image.shape[:2]
    x, y, w, h = box
    mx = int(w * 0.04) + 10
    my = int(h * 0.04) + 10
    x1, y1 = max(0, x - mx), max(0, y - my)
    x2, y2 = min(w_img, x + w + mx), min(h_img, y + h + my)
    roi = image[y1:y2, x1:x2]
    rh, rw = roi.shape[:2]

    horizontal, vertical = lay_mat_na_duong_ke(roi)
    close_h = cv2.getStructuringElement(cv2.MORPH_RECT, (max(15, rw // 20), 1))
    close_v = cv2.getStructuringElement(cv2.MORPH_RECT, (1, max(15, rh // 20)))
    horizontal = cv2.morphologyEx(horizontal, cv2.MORPH_CLOSE, close_h)
    vertical = cv2.morphologyEx(vertical, cv2.MORPH_CLOSE, close_v)

    nh, hlab, hstats, _ = cv2.connectedComponentsWithStats(horizontal, connectivity=8)
    idx_h = [i for i in range(1, nh) if hstats[i][2] >= w * 0.6]
    nv, vlab, vstats, _ = cv2.connectedComponentsWithStats(vertical, connectivity=8)
    idx_v = [i for i in range(1, nv) if vstats[i][3] >= h * 0.6]
    if len(idx_h) < 2 or len(idx_v) < 2:
        return None

    top_i = min(idx_h, key=lambda i: hstats[i][1])
    bot_i = max(idx_h, key=lambda i: hstats[i][1] + hstats[i][3])
    left_i = min(idx_v, key=lambda i: vstats[i][0])
    right_i = max(idx_v, key=lambda i: vstats[i][0] + vstats[i][2])

    def fit(labels, i):
        ys, xs = np.nonzero(labels == i)
        pts = np.column_stack([xs, ys]).astype(np.float32)
        vx, vy, px, py = cv2.fitLine(pts, cv2.DIST_L2, 0, 0.01, 0.01).ravel()
        return float(vx), float(vy), float(px), float(py)

    lt, lb = fit(hlab, top_i), fit(hlab, bot_i)
    ll, lr = fit(vlab, left_i), fit(vlab, right_i)

    def inter(a, b):
        (vx1, vy1, px1, py1), (vx2, vy2, px2, py2) = a, b
        A = np.array([[vx1, -vx2], [vy1, -vy2]], np.float64)
        if abs(np.linalg.det(A)) < 1e-9:
            return None
        t = np.linalg.solve(A, np.array([px2 - px1, py2 - py1], np.float64))[0]
        return (px1 + t * vx1, py1 + t * vy1)

    tl, tr = inter(lt, ll), inter(lt, lr)
    br, bl = inter(lb, lr), inter(lb, ll)
    if None in (tl, tr, br, bl):
        return None
    return np.float32([
        [tl[0] + x1, tl[1] + y1], [tr[0] + x1, tr[1] + y1],
        [br[0] + x1, br[1] + y1], [bl[0] + x1, bl[1] + y1],
    ])


MAU_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                       "static", "mau_phieu")
_ANH_EXT = {".jpg", ".jpeg", ".png", ".bmp", ".webp", ".tif", ".tiff"}
_sift = None
_mau_cache = None


def _lay_sift():
    global _sift
    if _sift is None:
        _sift = cv2.SIFT_create()
    return _sift


def _nap_anh_mau():
    global _mau_cache
    if _mau_cache is None:
        _mau_cache = []
        sift = _lay_sift()
        try:
            ten_files = sorted(os.listdir(MAU_DIR))
        except OSError:
            ten_files = []
        for f in ten_files:
            if os.path.splitext(f)[1].lower() not in _ANH_EXT:
                continue
            img = doc_anh_unicode(os.path.join(MAU_DIR, f))
            if img is None:
                continue
            kp, des = sift.detectAndCompute(_ve_xam(img), None)
            if des is not None and len(kp) >= 10:
                _mau_cache.append((f, img, kp, des))
    return _mau_cache


def _homography_hop_le(H, tw, th, mw, mh):
    goc = np.float32([[0, 0], [tw, 0], [tw, th], [0, th]]).reshape(-1, 1, 2)
    try:
        m = cv2.perspectiveTransform(goc, H).reshape(-1, 2)
    except cv2.error:
        return False
    if not np.all(np.isfinite(m)):
        return False
    x, y = m[:, 0], m[:, 1]
    area = 0.5 * abs(np.dot(x, np.roll(y, 1)) - np.dot(y, np.roll(x, 1)))
    if area < 0.30 * mw * mh:
        return False
    canh = [float(np.linalg.norm(m[i] - m[(i + 1) % 4])) for i in range(4)]
    if min(canh) < 0.15 * min(mw, mh):
        return False
    dau = []
    for i in range(4):
        a, b, c = m[i], m[(i + 1) % 4], m[(i + 2) % 4]
        dau.append((b[0]-a[0])*(c[1]-b[1]) - (b[1]-a[1])*(c[0]-b[0]) > 0)
    return all(dau) or not any(dau)


def _khop_1_mau(target, kp_i, des_i, mau, kp_t, des_t,
                ratio=0.7, min_matches=50, ransac=5.0, min_spread=0.35):
    if des_i is None or des_t is None or len(kp_i) < 10 or len(kp_t) < 10:
        return None
    flann = cv2.FlannBasedMatcher(dict(algorithm=1, trees=5), dict(checks=50))
    try:
        knn = flann.knnMatch(des_i, des_t, k=2)
    except cv2.error:
        return None
    good = [p[0] for p in knn
            if len(p) == 2 and p[0].distance < ratio * p[1].distance]
    if len(good) < min_matches:
        return None
    src = np.float32([kp_i[m.queryIdx].pt for m in good]).reshape(-1, 1, 2)
    dst = np.float32([kp_t[m.trainIdx].pt for m in good]).reshape(-1, 1, 2)
    H, mask = cv2.findHomography(src, dst, cv2.RANSAC, ransac)
    if H is None:
        return None
    mask = mask.ravel().astype(bool)
    inliers = int(mask.sum())
    if inliers < max(8, min_matches // 2):
        return None
    h_t, w_t = mau.shape[:2]
    h_i, w_i = target.shape[:2]
    pts = dst[mask]
    sx = float(pts[:, 0, 0].max() - pts[:, 0, 0].min()) / max(1, w_t)
    sy = float(pts[:, 0, 1].max() - pts[:, 0, 1].min()) / max(1, h_t)
    if sx < min_spread or sy < min_spread:
        return None
    if not _homography_hop_le(H, w_i, h_i, w_t, h_t):
        return None
    return cv2.warpPerspective(target, H, (w_t, h_t)), inliers


def can_chinh_theo_sift(template, target, ratio=0.7, min_matches=50, ransac_thresh=5.0,
               min_spread=0.0):
    sift = cv2.SIFT_create()
    kp_i, des_i = sift.detectAndCompute(_ve_xam(target), None)
    kp_t, des_t = sift.detectAndCompute(_ve_xam(template), None)
    if des_i is None or des_t is None or len(kp_i) < 10 or len(kp_t) < 10:
        raise AlignError("Không đủ đặc trưng SIFT (ảnh quá mờ/thiếu sáng?).")

    flann = cv2.FlannBasedMatcher(dict(algorithm=1, trees=5),
                                  dict(checks=50))
    try:
        knn = flann.knnMatch(des_i, des_t, k=2)
    except cv2.error:
        raise AlignError("So khớp đặc trưng thất bại (FLANN).")

    good = [p[0] for p in knn
            if len(p) == 2 and p[0].distance < ratio * p[1].distance]
    if len(good) < min_matches:
        raise AlignError(
            f"Chỉ {len(good)} điểm khớp tốt (cần >= {min_matches}).")

    src = np.float32([kp_i[m.queryIdx].pt for m in good]).reshape(-1, 1, 2)
    dst = np.float32([kp_t[m.trainIdx].pt for m in good]).reshape(-1, 1, 2)
    H, mask = cv2.findHomography(src, dst, cv2.RANSAC, ransac_thresh)
    if H is None:
        raise AlignError("Không tính được homography (điểm khớp không đủ tin cậy).")
    mask = mask.ravel().astype(bool)
    inliers = int(mask.sum())
    if inliers < 4:
        raise AlignError(f"Số điểm khớp đáng tin (inliers={inliers}) quá thấp.")

    h_t, w_t = template.shape[:2]
    if min_spread > 0:
        pts = dst[mask]
        trai_x = float(pts[:, 0, 0].max() - pts[:, 0, 0].min()) / max(1, w_t)
        trai_y = float(pts[:, 0, 1].max() - pts[:, 0, 1].min()) / max(1, h_t)
        if trai_x < min_spread or trai_y < min_spread:
            raise AlignError(
                f"Điểm khớp dồn cục bộ (trải {trai_x:.2f}x{trai_y:.2f} "
                f"< {min_spread}) - không phải cùng loại phiếu.")

    return cv2.warpPerspective(target, H, (w_t, h_t)), inliers


def _sift_nan_theo_mau(image):
    mau_list = _nap_anh_mau()
    if not mau_list:
        return None
    kp_i, des_i = _lay_sift().detectAndCompute(_ve_xam(image), None)
    if des_i is None or len(kp_i) < 10:
        return None
    best = None
    for ten, mau, kp_t, des_t in mau_list:
        r = _khop_1_mau(image, kp_i, des_i, mau, kp_t, des_t)
        if r is not None and (best is None or r[1] > best[1]):
            best = (r[0], r[1], ten)
    if best is not None:
        try:
            print(f"[CAN_CHINH] SIFT khớp ảnh mẫu '{best[2]}' ({best[1]} inliers).")
        except Exception:
            pass
        return best[0]
    return None


def nan_thang_trang(image, nguong_lech_px=3.0):
    anh_sift = _sift_nan_theo_mau(image)
    if anh_sift is not None:
        return anh_sift, True, do_khung_bang(anh_sift)

    box = do_khung_bang(image)
    corners = tim_4_goc_bang(image, box) if box is not None else None
    if box is not None and corners is not None:
        x, y, w, h = box
        dst = np.float32([[x, y], [x + w, y], [x + w, y + h], [x, y + h]])
        if float(np.max(np.abs(corners - dst))) < nguong_lech_px:
            return image, False, box
        M = cv2.getPerspectiveTransform(corners, dst)
        h_img, w_img = image.shape[:2]
        out = cv2.warpPerspective(image, M, (w_img, h_img),
                                  flags=cv2.INTER_LINEAR,
                                  borderMode=cv2.BORDER_REPLICATE)
        return out, True, box

    return image, False, box


def tim_dai_dong(image, box=None):
    if box is None:
        box = do_khung_bang(image)
    if box is None:
        return None
    x, y, w, h = box
    roi = image[y:y + h, x:x + w]

    horizontal, _ = lay_mat_na_duong_ke(roi)
    close_h = cv2.getStructuringElement(cv2.MORPH_RECT, (max(15, w // 20), 1))
    horizontal = cv2.morphologyEx(horizontal, cv2.MORPH_CLOSE, close_h)
    n, _, st, _ = cv2.connectedComponentsWithStats(horizontal, connectivity=8)
    ys = sorted(int(st[i][1] + st[i][3] // 2)
                for i in range(1, n) if st[i][2] >= w * 0.6)
    lines = []
    for yy in ys:
        if not lines or yy - lines[-1] > 10:
            lines.append(yy)
    if len(lines) < 3:
        return None

    bands = [(y + lines[i], y + lines[i + 1]) for i in range(len(lines) - 1)]
    return {"box": box, "bands": bands}
