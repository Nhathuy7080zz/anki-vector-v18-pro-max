# 04 — Hướng dẫn import vào Autodesk Fusion

Toàn bộ hình học sinh ra bằng CadQuery 2.8 (lõi OpenCascade 7.9) từ `cad/src/*.py`, mọi kích thước đọc từ `cad/dimensions.json`. File xuất là **STEP AP214 B-Rep** (solid thật, không phải lưới). Không có file STL/OpenSCAD nào trong chuỗi này.

## 1. Các file (bản v2 "chibi Vector", 2026-12-16)

| File (`cad/export/step/`) | Nội dung | Số solid |
|---|---|---:|
| `full_assembly.step` | Toàn bộ robot, cây linh kiện theo cụm: `chassis_base`, `drive_train`, `body_shell`, `head` (khớp gật), `lift` (khớp nâng), linh kiện giả lập | 170 |
| `chassis_base.step` | `tub` (thùng đế: ray motor, trục nhông bị dẫn, gối đỡ mép sau board ESP32), `module_tray` (khay module + cột kẹp board) | 2 |
| `body_shell.step` | `body_outer_shell` (vỏ mai rùa loft B-spline + nôi đầu + 2 cột cổ + hốc cổng sau + vòng loa + vấu servo nâng + gân chặn board + rãnh FPC), `upper_tray`, `back_strip` (dải vuốt trên lưng) | 3 |
| `head_housing.step` | `head_shell`, `head_back_cover`, `visor` (tấm mặt nạ đen cong R245), `pivot_cap_L/R` (nắp tròn trục gật) | 5 |
| `lift_arm.step` | `lift_frame` (2 tay cong ôm hông + thanh xúc thấp trước mũi + hub Ø16 có bầu che sừng servo + váy che vòm servo), `hub_cap_L/R` | 3 |
| `drive_train.step` | nhông trước 14 răng (to) + nhông sau 10 răng (nhỏ) mỗi bên, 2 long đền, 60 mắt xích, 60 chốt Ø1.75 | 126 |
| `dummy_electronics.step` | 31 khối giả lập linh kiện (kích thước thật đã đóng băng, không thu nhỏ) | 31 |

Không có file mesh: **toàn bộ, kể cả vỏ trang trí và visor, đều là B-Rep STEP**.

Mọi file đều ở **toạ độ lắp ráp** (đầu 0°, tay nâng hạ thấp nhất 0°). Import từng file vào cùng một design thì các chi tiết tự khớp vị trí.

Hệ trục: **X = hướng mặt robot, Y = bên trái robot, Z = lên**, gốc ở tâm robot trên mặt bàn, đơn vị **mm**.

Kích thước tổng (D × R × C): **95.6 × 74.4 × 76.0 mm** (gồm tay nâng); không tính tay nâng 88.2 × 68.0 × 76.0. Bản v1 "xe tăng" là 108.0 × 69.0 × 78.8.

## 2. Cách import

1. Fusion → **File ▸ Open ▸ Open from my computer…** → chọn `full_assembly.step`. Fusion tạo design mới với các component lồng đúng cây ở trên.
2. Nếu Fusion hỏi đơn vị: chọn **mm**.
3. **Trục Z-up**: nếu robot nằm nghiêng, đặt **Preferences ▸ General ▸ Default modeling orientation = Z up** trước khi mở file, hoặc xoay toàn bộ quanh X +90°.
4. Màu đi kèm STEP chỉ để nhìn (vỏ xám than, visor/đế/xích đen, dải vuốt và nắp trục xám sáng).
5. Vỏ thân là mặt loft B-spline cong kép, vẫn là solid: chọn mặt, đo, fillet, Press-Pull trực tiếp được.

## 3. Tạo khớp chuyển động trong Fusion (gợi ý)

| Joint | Kiểu | Trục | Tâm (x, z) | Giới hạn |
|---|---|---|---|---|
| Đầu gật | Revolute | song song Y | (27.2, 50.0): tâm nắp trục gật | **−22° (cúi) … +35° (ngửa)** |
| Tay nâng | Revolute | song song Y | (−15.5, 49.0): tâm hub tay nâng | **0° (hạ, thanh xúc trước mũi) … +70°** |

Quy ước dấu: góc dương = phần phía trước (+X) đi lên.

## 4. Kết quả kiểm tra tự động (chạy `python cad/src/build_all.py`)

Lần build cuối: **PASS**. Chi tiết nằm trong `cad/export/reports/checks.md` / `checks.json`.

| Hạng mục | Kết quả |
|---|---|
| Hình học | 169 chi tiết, tất cả B-Rep hợp lệ; mỗi chi tiết in đúng 1 solid |
| Vỏ thân lồi ra ngoài khối bao (trừ 2 cột cổ) | 0.0 mm³ |
| Đâm xuyên tĩnh | 547 cặp, **0** |
| Quét gật đầu −22…+35°, bước 2.5° | 0 đâm xuyên; khe nhỏ nhất 0.5 mm (khe trượt cột cổ trong đầu) |
| Quét tay nâng 0…70° | 0 đâm xuyên; khe tới thân 0.2 mm (chốt Ø6 trong lỗ Ø6.4, cố ý), tới đầu 3.2 mm, tới xích 3.49 mm |
| Lưới chéo tay nâng × gật đầu (5°) | 195 tư thế, 0 đâm xuyên, khe nhỏ nhất 3.1 mm |
| Đọc lại 7 file STEP | số solid, tính hợp lệ và thể tích khớp 100% |

QA độc lập bằng agy-minion: xem `docs/05_qa_review_agy_minion.md` (vòng 2 **PASS**).

## 5. Những điểm cần lưu ý khi import và chỉnh sửa

1. **Nguồn sự thật là `cad/dimensions.json`.** Đo lại linh kiện khi nhận hàng → sửa JSON → chạy `build_all.py` → import lại.
2. **Kích thước đo từ ảnh** (board ESP32-S3, khối kính camera) cần đo thật trước khi in bản cuối.
3. **Dung sai đã nằm sẵn trong hình học**: hốc linh kiện = kích thước + 2×0.3 mm; lỗ mồi M2 tự ren Ø1.7. Chỉnh `print.fit` / `fasteners` thay vì Offset Face từng lỗ.
4. **Mắt xích và chốt là instance** (60 occurrence mỗi loại); Break Link nếu cần sửa riêng.
5. **Khối dummy không để in.** Khi xuất STL in, chỉ chọn body trong `chassis_base`, `body_shell`, `head_housing`, `lift_arm`, `drive_train` (trừ `pin_*`).
6. **Board ESP32 không hàn header** (vùng linh kiện mặt dưới cao 1.4 mm).
7. **Cổng USB-C ở hốc sau**: 2 cổng của board ESP32 ở y = ±7 (COM/CH340 và USB native, xác nhận khi nhận hàng) và cổng sạc TP4056 phía trên. Mặt cổng lùi 0.5–0.6 mm sau mặt hốc, có bậc lõm vừa đầu cáp chuẩn USB-IF (≤ 12.35×6.5 mm).
8. **Tốc độ hai xích không bằng nhau**: motor trái kéo nhông sau 10 răng, motor phải kéo nhông trước 14 răng (so le để 2 motor N20 vừa lòng thùng). Cùng tốc độ motor thì xích phải nhanh hơn **1.389×**. Firmware phải bù hệ số này (ghi chú, không viết firmware ở giai đoạn này).
9. **Thứ tự lắp thân**: motor + module vào thùng/khay → đặt board ESP32 lên gối sau + cột kẹp khay → pin, khay trên → servo nâng vào vấu vỏ (2 vít) → chụp vỏ thân (2 gân trước chặn mép board) → 4 vít góc từ đáy → lắp sừng servo vào hốc bầu vai, cắm váy hub vào hốc vách → vít sừng + nắp hub.
10. **Thứ tự lắp đầu**: visor dán vào hốc mặt trước → LCD + kẹp → camera, ToF → servo đầu (2 vít vấu) → chụp đầu xuống 2 cột cổ (cột qua khe đáy/lưng đầu) → bắt sừng vào cột trái, vít trục phải → nắp lưng 2 vít → ép 2 nắp trục.

### Bảng vít (M2 DIN912 tự ren vào lỗ mồi Ø1.7)

| Vị trí | SL |
|---|---:|
| Vít góc từ đáy (thùng → vấu thân) | 4 |
| Khay module | 2 |
| Khay trên | 2 |
| Trục nhông bị dẫn | 2 |
| Vấu servo nâng | 2 |
| Vấu servo đầu | 2 |
| Sừng servo đầu → cột cổ trái | 2 |
| Trục gật bên phải | 1 |
| Sừng servo nâng → hub | 1 |
| Nắp lưng đầu | 2 |
| **Tổng** | **20** |

BOM có 36 vít M2 (20 × M2×6, 10 × M2×8, 6 × M2×10), đủ cho bảng này. Chiều dài vít từng vị trí chọn theo độ dày đo trên STEP.

## 6. Gợi ý hướng in (FDM, PLA/PETG, đầu 0.4)

| Chi tiết | Hướng in | Ghi chú |
|---|---|---|
| `tub` | đáy xuống bàn | Trục nhông bị dẫn nằm ngang cần support chạm bàn. |
| `body_outer_shell` | lật ngược (nóc xuống bàn) | Mặt loft cong cần support dạng tree ở nóc; cột cổ, tai servo và vòng loa cần support. |
| `head_shell` | mặt trước xuống bàn | Cửa sổ màn hình, lỗ camera/ToF sắc nét. |
| `visor` | mặt cong ngoài lên trên | In đen mờ. |
| `head_back_cover`, `upper_tray`, `module_tray`, `back_strip`, nắp trục/hub | nằm phẳng | |
| `lift_frame` | nằm nghiêng, mặt ngoài tay xuống bàn | Cần support dưới thanh xúc và váy hub. |
| Mắt xích | nằm phẳng | 60 cái; chốt bằng sợi filament 1.75 mm. |
