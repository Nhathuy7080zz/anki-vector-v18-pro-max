# SPEC_02 — Bản vẽ Thi công PCB (Execution Blueprint cho KiCad / `Konnect-EDA`)

> **Dự án:** Desktop Companion Robot — `Vector v18 Pro Max` (`ESP32-S3-WROOM-1-N16R8 CAM`)
> **Phiên bản:** `v1.0-FINAL` (**FROZEN — DUAL SIGN-OFF APPROVED**)
> **Trạng thái:** **ĐÃ ĐÓNG BĂNG (`DUAL SIGN-OFF`)** — `Pragmatist`: **`SIGN-OFF`** | `Hardcore-Auditor`: **`SIGN-OFF`** (`0 CRITICAL, 0 MAJOR, 0 ESCALATION`)
> **Khóa cứng đầu vào:** [`SPEC_01_BOM_SCHEMATIC.md`](file:///c:/Users/nhath/Documents/Project/Anki%20Vector%20v18%20Pro%20Max/unified_plan/SPEC_01_BOM_SCHEMATIC.md) (**đúng 74/74 footprint on-board**), [`cad/dimensions.json`](file:///c:/Users/nhath/Documents/Project/Anki%20Vector%20v18%20Pro%20Max/cad/dimensions.json), đã xác minh toán học **0 lỗi (`0 error(s)`)** bằng [`verify_placement.py`](file:///c:/Users/nhath/Documents/Project/Anki%20Vector%20v18%20Pro%20Max/unified_plan/verify_placement.py) trên thư viện `.kicad_mod` KiCad 10 thật (đã bổ sung kiểm tra `fab` mặt `B.Cu` vs 40 pad THT `U1` và tất cả pad THT xuyên mặt `≥ 0.20 mm`).
> **Mục tiêu:** Bản chỉ dẫn thi công đóng băng từng bước để 1 Agent duy nhất mở KiCad qua `Konnect-EDA` vẽ chuẩn ngay từ phát đầu — `ERC = 0`, `DRC = 0`, `Unrouted = 0`, `STEP clash = 0.000 mm³`.

> [!NOTE]
> **Mục `ESCALATION` (Điểm bất đồng chờ Người dùng tự quyết định):** **KHÔNG CÓ (`0` mục bất đồng)** — cả `Pragmatist` và `Hardcore-Auditor` đã đồng thuận tuyệt đối và cùng ký `SIGN-OFF` cho `SPEC_02_PCB_BLUEPRINT.md`.

---

## 1. Hình học `Edge.Cuts`, Lỗ bắt vít `H1..H3` & Đối chiếu Cổng Mặt sau

### 1.1. Hệ quy chiếu & Biến đổi Tọa độ PCB ↔ 3D CAD
- **Hệ trục 3D CAD (`cad/dimensions.json`):** `X` tiến (mặt robot), `Y` trái robot, `Z` lên (`Z = 0` mặt bàn).
- **Quy đổi sang KiCad PCB (khóa `user-origin = 100.00, 100.00 mm`, xuất STEP với `--user-origin 100x100mm`):**
  $$X_{\text{PCB}} = 100.00 + X_{\text{CAD}}, \qquad Y_{\text{PCB}} = 100.00 - Y_{\text{CAD}}$$
- **Bao hình tổng thể:** **`74.700 × 37.800 mm`**, dày **`1.200 mm`** (`X_CAD ∈ [-41.200, +33.500]`, `Y_CAD ∈ [-18.900, +18.900]`, mặt đáy `Z_bottom = 19.70 mm`, mặt trên `Z_top = 20.90 mm`).

### 1.2. Bảng 18 Primitives Khóa cứng `Edge.Cuts` (`Δ = 0.000 mm` so với 3D CAD)

| # | Kiểu | Tọa độ CAD `(X, Y)` [mm] | Tọa độ KiCad `(X, Y)` [mm] | Ghi chú cơ khí |
|---:|---|---|---|---|
| 01 | `gr_line` | `(-41.200, -13.980) → (-41.200, +13.980)` | `(58.800, 113.980) → (58.800, 86.020)` | Mép sau board (cách vách sau thùng `0.60 mm`) |
| 02 | `gr_arc` | `(-41.200, -13.980) ~ (-38.8165, -14.3969) → (-37.459, -16.400)` | `(58.800, 113.980) ~ (61.1835, 114.3969) → (62.541, 116.400)` | Hốc trụ góc sau-phải `(-40.5, -17.0) R=3.10` |
| 03 | `gr_arc` | `(-37.459, +16.400) ~ (-38.8165, +14.3969) → (-41.200, +13.980)` | `(62.541, 83.600) ~ (61.1835, 85.6031) → (58.800, 86.020)` | Hốc trụ góc sau-trái `(-40.5, +17.0) R=3.10` |
| 04 | `gr_line` | `(-37.459, +16.400) → (-35.650, +16.400)` | `(62.541, 83.600) → (64.350, 83.600)` | Đáy khe dây cliff `+Y` |
| 05 | `gr_line` | `(-35.650, -16.400) → (-37.459, -16.400)` | `(64.350, 116.400) → (62.541, 116.400)` | Đáy khe dây cliff `-Y` |
| 06 | `gr_arc` | `(-35.650, -16.400) ~ (-34.7661, -16.7661) → (-34.400, -17.650)` | `(64.350, 116.400) ~ (65.2339, 116.7661) → (65.600, 117.650)` | Bo góc khe cliff `-Y` (`R=1.25`) |
| 07 | `gr_line` | `(-34.400, +18.900) → (+33.500, +18.900)` | `(65.600, 81.100) → (133.500, 81.100)` | Cạnh trái `+Y` (cách vách trong thùng `0.30 mm`) |
| 08 | `gr_arc` | `(-34.400, +17.650) ~ (-34.7661, +16.7661) → (-35.650, +16.400)` | `(65.600, 82.350) ~ (65.2339, 83.2339) → (64.350, 83.600)` | Bo góc khe cliff `+Y` (`R=1.25`) |
| 09 | `gr_line` | `(-34.400, +17.650) → (-34.400, +18.900)` | `(65.600, 82.350) → (65.600, 81.100)` | Cạnh trước khe cliff `+Y` |
| 10 | `gr_line` | `(-34.400, -18.900) → (-34.400, -17.650)` | `(65.600, 118.900) → (65.600, 117.650)` | Cạnh trước khe cliff `-Y` |
| 11 | `gr_line` | `(+10.500, +14.000) → (+10.500, -14.000)` | `(110.500, 86.000) → (110.500, 114.000)` | Đáy khoét chữ U tránh ăng-ten ESP32-S3 |
| 12 | `gr_line` | `(+10.500, -14.000) → (+21.000, -14.000)` | `(110.500, 114.000) → (121.000, 114.000)` | Cạnh trong nhánh trước `-Y` |
| 13 | `gr_line` | `(+21.000, -14.000) → (+21.000, -18.900)` | `(121.000, 114.000) → (121.000, 118.900)` | Đầu nhánh trước `-Y` (cách `motor_R` `0.675 mm`) |
| 14 | `gr_line` | `(+21.000, -18.900) → (-34.400, -18.900)` | `(121.000, 118.900) → (65.600, 118.900)` | Cạnh phải `-Y` |
| 15 | `gr_line` | `(+24.000, +14.000) → (+10.500, +14.000)` | `(124.000, 86.000) → (110.500, 86.000)` | Cạnh trong nhánh trước `+Y` |
| 16 | `gr_line` | `(+24.000, +9.800) → (+24.000, +14.000)` | `(124.000, 90.200) → (124.000, 86.000)` | Bậc mở rộng Zone F cho `C1` |
| 17 | `gr_line` | `(+33.500, +18.900) → (+33.500, +9.800)` | `(133.500, 81.100) → (133.500, 90.200)` | Đầu mũi nhánh trước `+Y` |
| 18 | `gr_line` | `(+33.500, +9.800) → (+24.000, +9.800)` | `(133.500, 90.200) → (124.000, 90.200)` | Cạnh dưới Zone F (cách `motor_end_stop` `+1.20 mm`) |

### 1.3. Bảng 3 Lỗ bắt vít M2 (`H1..H3`) & Đối chiếu Thẳng hàng 4 Cổng Mặt sau

| Phần tử | Tọa độ CAD `(X, Y, Z)` [mm] | Tọa độ KiCad `(X, Y)` [mm] | Kích thước & Keepout bắt buộc | Sai lệch vs `cad/dimensions.json` |
|---|---|---|---|---|
| **`H1`** (Lỗ M2 NPTH) | `(-1.350, +16.450, 19.7..20.9)` | `(98.650, 83.550)` | Drill `Ø2.20` NPTH (0 nối GND); `F.Cu` keepout `R=2.10` (đầu ốc M2 `Ø3.8`); `B.Cu` keepout `R=2.80` (trụ đỡ `Ø5.0`); `In1/In2` anti-pad `Ø3.00` | **`Δ = 0.000 mm`** |
| **`H2`** (Lỗ M2 NPTH) | `(+5.100, -16.450, 19.7..20.9)` | `(105.100, 116.450)` | Như trên | **`Δ = 0.000 mm`** |
| **`H3`** (Lỗ M2 NPTH) | `(+12.860, -16.450, 19.7..20.9)` | `(112.860, 116.450)` | Như trên | **`Δ = 0.000 mm`** |
| **ESP32 USB-C #1 (COM)** | `X_mặt = -41.50, Y = -7.00, Z = 26.60` | Khóa qua `U1 (-15.18, 0.00)` | Khung `9.6×3.8`, bậc phích `12.95×7.1`; header đực `2.5 mm` → `Z_ESP_bot = 23.40` | **`Δ = 0.000 mm`** *(phụ thuộc Cổng 1 thước kẹp!)* |
| **ESP32 USB-C #2 (Native)** | `X_mặt = -41.50, Y = +7.00, Z = 26.60` | Khóa qua `U1 (-15.18, 0.00)` | Đối xứng qua `Y = 0` | **`Δ = 0.000 mm`** |
| **TP4056 USB-C (Sạc)** | `X_mặt = -41.40, Y = -12.70, Z = 42.50` | Off-board (`upper_tray`) | Nối `J1 (F.Cu)` & `J15.2 (B.Cu)` | Độc lập carrier |
| **SS-12D06G5 (Công tắc)** | `X_mặt = -41.00, Y = +4.00, Z = 41.80` | Off-board (`body_shell`) | Khe `5.2×2.6`; nối `J15.1 (B.Cu)` | Độc lập carrier |

> [!IMPORTANT]
> **Ghi chú Đồng bộ 3D CAD (CAD Companion Notes — KHÔNG sửa `cad/` ở phiên này, cần làm trước khi in 3D cuối):**
> 1. **Cổng 1 NO-GO (`C-05`):** Đo thước kẹp board `ESP32-S3-CAM` thật (`58.2 mm` bản ngắn vs `65.5 mm` bản dài lệch đuôi USB-C `+9.6 mm`) và khoảng cách 2 hàng chân `25.40 mm` trước khi xuất Gerber!
> 2. **Các mục thuộc `cad/` cần cập nhật khi in vỏ (từ `docs/07`):** `C-01` (tách chốt phải `lift_frame` khỏi liền khối chữ U), `C-02` (đổi bắt vít `upper_tray` từ dưới lên + thêm gá chặn `TP4056` & `SS-12D06G5`), `C-05` (dời `esp_front_stop` về `X ≈ 10.4..11.4`), `M-04` (nới `body.fpc_slot.x` sang `[17.5, 30.0]` bo mép `R ≥ 1.5`), `M-05` (tăng độ dày thành mỏng `0.6–1.2 mm` lên `≥ 1.8 mm`, và tùy chọn nới `module_tray.corner_notch` về `y_min = 12.5` dù `J7` trong `SPEC_02` đã tự né dư `+0.85 mm`!).

---

## 2. Số Lớp PCB, Stackup `1.20 mm` & Bản đồ Giới hạn Chiều cao Z

### 2.1. Stackup Chốt: **4 Lớp dày `1.20 mm` chuẩn JLCPCB `JLC04121H-7628`** (`$7 / 5 pcs`)
- **Lý do kỹ thuật bắt buộc:** Do 40/40 pad `U1` khóa `Ø1.60 / drill Ø1.00 mm` (ring `0.30 mm` hàn tay), khe đồng-đồng giữa 2 chân `U1` chỉ còn `0.94 mm` → trên 2 lớp max trace qua hàng chân `U1` chỉ `0.54 mm < 0.80 mm` và mặt GND bị băm nát dưới `I2S/SPI 40MHz/ADC`. Lên **4 lớp `1.20 mm` (`JLC04121H-7628`)** chỉ thêm `$5` (~125k VNĐ) nhưng cho phép bỏ pad lớp trong không dùng (`remove_unused_layers = yes`, anti-pad `Ø1.50` → mở khe `1.04 mm/khe` đổ Power Pour nguyên mảng `3–8 mm` không bóp 1 đoạn nguồn nào!) và tạo **Solid GND Plane nguyên khối** cách `F.Cu` chỉ `0.21 mm`.
- **Cấu trúc 4 lớp & Luật Debug Thực chiến (Hòa giải Pragmatist + Auditor):**

| Lớp | Độ dày Cu | Vai trò khóa cứng | Quy tắc bắt buộc |
|---|---|---|---|
| **L1 (`F.Cu`)** | `1 oz` (`35 µm`) | Đầu nối `JST-SH/PH` (`14` fp), **100% tín hiệu cao tốc & cảm biến** (`SPI 40MHz`, `I2S`, `I2C`, `CLIFF`) + phủ `GND` phần trống | **100% đường tín hiệu chỉ đi trên `F.Cu` và `B.Cu`** (cấm chôn trace tín hiệu vào lớp trong → dễ đo/cắt/câu dây khi debug!) |
| **L2 (`In1.Cu`)** | `0.5 oz` (`17.5 µm`) | **100% SOLID GND PLANE NGUYÊN KHỐI** | **CẤM tuyệt đối đi bất kỳ track nào trên `In1.Cu`!** Chỉ khoét `RF_Keepout` và anti-pad lỗ khoan. Cách `F.Cu` `0.21 mm` (`7628` prepreg). |
| **L3 (`In2.Cu`)** | `0.5 oz` (`17.5 µm`) | **POWER POURS PHÂN VÙNG** (`+VBAT`, `+5V_ACT`, `+5V_LOGIC`, `+5V_BOARD`, `+3V3_LOGIC`, rộng `3.0–8.0 mm`) | Khe giữa 2 vùng nguồn `≥ 0.30 mm`; `remove_unused_layers = yes` trên các chân `U1` không nối nguồn; cấm đi tín hiệu. |
| **L4 (`B.Cu`)** | `1 oz` (`35 µm`) | Toàn bộ `60` linh kiện SMD/THT mặt đáy, dây công suất chính (`+VBAT_IN`, `+VBAT`, `MOT_L_A/B`, `MOT_R_A/B` `1 oz`), tín hiệu chậm + phủ `GND` phần trống | Phủ `GND` nguyên vẹn dưới trần `DRV8833`; `thermal_reliefs` trên **TẤT CẢ 4 LỚP** cho cả SMD & THT! |

*(Tổng dày `JLC04121H-7628`: `0.035 + 0.2104 + 0.0175 + 0.70 + 0.0175 + 0.2104 + 0.035 = 1.226 mm`, dung sai chuẩn JLCPCB `1.2 ± 0.12 mm` → khớp `1.20 mm` CAD.)*

### 2.2. Bản đồ Giới hạn Chiều cao Z (Đã kiểm chứng bằng `verify_placement.py` & `body_shell.step`)

| Mặt | Vùng CAD `(X, Y)` | Vật cản 3D | Giới hạn Z tối đa | Linh kiện cho phép / Trạng thái kiểm chứng |
|---|---|---|---:|---|
| **`B.Cu`** | `esp_rear_ledge`: `X ∈ [-42.5, -37.0], \|Y\| ≤ 11.8` *(+0.3 FDM)* | Gối đỡ thùng đế (`Z = 19.70`) | **`0.00 mm` (CẤM)** | **0 linh kiện** (gần nhất `R16..R21` pad ở `X ≥ -36.22` → dư `+1.08 mm` so với gối nhựa `-37.30`!). |
| **`B.Cu`** | Trụ đỡ `H1..H3`: `R = 2.80 mm` quanh 3 lỗ M2 | Trụ `Ø5.0` `module_tray` (`Z = 19.70`) | **`0.00 mm` (CẤM)** | **0 linh kiện, 0 via** (tất cả `≥ 2.95 mm`). |
| **`B.Cu`** | Trần `DRV8833`: `X ∈ [-19.0, -0.5], \|Y\| ≤ 8.0` | `DRV8833` (`Z = 19.30`) | **`0.40 mm` (CẤM LK)** | **0 linh kiện**; dán **1 lớp Kapton `0.06 mm`** lên lưng `DRV8833`. `J4/J5` đặt ngoài ở `\|Y\| = 9.95`. |
| **`B.Cu`** | Trần `BMI160`: `X ∈ [-0.3, +14.0], \|Y\| ≤ 9.0` | `BMI160` (`Z = 18.30`) | **`1.40 mm` (GIỮ TRỐNG)** | **0 linh kiện** trong `\|Y\| ≤ 9.00`; `Q2` tại `X = -2.10` (`X_max = -0.42 < -0.30`), `J12/C17A/B` tại `\|Y\| = 10.35`. |
| **`B.Cu`** | Trên `motor_L`: `X ∈ [-33.7, -21.7], Y ∈ [-5.1, +19.2]` | Vỏ `N20` (`Z = 16.80`) | **`2.90 mm`** | Chỉ `0805` (`0.6`), `SOT-23` (`1.1`), `Kemet-B` (`C3, C14` `2.1` → dư `0.80 mm`). **CẤM `C2 (3.1 mm)` & thân `J15 (2.95 mm)`!** |
| **`B.Cu`** | Trên `module_tray` (`\|Y\| ∈ [9.0, 18.9]`): `X ∈ [-19.2, +19.2]` | Mặt `module_tray` (`Z = 15.30`) | **`4.40 mm`** | **`C2 (7343, 3.10 mm)` tại `(-6.80, -16.40)` → dư `+1.30 mm`!**; `D1 (2.2)`, `C7 (2.1)`, `Q2 (1.1)`, `J2..J5/J12`, `0805`. |
| **`B.Cu`** | Hốc Zone B: `X ∈ [-36.5, -19.2], Y ∈ [-18.9, -5.2]` | Đáy thùng (`Z=6.5`) / cực `motor_L` (`Z=13.8`) | **`5.9–13.2 mm`** | **`J6 (M_L)`** (`12.0 mm`), **`J15 (SM04B, 2.95 mm)`** tại `(-22.50, -8.25, rot 90°)` mở cửa `-X` (đường băng phích `X∈[-31.1, -25.1]` trống hoàn toàn!). |
| **`B.Cu`** | Hốc Zone F: `X ∈ [+18.0, +33.5], Y ∈ [+9.8, +18.9]` | Đáy thùng (`Z=6.5`), `corner_notch` (`17.8, 13.5`), `cliff_0` (`34.175`) | **`13.20 mm`** | **`J7 (M_R)`** tại `(+20.25, +16.05)` (cách `corner_notch` `+0.50 X / +0.85 Y`, cách `MT3608` `+0.30 mm`); **`C1 (Ø8×12.5)`** Pin 1 tại `(+27.25, +14.40)` (tâm `+29.00`, cách `cliff_0` `+1.175 mm`, cách sàn `+0.70 mm`). |
| **`F.Cu`** | Dưới `ESP32-S3-CAM`: `X ∈ [-40.5, +10.5], \|Y\| ≤ 13.9` | Đáy ESP32 trừ keepout (`Z = 22.00`) | **`1.10 mm` (CẤM LK)** | Chỉ 2 hàng header `U1` (`2.50 mm` khớp CAD); **0 linh kiện, 0 tên cổng silkscreen**. |
| **`F.Cu`** | Dải mép dưới Pin `603450`: `X ∈ [-39.7, -5.7], \|Y\| ∈ [14.2, 18.9]` | Đáy Pin (`Z = 31.30`) | **`10.40 mm`** | `J10, J13, J11, J14, J9A, J9B` (`JST-SH` đứng + dây `8.5 mm` → dư **`+1.90 mm`**). |
| **`F.Cu`** | Vùng dưới `upper_tray`: `X ∈ [-5.7, +6.5], \|Y\| ∈ [14.2, 18.9]` | Đáy `upper_tray` (`Z = 38.10`, đo trực tiếp từ `body_shell.step`) | **`17.20 mm`** | **`J8 (SH 3P)`** (`8.5 mm` → dư **`+8.70 mm`**, sửa `C-04`!); **`J1 (PH 2P)`** (`11.5 mm` → dư **`+5.70 mm`**, sửa `AGY-01`!). |
| **`F.Cu`** | Dưới `deck` trước: `X > +6.5, \|Y\| ∈ [14.2, 18.9]` | Trần trong `deck` (`Z = 28.30`, đo từ `body_shell.step`) | **`7.40 mm`** | Chỉ `D2 (0.8)`, `R1 (0.6)`, đầu vít `H3 (2.0)`, chân cắt ngắn `J7/C1 (≤ 1.2 mm)`. **CẤM đặt đầu nối đứng ở `X > +6.5`!** |

---

## 3. Bảng Placement Chi tiết Toàn bộ 74/74 Footprint (Đã xác minh `0 error(s)`)

### 3.1. Mặt Trên `F.Cu` (`14` Footprint)

| # | Designator | Linh kiện | Mặt | Tọa độ CAD `(X, Y)` mm | Tọa độ KiCad `(X, Y)` mm | Góc | Hướng cắm / Chân 1 | Lưu ý chống lật gương & Khe Z |
|---:|---|---|---|---:|---:|---:|---|---|
| 1 | `U1` | ESP32-S3-CAM `2×20P` | `F.Cu` | `(-15.18, 0.00)` | `(84.82, 100.00)` | `0°` | Cắm `+Z`; Pin 1 `(+8.95, +12.70)` | 40/40 pad `Ø1.60/1.00` mặt ngoài; cắt chân `B.Cu ≤ 1.5 mm` |
| 2 | `H1` | Lỗ M2 NPTH #1 | `F.Cu` | `(-1.35, +16.45)` | `(98.65, 83.55)` | `0°` | Vít M2×6 từ `+Z` | `Δ = 0.000 mm`; keepout `F:R2.1 / B:R2.8` |
| 3 | `H2` | Lỗ M2 NPTH #2 | `F.Cu` | `(+5.10, -16.45)` | `(105.10, 116.45)` | `0°` | Vít M2×6 từ `+Z` | `Δ = 0.000 mm`; keepout `F:R2.1 / B:R2.8` |
| 4 | `H3` | Lỗ M2 NPTH #3 | `F.Cu` | `(+12.86, -16.45)` | `(112.86, 116.45)` | `0°` | Vít M2×6 từ `+Z` | `Δ = 0.000 mm`; keepout `F:R2.1 / B:R2.8` |
| 5 | `J10` | `SPK` (SH 5P đứng) | `F.Cu` | `(-29.95, +16.45)` | `(70.05, 83.55)` | `0°` | Cắm `+Z`; Pin 1 trái (`-X`) | Dưới Pin (`10.4`, dư `1.9 mm`); duy nhất 5P |
| 6 | `J13` | `CLIFF_L` (SH 6P đứng) | `F.Cu` | `(-20.55, +16.45)` | `(79.45, 83.55)` | `0°` | Cắm `+Z`; Pin 1 trái (`-X`) | Dưới Pin (`10.4`, dư `1.9 mm`) |
| 7 | `J11` | `ADS1115` (SH 8P đứng) | `F.Cu` | `(-9.65, +16.45)` | `(90.35, 83.55)` | `0°` | Cắm `+Z`; Pin 1 trái (`-X`) | Dưới Pin (`10.4`); cách `H1` `+0.25 mm` CrtYd |
| 8 | `J8` | `SRV_LIFT` (SH 3P đứng) | `F.Cu` | `(+4.20, +16.45)` | `(104.20, 83.55)` | `0°` | Cắm `+Z`; Pin 1 trái (`1=S,2=+,3=-`) | Dưới `upper_tray` (`17.2`, dư **`8.7 mm`**); in rõ `S + -` |
| 9 | `J14` | `CLIFF_R` (SH 6P đứng) | `F.Cu` | `(-25.00, -16.45)` | `(75.00, 116.45)` | `180°` | Cắm `+Z`; Pin 1 phải (`+X`) | Dưới Pin (`10.4`); cách `J6.Pin2` `+0.35 mm` pad |
| 10 | `J9A` | `HEAD_3V3` (SH 7P đứng) | `F.Cu` | `(-15.20, -16.45)` | `(84.80, 116.45)` | `180°` | Cắm `+Z`; Pin 1 phải (`+X`) | Duy nhất 7P (Pokayoke); thuần 3.3V đi hông cổ `-Y` |
| 11 | `J9B` | `HEAD_SRV` (SH 3P đứng) | `F.Cu` | `(-6.90, -16.45)` | `(93.10, 116.45)` | `180°` | Cắm `+Z`; Pin 1 phải (`1=S,2=+,3=-`) | Đồng chuẩn `J8`; đi hông cổ `-Y`; in rõ `S + -` |
| 12 | `J1` | `PWR_IN` (PH 2P đứng) | `F.Cu` | `(-1.45, -16.05)` | `(98.55, 116.05)` | `0°` | Cắm `+Z`; Pin 1 `(-1.45)=+`, Pin 2 `(+0.55)=-` | Dưới `upper_tray` (`17.2`, dư **`5.7 mm`**); sạch `U1` & `H2`; in đậm `+ / -` 2 mặt; **cắt chân THT mặt `B.Cu ≤ 1.2 mm`** (cạnh `C2`) |
| 13 | `D2` | LED Đỏ `0805` (`+3V3`) | `F.Cu` | `(+8.98, -17.35)` | `(108.98, 117.35)` | `0°` | `1(K:GND)` ở `+8.04`, `2(A)` ở `+9.92` | Lộ ngoài ESP32 (`7.4 mm`); vạch `K` bên trái |
| 14 | `R1` | `1k` `0805` (LED `D2`) | `F.Cu` | `(+8.98, -15.35)` | `(108.98, 115.35)` | `0°` | Ngang cạnh `D2` | Sát `D2` (`7.4 mm`) |

### 3.2. Mặt Dưới `B.Cu` (`60` Footprint)

| # | Designator | Linh kiện | Mặt | Tọa độ CAD `(X, Y)` mm | Tọa độ KiCad `(X, Y)` mm | Góc | Hướng cắm / Chân 1 | Lưu ý chống lật gương & Khe Z |
|---:|---|---|---|---:|---:|---:|---|---|
| 15 | `J6` | `M_L` (PH 2P đứng) | `B.Cu` | `(-32.35, -16.90)` | `(67.65, 116.90)` | `0°` | Cắm `-Z`; Pin 1 `(-32.35)`, Pin 2 `(-30.35)` | Zone B (`13.2 mm`); **cách pad THT `U1.36/37` `+0.600 mm`**, cách mép board `+0.30 mm`; cắt chân `F.Cu ≤ 1.2 mm` |
| 16 | `J7` | `M_R` (PH 2P đứng) | `B.Cu` | `(+20.25, +16.05)` | `(120.25, 83.95)` | `0°` | Cắm `-Z`; Pin 1 `(+20.25)`, Pin 2 `(+22.25)` | Zone F (`13.2 mm`); cách `corner_notch` `+0.50 X / +0.85 Y` (sửa `C-04`) |
| 17 | `C1` | `470µF 16V` THT (`Ø8×12.5`) | `B.Cu` | `(+27.25, +14.40)` | `(127.25, 85.60)` | `0°` | Pin 1 (`+`) tại `(+27.25)`, Pin 2 (`-`) `(+30.75)` | **Tâm trụ `(+29.00, +14.40)`**; cách `cliff_0` `+1.175 mm`, sàn `+0.70 mm` |
| 18 | `J15` | `PWR_CTRL` (SH 4P ngang) | `B.Cu` | `(-22.50, -8.25)` | `(77.50, 108.25)` | `90°` | **Miệng mở `-X` (`X=-25.07`)**; Pin `1..4` ở `X=-20.50` | Đường băng phích `X∈[-31.1, -25.1]` trống `100%`; sạch `U1` (`+0.25`) & `motor_L` (`+0.15` Y / `+2.95` Z) |
| 19 | `J2` | `MT3608_ACT` (WirePad 1×4) | `B.Cu` | `(-22.20, -16.45)` | `(77.80, 116.45)` | `0°` | Pin `1..4` tăng theo `+X` (`-22.20..-14.58`) | Khay `4.4 mm`; đọc mặt đáy TRÁI→PHẢI: **`G  5A  G  B+`** |
| 20 | `J3` | `MT3608_LOGIC` (WirePad 1×4) | `B.Cu` | `(-21.85, +16.45)` | `(78.15, 83.55)` | `0°` | Pin `1..4` tăng theo `+X` (`-21.85..-14.23`) | Khay `4.4 mm`; đọc mặt đáy TRÁI→PHẢI: **`G  5L  G  B+`** |
| 21 | `J4` | `DRV_PWR` (WirePad 1×6) | `B.Cu` | `(-17.90, -9.95)` | `(82.10, 109.95)` | `0°` | Pin `1..6` tăng theo `+X` (`-17.90..-5.20`) | Ngoài trần DRV (`+0.65 mm`); đọc mặt đáy: **`RB  RA  LB  LA  G  VM`** |
| 22 | `J5` | `DRV_CTRL` (WirePad 1×5) | `B.Cu` | `(-18.20, +9.95)` | `(81.80, 90.05)` | `0°` | Pin `1..5` tăng theo `+X` (`-18.20..-8.04`) | Tách `19.9 mm` khỏi `J4`; đọc mặt đáy: **`SLP  IN4  IN3  IN2  IN1`** |
| 23 | `J12` | `GY-BMI160` (WirePad 1×4) | `B.Cu` | `(+0.85, +10.35)` | `(100.85, 89.65)` | `0°` | Pin `1..4` tăng theo `+X` (`+0.85..+8.47`) | Sát `U1.3/4` I2C, `X_max=9.17<9.5`; đọc mặt đáy: **`SDA  SCL  G  3V3`** |
| 24 | `C2` | `470µF 16V` SMD7343 (`+5V_ACT`) | `B.Cu` | `(-6.80, -16.40)` | `(93.20, 116.40)` | `0°` | **Pin 1 (`+`, vạch đậm)** tại `(-9.92, -16.40)` | Trên `module_tray` (`4.40 mm` → **dư `+1.30 mm`**); in dấu `+` đậm |
| 25 | `C3` | `100µF 10V` Kemet-B (`+5V_LGC`) | `B.Cu` | `(-26.75, +16.45)` | `(73.25, 83.55)` | `0°` | **Pin 1 (`+`, vạch đậm)** tại `(-28.29, +16.45)` | Trên `motor_L` (`2.9 mm`, cao `2.1` → dư `+0.80 mm`); in dấu `+` đậm |
| 26 | `C14` | `100µF 10V` Kemet-B (`+5V_BRD`) | `B.Cu` | `(-33.60, +9.70)` | `(66.40, 90.30)` | `0°` | **Pin 1 (`+`, vạch đậm)** tại `(-35.14, +9.70)` | Hốc sau `motor_L` (`2.9–6.9 mm`); sạch `ledge` `+1.86 mm`; in `+` đậm |
| 27 | `C7` | `100µF 10V` Kemet-B (`+3V3`) | `B.Cu` | `(+6.05, +16.45)` | `(106.05, 83.55)` | `0°` | **Pin 1 (`+`, vạch đậm)** tại `(+4.51, +16.45)` | Trên khay (`4.4 mm` → dư `+2.30 mm`); sát `U1.1`; in `+` đậm |
| 28 | `D1` | `SS14` SMA Schottky | `B.Cu` | `(-9.70, +16.45)` | `(90.30, 83.55)` | `0°` | **`1(K: +5V_BRD)` tại `(-11.70)`**, `2(A)` `(-7.70)` | Trên khay (`4.4 mm` → dư `+2.20 mm`); in rõ `K |◄` |
| 29 | `Q2` | `AO3401A` P-MOS (`SOT-23`) | `B.Cu` | `(-2.10, -9.95)` | `(97.90, 109.95)` | `0°` | `1=G, 2=S(+VBAT_IN), 3=D(+VBAT)` | Thẳng hàng `J4`; **thân cách pad `U1.25` `+0.500 mm`**, cách `DRV8833` `+0.500 mm`, sạch `BMI160` (`X_max=-0.425<-0.30`) |
| 30 | `Q3` | `MMBT2222A` Gate Drv | `B.Cu` | `(-22.90, -1.80)` | `(77.10, 101.80)` | `0°` | `1=B, 2=E(GND), 3=C` | Trên `motor_L` (`2.9 mm`, cao `1.1` → dư `1.8 mm`), sát `J15` |
| 31 | `Q4` | `MMBT2222A` Chg-Inh | `B.Cu` | `(-22.90, +2.40)` | `(77.10, 97.60)` | `0°` | `1=B, 2=E(GND), 3=C` | Như trên, ngay cạnh `Q3` |
| 32 | `Q1` | `MMBT2222A` IR Switch | `B.Cu` | `(-27.40, -1.80)` | `(72.60, 101.80)` | `0°` | `1=B, 2=E(GND), 3=C(IR_SW)` | Trên `motor_L` (dư `1.8 mm`), sát cụm `R12/R13/R15..R18` |
| 33 | `C17A` | `100nF` Miller Soft-Start #1 | `B.Cu` | `(+1.60, -10.35)` | `(101.60, 110.35)` | `0°` | `PMOS_G ↔ +VBAT` | Kẹp sát `Q2` (`4.4 mm`), ngoài biên `BMI160` (`+0.65 mm`) |
| 34 | `C17B` | `100nF` Miller Soft-Start #2 | `B.Cu` | `(+5.40, -10.35)` | `(105.40, 110.35)` | `0°` | `PMOS_G ↔ +VBAT` | Song song `C17A` (`200 nF` tổng), sạch RF (`X_max=6.82<9.5`) |
| 35 | `C8` | `100nF` (`+VBAT`) | `B.Cu` | `(-25.80, -16.45)` | `(74.20, 116.45)` | `90°` | `+VBAT ↔ GND` | Zone B (`13.2 mm`), gần `J2.1`/`J4.1` |
| 36 | `C15` | `100nF` (`+5V_ACT`) | `B.Cu` | `(-12.40, -16.45)` | `(87.60, 116.45)` | `90°` | `+5V_ACT ↔ GND` | Kẹp giữa `J2.3` và `C2` (`4.4 mm`) |
| 37 | `C16` | `100nF` (`+5V_LOGIC`) | `B.Cu` | `(-30.50, +16.45)` | `(69.50, 83.55)` | `90°` | `+5V_LOGIC ↔ GND` | Sát `C3` & `J3` (`2.9 mm`) |
| 38 | `C11` | `100nF` (`+5V_BOARD`) | `B.Cu` | `(-33.60, +6.50)` | `(66.40, 93.50)` | `0°` | `+5V_BOARD ↔ GND` | Sát `C14` & `U1.20` (`2.9–6.9 mm`) |
| 39 | `C10` | `100nF` (`+3V3`) | `B.Cu` | `(+9.55, +16.45)` | `(109.55, 83.55)` | `90°` | `+3V3_LOGIC ↔ GND` | Sát `U1.1` & `C7`, ngoài RF (`Y > 14.5`) |
| 40 | `C12` | `100nF` (`+3V3`) | `B.Cu` | `(+11.60, +16.45)` | `(111.60, 83.55)` | `90°` | `+3V3_LOGIC ↔ GND` | Nhánh `+3V3` cho `J12/J9A`, ngoài RF (`Y > 14.5`) |
| 41 | `C13` | `100nF` (`+3V3`) | `B.Cu` | `(-26.00, +10.35)` | `(74.00, 89.65)` | `0°` | `+3V3_LOGIC ↔ GND` | Sát `J13/J11` (`2.9 mm`) |
| 42 | `C9` | `100nF` (`VBAT_SENSE`) | `B.Cu` | `(+8.98, -16.45)` | `(108.98, 116.45)` | `90°` | `VBAT_SENSE ↔ GND` | Giữa `H2` & `H3`, sát `U1.23` (`4.4 mm`) |
| 43 | `R2` | `100k` VBAT Div+ | `B.Cu` | `(+17.60, -15.30)` | `(117.60, 115.30)` | `0°` | `+VBAT ↔ VBAT_SENSE` | Cách trụ `H3` `3.32 mm > 2.80 mm` (`4.4 mm`) |
| 44 | `R3` | `100k` VBAT Div- | `B.Cu` | `(+17.60, -17.50)` | `(117.60, 117.50)` | `0°` | `VBAT_SENSE ↔ GND` | Sát `R2`, cách trụ `H3` `3.32 mm` |
| 45 | `R4` | `10k` `I2C_SDA` | `B.Cu` | `(-5.10, +16.45)` | `(94.90, 83.55)` | `90°` | `+3V3 ↔ I2C_SDA` | Cách trụ `H1` `3.05 mm > 2.80 mm`, sạch `D1` |
| 46 | `R5` | `10k` `I2C_SCL` | `B.Cu` | `(-1.90, +10.35)` | `(98.10, 89.65)` | `0°` | `+3V3 ↔ I2C_SCL` | Sát `J12` & `U1.4` (`4.4 mm`) |
| 47 | `R14` | `10k` `DRV_nSLEEP` | `B.Cu` | `(-5.30, +10.35)` | `(94.70, 89.65)` | `0°` | `+3V3 ↔ DRV_nSLEEP` | Ngay sát **`J5.5` (`-8.04`)** (`4.4 mm`) |
| 48 | `R6` | `10k` `MOT_L_IN1` | `B.Cu` | `(-22.60, +6.00)` | `(77.40, 94.00)` | `0°` | Pull-down `→ GND` | Trên `motor_L` (`2.9 mm`, dư `2.3 mm`) |
| 49 | `R7` | `10k` `MOT_L_IN2` | `B.Cu` | `(-22.60, +8.20)` | `(77.40, 91.80)` | `0°` | Pull-down `→ GND` | Sát `J5` |
| 50 | `R8` | `10k` `MOT_R_IN1` | `B.Cu` | `(-26.40, +6.00)` | `(73.60, 94.00)` | `0°` | Pull-down `→ GND` | Sát cụm `DRV_CTRL` |
| 51 | `R9` | `10k` `MOT_R_IN2` | `B.Cu` | `(-26.40, +8.20)` | `(73.60, 91.80)` | `0°` | Pull-down `→ GND` | Xa `RF_Keepout` hoàn toàn |
| 52 | `R10` | `10k` `SRV_LIFT` | `B.Cu` | `(+2.60, +16.45)` | `(102.60, 83.55)` | `90°` | Pull-down `→ GND` | Ngay dưới `J8`, cách trụ `H1` `3.25 mm > 2.80 mm` |
| 53 | `R11` | `10k` `SRV_HEAD` | `B.Cu` | `(-29.80, +9.80)` | `(70.20, 90.20)` | `90°` | Pull-down `→ GND` | Trên `motor_L` (dư `2.3 mm`) |
| 54 | `R12` | `1k` `Q1.B` | `B.Cu` | `(-27.40, +1.60)` | `(72.60, 98.40)` | `0°` | `IR_EMIT_EN ↔ Q1_B` | Ngay phía trên `Q1` (`+0.75 mm` CrtYd) |
| 55 | `R13` | `10k` `Q1.B` PD | `B.Cu` | `(-31.20, +1.60)` | `(68.80, 98.40)` | `0°` | `Q1_B ↔ GND` | Giữ strap `GPIO45 = 0` lúc boot |
| 56 | `R15` | `180Ω` `IR_A_FL` | `B.Cu` | `(-31.20, -1.80)` | `(68.80, 101.80)` | `0°` | `+5V_BRD ↔ IR_A_FL` | Cụm 4 trở IR sát `Q1` & `C14` |
| 57 | `R16` | `180Ω` `IR_A_RL` | `B.Cu` | `(-34.80, -5.00)` | `(65.20, 105.00)` | `0°` | `+5V_BRD ↔ IR_A_RL` | Hốc sau `motor_L` (`6.9 mm`), sạch `ledge` `+1.08 mm` |
| 58 | `R17` | `180Ω` `IR_A_FR` | `B.Cu` | `(-34.80, -7.50)` | `(65.20, 107.50)` | `0°` | `+5V_BRD ↔ IR_A_FR` | Sạch `ledge` `+1.08 mm` & sạch hành lang `J15` |
| 59 | `R18` | `180Ω` `IR_A_RR` | `B.Cu` | `(-34.80, -10.00)` | `(65.20, 110.00)` | `0°` | `+5V_BRD ↔ IR_A_RR` | Sạch `ledge` `+1.08 mm` & sạch hành lang `J15` |
| 60 | `R19` | `10k` `CLIFF_FL` | `B.Cu` | `(-34.80, +4.10)` | `(65.20, 95.90)` | `0°` | `CLIFF_FL ↔ GND` | Sạch `ledge` `+1.08 mm` |
| 61 | `R20` | `10k` `CLIFF_RL` | `B.Cu` | `(-34.80, +1.60)` | `(65.20, 98.40)` | `0°` | `CLIFF_RL ↔ GND` | Sạch `ledge` `+1.08 mm` |
| 62 | `R21` | `10k` `CLIFF_FR` | `B.Cu` | `(-34.80, -0.90)` | `(65.20, 100.90)` | `0°` | `CLIFF_FR ↔ GND` | Sạch `ledge` `+1.08 mm` |
| 63 | `R22` | `10k` `CLIFF_RR` | `B.Cu` | `(-30.20, +6.00)` | `(69.80, 94.00)` | `0°` | `CLIFF_RR ↔ GND` | Sát cụm cliff |
| 64 | `R23` | `100k` `PMOS_G` PU | `B.Cu` | `(-19.90, +6.00)` | `(80.10, 94.00)` | `90°` | `+VBAT_IN ↔ PMOS_G` | Ngoài `DRV8833` (`X_max=-19.20<-19.00`) |
| 65 | `R24` | `10k` `PMOS_G–Q3.C` | `B.Cu` | `(-22.60, +10.35)` | `(77.40, 89.65)` | `0°` | `PMOS_G ↔ Q3_C` | Ngoài đường băng `J15` |
| 66 | `R25` | `10k` `SW_EN` | `B.Cu` | `(-27.40, +3.80)` | `(72.60, 96.20)` | `0°` | `SW_EN ↔ Q3_B` | Sát `Q3/Q4` |
| 67 | `R26` | `100k` `Q3_B` PD | `B.Cu` | `(-31.20, +3.80)` | `(68.80, 96.20)` | `0°` | `Q3_B ↔ GND` | Sát `R25` |
| 68 | `R27` | `10k` `CHG_5V` | `B.Cu` | `(-19.90, -2.20)` | `(80.10, 102.20)` | `90°` | `CHG_5V ↔ Q4_B` | Sát `Q3/Q4` & `J15`, sạch `DRV8833` (`-19.20`) |
| 69 | `R28` | `10k` `Q4_B` PD | `B.Cu` | `(-19.90, +2.20)` | `(80.10, 97.80)` | `90°` | `Q4_B ↔ GND` | Sát `Q4`, sạch `DRV8833` (`-19.20`) |
| 70 | `TP1` | `TP_GND` | `B.Cu` | `(+16.50, +16.45)` | `(116.50, 83.55)` | `0°` | `GND` | Pad hở `Ø1.5 mm`, ngoài RF |
| 71 | `TP2` | `TP_5V_BRD` | `B.Cu` | `(-32.80, +16.45)` | `(67.20, 83.55)` | `0°` | `+5V_BOARD` | Gần `C14/U1.20` |
| 72 | `TP3` | `TP_3V3` | `B.Cu` | `(+13.90, +16.45)` | `(113.90, 83.55)` | `0°` | `+3V3_LOGIC` | Gần `C10/C12` |
| 73 | `TP4` | `TP_VBAT` | `B.Cu` | `(-31.80, -7.20)` | `(68.20, 107.20)` | `0°` | `+VBAT` | Pad phẳng `0.05 mm` (không cản phích `J15`) |
| 74 | `TP5` | `TP_5V_ACT` | `B.Cu` | `(-31.80, -10.00)` | `(68.20, 110.00)` | `0°` | `+5V_ACT` | Pad phẳng `0.05 mm` |

### 3.3. Bảng Khóa Chống Lật Gương Tuyệt đối (`U1` & 6 Cụm Mặt Đáy `B.Cu`)
- **`U1` (`F.Cu`, nhìn từ mặt trên, ăng-ten bên PHẢI `+X`, USB-C bên TRÁI `-X`):**
  - `Pin 1 (3V3, pad vuông)` = `(+8.95, +12.70)` (trên-phải) · `Pin 20 (5V)` = `(-39.31, +12.70)` (trên-trái) · `Pin 21 (IO43/NC)` = `(+8.95, -12.70)` (dưới-phải) · `Pin 40 (GND)` = `(-39.31, -12.70)` (dưới-trái).
- **Mặt đáy `B.Cu` (khi lật ngửa bo nhìn trực diện mặt đáy với nhánh `C1/J7` ở góc TRÊN-TRÁI: `+X` hướng sang TRÁI, `-X` hướng sang PHẢI, `+Y` hướng LÊN; mọi chữ `B.Silkscreen` dùng `justify mirror`):**

| Cụm `B.Cu` | Tọa độ CAD Pin 1 → Pin N | Thứ tự đọc trực diện trên mặt đáy `B.Cu` (TRÁI→PHẢI hoặc TRÊN→DƯỚI) |
|---|---|---|
| **`J2` (`MT3608_ACT`)** | `Pin1(-22.20)..Pin4(-14.58)` (`Y=-16.45`) | TRÁI→PHẢI: **`[G]  [5A]  [G]  [B+]`** *(Pin 1 `B+` nằm bên PHẢI, vuông)* |
| **`J3` (`MT3608_LOGIC`)** | `Pin1(-21.85)..Pin4(-14.23)` (`Y=+16.45`) | TRÁI→PHẢI: **`[G]  [5L]  [G]  [B+]`** *(Pin 1 `B+` nằm bên PHẢI, vuông)* |
| **`J4` (`DRV_PWR`)** | `Pin1(-17.90)..Pin6(-5.20)` (`Y=-9.95`) | TRÁI→PHẢI: **`[RB]  [RA]  [LB]  [LA]  [G]  [VM]`** *(Pin 1 `VM` bên PHẢI)* |
| **`J5` (`DRV_CTRL`)** | `Pin1(-18.20)..Pin5(-8.04)` (`Y=+9.95`) | TRÁI→PHẢI: **`[SLP]  [IN4]  [IN3]  [IN2]  [IN1]`** *(Pin 5 `SLP` sát `R14`)* |
| **`J12` (`GY-BMI160`)** | `Pin1(+0.85)..Pin4(+8.47)` (`Y=+10.35`) | TRÁI→PHẢI: **`[SDA]  [SCL]  [G]  [3V3]`** *(Pin 4 `SDA` bên TRÁI sát `U1.3`)* |
| **`J15` (`PWR_CTRL`, `rot=90°`)** | `Pin1(-20.5,-9.75)..Pin4(-20.5,-6.75)` | Miệng mở sang PHẢI (`-X`); từ DƯỚI→TRÊN dọc `X=-20.5`: **`[1:SW] [2:CHG] [3:G] [4:G]`** |

---

## 4. Vùng Cấm Đồng RF Keepout & Phân vùng Công suất vs Tín hiệu sạch

### 4.1. Vùng Cấm Đồng RF (Bắt buộc trên TẤT CẢ 4 Lớp `F.Cu, In1.Cu, In2.Cu, B.Cu`)
- **Rule Area `ANTENNA_KEEPOUT`:** Hình chữ nhật khóa cứng **`X_CAD ∈ [+10.00, +24.00], Y_CAD ∈ [-13.90, +13.90]`** (`X_PCB ∈ [110.00, 124.00], Y_PCB ∈ [86.10, 113.90]`): **`tracks not_allowed` · `vias not_allowed` · `pads not_allowed` · `copperpour not_allowed`**.
- **Vùng đệm định tuyến:** Mọi trace phần thân (`|Y| < 14.5`) phải lùi **`X_CAD ≤ +9.50 mm`** (đặc biệt `MOT_R_IN2` từ `U1.24` đi sang trái về `J5` không vượt `+9.50 mm`); mọi trace đi ra 2 nhánh trước phải bám trong **`|Y_CAD| ≥ 14.50 mm`**.

### 4.2. Phân vùng Công suất vs Tín hiệu sạch & Đường dây Cổ / Bảo trì
- **Miền Công suất (Nửa `-Y` + Zone B/F):** `J1 (-1.45, -16.05)` → `Q2 (-2.10, -9.95)` → `In2.Cu` Power Pour (`+VBAT`) → `J2 / J3 / J4 / C1`; nhánh `+5V_ACT` tập trung `J2 → C15 → C2 (-6.80, -16.40) → In2.Cu → J9B / J10 / J8`. Toàn bộ dòng xung `2.5 A` / `1.65 A` hồi về qua **`In1.Cu` Solid GND Plane** ngắn nhất, không bao giờ cắt ngang vòng hồi dòng của `I2S/SPI/I2C/ADC`!
- **Miền Tín hiệu sạch (Nửa `+Y` + Trung tâm trên `F.Cu`):** `SPI 40MHz` (`U1.28/29/33 → J9A`), `I2S` (`U1.25–27 → J10`), `I2C` (`U1.3/4 → J12/R4/R5/J11/J9A`), `ADC` (`U1.23 → C9/R2/R3`) đi trên `F.Cu` cách `In1.Cu Solid GND` đúng `0.21 mm`.
- **Tuyến dây cổ (`M-04`) & dây bảo trì `J15`:**
  - Chỉ cáp FPC `OV2640` đi trong `fpc_channel` (`Y ∈ [-6, +6]`). Bó dây `J9A (7P)` + `J9B (3P)` chạy dọc hông `-Y` lên góc `-Y` của `fpc_slot` (chừa trùng `+12 mm` dạng chữ S chống căng khi ngẩng `+35°`).
  - Dây `J15` (`B.Cu`, miệng mở `-X`) chừa đuôi dây mềm 28AWG dài **`7–8 cm`** luồn qua khe cliff sau-phải (`X = -35.9, Y = -17.5`) lên `upper_tray`, **dán băng keo Kapton giữ lực (strain-relief) dọc hông `-Y`** để khi mở `body_shell` không giật bong pad SMD `SM04B`.

---

## 5. Net Classes, Luật DFM JLCPCB & Quy chuẩn Silkscreen

### 5.1. Bảng Net Classes & Luật DFM (JLCPCB 4 Lớp `1.20 mm` `JLC04121H-7628`)

| Hạng mục / Netclass | Thông số chốt cứng | Ghi chú áp dụng |
|---|---|---|
| `Min Track / Min Clearance` | **`0.20 mm` / `0.20 mm`** | Dư xa chuẩn JLCPCB 4 lớp (`0.09 mm`), dễ hàn/soi mắt thường |
| `Copper to Edge / Hole-to-Hole` | **`0.30 mm` / `0.25 mm`** | Chuẩn phay CNC JLCPCB |
| `Via Standard` / `Via Power` | **`0.60 / 0.30 mm`** (hoặc `0.80 / 0.40 mm` ở nút nguồn chính) | **≥ 2–4 via song song** tại mọi chuyển lớp của 5 rail nguồn & pha motor; **≥ 4 via GND** sát cực âm `C1, C2, J1, J2, J3, J4` và **≥ 2 via GND** sát `U1.40` |
| `PWR_MAIN` (`+VBAT_IN, +VBAT, +5V_ACT, +5V_LOGIC, +5V_BOARD`) | **`≥ 0.80–1.00 mm`** (lớp ngoài) + **Polygon `3.0–8.0 mm`** (`In2.Cu`) | **0 đoạn `< 0.80 mm`** ngoài vùng `≤ 1.5 mm` ngay sát pad `SH 1.0`/`SOT-23` |
| `MOT_PHASE` (`MOT_L_A/B, MOT_R_A/B`) | **`0.60 mm`** trên lớp ngoài `1 oz` (`B.Cu`/`F.Cu`) | Đi cặp sát nhau giảm vòng EMI |
| `PWR_3V3` (`+3V3_LOGIC`) | **`0.50 mm`** (lớp ngoài) + Pour cục bộ `In2.Cu` | Giữ sụt áp `< 15 mV` |
| `SIG_DEFAULT` (`SPI, I2S, I2C, PWM, ADC, CLIFF, IR, CTRL`) | **`0.25 mm`** (**100% đi trên `F.Cu / B.Cu`**) | Cấm chôn tín hiệu vào `In1.Cu/In2.Cu` |
| `U1` Pads (`2×20P`) | Mặt ngoài `F.Cu/B.Cu`: **40/40 pad `Ø1.60 / drill Ø1.00`** (ring `0.30 mm`); lớp trong: **`remove_unused_layers = yes`** (`anti-pad Ø1.50`) | Vừa bền hàn tay (`M-08`), vừa mở khe `1.04 mm` cho `In2.Cu` |
| Courtyard dải `-Y` (`J14, J9A, J9B, J1`) | Tạo bản sao footprint cục bộ trong `vector_mainboard.pretty` cho `BM06B/BM07B/BM03B` với **IPC-7351C dense connector courtyard (`+0.20 mm` quanh pad/thân)** | Thực tế vẫn dư `≥ 0.50 mm` pad-to-pad & `≥ 1.00 mm` thân-đến-thân; đảm bảo `kicad-cli pcb drc --severity-all` đạt **`0 Courtyard Overlaps`** không cần ignore! |
| Zone Fill (`GND`) | **Đúng 1 zone `GND`/lớp (`F.Cu, In1.Cu, B.Cu` — 0 trùng zone!)** · **`island_removal_mode = 1 (Always)`** · **`connect_pads = Thermal Reliefs`** cho **CẢ SMD & THT** (`gap 0.30`, `bridge 0.35 SMD / 0.50 THT`) | Xóa sạch lỗi `M-08`, `m-03` và lỗi 5 zone trùng của `pcb/v2/` |
| Stitching Vias `GND` | Bước `4–5 mm` dọc chu vi board (`≥ 0.8 mm` cách mép), 2 bên dải `SPI/I2S`, và `1 via GND` cách mỗi tụ decoupling `C8..C16` `< 1.0 mm` | Giữ đường hồi dòng `In1.Cu` liền mạch tuyệt đối |

### 5.2. Quy chuẩn Silkscreen (Chống Lỗi `M-06` & Chống Nổ Tụ Ngược Cực)
- **CẤM in nhãn tên cổng trong vùng `|Y| ≤ 13.90 mm` trên `F.SilkS`** (bị thân ESP32 che kín).
- **Mặt `F.SilkS` (cao `0.80 mm`, nét `0.15 mm`):** In tên ngắn (`SPK, CL_L, ADS, LIFT, CL_R, HD3V, HSRV, PWR`) ở dải lộ `|Y| > 14.0 mm` + **chấm tròn `Pin 1` (`Ø0.45 mm`) nằm NGOÀI thân nhựa** cho mọi JST; in đậm **`+`** (`-1.45`) / **`-`** (`+0.55`) cỡ `1.10 mm` cho `J1`; in rõ **`S  +  -`** cho `J8` & `J9B`; in mũi tên `ANT →` ở `F.Fab`.
- **Mặt `B.SilkS` (`justify mirror`, cao `0.80–1.00 mm`, nét `0.15 mm`):** In lặp tên 8 cổng `F.Cu` + `J1 + -`; in **dấu `+` đậm (`1.0 mm`, nét `0.18 mm`) + vạch đứng ngoài thân** tại cực dương `Pin 1` của **cả 4 tụ Tantalum SMD (`C2, C3, C7, C14`)** và `C1`; in ký hiệu **`K |◄`** cho `D1`; in nhãn đúng thứ tự Bảng §3.3 cho `J2, J3, J4, J5, J12, J15` và nhãn `GND, 5B, 3V3, VB, 5A` cạnh `TP1..TP5`. **0 chữ silk đè pad/via/lỗ khoan.**

---

## 6. Thứ tự Đi dây Ưu tiên & Checklist Nghiệm thu Bắt buộc (Cho Agent KiCad / `Konnect-EDA`)

### 6.1. Thứ tự Thực hiện 10 Bước trên KiCad (`Konnect-EDA`)
1. Tạo project `vector_mainboard` (4 lớp `1.20 mm` `JLC04121H-7628`, user-origin `(100, 100)`), khóa Design Rules & Netclasses theo §5.1.
2. Vẽ đủ 4 sheet schematic (`power`, `mcu`, `motion`, `sensors`) khớp 100% netlist `SPEC_01` (`81` symbols = `74` on-board + `7` off-board) → chạy `run_erc` → **bắt buộc `0 Error, 0 Warning`**.
3. Dựng đúng 18 primitives `Edge.Cuts` (§1.2), đặt `ANTENNA_KEEPOUT` cả 4 lớp (§4.1), đặt `H1..H3` (§1.3).
4. Tạo bản sao courtyard `+0.20 mm` trong `vector_mainboard.pretty` cho `J14/J9A/J9B` (§5.1), sau đó đặt toàn bộ `74/74` footprint theo đúng tọa độ & góc xoay Bảng §3.1–§3.2 (`0` dịch chuyển tùy tiện); đặt `remove_unused_layers = yes` cho `U1`.
5. Đi dây lớp ngoài công suất trước (`B.Cu` `1 oz`): `+VBAT_IN` (`J1 → Q2.S` `1.0 mm`), nhánh `J2/J3/J4/C1`, và 4 pha `MOT_L_A/B`, `MOT_R_A/B` (`0.60 mm` đi cặp sát nhau).
6. Đổ 5 vùng **Power Pour trên `In2.Cu`** (`+VBAT, +5V_ACT, +5V_LOGIC, +5V_BOARD, +3V3_LOGIC`, rộng `3–8 mm`, khe `≥ 0.30 mm`), nối sang `F.Cu/B.Cu` bằng **`≥ 2–4 via` song song**.
7. Đi **100% tín hiệu tốc độ cao & nhạy nhiễu trên `F.Cu`** (ngay trên `In1.Cu Solid GND`): `LCD_SCLK/MOSI/DC` (`SPI 40MHz`), `I2S_BCLK/LRCLK/DOUT`, `I2C_SDA/SCL`, `VBAT_SENSE` (`U1.23 → C9/R2/R3`).
8. Đi toàn bộ tín hiệu còn lại trên `F.Cu / B.Cu` (cụm `J15 ↔ Q4/Q3/Q2/R23..R28/C17A/B`, `DRV_CTRL`, `SRV_LIFT/HEAD_PWM`, `Q1/IR_A_*/CLIFF_*`), giữ `MOT_R_IN2` ở `X ≤ +9.50 mm`.
9. Tạo đúng **3 zone GND** (`1× F.Cu`, `1× In1.Cu Solid`, `1× B.Cu`, `island_removal_mode = 1`, `thermal_reliefs` SMD+THT), rải stitching vias (`25–45` via `GND`), hoàn thiện `F.SilkS` & `B.SilkS` (§5.2).
10. Refill toàn bộ zone → chạy DRC, xuất Gerber + Drill + BOM + POS + STEP (`--user-origin 100x100mm`) → chạy kiểm định 3D CAD!

### 6.2. Checklist Nghiệm thu Cứng (FAIL Bất kỳ 1 Mục = NO-GO)
- [ ] **ERC (`Konnect-EDA` / `kicad-cli`):** `0 Errors, 0 Warnings, 0 Exclusions`.
- [ ] **DRC (`kicad-cli pcb drc --severity-all --schematic-parity --refill-zones`):** `0 Violations, 0 Unconnected (ratsnest = 0), 0 Schematic Parity Errors, 0 Courtyard Overlaps, 0 Silkscreen-over-pad`.
- [ ] **Kiểm định Nguồn & Zone:** `0` đoạn nguồn `< 0.80 mm` ngoài bán kính `1.5 mm` sát pad nhỏ; `0` đảo đồng trôi nổi (`island_removal_mode = 1`); đúng `1` zone GND/lớp (`In1.Cu` 0 track).
- [ ] **Kiểm định RF Keepout:** `0` track, `0` via, `0` pad, `0` copper pour trong `X ∈ [10.0, 24.0], |Y| ≤ 13.9` ở cả 4 lớp.
- [ ] **Kiểm định 3D STEP (`cad/src/carrier_fit.py` + `checks.py`):** Xuất `mainboard.step` với `--user-origin 100x100mm` → **`0.000 mm³` giao cắt 3D** với toàn bộ vỏ, `esp_rear_ledge`, `motor_L/R`, `cliff_0`, `MT3608`, `DRV8833`, `BMI160`, `module_tray`, `upper_tray`, `battery`, và `ESP32-S3-CAM` (gắn đúng model 3D chiều cao thực: `C1 = 12.5 mm`, `C2 = 3.1 mm`, `J15 = 2.95 mm`, `J1/J6/J7 = PH2.0`; xác nhận khe `J1` `Y_min = -18.85` tới thành trong `chassis_base` `y_in = -19.20` giữ đủ `≥ 0.30 mm`).
- [ ] **Cổng Thước kẹp Trước Đặt Mạch:** Hoàn tất Cổng 1 & Cổng 2 của `SPEC_01` trước khi gửi Gerber sang JLCPCB.

---

## 7. Biên bản Phân xử Chặng 2 & Trạng thái Dual Sign-Off

| Hạng mục tranh chấp | Phương án chốt của Orchestrator | Bằng chứng quyết định |
|---|---|---|
| **2 lớp (`$2`) vs 4 lớp `JLC04121H-7628` (`$7`)** | **4 lớp `1.20 mm` (`JLC04121H-7628`) + 100% tín hiệu ở lớp ngoài `F.Cu/B.Cu` + `thermal_reliefs` cả 4 lớp** | Khe `U1` `0.94 mm` chặn trace `0.80 mm` trên 2 lớp; 4 lớp chỉ thêm `$5` cho Solid GND `In1.Cu` + Power Pour `In2.Cu`, đồng thời đáp ứng 100% điều kiện debug/hàn tay của `Pragmatist` (`02_rebuttal_sub1.md` §1.4). |
| **`J15 (SM04B-SRSS-TB)`** | **`B.Cu (-22.50, -8.25), rot = 90°`** (miệng mở **`-X`**, khóa cứng `SPEC_01`, bác bỏ `ECO-01`) | `rot=180°` của Auditor đâm thẳng vào 3 chân `U1` (`1.725 mm`) & tường `C2`; `rot=90°` tại `Y=-8.25` tạo đường băng phích `6+ mm` trống 100%, sạch `U1` (`+0.25 mm`) & `motor_L` (`+0.15 mm` Y / `+2.95 mm` Z). |
| **`C2 (470µF 7343)`** | **`B.Cu (-6.80, -16.40), rot = 0°`** (bác bỏ `(-23.5, -16.45)`) | `(-23.5, -16.45)` chồng `CrtYd J6` `0.36 mm` & bịt miệng `J15`; `(-6.80, -16.40)` nằm trọn trên `module_tray` (`4.40 mm` → dư `+1.30 mm`), thoáng hàn tay cả 2 đầu. |
| **`C1 (470µF THT)` & `J7 (M_R)`** | **`C1` Pin 1 tại `(+27.25, +14.40)` (tâm `+29.00`); `J7` tại `(+20.25, +16.05)`** | Sửa lỗi lệch gốc `Pin 1` đâm `cliff_0` của `Pragmatist` và lố `CrtYd` `+33.60` của `Auditor`; dư `+1.175 mm` khỏi `cliff_0`, `+0.50 X / +0.85 Y` khỏi `corner_notch`, `0` chồng `CrtYd J7/C1`. |
| **Tất cả 74/74 footprint (bao gồm sửa RC2 cho `J6` & `Q2`)** | **Đã kiểm toán bằng `verify_placement.py` (kể cả kiểm `fab` mặt `B.Cu` vs 40 pad THT `U1` và mọi pad THT xuyên mặt `≥ 0.20 mm`) → `0 error(s)`** | Loại bỏ sạch 6 lỗi chồng pad của `Pragmatist`, 7 lỗi của `Auditor`, và 2 lỗi `B.Cu` sát pad THT `U1` phát hiện ở vòng duyệt RC1 (`J6` dời `(-32.35, -16.90)` cách `U1.36/37` `+0.600 mm`; `Q2` dời `(-2.10, -9.95)` cách `U1.25` `+0.500 mm`). |

| Subagent | Trạng thái | Ghi chú / Lý do |
|---|---|---|
| `Pragmatist` | **`SIGN-OFF`** | `0 CRITICAL, 0 MAJOR, 0 MINOR` tồn đọng — xác nhận đủ 74/74 footprint `0 error(s)`, 100% tín hiệu lớp ngoài + `thermal_reliefs` 4 lớp, bản sao courtyard `+0.20 mm` cho `J14/J9A/J9B` và lưu ý lắp ráp `J1/J15`. |
| `Hardcore-Auditor` | **`SIGN-OFF`** | `0 CRITICAL, 0 MAJOR` — xác nhận đóng triệt để 3 điểm `BLOCK` (`J6`, `Q2`, `[U1_THT_FAB]`/`[THT_OPP_FAB]` trong `verify_placement.py`), 18 primitives `Edge.Cuts`/`H1..H3` (`Δ=0.000 mm`), 4 lớp `JLC04121H-7628`, RF Keepout 4 lớp & chống lật gương 100%. |
