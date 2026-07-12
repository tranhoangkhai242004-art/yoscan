import threading
import time
from collections import OrderedDict, deque
from contextlib import contextmanager

CHO_TOI_DA = 15 * 60
TTL_TIEN_DO = 30 * 60


class HangDoiQuaTai(Exception):
    pass


_cond = threading.Condition()
_hang = deque()
_tien_do = OrderedDict()
_job = threading.local()


def _don_dep_giu_khoa():
    han = time.time() - TTL_TIEN_DO
    cu = [k for k, v in _tien_do.items() if v.get("luc", 0) < han]
    for k in cu:
        del _tien_do[k]


def _ghi(token, **kv):
    with _cond:
        d = _tien_do.setdefault(token, {
            "trang_thai": "cho", "vi_tri": 0, "phan_tram": 0, "buoc": ""})
        d.update(kv)
        d["luc"] = time.time()
        _don_dep_giu_khoa()


@contextmanager
def xep_hang(token):
    ve = object()
    with _cond:
        _hang.append(ve)
        _ghi_giu_khoa = _tien_do.setdefault(token, {})
        _ghi_giu_khoa.update(trang_thai="cho", vi_tri=_hang.index(ve),
                             phan_tram=0, buoc="Đang chờ đến lượt…",
                             luc=time.time())
        het_han = time.time() + CHO_TOI_DA
        while _hang[0] is not ve:
            _ghi_giu_khoa.update(vi_tri=_hang.index(ve), luc=time.time())
            con = het_han - time.time()
            if con <= 0:
                _hang.remove(ve)
                _ghi_giu_khoa.update(trang_thai="loi",
                                     buoc="Chờ quá lâu, vui lòng thử lại.",
                                     luc=time.time())
                _cond.notify_all()
                raise HangDoiQuaTai()
            _cond.wait(timeout=min(con, 2.0))
        _ghi_giu_khoa.update(trang_thai="chay", vi_tri=0,
                             buoc="Bắt đầu xử lý…", luc=time.time())

    _job.token = token
    _job.goc = (0.0, 100.0)
    _job.pha = (0.0, 1.0)
    try:
        yield
        _ghi(token, trang_thai="xong", phan_tram=100, buoc="Hoàn tất!")
    except Exception:
        _ghi(token, trang_thai="loi", buoc="Có lỗi khi xử lý.")
        raise
    finally:
        _job.token = None
        with _cond:
            _hang.remove(ve)
            _cond.notify_all()


def so_dang_cho():
    with _cond:
        return len(_hang)


def tien_trinh(token):
    with _cond:
        d = _tien_do.get(token)
        return dict(d) if d else None


def _token_hien_tai():
    return getattr(_job, "token", None)


def diem(phan_tram, buoc=None):
    token = _token_hien_tai()
    if not token:
        return
    kv = {"phan_tram": round(max(0.0, min(100.0, float(phan_tram))), 1)}
    if buoc:
        kv["buoc"] = buoc
    _ghi(token, **kv)


def dat_goc(a, b, buoc=None):
    if not _token_hien_tai():
        return
    _job.goc = (float(a), float(b))
    _job.pha = (0.0, 1.0)
    diem(a, buoc)


def pha(u, v, buoc=None):
    if not _token_hien_tai():
        return
    _job.pha = (float(u), float(v))
    tien(0.0, buoc)


def tien(frac, buoc=None):
    token = _token_hien_tai()
    if not token:
        return
    a, b = getattr(_job, "goc", (0.0, 100.0))
    u, v = getattr(_job, "pha", (0.0, 1.0))
    frac = max(0.0, min(1.0, float(frac)))
    pct = a + (u + frac * (v - u)) * (b - a)
    kv = {"phan_tram": round(max(0.0, min(100.0, pct)), 1)}
    if buoc:
        kv["buoc"] = buoc
    _ghi(token, **kv)
