# 02 — Chiến lược Thiết kế & Bố cục PCB (Đề xuất Độc lập — Pragmatist)

> **Phe:** **Pragmatist (Thực chiến, Hàn tay & Dễ sản xuất)**
> **Chặng / Vòng:** Chặng 2 — Vòng 1 (Khóa cứng `SPEC_01_BOM_SCHEMATIC.md` — **đúng 74 footprint on-board**, khớp 100% `cad/dimensions.json`)
> **Board Envelope:** `74.70 × 37.80 × 1.20 mm` · **2 lớp FR-4 (1 oz Cu)** · User-origin KiCad `(100.00, 100.00)`
> **Quy đổi tọa độ:** $X_{\text{KiCad}} = 100.00 + X_{\text{CAD}}$, $Y_{\text{KiCad}} = 100.00 - Y_{\text{CAD}}$

---

## 1. Bảo vệ Kiến trúc 2 Lớp `1.20 mm` & Chiến lược Phân luồng Không Bóp Nguồn

### 1.1. Tại sao KHÓA CỨNG 2 lớp `1.20 mm` (Bác bỏ mọi đề xuất "lên 4 lớp cho đẹp")

1. **Hiệu quả chi phí & tiến độ gia công JLCPCB:**
   - Mạch 2 lớp `74.70 × 37.80 × 1.20 mm` (`< 100 × 100 mm`) nằm trọn trong gói ưu đãi **$2 / 5 mạch**, không phụ phí độ dày `1.20 mm`, thời gian gia công `24–48 giờ`.
   - Lên 4 lớp stackup `1.20 mm` (`JLC04121H-7628`) đội giá gấp **3.5–5×**, cộng thêm thời gian sản xuất và kiểm tra, **nhưng KHÔNG giải quyết được bất kỳ lỗi vật lý nào** vì toàn bộ 3 lỗi nặng nhất của các bản cũ (`C-04` va chạm `J7/J8`, `AGY-01` va chạm `esp_rear_ledge`, `M-03` bóp dây nguồn) đều do **đặt linh kiện & quy hoạch hành lang đi dây sai**, không phải do thiếu lớp đồng!
2. **Bản chất tín hiệu & mật độ định tuyến rất thấp trên diện tích `~2.550 mm²`:**
   - `U1` (`ESP32-S3-N16R8 CAM`) chỉ dùng **19/40 chân** (`21 chân NC`), tổng cộng chỉ **~40 net** thực sự cần đi dây.
   - **0 cặp vi sai tốc độ cao** trên carrier (`USB Native GPIO19/20 = NC`, `OV2640 DVP` đi thẳng trên board ESP32-S3).
   - Đường xung nhanh nhất trên carrier là **`LCD_SCLK` (SPI `40 MHz`)** và **`I2S_BCLK` (`~1.5 MHz`)**. Với 2 lớp có ground pour liên tục cả 2 mặt + stitching via cách nhau `≤ 6 mm` dọc theo tuyến SPI và I2S, độ dài tuyến SPI trên PCB chỉ `~15 mm` (`< λ/50` ở cạnh lên `3 ns` → không cần trở kháng vi sai 4 lớp!).
3. **Kế hoạch cắt giảm >50% số lượng via (`< 85 via` vs `171 via` ở `pcb/v1/` và `182 via` ở `pcb/v2/`):**
   - `pcb/v1/` và `pcb/v2/` bị phình via vì dùng auto-placer/auto-router đẩy linh kiện `B.Cu` rời rạc khỏi chân đích, buộc phải đâm via chạy vòng qua lại 2 lớp.
   - Bản chiến lược này **gom 100% linh kiện phụ trợ trên `B.Cu` ngay cạnh chân đích của nó** (`Q2..Q4` sát `J15`; `C2/C15` sát `J2/J9B`; `C3/C16` sát `J3`; `D1/C14/C11` sát `U1.20`; `C7/C10/J12/R4/R5` sát `U1.1/3/4`; `R15..R18` sát `J13`; `Q1/R12/R13` sát `U1.34/J14`; `R6..R9/R14` sát `J5/U1`), giúp **>70% net ngắn đi thẳng 0-via trên `B.Cu`**.

### 1.2. Chiến lược Phân luồng 2 Lớp (Giữ track nguồn `≥ 0.80 mm` suốt tuyến — Sửa dứt điểm `M-03`)

| Lớp đồng | Vai trò chủ đạo | Tuyến đi ưu tiên | Bảo vệ `GND` & Nhiễu |
|---|---|---|---|
| **`F.Cu` (Mặt trên)** | **Trục `X` chủ đạo** (khoang trống `X ∈ [-38.5, +8.5], |Y| ≤ 11.2` dưới thân `ESP32` không có bất kỳ linh kiện nào → đường cao tốc ngang rộng `22.4 mm`!) + kết nối thẳng các giắc `SH` mép ngoài. | • `+VBAT_IN` (`1.00 mm`): `J1 → Q2.S`<br>• `+VBAT` (`1.00 mm`): `Q2.D → J2 / J3 / J4 / C1`<br>• `+5V_ACT` (`0.80–1.00 mm`): `J2/C2 → J9B / J10 / J8`<br>• `+5V_BOARD` (`0.80 mm`): `D1 → U1.20 / R15..R18`<br>• `MOT_R_A/B` (`0.60 mm`): `J4 → hành lang +Y (X=+7.5..+18.5) → J7` | Phủ **1 zone `GND` duy nhất** (`island_removal_mode = 2`), ưu tiên đổ kín hai bên dải SPI (`LCD_SCLK/MOSI/DC`) và giữa các cặp dây động cơ. |
| **`B.Cu` (Mặt dưới)** | **Trục `Y` chủ đạo** + nối nội bộ cụm SMD `0-via` + **Tấm khiên `GND` liền mạch dưới `DRV8833` (`X ∈ [-19, -0.5], |Y| ≤ 8.0`)**. | • Nối ngắn nội cụm: `J15 ↔ Q4/Q3/Q2`, `J2 ↔ C15 ↔ C2`, `J3 ↔ C3 ↔ C16`, `D1 ↔ C14 ↔ C11 ↔ U1.20`, `U1.1/3/4 ↔ J12/C7/R4/R5`<br>• Nhánh ngắn `MOT_L_A/B` (`0.60 mm`): `J4 → J6` | **Giữ nguyên vùng dưới trần `DRV8833` làm đảo `GND` phẳng** che nhiễu PWM cầu H lên `ESP32-S3`, chỉ cho phép các cầu nhảy ngắn `Y` khi bất khả kháng. |

- **Khóa thiết diện đường nguồn (`1 oz Cu` ngoài, theo IPC-2152):**
  - `+VBAT_IN`, `+VBAT`, `+5V_ACT`, `+5V_LOGIC`, `+5V_BOARD`: **`0.80–1.00 mm`** suốt toàn tuyến (`2.5 A` đỉnh chỉ tăng `ΔT ≈ 7–10 °C`). **Cấm tuyệt đối** bóp xuống `0.38–0.50 mm` giữa đường như `pcb/v1/` & `pcb/v2/`; chỉ cho phép cổ chai **`0.40 mm`** trong bán kính **`≤ 1.50 mm`** ngay sát pad `SH 1.0 mm` (`J8/J9B/J10`) hoặc chân `SOT-23` (`Q2`).
  - Mọi điểm chuyển lớp trên 5 rail công suất trên: **bắt buộc `≥ 2 via` song song (`0.60 / 0.30 mm`)**, đảm bảo khả năng dẫn `> 2.2 A` liên tục với `ΔT < 10 °C`.
  - Pha motor `MOT_L_A/B`, `MOT_R_A/B`: **`0.60 mm`** (kẹt `0.75 A`, `ΔT < 3 °C`).
  - Rail `+3V3_LOGIC`: **`0.50 mm`** (đỉnh `0.56 A`).
  - Mọi tín hiệu thường / I2C / SPI / I2S / PWM: **`0.25 mm`** (rộng hơn mức `0.20 mm` của `pcb/v2/` → dễ soi bằng mắt, bền mạch khi sửa tay).
- **Khóa Zone & RF Keepout (Sửa triệt để `m-03` & lỗi 5 zone trùng của `pcb/v2/`):**
  - Toàn board chỉ có đúng **3 vùng zone**: `1× GND F.Cu`, `1× GND B.Cu`, và `1× Rule Area RF_Keepout` (`X ∈ [10.0, 24.0], Y ∈ [-13.9, +13.9]`, cấm copper pour + track + via cả 2 lớp).
  - Bắt buộc `island_removal_mode = 2` (xóa sạch đồng chết < `10 mm²`) và **`connect_pads = thermal_reliefs` (áp dụng cho CẢ pad SMD và pad THT!)**.
  - Tuyến `MOT_R_IN2` (`U1.24` tại `(+1.33, -12.70)`) đi thẳng về trái tới `J5`, khóa cứng **`X ≤ +9.00 mm`** (cách biên `RF_Keepout` tối thiểu **`1.00 mm`**, tăng gần gấp đôi mức `0.58 mm` của bản cũ).

---

## 2. Phát hiện Vật lý Nóng Chặng 2 — Bằng chứng `.kicad_mod` về `J15 (SM04B-SRSS-TB)` & Giải pháp Kép

> [!CAUTION]
> **BẰNG CHỨNG TOÁN HỌC KHÔNG THỂ CHỐI CÃI TỪ FOOTPRINT CHÍNH HÃNG KiCad 10 (`JST_SH_SM04B-SRSS-TB_1x04-1MP_P1.00mm_Horizontal.kicad_mod`):**
> Sau khi đo trực tiếp tọa độ pad trong file `.kicad_mod` chính hãng KiCad 10, **`J15` (`SM04B` 4P nằm ngang) KHÔNG THỂ ĐẶT ĐƯỢC Ở BẤT KỲ VỊ TRÍ NÀO TRÊN MẶT `F.Cu`** của carrier `74.70 × 37.80 mm` nếu tuân thủ DRC + 3D CAD:
> 1. **Kích thước đồng `SM04B-SRSS-TB`:**
>    - Chiều sâu (`ly`): từ mép ngoài pad tín hiệu `1..4` (`ly = -2.0 - 0.775 = -2.775`) tới mép ngoài pad ngàm `MP` (`ly = +1.875 + 0.90 = +2.775`) = **`5.55 mm`** (`F.Fab = 4.25 mm`, `CrtYd = 6.56 mm`).
>    - Chiều rộng (`lx`): từ mép ngoài 2 pad `MP` (`±2.8 ± 0.6`) = **`6.80 mm`** (`F.Fab = 6.00 mm`, `CrtYd = 7.80 mm`).
>    - Chiều cao: **`2.90 mm`** (`Z_top = 20.90 + 2.90 = 23.80 mm > 23.40 mm` đáy PCB ESP32-S3).
> 2. **Bề rộng dải mép `F.Cu` (`±Y` ngoài `U1`):**
>    - Pad `U1` (`Ø1.60 mm` tại `|Y| = 12.70`) kết thúc ở `|Y| = 13.50 mm` (khung nhựa hàng rào `U1` rộng `2.54 mm` chiếm hết đến `|Y| = 13.97 mm`).
>    - Mép board `Edge.Cuts` ở `|Y| = 18.90 mm` (khe đồng JLCPCB `0.30 mm` → đồng dừng ở `|Y| = 18.60 mm`).
>    - **Bề rộng đồng khả dụng trên dải mép `±Y` = `18.60 - 13.50 - 0.20 = 4.90 mm`** (và ở hai ngón trước `X > 10.5` chỉ còn **`4.30 mm`**)!
>    - Vì **`min(5.55 mm, 6.80 mm) = 5.55 mm > 4.90 mm`**, `SM04B` **VI PHẠM DRC `0.65–1.90 mm` ở MỌI góc xoay (`0°/90°/180°/270°`)** trên cả hai dải `±Y` của `F.Cu`!
> 3. **Va chạm vỏ 3D khi cắm phích cái `SHR-04V-S`:**
>    - Vách trong thùng đế `chassis_base` nằm tại **`|Y| = 21.4 - 2.2 = 19.20 mm`** (chỉ cách mép PCB `0.30 mm`, xác thực trong `carrier_fit.json`: `body_outer_shell min_mm = 0.19 mm`).
>    - Nếu miệng `SM04B` quay ra `-Y` (`rot = 0°`), phích cái + góc uốn dây lòi ra tới `Y ≈ -23.5 mm` → **đâm xuyên `4.3 mm` vào thành nhựa PLA cứng và chặn hoàn toàn bó dây cổ `-Y`**! Nếu quay vào `+Y` (`rot = 180°`), miệng đâm thẳng vào vách nhựa header `U1` (`0.2 mm` khe hở) → **không thể cắm phích**!
>    - Vùng Zone F (`X ∈ [24.0, 33.5], Y ∈ [9.8, 18.9]`) đã có 2 lỗ THT của `C1` (`Ø8 mm`) nằm chính giữa, dải trống lớn nhất còn `3.90 mm < 5.55 mm`. Dưới bụng `ESP32` (`Z_gap = 1.10–2.50 mm < 2.90 mm`) bị đụng PCB ESP32 và bị nhốt vĩnh viễn!

### Giải pháp Thực chiến Kép cho `J15`:

1. **Phương án Khóa trong Bảng 74 Footprint (Tuân thủ 100% `SPEC_01` — Giữ nguyên `SM04B-SRSS-TB`, 0 lỗi DRC, 0 va chạm 3D, 0 vượt `Y = -18.90 mm`):**
   - Đặt **`J15` trên `B.Cu` tại `CAD (-22.80, -8.25)`, `rot = 90°`** (miệng cắm quay sang **`-X`** vào hốc trống sâu `> 7.7 mm` phía sau-phải `X ∈ [-36.8, -25.4], Y ∈ [-11.3, -5.2]`):
     - Thân nhựa `Fab`: `X ∈ [-25.375, -21.125]` (cách `DRV8833` `-19.0` tới **`2.125 mm`**), `Y ∈ [-11.25, -5.25]` (nằm hoàn toàn về phía `-Y` của `motor_L` `Y_end = -5.10`, khe Z **`> 7.70 mm` >> `2.90 mm`**!).
     - Pad `MP` mép ngoài: `Y ∈ [-11.65, -4.85]` (`0.25 mm` cách pad `U1` `-11.90`; phần đồng phẳng `0.05 mm` cách `motor_L` `2.85 mm` theo Z).
     - Hướng phích cái + dây đi theo **`-X`** rồi luồn nhẹ qua khe dây cliff `-Y` (`X = -35.9, Y = -17.5`) lên `body_shell` (chừa `6 cm` dây dự phòng khi nhấc vỏ), **0.00 mm vượt quá `Y = -18.90 mm`**, và nối sang `Q3/Q4/R25/R27` ngay bên cạnh bằng **0 via**!
2. **Kiến nghị ECO-01 gửi Chặng 2 Vòng 2 (Nhằm đạt trải nghiệm rút thẳng `+Z` ngay trên `F.Cu` khi nhấc `body_shell`):**
   - Vì `IC8436` (`SH 4P` đứng) đã xác thực **Hết hàng** tại `thegioiic.com`, đề nghị `Hardcore-Auditor` cân nhắc duyệt **ECO 1 dòng footprint** (giữ nguyên đúng 74 footprint & 100% netlist):
     - **Lựa chọn ECO-01A (Tối ưu nhất về diện tích `F.Cu`):** Đổi `J15` sang **`Đầu MX1.25mm 4 Chân Dán SMD Thẳng Đứng` (`IC21993`, `thegioiic.com` ĐANG CÒN HÀNG)** — bề rộng `ly = 4.50 mm < 4.90 mm`, chiều cao cắm `~6.3 mm < 7.40 mm` (lọt gọn dưới trần `deck` tại **`F.Cu CAD (+11.80, +16.50)`**, rút thẳng lên **`+Z`**, giữ nguyên 4 chân Pokayoke 100%!).
     - **Lựa chọn ECO-01B (Chắc chắn nhất về cơ khí & sẵn dây tại 2 shop):** Gộp 2 chân `GND` trùng thành 3 chân (`1=SW_EN, 2=CHG_5V, 3=GND`) dùng **`Đầu PH2.0mm 3 Chân Thẳng Xuyên Lỗ` (`IC5724`, `thegioiic.com` tồn ~3.000 cái, 251đ; cáp `PH2.0-3P` sẵn ở `icdayroi.com`)** — thân nhựa `4.50 mm < 4.93 mm`, THT vĩnh viễn không tróc pad, duy nhất `PH 3P` trên toàn board! *(Nếu chọn ECO-01B sẽ hoán đổi cụm `J8` sang `-Y` và đặt `J15` dưới `upper_tray` `17.20 mm`.)*

---

## 3. Bản đồ Placement Chi tiết Toàn bộ 74 Footprint của `SPEC_01`

### 3.1. Giải quyết Dứt điểm 5 Điểm Nóng Thực chiến (Kiểm chứng Hình học 3D)

| Điểm nóng | Tọa độ CAD chốt `(X, Y)` & Mặt | Bằng chứng hết va chạm & Dễ thao tác |
|---|---|---|
| **`J1` (`PH 2P`, `PWR_IN`)** | **`(-1.05, -15.95)`, `F.Cu`, `rot = 0°`** | Nằm trọn dưới `upper_tray` (`X ∈ [-5.7, +6.5]`, khe Z **`17.20 mm`**; `PH 2P` + phích + uốn dây `~11.5 mm` → **dư `5.70 mm`**!). Thoát `esp_rear_ledge` tới **`34.3 mm`**. `Fab Y ∈ [-18.75, -14.25]` (`0.15 mm` trong mép board, `0.28 mm` cách nhựa `U1`); `Fab X ∈ [-3.00, +2.90]` (cách thân nhựa `J9B` `0.40 mm`, cách đầu vít `H2` `0.30 mm`, cách trụ đỡ `H2` `B.Cu` `0.75 mm`). Rút thẳng lên **`+Z`** bằng tay cực dễ! |
| **`J15` (`SH 4P` ngang)** | **`(-22.80, -8.25)`, `B.Cu`, `rot = 90°`** *(hoặc ECO-01A `F.Cu (+11.80, +16.50)`)* | Miệng quay về **`-X`** vào hốc sâu `> 7.7 mm` (`Y ∈ [-11.25, -5.25]`), **0.00 mm vượt `Y = -18.90`**, cách `DRV8833` `2.125 mm`, cách `motor_L` `Y = -5.10`, không cản bó dây cổ `-Y`! *(Xem ECO-01 ở §2 để nâng lên rút thẳng `+Z` trên `F.Cu`.)* |
| **`C2` (`470µF 16V 7343`) + `C3/C7/C14` + `Q2..Q4` + `R23..R28` + `C17A/B`** | • **`C2`**: **`(-6.30, -16.35)`, `B.Cu`**<br>• **`C3`**: `(-8.50, +16.45)`, `B.Cu`<br>• **`C7`**: `(+9.20, +16.45)`, `B.Cu`<br>• **`C14`**: `(-29.80, +16.45)`, `B.Cu`<br>• **`Q2..Q4, R23..R28, C17A/B`**: lưới `X ∈ [-31.5, -23.5], Y ∈ [-2.6, +6.0]`, `B.Cu` | **`C2` (`3.10 mm` cao) nằm trên mặt phẳng `module_tray` (khe `4.40 mm` → dư `1.30 mm` air gap!)**, cách `motor_L` `11.3 mm`, cách `esp_rear_ledge` `26.8 mm`, cách `DRV8833` `6.2 mm`, cách `H2` `7.2 mm`, và sát ngay cạnh `J2` (`+5V_ACT`) + ngay dưới `J9B`! **`D1` (`2.20 mm`) dời khỏi `motor_L` sang `(-35.40, +8.40)`** (khe Z `7.70 mm` → **dư `5.50 mm`**, hết sát `0.595 mm` như bản cũ!). Toàn bộ `Q2..Q4/R23..R28/C17A/B` (`≤ 1.10 mm`) có khe trống `1.80–2.30 mm` trên `motor_L` và cách `esp_rear_ledge` **`4.35 mm`**! |
| **`J8, J9A, J9B, J10, J11, J13, J14`** | Tất cả `F.Cu`, `Y = ±16.50 mm` | **Không che bất kỳ lỗ vít `H1..H3` nào** (mép `MP` gần nhất cách tâm vít `≥ 2.45 mm`, dư `≥ 0.55 mm` ngoài đầu vít lục giác M2 `R = 1.90 mm`). `J8` (`SH 3P`) dưới `upper_tray` dư **`8.70 mm`** (sửa dứt điểm `C-04`). `J9A` (`7P`) và `J9B` (`3P`) đặt liền kề ở mép `-Y` cho bó dây cổ đi gọn 1 bên, Pokayoke 100% (sửa `AGY-02`). |
| **`J7` (`M_R`, `PH 2P`)** | **`(+20.50, +16.00)`, `B.Cu`, `rot = 0°`** (`C1` dịch sang `(+28.80, +14.35)`) | `Fab X ∈ [+18.55, +24.45]`, `Fab Y ∈ [+14.30, +18.80]` → cách `module_tray.corner_notch` (`y_min = 13.5`) **`+0.80 mm`** (phích cái `PHR-2` vẫn dư `0.50 mm`, sửa dứt điểm `C-04`!), cách `mt3608_logic` (`x_max = 18.0`) **`+0.55 mm`** (tăng gần 4× so với `0.15 mm` cũ!), đồng thời mở hành lang `1.725 mm` ở `Y = +17.7` cho đường `+VBAT` `0.80 mm` đi thẳng ra `C1`! |

### 3.2. Bảng Tọa độ Khóa Cứng Toàn bộ 74 Footprint (`14 F.Cu` + `60 B.Cu`)

#### A. Mặt Trên — `F.Cu` (`14` Footprint)

| # | Ref | Value / Nhóm | Footprint (`SPEC_01`) | Mặt | CAD `(X, Y)` mm | KiCad `(X, Y)` mm | Góc | Hướng cắm dây / Ghi chú cơ khí |
|---:|---|---|---|---|---:|---:|---:|---|
| 1 | `U1` | ESP32-S3-CAM 2×20 | `ESP32-S3-CAM_Carrier_2x20_P2.54_Row25.4` | `F.Cu` | `(-15.18, 0.00)` | `(84.82, 100.00)` | `0°` | Cắm đứng `+Z`; 40/40 pad `Ø1.60/1.00`; chân thừa `B.Cu ≤ 1.5 mm` |
| 2 | `J10` | `SPK` (SH 5P) | `JST_SH_BM05B-SRSS-TB_1x05-1MP_P1.00mm_Vertical` | `F.Cu` | `(-29.90, +16.50)` | `(70.10, 83.50)` | `0°` | Cắm thẳng **`+Z`** (dưới pin, dư `1.9 mm`); cách khe cliff `-34.4` `0.60 mm` |
| 3 | `J13` | `CLIFF_L` (SH 6P) | `JST_SH_BM06B-SRSS-TB_1x06-1MP_P1.00mm_Vertical` | `F.Cu` | `(-20.40, +16.50)` | `(79.60, 83.50)` | `0°` | Cắm thẳng **`+Z`**; cách `J10` MP `1.20 mm`; dây vòng ra khe cliff `+Y` |
| 4 | `J11` | `ADS1115` (SH 8P) | `JST_SH_BM08B-SRSS-TB_1x08-1MP_P1.00mm_Vertical` | `F.Cu` | `(-9.50, +16.50)` | `(90.50, 83.50)` | `0°` | Cắm thẳng **`+Z`**; cách `H1` tâm `2.75 mm` (dư `0.85 mm` ngoài đầu vít M2) |
| 5 | `H1` | M2 Hole #1 | `MountingHole_2.2mm_M2_ISO7380` | `F.Cu` | `(-1.35, +16.45)` | `(98.65, 83.55)` | `0°` | Vít M2×6 từ **`+Z`** xuống trụ `module_tray` (`Δ = 0.000 mm`) |
| 6 | `J8` | `SRV_LIFT` (SH 3P) | `JST_SH_BM03B-SRSS-TB_1x03-1MP_P1.00mm_Vertical` | `F.Cu` | `(+4.00, +16.50)` | `(104.00, 83.50)` | `0°` | Cắm thẳng **`+Z`** (dưới `upper_tray`, dư **`8.70 mm`**, sửa `C-04`); cách `H1` `2.45 mm` |
| 7 | `J14` | `CLIFF_R` (SH 6P) | `JST_SH_BM06B-SRSS-TB_1x06-1MP_P1.00mm_Vertical` | `F.Cu` | `(-24.40, -16.50)` | `(75.60, 116.50)` | `180°` | Cắm thẳng **`+Z`**; cách pad THT `J6` `-29.40` `0.60 mm` |
| 8 | `J9A` | `HEAD_3V3` (SH 7P) | `JST_SH_BM07B-SRSS-TB_1x07-1MP_P1.00mm_Vertical` | `F.Cu` | `(-14.40, -16.50)` | `(85.60, 116.50)` | `180°` | Cắm thẳng **`+Z`**; duy nhất 7P (Pokayoke 100%), thuần 3.3V lên đầu theo hông `-Y` |
| 9 | `J9B` | `HEAD_SRV` (SH 3P) | `JST_SH_BM03B-SRSS-TB_1x03-1MP_P1.00mm_Vertical` | `F.Cu` | `(-5.90, -16.50)` | `(94.10, 116.50)` | `180°` | Cắm thẳng **`+Z`**; đồng pinout `J8` (`S/+/-`), đi cùng bó dây cổ `-Y` |
| 10 | `J1` | `PWR_IN` (PH 2P) | `JST_PH_B2B-PH-K_1x02_P2.00mm_Vertical_InnerSilk` | `F.Cu` | `(-1.05, -15.95)` | `(98.95, 115.95)` | `0°` | Cắm thẳng **`+Z`** dưới `upper_tray` (dư **`5.70 mm`**); `Pin 1=+`, `Pin 2=-` |
| 11 | `H2` | M2 Hole #2 | `MountingHole_2.2mm_M2_ISO7380` | `F.Cu` | `(+5.10, -16.45)` | `(105.10, 116.45)` | `0°` | Vít M2×6 từ **`+Z`** xuống trụ `module_tray` (`Δ = 0.000 mm`) |
| 12 | `D2` | LED Đỏ `3V3` | `LED_0805_2012Metric` | `F.Cu` | `(+8.98, -17.40)` | `(108.98, 117.40)` | `0°` | Ngoài vùng che ESP32, dễ nhìn khi mở vỏ kiểm tra nguồn |
| 13 | `R1` | `1k` (LED `D2`) | `R_0805_2012Metric` | `F.Cu` | `(+8.98, -15.20)` | `(108.98, 115.20)` | `0°` | Ngay cạnh `D2`, khe body `0.95 mm` dễ hàn tay |
| 14 | `H3` | M2 Hole #3 | `MountingHole_2.2mm_M2_ISO7380` | `F.Cu` | `(+12.86, -16.45)` | `(112.86, 116.45)` | `0°` | Vít M2×6 từ **`+Z`** xuống trụ `module_tray` (`Δ = 0.000 mm`) |

#### B. Mặt Dưới — `B.Cu` (`60` Footprint)

| # | Ref | Value / Nhóm | Footprint (`SPEC_01`) | Mặt | CAD `(X, Y)` mm | KiCad `(X, Y)` mm | Góc | Khe Z CAD / Ghi chú hướng cắm & khoảng cách |
|---:|---|---|---|---|---:|---:|---:|---|
| 15 | `J6` | `M_L` (PH 2P) | `JST_PH_B2B-PH-K_1x02_P2.00mm_Vertical_InnerSilk` | `B.Cu` | `(-32.00, -16.90)` | `(68.00, 116.90)` | `0°` | Zone B (`13.0 mm`); cắm xuống **`-Z`** sát đuôi `motor_L` |
| 16 | `J7` | `M_R` (PH 2P) | `JST_PH_B2B-PH-K_1x02_P2.00mm_Vertical_InnerSilk` | `B.Cu` | `(+20.50, +16.00)` | `(120.50, 84.00)` | `0°` | Zone F (`13.0 mm`); cắm xuống **`-Z`**; cách `corner_notch` `+0.80 mm`, `MT3608` `+0.55 mm` |
| 17 | `J15` | `PWR_CTRL` (SH 4P ngang) | `JST_SH_SM04B-SRSS-TB_1x04-1MP_P1.00mm_Horizontal` | `B.Cu` | `(-22.80, -8.25)` | `(77.20, 108.25)` | `90°` | Khe `> 7.7 mm`; miệng quay **`-X`** (0 vượt `-18.90`); *(xem ECO-01 lên `F.Cu`)* |
| 18 | `J2` | `MT3608_ACT` (1×4) | `WirePad_SMD_1x04_P2.54mm` | `B.Cu` | `(-20.70, -16.45)` | `(79.30, 116.45)` | `0°` | Khe `4.4 mm`; hàn dây 22AWG thẳng xuống `MT3608 #1` qua rãnh khay `-Y` |
| 19 | `J3` | `MT3608_LOGIC` (1×4) | `WirePad_SMD_1x04_P2.54mm` | `B.Cu` | `(-19.50, +16.45)` | `(80.50, 83.55)` | `0°` | Khe `4.4 mm`; hàn dây 22AWG thẳng xuống `MT3608 #2` qua rãnh khay `+Y` |
| 20 | `J4` | `DRV_PWR` (1×6) | `WirePad_SMD_1x06_P2.54mm` | `B.Cu` | `(-17.80, -9.90)` | `(82.20, 109.90)` | `0°` | Khe `4.4 mm`; cách trần `DRV8833` `-8.0` `0.60 mm`; tách 100% logic |
| 21 | `J5` | `DRV_CTRL` (1×5) | `WirePad_SMD_1x05_P2.54mm` | `B.Cu` | `(-17.80, +9.90)` | `(82.20, 90.10)` | `0°` | Khe `4.4 mm`; cách trần `DRV8833` `+8.0` `0.60 mm`; đối diện `J4` |
| 22 | `J12` | `GY-BMI160` (1×4) | `WirePad_SMD_1x04_P2.54mm` | `B.Cu` | `(+8.42, +10.20)` | `(108.42, 89.80)` | `180°` | Khe `1.4–4.4 mm`; `Pin 1 (3V3)` cách `U1.1` `2.5 mm`, `SCL/SDA` 0-via! |
| 23 | `C1` | `470µF 16V` THT | `CP_Radial_D8.0mm_P3.50mm` | `B.Cu` | `(+28.80, +14.35)` | `(128.80, 85.65)` | `0°` | Zone F (`13.0 mm`); cách `J7` `0.71 mm`, `cliff_0` `1.20 mm`, `motor_R` `0.68 mm` |
| 24 | `C2` | `470µF 16V` 7343 | `CP_EIA-7343-31_Kemet-D` | `B.Cu` | `(-6.30, -16.35)` | `(93.70, 116.35)` | `0°` | **Khe `4.40 mm` trên `module_tray` (dư `1.30 mm`!)**; sát `J2`/`J9B`, `1=+` trái |
| 25 | `C3` | `100µF 10V` Kemet-B | `CP_EIA-3528-21_Kemet-B` | `B.Cu` | `(-8.50, +16.45)` | `(91.50, 83.55)` | `0°` | Khe `4.40 mm` (dư `2.30 mm`); sát `J3.3 (+5V_LOGIC)`, `1=+` trái |
| 26 | `C7` | `100µF 10V` Kemet-B | `CP_EIA-3528-21_Kemet-B` | `B.Cu` | `(+9.20, +16.45)` | `(109.20, 83.55)` | `0°` | Khe `4.40 mm` (dư `2.30 mm`); sát `U1.1 (+3V3_LOGIC)`, `1=+` trái |
| 27 | `C14` | `100µF 10V` Kemet-B | `CP_EIA-3528-21_Kemet-B` | `B.Cu` | `(-29.80, +16.45)` | `(70.20, 83.55)` | `0°` | Khe `2.90 mm` trên `motor_L` (dư `0.80 mm`); sát `D1`/`U1.20 (+5V_BOARD)` |
| 28 | `D1` | `SS14` SMA | `D_SMA` | `B.Cu` | `(-35.40, +8.40)` | `(64.60, 91.60)` | `90°` | **Khe `7.70 mm` (sau `motor_L`, dư `5.50 mm`!)**; cách `esp_rear_ledge` `0.60 mm` |
| 29 | `Q2` | `AO3401A` P-MOS | `SOT-23` | `B.Cu` | `(-23.50, -2.60)` | `(76.50, 102.60)` | `0°` | Khe `2.90 mm` (cao `1.1 mm`, dư `1.80 mm`); nút sao `+VBAT` |
| 30 | `Q3` | `MMBT2222A` | `SOT-23` | `B.Cu` | `(-27.50, +3.00)` | `(72.50, 97.00)` | `0°` | Khe `2.90 mm` (dư `1.80 mm`); tầng kích `Q2` |
| 31 | `Q4` | `MMBT2222A` | `SOT-23` | `B.Cu` | `(-31.50, +3.00)` | `(68.50, 97.00)` | `0°` | Khe `2.90 mm` (dư `1.80 mm`); tầng khóa khi sạc `CHG_5V` |
| 32 | `Q1` | `MMBT2222A` (IR) | `SOT-23` | `B.Cu` | `(-26.20, -16.30)` | `(73.80, 116.30)` | `0°` | Khe `13.0 mm` (Zone B mở); ngay dưới `U1.34 (GPIO45)` & sát `J14` |
| 33 | `C17A` | `100nF` (Soft-Start) | `C_0805_2012Metric` | `B.Cu` | `(-24.10, 0.00)` | `(75.90, 100.00)` | `0°` | Sát `Q2 (G–D)` (`< 2 mm`), khe `2.30 mm` trên `motor_L` |
| 34 | `C17B` | `100nF` (Soft-Start) | `C_0805_2012Metric` | `B.Cu` | `(-27.80, -2.60)` | `(72.20, 102.60)` | `0°` | Song song `C17A` (`200 nF` tổng), khe `2.30 mm` |
| 35 | `C8` | `100nF` (`+VBAT`) | `C_0805_2012Metric` | `B.Cu` | `(-2.40, -10.35)` | `(97.60, 110.35)` | `0°` | Khe `4.40 mm`; sát `J4 (+VBAT)` |
| 36 | `C9` | `100nF` (`VBAT_SNS`) | `C_0805_2012Metric` | `B.Cu` | `(+9.00, -16.45)` | `(109.00, 116.45)` | `90°` | Khe `4.40 mm`; giữa `H2` & `H3` (cách trụ `≥ 0.41 mm`), lọc ADC sát `U1.23` |
| 37 | `C10` | `100nF` (`+3V3`) | `C_0805_2012Metric` | `B.Cu` | `(+13.00, +16.45)` | `(113.00, 83.55)` | `90°` | Khe `4.40 mm`; sát `C7` & `U1.1` |
| 38 | `C11` | `100nF` (`+5V_BRD`) | `C_0805_2012Metric` | `B.Cu` | `(-35.40, +14.80)` | `(64.60, 85.20)` | `0°` | Khe `7.70 mm`; sát `U1.20 (5V)` & `D1` |
| 39 | `C12` | `100nF` (`+3V3`) | `C_0805_2012Metric` | `B.Cu` | `(+15.00, +16.45)` | `(115.00, 83.55)` | `90°` | Khe `4.40 mm`; nhánh `+3V3` cho `J12/J9A` |
| 40 | `C13` | `100nF` (`+3V3`) | `C_0805_2012Metric` | `B.Cu` | `(+3.20, +17.50)` | `(103.20, 82.50)` | `0°` | Khe `4.40 mm`; nhánh `+3V3` cho `J11/J13/J14` |
| 41 | `C15` | `100nF` (`+5V_ACT`) | `C_0805_2012Metric` | `B.Cu` | `(-11.40, -16.45)` | `(88.60, 116.45)` | `90°` | Khe `4.40 mm`; kẹp ngay giữa `J2.3 (+5V_ACT)` và `C2 (470µF)` |
| 42 | `C16` | `100nF` (`+5V_LGC`) | `C_0805_2012Metric` | `B.Cu` | `(-5.20, +16.45)` | `(94.80, 83.55)` | `90°` | Khe `4.40 mm`; sát `C3` & `J3.3`, cách trụ `H1` `0.40 mm` |
| 43 | `R23` | `100k` (`Q2` pull-up) | `R_0805_2012Metric` | `B.Cu` | `(-27.80, 0.00)` | `(72.20, 100.00)` | `0°` | Lưới công tắc nguồn, khe `2.30 mm` |
| 44 | `R24` | `10k` (`Q2.G-Q3.C`) | `R_0805_2012Metric` | `B.Cu` | `(-31.50, 0.00)` | `(68.50, 100.00)` | `0°` | Lưới công tắc nguồn, khe `2.30 mm` |
| 45 | `R25` | `10k` (`SW_EN`) | `R_0805_2012Metric` | `B.Cu` | `(-23.50, +3.00)` | `(76.50, 97.00)` | `0°` | Sát `Q3.B` & thẳng xuống `J15.1` |
| 46 | `R26` | `100k` (`Q3.B` PD) | `R_0805_2012Metric` | `B.Cu` | `(-24.10, +6.00)` | `(75.90, 94.00)` | `0°` | Sát `Q3.B` |
| 47 | `R27` | `10k` (`CHG_5V`) | `R_0805_2012Metric` | `B.Cu` | `(-27.80, +6.00)` | `(72.20, 94.00)` | `0°` | Sát `Q4.B` & xuống `J15.2` |
| 48 | `R28` | `10k` (`Q4.B` PD) | `R_0805_2012Metric` | `B.Cu` | `(-31.50, +6.00)` | `(68.50, 94.00)` | `0°` | Sát `Q4.B`, chống nhiễu rò `TP4056` |
| 49 | `R2` | `100k` (Chia áp) | `R_0805_2012Metric` | `B.Cu` | `(+17.50, -15.25)` | `(117.50, 115.25)` | `0°` | Khe `4.40 mm`; nhánh trên `+VBAT → VBAT_SENSE`, cách trụ `H3` `0.46 mm` |
| 50 | `R3` | `100k` (Chia áp) | `R_0805_2012Metric` | `B.Cu` | `(+17.50, -17.55)` | `(117.50, 117.55)` | `0°` | Khe `4.40 mm`; nhánh dưới `VBAT_SENSE → GND` |
| 51 | `R4` | `10k` (`I2C_SDA`) | `R_0805_2012Metric` | `B.Cu` | `(-5.50, +10.00)` | `(94.50, 90.00)` | `90°` | Khe `4.40 mm`; sát `J12` & `U1.3` |
| 52 | `R5` | `10k` (`I2C_SCL`) | `R_0805_2012Metric` | `B.Cu` | `(-3.40, +10.00)` | `(96.60, 90.00)` | `90°` | Khe `4.40 mm`; sát `J12` & `U1.4` |
| 53 | `R14` | `10k` (`nSLEEP`) | `R_0805_2012Metric` | `B.Cu` | `(-1.30, +10.00)` | `(98.70, 90.00)` | `90°` | Khe `4.40 mm`; sát `J5.5` & `J12.1 (+3V3)` |
| 54 | `R6` | `10k` (`MOT_L_IN1`) | `R_0805_2012Metric` | `B.Cu` | `(-31.20, +9.90)` | `(68.80, 90.10)` | `90°` | Sát `U1.19 (GPIO14)` |
| 55 | `R7` | `10k` (`MOT_L_IN2`) | `R_0805_2012Metric` | `B.Cu` | `(+0.90, -10.35)` | `(100.90, 110.35)` | `0°` | Khe `4.40 mm`; cách `BMI160` `0.70 mm` |
| 56 | `R8` | `10k` (`MOT_R_IN1`) | `R_0805_2012Metric` | `B.Cu` | `(+4.20, -10.35)` | `(104.20, 110.35)` | `0°` | Khe `4.40 mm`; cách `BMI160` `0.70 mm` |
| 57 | `R9` | `10k` (`MOT_R_IN2`) | `R_0805_2012Metric` | `B.Cu` | `(+7.50, -10.35)` | `(107.50, 110.35)` | `0°` | Khe `4.40 mm`; `X_max = +8.88` (cách `RF_Keepout` `1.12 mm`!), sát `U1.24` |
| 58 | `R10` | `10k` (`SRV_LIFT`) | `R_0805_2012Metric` | `B.Cu` | `(+3.20, +15.30)` | `(103.20, 84.70)` | `0°` | Khe `4.40 mm`; ngay dưới `J8`, cách trụ `H1` `0.37 mm` |
| 59 | `R11` | `10k` (`SRV_HEAD`) | `R_0805_2012Metric` | `B.Cu` | `(-21.00, +7.20)` | `(79.00, 92.80)` | `0°` | Sát `U1.13 (GPIO46)`, cách `DRV8833` `0.62 mm` |
| 60 | `R12` | `1k` (`Q1.B`) | `R_0805_2012Metric` | `B.Cu` | `(-23.10, -15.25)` | `(76.90, 115.25)` | `0°` | Khe `13.0 mm`; ngay cạnh `Q1` & dưới `U1.34` |
| 61 | `R13` | `10k` (`Q1.B` PD) | `R_0805_2012Metric` | `B.Cu` | `(-23.10, -17.55)` | `(76.90, 117.55)` | `0°` | Khe `13.0 mm`; giữ `GPIO45 = 0` lúc boot |
| 62 | `R15` | `180Ω` (`IR_A_FL`) | `R_0805_2012Metric` | `B.Cu` | `(-21.00, +9.90)` | `(79.00, 90.10)` | `90°` | Hàng 4 trở IR `180Ω` cách nhau `2.20 mm` (khe `0.90 mm`), sát `J13` |
| 63 | `R16` | `180Ω` (`IR_A_RL`) | `R_0805_2012Metric` | `B.Cu` | `(-23.20, +9.90)` | `(76.80, 90.10)` | `90°` | Hàng 4 trở IR `180Ω` |
| 64 | `R17` | `180Ω` (`IR_A_FR`) | `R_0805_2012Metric` | `B.Cu` | `(-25.40, +9.90)` | `(74.60, 90.10)` | `90°` | Hàng 4 trở IR `180Ω` |
| 65 | `R18` | `180Ω` (`IR_A_RR`) | `R_0805_2012Metric` | `B.Cu` | `(-27.60, +9.90)` | `(72.40, 90.10)` | `90°` | Hàng 4 trở IR `180Ω`, sát bus `+5V_BOARD` từ `D1/C14` |
| 66 | `R19` | `10k` (`CLIFF_FL`) | `R_0805_2012Metric` | `B.Cu` | `(-25.60, +15.40)` | `(74.40, 84.60)` | `0°` | Cụm 2×2 tải cliff sát `J13/J11`, khe `0.85 mm` |
| 67 | `R20` | `10k` (`CLIFF_RL`) | `R_0805_2012Metric` | `B.Cu` | `(-22.20, +15.40)` | `(77.80, 84.60)` | `0°` | Cụm 2×2 tải cliff |
| 68 | `R21` | `10k` (`CLIFF_FR`) | `R_0805_2012Metric` | `B.Cu` | `(-25.60, +17.50)` | `(74.40, 82.50)` | `0°` | Cụm 2×2 tải cliff |
| 69 | `R22` | `10k` (`CLIFF_RR`) | `R_0805_2012Metric` | `B.Cu` | `(-22.20, +17.50)` | `(77.80, 82.50)` | `0°` | Cụm 2×2 tải cliff |
| 70 | `TP1` | `GND` | `TestPoint_Pad_D1.5mm` | `B.Cu` | `(+17.00, +16.45)` | `(117.00, 83.55)` | `0°` | Pad đo `Ø1.5 mm` hở dễ kẹp que đen VOM |
| 71 | `TP2` | `+5V_BOARD` | `TestPoint_Pad_D1.5mm` | `B.Cu` | `(-32.60, +14.80)` | `(67.40, 85.20)` | `0°` | Đo sau `D1` (`4.70 V` ở Cổng 3) |
| 72 | `TP3` | `+3V3_LOGIC` | `TestPoint_Pad_D1.5mm` | `B.Cu` | `(+6.20, +16.45)` | `(106.20, 83.55)` | `0°` | Đo ngõ ra LDO `3.30 V` sát `C7` |
| 73 | `TP4` | `+VBAT` | `TestPoint_Pad_D1.5mm` | `B.Cu` | `(-20.50, -2.60)` | `(79.50, 102.60)` | `0°` | Đo ngay cực D `Q2` kiểm tra 4 trạng thái `Q2/Q3/Q4` |
| 74 | `TP5` | `+5V_ACT` | `TestPoint_Pad_D1.5mm` | `B.Cu` | `(-20.50, +0.20)` | `(79.50, 99.80)` | `0°` | Đo rail `+5V_ACT` (`5.00 V`) cạnh `TP4` |

*(Kiểm đếm: `14 F.Cu + 60 B.Cu = 74/74 footprint`, khớp tuyệt đối 100% `SPEC_01`.)*

---

## 4. Chiến lược Hàn tay Thực chiến & Silkscreen Chống Lỗi (`M-06`, `M-08`)

### 4.1. Tiêu chuẩn Hàn tay (Mỏ hàn mũi dao T12-K / mũi nhọn T12-ILS)

1. **`U1` (`2×20P`) — 40/40 pad đồng nhất `Ø1.60 / drill Ø1.00 mm`:**
   - Annular ring = **`0.30 mm`** cho cả 19 chân tín hiệu lẫn **21 chân NC** (xóa hoàn toàn lỗi `M-08` vòng `0.15 mm` bong pad ở `pcb/v1/` và `0.22 mm` ở `pcb/v2/`).
   - Khe giữa 2 pad `U1` liền kề = `2.54 - 1.60 = 0.94 mm` → vẫn đủ rộng luồn 1 đường `0.25 mm` (`0.25 + 2×0.20 = 0.65 mm`, dư `0.29 mm`!), không cần thu nhỏ pad NC!
   - **Ghi chú lắp ráp:** Cắt gọn chân thừa hàng rào `U1`, `J1`, `J6`, `J7`, `C1` sau khi hàn nhô tối đa **`≤ 1.50 mm`**.
2. **Thermal Relief BẮT BUỘC cho CẢ pad SMD lẫn pad THT nối `GND`:**
   - Thiết lập zone `GND` trên cả `F.Cu` và `B.Cu`: `connect_pads = thermal_reliefs`, `thermal_gap = 0.30 mm`, `thermal_bridge_width = 0.35 mm` (`4 spoke` cho pad lớn / `2 spoke` cho `0805`).
   - Xóa triệt để lỗi `connect_pads = thru_hole_only` của `pcb/v1/` (khiến 1 đầu tụ `0805`/`SOT-23` dính chặt vào mảng đồng `GND`, gây hiện tượng **tombstoning** và mối hàn lạnh khi hàn tay!).
3. **Khoảng hở đầu mỏ hàn cho SMD (`0805` / `SOT-23` / `Kemet-B` / `Kemet-D`):**
   - Toàn bộ bảng tọa độ §3.2 đảm bảo khe giữa các thân linh kiện SMD liền kề **`≥ 0.60 mm`** (đa số `0.85–1.50 mm`) → đầu mỏ hàn tiếp xúc từng pad sạch sẽ, không chạm chảy nhựa vỏ tụ tantalum hay thân `JST-SH`.
   - Mọi `WirePad SMD` (`J2, J3, J4, J5, J12`) giữ kích thước pad `1.40 × 2.60 mm` pitch `2.54 mm`, dễ tráng thiếc và hàn áp dây `22–26 AWG`.

### 4.2. Quy hoạch Silkscreen Thực chiến (Nhìn rõ 100% SAU KHI ĐÃ HÀN `ESP32-S3-CAM`!)

- **Xóa dứt điểm lỗi `M-06`** (nhãn cổng đặt ở `|Y| = 10.6 mm` bị thân ESP32 che mù 100%):
  1. **Mặt `F.SilkS` (chữ cao `0.80 mm`, nét `0.15 mm`):**
     - Mọi tên cổng rút gọn đặt ở khoảng hở **ngoài vùng che ESP32 (`|Y| > 14.0 mm`)** ngay cạnh đầu nối (hoặc xoay dọc giữa 2 giắc): `SPK`, `CL_L`, `ADS`, `LIFT` (mép `+Y`); `CL_R`, `HD3V`, `HSRV`, `PWR` (mép `-Y`).
     - **`J1` (`PWR_IN`)**: in đậm **`+`** (bên trái `Pin 1` `(-1.05, -14.50)`) và **`-`** (bên phải `Pin 2` `(+0.95, -14.50)`) cỡ **`1.10 mm`, nét `0.20 mm`** + lặp lại ở `B.SilkS` cạnh 2 pad hàn `J1`!
     - **`J8` (`SRV_LIFT`) & `J9B` (`HEAD_SRV`)**: in rõ **`S  +  -`** theo đúng thứ tự chân `1 / 2 / 3` ở mép ngoài `|Y| = 18.45 mm` (hoặc ngay trên `B.SilkS` lặp lại) để cắm đúng dây Cam / Đỏ / Nâu của SG90.
     - **Chấm Pin 1 ngoài (`Ø0.45 mm` đặc)** nằm **NGOÀI thân nhựa** ở phía chân 1 của mọi đầu `JST-SH` (`J8, J9A, J9B, J10, J11, J13, J14, J15`) và `JST-PH` (`J1, J6, J7`) — kiểm tra ngược chiều bằng mắt thường trong 1 giây!
  2. **Mặt `B.SilkS` (chữ cao `0.80–1.00 mm`, nét `0.15 mm`):**
     - **In lặp đầy đủ tên 8 cổng `F.Cu`** (`SPK`, `CLIFF_L`, `ADS1115`, `SRV_LIFT`, `CLIFF_R`, `HEAD_3V3`, `HEAD_SRV`, `PWR_IN + -`) ngay vùng trống đối xứng trên `B.SilkS` — chỉ cần lật mặt dưới là đọc rõ 100% bản đồ cổng ngay cả khi đã hàn cứng ESP32!
     - **Dấu `+` đậm (`1.00 mm`, nét `0.18 mm`) + khung chữ `C` hở cực âm** tại chân 1 (`Anode (+)`) của **cả 4 tụ Tantalum SMD (`C2, C3, C7, C14`)** và tụ hóa **`C1`**, plus vạch **`K`** rõ tại chân 1 của **`D1 (SS14)`** — chống nổ tụ ngược cực ở Cổng Bring-up 3!
     - Nhãn từng pad dây sát mép `WirePad`:
       - `J2`: `B+  G  5A  G` · `J3`: `B+  G  5L  G`
       - `J4`: `VM  G  LA  LB  RA  RB` · `J5`: `I1  I2  I3  I4  SLP`
       - `J12`: `3V3  G  SCL  SDA`
     - Nhãn test point: `GND`, `5B`, `3V3`, `VB`, `5A` sát `TP1..TP5` (không đè lên pad đồng).

---

## 5. Quy tắc Thiết kế DRC & Thứ tự Đi dây 2 Lớp Ưu tiên (Sẵn sàng cho KiCad / `Konnect-EDA`)

### 5.1. Bảng Netclass & Ràng buộc DRC (JLCPCB 2 Lớp Chuẩn + Biên An toàn Hàn tay)

| Thông số / Netclass | Giá trị chốt | Lý do kỹ thuật |
|---|---|---|
| Khe đồng–đồng (`Min Clearance`) | **`0.20 mm`** (ưu tiên `0.25 mm` quanh đường nguồn) | Vượt chuẩn JLCPCB (`0.127 mm`), an toàn hàn tay chống cầu thiếc |
| Khe đồng–mép (`Copper to Edge`) | **`0.30 mm`** | Bắt buộc cho phay CNC `Edge.Cuts` JLCPCB |
| Khe đồng–lỗ NPTH (`H1..H3`) | **`0.50 mm`** (`B.Cu` keepout `R = 2.80 mm`, `F.Cu` `R = 2.20 mm`) | Chống đầu vít M2 & trụ đỡ cạ vào track đồng |
| Via chuẩn (`Size / Drill`) | **`0.60 / 0.30 mm`** (ring `0.15 mm`) | Chuẩn JLCPCB không phụ phí; dùng **≥ 2 via song song** cho mọi chuyển lớp rail nguồn |
| `PWR_MAIN` (`+VBAT_IN, +VBAT, +5V_ACT, +5V_LOGIC, +5V_BOARD`) | **`0.80–1.00 mm`** (necking `0.40 mm` chỉ trong `R ≤ 1.5 mm` sát pad nhỏ) | Cắt bỏ hoàn toàn cổ chai `0.38–0.40 mm` (`M-03`), `ΔT < 10 °C @ 2.5 A` |
| `MOT_PHASE` (`MOT_L_A/B, MOT_R_A/B`) | **`0.60 mm`** | Dòng kẹt `0.75 A`, hạn chế nhiễu EMI & sụt áp động cơ |
| `PWR_3V3` (`+3V3_LOGIC`) | **`0.50 mm`** | Đỉnh `0.56 A`, giữ sụt áp `< 20 mV` tới LCD/ToF/IMU/ADS |
| `SIG_DEFAULT` (SPI, I2S, I2C, PWM, ADC, IR) | **`0.25 mm`** | Bền mạch, dễ đo kiểm và câu dây sửa mạch nếu cần |

### 5.2. Thứ tự Đi dây 8 Bước (Thực hiện tuần tự trong KiCad / `Konnect-EDA`)

1. **Bước 1 — Khóa khung cơ khí & Keepout:** Nạp đúng 18 primitive `Edge.Cuts` (`74.70 × 37.80 mm`), đặt `H1..H3`, đặt `U1` (`40/40 pad Ø1.60/1.00`), tạo `Rule Area RF_Keepout` (`X ∈ [10.0, 24.0], |Y| ≤ 13.9`, cả 2 lớp) và kiểm tra 0 linh kiện trong `esp_rear_ledge` / `DRV8833` / `BMI160` / `H1..H3`.
2. **Bước 2 — Đi xương sống 5 Rail Công suất (`0.80–1.00 mm`, ưu tiên `F.Cu` trục `X` + cụm `B.Cu` 0-via):**
   - `+VBAT_IN` (`1.00 mm` trên `F.Cu`): `J1.1 (-1.05, -15.95) → 2 via → Q2.2 (-23.5, -2.6)`.
   - `+VBAT` (`1.00 mm` nút sao từ `Q2.3`): chia 4 nhánh tới `J2.1`, `J3.1`, `J4.1/C8`, và 1 nhánh chạy dọc hành lang `+Y` (`X = +7.5..+18.5, Y = +17.7`) ra `C1.1 (+28.8, +14.35)`.
   - `+5V_ACT` (`0.80–1.00 mm`): `J2.3 → C15 → C2.1` (đồng rộng trên `B.Cu`), từ `C2.1` đâm `2 via` lên `F.Cu` tới `J9B.2`, và chạy đường trục `0.80 mm` xuyên khoang `F.Cu` tới `J10.1` & `J8.2`.
   - `+5V_LOGIC` (`0.80 mm`): `J3.3 → C3.1 → C16` (`B.Cu`) → `D1.2` (`-35.4, +6.4`).
   - `+5V_BOARD` (`0.80 mm`): `D1.1 → C11 → U1.20` + `C14.1` → hàng `R15..R18`.
3. **Bước 3 — 4 Pha Động cơ (`0.60 mm`, cặp đôi sát nhau giảm vòng lặp EMI):**
   - `MOT_L_A/B`: đi ngắn trên `B.Cu` từ `J4.3/4` sang trái thẳng tới `J6.1/2` (né vùng `J15`).
   - `MOT_R_A/B`: từ `J4.5/6` lên `F.Cu` đi song song qua hành lang trống `+Y` (`X = +7.5..+18.5, Y = +15.0..+16.5`, giữ `X > 10` ở `Y > 14.2` ngoài `RF_Keepout`) xuống `J7.1/2`.
4. **Bước 4 — Bus tốc độ cao `SPI 40 MHz` (`LCD_SCLK, LCD_MOSI, LCD_DC`) & `I2S` (`BCLK, LRCLK, DOUT`):**
   - `LCD_SCLK/MOSI/DC` (`U1.28/29/33`): đi ngắn trực tiếp trên `F.Cu` tới `J9A.3/4/5` (`< 18 mm`, 0-via hoặc tối đa 1 via), chừa khoảng trống đổ đồng `GND` kẹp 2 bên!
   - `I2S_LRCLK/BCLK/DOUT` (`U1.25/26/27`): đi gọn song song xuyên khoang `F.Cu` sang `J10.3/4/5`.
5. **Bước 5 — Rail `+3V3_LOGIC` (`0.50 mm`) & Bus `I2C` (`SDA, SCL`):**
   - `+3V3_LOGIC`: từ `U1.1` → `C7/C10` → `J12.1` (`0 via`!) → phân nhánh tới `J9A.1/C12`, `J11.1/J13.1/J14.1/C13`, `R4/R5/R14`, `R1/D2`.
   - `I2C_SDA/SCL` (`U1.3/4`): đi đôi song song tới `J12.3/4` (`0 via`), `R4/R5`, `J11.3/4`, `J9A.6/7`.
6. **Bước 6 — Điều khiển Công suất (`Q2/Q3/Q4`), `DRV8833` Logic, `Servo PWM`, `ADC` & `4× Cliff IR`:**
   - Cụm `J15 ↔ Q4/Q3/Q2/R23..R28/C17A/B`: đi 100% trên `B.Cu` (**0 via!**).
   - `MOT_L/R_IN1..2` (`U1.19/37/36/24`): đi thẳng tới `J5.1..4` và `R6..R9` (khóa `MOT_R_IN2` ở `X ≤ +9.00 mm`).
   - `SRV_LIFT/HEAD_PWM`, `VBAT_SENSE` (`R2/R3/C9`), `IR_EMIT_EN/Q1/R12/R13`, `IR_A_*`, `CLIFF_*` (`R19..R22` ↔ `J11/J13/J14`).
7. **Bước 7 — Đổ đồng `GND` 2 Mặt & Stitching Via:**
   - Đổ đúng `1 zone GND F.Cu` + `1 zone GND B.Cu` (`thermal_reliefs` cho cả SMD & THT, `island_removal_mode = 2`).
   - Rải **`25–35` stitching via `GND`** tập trung tại: sát `U1.40` (`≥ 2 via`), sát chân âm `C1/C2/C3/C7/C14`, dọc biên 2 bên tuyến `SPI/I2S`, quanh `J2/J3/J4`, và hai đầu tấm khiên `GND` dưới `DRV8833` → giữ tổng via toàn board **`≤ 85 via`**.
8. **Bước 8 — Kiểm định Khép kín (0 Ngoại lệ):**
   - Chạy `kicad-cli pcb drc --refill-zones --severity-all` → **0 Error, 0 Unconnected, 0 Silkscreen-over-pad**.
   - Chạy kiểm tra thiết diện track nguồn tự động (`min_w ≥ 0.80 mm` ngoài bán kính `1.5 mm` quanh pad nhỏ).
   - Xuất STEP (`--user-origin 100x100mm`) và chạy **`cad/src/carrier_fit.py`** → **0.000 mm³ giao cắt 3D** với toàn bộ vỏ, `esp_rear_ledge`, `motor_L`, `motor_R`, `MT3608`, `DRV8833`, `BMI160`, `module_tray`, `upper_tray`!
