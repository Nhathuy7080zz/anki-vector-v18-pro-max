# 01 — Đề xuất Độc lập BOM & Schematic — Phe Thực chiến & Dễ sản xuất (Pragmatist)

> **Dự án:** Desktop Companion Robot — Vector v18 Pro Max (`ESP32-S3-WROOM-1-N16R8 CAM`)
> **Vai trò:** Pragmatist (Tối ưu độ gọn, cắt sạch over-engineering, khóa 100% linh kiện sẵn kho tại 4 shop VN, hàn tay 0805/SOT-23/THT dễ làm, chống cắm nhầm tuyệt đối)
> **Phạm vi:** Chặng 1 — Vòng 1 (BOM điện tử, Pinout `U1`, Cây nguồn & Netlist 4 khối mạch cho Carrier PCB 2 lớp `74.70 × 37.80 × 1.20 mm`).

---

## 1. Phê phán thẳng thắn 2 bản cũ (`pcb/v1/` và `pcb/v2/`)

Cả hai bản KiCad hiện có đều **KHÔNG ĐẠT CHUẨN SẢN XUẤT**: bản `pcb/v1/` thì thiếu bảo vệ nguồn/lọc tụ và dính lỗi hết hàng/đụng cơ khí; còn bản `pcb/v2/` là ví dụ điển hình của **over-engineering cẩu thả** — nhồi thêm 19 footprint lên một board chật hẹp nhưng lại chọn linh kiện không có sẵn kho, tạo bẫy cháy chip, và đâm thẳng 3 linh kiện vào gối nhựa cứng `esp_rear_ledge`.

### 1.1. Tấn công trực diện bản `pcb/v2/` (Rườm rà, khó mua, sai 3D chết người, bẫy cháy ESP32)

| Hạng mục lỗi trong `pcb/v2/` | Bằng chứng định lượng & tác hại thực tế | Quyết định cắt bỏ / thay thế của Pragmatist |
|---|---|---|
| **Mạch nguồn + charge-inhibit phình to vô lý (`Q2/Q3/Q4` + `R23..R28` + `C17` + `J15`)** | Nhồi tới **12 linh kiện** (3 transistor + 6 điện trở + 1 tụ + pad 3 chân) đẩy tổng board từ 56 lên **75 footprint (+34%)** trên diện tích khả dụng cực hẹp của carrier `74.7 × 37.8 mm`. | **Cắt sạch `Q3`, `Q4`, `R26`, `R27`, `R28` và bỏ chân `+VBAT_IN` thừa trên `J15`!** Thay bằng mạch **Diode-OR Gate Inhibit + Miller Soft-Start chỉ 6 linh kiện** (`1× AO3401A` + `1× SS14` dùng chung SKU + `3×` trở `10k/100k` dùng chung SKU + `1× 100nF` dùng chung SKU). |
| **Chọn `WPM2341A` không có sẵn kho ở 4 shop VN** | `00_project_baseline.md` §1.2 xác nhận `WPM2341A` **không thấy sẵn kho ở `thegioiic.com`** — tự trói dự án vào 1 con MOSFET không mua được. | Khóa cứng **`AO3401A`** (P-MOSFET 30V 4A SOT-23, `IC11258`) đang tồn **1.221 con** giá **2.772 đ** tại `thegioiic.com` ($R_{DS(on)} \le 85\text{ m}\Omega$ @$-2.5\text{ V}$, $\le 50\text{ m}\Omega$ @$-4.5\text{ V}$). |
| **Tụ gạch `C2 = 470µF 16V SMD7343` (Kemet-D) quá khổ & phát sinh SKU rời** | Vỏ `7.3 × 4.3 × 3.1 mm` (tốn `31.4 mm²`, cao `3.1 mm` **vượt khe `2.90 mm`** vùng `motor_L`), phải mua lẻ 1 mã riêng ở `icdayroi.com` (`10.000đ`), bị ép đặt tại `(-37.8, 1.5)` **đâm xuyên `esp_rear_ledge`** (`AGY-01`). | **Cắt bỏ hoàn toàn SKU `SMD7343`!** Hợp nhất 100% tụ bulk SMD trên carrier về **1 mã duy nhất: `Tụ Tantalum 100µF 10V 1411` (`TAJB107M010RNJ`, Kemet-B, `3.5×2.8×2.1 mm`)** tồn **1.511 con** ở `thegioiic.com` (`7.300đ`). Dùng `2× 100µF` song song (`C2A/C2B`) trên `+5V_ACT` + `3× 100µF` tại tải = **`500 µF`** (dư hơn `470µF`, ESR thấp hơn, thấp hơn `1.0 mm`, dễ luồn khe `B.Cu`). |
| **Bẫy cắm nhầm chết chip `AGY-02` (`J9A` & `J9B` cùng là `SH 5P`)** | Đặt 2 đầu nối `JST-SH 5P` giống y hệt nhau sát cạnh tại `(-14.9, -16.5)` và `(-5.8, -16.5)`: một cổng là `3.3V LCD`, cổng kia chứa **`+5V_ACT`**. Cắm nhầm 1 lần đưa **`+5V_ACT` thẳng vào `GPIO39` (`LCD_SCLK`) → CHÁY ESP32-S3!** | **Cấm tuyệt đối 2 cổng khác điện áp trùng số chân!** Tách `HEAD_BUS` thành **`J9A = SH1.0 7P`** (thuần `3.3V`: LCD SPI + ToF I2C, tồn **588**) và **`J9B = SH1.0 3P`** (chỉ Servo đầu `+5V_ACT`, tồn **58**). Toàn board đạt **Pokayoke 100%**: `3P / 5P / 6P / 7P / 8P` không thể cắm nhầm điện áp! |
| **3 va chạm 3D cứng vào `esp_rear_ledge` (`AGY-01`)** | Đặt `J1 (-39.0, -6.0)`, `C2 (-37.8, 1.5)`, `C14 (-39.0, 8.6)` trên `B.Cu` ngay trong vùng cấm `X ∈ [-42.5, -37.3], |Y| ≤ 11.5` (khe hở = **`0.00 mm`**) — không lắp được PCB xuống vỏ! | Cấm tuyệt đối linh kiện `B.Cu` ở `esp_rear_ledge`. Đưa `J1` (`PH2.0 2P`) lên **`F.Cu`** vùng dưới `upper_tray` (`X ≈ -2.0, Y = -16.45`, khe hở `17.20 mm`); đặt toàn bộ tụ Tantalum vỏ B (`2.1 mm`) trong vùng thoáng `B.Cu` có khe `4.40 mm`. |
| **Bỏ sót `C-04` (`J8`) + thêm `TP6/TP7` thừa + trùng zone GND** | Vẫn giữ `J8` (`PinHeader 1×3` đứng) đụng `upper_tray`; nhét thêm `TP6/TP7` tốn chỗ vô ích (mọi rail đều đo thẳng được trên pad `J1..J3`, chân tụ `C1/C7/C14`, chân `U1`); nhân đôi zone GND (`5 zones`, 2× `F.Cu` + 2× `B.Cu`), vẫn bóp đường nguồn `0.38–0.50 mm`. | **Cắt sạch `TP6/TP7`!** Đổi `J8` sang **`SH1.0 3P` đứng** (dùng chung SKU với `J9B`, dư `8.70 mm` dưới `upper_tray`, chứng minh hình học tại §2.3); khóa chuẩn 2 zone GND duy nhất + `island_removal_mode = 1` + thermal relief cho cả SMD. |

### 1.2. Các lỗi thật bắt buộc phải sửa từ bản `pcb/v1/`

1. **`C-05` (`J9` hết hàng `stock = 0`):** `Đầu SH1.0mm 10P Thẳng Đứng` hết hàng tại `thegioiic.com` → bắt buộc chuyển sang cặp bất đối xứng sẵn kho `J9A (7P)` + `J9B (3P)`. Đồng thời bắt buộc có bước **kiểm định thước kẹp** board `ESP32-S3-CAM` (`58.2 mm` vs `65.5 mm`, lệch đuôi USB-C `+9.6 mm`).
2. **`C-04` (`J8` đụng `upper_tray` & `J7` cạ `corner_notch`):** `J8` (`PinHeader 1×3` đứng + DuPont = `16.5 mm` trong khe `17.2 mm`, còn `0.70 mm` không uốn được dây) → đổi sang `SH1.0 3P` đứng (cao `8.5 mm` kể cả uốn dây, dư `8.70 mm`). `J7` (`PH2.0` mặt dưới tại `(20.1, 15.6)`) cạ `module_tray.corner_notch` (`0.13 mm³`) → dịch tọa độ `J7` lên `(20.20, 16.20)` trên PCB (đẩy `y_min` giắc cái từ `13.4` lên `14.0 mm > 13.5 mm`, sạch va chạm không cần chờ sửa CAD!).
3. **`C-03` (`C2/C3` không lọt khoang `7.6 mm` dưới `module_tray`):** `470µF Ø8×12.5 mm` lớn hơn khe `7.60 mm` → dời hoàn toàn lên carrier PCB dưới dạng tụ Tantalum Kemet-B `100µF 10V` (`C2A, C2B` trên `+5V_ACT` và `C3` trên `+5V_LOGIC`). Lưu ý kiểm tra chiều cao biến trở 3296W của `MT3608` ngoài board (nếu `> 7 mm` thì tháo thay cặp trở dán cố định).
4. **`M-01` & `M-07` (`SS-12D06G5` quá tải & `TP4056` không ngắt tải khi sạc, `J1` không chống ngược cực):** Công tắc trượt chịu dòng thực chỉ `0.5A–2A` nhưng phải gánh `2.5–4.4A` + inrush `1810 µF` tụ → chuyển sang đóng cắt Gate `Q2 (AO3401A)` với dòng qua công tắc chỉ **`38 µA`**, tích hợp soft-start `C17` + tự khóa cứng khi cắm sạc qua `D3 (SS14)`, và đổi `J1` sang giắc phân cực `PH2.0 2P`.
5. **`M-02` (Thiếu decoupling & bulk `+5V_BOARD`):** Bổ sung `C15 (100nF)` trên `+5V_ACT`, `C16 (100nF)` trên `+5V_LOGIC`, và `C14 (100µF 10V)` trên `+5V_BOARD` ngay sau `D1`.
6. **`M-03`, `M-06`, `M-08`, `m-03` (Lỗi DFM/hàn tay):** Nâng 21 pad NC của `U1` từ `1.30/1.00 mm` (annular ring `0.15 mm` dễ bong) lên **`1.60/1.00 mm` (annular ring `0.30 mm` đồng nhất cả 40 chân)**; bật thermal relief cho pad SMD nối GND; không bóp đường nguồn dưới `0.80 mm`; dời toàn bộ nhãn silkscreen cổng ra ngoài vùng che của ESP32 (`|Y| > 14 mm`) + in rõ `S/+/-` và dấu Pin 1.

---

## 2. Bảng BOM Điện tử Tối giản & Khóa Tồn kho 4 Shop VN

**Nguyên tắc tối giản SKU của Pragmatist:**
- Toàn bộ điện trở trên board rút gọn về đúng **4 giá trị chuẩn 0805** (`180Ω`, `1k`, `10k`, `100k`).
- Toàn bộ tụ bulk SMD trên board rút gọn về đúng **1 SKU duy nhất** (`TAJB107M010RNJ 100µF 10V Kemet-B`, bỏ `100µF 6.3V` tồn ít & thiếu derating 5V, bỏ `470µF SMD7343` đắt & quá khổ).
- Toàn bộ bán dẫn trên board chỉ **4 SKU** (`AO3401A`, `MMBT2222A`, `SS14`, `LED Đỏ 0805`) — đều tồn kho `> 1.200 con` tại `thegioiic.com`.
- **Tổng footprint trên Carrier PCB: 65** (giảm **10 footprint** so với `pcb/v2/`, chỉ tăng 9 so với `pcb/v1/` nhưng sửa sạch toàn bộ 12 lỗi điện/cơ khí/nguồn hàng).

### 2.1. Bảng BOM On-Board (Hàn trực tiếp lên Carrier PCB `74.70 × 37.80 × 1.20 mm`)

| Designator | Tên đúng ở 4 shop VN | Shop & Tồn kho xác thực | Giá trị / SL dùng (SL mua) | KiCad Footprint | On-Board? | Lý do chọn / rút gọn |
|---|---|---|---|---|---|---|
| `U1` | Hàng Rào Đực Đơn 2.54mm 40 Chân 1 Hàng Cao 11.2mm Xuyên Lỗ Màu Đen *(dùng để hàn board ESP32-S3)* | `thegioiic.com` — **tồn 8.012** (`798 đ`) | 2×20P (mua **2 thanh**) | `ESP32-S3-CAM_Carrier_2x20_P2.54_Row25.4` (pad `1.60/1.00`) | **Có** | Thân nhựa `2.5 mm` = đúng khe CAD giữa ESP32 và carrier; nâng toàn bộ 40 pad lên annular ring `0.30 mm` (sửa **M-08**). Cắt chân thừa mặt dưới `≤ 1.5 mm`. |
| `Q2` | `AO3401A` MOSFET Kênh P 30V 4A SOT-23 (`IC11258`) | `thegioiic.com` — **tồn 1.221** (`2.772 đ`) | P-MOS 30V 4A / **1** (mua 3) | `Package_TO_SOT_SMD:SOT-23` (`1=G, 2=S, 3=D`) | **Có** | Thay `WPM2341A` không sẵn kho của `pcb/v2/`. $R_{DS(on)} \le 85\text{ m}\Omega$ @$-2.5\text{V}$, chịu đỉnh `4A` (> OCP 3A DW01), hạ dòng công tắc còn `38 µA` (sửa **M-01**). |
| `Q1` | `MMBT2222A` 1P Transistor NPN 40V 0.6A 3 Chân SOT-23 | `thegioiic.com` — **tồn 5.320** (`456 đ`) | NPN 40V 0.6A / **1** (mua 3) | `Package_TO_SOT_SMD:SOT-23` (`1=B, 2=E, 3=C`) | **Có** | Đóng/ngắt low-side 4 LED IR (`80 mA`) để trừ ánh sáng nền. Đã cắt bỏ hoàn toàn `Q3/Q4` thừa của `pcb/v2/`. |
| `D1, D3` | `SS14` SMA Diode Schottky 1A 1N5819 | `thegioiic.com` — **tồn 16.676** (`342 đ`) | 40V 1A / **2** (mua 4) | `Diode_SMD:D_SMA` | **Có** | `D1` chặn dòng ngược USB từ `+5V_BOARD` về `+5V_LOGIC`; `D3` (dùng chung SKU!) đưa `CHG_5V` khóa cứng Gate `Q2` khi sạc (sửa **M-07**, thay cụm `Q3/Q4+3 trở`). |
| `D2` | LED Đỏ 0805 Dán SMD Trong Suốt | `thegioiic.com` — **tồn 43.207** (`262 đ`) | LED Đỏ / **1** (mua 2) | `LED_SMD:LED_0805_2012Metric` | **Có** | Báo nguồn `+3V3_LOGIC` (`1.3 mA`), đặt ngoài vùng che của ESP32. |
| `C1` | Tụ Hóa 470uF 16V 8x12.5mm Xuyên Lỗ | `thegioiic.com` — **tồn 3.177** (`912 đ`) | 470µF 16V / **1** (mua 2) | `Capacitor_THT:CP_Radial_D8.0mm_P3.50mm` | **Có** | Bulk `+VBAT` (VM DRV8833), đặt mặt `B.Cu` trong hốc sâu Zone F (`13.0 mm`, đã PASS 3D `0 mm³` va chạm). Bỏ `C2/C3` loại này (sửa **C-03**). |
| `C2A, C2B, C3, C7, C14` | Tụ Tantalum 100uF 10V 1411 (`TAJB107M010RNJ`, Kemet-B) | `thegioiic.com` — **tồn 1.511** (`7.300 đ`) | 100µF 10V / **5** (mua 7) | `Capacitor_Tantalum_SMD:CP_EIA-3528-21_Kemet-B` | **Có** | **Hợp nhất 1 SKU duy nhất** (thay `470µF 7343` & `100µF 6.3V`). Cao `2.1 mm` lọt mọi khe `B.Cu`, derating $\ge 2\times$ cho rail 5V và $3\times$ cho 3.3V (`C2A/B` `+5V_ACT`, `C3` `+5V_LOGIC`, `C14` `+5V_BOARD`, `C7` `+3V3_LOGIC`). |
| `C8..C13, C15..C17` | Tụ Gốm 0805 100nF (0.1uF) 50V | `thegioiic.com` — **tồn 249.217** (`217 đ`) | 100nF 50V / **9** (mua 15) | `Capacitor_SMD:C_0805_2012Metric` | **Có** | Decoupling toàn bộ 5 rail (`C8` VBAT, `C10/C12/C13` 3V3, `C11` 5V_BOARD, `C15` 5V_ACT, `C16` 5V_LOGIC — sửa **M-02**), lọc ADC `C9`, soft-start Miller `C17` (sửa **M-01**). |
| `R15..R18` | Điện Trở 180 Ohm 0805 1% | `thegioiic.com` — **tồn 3.606** (`95 đ`) | 180Ω 1% / **4** (mua 10) | `Resistor_SMD:R_0805_2012Metric` | **Có** | Hạn dòng 4 LED IR từ `+5V_BOARD` (`~19 mA/LED`, $64\text{ mW} < 125\text{ mW}$). |
| `R1, R12` | Điện Trở 1 KOhm 0805 1% | `thegioiic.com` — **tồn 27.390** (`95 đ`) | 1kΩ 1% / **2** (mua 10) | `Resistor_SMD:R_0805_2012Metric` | **Có** | `R1` hạn dòng LED `D2`; `R12` hạn dòng Base `Q1` (`2.6 mA` bão hòa tốt `80 mA`). |
| `R4..R11, R13, R14, R19..R22, R24` | Điện Trở 10 KOhm 0805 1% | `thegioiic.com` — **tồn 76.744** (`95 đ`) | 10kΩ 1% / **15** (mua 20) | `Resistor_SMD:R_0805_2012Metric` | **Có** | Dùng chung cho pull-up I2C (`R4/R5`), pull-down 4× IN motor (`R6..R9`), 2× servo (`R10/R11`), Base `Q1` (`R13`), pull-up `nSLEEP` (`R14`), 4× tải cliff (`R19..R22`), Gate `Q2`→`SW_EN` (`R24`). (1 con dư dùng off-board cho `LCD_RST`). |
| `R2, R3, R23, R25` | Điện Trở 100 KOhm 0805 1% | `thegioiic.com` — **tồn 14.476** (`95 đ`) | 100kΩ 1% / **4** (mua 10) | `Resistor_SMD:R_0805_2012Metric` | **Có** | `R2/R3` chia đôi `VBAT` → `GPIO1`; `R23` kéo tắt `Q2` (`G-S`); `R25` pull-down `CHG_5V` xả anode `D3` khi rút sạc. |
| `J1, J6, J7` | Đầu PH2.0mm 2 Chân Thẳng Xuyên Lỗ | `thegioiic.com` — **tồn 2.010** (`182 đ`) | PH2.0 2P / **3** (mua 4) | `Connector_JST:JST_PH_B2B-PH-K_1x02_P2.00mm_Vertical` | **Có** | **Dùng chung 1 SKU** cho `J1` (`PWR_IN`, mặt `F.Cu` dưới `upper_tray` chống ngược cực + tháo nhanh) và `J6/J7` (`M_L/M_R`, mặt `B.Cu`, dịch `J7` lên `(20.2, 16.2)` sửa **C-04**). |
| `J8, J9B` | Đầu SH1.0mm 3 Chân Dán SMD Thẳng Đứng (`IC8435`) | `thegioiic.com` — **tồn 58** (`855 đ`) | SH1.0 3P / **2** (mua 3) | `Connector_JST:JST_SH_BM03B-SRSS-TB_1x03-1MP_P1.00mm_Vertical` | **Có** | `J8` (`SRV_LIFT`) + `J9B` (`SRV_HEAD`): dùng chung SKU, cao tổng kể cả uốn dây chỉ `8.5 mm` (dư `8.70 mm` dưới `upper_tray` — sửa **C-04**), chống cắm ngược servo, tách dây xung 5V khỏi `HEAD_LOGIC` (sửa **AGY-02**). |
| `J9A` | Đầu SH1.0mm 7 Chân Dán SMD Thẳng Đứng | `thegioiic.com` — **tồn 588** (`1.254 đ`) | SH1.0 7P / **1** (mua 2) | `Connector_JST:JST_SH_BM07B-SRSS-TB_1x07-1MP_P1.00mm_Vertical` | **Có** | `HEAD_LOGIC` (thuần 3.3V: LCD SPI + ToF I2C). Thay `SH 10P` hết hàng (sửa **C-05**), duy nhất 7P toàn board → **Pokayoke 100%** (sửa **AGY-02**). |
| `J10` | Đầu SH1.0mm 5 Chân Dán SMD Thẳng Đứng | `thegioiic.com` — **tồn 455** (`1.083 đ`) | SH1.0 5P / **1** (mua 2) | `Connector_JST:JST_SH_BM05B-SRSS-TB_1x05-1MP_P1.00mm_Vertical` | **Có** | `SPK` (`MAX98357A`: `+5V_ACT, GND, BCLK, LRCLK, DOUT`). Duy nhất 5P trên toàn board. |
| `J11` | Đầu SH1.0mm 8 Chân Dán SMD Thẳng Đứng | `thegioiic.com` — **tồn 131** (`1.482 đ`) | SH1.0 8P / **1** (mua 2) | `Connector_JST:JST_SH_BM08B-SRSS-TB_1x08-1MP_P1.00mm_Vertical` | **Có** | `ADS1115` (`+3V3, GND, SCL, SDA, A0..A3`). Duy nhất 8P trên toàn board. |
| `J13, J14` | Đầu SH1.0mm 6 Chân Dán SMD Thẳng Đứng | `thegioiic.com` — **tồn 189** (`1.254 đ`) | SH1.0 6P / **2** (mua 3) | `Connector_JST:JST_SH_BM06B-SRSS-TB_1x06-1MP_P1.00mm_Vertical` | **Có** | `CLIFF_L` & `CLIFF_R`. Hai cổng 6P giống hệt cấu trúc pinout (đổi trái/phải không gây cháy hay chạm áp). |
| `J2, J3, J4, J5, J12, J15` | Pad hàn dây SMD trực tiếp trên PCB *(không cần mua linh kiện)* | Không phát sinh mua hàng (`0 đ`) | 6 cụm WirePad (`3/3/6/5/4/2` pad) | Custom `WirePad_SMD_1.6x2.6mm_P2.54mm` | **Có (Pad)** | Cao `0.0 mm`, hàn dây ngắn từ `MT3608` (`J2/J3`), `DRV8833` (`J4/J5`), `BMI160` (`J12`) ở `B.Cu`, và 2 dây tín hiệu `SW_EN/CHG_5V` (`J15`) ở `F.Cu` sát `J1`. |
| `H1, H2, H3` | Lỗ bắt vít M2×6 DIN912 xuống trụ `module_tray` | `thegioiic.com` — ốc M2×6 tồn 1.890 | 3 lỗ Ø2.20 mm | `MountingHole:MountingHole_2.2mm_M2` | **Có (Lỗ)** | Khóa khớp CAD `Δ = 0.000 mm`: `(-1.35, 16.45)`, `(5.10, -16.45)`, `(12.86, -16.45)`. |

### 2.2. Bảng BOM Off-Board (Module, cơ cấu chấp hành, pin, dây cáp & tụ hàn tại tải)

| Designator / Nhóm | Tên đúng ở 4 shop VN | Shop & Tồn kho xác thực | Giá trị / SL | KiCad Footprint (Nếu có symbol `DNP/Off-Board`) | On-Board? | Lý do chọn / lưu ý thực chiến |
|---|---|---|---|---|---|---|
| `MOD_MCU` | ESP32-S3 WROOM N16R8 CAM Mạch Phát Triển Wifi Bluetooth | `thegioiic.com` — **tồn 32** (`171.360 đ`, **đã có sẵn**) | 16MB Flash + 8MB Octal PSRAM / **1** | Cắm hàn xuyên vào `U1` | **Không** | Đã có sẵn. **Bắt buộc đo thước kẹp** chiều dài & khoảng cách Pin 20 ↔ mép USB-C trước khi đặt PCB (**C-05**). |
| `MOD_CAM` | OV2640 Camera Góc 66 Độ Cho ESP32-CAM Dài 75mm | `thegioiic.com` — **tồn 18** (`202.000 đ`, **đã có sẵn**) | FPC 24P 75 mm / **1** | Cắm trực tiếp FPC vào board ESP32-S3 | **Không** | Đã có sẵn. Chỉ cáp FPC đi trong `fpc_channel`; dây `J9A/J9B` tách riêng đi hông `-Y`. |
| `MOD_LCD` | Màn hình LCD SPI 1.54 inch 240x240 IC ST7789 TFT IPS | `icdayroi.com` — **Còn hàng** (`110.000 đ`) | 3.3V SPI / **1** | Nối qua `J9A` | **Không** | Hàn thêm `1× 10k` + `1× 100nF` (lấy từ gói dự phòng 0805) cho `LCD_RST`, nối `CS → GND` ngay tại đầu. |
| `MOD_TOF` | VL53L0X Cảm Biến Khoảng Cách TOF Laser Radar GY-530 | `dientutuyetnga.com` (`35.000đ`, đặt) / dự phòng **`thegioiic.com` tồn 75** (`44.460 đ`) | I2C `0x29`, 3.3V / **1** | Nối qua `J9A` | **Không** | Ưu tiên mua `thegioiic.com` (tồn thật **75**) để gom đơn và không phải chờ nhập hàng như `dientutuyetnga`. |
| `MOD_IMU` | Cảm biến gyroscope 6 trục GY-BMI160 | `icdayroi.com` — **Còn hàng** (`45.000 đ`) | I2C `0x69`, 3.3V / **1** | Hàn dây ngắn lên `J12` (`B.Cu`) | **Không** | Nằm trên `module_tray` dưới carrier (`X∈[1,14]`). |
| `MOD_ADC` | ADS1115 Mạch Chuyển Đổi ADC | `linhkienthuduc.com` — **Còn 17** (`70.000 đ`) | I2C `0x48`, 3.3V / **1** | Nối qua `J11` | **Không** | Đọc 4 kênh analog `TCRT5000`; nối `ADDR → GND` tại module. |
| `CLIFF1..4` | TCRT5000 Cảm Biến Hồng Ngoại Phản Xạ | `thegioiic.com` — **tồn 401** (`4.560 đ`) | Cảm biến trần / **4** | Nối qua `J13, J14` | **Không** | Bản trần không LM393 để đọc analog + bù ánh sáng nền qua `Q1`. |
| `MOD_AMP` | Mạch khuếch đại âm thanh MAX98357 I2S Class D | `icdayroi.com` — **Còn hàng** (`75.000 đ`) | 5V I2S, Adafruit #3006 / **1** | Nối qua `J10` | **Không** | `GAIN` hở (9 dB), `SD` mặc định. |
| `SPK1` | SPK-204 Loa 8 Ohm 1W 20mm | `thegioiic.com` — **tồn 354** (`6.840 đ`) | 8Ω 1W, Ø20×4.3 / **1** | Nối trực tiếp cọc loa `MAX98357A` | **Không** | Sẵn hàng, nhỏ gọn dưới lưới lưng. |
| `MOD_DRV` | Mạch điều khiển động cơ DC DRV8833 | `icdayroi.com` — **Còn hàng** (`14.000 đ`) | VM 2.7–10.8V / **1** | Hàn dây ngắn lên `J4, J5` (`B.Cu`) | **Không** | Dán 1 lớp phim Kapton lên lưng module vì khe tới mặt dưới carrier chỉ `0.40 mm`. |
| `M_L, M_R` | GA12-N20 Động Cơ Giảm Tốc 6VDC, 100 rpm, Trục 3mm | `thegioiic.com` — **tồn 98** (`67.260 đ`) | 6V (chạy `+VBAT`) / **2** | Nối qua `J6, J7` | **Không** | Chạy thẳng `+VBAT` tránh brownout. |
| `SRV1, SRV2` | SG90 Động Cơ Servo 180 Độ, 1.2-2.4 Kg.cm, 4.8 → 6V | `thegioiic.com` — **tồn 476** (`29.640 đ`) | 5V / **2** | Nối qua `J8, J9B` | **Không** | Cắt đầu DuPont cồng kềnh, hàn nối vào cáp `SH1.0-3P` + ống co nhiệt Ø2mm (gọn khoang, chống tuột, hết đụng `upper_tray`). |
| `BAT1` | Pin Lipo 1200mAh 603450 | `dientutuyetnga.com` — **Còn hàng (web cho đặt)** (`77.000 đ`) | 1S 3.7V 1200mAh / **1** | Hàn vào `TP4056 B+/B-` | **Không** | Thay thế cùng shop: `523450 1000mAh` (`70.000đ`). |
| `MOD_CHG` | Mạch sạc bảo vệ pin lithium TP4056 1A cổng TYPE-C | `icdayroi.com` — **Còn hàng** (`10.000 đ`) | 1A + DW01/FS8205 / **1** | `OUT+/OUT-` → `J1`; `IN+` → `J15.2` | **Không** | Lấy tín hiệu `CHG_5V` từ pad `IN+` để tự khóa `Q2` khi sạc (**M-07**). |
| `SW1` | SS-12D06G5 Công Tắc Trượt 3 Chân Xuyên Lỗ ON-ON 1P2T | `thegioiic.com` — **tồn 935** (`3.420 đ`) | SPDT, tải thực `38 µA` / **1** | `COM` → `J15.1`; `ON` → `GND` (`TP4056 OUT-`) | **Không** | Chỉ đóng cắt tín hiệu Gate `Q2` (`38 µA`) → bất tử tiếp điểm (**M-01**). |
| `MOD_BST1, 2` | MT3608 Mạch Tăng Áp Mini 2A | `thegioiic.com` — **tồn 111** (`11.400 đ`) | `#1=5.0V`, `#2=5.2V` / **2** | Hàn dây ngắn lên `J2, J3` (`B.Cu`) | **Không** | Đặt dưới `module_tray` (khe `7.60 mm`). **Kiểm tra thực tế chiều cao biến trở 3296W**: nếu `> 7 mm`, tháo thay cặp trở 0805 cố định (`10k/75k` → `5.1V`). |
| `C4, C5, C6` | Tụ Hóa 100uF 16V 5x11mm Xuyên Lỗ | `thegioiic.com` — **tồn 7.782** (`513 đ`) | 100µF 16V / **3** (mua 5) | Off-Board (`DNP`) | **Không** | Hàn tại tải: `C4` sát `SG90 LIFT`, `C5` sát `SG90 HEAD`, `C6` sát `MAX98357A Vin`. |
| `C_M1, C_M2` | Tụ Gốm Tròn 100nF (0.1uF) 50V | `thegioiic.com` — **tồn 22.285** (`144 đ`) | 100nF 50V / **2** (mua 10) | Off-Board (`DNP`) | **Không** | Hàn trực tiếp 2 cực mỗi motor `N20` dập nhiễu chổi than. |
| `CAB_SH` | Dây Bus `SH1.0mm` dài 20cm (2 đầu): **3P, 5P, 6P, 7P, 8P** | `dientutuyetnga.com` — Có bán (`3.700–5.500 đ/sợi`) | Mỗi loại **1 sợi** (cắt đôi được 2 đầu!) | Nối vào `J8/J9B (3P)`, `J10 (5P)`, `J13/J14 (6P)`, `J9A (7P)`, `J11 (8P)` | **Không** | **Bỏ hoàn toàn cáp `10P`!** Riêng 1 sợi `3P 20cm` cắt đôi đủ cho cả `J8` & `J9B`; 1 sợi `6P 20cm` cắt đôi đủ cho cả `J13` & `J14`. |
| `CAB_PH` | `Cable PH2.0-2P 20CM` *(+ dây 22AWG silicon cho `J1`)* | `icdayroi.com` — Có bán (`1.400 đ`) + `thegioiic.com` dây 22AWG tồn 838 | **3 sợi** (`J6, J7` và cắt ngắn 3 cm nối 22AWG cho `J1`) | Nối vào `J1, J6, J7` | **Không** | Dùng chung 1 loại đầu cái `PH2.0-2P`; dây `J1` nối ruột `22AWG` sát đầu cái để giảm sụt áp nguồn tổng. |

### 2.3. Chứng minh xử lý dứt điểm 4 đầu nối điểm nóng (`J9`, `J8`, `J1/J15`, `J7`)

1. **`J9` (`C-05` + `AGY-02`):** Đổi `SH 10P` hết hàng thành **`J9A` (`SH1.0 7P`, tồn 588)** + **`J9B` (`SH1.0 3P`, tồn 58)**. `J9A` chỉ mang tín hiệu & nguồn `3.3V` (LCD + ToF); `J9B` chỉ mang nguồn xung `+5V_ACT` + PWM servo đầu. Không cổng nào khác điện áp trên toàn board có trùng số chân (`3P, 5P, 6P, 7P, 8P`) → **chống cắm nhầm tuyệt đối bằng cơ khí (Pokayoke 100%)**, đồng thời tách nhiễu dòng xung servo khỏi đường SPI 40MHz & I2C.
2. **`J8` (`C-04` — Tại sao PHẢI dùng `SH1.0 3P` chứ KHÔNG dùng `PinHeader 1×3` nằm ngang):**
   - Dải mép `+Y` của carrier PCB giữa hàng chân `U1` (`Y = 12.70 + 1.27 = 13.97 mm`) và mép board (`Y = 18.90 mm`) chỉ rộng **`4.93 mm`**.
   - Một giắc DuPont 3P tiêu chuẩn rộng **`7.62 mm`** và dài **`14.0 mm`** (chưa kể bán kính uốn dây `5 mm`):
     - Nếu xếp 3 chân dọc `Y` để chân ngang hướng `±X` → `7.62 mm > 4.93 mm`, **KHÔNG LỌT DẢI MÉP!**
     - Nếu xếp 3 chân dọc `X` để chân ngang hướng `+Y` → giắc dài `14 + 5 = 19 mm` đẩy ra tới `Y = 35.4 mm`, **ĐÂM XUYÊN VÁCH HÔNG THÂN ROBOT!**
     - Hướng `-Y` → **ĐÂM THẲNG VÀO THÂN ESP32-S3!**
   - Do đó, đổi `J8` sang **`SH1.0 3P` thẳng đứng** (dùng chung SKU với `J9B`) là **lựa chọn duy nhất đúng hình học**: rộng chỉ `3.2 mm`, cao kể cả giắc cái và uốn dây `8.5 mm` < `17.20 mm` (dư **`8.70 mm`** dưới `upper_tray`), chống cắm ngược cực servo, và không phát sinh thêm SKU `Jump Đực Cong 40P`. (Vì `J8` và `J9B` cùng 100% pinout `1=SIG, 2=+5V_ACT, 3=GND`, cắm tráo 2 servo hoàn toàn không gây cháy hay chập!).
3. **`J1` + `J15` (`M-07` + `AGY-01`):**
   - `J1` dùng **`PH2.0 2P` đứng** (chống ngược cực 100%, chịu `2A` liên tục / `3.5A` đỉnh ngắn, chung SKU với `J6/J7`), đặt trên **`F.Cu`** ở vùng dưới `upper_tray` (`X ≈ -2.0, Y = -16.45`, khe hở `17.20 mm` > `12.0 mm` giắc+dây → dư `5.20 mm`, tránh tuyệt đối `esp_rear_ledge` ở `B.Cu`!).
   - `J15` thu gọn còn **2 pad hàn SMD (`SW_EN`, `CHG_5V`)** trên `F.Cu` sát `J1` (`0 đ`, `0 SKU`, dòng `< 0.5 mA`). Kể cả hàn chéo 2 dây này cũng không cháy mạch (dòng tối đa `0.5 mA`).
4. **`J7` (`C-04`):** Dịch tọa độ `J7` (`PH2.0 2P` trên `B.Cu`) từ `(20.10, 15.60)` sang **`(20.20, 16.20)`** → mép `-Y` giắc cái `PHR-2` nâng từ `13.40 mm` lên `14.00 mm > 13.50 mm` (`corner_notch.y_min`), hết va chạm mà vẫn cách thân tụ `C1` (`(27.50, 14.40)`) `≥ 0.70 mm`.

---

## 3. Bảng Pinout ESP32-S3-WROOM-1-N16R8 (40 chân `U1`)

- **Quy ước hình học `U1`:** 2 hàng `2×20`, bước chân `2.54 mm`, khoảng cách 2 hàng `25.40 mm` (`|Y| = 12.70 mm`), `Pin 1` ở phía ăng-ten (`X = +8.95`), `Pin 20` ở phía cổng USB-C (`X = -39.31`). **Tất cả 40 pad** dùng kích thước đồng nhất **`Ø1.60 mm / drill Ø1.00 mm` (annular ring `0.30 mm`)** chống bong pad khi hàn tay (**M-08**).
- **Tổng sử dụng:** `16 GPIO` nối ra carrier (gồm `14 GPIO` riêng + `2 GPIO` I2C dùng chung SCCB camera) + `3 chân nguồn (3V3, 5V, GND)` = **19 chân nối**, **21 chân NC** (không nối bất kỳ net nào).

### 3.1. Bảng ánh xạ đầy đủ 40 chân `U1`

| Pin # (Hàng +Y, Trái) | Tên chân Board | Net Carrier PCB | Trạng thái / Ràng buộc | Pin # (Hàng −Y, Phải) | Tên chân Board | Net Carrier PCB | Trạng thái / Ràng buộc |
|---:|---|---|---|---|---|---|---|
| **1** | `3V3` | `+3V3_LOGIC` | Ngõ ra LDO 3.3V on-board (`C7` 100µF + `C10` 100nF sát chân) | **21** | `GPIO43` | **NC** | UART0 TX ↔ CH340 (giữ sạch nạp code/log) |
| **2** | `EN` | **NC** | Nút RESET + RC sẵn trên board ESP32 | **22** | `GPIO44` | **NC** | UART0 RX ↔ CH340 (giữ sạch nạp code/log) |
| **3** | `GPIO4` | `I2C_SDA` | Bus I2C chung (`OV2640` `0x30`, `VL53L0X` `0x29`, `BMI160` `0x69`, `ADS1115` `0x48`), `R4=10k` | **23** | `GPIO1` | `VBAT_SENSE` | `ADC1_CH0` (dùng được khi bật Wi-Fi), chia áp `100k/100k` + `C9 100nF` (`max 2.10V`) |
| **4** | `GPIO5` | `I2C_SCL` | Bus I2C chung, `R5=10k` pull-up lên `+3V3_LOGIC` | **24** | `GPIO2` | `MOT_R_IN2` | PWM `DRV8833 BIN2`, `R9=10k` pull-down |
| **5** | `GPIO6` | **NC** | Camera DVP `VSYNC` — **CẤM dùng** | **25** | `GPIO42` | `I2S_LRCLK` | I2S `LRCLK` → `MAX98357A` (`J10.4`) |
| **6** | `GPIO7` | **NC** | Camera DVP `HREF` — **CẤM dùng** | **26** | `GPIO41` | `I2S_BCLK` | I2S `BCLK` → `MAX98357A` (`J10.3`) |
| **7** | `GPIO15` | **NC** | Camera DVP `XCLK` — **CẤM dùng** | **27** | `GPIO40` | `I2S_DOUT` | I2S `DIN` → `MAX98357A` (`J10.5`) (khe SD on-board không cắm thẻ) |
| **8** | `GPIO16` | **NC** | Camera DVP `Y9` — **CẤM dùng** | **28** | `GPIO39` | `LCD_SCLK` | SPI 40MHz → `ST7789` (`J9A.3`) (output, pull-up SD vô hại) |
| **9** | `GPIO17` | **NC** | Camera DVP `Y8` — **CẤM dùng** | **29** | `GPIO38` | `LCD_MOSI` | SPI 40MHz → `ST7789` (`J9A.4`) (output, pull-up SD vô hại) |
| **10** | `GPIO18` | **NC** | Camera DVP `Y7` — **CẤM dùng** | **30** | `GPIO37` | **NC** | **Octal PSRAM — CẤM TUYỆT ĐỐI** |
| **11** | `GPIO8` | **NC** | Camera DVP `Y4` — **CẤM dùng** | **31** | `GPIO36` | **NC** | **Octal PSRAM — CẤM TUYỆT ĐỐI** |
| **12** | `GPIO3` | `SRV_LIFT_PWM` | **Strap JTAG** (vô hại khi chưa đốt eFuse), `R10=10k` pull-down chống giật | **32** | `GPIO35` | **NC** | **Octal PSRAM — CẤM TUYỆT ĐỐI** |
| **13** | `GPIO46` | `SRV_HEAD_PWM` | **Strap ROM-log/boot** (yêu cầu `LOW`), `R11=10k` pull-down | **33** | `GPIO0` | `LCD_DC` | **Strap BOOT** (`HIGH` khi chạy), ngõ vào CMOS trở kháng cao `ST7789` không kéo thấp |
| **14** | `GPIO9` | **NC** | Camera DVP `Y3` — **CẤM dùng** | **34** | `GPIO45` | `IR_EMIT_EN` | **Strap `VDD_SPI`** (bắt buộc `LOW` chọn 3.3V), `R12 1k + R13 10k = 11kΩ` kéo chắc `LOW` |
| **15** | `GPIO10` | **NC** | Camera DVP `Y5` — **CẤM dùng** | **35** | `GPIO48` | **NC** | LED `WS2812` on-board — không đưa xuống carrier |
| **16** | `GPIO11` | **NC** | Camera DVP `Y2` — **CẤM dùng** | **36** | `GPIO47` | `MOT_R_IN1` | PWM `DRV8833 BIN1` (`VDD_SPI = 3.3V ≥ V_IH 2V`), `R8=10k` pull-down |
| **17** | `GPIO12` | **NC** | Camera DVP `Y6` — **CẤM dùng** | **37** | `GPIO21` | `MOT_L_IN2` | PWM `DRV8833 AIN2`, `R7=10k` pull-down |
| **18** | `GPIO13` | **NC** | Camera DVP `PCLK` — **CẤM dùng** | **38** | `GPIO20` | **NC** | **USB Native D+** — giữ sạch cho cổng USB-C #2 |
| **19** | `GPIO14` | `MOT_L_IN1` | PWM `DRV8833 AIN1`, `R6=10k` pull-down | **39** | `GPIO19` | **NC** | **USB Native D−** — giữ sạch cho cổng USB-C #2 |
| **20** | `5V` | `+5V_BOARD` | Ngõ vào `~4.85V` sau `D1 (SS14)` (`C11` 100nF + `C14` 100µF sát nhánh) | **40** | `GND` | `GND` | Mass chính về mặt đồng 2 lớp |

### 3.2. Kiểm chứng an toàn Bus I2C & Cổng kiểm định thước kẹp (`C-05`)

- **Bảng địa chỉ I2C (`GPIO4/5`, 0 trùng lặp):** `OV2640` (`0x30`, on-board) | `VL53L0X GY-530` (`0x29`, đầu) | `GY-BMI160` (`0x69`, thân; kể cả bản `0x68` vẫn không trùng) | `ADS1115` (`0x48`, `ADDR→GND`). Pull-up duy nhất `R4/R5 = 10k` trên carrier (tránh tụt tổng trở `< 2k` khi ghép song song pull-up 10k sẵn trên 3 module; nếu đo thực tế `> 5k` chỉ việc thay cùng footprint 0805 sang `4.7k`).
- **Cổng kiểm định thước kẹp BẮT BUỘC trước khi đặt PCB (`C-05`):** Đo trực tiếp board `ESP32-S3-CAM` thật đang cầm trên tay 4 thông số: `(1)` khoảng cách 2 hàng chân `= 25.40 mm?`, `(2)` khoảng cách `Pin 20 ↔ mép cổng USB-C` (`~1.2 mm` bản ngắn `58.2–59.1 mm` hay `~10.8 mm` bản dài `65.5 mm` — nếu rơi vào bản `65.5 mm`, phải dời `U1` về trước hoặc cập nhật CAD trước khi xuất Gerber!), `(3)` chiều dài `Pin 1 ↔ đầu ăng-ten`, `(4)` tâm 2 cổng USB-C `Y = ±7.0 mm`.

---

## 4. Cây nguồn & Netlist đầy đủ theo 4 Khối mạch

### 4.1. Sơ đồ Cây nguồn tối giản (Bảo vệ công tắc + Tự ngắt sạc + Tách nhiễu 3 nhánh)

```
USB-C (Sạc 5V) ──► TP4056 (IN+) ──┬──► CHG_5V (J15.2) ──► R25(100k)→GND
                      │           └──► D3 (SS14) ──► Q2_GATE (Khóa cứng Q2 khi sạc!)
                 B+/B- (Pin 603450 3.7V 1200mAh)
                      │  (DW01 + FS8205, OCP ~3A)
                  OUT+/OUT-
                      │  (Cáp 22AWG → J1 PH2.0 2P phân cực trên F.Cu)
                 +VBAT_IN ──┬── R23(100k) ──► Q2_GATE ── R24(10k) ──► SW_EN (J15.1) ──► SS-12D06G5 ──► GND
                            │                    │   (dòng qua công tắc chỉ 38 µA!)
                            └── [S] Q2 (AO3401A) [D]──┬── C17 (100nF, nối G↔D: Miller Soft-Start ~1.5 ms)
                                                      │
                                                    +VBAT (3.0–4.2V, ngắt 100% khi OFF hoặc đang sạc)
         ┌──────────────────────┬─────────────────────┼──────────────────────┬────────────────────────┐
         │                      │                     │                      │                        │
   R2(100k)/R3(100k)      C1(470µF THT)         MT3608 #1 (J2)         MT3608 #2 (J3)          DRV8833 VM (J4.1)
   + C9(100nF)            + C8(100nF)           (chỉnh 5.0V)           (chỉnh 5.2V)            (2× N20 chạy thẳng)
         │                                            │                      │
  GPIO1 (VBAT_SENSE)                               +5V_ACT               +5V_LOGIC
  (0 µA rò khi OFF!)                         C2A+C2B (2×100µF 10V)      C3 (100µF 10V)
                                             + C15 (100nF)              + C16 (100nF)
                                                │                            │
                                                ├── J8  (SG90 LIFT + C4)     D1 (SS14, chặn ngược USB)
                                                ├── J9B (SG90 HEAD + C5)     │
                                                └── J10 (MAX98357  + C6)  +5V_BOARD (~4.85V)
                                                                          C14 (100µF 10V) + C11 (100nF)
                                                                             ├── U1.20 (5V) ──► LDO 3.3V on-board
                                                                             │                      │
                                                                             │                  +3V3_LOGIC
                                                                             │                  C7(100µF 10V) + C10/C12/C13(100nF)
                                                                             │                  R1(1k)→D2(LED)→GND
                                                                             │                  ├─ J9A (LCD + VL53L0X)
                                                                             │                  ├─ J11 (ADS1115), J12 (BMI160)
                                                                             │                  └─ R4/R5(I2C), R14(nSLEEP), J13/J14(PT)
                                                                             └── R15..R18 (4× 180Ω) → 4× LED IR → IR_SW → Q1(MMBT2222A) → GND
```

### 4.2. Chứng minh Toán học khi Cắt giảm & Tối giản (Chặn đứng mọi nghi vấn kỹ thuật)

1. **Mạch công tắc & Charge-Inhibit 6 linh kiện (`Q2 AO3401A` + `D3 SS14` + `R23..R25` + `C17`):**
   - **Công tắc OFF, không sạc (`CHG_5V = 0V`):** `R23 (100k)` kéo `V_G = V_BAT_IN` → $V_{GS} = 0\text{ V}$ → `Q2` ngắt hoàn toàn ($I_{leak} < 1\ \mu\text{A}$). Cầu chia áp `R2/R3` đặt sau `Q2.D` nên dòng tiêu thụ tĩnh khi tắt máy bằng **`0 µA`** (không xả cạn pin khi cất giữ).
   - **Công tắc ON, không sạc (`CHG_5V = 0V`):** `D3` phân cực ngược (chặn hoàn toàn nhánh `CHG_5V`). Cầu chia áp `R23 (100k)` & `R24 (10k)` đặt:
     $$V_G = V_{BAT\_IN} \cdot \frac{10\text{k}}{110\text{k}} = 0.091 \cdot V_{BAT\_IN}$$
     - Tại pin đầy `4.2V`: $V_{GS} = -3.82\text{ V}$ ($R_{DS(on)} \approx 55\text{ m}\Omega$); dòng qua công tắc `SS-12D06G5` chỉ $I_{SW} = 4.2 / 110\text{k} = \mathbf{38.2\ \mu\text{A}}$ (giảm **> 65.000 lần** so với `2.5A` cũ!).
     - Tại pin yếu `3.0V`: $V_{GS} = -2.73\text{ V}$ (sâu hơn ngưỡng đặc tính `-2.5V` của `AO3401A`, $R_{DS(on)} \le 80\text{ m}\Omega$). Tại đỉnh thực tế `2.5A`, sụt áp $\Delta V = 2.5 \times 0.08 = 0.20\text{ V} \Rightarrow V_{BAT} = 2.80\text{ V}$ (vẫn lớn hơn `V_min = 2.7V` của `DRV8833` và `2.0V` của `MT3608`).
     - **Nhiệt độ `Q2` (SOT-23, $R_{\theta JA} \approx 200^\circ\text{C/W}$):** Dòng điển hình `0.8A` → $P = 0.8^2 \times 0.06 = \mathbf{0.038\text{ W}}$ ($\Delta T \approx 7.6^\circ\text{C}$); đỉnh ngắn `2.5A` → $P = \mathbf{0.40\text{ W}}$ (xung ngắn `< 0.5s`, nằm xa trong giới hạn `I_D = 4A` liên tục / `15A` xung).
   - **Soft-start Miller chống inrush (`C17 = 100nF` nối `Gate–Drain`):** Khi gạt ON, dòng xả Gate trong vùng tuyến tính $I_G \approx \frac{V_G}{R_{24}} \approx \frac{2.5\text{V}}{10\text{k}} = 0.25\text{ mA}$ bị hồi tiếp âm qua `C17` kẹp tốc độ tăng áp tại `+VBAT` ở:
     $$\frac{dV}{dt} \approx \frac{I_G}{C_{17}} = \frac{0.25\text{ mA}}{100\text{ nF}} = 2.5\text{ V/ms} \implies t_{ramp}(3.7\text{V}) \approx \mathbf{1.5\text{ ms}}$$
     Dòng nạp tụ bulk `C1 = 470µF` bị phẳng hóa còn $I_{inrush} = 470\mu\text{F} \times 2.5\text{ V/ms} \approx \mathbf{1.18\text{ A}}$ — nằm gọn dưới OCP `3A` của DW01!
   - **Cắm sạc USB-C (`CHG_5V ∈ [4.50, 5.25]V`), kể cả công tắc đang ON:**
     - Dòng qua `D3 (SS14)` vào `R24 (10k)` là $I_{D3} \approx \frac{4.7\text{V}}{10\text{k}} = \mathbf{0.47\text{ mA}}$. Tại `0.47 mA`, sụt áp thuận `SS14` chỉ $V_f \approx \mathbf{0.20\text{ V}}$.
     - Ngay cả trường hợp nguồn USB sụt tệ nhất `4.50 V` và pin đã đầy `4.20 V`: $V_G = 4.50 - 0.20 = \mathbf{4.30\text{ V}} > 4.20\text{ V} \implies V_{GS} = \mathbf{+0.10\text{ V}} > 0\text{ V}$ (xa ngưỡng mở `-0.5V` của `AO3401A`) → **`Q2` KHÓA CỨNG 100%**, ngắt sạch toàn bộ tải robot để `TP4056` sạc đầy và tự ngắt đúng chuẩn `100 mA`!
     - Dòng rò qua `R23 (100k)` về `+VBAT_IN` ở `5.0V` chỉ $\frac{4.80 - 4.20}{100\text{k}} = \mathbf{6\ \mu\text{A}}$ — nhỏ hơn dòng tiêu thụ nội của chính mạch bảo vệ `DW01 + TP4056` (`~5–10 µA`) và nhỏ hơn dòng tự xả của cell 1200mAh (`~16 µA`), hoàn toàn không thể làm phồng pin hay cản trở ngưỡng ngắt `100.000 µA` của `TP4056`.
2. **Thay tụ gạch `470µF SMD7343` bằng `C2A + C2B` (`2× 100µF 10V Kemet-B`) trên `+5V_ACT` & `C3/C14` (`100µF 10V`) trên `+5V_LOGIC/+5V_BOARD`:**
   - Rail `+5V_ACT`: `C2A + C2B` (`200 µF` trên carrier) + `C4 + C5 + C6` (`300 µF` tại tải) = **`500 µF`** (lớn hơn `470 µF` của `pcb/v2/`, ESR ghép song song giảm một nửa còn `~0.25 Ω`). Với bước tải đỉnh `0.72 A` trong `50 µs` hồi đáp MT3608: $\Delta V = \frac{0.72 \times 50\mu}{500\mu} + 0.72 \times 0.25 = 0.072 + 0.180 = \mathbf{0.25\text{ V}}$ → rail giữ `4.75 V`, sạch hoàn toàn cho SG90 & MAX98357A.
   - Rail `+5V_BOARD`: `C14` (`100 µF 10V` ngay sau `D1`) đệm xung `80 mA` 4 LED IR + phần dư xung Wi-Fi TX sau `C7` (`100 µF 10V` trên `+3V3_LOGIC`). Tại bước tải xấu nhất `0.35 A` trong `50 µs`: $\Delta V_C = 0.175\text{ V}$, áp `+5V_BOARD` vẫn $\ge 4.50\text{ V}$ (dư `1.20 V` headroom cho LDO 3.3V).

### 4.3. Netlist chi tiết từng chân theo 4 Khối mạch

#### Khối 1: `power` — Nguồn, Công tắc MOSFET, Tự ngắt sạc & Lọc
- `J1 (PH2.0 2P, F.Cu)`: `1 = +VBAT_IN`, `2 = GND`
- `J15 (WirePad 1×2, F.Cu)`: `1 = SW_EN`, `2 = CHG_5V`
- `Q2 (AO3401A, B.Cu)`: `1(G) = Q2_GATE`, `2(S) = +VBAT_IN`, `3(D) = +VBAT`
- `D3 (SS14, B.Cu)`: `A(2) = CHG_5V`, `K(1) = Q2_GATE`
- `R23 (100k)`: `1 = +VBAT_IN`, `2 = Q2_GATE`
- `R24 (10k)`: `1 = Q2_GATE`, `2 = SW_EN`
- `R25 (100k)`: `1 = CHG_5V`, `2 = GND`
- `C17 (100nF)`: `1 = Q2_GATE`, `2 = +VBAT`
- `C1 (470µF THT, B.Cu Zone F)`: `1(+) = +VBAT`, `2(-) = GND`
- `C8 (100nF)`: `1 = +VBAT`, `2 = GND`
- `R2 (100k)`: `1 = +VBAT`, `2 = VBAT_SENSE` | `R3 (100k)`: `1 = VBAT_SENSE`, `2 = GND` | `C9 (100nF)`: `1 = VBAT_SENSE`, `2 = GND`
- `J2 (MT3608_ACT, 3-pad B.Cu)`: `1 = +VBAT`, `2 = GND`, `3 = +5V_ACT`
- `C2A, C2B (2× 100µF 10V Kemet-B, B.Cu)`: `1(+) = +5V_ACT`, `2(-) = GND` | `C15 (100nF)`: `1 = +5V_ACT`, `2 = GND`
- `J3 (MT3608_LOGIC, 3-pad B.Cu)`: `1 = +VBAT`, `2 = GND`, `3 = +5V_LOGIC`
- `C3 (100µF 10V Kemet-B, B.Cu)`: `1(+) = +5V_LOGIC`, `2(-) = GND` | `C16 (100nF)`: `1 = +5V_LOGIC`, `2 = GND`
- `D1 (SS14, B.Cu)`: `A(2) = +5V_LOGIC`, `K(1) = +5V_BOARD`
- `C14 (100µF 10V Kemet-B, B.Cu)`: `1(+) = +5V_BOARD`, `2(-) = GND` | `C11 (100nF)`: `1 = +5V_BOARD`, `2 = GND`
- `C7 (100µF 10V Kemet-B, B.Cu)`: `1(+) = +3V3_LOGIC`, `2(-) = GND` | `C10, C12, C13 (3× 100nF)`: `1 = +3V3_LOGIC`, `2 = GND`
- `R1 (1k)`: `1 = +3V3_LOGIC`, `2 = LED_PWR_A` | `D2 (LED Đỏ 0805, F.Cu)`: `A(2) = LED_PWR_A`, `K(1) = GND`

#### Khối 2: `mcu` — ESP32-S3 Core
- `U1` (40 chân, `F.Cu`): Nối đúng 19 chân theo Bảng §3.1 (`1=+3V3_LOGIC`, `3=I2C_SDA`, `4=I2C_SCL`, `12=SRV_LIFT_PWM`, `13=SRV_HEAD_PWM`, `19=MOT_L_IN1`, `20=+5V_BOARD`, `23=VBAT_SENSE`, `24=MOT_R_IN2`, `25=I2S_LRCLK`, `26=I2S_BCLK`, `27=I2S_DOUT`, `28=LCD_SCLK`, `29=LCD_MOSI`, `33=LCD_DC`, `34=IR_EMIT_EN`, `36=MOT_R_IN1`, `37=MOT_L_IN2`, `40=GND`). 21 chân còn lại gán `No-Connect` (`ERC = 0`).

#### Khối 3: `motion` — Motor N20 (`DRV8833`) & 2× Servo `SG90`
- `J4 (DRV_PWR, 6-pad B.Cu)`: `1 = +VBAT`, `2 = GND`, `3 = MOT_L_P`, `4 = MOT_L_N`, `5 = MOT_R_P`, `6 = MOT_R_N`
- `J5 (DRV_CTRL, 5-pad B.Cu)`: `1 = MOT_L_IN1`, `2 = MOT_L_IN2`, `3 = MOT_R_IN1`, `4 = MOT_R_IN2`, `5 = DRV_nSLEEP`
- `R6 (10k)`: `MOT_L_IN1 ↔ GND` | `R7 (10k)`: `MOT_L_IN2 ↔ GND` | `R8 (10k)`: `MOT_R_IN1 ↔ GND` | `R9 (10k)`: `MOT_R_IN2 ↔ GND`
- `R14 (10k)`: `+3V3_LOGIC ↔ DRV_nSLEEP`
- `J6 (M_L, PH2.0 2P, B.Cu Zone B)`: `1 = MOT_L_P`, `2 = MOT_L_N`
- `J7 (M_R, PH2.0 2P, B.Cu Zone F tại (20.2, 16.2))`: `1 = MOT_R_P`, `2 = MOT_R_N`
- `J8 (SRV_LIFT, SH1.0 3P, F.Cu)`: `1 = SRV_LIFT_PWM`, `2 = +5V_ACT`, `3 = GND` | `R10 (10k)`: `SRV_LIFT_PWM ↔ GND`
- `J9B (SRV_HEAD, SH1.0 3P, F.Cu)`: `1 = SRV_HEAD_PWM`, `2 = +5V_ACT`, `3 = GND` | `R11 (10k)`: `SRV_HEAD_PWM ↔ GND`

#### Khối 4: `sensors` — I2C, Head Logic Bus, Audio I2S & 4× Cliff IR
- `R4 (10k)`: `+3V3_LOGIC ↔ I2C_SDA` | `R5 (10k)`: `+3V3_LOGIC ↔ I2C_SCL`
- `J9A (HEAD_LOGIC, SH1.0 7P, F.Cu — THUẦN 3.3V)`: `1 = +3V3_LOGIC`, `2 = GND`, `3 = LCD_SCLK`, `4 = LCD_MOSI`, `5 = LCD_DC`, `6 = I2C_SDA`, `7 = I2C_SCL`
- `J10 (SPK, SH1.0 5P, F.Cu)`: `1 = +5V_ACT`, `2 = GND`, `3 = I2S_BCLK`, `4 = I2S_LRCLK`, `5 = I2S_DOUT`
- `J11 (ADS1115, SH1.0 8P, F.Cu)`: `1 = +3V3_LOGIC`, `2 = GND`, `3 = I2C_SCL`, `4 = I2C_SDA`, `5 = CLIFF_FL`, `6 = CLIFF_FR`, `7 = CLIFF_RL`, `8 = CLIFF_RR`
- `J12 (BMI160, 4-pad B.Cu)`: `1 = +3V3_LOGIC`, `2 = GND`, `3 = I2C_SCL`, `4 = I2C_SDA`
- Mạch kích LED IR: `R12 (1k)`: `IR_EMIT_EN ↔ Q1_B` | `R13 (10k)`: `Q1_B ↔ GND` | `Q1 (MMBT2222A)`: `1(B) = Q1_B`, `2(E) = GND`, `3(C) = IR_SW`
- Hạn dòng 4 LED IR từ `+5V_BOARD`: `R15 (180Ω)`: `+5V_BOARD ↔ IR_LED_FL` | `R16 (180Ω)`: `+5V_BOARD ↔ IR_LED_FR` | `R17 (180Ω)`: `+5V_BOARD ↔ IR_LED_RL` | `R18 (180Ω)`: `+5V_BOARD ↔ IR_LED_RR`
- Tải 4 phototransistor: `R19 (10k)`: `CLIFF_FL ↔ GND` | `R20 (10k)`: `CLIFF_FR ↔ GND` | `R21 (10k)`: `CLIFF_RL ↔ GND` | `R22 (10k)`: `CLIFF_RR ↔ GND`
- `J13 (CLIFF_L, SH1.0 6P, F.Cu)`: `1 = +3V3_LOGIC`, `2 = CLIFF_FL`, `3 = CLIFF_RL`, `4 = IR_LED_FL`, `5 = IR_LED_RL`, `6 = IR_SW`
- `J14 (CLIFF_R, SH1.0 6P, F.Cu)`: `1 = +3V3_LOGIC`, `2 = CLIFF_FR`, `3 = CLIFF_RR`, `4 = IR_LED_FR`, `5 = IR_LED_RR`, `6 = IR_SW`
