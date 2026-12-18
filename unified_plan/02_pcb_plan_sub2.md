# 02 — Chiến lược Thiết kế & Kiểm định PCB Khắt khe (Hardcore-Auditor)

> **Vai trò:** `Hardcore-Auditor` (Phe An toàn Điện & Cơ khí Khắt khe)
> **Đầu vào khóa cứng:** [`SPEC_01_BOM_SCHEMATIC.md`](file:///c:/Users/nhath/Documents/Project/Anki%20Vector%20v18%20Pro%20Max/unified_plan/SPEC_01_BOM_SCHEMATIC.md) (**74 footprint on-board, 0 thêm/bớt linh kiện**), [`cad/dimensions.json`](file:///c:/Users/nhath/Documents/Project/Anki%20Vector%20v18%20Pro%20Max/cad/dimensions.json), [`cad/src/chassis.py`](file:///c:/Users/nhath/Documents/Project/Anki%20Vector%20v18%20Pro%20Max/cad/src/chassis.py), và đối chiếu trực tiếp 8 ảnh render 3D CAD/PCB.
> **Mục tiêu tuyệt đối:** `Δ_mech ≤ 0.10 mm` (`Δ_outline = 0.000 mm`), `STEP clash = 0.000 mm³`, `0 đoạn rail công suất bị bóp < 0.80 mm`, `0 lật gương footprint`, `0 vi phạm RF Keepout`, `ERC = 0 / DRC = 0 / Unrouted = 0`.

---

## 0. Hai Phát hiện Sát thủ (Critical Blockers) Từ Kiểm chứng Toán học Trực tiếp

Trước khi đi vào chi tiết layout, đo đạc trực tiếp trên thư viện footprint chuẩn KiCad 10 và hình học CAD đã vạch trần **2 bẫy chết người** mà bất kỳ bản vẽ chủ quan nào cũng sẽ vấp phải:

1. **Bẫy #1 — `J15` (`JST_SH_SM04B-SRSS-TB_1x04-1MP_P1.00mm_Horizontal`) BẤT KHẢ THI trên dải mép `F.Cu`:**
   - Đo trực tiếp từ file `JST_SH_SM04B-SRSS-TB_1x04-1MP_P1.00mm_Horizontal.kicad_mod` (KiCad 10): pad tín hiệu `1..4` nằm ở `y = -2.00 ± 0.775` (`-2.775 mm`), pad ngàm `MP` ở `y = +1.875 ± 0.90` (`+2.775 mm`) → **tổng bề rộng pad-to-pad = `5.550 mm`** (chiều dài `X` của 2 pad `MP` = `6.80 mm`).
   - Trong khi dải mép `F.Cu` dọc theo 2 hàng chân `U1` (`X ∈ [-39.31, +8.95]`) giữa mép pad `U1` (`|Y| = 12.70 + 0.80 + 0.20 = 13.70 mm`) và giới hạn đồng `Edge.Cuts` (`18.90 - 0.30 = 18.60 mm`) chỉ rộng **`4.900 mm`** (`< 5.550 mm` và `< 6.80 mm` nếu xoay 90°).
   - Nghiêm trọng hơn, thành trong thùng đế `chassis_base` ở `y_in = 21.4 - 2.2 = 19.20 mm` (lên tới `Z = 21.00 mm`) cách mép PCB (`18.90 mm`) chỉ **`0.30 mm`** → nếu mở cửa cắm ngang ra mép `|Y| = 18.90`, vách nhựa sẽ **bịt kín cửa cắm**, không thể cắm phích cái `SHR-04V-S-B`!
   - **Chốt chặn bắt buộc:** Giữ nguyên 100% mã linh kiện & footprint `SM04B-SRSS-TB` của `SPEC_01`, nhưng **CHUYỂN MẶT `J15` sang `B.Cu` tại `(-24.00, -8.40), rot = 180°`** — thân cao `2.95 mm` nằm trọn trên hốc sâu Zone B (`7.90–13.20 mm`), cửa cắm mở hướng `-Y` thông thoáng ra khoảng trống rộng `> 7.5 mm`, sạch `motor_L` (`+1.62 mm`), sạch `U1` (`+0.72 mm`), sạch `DRV8833` (`+1.60 mm`), sạch `esp_rear_ledge` (`+9.90 mm`), dây đi thẳng xuống khe dây `-Y` và cắt ngắn đường `SW_EN`/`CHG_5V` tới `Q3/Q4` còn `< 8 mm`.

2. **Bẫy #2 — Bức tường THT `40 × Ø1.60 mm` của `U1` làm PCB 2 LỚP BẤT KHẢ THI về mục tiêu "0 đoạn nguồn `< 0.80 mm`":**
   - `SPEC_01` §1.2 khóa cứng toàn bộ **40/40 pad `U1` = `Ø1.60 mm / drill Ø1.00 mm`** (ring `0.30 mm`, sửa **M-08**).
   - Với bước chân `2.54 mm`, khe hở đồng-đồng giữa 2 pad `U1` liên tiếp chỉ còn:
     $$g_{\text{pad-pad}} = 2.54 - 1.60 = \mathbf{0.94\text{ mm}}$$
   - Với `clearance = 0.20 mm` mỗi phía (thậm chí `0.15 mm`), bề rộng đường đồng tối đa chui qua hàng chân `U1` trên lớp ngoài chỉ là:
     $$W_{\max} = 0.94 - 2 \times 0.20 = \mathbf{0.54\text{ mm}} < \mathbf{0.80\text{ mm}} \quad (\text{kể cả ở } 0.15\text{ mm vẫn chỉ } 0.64\text{ mm} < 0.80\text{ mm})$$
   - Phía trước `U1` (`X > +9.75`) bị **RF Keepout** chặn kín; phía sau `U1` (`X < -40.11`) chỉ còn `1.09 mm` tới mép board (trừ `EDGE_CLR 0.30` + `CLR 0.20` chỉ còn `0.59 mm`). Do đó trên **PCB 2 lớp**, mọi đường nguồn `+VBAT` và `+5V_ACT` băng qua hàng chân `U1` (từ `-Y` sang `+Y` hoặc vào `J4`) **BẮT BUỘC bị bóp `< 0.54 mm`** hoặc phải băm nát mặt phẳng GND.
   - **Chốt chặn bắt buộc:** Nâng lên **PCB 4 lớp dày `1.20 mm` chuẩn JLCPCB `JLC04121H-7628`** (`$7 / 5 pcs`, chênh đúng `$5` ≈ `125.000đ` — rẻ hơn 4 lần so với 2 lớp `2 oz` `$29`) — giữ nguyên `Ø1.60/1.00` (ring `0.30 mm`) trên cả 2 mặt hàn tay `F.Cu/B.Cu`, nhưng bỏ pad lớp trong không dùng (`remove_unused_layers = yes`, anti-pad `Ø1.50 mm`) để mở khe đồng lớp trong lên **`1.04 mm/khe` (`> 2.08 mm` khi đổ Power Pour liên tục)** trên `In2.Cu` và giữ **`In1.Cu` = Solid GND Plane nguyên khối cách `F.Cu` `0.21 mm`**!

---

## 1. Khớp Cơ khí Tuyệt đối ($\Delta \le 0.10\text{ mm}$) & Kiểm soát Z-Stackup 3D

### 1.1 Hệ quy chiếu & Khóa cứng 18 Primitives `Edge.Cuts` ($\Delta = 0.000\text{ mm}$)
- **Hệ tọa độ CAD (`cad/dimensions.json`):** `X` tiến về mặt trước robot, `Y` sang trái robot, `Z` hướng lên (`Z = 0` mặt bàn).
- **Phép quy đổi KiCad PCB (`user-origin = 100.00, 100.00 mm`):**
  $$X_{\text{PCB}} = 100.00 + X_{\text{CAD}}, \qquad Y_{\text{PCB}} = 100.00 - Y_{\text{CAD}}$$
- **Bao hình tổng thể:** `74.70 × 37.80 × 1.20 mm` (`X_CAD ∈ [-41.20, +33.50]`, `Y_CAD ∈ [-18.90, +18.90]`, `Z_bottom = 19.70 mm`, `Z_top = 20.90 mm`).
- **2 hốc góc sau (tránh trụ vít góc `Ø5.60 mm`):** tâm `(-40.50, ±17.00)`, bán kính `R = 3.10 mm` (`khe = 0.30 mm` quanh trụ).
- **2 khe luồn dây cliff:** `X_CAD ∈ [-37.459, -34.400]`, `|Y_CAD| > 16.400`, bo góc trong `R = 1.25 mm` tâm `(-35.650, ±17.650)`.

| STT | Loại | Tọa độ CAD `(X, Y)` [mm] | Tọa độ PCB KiCad `(X, Y)` [mm] | Vai trò cơ khí |
|---:|---|---|---|---|
| 01 | `gr_line` | `(-41.200, -13.980) → (-41.200, +13.980)` | `(58.800, 113.980) → (58.800, 86.020)` | Mép sau board (cách vách sau thùng `0.60 mm`) |
| 02 | `gr_arc` | `(-41.200, -13.980) ~ (-38.8165, -14.3969) → (-37.459, -16.400)` | `(58.800, 113.980) ~ (61.1835, 114.3969) → (62.541, 116.400)` | Hốc trụ góc sau-phải `(-40.5, -17.0) R=3.10` |
| 03 | `gr_arc` | `(-37.459, +16.400) ~ (-38.8165, +14.3969) → (-41.200, +13.980)` | `(62.541, 83.600) ~ (61.1835, 85.6031) → (58.800, 86.020)` | Hốc trụ góc sau-trái `(-40.5, +17.0) R=3.10` |
| 04 | `gr_line` | `(-37.459, +16.400) → (-35.650, +16.400)` | `(62.541, 83.600) → (64.350, 83.600)` | Đáy khe dây cliff trái (`+Y`) |
| 05 | `gr_line` | `(-35.650, -16.400) → (-37.459, -16.400)` | `(64.350, 116.400) → (62.541, 116.400)` | Đáy khe dây cliff phải (`-Y`) |
| 06 | `gr_arc` | `(-35.650, -16.400) ~ (-34.7661, -16.7661) → (-34.400, -17.650)` | `(64.350, 116.400) ~ (65.2339, 116.7661) → (65.600, 117.650)` | Bo góc khe cliff `-Y` (`R = 1.25`) |
| 07 | `gr_line` | `(-34.400, +18.900) → (+33.500, +18.900)` | `(65.600, 81.100) → (133.500, 81.100)` | Cạnh trái toàn thân (`+Y`, cách vách thùng `0.30 mm`) |
| 08 | `gr_arc` | `(-34.400, +17.650) ~ (-34.7661, +16.7661) → (-35.650, +16.400)` | `(65.600, 82.350) ~ (65.2339, 83.2339) → (64.350, 83.600)` | Bo góc khe cliff `+Y` (`R = 1.25`) |
| 09 | `gr_line` | `(-34.400, +17.650) → (-34.400, +18.900)` | `(65.600, 82.350) → (65.600, 81.100)` | Cạnh trước khe cliff `+Y` |
| 10 | `gr_line` | `(-34.400, -18.900) → (-34.400, -17.650)` | `(65.600, 118.900) → (65.600, 117.650)` | Cạnh trước khe cliff `-Y` |
| 11 | `gr_line` | `(+10.500, +14.000) → (+10.500, -14.000)` | `(110.500, 86.000) → (110.500, 114.000)` | Đáy khoét chữ U tránh ăng-ten ESP32-S3 |
| 12 | `gr_line` | `(+10.500, -14.000) → (+21.000, -14.000)` | `(110.500, 114.000) → (121.000, 114.000)` | Cạnh trong nhánh trước `-Y` (chứa `H3`, `TP4`) |
| 13 | `gr_line` | `(+21.000, -14.000) → (+21.000, -18.900)` | `(121.000, 114.000) → (121.000, 118.900)` | Đầu nhánh trước `-Y` (dừng trước `motor_R` `X = 21.675`, dư `0.675 mm`) |
| 14 | `gr_line` | `(+21.000, -18.900) → (-34.400, -18.900)` | `(121.000, 118.900) → (65.600, 118.900)` | Cạnh phải toàn thân (`-Y`, cách vách thùng `0.30 mm`) |
| 15 | `gr_line` | `(+24.000, +14.000) → (+10.500, +14.000)` | `(124.000, 86.000) → (110.500, 86.000)` | Cạnh trong nhánh trước `+Y` (tránh RF Keepout) |
| 16 | `gr_line` | `(+24.000, +9.800) → (+24.000, +14.000)` | `(124.000, 90.200) → (124.000, 86.000)` | Bậc mở rộng Zone F cho `C1` |
| 17 | `gr_line` | `(+33.500, +18.900) → (+33.500, +9.800)` | `(133.500, 81.100) → (133.500, 90.200)` | Đầu mũi nhánh trước `+Y` (`C1`) |
| 18 | `gr_line` | `(+33.500, +9.800) → (+24.000, +9.800)` | `(133.500, 90.200) → (124.000, 90.200)` | Cạnh dưới Zone F (cách `motor_end_stop` `Y=8.60` tới `+1.20 mm`) |

### 1.2 Khóa 3 Lỗ vít M2 (`H1..H3`) & Đối chiếu Thẳng hàng 4 Cổng Mặt sau

- **3 lỗ vít M2 NPTH** (`MountingHole_2.2mm_M2_ISO7380`, drill **`Ø2.20 mm`** NPTH, **0 nối GND**):
  - `H1`: `CAD (-1.35, +16.45)` → `PCB (98.65, 83.55)` (`Δ = 0.000 mm`)
  - `H2`: `CAD (+5.10, -16.45)` → `PCB (105.10, 116.45)` (`Δ = 0.000 mm`)
  - `H3`: `CAD (+12.86, -16.45)` → `PCB (112.86, 116.45)` (`Δ = 0.000 mm`)
  - **Vùng cấm bắt buộc quanh mỗi lỗ `H1..H3`:**
    - `F.Cu` (đầu ốc DIN912 M2 `head_d = 3.80 mm`): **Keepout linh kiện & silk `Ø4.20 mm` (`R = 2.10 mm`)**, keepout đồng `Ø4.00 mm` (`R = 2.00 mm`) chống tróc soldermask khi siết ốc.
    - `B.Cu` (trụ nhựa đỡ trên `module_tray` `Ø5.00 mm`): **Keepout linh kiện tuyệt đối `R = 2.80 mm` (`Ø5.60 mm`)**, keepout đồng `Ø5.20 mm` (tránh đồng/via cộm làm nghiêng board).
    - `In1.Cu / In2.Cu`: anti-pad `Ø3.00 mm` (`clear 0.40 mm` từ mép lỗ khoan NPTH `Ø2.20 mm`).

- **Bảng Đối chiếu Thẳng hàng 4 Cổng Mặt sau (Xác thực từ `cad/dimensions.json` & `cad/renders/rear.png`):**

| Cổng mặt sau | Tọa độ tâm CAD `(X_mặt, Y, Z)` [mm] | Lỗ khoét vỏ `body_shell` | Tham chiếu cơ khí tới Carrier PCB | Kiểm soát sai số |
|---|---|---|---|---|
| **ESP32 USB-C #1 (COM/CH340)** | `(-41.50, -7.00, 26.60)` | `9.6 × 3.8 mm`, bậc phích `12.95 × 7.1` | Khóa bởi tâm `U1 = (-15.18, 0.00)` + thân nhựa header cao `2.50 mm` (`Z_bottom_ESP = 20.90 + 2.50 = 23.40`, `Z_USB = 23.40 + 1.60 + 1.60 = 26.60`) | **Cổng 1 NO-GO:** Phải đo thước kẹp thực tế board ESP32 (`58.2` vs `65.5 mm`, `Pin20 ↔ USB-C` `1.16` vs `10.80 mm`) trước khi đặt PCB! |
| **ESP32 USB-C #2 (USB Native)** | `(-41.50, +7.00, 26.60)` | `9.6 × 3.8 mm`, bậc phích `12.95 × 7.1` | Đối xứng qua trục `Y = 0` với USB-C #1 (`U1` tâm `Y = 0.000 mm`) | `Δ_Y = 0.000 mm`, `Δ_Z = 0.000 mm` |
| **TP4056 USB-C (Sạc 1A)** | `(-41.40, -12.70, 42.50)` | `9.6 × 3.8 mm` (cách mặt hốc `0.6 mm`) | Module off-board gắn trên `upper_tray` (`-28.3, -12.7, 44.3`); dây `OUT+/OUT-` xuống `J1 (F.Cu)`, dây `IN+` xuống `J15.2 (B.Cu)` | Độc lập carrier PCB; đồng bộ gá giữ trong CAD (xem §5) |
| **SS-12D06G5 (Công tắc trượt)** | `(-41.00, +4.00, 41.80)` | Khe `5.2 × 2.6 mm` (hành trình `3.0 mm`) | Gắn trên `body_shell`; dây `COM` (`0.36 mA`) xuống `J15.1 (B.Cu)`, `ON → TP4056 OUT+`, **`OFF = NC`** | Độc lập carrier PCB; không tải dòng motor |

### 1.3 Bản đồ Kiểm soát Z-Stackup Từng Vùng (`F.Cu` & `B.Cu`)

#### A. Mặt Dưới `B.Cu` (`Z < 19.70 mm` — đo từ mặt dưới PCB hướng xuống)

| Vùng CAD `(X, Y)` | Vật cản phía dưới (`Z_max`) | Khe Z khả dụng | Linh kiện `SPEC_01` đặt tại vùng & Chiều cao thực | Biên an toàn (Margin) |
|---|---|---:|---|---:|
| **`esp_rear_ledge`**: `X ∈ [-42.5, -37.3], \|Y\| ≤ 11.5` | Gối đỡ thùng đế (`Z = 19.70`) | **`0.00 mm` (CẤM)** | **0 linh kiện** (chỉ soldermask + copper phẳng; khắc phục dứt điểm **`AGY-01`**) | **`0.00 mm` clash** |
| **Trụ đỡ `H1..H3`**: `R = 2.80 mm` quanh 3 lỗ M2 | Trụ `Ø5.0` `module_tray` (`Z = 19.70`) | **`0.00 mm` (CẤM)** | **0 linh kiện, 0 via** (lân cận gần nhất `R4` cách tâm `H1` `3.10 mm`, `J1.1` cách `H2` `3.60 mm`) | **`≥ +0.30 mm`** |
| **Trần `DRV8833`**: `X ∈ [-19.0, -0.5], \|Y\| ≤ 8.0` | Module `DRV8833` (`Z = 19.30`) | **`0.40 mm` (CẤM LK)** | **0 linh kiện** (chỉ đường đồng + soldermask; bắt buộc dán **1 lớp Kapton `0.06 mm`** lên mặt trên module `DRV8833`). `J4/J5` đẩy ra `\|Y\| = 9.90 mm` | **`+0.34 mm` cách điện** |
| **Trần `BMI160` + `module_guide`**: `X ∈ [-0.3, +14.0], \|Y\| ≤ 9.0` | `BMI160` (`Z = 18.30`), gờ chặn (`Z = 16.80`) | **`1.40 mm` (GIỮ TRỐNG)** | **0 linh kiện trong `\|Y\| ≤ 9.00`**; `J12` đặt ở `Y = +10.35`, `R9/C9/R2/R3` đặt ở `Y = -10.35` (`Y_in = ±9.60 mm`) | **`≥ +0.60 mm` ngoài biên Y** |
| **Trên thân `motor_L`**: `X ∈ [-33.68, -21.67], Y ∈ [-5.10, +19.20]` | Vỏ kim loại `N20` (`Z = 16.80`) | **`2.90 mm`** | Chỉ `0805` (`0.6 mm`), `SOT-23` (`1.1 mm`), và **`C3` (`Kemet-B`, `2.10 mm`)** tại `(-25.5, +16.45)`. **TUYỆT ĐỐI CẤM `C2` (`3.10 mm`) vào vùng này!** | **`+0.80 mm` (`C3`) / `+1.80..2.30 mm`** |
| **Trên `module_tray` (ngoài DRV/BMI)**: `X ∈ [-19.2, +19.2], \|Y\| ∈ [9.0, 18.9]` | Mặt trên `module_tray` (`Z = 15.30`) | **`4.40 mm`** | `J2, J3, J4, J5, J12` (`1.0 mm`), `Q2` (`1.1 mm`), `D1` (`2.20 mm`), `C7` (`2.10 mm`), `0805` (`0.6 mm`), mép phải `C2` (`3.10 mm`) | **`+1.30 mm` (`C2`) / `+2.20..3.80 mm`** |
| **Hốc sau `motor_L`**: `X ∈ [-37.2, -33.8], \|Y\| ≤ 11.5` | `motor_rail` (`Z = 12.80`) / đáy thùng (`Z = 6.50`) | **`6.90–13.20 mm`** | **`C14` (`Kemet-B`, `2.10 mm`)** tại `(-35.5, +7.5, rot 90°)`, `C11`, `R19..R22`, `TP2` — sạch `esp_rear_ledge` `+0.40 mm` | **`+4.80 mm` (Z)** |
| **Hốc sâu Zone B (sau-phải)**: `X ∈ [-34.0, -19.2], Y ∈ [-18.9, -6.6]` | `motor_end_stop` (`Z = 11.80`) / đáy thùng (`Z = 6.50`) | **`7.90–13.20 mm`** | **`J6 (M_L)`** (`PH 2P` + cáp ~`12 mm`) tại `(-32.0, -16.9)`; **`C2` (`7343`, `3.10 mm`)** tại `(-23.5, -16.45)` (dư **`1.30–10.10 mm`**!); **`J15` (`SM04B`, `2.95 mm`)** tại `(-24.0, -8.4, rot 180°)` (cửa mở `-Y`) | **`+1.20 mm` (`J6`) / `+4.95..10.10 mm` (`J15, C2`)** |
| **Hốc sâu Zone F (trước-trái)**: `X ∈ [+18.0, +33.5], Y ∈ [+9.8, +18.9]` | Đáy thùng (`Z = 6.50`), `corner_notch` (`X=17.8, Y=13.5`), `motor_R` (`Y≤6.6`), `end_stop` (`Y≤8.6`) | **`13.20 mm`** | **`J7 (M_R)`** dịch tới **`(+20.60, +16.00)`** (`X_body ∈ [18.65, 24.55]`, `Y_body ∈ [14.30, 18.80]` → cách `corner_notch` **`+0.85 mm X / +0.80 mm Y`**, sửa triệt để **`C-04`**!); **`C1` (`Ø8×12.5`)** tại **`(+27.50, +14.40)`** (tâm `(29.25, 14.40)`, cách `J7` `+0.70 mm`, cách sàn `+0.70 mm`, cách `end_stop` `+1.80 mm`, cách `motor_R` `+3.80 mm`) | **`+0.50..0.85 mm` (`J7` + giắc `PHR-2`) / `+0.70 mm` (`C1`)** |

#### B. Mặt Trên `F.Cu` (`Z > 20.90 mm` — đo từ mặt trên PCB hướng lên)

| Vùng CAD `(X, Y)` | Vật cản phía trên (`Z_min`) | Khe Z khả dụng | Linh kiện `SPEC_01` đặt tại vùng & Chiều cao thực | Biên an toàn (Margin) |
|---|---|---:|---|---:|
| **Dưới thân `ESP32-S3-CAM`**: `X ∈ [-40.5, +18.6], \|Y\| ≤ 13.9` | `Z_ESP_bottom = 23.40 - 1.40 = 22.00` | **`1.10 mm` (CẤM LK & SILK CỔNG)** | Chỉ 2 hàng header `U1` (`2×20` tại `\|Y\| = 12.70`, thân nhựa `2.50 mm` khớp chuẩn CAD). 0 linh kiện, 0 nhãn cổng bị che (**sửa `M-06`**) | Khớp CAD `Δ = 0.00 mm` |
| **Vùng ăng-ten RF**: `X ∈ [+10.0, +24.0], \|Y\| ≤ 13.9` | Ăng-ten PCB ESP32-S3 (`Z = 25.0..28.1`) | **KHOÉT / CẤM ĐỒNG 4 LỚP** | 0 pad, 0 track, 0 via, 0 zone trên cả 4 lớp (`F.Cu, In1.Cu, In2.Cu, B.Cu`) | Tuyệt đối |
| **Dải mép dưới Pin `603450`**: `X ∈ [-39.7, -5.7], \|Y\| ∈ [14.2, 18.9]` | Đáy pin LiPo (`Z = 31.30`) | **`10.40 mm`** | `J10 (5P)`, `J13 (6P)`, `J11 (8P)` (trên `+Y`); `J14 (6P)`, `J9A (7P)`, `J9B (3P)` (trên `-Y`) — `JST-SH` đứng cao `4.3 mm` + đầu cắm & bán kính uốn dây 26AWG `~4.2 mm` = **`8.5 mm`** | **`+1.90 mm`** |
| **Vùng dưới `upper_tray`**: `X ∈ [-5.7, +6.5], \|Y\| ∈ [14.2, 18.9]` | Đáy `upper_tray` (`Z = 38.10`) | **`17.20 mm`** | **`J8` (`SRV_LIFT`, `SH 3P` đứng)** tại `(+4.20, +16.50)` cao `8.5 mm` kể cả dây (**sửa `C-04`**, thay PinHeader 16.5 mm!); **`J1` (`PWR_IN`, `PH 2P` đứng)** tại `(+0.90, -16.90, rot 180°)` cao `11.0 mm` kể cả giắc `PHR-2` + dây (**sửa `AGY-01`**) | **`+8.70 mm` (`J8`) / `+6.20 mm` (`J1`)** |
| **Vùng dưới trần `deck` trước**: `X > +6.5, \|Y\| ∈ [14.2, 18.9]` | Trần trong `deck` (`Z ≈ 28.30`) | **`7.40 mm`** | Chỉ `D2` (`0.8 mm`), `R1` (`0.6 mm`) tại `X = +8.98`, `H3` đầu ốc (`2.0 mm`), và chân hàn cắt ngắn `≤ 1.2 mm` của `J7/C1`. **CẤM đặt đầu nối `JST-SH/PH` đứng ở `X > +6.5`** | **`+5.40..6.60 mm`** |

### 1.4 Kiểm soát Đường Luồn Bó Dây Cổ (Head Umbilical) Khi Đầu Ngẩng `+35°`
- Từ `cad/dimensions.json` (`body.fpc_slot`: `X ∈ [19.0, 25.0], Y ∈ [-12.0, +4.0]`; `body.fpc_channel`: `X ∈ [11.5, 19.5], Y ∈ [-6.0, +6.0], Z ∈ [27.9, 29.3]` — khe cao chỉ **`1.40 mm`**; `head.wire_hole` dịch ra `X ∈ [28.51, 33.43]` khi đầu ngẩng `+35°`, khe trên `deck` thu hẹp còn `3.33 mm`, lỗi **`M-04`**):
  1. **Tách tuyệt đối 2 tuyến cáp:**
     - **Tuyến 1 (Cáp FPC Camera `OV2640` rộng `8.0 × 0.3 mm`):** Đi **độc quyền** trong rãnh trung tâm `fpc_channel` (`Y ∈ [-6.0, +6.0]`) qua `fpc_slot` lên trực tiếp khe cắm FPC của ESP32. **CẤM** nhồi bất kỳ dây `J9A/J9B` nào vào rãnh `1.40 mm` này.
     - **Tuyến 2 (Bó dây `J9A` 7 lõi 28AWG + `J9B` 3 lõi 26AWG, tổng `Ø ≈ 3.2 mm`):** Xuất phát từ `J9A (-14.50, -16.50)` và `J9B (-6.20, -16.50)` ngay trên **mép `-Y`**, chạy thẳng dọc hông trong bên phải **`-Y` (`Y ∈ [-19.5, -14.5]`)** bên ngoài thân board ESP32, luồn ra phía trước trục gật đầu `(X = 27.2, Z = 50.0)` ở góc `-Y` của `body.fpc_slot` (`Y ∈ [-12.0, -7.0]`, chừa khoảng trùng `+12 mm` dạng chữ S phía sau trục quay) để khi đầu gật hết biên độ `-22°…+35°`, dây chỉ uốn xoắn nhẹ không bao giờ bị ép kẹt vào mép `deck` (`Z = 30.5`) hay kéo căng đầu hàn `J9A/J9B`.
  2. **Không xung đột với `J15`:** Vì `J15` đã đặt trên `B.Cu` ở `(-24.00, -8.40)` với bó dây nguồn phụ đi về góc sau `-X` (tới `TP4056` tại `X = -28.3` và `SS-12D06G5` tại `X = -41.0`), tuyến dây cổ `J9A/J9B` đi về phía trước `+X` hoàn toàn **tách nhánh ngược chiều 180°**, 0 chồng chéo!

---

## 2. Chống Lật Gương Footprint (Anti-Mirroring Verification) & Quy chuẩn Silkscreen

### 2.1 Quy tắc Biến đổi Hình học KiCad (`F.Cu` vs `B.Cu`)
Trong KiCad PCB (`X_PCB = 100 + X_CAD`, `Y_PCB = 100 - Y_CAD`), khi đặt 1 footprint từ thư viện mặt trên xuống mặt đáy `B.Cu` (`side = B`), KiCad **lật gương theo trục Y local (`ly → -ly`)** rồi mới xoay góc `φ`:
- **`F.Cu`, `φ = 0°`:** $X_{\text{CAD}} = X_0 + lx,\; Y_{\text{CAD}} = Y_0 - ly$
- **`F.Cu`, `φ = 180°`:** $X_{\text{CAD}} = X_0 - lx,\; Y_{\text{CAD}} = Y_0 + ly$
- **`B.Cu`, `φ = 0°`:** $X_{\text{CAD}} = X_0 + lx,\; Y_{\text{CAD}} = Y_0 + ly$ *(tăng `lx` sang `+X` = sang **TRÁI** khi nhìn trực diện từ mặt đáy `B.Cu`!)*
- **`B.Cu`, `φ = 180°`:** $X_{\text{CAD}} = X_0 - lx,\; Y_{\text{CAD}} = Y_0 - ly$ *(tăng `lx` sang `-X` = sang **PHẢI** khi nhìn trực diện từ mặt đáy `B.Cu`!)*

> [!CAUTION]
> **Nguyên tắc nghiệm thu chống lật gương:** Khi lật ngửa mạch để nhìn thẳng vào mặt đáy `B.Cu` (như ảnh `pcb_3d_bottom.png` với nhánh `+Y` `C1/J7` ở góc trên-trái, đuôi `-X` ở bên phải), chiều `+X_CAD` hướng sang **TRÁI** màn hình, chiều `-X_CAD` hướng sang **PHẢI** màn hình, chiều `+Y_CAD` hướng lên **TRÊN**. Toàn bộ nhãn `B.Silkscreen` bắt buộc dùng thuộc tính **`mirrored` (`justify mirror`)** để đọc xuôi bình thường khi cầm bo thật nhìn từ mặt đáy!

### 2.2 Khóa Tọa độ Tuyệt đối 4 Chân Góc của `U1` (`F.Cu`, `(-15.18, 0.00), rot = 0°`)
Kiểm tra trực tiếp khi nhìn từ mặt trên `F.Cu` (ăng-ten `+X` bên phải, 2 cổng USB-C `-X` bên trái):
- **Pin 1 (`3V3 / +3V3_LOGIC`, pad hình VUÔNG/ROUNDRECT đánh dấu Pin 1):** `CAD (+8.95, +12.70)` → `PCB (108.95, 87.30)` — **Góc trên-phải (phía ăng-ten, cạnh `+Y`)**. Chấm tròn silk `Ø0.6 mm` tại `(+8.95, +10.60)` + mũi tên `ANT ->` trên `F.Fab`.
- **Pin 20 (`5V / +5V_BOARD`):** `CAD (-39.31, +12.70)` → `PCB (60.69, 87.30)` — **Góc trên-trái (phía USB-C Native `+Y`)**.
- **Pin 21 (`GPIO43 / NC`):** `CAD (+8.95, -12.70)` → `PCB (108.95, 112.70)` — **Góc dưới-phải (phía ăng-ten, cạnh `-Y`)**.
- **Pin 40 (`GND`):** `CAD (-39.31, -12.70)` → `PCB (60.69, 112.70)` — **Góc dưới-trái (phía USB-C COM `-Y`)**.
- **Kiểm chứng chéo thực tế trên bo `ESP32-S3-N16R8 CAM`:** Cầm bo ESP32 ngửa mặt có module Wi-Fi lên trên, xoay ăng-ten sang **PHẢI**, 2 cổng USB-C sang **TRÁI** → hàng chân trên (`+Y`) từ phải qua trái là `3V3, EN, IO4, IO5, ..., IO14, 5V`; hàng chân dưới (`-Y`) từ phải qua trái là `IO43, IO44, IO1, IO2, ..., IO19, GND`. **Khớp 100.0% với Bảng §2 của `SPEC_01`!**

### 2.3 Bảng Khóa Chống Lật Gương 5 Cụm `WirePad` trên `B.Cu` (Thứ tự Nhìn Từ Mặt Đáy!)

| Designator | Tọa độ CAD `(X0, Y0)` & Góc | Tọa độ CAD từng Pad (`Pin 1 → Pin N`) | **Thứ tự nhãn `B.Silkscreen` đọc từ TRÁI → PHẢI khi nhìn trực diện mặt đáy `B.Cu`** *(+X ở TRÁI, -X ở PHẢI)* |
|---|---|---|---|
| **`J2`** (`MT3608_ACT`, 4P) | `(-10.50, -16.45)`, `rot = 180°` | `1(+VBAT): -10.50` · `2(GND): -13.04` · `3(+5V_ACT): -15.58` · `4(GND): -18.12` (`Y=-16.45`) | **`[B+]  [G]  [5A]  [G]`** *(Pin 1 `B+` nằm bên TRÁI gần `Q2`, Pin 3 `5A` nằm bên PHẢI sát `C2`!)* |
| **`J3`** (`MT3608_LOGIC`, 4P) | `(-20.50, +16.45)`, `rot = 0°` | `1(+VBAT): -20.50` · `2(GND): -17.96` · `3(+5V_LOGIC): -15.42` · `4(GND): -12.88` (`Y=+16.45`) | **`[G]  [5L]  [G]  [B+]`** *(Pin 4 `G` & Pin 3 `5L` bên TRÁI sát `D1`, Pin 1 `B+` bên PHẢI)* |
| **`J4`** (`DRV_PWR`, 6P) | `(-17.60, -9.90)`, `rot = 0°` | `1(VM): -17.60` · `2(G): -15.06` · `3(LA): -12.52` · `4(LB): -9.98` · `5(RA): -7.44` · `6(RB): -4.90` (`Y=-9.90`) | **`[RB]  [RA]  [LB]  [LA]  [G]  [VM]`** *(Mép công suất `-Y`; `RB/RA` ở TRÁI hướng ra `J7`, `VM` ở PHẢI sát `C8`!)* |
| **`J5`** (`DRV_CTRL`, 5P) | `(-17.60, +9.90)`, `rot = 0°` | `1(IN1): -17.60` · `2(IN2): -15.06` · `3(IN3): -12.52` · `4(IN4): -9.98` · `5(SLP): -7.44` (`Y=+9.90`) | **`[SLP]  [IN4]  [IN3]  [IN2]  [IN1]`** *(Mép logic `+Y`, tách biệt `19.8 mm` so với `J4`!)* |
| **`J12`** (`GY-BMI160`, 4P) | `(+1.00, +10.35)`, `rot = 0°` | `1(3V3): +1.00` · `2(G): +3.54` · `3(SCL): +6.08` · `4(SDA): +8.62` (`Y=+10.35`) | **`[SDA]  [SCL]  [G]  [3V3]`** *(Nằm ngay sát chân `U1.3/4` I2C)* |

*(Tất cả `Pad 1` của `J2, J3, J4, J5, J12` dùng hình vuông/bo góc ít `rratio = 0.05` hoặc khung chấm tròn `Ø0.5 mm` cạnh chữ nhãn để phân biệt ngay bằng mắt thường!)*

### 2.4 Khóa Cực tính Toàn bộ 11 Đầu nối & Linh kiện Có Cực (Sửa Dứt Điểm `M-06`)

1. **Quy tắc chống che silkscreen (`M-06`):** **CẤM** in tên cổng `J1, J8, J9A, J9B, J10, J11, J13, J14` vào vùng `|Y| ≤ 13.90 mm` trên `F.Cu` (bị thân board ESP32 che kín sau khi hàn!). Thay vào đó:
   - In tên ngắn + vạch chấm `Pin 1` (`●`) ngay tại **2 bên hông ngoài mỗi đầu nối** trên dải `|Y| ∈ [14.0, 18.7]` (phần lộ hoàn toàn khi ESP32 đã hàn!), VÀ in **bản sao nhãn đầy đủ trên `B.Silkscreen`** tại tọa độ tương ứng (vì mặt đáy lộ 100% khi kiểm tra mạch!).
   - Riêng **`J1` (`PWR_IN`, `F.Cu`)**: in dấu **`+`** đậm (`1.2 mm`) sát `Pin 1 (+0.90, -16.90)` và dấu **`-`** sát `Pin 2 (-1.10, -16.90)` trên **CẢ `F.SilkS` (phía ngoài thân giắc) và `B.SilkS`**!
   - Riêng **`J8` (`SRV_LIFT`)** & **`J9B` (`HEAD_SRV`)**: in rõ **`S  +  -`** tương ứng `Pin 1=PWM, Pin 2=+5V_ACT, Pin 3=GND`!
2. **Khóa tọa độ Pin 1 của 11 đầu nối:**
   - `J1 (PH 2P, F.Cu, +0.90, -16.90, 180°)`: `Pin 1 (+VBAT_IN)` tại `(+0.90, -16.90)` (pad vuông), `Pin 2 (GND)` tại `(-1.10, -16.90)` — khe khóa mở hướng **`+Y` (vào trong)**, mặt lưng trơn sát mép `-Y`.
   - `J6 (PH 2P, B.Cu, -32.00, -16.90, 0°)`: `Pin 1 (MOT_L_A)` tại `(-32.00, -16.90)`, `Pin 2 (MOT_L_B)` tại `(-30.00, -16.90)`.
   - `J7 (PH 2P, B.Cu, +20.60, +16.00, 0°)`: `Pin 1 (MOT_R_A)` tại `(+20.60, +16.00)`, `Pin 2 (MOT_R_B)` tại `(+22.60, +16.00)`.
   - `J10 (5P), J13 (6P), J11 (8P), J8 (3P)` (`F.Cu`, `Y = +16.50, rot = 0°`): Hàng pad SMD `1..N` quay vào trong (`Y = +15.175`), `Pin 1` ở phía **`-X` (bên trái nhìn từ mặt trên)**, ngàm `MP` ở mép ngoài (`Y = +17.70`).
   - `J14 (6P), J9A (7P), J9B (3P)` (`F.Cu`, `Y = -16.50, rot = 180°`): Hàng pad SMD `1..N` quay vào trong (`Y = -15.175`), `Pin 1` ở phía **`+X` (bên phải nhìn từ mặt trên)**, ngàm `MP` ở mép ngoài (`Y = -17.70`).
   - `J15 (SH 4P Horizontal, B.Cu, -24.00, -8.40, 180°)`: `Pin 1 (SW_EN)` ở `(-22.50, -6.40)`, `Pin 2 (CHG_5V)` ở `(-23.50, -6.40)`, `Pin 3/4 (GND)` ở `(-24.50/-25.50, -6.40)`; **cửa cắm mở hướng `-Y`**. Nhìn từ mặt đáy `B.Cu`, từ trái qua phải là **`[1:SW] [2:CHG] [3:G] [4:G]`**.
3. **Cảnh báo đỏ cực tính Tụ Tantalum SMD (`C2, C3, C7, C14`) & Linh kiện phân cực:**
   - **Tụ Tantalum SMD (`C2` 7343, `C3/C7/C14` 3528-B):** **VẠCH ĐẬM TRÊN THÂN TỤ LÀ CỰC DƯƠNG (`+`, ANODE = Pin 1)** — **NGƯỢC HOÀN TOÀN** với tụ hóa nhôm (`C1`) và diode (`D1`)! Cắm ngược là **nổ/cháy tức thì** khi cấp 5V. Bắt buộc vẽ dấu **`+`** cao `1.0 mm` + vạch đứng đậm `0.25 mm` trên `B.Silkscreen` ngay phía ngoài pad `Pin 1 (+)` (không bị thân tụ che sau khi hàn!) cho cả 4 tụ `C2, C3, C7, C14`.
   - **`C1` (`470µF 16V` THT, `B.Cu`):** `Pin 1 (+)` tại `(+27.50, +14.40)` (pad vuông + dấu `+` đậm trên cả `F.SilkS` & `B.SilkS`), `Pin 2 (-)` tại `(+31.00, +14.40)` (phía có sọc trắng trừ trên vỏ tụ).
   - **`D1` (`SS14` SMA, `B.Cu`, `(-8.00, +16.45), rot = 0°`):** `Pin 1 (Cathode = +5V_BOARD, vạch trắng trên thân diode)` ở **`-X` (`-10.00, +16.45`)**, `Pin 2 (Anode = +5V_LOGIC)` ở **`+X` (`-6.00, +16.45`)** → vẽ ký hiệu `|◄` rõ ràng bên ngoài thân `D1` trên `B.SilkS`.
   - **`D2` (LED Đỏ 0805, `F.Cu`, `(+8.98, -17.30), rot = 0°`):** `Pin 1 (Cathode = GND, chấm/vạch xanh trên LED)` ở **`-X` (`+8.07`)**, `Pin 2 (Anode = LED_PWR_A)` ở **`+X` (`+9.89`)** → ký hiệu `K` / vạch đứng sát cực âm trên `F.SilkS`.

---

## 3. Phân tích Stackup (2 Lớp vs 4 Lớp), RF Keepout & Cô lập Đường Hồi Dòng

### 3.1 Chứng minh Định lượng: Tại sao PHẢI Chọn 4 Lớp `1.20 mm` (`JLC04121H-7628`)

| Tiêu chí kỹ thuật & Chi phí | Phương án A: 2 Lớp `1.20 mm` (`1 oz`) | Phương án B: 2 Lớp `1.20 mm` (`2 oz`) | **Phương án CHỐT: 4 Lớp `1.20 mm` (`JLC04121H-7628`)** |
|---|---|---|---|
| **Khả năng vượt bức tường `U1` (`40 × Ø1.60 mm`)** | **FAIL HÌNH HỌC:** Khe pad-pad `0.94 mm` → max trace `0.54 mm < 0.80 mm` trên cả 2 mặt! Phải bóp nguồn `0.40–0.50 mm` (lặp lại lỗi **`M-03`**) | **FAIL HÌNH HỌC:** `2 oz` yêu cầu `min clearance ≥ 0.20 mm`, vẫn chỉ chui được `0.54 mm` (độ rộng giảm dù đồng dày gấp đôi, không vượt được rào cắt GND) | **PASS 100%:** Mặt ngoài `F.Cu/B.Cu` giữ `Ø1.60/1.00` (ring `0.30 mm`); lớp trong `In1.Cu/In2.Cu` bỏ pad NC (`anti-pad Ø1.50`) → **khe đồng `1.04 mm/khe`**, đổ **Power Pour `3–8 mm`** trên `In2.Cu`, **0 đoạn `< 0.80 mm`**! |
| **Chất lượng Mặt phẳng Hồi dòng GND (EMI / I2S / SPI 40MHz / ADC)** | **KÉM:** `74` footprint + `~1600` đoạn track cắt nát cả 2 mặt GND; khoảng cách tới mặt tham chiếu `1.20 mm`; dòng xung `1.65 A` (`SG90/MAX98357A`) & `0.75 A` (`DRV8833`) chạy vòng cắt ngang vùng `I2S/ADC` | **KÉM:** Y hệt 2 lớp `1 oz` về cắt xẻ mặt GND và diện tích vòng lặp return-path | **XUẤT SẮC:** **`In1.Cu` = Solid GND Plane 100% nguyên khối**, cách `F.Cu` chỉ **`0.21 mm`** (`prepreg 7628`). Giảm **> 6×** diện tích vòng lặp hồi dòng cho `SPI 40MHz`, `I2S`, `I2C`, `VBAT_SENSE`! |
| **Khả năng tải dòng (IPC-2152, $\Delta T = 10^\circ\text{C}$)** | Track `0.50 mm / 1 oz` chỉ tải `~1.3 A` (**quá tải** ở đỉnh `2.5 A` `+VBAT` và `1.65 A` `+5V_ACT`!) | Track `0.50 mm / 2 oz` tải `~2.1 A` (vẫn thiếu cho `2.5 A` đỉnh) | `In2.Cu` (`0.5 oz`) đổ **Polygon `3.0–8.0 mm`** tải `3.2–6.5 A` + ghép song song `B.Cu` (`1 oz`, `≥ 1.0 mm`) qua `≥ 2–4 via` → tổng khả năng tải **`> 5.0 A`** ($\Delta T < 5^\circ\text{C}$)! |
| **Khớp chiều dày CAD `1.20 mm`** | `1.20 mm` (`Δ = 0.00 mm`) | `1.20 mm` (`Δ = 0.00 mm`) | **`1.20 mm`** (`JLC04121H-7628`: `0.035 + 0.2104 + 0.0175 + 0.70 + 0.0175 + 0.2104 + 0.035 = 1.226 mm`, dung sai chuẩn `1.2 ± 0.12 mm` — khớp CAD `0.00 mm`!) |
| **Chi phí thực tế JLCPCB (`74.7×37.8 mm < 100×100`, 5 pcs, xanh lá)** | `$2.00` (~`50k VNĐ`) | `~$29.00` (~`725k VNĐ` — đắt vô lý!) | **`$7.00`** (~`175k VNĐ` cho 5 mạch — **chỉ thêm `$5` = `125k VNĐ`** cho cả dự án!) |

- **Phân tầng 4 lớp khóa cứng (`JLC04121H-7628`, `1.20 mm`):**
  - **`L1 (F.Cu, 1 oz)`:** Tín hiệu tốc độ cao & cảm biến (`LCD_SCLK/MOSI/DC`, `I2S_BCLK/LRCLK/DOUT`, `I2C_SDA/SCL`, `CLIFF_xx`), đầu nối `JST-SH/PH`, phủ GND pour phần trống (nối `In1.Cu` bằng stitching vias).
  - **`L2 (In1.Cu, 0.5 oz)`:** **SOLID GND PLANE 100% NGUYÊN KHỐI** — **CẤM đi bất kỳ track tín hiệu/nguồn nào trên `In1.Cu`!** Chỉ có vùng khoét **RF Keepout** và anti-pad lỗ khoan.
  - **`L3 (In2.Cu, 0.5 oz)`:** **POWER PLANES / POLYGON POURS** tách vùng rõ ràng (`+VBAT`, `+5V_ACT`, `+5V_LOGIC`, `+5V_BOARD`, `+3V3_LOGIC`, mỗi vùng rộng `≥ 2.5–8.0 mm`, khoảng cách giữa 2 vùng nguồn `≥ 0.30 mm`), kết hợp đi cầu ngắn các dây pha `MOT_R_A/B` nếu cần (ưu tiên `B.Cu` `1 oz`).
  - **`L4 (B.Cu, 1 oz)`:** Toàn bộ linh kiện SMD, dây công suất chính (`+VBAT_IN`, `+VBAT`, `+5V_ACT`, `MOT_L_A/B`, `MOT_R_A/B` rộng `≥ 0.80–1.20 mm` bằng đồng `1 oz`), các đường điều khiển thấp tốc, phủ GND pour phần trống.

> [!IMPORTANT]
> **Kịch bản dự phòng (CHỈ kích hoạt nếu có lệnh ép cứng từ Chủ dự án phải dùng 2 lớp `$2`):** Nếu buộc quay về 2 lớp `1.20 mm / 1 oz`, bắt buộc: (1) mọi rail công suất `+VBAT` và `+5V_ACT` khi vượt hàng chân `U1` phải đi **cầu song song tối thiểu 2 khe liền kề `2 × 0.50 mm` = `1.00 mm` hiệu dụng** (ghép lại ngay sau khi qua hàng chân); (2) tách nhánh công suất trên `B.Cu` không cắt đứt cầu GND chính dưới `U1.25–29` (`I2S/SPI`); (3) **Hardcore-Auditor bảo lưu cảnh báo rủi ro nhiễu nền audio/ADC** nếu chọn 2 lớp thay vì 4 lớp `$7`.

### 3.2 Khóa Vùng Cấm Đồng RF (Antenna Keepout Zone)
- **Tọa độ khóa cứng:** Hình chữ nhật **`X_CAD ∈ [+10.00, +24.00]`, `Y_CAD ∈ [-13.90, +13.90]`** (`X_PCB ∈ [110.00, 124.00]`, `Y_PCB ∈ [86.10, 113.90]`) — áp dụng **`keepout (tracks not_allowed) (vias not_allowed) (pads not_allowed) (copperpour not_allowed)` trên TẤT CẢ 4 LỚP (`F.Cu, In1.Cu, In2.Cu, B.Cu`)**!
- **Vùng đệm an toàn cho trace & linh kiện:**
  - Mọi đường đồng, via, pad, copper pour thuộc phần thân giữa (`|Y_CAD| < 14.50`) phải lùi về **`X_CAD ≤ +9.50 mm`** (dư `0.50 mm` so với biên `X = +10.00` — sửa dứt điểm lỗi **`m-03`** của `MOT_R_IN2` từ `U1.24` tại `(+1.33, -12.70)`!).
  - Mọi đường đồng đi ra 2 nhánh trước (`+Y` tới `J7/C1` và `-Y` tới `H3/TP4`) phải bám trọn trong **`|Y_CAD| ≥ 14.50 mm`** (cách biên RF `|Y| = 13.90` tối thiểu `0.60 mm`!).

### 3.3 Cô lập Đường Hồi Dòng (Return-Path Isolation), Via Kép & Quy tắc Zone
1. **Phân vùng địa lý Công suất vs Tín hiệu sạch:**
   - **Vùng Công suất (Nửa `-Y` & Zone B/F):** `J1 (+0.9, -16.9)` → `Q2 (-5.8, -16.45)` → `J2 (-10.5, -16.45)` → `C2 (-23.5, -16.45)` → `J4 (-17.6, -9.9)` → `J6 (-32.0, -16.9)` và hành lang ra nhánh trước `+Y` (`+VBAT`, `MOT_R_A/B` → `J7/C1`). Dòng xung lớn (`1.65 A` `+5V_ACT`, `2.5 A` `+VBAT`) khép kín vòng ngắn nhất ngay nửa `-Y`!
   - **Vùng Tín hiệu sạch (Nửa `+Y` & Trung tâm phía trước):** `U1.1/3/4` (`+3V3`, `I2C`) → `J12` (`BMI160`) → `R4/R5` → `C7/C10`; `U1.25–29` (`I2S`, `SPI 40MHz`) đi trên `F.Cu` thẳng ngay trên `In1.Cu Solid GND` sang `J10` (`SPK`) và `J9A` (`HEAD_LOGIC`); `VBAT_SENSE` (`U1.23`, `R2/R3/C9`) lọc tụ `C9` ngay sát `U1.23` (`< 3 mm`) và bọc GND guard xung quanh.
2. **Via chuyển lớp nguồn & GND Stitching:**
   - **Mọi điểm chuyển lớp của `+VBAT_IN`, `+VBAT`, `+5V_ACT`, `+5V_LOGIC`, `+5V_BOARD`, `MOT_L_A/B`, `MOT_R_A/B`:** Bắt buộc **tối thiểu `≥ 2 via` song song** `Ø0.60 / drill Ø0.30 mm` (hoặc `Ø0.80 / 0.40 mm` tại nhánh chính `J1, Q2, J2, J4, C1, C2` — **`≥ 4 via` GND** tại chân `-` của `C1, C2, J1, J2, J3, J4` và **`≥ 2 via` GND** ngay sát `U1.40`!).
   - **GND Stitching Vias:** Rải lưới stitching via `Ø0.60 / 0.30 mm` dọc chu vi `Edge.Cuts` (cách mép `≥ 0.80 mm`, bước `4–5 mm`), dọc ranh giới phân tách vùng Công suất (`-Y`) với vùng Tín hiệu (`+Y`), và ngay cạnh mọi tụ decoupling `C8..C16` (1 via GND đặt cách pad GND tụ `< 1.0 mm`).
3. **Quy tắc Đổ đồng (Zone Fill) sửa dứt điểm `M-08`, `m-03` & lỗi trùng zone `pcb/v2/`:**
   - **Đúng 1 zone GND duy nhất trên mỗi lớp** (`F.Cu`, `In1.Cu`, `B.Cu` — **CẤM tạo 2 zone trùng tên trên cùng 1 lớp** như `pcb/v2/`!).
   - **`island_removal_mode = Always` (`1`)** trên toàn bộ mọi zone (xóa 100% đảo đồng nổi gây ăng-ten ký sinh, sửa `m-03`).
   - **`connect_pads = Thermal Reliefs` cho CẢ SMD & THT** (`thermal_gap = 0.30 mm`, `thermal_bridge_width = 0.35 mm` cho tín hiệu/SMD, `0.50 mm` cho pad THT/công suất lớn — sửa lỗi **`M-08`** `thru_hole_only` gây dính nguội khi hàn tay!).

---

## 4. Bảng Placement Chi tiết Toàn bộ 74/74 Footprint (`SPEC_01` Locked)

> **Kiểm chứng toán học:** Toàn bộ 74 tọa độ dưới đây đã được kiểm tra bằng thuật toán hình học đối chiếu trực tiếp kích thước `.kicad_mod` KiCad 10 và ranh giới CAD `chassis.py`: **`0 overlap` cùng mặt & đối mặt THT**, **`0 vi phạm Edge.Cuts`**, **`0 vi phạm esp_rear_ledge`**, **`0 vi phạm H1..H3`**, **`0 vi phạm DRV8833/BMI160 ceiling`**, **`0 vi phạm motor_L`**, **`0 vi phạm RF Keepout`**.

### 4.1 Mặt Trên `F.Cu` (14 Footprint)

| # | Ref | Giá trị / Vai trò | Footprint | `CAD (X, Y)` [mm] | `PCB (X, Y)` [mm] | Rot | Z-Clearance & Ghi chú Kiểm định |
|---:|---|---|---|---|---|---:|---|
| 1 | `U1` | ESP32-S3-CAM 2×20 | `ESP32-S3-CAM_Carrier_2x20_P2.54_Row25.4` | `(-15.18, 0.00)` | `(84.82, 100.00)` | `0°` | Khớp 2× USB-C `Δ = 0.00 mm`; 40/40 pad `Ø1.60/1.00` mặt ngoài |
| 2 | `H1` | Lỗ M2 NPTH | `MountingHole_2.2mm_M2_ISO7380` | `(-1.35, +16.45)` | `(98.65, 83.55)` | `0°` | Khớp trụ `module_tray` `Δ = 0.000 mm` |
| 3 | `H2` | Lỗ M2 NPTH | `MountingHole_2.2mm_M2_ISO7380` | `(+5.10, -16.45)` | `(105.10, 116.45)` | `0°` | Khớp trụ `module_tray` `Δ = 0.000 mm` |
| 4 | `H3` | Lỗ M2 NPTH | `MountingHole_2.2mm_M2_ISO7380` | `(+12.86, -16.45)` | `(112.86, 116.45)` | `0°` | Khớp trụ `module_tray` `Δ = 0.000 mm` |
| 5 | `J10` | SPK (MAX98357A) | `JST_SH_BM05B-SRSS-TB_1x05-1MP_P1.00mm_Vertical` | `(-30.00, +16.50)` | `(70.00, 83.50)` | `0°` | Dưới Pin (`10.4 mm`, dư `1.9 mm`); cách khe cliff `+0.50 mm` |
| 6 | `J13` | CLIFF_L | `JST_SH_BM06B-SRSS-TB_1x06-1MP_P1.00mm_Vertical` | `(-20.60, +16.50)` | `(79.40, 83.50)` | `0°` | Dưới Pin (`10.4 mm`, dư `1.9 mm`); cách `J10` `+1.10 mm` |
| 7 | `J11` | ADS1115 | `JST_SH_BM08B-SRSS-TB_1x08-1MP_P1.00mm_Vertical` | `(-9.80, +16.50)` | `(90.20, 83.50)` | `0°` | Dưới Pin (`10.4 mm`); cách đầu vít `H1` `+0.95 mm` |
| 8 | `J8` | SRV_LIFT (SG90) | `JST_SH_BM03B-SRSS-TB_1x03-1MP_P1.00mm_Vertical` | `(+4.20, +16.50)` | `(104.20, 83.50)` | `0°` | Dưới `upper_tray` (`17.2 mm`, dư **`8.7 mm`** — sửa `C-04`!) |
| 9 | `J14` | CLIFF_R | `JST_SH_BM06B-SRSS-TB_1x06-1MP_P1.00mm_Vertical` | `(-24.40, -16.50)` | `(75.60, 116.50)` | `180°` | Dưới Pin (`10.4 mm`); cách pad THT `J6` `+0.60 mm` |
| 10 | `J9A` | HEAD_LOGIC_3V3 | `JST_SH_BM07B-SRSS-TB_1x07-1MP_P1.00mm_Vertical` | `(-14.50, -16.50)` | `(85.50, 116.50)` | `180°` | Thuần 3.3V (7P Pokayoke); mép `-Y` đi hông dây cổ |
| 11 | `J9B` | HEAD_SRV_5V | `JST_SH_BM03B-SRSS-TB_1x03-1MP_P1.00mm_Vertical` | `(-6.20, -16.50)` | `(93.80, 116.50)` | `180°` | 3P đồng chuẩn `J8`; mép `-Y` đi cùng bó dây cổ |
| 12 | `J1` | PWR_IN (`+VBAT_IN`) | `JST_PH_B2B-PH-K_1x02_P2.00mm_Vertical_InnerSilk` | `(+0.90, -16.90)` | `(100.90, 116.90)` | `180°` | Dưới `upper_tray` (`17.2 mm`, dư **`6.2 mm`**); sạch `H2` & `ESP32` |
| 13 | `D2` | LED Đỏ `+3V3` | `LED_0805_2012Metric` | `(+8.98, -17.30)` | `(108.98, 117.30)` | `0°` | Giữa `H2` & `H3`, lộ hoàn toàn ngoài thân ESP32 (`7.4 mm`) |
| 14 | `R1` | `1k` hạn dòng `D2` | `R_0805_2012Metric` | `(+8.98, -15.30)` | `(108.98, 115.30)` | `0°` | Sát `D2` (`7.4 mm`) |

### 4.2 Mặt Dưới `B.Cu` — Công suất, Đầu nối, WirePads & Bulk Caps (18 Footprint)

| # | Ref | Giá trị / Vai trò | Footprint | `CAD (X, Y)` [mm] | `PCB (X, Y)` [mm] | Rot | Z-Clearance & Ghi chú Kiểm định |
|---:|---|---|---|---|---|---:|---|
| 15 | `J6` | Motor Trái `M_L` | `JST_PH_B2B-PH-K_1x02_P2.00mm_Vertical_InnerSilk` | `(-32.00, -16.90)` | `(68.00, 116.90)` | `0°` | Zone B sâu `13.2 mm` (cắt chân `F.Cu ≤ 1.2 mm`) |
| 16 | `J7` | Motor Phải `M_R` | `JST_PH_B2B-PH-K_1x02_P2.00mm_Vertical_InnerSilk` | `(+20.60, +16.00)` | `(120.60, 84.00)` | `0°` | Zone F sâu `13.2 mm`; cách `corner_notch` `+0.85 X / +0.80 Y` (**sửa `C-04`**) |
| 17 | `C1` | `470µF 16V` `+VBAT` | `CP_Radial_D8.0mm_P3.50mm` | `(+27.50, +14.40)` | `(127.50, 85.60)` | `0°` | Zone F (`13.2 mm`, cao `12.5` → dư `+0.70 mm` sàn, `+1.80` end_stop) |
| 18 | `J15` | PWR_CTRL (`SW/CHG`) | `JST_SH_SM04B-SRSS-TB_1x04-1MP_P1.00mm_Horizontal` | `(-24.00, -8.40)` | `(76.00, 108.40)` | `180°` | **CHUYỂN `B.Cu`** (cao `2.95` trong hốc `7.9–13.2 mm`), cửa mở `-Y` |
| 19 | `J2` | `MT3608_ACT` (4P) | `WirePad_SMD_1x04_P2.54mm` | `(-10.50, -16.45)` | `(89.50, 116.45)` | `180°` | Sát `Q2` (`B+`) và sát `C2` (`5A`); khớp `wire_slot (-17,-13)` |
| 20 | `J3` | `MT3608_LOGIC` (4P) | `WirePad_SMD_1x04_P2.54mm` | `(-20.50, +16.45)` | `(79.50, 83.55)` | `0°` | Khớp `wire_slot (-17,+13)`; `5L` hướng sang `D1` |
| 21 | `J4` | `DRV_PWR` (6P) | `WirePad_SMD_1x06_P2.54mm` | `(-17.60, -9.90)` | `(82.40, 109.90)` | `0°` | Bờ công suất `-Y` (ngoài trần DRV `+0.60 mm`, khay `4.4 mm`) |
| 22 | `J5` | `DRV_CTRL` (5P) | `WirePad_SMD_1x05_P2.54mm` | `(-17.60, +9.90)` | `(82.40, 90.10)` | `0°` | Bờ logic `+Y` (tách `19.8 mm` khỏi `J4`, khay `4.4 mm`) |
| 23 | `J12` | `GY-BMI160` (4P) | `WirePad_SMD_1x04_P2.54mm` | `(+1.00, +10.35)` | `(101.00, 89.65)` | `0°` | Ngoài biên `BMI160` (`+0.05..0.60`), sát `U1.3/4` I2C, `X_max=9.32 < 9.5` |
| 24 | `C2` | `470µF 16V` `+5V_ACT` | `CP_EIA-7343-31_Kemet-D` | `(-23.50, -16.45)` | `(76.50, 116.45)` | `0°` | Cao `3.1 mm` trên hốc Zone B / khay (`4.4–13.2 mm`), **tránh `motor_L` & `ledge`** |
| 25 | `C3` | `100µF 10V` `+5V_LOGIC` | `CP_EIA-3528-21_Kemet-B` | `(-25.50, +16.45)` | `(74.50, 83.55)` | `0°` | Cao `2.1 mm` trên `motor_L` (`2.9 mm` → dư `+0.80 mm`), sát `J3` |
| 26 | `C14` | `100µF 10V` `+5V_BOARD` | `CP_EIA-3528-21_Kemet-B` | `(-35.50, +7.50)` | `(64.50, 92.50)` | `90°` | Cao `2.1 mm` trong hốc `6.9 mm`, sát `U1.20`, cách `ledge` `+0.40 mm` |
| 27 | `C7` | `100µF 10V` `+3V3` | `CP_EIA-3528-21_Kemet-B` | `(+5.80, +16.45)` | `(105.80, 83.55)` | `0°` | Cao `2.1 mm` trên khay (`4.4 mm` → dư `+2.30 mm`), sát `U1.1` |
| 28 | `D1` | `SS14` Schottky | `D_SMA` | `(-8.00, +16.45)` | `(92.00, 83.55)` | `0°` | Cao `2.2 mm` trên khay (`4.4 mm` → dư `+2.20 mm`), sát `J3.3` |
| 29 | `Q2` | `AO3401A` P-MOS | `SOT-23` | `(-5.80, -16.45)` | `(94.20, 116.45)` | `0°` | Ngay giữa `J1 (+VBAT_IN)` và `J2.1 (+VBAT)`, trên khay `4.4 mm` |
| 30 | `Q3` | `MMBT2222A` Gate Drv | `SOT-23` | `(-22.00, -2.20)` | `(78.00, 102.20)` | `0°` | Cao `1.1 mm` (`motor_L 2.9 mm` → dư `1.8 mm`), sát `J15` |
| 31 | `Q4` | `MMBT2222A` Chg-Inh | `SOT-23` | `(-22.00, +1.60)` | `(78.00, 98.40)` | `0°` | Cao `1.1 mm` (`motor_L 2.9 mm` → dư `1.8 mm`), sát `Q3` |
| 32 | `Q1` | `MMBT2222A` IR Sw | `SOT-23` | `(-27.50, -2.20)` | `(72.50, 102.20)` | `0°` | Cao `1.1 mm` (`motor_L 2.9 mm`), sát cụm `R12/R13/R15..R18` |

### 4.3 Mặt Dưới `B.Cu` — Tụ Gốm 0805, Điện trở 0805 & Test Points (42 Footprint)

| # | Ref | Giá trị / Net | Footprint | `CAD (X, Y)` [mm] | `PCB (X, Y)` [mm] | Rot | Vùng Z & Vị trí Điện |
|---:|---|---|---|---|---|---:|---|
| 33 | `C17A` | `100nF` Miller #1 | `C_0805_2012Metric` | `(-8.60, -16.45)` | `(91.40, 116.45)` | `90°` | Kẹp sát `Q2 (G–D)` (khay `4.4 mm`) |
| 34 | `C17B` | `100nF` Miller #2 | `C_0805_2012Metric` | `(-3.00, -16.45)` | `(97.00, 116.45)` | `90°` | Kẹp sát `Q2 (G–D)`, cách `J1` pad `+0.55 mm` |
| 35 | `C8` | `100nF` `+VBAT` | `C_0805_2012Metric` | `(-19.45, -10.20)` | `(80.55, 110.20)` | `90°` | Sát `J4.1 (VM)` (`+0.40 mm`), cách `U1` `+0.27 mm` |
| 36 | `C15` | `100nF` `+5V_ACT` | `C_0805_2012Metric` | `(-29.80, -10.35)` | `(70.20, 110.35)` | `0°` | Sát `C2/J2` `+5V_ACT` (hốc `7.9 mm`) |
| 37 | `C16` | `100nF` `+5V_LOGIC` | `C_0805_2012Metric` | `(-29.80, +16.45)` | `(70.20, 83.55)` | `0°` | Sát `C3/J3` `+5V_LOGIC` (`2.9 mm`) |
| 38 | `C11` | `100nF` `+5V_BOARD` | `C_0805_2012Metric` | `(-35.50, +3.50)` | `(64.50, 96.50)` | `0°` | Sát `C14` & `U1.20` (hốc `6.9 mm`) |
| 39 | `C10` | `100nF` `+3V3` | `C_0805_2012Metric` | `(+10.20, +16.45)` | `(110.20, 83.55)` | `0°` | Sát `U1.1` & `C7` (`Y=+16.45`, ngoài RF!) |
| 40 | `C12` | `100nF` `+3V3` | `C_0805_2012Metric` | `(-5.00, +10.35)` | `(95.00, 89.65)` | `0°` | Sát `J12` & `J9A` (khay `4.4 mm`) |
| 41 | `C13` | `100nF` `+3V3` | `C_0805_2012Metric` | `(-23.00, +9.90)` | `(77.00, 90.10)` | `0°` | Sát `J13` & `J11` (`2.9 mm`) |
| 42 | `C9` | `100nF` `VBAT_SENSE` | `C_0805_2012Metric` | `(+1.20, -10.35)` | `(101.20, 110.35)` | `0°` | Sát `U1.23 (GPIO1)`, ngoài biên `BMI160` |
| 43 | `R2` | `100k` VBAT Div+ | `R_0805_2012Metric` | `(+4.50, -10.35)` | `(104.50, 110.35)` | `0°` | Sát `C9` (khay `4.4 mm`) |
| 44 | `R3` | `100k` VBAT Div- | `R_0805_2012Metric` | `(+7.80, -10.35)` | `(107.80, 110.35)` | `0°` | Sát `R2`, `X_max = +9.23 < 9.50` (sạch RF!) |
| 45 | `R4` | `10k` `I2C_SDA` | `R_0805_2012Metric` | `(+2.50, +16.45)` | `(102.50, 83.55)` | `90°` | Sát `U1.3`, cách trụ `H1` `+0.30 mm` |
| 46 | `R5` | `10k` `I2C_SCL` | `R_0805_2012Metric` | `(-1.80, +10.35)` | `(98.20, 89.65)` | `0°` | Sát `U1.4` & `J12.3` (khay `4.4 mm`) |
| 47 | `R6` | `10k` `MOT_L_IN1` | `R_0805_2012Metric` | `(-31.50, +7.70)` | `(68.50, 92.30)` | `0°` | Pull-down sát `U1.19` (`2.9 mm`) |
| 48 | `R7` | `10k` `MOT_L_IN2` | `R_0805_2012Metric` | `(-31.50, +5.60)` | `(68.50, 94.40)` | `0°` | Pull-down (`2.9 mm`) |
| 49 | `R8` | `10k` `MOT_R_IN1` | `R_0805_2012Metric` | `(-31.50, +3.50)` | `(68.50, 96.50)` | `0°` | Pull-down (`2.9 mm`) |
| 50 | `R9` | `10k` `MOT_R_IN2` | `R_0805_2012Metric` | `(-2.10, -10.35)` | `(97.90, 110.35)` | `0°` | Sát `U1.24 (GPIO2)` — route lùi `X ≤ 9.5 mm` |
| 51 | `R14` | `10k` `DRV_nSLEEP` | `R_0805_2012Metric` | `(-20.00, +9.90)` | `(80.00, 90.10)` | `90°` | Pull-up sát `J5.5` (khay `4.4 mm`) |
| 52 | `R10` | `10k` `SRV_LIFT` | `R_0805_2012Metric` | `(-27.50, +9.80)` | `(72.50, 90.20)` | `0°` | Pull-down servo nâng (`2.9 mm`) |
| 53 | `R11` | `10k` `SRV_HEAD` | `R_0805_2012Metric` | `(-31.50, +9.80)` | `(68.50, 90.20)` | `0°` | Pull-down servo đầu (`2.9 mm`) |
| 54 | `R12` | `1k` `Q1_B` | `R_0805_2012Metric` | `(-27.50, -4.65)` | `(72.50, 104.65)` | `0°` | Sát `Q1.B` (`2.9 mm`) |
| 55 | `R13` | `10k` `Q1_B PD` | `R_0805_2012Metric` | `(-31.50, -7.00)` | `(68.50, 107.00)` | `0°` | Giữ `GPIO45=0` khi boot (hốc `7.9 mm`) |
| 56 | `R15` | `180Ω` `IR_A_FL` | `R_0805_2012Metric` | `(-31.50, +1.40)` | `(68.50, 98.60)` | `0°` | Hạn dòng LED IR (`2.9 mm`) |
| 57 | `R16` | `180Ω` `IR_A_RL` | `R_0805_2012Metric` | `(-31.50, -0.70)` | `(68.50, 100.70)` | `0°` | Hạn dòng LED IR (`2.9 mm`) |
| 58 | `R17` | `180Ω` `IR_A_FR` | `R_0805_2012Metric` | `(-31.50, -2.80)` | `(68.50, 102.80)` | `0°` | Hạn dòng LED IR (`2.9 mm`) |
| 59 | `R18` | `180Ω` `IR_A_RR` | `R_0805_2012Metric` | `(-31.50, -4.90)` | `(68.50, 104.90)` | `0°` | Hạn dòng LED IR (`2.9 mm`) |
| 60 | `R19` | `10k` `CLIFF_FL` | `R_0805_2012Metric` | `(-35.50, +1.30)` | `(64.50, 98.70)` | `0°` | Tải phototransistor (hốc `6.9 mm`) |
| 61 | `R20` | `10k` `CLIFF_RL` | `R_0805_2012Metric` | `(-35.50, -0.80)` | `(64.50, 100.80)` | `0°` | Tải phototransistor (hốc `6.9 mm`) |
| 62 | `R21` | `10k` `CLIFF_FR` | `R_0805_2012Metric` | `(-35.50, -2.90)` | `(64.50, 102.90)` | `0°` | Tải phototransistor (hốc `6.9 mm`) |
| 63 | `R22` | `10k` `CLIFF_RR` | `R_0805_2012Metric` | `(-35.50, -5.00)` | `(64.50, 105.00)` | `0°` | Tải phototransistor (hốc `6.9 mm`) |
| 64 | `R23` | `100k` `PMOS_G PU` | `R_0805_2012Metric` | `(-22.00, -4.65)` | `(78.00, 104.65)` | `0°` | Kéo lên `+VBAT_IN` sát `Q3` (`2.9 mm`) |
| 65 | `R24` | `10k` `Q3_C → G` | `R_0805_2012Metric` | `(-25.80, +4.30)` | `(74.20, 95.70)` | `0°` | Hạn dòng xả Gate `Q2` (`2.9 mm`) |
| 66 | `R25` | `10k` `SW_EN → Q3_B` | `R_0805_2012Metric` | `(-22.00, +4.30)` | `(78.00, 95.70)` | `0°` | Hạn dòng Base `Q3` (`2.9 mm`) |
| 67 | `R26` | `100k` `Q3_B PD` | `R_0805_2012Metric` | `(-26.20, +1.60)` | `(73.80, 98.40)` | `0°` | Pull-down `Q3_B` (`2.9 mm`) |
| 68 | `R27` | `10k` `CHG_5V → Q4_B` | `R_0805_2012Metric` | `(-22.00, +6.40)` | `(78.00, 93.60)` | `0°` | Hạn dòng Base `Q4` (`2.9 mm`) |
| 69 | `R28` | `10k` `Q4_B PD` | `R_0805_2012Metric` | `(-25.80, +6.40)` | `(74.20, 93.60)` | `0°` | Chống nhiễu rò `TP4056` (`2.9 mm`) |
| 70 | `TP1` | `GND` | `TestPoint_Pad_D1.5mm` | `(+9.00, -16.45)` | `(109.00, 116.45)` | `0°` | Giữa `H2/H3`, dễ kẹp que đo đen Cổng 3 |
| 71 | `TP2` | `+5V_BOARD` | `TestPoint_Pad_D1.5mm` | `(-35.50, +10.90)` | `(64.50, 89.10)` | `0°` | Sát `C14` (sau `D1`) |
| 72 | `TP3` | `+3V3_LOGIC` | `TestPoint_Pad_D1.5mm` | `(+13.20, +16.45)` | `(113.20, 83.55)` | `0°` | Sát `C10/C7` (`Y=+16.45`, ngoài RF!) |
| 73 | `TP4` | `+VBAT` | `TestPoint_Pad_D1.5mm` | `(+17.50, -16.45)` | `(117.50, 116.45)` | `0°` | Nhánh trước `-Y`, sạch `H3` (`+4.64 mm`) |
| 74 | `TP5` | `+5V_ACT` | `TestPoint_Pad_D1.5mm` | `(-33.20, -9.90)` | `(66.80, 109.90)` | `0°` | Sát `C15/C2` (hốc Zone B) |

---

## 5. Bộ luật Net Classes, DFM JLCPCB & Checklist Nghiệm thu Cứng

### 5.1 Bộ luật Net Classes & Ràng buộc DFM (JLCPCB 4 Lớp `JLC04121H-7628`, `1.20 mm`)

| Net Class | Danh sách Net | Bề rộng Min / Target | Clearance | Via (`D / Drill`) | Số Via tối thiểu khi chuyển lớp |
|---|---|---:|---:|---|---:|
| **`PWR_HEAVY`** | `+VBAT_IN`, `+VBAT`, `+5V_ACT` | **`0.80 mm`** / `1.00–1.20 mm` (`B.Cu 1oz`) + Pour `≥ 3.0 mm` (`In2.Cu`) | `0.25 mm` | `0.80 / 0.40 mm` (hoặc `0.60 / 0.30 mm`) | **`≥ 3–4 via`** (`≥ 2 via` với `0.8/0.4`) |
| **`PWR_LOGIC`** | `+5V_LOGIC`, `+5V_BOARD`, `+3V3_LOGIC` | **`0.80 mm`** (`5V`) / **`0.50 mm`** (`3V3`) + Pour `≥ 2.0 mm` (`In2.Cu`) | `0.20 mm` | `0.60 / 0.30 mm` | **`≥ 2 via`** |
| **`MOTOR_PHASE`** | `MOT_L_A`, `MOT_L_B`, `MOT_R_A`, `MOT_R_B` | **`0.60 mm`** / `0.80 mm` (`B.Cu 1oz`, đỉnh `0.75 A`) | `0.25 mm` | `0.60 / 0.30 mm` | **`≥ 2 via`** (ưu tiên chạy 100% trên `B.Cu`, 0 via!) |
| **`GND`** | `GND` | **Solid Plane `In1.Cu`** + Pour `F.Cu/B.Cu` | `0.20 mm` | `0.60 / 0.30 mm` | `≥ 2 via` (`U1.40`), `≥ 4 via` (`C1, C2, J1..J4`) |
| **`HIGH_SPEED`** | `LCD_SCLK`, `LCD_MOSI`, `I2S_BCLK`, `I2S_LRCLK`, `I2S_DOUT`, `I2C_SDA`, `I2C_SCL` | `0.25 mm` (chạy trên `F.Cu` sát `In1.Cu Solid GND`, `≤ 2 via/net`) | `0.25 mm` (cách nhau `≥ 2W` tránh crosstalk) | `0.50 / 0.30 mm` | `≤ 2 via` (kèm 1 GND return via sát cạnh!) |
| **`SIGNAL`** | `VBAT_SENSE`, `CLIFF_xx`, `MOT_*_IN*`, `DRV_nSLEEP`, `SRV_*`, `IR_*`, `SW_EN`, `CHG_5V`, `PMOS_G`, `Q3_*`, `Q4_*`, `LED_PWR_A` | `0.25 mm` (`0.30 mm` cho `IR_A_xx/IR_SW`) | `0.20 mm` | `0.50 / 0.30 mm` | `1 via` |

**Ràng buộc DFM JLCPCB Bắt buộc (Vượt biên chuẩn JLCPCB 4-layer để đạt 100% yield, 0 lỗi hàn tay):**
- Copper-to-Edge (`Edge.Cuts`): **`≥ 0.30 mm`** (đường đồng & pour lùi `0.35 mm` vào trong).
- Copper-to-Hole (NPTH `H1..H3`): `≥ 0.40 mm` (`Ø3.00` inner, `Ø4.00` `F.Cu`, `Ø5.20` `B.Cu`).
- Min Track / Min Spacing toàn mạch: **`0.20 mm / 0.20 mm`** (chỉ cho phép neck-down cục bộ `0.35–0.40 mm` trong bán kính `1.2 mm` quanh pad pitch `1.00 mm` của `JST-SH` `J8/J9B/J10` — **tuyệt đối CẤM neck-down dọc tuyến đường nguồn chính!**).
- Annular ring THT mặt ngoài (`F.Cu/B.Cu`): **`≥ 0.30 mm`** (`U1` 40/40 pad `Ø1.60/1.00`, `C1` `Ø1.60/0.80`, `J1/J6/J7` `1.20×1.75 / 0.75`).
- Solder mask bridge: `≥ 0.10 mm`; Silkscreen min line `0.15 mm`, min text height `0.80 mm`, **0 chồng silk lên pad hàn** (`silk_over_copper` = 0).
- Finish: **Lead-Free HASL** hoặc **ENIG** (khuyến nghị ENIG nếu ngân sách cho phép để pad `SH 1.0 mm` phẳng tuyệt đối khi hàn tay), màu **Solder Mask Xanh lá**, dày **`1.20 mm`**.

### 5.2 Checklist Nghiệm thu Cứng (100% PASS Mới Được Xuất Gerber)
1. **Schematic & Netlist Sync:** Đúng **81 symbol** (`74` on-board + `7` off-board `on_board=no`), `kicad-cli sch erc` = **`0 errors, 0 warnings`**, 100% chân `U1` khớp `SPEC_01` §2 (21 chân `NC` không nối đồng).
2. **DRC Tuyệt đối:** `kicad-cli pcb drc --refill-zones --severity-all` = **`0 errors, 0 warnings, 0 unrouted`**.
3. **Kiểm định Nguồn & RF tự động:** Script kiểm tra `.kicad_pcb` xác nhận:
   - `0 đoạn` thuộc `+VBAT_IN / +VBAT / +5V_ACT / +5V_LOGIC / +5V_BOARD` bị bóp `< 0.80 mm` ngoài vùng neck-down `1.2 mm` tại pad `SH`.
   - `0 đoạn / 0 via / 0 pad / 0 copper` xâm phạm `RF Keepout (X ∈ [10.0, 24.0], Y ∈ [-13.9, +13.9])` trên cả 4 lớp.
   - Đúng `1 zone GND` duy nhất trên mỗi lớp `F.Cu / In1.Cu / B.Cu`, `island_removal_mode = 1 (Always)`, `thermal_relief` áp dụng cho cả SMD & THT.
4. **Kiểm định Chống Lật Gương Trực quan:** Xuất render 3D `pcb_3d_top.png` & `pcb_3d_bottom.png`, đối chiếu từng ký tự trên `J2, J3, J4, J5, J12, J15, J1, C1, C2, C3, C7, C14, D1, U1` khớp 100% Bảng §2.2–§2.4.
5. **Kiểm định 3D STEP Clash (`cad/src/carrier_fit.py`):** Xuất `mainboard.step --user-origin 100x100mm`, chạy `carrier_fit.py` đạt **`PASS — 0 clashes (0.000 mm³)`** với toàn bộ `tub`, `module_tray`, `motor_L`, `motor_R`, `drv8833`, `bmi160`, `esp32`, `battery`, `upper_tray`, `body_shell`.
6. **Ghi chú Đồng bộ CAD (READ-ONLY — KHÔNG sửa `cad/` ở phiên này):** Lưu lại 5 mục kỹ thuật đồng bộ sau khi chốt PCB (`C-01` `lift_frame`, `C-02` vít & gá `upper_tray`/`TP4056`/`SS-12D06G5`, `C-05` `esp_front_stop` sau Cổng 1 thước kẹp, `M-04` rãnh dây cổ `+35°`, `M-05` vách mỏng) để cập nhật trong phiên CAD riêng.
