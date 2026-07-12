import os
from PIL import Image, ImageDraw, ImageFont

OUT = r"E:\GGDRIVE\yoscan\static\img\landing"
os.makedirs(OUT, exist_ok=True)

ACC   = (43, 92, 255);   ACCD = (28, 71, 224);  ACCS = (238, 243, 255); ACCB = (183, 201, 255)
INK   = (16, 26, 44);    MUT  = (90, 102, 126); BOR  = (228, 233, 242); BG   = (244, 247, 252)
PAPER = (255, 255, 255); NAVY = (11, 28, 48)
RED   = (214, 48, 66);   REDBG = (252, 233, 236)
GRN   = (19, 141, 72);   GRNBG = (228, 246, 236)
ORG   = (255, 149, 20);  PUR   = (150, 90, 255)
PEN   = (31, 48, 110)

def F(sz, w="r"):
    m = {"r": "segoeui.ttf", "b": "segoeuib.ttf", "s": "seguisb.ttf",
         "sc": "segoesc.ttf", "i": "segoeuii.ttf"}
    return ImageFont.truetype("C:/Windows/Fonts/" + m[w], sz)

def new(w, h, bg=BG):
    img = Image.new("RGB", (w, h), bg)
    return img, ImageDraw.Draw(img)

def chip(d, x, y, s, f, fg, bg, padx=14, pady=7, outline=None):
    tw = int(d.textlength(s, font=f)); h = f.size + 2 * pady
    d.rounded_rectangle([x, y, x + tw + 2 * padx, y + h], radius=h // 2,
                        fill=bg, outline=outline, width=1)
    d.text((x + padx, y + pady - 1), s, font=f, fill=fg)
    return tw + 2 * padx

def check(d, x, y, s, c, w=4):
    d.line([x, y + s * .55, x + s * .35, y + s], fill=c, width=w)
    d.line([x + s * .35, y + s, x + s, y + s * .1], fill=c, width=w)

def dot3(d, x, y):
    for i, c in enumerate([(255, 95, 86), (255, 189, 46), (39, 201, 63)]):
        d.ellipse([x + i * 26, y, x + i * 26 + 13, y + 13], fill=c)

def ybox(d, x1, y1, x2, y2, c, label=None, lw=3):
    d.rectangle([x1, y1, x2, y2], outline=c, width=lw)
    if label:
        f = F(13, "b"); tw = int(d.textlength(label, font=f))
        d.rectangle([x1, y1 - 22, x1 + tw + 14, y1], fill=c)
        d.text((x1 + 7, y1 - 20), label, font=f, fill=(255, 255, 255))

img, d = new(800, 550)
d.rounded_rectangle([28, 24, 772, 526], radius=18, fill=PAPER, outline=BOR, width=2)
d.rectangle([30, 26, 770, 74], fill=(249, 251, 254))
d.line([28, 75, 772, 75], fill=BOR, width=2)
dot3(d, 52, 42)
d.text((150, 36), "Đối sánh bảng điểm - tải ảnh phiếu", font=F(19, "s"), fill=MUT)

x1, y1, x2, y2 = 64, 100, 736, 350
d.rounded_rectangle([x1, y1, x2, y2], radius=16, fill=(248, 250, 255))
def dash_h(y, xa, xb):
    x = xa
    while x < xb: d.line([x, y, min(x + 12, xb), y], fill=ACCB, width=3); x += 22
def dash_v(x, ya, yb):
    y = ya
    while y < yb: d.line([x, y, x, min(y + 12, yb)], fill=ACCB, width=3); y += 22
dash_h(y1, x1 + 12, x2 - 12); dash_h(y2, x1 + 12, x2 - 12)
dash_v(x1, y1 + 12, y2 - 12); dash_v(x2, y1 + 12, y2 - 12)

cx = (x1 + x2) // 2
d.ellipse([cx - 34, 128, cx + 34, 196], fill=ACCS)
d.line([cx, 186, cx, 152], fill=ACC, width=6)
d.polygon([(cx - 13, 162), (cx + 13, 162), (cx, 142)], fill=ACC)
d.text((cx, 216), "Kéo thả ảnh phiếu điểm vào đây", font=F(27, "b"), fill=INK, anchor="ma")
d.text((cx, 256), "hoặc bấm để chọn tệp từ máy tính", font=F(18), fill=MUT, anchor="ma")
labels = ["JPG / PNG", "Nhiều ảnh một lần", "Tự xếp hàng đợi"]
f = F(14, "s"); widths = [int(d.textlength(s, font=f)) + 28 for s in labels]
x = cx - (sum(widths) + 32) // 2
for s, wd in zip(labels, widths):
    chip(d, x, 296, s, f, ACCD, ACCS, outline=ACCB); x += wd + 16

def filerow(y, name, pct, done):
    d.rounded_rectangle([64, y, 736, y + 62], radius=12, fill=PAPER, outline=BOR, width=2)
    d.rounded_rectangle([78, y + 11, 118, y + 51], radius=8, fill=ACCS)
    d.text((98, y + 31), "IMG", font=F(12, "b"), fill=ACCD, anchor="mm")
    d.text((134, y + 10), name, font=F(16, "s"), fill=INK)
    d.rounded_rectangle([134, y + 42, 620, y + 48], radius=3, fill=(234, 238, 246))
    d.rounded_rectangle([134, y + 42, 134 + int(486 * pct), y + 48], radius=3,
                        fill=GRN if done else ACC)
    if done:
        check(d, 688, y + 22, 14, GRN); d.text((710, y + 31), "Xong", font=F(14, "b"), fill=GRN, anchor="lm")
    else:
        d.text((722, y + 31), f"{int(pct * 100)}%", font=F(14, "b"), fill=ACCD, anchor="rm")
filerow(374, "phieu_diem_CT101_trang1.jpg", 1.0, True)
filerow(448, "phieu_diem_CT101_trang2.jpg", 0.62, False)
img.save(os.path.join(OUT, "quytrinh-1.png"))

img, d = new(800, 550, (13, 22, 42))
d.rounded_rectangle([70, 30, 730, 520], radius=8, fill=PAPER)
d.text((400, 44), "PHIẾU GHI ĐIỂM HỌC PHẦN", font=F(20, "b"), fill=(40, 50, 70), anchor="ma")
d.text((262, 108), "Học phần: Nhập môn lập trình - CT101", font=F(14), fill=(80, 90, 110), anchor="mm")
d.text((562, 108), "Học kỳ 2 · 2025-2026 · Nhóm 01", font=F(14), fill=(80, 90, 110), anchor="mm")

tx1, ty1, tx2 = 100, 158, 700
cols = [100, 155, 290, 500, 600, 700]
heads = ["STT", "MSSV", "Họ và tên", "Điểm KT", "Điểm thi"]
rowh = 44; nrows = 7
d.rectangle([tx1, ty1, tx2, ty1 + rowh * (nrows + 1)], outline=(160, 170, 190), width=2)
for i in range(1, nrows + 1):
    d.line([tx1, ty1 + rowh * i, tx2, ty1 + rowh * i], fill=(190, 198, 214), width=1)
for cxx in cols[1:-1]:
    d.line([cxx, ty1, cxx, ty1 + rowh * (nrows + 1)], fill=(190, 198, 214), width=1)
for j, hname in enumerate(heads):
    d.text(((cols[j] + cols[j + 1]) // 2, ty1 + rowh // 2), hname, font=F(14, "b"),
           fill=(60, 70, 92), anchor="mm")
DATA = [("1", "2151063509", "Nguyễn Văn An", "8,5", "7,5"),
        ("2", "2151063512", "Trần Thị Bình", "7,0", "8,0"),
        ("3", "2151063517", "Lê Minh Cường", "9,0", "8,5"),
        ("4", "2151063521", "Phạm Thu Dung", "6,5", "7,0"),
        ("5", "2151063528", "Hoàng Văn Em", "8,0", "9,0"),
        ("6", "2151063534", "Vũ Thị Phương", "7,5", "6,5"),
        ("7", "2151063540", "Đỗ Quang Huy", "9,5", "8,0")]
fsc = F(19, "sc"); fnm = F(15)
for r, (stt, ms, nm, kt, th) in enumerate(DATA):
    yy = ty1 + rowh * (r + 1) + rowh // 2
    d.text(((cols[0] + cols[1]) // 2, yy), stt, font=fnm, fill=(70, 80, 100), anchor="mm")
    d.text(((cols[1] + cols[2]) // 2, yy), ms, font=fsc, fill=PEN, anchor="mm")
    d.text(((cols[2] + cols[3]) // 2, yy), nm, font=fnm, fill=(55, 65, 88), anchor="mm")
    d.text(((cols[3] + cols[4]) // 2, yy), kt, font=fsc, fill=PEN, anchor="mm")
    d.text(((cols[4] + cols[5]) // 2, yy), th, font=fsc, fill=PEN, anchor="mm")
TEAL = (16, 170, 110)
ybox(d, 110, 94, 414, 124, TEAL, "hoc_phan 0.99", lw=2)
ybox(d, 436, 94, 688, 124, ORG, "hoc_ky 0.98", lw=2)
for r in range(len(DATA)):
    ya = ty1 + rowh * (r + 1)
    lab = "dong_diem 0.97" if r == 0 else None
    ybox(d, tx1 + 4, ya + 3, tx2 - 4, ya + rowh - 3, ACC, lab, lw=2)
img.save(os.path.join(OUT, "quytrinh-2.png"))

img, d = new(800, 550)
d.text((62, 30), "VÙNG CẮT TỪ ẢNH", font=F(14, "b"), fill=MUT)
d.text((478, 30), "VIETOCR ĐỌC ĐƯỢC", font=F(14, "b"), fill=MUT)
ROWS = [("2151063509", "sc", "MSSV", "2151063509", "99,4%"),
        ("Nguyễn Văn An", "r", "Họ và tên", "Nguyễn Văn An", "98,7%"),
        ("8,5", "sc", "Điểm KT", "8,5", "99,1%"),
        ("7,5", "sc", "Điểm thi", "7,5", "98,9%")]
y = 66
for raw, fw, lab, val, conf in ROWS:
    d.rounded_rectangle([62, y, 398, y + 84], radius=12, fill=(247, 249, 253),
                        outline=(213, 221, 236), width=2)
    fnt = F(30, "sc") if fw == "sc" else F(24)
    d.text((230, y + 42), raw, font=fnt, fill=PEN if fw == "sc" else (55, 65, 88), anchor="mm")
    d.line([416, y + 42, 452, y + 42], fill=ACC, width=4)
    d.polygon([(452, y + 32), (452, y + 52), (468, y + 42)], fill=ACC)
    d.rounded_rectangle([478, y, 738, y + 84], radius=12, fill=PAPER, outline=BOR, width=2)
    d.text((496, y + 12), lab, font=F(12, "b"), fill=MUT)
    d.text((496, y + 32), val, font=F(20, "s"), fill=INK)
    d.rounded_rectangle([496, y + 66, 660, y + 71], radius=2, fill=(234, 238, 246))
    d.rounded_rectangle([496, y + 66, 496 + int(164 * .99), y + 71], radius=2, fill=ACC)
    d.text((722, y + 66), conf, font=F(12, "b"), fill=ACCD, anchor="rm")
    y += 100
d.text((400, 486), "Ghép các trường theo MSSV để tạo thành một dòng điểm hoàn chỉnh",
       font=F(15, "i"), fill=MUT, anchor="ma")
img.save(os.path.join(OUT, "quytrinh-3.png"))

img, d = new(800, 550)
d.rounded_rectangle([32, 26, 768, 524], radius=16, fill=PAPER, outline=BOR, width=2)
d.text((58, 46), "Kết quả đối sánh", font=F(23, "b"), fill=INK)
chip(d, 560, 46, "CT101 · HK2 2025-2026", F(13, "s"), ACCD, ACCS, outline=ACCB)
x = 58
x += chip(d, x, 96, "Tổng 7 dòng", F(14, "s"), MUT, BG, outline=BOR) + 12
x += chip(d, x, 96, "Khớp 5", F(14, "s"), GRN, GRNBG) + 12
chip(d, x, 96, "Lệch 2", F(14, "s"), RED, REDBG)
ty = 148; rh = 46
cols = [58, 178, 356, 470, 584, 742]
heads = ["MSSV", "Họ tên", "Điểm ảnh", "Điểm gốc", "Kết quả"]
d.rectangle([58, ty, 742, ty + 34], fill=BG)
for j, hname in enumerate(heads):
    d.text((cols[j] + 12, ty + 8), hname, font=F(13, "b"), fill=MUT)
DATA = [("2151063509", "Nguyễn Văn An", "8,5", "8,5", True),
        ("2151063512", "Trần Thị Bình", "7,0", "7,5", False),
        ("2151063517", "Lê Minh Cường", "9,0", "9,0", True),
        ("2151063521", "Phạm Thu Dung", "6,5", "6,5", True),
        ("2151063528", "Hoàng Văn Em", "8,0", "8,0", True),
        ("2151063534", "Vũ Thị Phương", "7,5", "5,5", False),
        ("2151063540", "Đỗ Quang Huy", "9,5", "9,5", True)]
yy = ty + 34
for ms, nm, da, dg, ok in DATA:
    if not ok:
        d.rectangle([58, yy, 742, yy + rh], fill=REDBG)
        d.rectangle([58, yy, 62, yy + rh], fill=RED)
    d.line([58, yy + rh, 742, yy + rh], fill=BOR, width=1)
    fg = INK if ok else (150, 30, 45)
    d.text((cols[0] + 12, yy + 13), ms, font=F(15), fill=fg)
    d.text((cols[1] + 12, yy + 13), nm, font=F(15), fill=fg)
    d.text((cols[2] + 12, yy + 13), da, font=F(15, "s"), fill=fg)
    d.text((cols[3] + 12, yy + 13), dg, font=F(15, "s"), fill=fg)
    if ok:
        chip(d, cols[4] + 12, yy + 8, "KHỚP", F(11, "b"), GRN, GRNBG, padx=10, pady=5)
    else:
        chip(d, cols[4] + 12, yy + 8, "KHÔNG KHỚP", F(11, "b"), (255, 255, 255), RED, padx=10, pady=5)
    yy += rh
img.save(os.path.join(OUT, "quytrinh-4.png"))

img, d = new(1120, 630, (13, 22, 42))
d.rounded_rectangle([56, 42, 696, 592], radius=10, fill=PAPER)
d.text((376, 54), "PHIẾU GHI ĐIỂM HỌC PHẦN", font=F(17, "b"), fill=(40, 50, 70), anchor="ma")
d.text((376, 116), "Học phần: Cơ sở dữ liệu - CT205 · Học kỳ 2 · 2025-2026", font=F(13),
       fill=(80, 90, 110), anchor="mm")
tx1, ty1, tx2 = 86, 156, 666
cols = [86, 132, 248, 430, 548, 666]
rowh = 42; nrows = 9
d.rectangle([tx1, ty1, tx2, ty1 + rowh * (nrows + 1)], outline=(160, 170, 190), width=2)
for i in range(1, nrows + 1):
    d.line([tx1, ty1 + rowh * i, tx2, ty1 + rowh * i], fill=(192, 200, 216), width=1)
for cxx in cols[1:-1]:
    d.line([cxx, ty1, cxx, ty1 + rowh * (nrows + 1)], fill=(192, 200, 216), width=1)
for j, hname in enumerate(["STT", "MSSV", "Họ và tên", "Điểm KT", "Điểm thi"]):
    d.text(((cols[j] + cols[j + 1]) // 2, ty1 + rowh // 2), hname, font=F(12, "b"),
           fill=(60, 70, 92), anchor="mm")
NAMES = ["Nguyễn Văn An", "Trần Thị Bình", "Lê Minh Cường", "Phạm Thu Dung", "Hoàng Văn Em",
         "Vũ Thị Phương", "Đỗ Quang Huy", "Bùi Thị Kim Chi", "Ngô Đức Long"]
fsc = F(16, "sc"); fnm = F(13)
import random
random.seed(7)
for r in range(nrows):
    yy = ty1 + rowh * (r + 1) + rowh // 2
    d.text(((cols[0] + cols[1]) // 2, yy), str(r + 1), font=fnm, fill=(70, 80, 100), anchor="mm")
    d.text(((cols[1] + cols[2]) // 2, yy), f"21510635{random.randint(10, 99)}", font=fsc, fill=PEN, anchor="mm")
    d.text(((cols[2] + cols[3]) // 2, yy), NAMES[r], font=fnm, fill=(55, 65, 88), anchor="mm")
    d.text(((cols[3] + cols[4]) // 2, yy), f"{random.randint(5, 9)},{random.choice('05')}", font=fsc, fill=PEN, anchor="mm")
    d.text(((cols[4] + cols[5]) // 2, yy), f"{random.randint(5, 9)},{random.choice('05')}", font=fsc, fill=PEN, anchor="mm")
ybox(d, 128, 102, 624, 130, (16, 170, 110), "hoc_phan 0.99", lw=2)
for r in range(nrows):
    ya = ty1 + rowh * (r + 1)
    lab = "dong_diem 0.97" if r == 0 else None
    ybox(d, tx1 + 3, ya + 2, tx2 - 3, ya + rowh - 2, ACC, lab, lw=2)

px1, py1, px2, py2 = 726, 42, 1064, 592
d.rounded_rectangle([px1, py1, px2, py2], radius=14, fill=(20, 32, 60),
                    outline=(58, 78, 128), width=2)
d.text((px1 + 24, py1 + 22), "PHÁT HIỆN - YOLOv11", font=F(14, "b"), fill=(160, 180, 230))
DET = [("dong_diem", "9 vùng", 0.97, (90, 130, 255)),
       ("hoc_phan", "1 vùng", 0.99, (16, 170, 110)),
       ("hoc_ky", "1 vùng", 0.98, ORG),
       ("nhom", "1 vùng", 0.95, PUR)]
yy = py1 + 66
for name, cnt, conf, c in DET:
    d.ellipse([px1 + 24, yy + 4, px1 + 38, yy + 18], fill=c)
    d.text((px1 + 50, yy), name, font=F(16, "s"), fill=(235, 240, 250))
    d.text((px2 - 24, yy), cnt, font=F(13), fill=(150, 165, 200), anchor="ra")
    d.rounded_rectangle([px1 + 24, yy + 32, px2 - 24, yy + 38], radius=3, fill=(35, 50, 88))
    d.rounded_rectangle([px1 + 24, yy + 32, px1 + 24 + int((px2 - px1 - 48) * conf), yy + 38],
                        radius=3, fill=c)
    d.text((px2 - 24, yy + 46), f"độ tin cậy {conf:.2f}", font=F(11), fill=(130, 145, 185), anchor="ra")
    yy += 92
d.line([px1 + 24, py2 - 90, px2 - 24, py2 - 90], fill=(45, 62, 100), width=1)
d.text((px1 + 24, py2 - 72), "Thời gian suy luận", font=F(13), fill=(150, 165, 200))
d.text((px2 - 24, py2 - 72), "0,18 s / ảnh", font=F(15, "b"), fill=(140, 175, 255), anchor="ra")
d.text((px1 + 24, py2 - 44), "Ngưỡng tin cậy", font=F(13), fill=(150, 165, 200))
d.text((px2 - 24, py2 - 44), "0,50 (tùy chỉnh)", font=F(15, "b"), fill=(140, 175, 255), anchor="ra")
img.save(os.path.join(OUT, "congnghe-yolo.png"))

img, d = new(1120, 630)
d.text((70, 34), "VÙNG CẮT TỪ YOLO", font=F(15, "b"), fill=MUT)
d.text((660, 34), "VIETOCR NHẬN DẠNG", font=F(15, "b"), fill=MUT)
ROWS = [("2151063509", "sc", "MSSV - chữ số viết tay", "2151063509", "99,4%"),
        ("Nguyễn Văn An", "i", "Họ và tên - chữ có dấu", "Nguyễn Văn An", "98,7%"),
        ("8,5", "sc", "Điểm KT - chữ số viết tay", "8,5", "99,3%")]
y = 78
for raw, fw, lab, val, conf in ROWS:
    d.rounded_rectangle([70, y, 560, y + 110], radius=14, fill=(247, 249, 253),
                        outline=(213, 221, 236), width=2)
    fnt = F(32, "sc") if fw == "sc" else F(30, "i")
    d.text((315, y + 55), raw, font=fnt, fill=PEN, anchor="mm")
    d.line([586, y + 55, 626, y + 55], fill=ACC, width=5)
    d.polygon([(626, y + 43), (626, y + 67), (644, y + 55)], fill=ACC)
    d.rounded_rectangle([660, y, 1050, y + 110], radius=14, fill=PAPER, outline=BOR, width=2)
    d.text((684, y + 16), lab, font=F(13, "b"), fill=MUT)
    d.text((684, y + 42), val, font=F(23, "s"), fill=INK)
    d.rounded_rectangle([684, y + 84, 900, y + 90], radius=3, fill=(234, 238, 246))
    d.rounded_rectangle([684, y + 84, 684 + int(216 * .98), y + 90], radius=3, fill=ACC)
    d.text((1026, y + 84), conf, font=F(13, "b"), fill=ACCD, anchor="rm")
    y += 134
d.rounded_rectangle([70, 500, 1050, 576], radius=14, fill=ACCS, outline=ACCB, width=1)
d.text((100, 522), "Transformer OCR - huấn luyện thêm trên chữ viết tay tiếng Việt của phiếu điểm thực tế",
       font=F(16, "s"), fill=ACCD)
d.text((100, 548), "Độ chính xác ký tự trên tập kiểm tra: 97,85%", font=F(14), fill=(90, 105, 160))
img.save(os.path.join(OUT, "congnghe-vietocr.png"))

img, d = new(1200, 700)
d.rectangle([0, 0, 1200, 62], fill=NAVY)
d.ellipse([28, 17, 56, 45], fill=ACC)
d.text((42, 31), "Y", font=F(16, "b"), fill=(255, 255, 255), anchor="mm")
d.text((70, 22), "YOSCAN", font=F(19, "b"), fill=(255, 255, 255))
x = 210
for it, on in [("Trang chủ", False), ("Đối sánh", True), ("Nhận diện", False), ("Lịch sử", False)]:
    c = (255, 255, 255) if on else (160, 175, 200)
    d.text((x, 24), it, font=F(15, "s" if on else "r"), fill=c)
    if on: d.rounded_rectangle([x - 2, 48, x + d.textlength(it, font=F(15, "s")) + 2, 52], radius=2, fill=ACC)
    x += int(d.textlength(it, font=F(15))) + 42
d.ellipse([1130, 15, 1164, 49], fill=(70, 95, 140))
d.text((1147, 32), "A", font=F(15, "b"), fill=(255, 255, 255), anchor="mm")

d.text((48, 92), "Kết quả đối sánh", font=F(28, "b"), fill=INK)
d.text((48, 134), "CT101 - Nhập môn lập trình · Học kỳ 2 · 2025-2026 · 2 ảnh phiếu", font=F(15), fill=MUT)
bw = int(d.textlength("Tải Excel kết quả", font=F(15, "s"))) + 46
d.rounded_rectangle([1152 - bw, 96, 1152, 140], radius=12, fill=ACC)
d.text((1152 - bw // 2, 118), "Tải Excel kết quả", font=F(15, "s"), fill=(255, 255, 255), anchor="mm")
x = 48
x += chip(d, x, 168, "Tổng 40 dòng", F(15, "s"), MUT, PAPER, outline=BOR) + 14
x += chip(d, x, 168, "Khớp 37", F(15, "s"), GRN, GRNBG) + 14
x += chip(d, x, 168, "Lệch 3", F(15, "s"), RED, REDBG) + 14
chip(d, x, 168, "Độ khớp 92,5%", F(15, "s"), ACCD, ACCS, outline=ACCB)

d.rounded_rectangle([48, 224, 1152, 676], radius=16, fill=PAPER, outline=BOR, width=2)
cols = [48, 200, 420, 560, 700, 840, 1000, 1152]
heads = ["MSSV", "Họ tên", "KT (ảnh)", "KT (gốc)", "Thi (ảnh)", "Thi (gốc)", "Kết quả"]
d.rectangle([50, 226, 1150, 268], fill=BG)
for j, hname in enumerate(heads):
    d.text((cols[j] + 20, 238), hname, font=F(14, "b"), fill=MUT)
DATA = [("2151063509", "Nguyễn Văn An", "8,5", "8,5", "7,5", "7,5", True),
        ("2151063512", "Trần Thị Bình", "7,0", "7,5", "8,0", "8,0", False),
        ("2151063517", "Lê Minh Cường", "9,0", "9,0", "8,5", "8,5", True),
        ("2151063521", "Phạm Thu Dung", "6,5", "6,5", "7,0", "7,0", True),
        ("2151063528", "Hoàng Văn Em", "8,0", "8,0", "9,0", "9,0", True),
        ("2151063534", "Vũ Thị Phương", "7,5", "5,5", "6,5", "6,5", False),
        ("2151063540", "Đỗ Quang Huy", "9,5", "9,5", "8,0", "8,0", True),
        ("2151063546", "Bùi Thị Kim Chi", "8,5", "8,5", "7,0", "7,0", True)]
yy = 268; rh = 50
for ms, nm, ka, kg, ta, tg, ok in DATA:
    if not ok:
        d.rectangle([50, yy, 1150, yy + rh], fill=REDBG)
        d.rectangle([50, yy, 55, yy + rh], fill=RED)
    d.line([50, yy + rh, 1150, yy + rh], fill=BOR, width=1)
    fg = INK if ok else (150, 30, 45)
    for j, val in enumerate([ms, nm, ka, kg, ta, tg]):
        fw = "s" if (j >= 2 and not ok and ((j == 2 and ka != kg) or j not in (2, 3))) else "r"
        d.text((cols[j] + 20, yy + 14), val, font=F(15, "s" if j >= 2 else "r"), fill=fg)
    if ok:
        chip(d, cols[6] + 20, yy + 10, "KHỚP", F(11, "b"), GRN, GRNBG, padx=10, pady=5)
    else:
        chip(d, cols[6] + 20, yy + 10, "KHÔNG KHỚP", F(11, "b"), (255, 255, 255), RED, padx=10, pady=5)
    yy += rh
img.save(os.path.join(OUT, "tinhnang-doisanh.png"))

img, d = new(1000, 640, (255, 255, 255))
d.rectangle([0, 0, 1000, 52], fill=(249, 251, 253))
d.line([0, 52, 1000, 52], fill=(224, 228, 236), width=1)
dot3(d, 24, 20)
d.rounded_rectangle([116, 12, 144, 40], radius=6, fill=(33, 115, 70))
d.text((130, 26), "X", font=F(15, "b"), fill=(255, 255, 255), anchor="mm")
d.text((158, 15), "phieu_CT101_HK2.xlsx - Excel", font=F(16, "s"), fill=(60, 72, 92))
d.rectangle([0, 53, 1000, 96], fill=(246, 248, 250))
x = 24
for tname, on in [("Tệp", False), ("Trang đầu", True), ("Chèn", False), ("Bố trí", False), ("Công thức", False), ("Dữ liệu", False)]:
    c = (33, 115, 70) if on else (70, 80, 95)
    d.text((x, 64), tname, font=F(15, "s" if on else "r"), fill=c)
    if on: d.rectangle([x - 2, 90, x + int(d.textlength(tname, font=F(15, "s"))) + 2, 94], fill=(33, 115, 70))
    x += int(d.textlength(tname, font=F(15))) + 38
d.rectangle([0, 96, 1000, 130], fill=(255, 255, 255))
d.line([0, 96, 1000, 96], fill=(220, 224, 230), width=1)
d.line([0, 130, 1000, 130], fill=(220, 224, 230), width=1)
d.rectangle([24, 102, 110, 124], outline=(210, 214, 222), width=1)
d.text((40, 105), "C3", font=F(14), fill=(70, 80, 95))
d.text((126, 105), "fx", font=F(14, "i"), fill=(120, 130, 145))
d.text((160, 105), "8,5", font=F(14), fill=(60, 70, 85))

gx, gy = 60, 130; colw = [60, 190, 420, 640, 820, 1000]; rh = 36
d.rectangle([0, gy, 1000, gy + rh], fill=(243, 245, 247))
d.rectangle([0, gy, gx, 640], fill=(243, 245, 247))
for j, letter in enumerate("ABCD"):
    d.text(((colw[j + 1] + colw[j]) // 2 if j > 0 else (gx + colw[1]) // 2 + 30, gy + 8),
           letter, font=F(14, "s"), fill=(90, 100, 115), anchor="ma")
HEAD = ["MSSV", "Họ và tên", "Điểm KT", "Điểm thi"]
ROWS = [("2151063509", "Nguyễn Văn An", "8,5", "7,5"),
        ("2151063512", "Trần Thị Bình", "7,0", "8,0"),
        ("2151063517", "Lê Minh Cường", "9,0", "8,5"),
        ("2151063521", "Phạm Thu Dung", "6,5", "7,0"),
        ("2151063528", "Hoàng Văn Em", "8,0", "9,0"),
        ("2151063534", "Vũ Thị Phương", "7,5", "6,5"),
        ("2151063540", "Đỗ Quang Huy", "9,5", "8,0"),
        ("2151063546", "Bùi Thị Kim Chi", "8,5", "7,0"),
        ("2151063551", "Ngô Đức Long", "7,0", "7,5")]
for i in range(12):
    ry = gy + rh * (i + 1)
    d.line([0, ry, 1000, ry], fill=(226, 230, 236), width=1)
    if i < 11:
        d.text((gx // 2, ry + 8), str(i + 1), font=F(13), fill=(110, 120, 135), anchor="ma")
for cxx in colw:
    d.line([cxx if cxx > gx else gx, gy, cxx if cxx > gx else gx, 640], fill=(226, 230, 236), width=1)
ry = gy + rh
d.rectangle([gx, ry, 1000, ry + rh], fill=(232, 240, 236))
for j, hname in enumerate(HEAD):
    d.text((colw[j] + 16 if j > 0 else gx + 16, ry + 8), hname, font=F(14, "b"), fill=(25, 90, 55))
for i, (ms, nm, kt, th) in enumerate(ROWS):
    ry = gy + rh * (i + 2)
    vals = [ms, nm, kt, th]
    for j, val in enumerate(vals):
        d.text((colw[j] + 16 if j > 0 else gx + 16, ry + 8), val, font=F(14), fill=(50, 60, 75))
d.rectangle([colw[2], gy + rh * 3, colw[3], gy + rh * 4], outline=(33, 115, 70), width=3)
img.save(os.path.join(OUT, "tinhnang-excel.png"))

img, d = new(1000, 640)
d.text((48, 40), "Lịch sử đối sánh", font=F(26, "b"), fill=INK)
d.text((48, 80), "Mở lại nguyên trạng các phiên đã lưu, xem chi tiết và tải Excel", font=F(15), fill=MUT)
d.rounded_rectangle([700, 44, 952, 88], radius=12, fill=PAPER, outline=BOR, width=2)
d.ellipse([718, 58, 734, 74], outline=MUT, width=2)
d.line([732, 72, 740, 80], fill=MUT, width=2)
d.text((752, 56), "Tìm phiên, học phần…", font=F(14), fill=(150, 160, 178))
SESS = [("12/05", "2026", "Phiên #24 · CT101 - Nhập môn lập trình", "40 dòng · 2 ảnh phiếu · HK2 2025-2026", "37/40 khớp", GRN, GRNBG),
        ("05/05", "2026", "Phiên #23 · CT205 - Cơ sở dữ liệu", "30 dòng · 1 ảnh phiếu · HK2 2025-2026", "28/30 khớp", GRN, GRNBG),
        ("27/04", "2026", "Phiên #22 · CT301 - Lập trình Web", "45 dòng · 2 ảnh phiếu · HK2 2025-2026", "41/45 khớp", (200, 120, 10), (253, 243, 224))]
y = 126
for dd, yr, name, sub, badge, bc, bbg in SESS:
    d.rounded_rectangle([48, y, 952, y + 138], radius=16, fill=PAPER, outline=BOR, width=2)
    d.rounded_rectangle([72, y + 24, 162, y + 114], radius=14, fill=ACCS)
    d.text((117, y + 52), dd, font=F(22, "b"), fill=ACCD, anchor="mm")
    d.text((117, y + 86), yr, font=F(14), fill=(110, 125, 170), anchor="mm")
    d.text((186, y + 30), name, font=F(18, "s"), fill=INK)
    d.text((186, y + 62), sub, font=F(14), fill=MUT)
    chip(d, 186, y + 90, badge, F(13, "b"), bc, bbg)
    bw = int(d.textlength("Mở lại", font=F(14, "s"))) + 40
    d.rounded_rectangle([928 - bw, y + 46, 928, y + 90], radius=12, fill=PAPER, outline=ACCB, width=2)
    d.text((928 - bw // 2, y + 68), "Mở lại", font=F(14, "s"), fill=ACCD, anchor="mm")
    y += 162
img.save(os.path.join(OUT, "tinhnang-lichsu.png"))

img, d = new(1200, 700)
d.rectangle([0, 0, 1200, 78], fill=PAPER)
d.line([0, 78, 1200, 78], fill=BOR, width=2)
d.rounded_rectangle([32, 16, 78, 62], radius=14, fill=ACCS)
cx, cy = 55, 39
d.polygon([(cx, cy - 14), (cx + 4, cy - 4), (cx + 14, cy), (cx + 4, cy + 4),
           (cx, cy + 14), (cx - 4, cy + 4), (cx - 14, cy), (cx - 4, cy - 4)], fill=ACC)
d.text((96, 18), "Trợ lý AI", font=F(20, "b"), fill=INK)
d.text((96, 48), "Trả lời dựa trên chính CSDL điểm của hệ thống", font=F(13), fill=MUT)
d.ellipse([1076, 30, 1090, 44], fill=GRN)
d.text((1100, 28), "Sẵn sàng", font=F(14, "s"), fill=GRN)

q = "Đợt CT101 học kỳ 2 có bao nhiêu dòng bị lệch điểm?"
fq = F(17); qw = int(d.textlength(q, font=fq)) + 44
d.rounded_rectangle([1152 - qw, 108, 1152, 156], radius=18, fill=ACC)
d.text((1152 - qw + 22, 122), q, font=fq, fill=(255, 255, 255))

d.rounded_rectangle([48, 186, 760, 434], radius=18, fill=PAPER, outline=BOR, width=2)
d.text((76, 210), "Đợt CT101 · Học kỳ 2 · 2025-2026 có 3/40 dòng lệch điểm:", font=F(16, "s"), fill=INK)
LINES = [("2151063512 - Trần Thị Bình", "Điểm KT trên ảnh 7,0 · dữ liệu gốc 7,5"),
         ("2151063534 - Vũ Thị Phương", "Điểm KT trên ảnh 7,5 · dữ liệu gốc 5,5"),
         ("2151063573 - Đặng Hải Nam", "Điểm thi trên ảnh 6,0 · dữ liệu gốc 6,5")]
y = 250
for tt, sub in LINES:
    d.ellipse([80, y + 7, 90, y + 17], fill=RED)
    d.text((104, y), tt, font=F(15, "s"), fill=INK)
    d.text((104, y + 24), sub, font=F(13.5 if False else 14), fill=MUT)
    y += 58
d.text((76, y + 6), "Bạn có thể mở Phiên #24 trong Lịch sử để xem chi tiết từng dòng.", font=F(14, "i"), fill=MUT)

x = 48
for s in ["Xem phiên #24", "Xuất Excel 3 dòng lệch", "Thống kê theo học phần"]:
    x += chip(d, x, 462, s, F(14, "s"), ACCD, ACCS, outline=ACCB, padx=16, pady=9) + 12

d.rounded_rectangle([48, 596, 1152, 660], radius=18, fill=PAPER, outline=BOR, width=2)
d.text((80, 616), "Hỏi về điểm, học phần, sinh viên…", font=F(16), fill=(150, 160, 178))
d.ellipse([1092, 602, 1144, 654], fill=ACC)
d.polygon([(1108, 638), (1132, 628), (1108, 618), (1113, 628)], fill=(255, 255, 255))
img.save(os.path.join(OUT, "tinhnang-troly.png"))

print("Da tao 10 anh mau trong", OUT)
for fn in sorted(os.listdir(OUT)):
    if fn.endswith(".png"):
        print("  -", fn)
