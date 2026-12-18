# SPEC_01 — Đặc tả Thống nhất BOM, Linh kiện & Nguyên lý (Schematic Spec)

> **Dự án:** Desktop Companion Robot — `Vector v18 Pro Max` (`ESP32-S3-WROOM-1-N16R8 CAM`)
> **Phiên bản:** `v1.0-FINAL` (Đã hoàn tất **DUAL SIGN-OFF** từ `Pragmatist` & `Hardcore-Auditor`)
> **Trạng thái:** **FROZEN / APPROVED** (`Pragmatist`: **SIGN-OFF** | `Hardcore-Auditor`: **SIGN-OFF**)
> **Mục tiêu:** Bản đặc tả khóa cứng 100% linh kiện, pinout và netlist để Agent bước tiếp theo mở KiCad qua `Konnect-EDA` vẽ chuẩn ngay từ phát đầu — không phải đoán một chân nào.
> **Tiêu chí phân xử:** **An toàn điện (Bắt buộc) > Khả năng mua tại 4 shop VN & hàn tay thực tế > Tối giản.**

> [!NOTE]
> **Mục `ESCALATION`:** **KHÔNG CÓ (0 mục bất đồng)**. Cả 2 phe đã ký duyệt `SIGN-OFF` tuyệt đối.

---

## 1. Bảng BOM Điện tử Chốt Cuối (Khóa 100% vào 4 Shop Việt Nam)

### 1.1. Tóm tắt số lượng linh kiện trên Carrier PCB (`74.70 × 37.80 × 1.20 mm`, 2 lớp)
- **Tổng symbol schematic:** **81** (gồm **74** footprint trên Carrier PCB + **7** symbol off-board tường minh `on_board=no`: `C4, C5, C6, C_M1, C_M2, R_LCD, C_LCD`).
- **Tổng footprint đặt trên Carrier PCB:** **74** (gồm **61** linh kiện hàn thực tế + **5** cụm WirePad SMD `0 đ` [`J2, J3, J4, J5, J12`] + **5** pad TestPoint `TP1..TP5` + **3** lỗ M2 `H1..H3` — gọn & sạch hơn `pcb/v2/` nhưng bịt kín 100% lỗ hổng điện/cơ khí của cả `pcb/v1/` và `pcb/v2/`).
- **Toàn bộ điện trở trên board chỉ dùng đúng 4 giá trị chuẩn 0805 (`180Ω`, `1k`, `10k`, `100k`)**; bán dẫn chỉ **4 SKU sẵn kho lớn** (`AO3401A`, `MMBT2222A`, `SS14`, `LED Đỏ 0805`); tụ tantalum chỉ **2 SKU** (`100µF 10V Kemet-B` tồn 1.511 + duy nhất 1 con `470µF 16V SMD7343` cho rail xung `+5V_ACT`).

### 1.2. Bảng BOM Linh kiện On-Board (Carrier PCB)

| Designator | Nhóm | Tên đúng ở 4 shop VN | Shop & Tồn kho xác thực | Giá trị & Thông số (SL dùng / SL mua) | KiCad Symbol | KiCad Footprint | On-Board? | Lý do giữ / bỏ / thay đổi so với `pcb/v1/` & `pcb/v2/` |
|---|---|---|---|---|---|---|---|---|
| `U1` | MCU Header | Hàng Rào Đực Đơn 2.54mm 40 Chân 1 Hàng Cao 11.2mm Xuyên Lỗ Màu Đen *(hàn board ESP32-S3)* | `thegioiic.com` (tồn **8.012**, 798đ) | `2×20P` (1 / **2 thanh**) | `vector_mainboard:ESP32-S3-CAM_N16R8_Board` | `vector_mainboard:ESP32-S3-CAM_Carrier_2x20_P2.54_Row25.4` (**40/40 pad `Ø1.60/1.00`, ring `0.30 mm`**) | **Có (`F.Cu`)** | Thân nhựa `2.5 mm` khớp khe CAD; nâng cả 21 pad NC lên `Ø1.60/1.00` (sửa **M-08** bong pad khi hàn tay). Cắt chân thừa dưới `B.Cu ≤ 1.5 mm`. |
| `Q2` | Power Switch | `AO3401A` MOSFET Kênh P 30V 4A SOT-23 (`IC11258`) | `thegioiic.com` (tồn **1.221**, 2.772đ) | P-CH `-30V/-4A`, $R_{DS(on)} \le 50\text{m}\Omega$ @`-4.5V`, $\le 85\text{m}\Omega$ @`-2.5V` (1 / **3**) | `Transistor_FET:AO3401A` | `Package_TO_SOT_SMD:SOT-23` (`1=G, 2=S, 3=D`) | **Có (`B.Cu`)** | **Thay `WPM2341A`** (không sẵn kho ở `pcb/v2/`), giải phóng `SS-12D06G5` (sửa **M-01**). **Bỏ `Q5`** nối tiếp để tránh sụt áp `0.39 V` kéo tụt `VM = 2.61 V < 2.70 V` (UVLO `DRV8833` ở pin `3.0 V`); chống ngược cực khóa bằng `J1 PH 2P` + Cổng 3 VOM. |
| `Q1, Q3, Q4` | BJT Switch | `MMBT2222A` 1P Transistor NPN 40V 0.6A 3 Chân SOT-23 | `thegioiic.com` (tồn **5.320**, 456đ) | NPN `40V/0.6A`, $h_{FE}\ge 100$ (3 / **6**) | `Transistor_BJT:MMBT2222A` | `Package_TO_SOT_SMD:SOT-23` (`1=B, 2=E, 3=C`) | **Có (`B.Cu`)** | `Q1`: kích low-side 4 LED IR (`80 mA`); **`Q3/Q4` GIỮ (bác bỏ `D3 SS14` Diode-OR)** vì `SS14` rò ngược $I_{R,\max}=500\ \mu\text{A}$ gây tự bật `Q2` lúc OFF và bơm ngược bypass `TP4056` (`Q3/Q4` tốn `912đ`, 0 SKU mới, `0.00 µA` rò ngược!). |
| `D1` | Diode USB | `SS14` SMA Diode Schottky 1A 1N5819 | `thegioiic.com` (tồn **16.676**, 342đ) | Schottky `40V/1A`, $V_F\approx 0.30\text{V}$ @`0.4A` (1 / **3**) | `Diode:SS14` | `Diode_SMD:D_SMA` (`1=K:+5V_BOARD, 2=A:+5V_LOGIC`) | **Có (`B.Cu`)** | Chặn 5V USB-C nạp code chạy ngược vào `MT3608 #2` khi tắt pin. |
| `D2` | Indicator | LED Đỏ 0805 Dán SMD Trong Suốt | `thegioiic.com` (tồn **43.207**, 262đ) | LED Đỏ, $I_F\approx 1.3\text{ mA}$ (1 / **3**) | `Device:LED` | `LED_SMD:LED_0805_2012Metric` (`1=K:GND, 2=A`) | **Có (`F.Cu`)** | Báo nguồn `+3V3_LOGIC`, đặt ngoài vùng che ESP32. |
| `C1` | Bulk `+VBAT` | Tụ Hóa 470uF 16V 8x12.5mm Xuyên Lỗ | `thegioiic.com` (tồn **3.177**, 912đ) | `470 µF / 16 V` (1 / **3**) | `Device:C_Polarized` | `Capacitor_THT:CP_Radial_D8.0mm_P3.50mm` | **Có (`B.Cu` Zone F)** | Bulk rail `+VBAT` / `DRV8833 VM`, lọt hốc sâu `12.5 mm` Zone F. Bỏ `C2/C3` loại THT này (sửa **C-03**). |
| `C2` | Bulk `+5V_ACT` | Tụ Tantalum 470uF 16V SMD7343 | `icdayroi.com` (**Còn hàng**, 10.000đ) | `470 µF / 16 V`, derating **`68.8%`**, ESR thấp, cao `3.1 mm` (1 / **2**) | `Device:C_Polarized` | `Capacitor_Tantalum_SMD:CP_EIA-7343-31_Kemet-D` | **Có (`B.Cu`, vùng `4.4 mm`)** | **Chỉ giữ 1 con `7343` cho rail xung nặng `+5V_ACT`** (`1.65 A` đỉnh 2× SG90 + MAX98357A) tránh sụt áp `2.1 V` của `TAJB` ESR `1.4 Ω`. Cấm đặt vào `esp_rear_ledge` (`AGY-01`) hay trên `motor_L` (`2.9 mm`)! |
| `C3, C7, C14` | Bulk Logic | Tụ Tantalum 100uF 10V 1411 (`TAJB107M010RNJ`, Kemet-B) | `thegioiic.com` (tồn **1.511**, 7.300đ) | `100 µF / 10 V`, cao `2.1 mm` (3 / **5**) | `Device:C_Polarized` | `Capacitor_Tantalum_SMD:CP_EIA-3528-21_Kemet-B` | **Có (`B.Cu`)** | **Bỏ `7343` thứ 2 & bỏ `6.3 V`:** Hạ `MT3608 #2` xuống **`5.00 V`** để `C3` (`+5V_LOGIC`, tải nhẹ `0.56 A`) đạt đúng derating **`50%`**, `C14` (`+5V_BOARD` `4.70 V`, sửa **M-02**) đạt `53%`, `C7` (`+3V3`) đạt `67%`. |
| `C8..C13, C15, C16, C17A, C17B` | Decoupling & Soft-Start | Tụ Gốm 0805 100nF (0.1uF) 50V | `thegioiic.com` (tồn **249.217**, 217đ) | `100 nF / 50 V` X7R (10 on-board + 1 `C_LCD` / **20**) | `Device:C` | `Capacitor_SMD:C_0805_2012Metric` | **Có (`B.Cu`)** | Đủ 100nF mọi rail (`C8` VBAT, `C15` 5V_ACT, `C16` 5V_LOGIC, `C11` 5V_BOARD, `C10/C12/C13` 3V3 — sửa **M-02**), lọc ADC `C9`, và **`C17A || C17B = 200 nF`** Miller soft-start trên `Q2 (G–D)` cắt inrush qua boost diode xuống `< 2.0 A < 3 A` OCP! |
| `R15..R18` | LED IR | Điện Trở 180 Ohm 0805 1% | `thegioiic.com` (tồn **3.606**, 95đ) | `180 Ω 1%`, `0.125 W` (4 / **10**) | `Device:R` | `Resistor_SMD:R_0805_2012Metric` | **Có (`B.Cu`)** | Hạn dòng độc lập `~18 mA/LED` IR từ `+5V_BOARD` (`4.70 V`, $P \approx 58\text{ mW} < 125\text{ mW}$). |
| `R1, R12` | Base / LED | Điện Trở 1 KOhm 0805 1% | `thegioiic.com` (tồn **27.390**, 95đ) | `1.0 kΩ 1%`, `0.125 W` (2 / **10**) | `Device:R` | `Resistor_SMD:R_0805_2012Metric` | **Có (`F.Cu/B.Cu`)** | `R1` hạn dòng `D2`; `R12` hạn dòng Base `Q1` (`2.5 mA`). |
| `R4..R11, R13, R14, R19..R22, R24, R25, R27, R28` | Pull-up / Pull-down | Điện Trở 10 KOhm 0805 1% | `thegioiic.com` (tồn **76.744**, 95đ) | `10.0 kΩ 1%`, `0.125 W` (18 on-board + 1 `R_LCD` / **30**) | `Device:R` | `Resistor_SMD:R_0805_2012Metric` | **Có (`B.Cu`)** | `R4/R5` I2C pull-up; `R6..R9` pull-down DRV8833 IN; `R10/R11` pull-down servo; `R13` pull-down `Q1.B` (giữ `GPIO45=0`); `R14` pull-up `nSLEEP`; `R19..R22` tải cliff; `R24/R25/R27/R28` điều khiển `Q2/Q3/Q4` (`R28=10k` chống nhiễu rò `TP4056`). |
| `R2, R3, R23, R26` | Divider / Bias | Điện Trở 100 KOhm 0805 1% | `thegioiic.com` (tồn **14.476**, 95đ) | `100 kΩ 1%`, `0.125 W` (4 / **10**) | `Device:R` | `Resistor_SMD:R_0805_2012Metric` | **Có (`B.Cu`)** | `R2/R3` chia đôi `+VBAT` → `GPIO1` (`≤ 2.10 V`, 0 rò khi OFF); `R23` pull-up `PMOS_G`; `R26` pull-down `Q3_B`. |
| `J1, J6, J7` | Power & Motors | Đầu PH2.0mm 2 Chân Thẳng Xuyên Lỗ | `thegioiic.com` (tồn **2.010**, 182đ) | `PH2.0 2P`, `2 A` liên tục (3 / **5**) | `Connector_Generic:Conn_01x02` | `vector_mainboard:JST_PH_B2B-PH-K_1x02_P2.00mm_Vertical_InnerSilk` | **Có (`J1: F.Cu`; `J6, J7: B.Cu`)** | Chung 1 SKU. **`J1` chuyển lên `F.Cu`** dưới `upper_tray` (`17.2 mm`, sạch `esp_rear_ledge` — sửa **AGY-01**). **`J7` dịch `(20.5, 16.5)`** tránh `corner_notch` `≥ 0.8 mm` (sửa **C-04**). |
| `J8, J9B` | 2× Servo SG90 | Đầu SH1.0mm 3 Chân Dán SMD Thẳng Đứng (`IC8435`) | `thegioiic.com` (tồn **58**, 855đ) | `SH1.0 3P`, `1 A/chân` (2 / **4**) | `Connector_Generic:Conn_01x03` | `Connector_JST:JST_SH_BM03B-SRSS-TB_1x03-1MP_P1.00mm_Vertical` | **Có (`F.Cu`)** | **Sửa `C-04` & `AGY-02`:** Thay `PinHeader 1×3` đứng (chỉ dư `0.7 mm`) & ngang (đâm vách thân) bằng `SH 3P` đứng (dư **`8.7 mm`** dưới `upper_tray`). `J8` & `J9B` đồng 100% pinout `SG90` (`S / +5V / GND`) → tráo nhầm vô hại! |
| `J15` | Power Ctrl | Đầu SH1.0mm 4 Chân Dán SMD Nằm Ngang (`IC8424`) | `thegioiic.com` (tồn **1.647**, 855đ) | `SH1.0 4P` ngang, `1 A/chân` (1 / **2**) | `Connector_Generic:Conn_01x04` | `Connector_JST:JST_SH_SM04B-SRSS-TB_1x04-1MP_P1.00mm_Horizontal` | **Có (`F.Cu`)** | **Duy nhất 4P** trên toàn board (Pokayoke 100%), tháo lắp nhanh khi mở `body_shell` không tróc pad/đứt ngầm `CHG_5V` (khác 2-pad hàn chết). Chặng 2 khóa hướng cắm không cản bó dây cổ `-Y`. |
| `J10` | Audio I2S | Đầu SH1.0mm 5 Chân Dán SMD Thẳng Đứng | `thegioiic.com` (tồn **455**, 1.083đ) | `SH1.0 5P` (1 / **2**) | `Connector_Generic:Conn_01x05` | `Connector_JST:JST_SH_BM05B-SRSS-TB_1x05-1MP_P1.00mm_Vertical` | **Có (`F.Cu`)** | **Duy nhất 5P** trên toàn board (`SPK`: `MAX98357A`). |
| `J13, J14` | 4× Cliff IR | Đầu SH1.0mm 6 Chân Dán SMD Thẳng Đứng | `thegioiic.com` (tồn **189**, 1.254đ) | `SH1.0 6P` (2 / **3**) | `Connector_Generic:Conn_01x06` | `Connector_JST:JST_SH_BM06B-SRSS-TB_1x06-1MP_P1.00mm_Vertical` | **Có (`F.Cu`)** | `CLIFF_L` & `CLIFF_R` (đồng chuẩn pinout, tráo trái/phải vô hại). |
| `J9A` | Head Logic 3.3V | Đầu SH1.0mm 7 Chân Dán SMD Thẳng Đứng | `thegioiic.com` (tồn **588**, 1.254đ) | `SH1.0 7P` (1 / **2**) | `Connector_Generic:Conn_01x07` | `Connector_JST:JST_SH_BM07B-SRSS-TB_1x07-1MP_P1.00mm_Vertical` | **Có (`F.Cu`)** | **Sửa `C-05` & `AGY-02`:** Thay `SH 10P` hết hàng & xóa bẫy 3 giắc `5P` của `pcb/v2/`. **Duy nhất 7P**, 100% tín hiệu `3.3 V` (LCD SPI + ToF I2C), tách nhiễu xung 5V servo. |
| `J11` | ADC Cliff | Đầu SH1.0mm 8 Chân Dán SMD Thẳng Đứng | `thegioiic.com` (tồn **131**, 1.482đ) | `SH1.0 8P` (1 / **2**) | `Connector_Generic:Conn_01x08` | `Connector_JST:JST_SH_BM08B-SRSS-TB_1x08-1MP_P1.00mm_Vertical` | **Có (`F.Cu`)** | **Duy nhất 8P** (`ADS1115`). |
| `J2, J3, J12` | WirePad 1×4 | Pad hàn đồng SMD trực tiếp trên PCB *(không mua)* | — (`0 đ`) | `1×4` bước `2.54 mm` (`3 cụm`) | `Connector_Generic:Conn_01x04` | `vector_mainboard:WirePad_SMD_1x04_P2.54mm` | **Có (`B.Cu`)** | Giữ đủ **4 pad** cho `J2/J3` (`IN+, IN−, OUT+, OUT−`) tránh ground bounce & nhồi 2 dây 22AWG vào 1 pad; `J12` cho `BMI160`. |
| `J4, J5` | WirePad DRV8833 | Pad hàn đồng SMD trực tiếp trên PCB *(không mua)* | — (`0 đ`) | `J4: 1×6` (công suất), `J5: 1×5` (logic) | `Conn_01x06` / `Conn_01x05` | `vector_mainboard:WirePad_SMD_1x06_P2.54mm` & `1x05` | **Có (`B.Cu`)** | **Đồng thuận 2 phe:** Tách hoàn toàn cạnh công suất cầu H (`J4`: `VM, GND, AOUT1/2, BOUT1/2`) khỏi cạnh tín hiệu 3.3V (`J5`: `IN1..4, nSLEEP`), đặt ngoài trần `DRV8833` (`|Y| ≥ 9.5 mm`). |
| `TP1..TP5` | Test Points | Pad đồng đo kiểm không hàn *(không mua)* | — (`0 đ`) | `Ø1.5 mm` (`5 pad`: `GND, +VBAT, +5V_ACT, +5V_BOARD, +3V3`) | `Connector:TestPoint` | `TestPoint:TestPoint_Pad_D1.5mm` | **Có (`B.Cu`, `NOT_IN_BOM`)** | **Cắt `TP6/TP7`** thừa của `pcb/v2/`; giữ `TP1..TP5` phục vụ Cổng Bring-up 3. |
| `H1..H3` | Mounting Holes | Lỗ bắt vít M2×6 DIN912 xuống trụ `module_tray` | `thegioiic.com` (ốc M2×6 tồn 1.890) | 3 lỗ NPTH `Ø2.20 mm` (keepout `R=2.8 mm` `B.Cu`, `Ø4.2 mm` `F.Cu`) | `Mechanical:MountingHole` | `MountingHole:MountingHole_2.2mm_M2_ISO7380` | **Có (Lỗ, `NOT_IN_BOM`)** | Khớp 100% CAD `Δ = 0.000 mm`: `(-1.35, 16.45)`, `(5.10, -16.45)`, `(12.86, -16.45)`. |

### 1.3. Bảng BOM Linh kiện Off-Board (Module, Cơ cấu chấp hành, Pin, Dây cáp & Tụ tại tải)

| Designator | Nhóm | Tên đúng ở 4 shop VN | Shop & Tồn kho xác thực | Giá trị / SL | KiCad Schematic (`on_board=no`) | Ghi chú kỹ thuật bắt buộc |
|---|---|---|---|---|---|---|
| `MOD_MCU` | Não | ESP32-S3 WROOM N16R8 CAM Mạch Phát Triển Wifi Bluetooth | `thegioiic.com` (tồn 32, **đã có sẵn**) | 16MB Flash + 8MB Octal PSRAM / **1** | Đại diện bởi `U1` | **Cổng 1 NO-GO:** Đo thước kẹp biến thể `58.2 mm` vs `65.5 mm` trước khi xuất Gerber! |
| `MOD_CAM` | Thị giác | OV2640 Camera Góc 66 Độ Cho ESP32-CAM Dài 75mm | `thegioiic.com` (tồn 18, **đã có sẵn**) | FPC 24P 75 mm / **1** | Cắm trực tiếp ESP32 | Chỉ cáp FPC đi trong `fpc_channel`; dây `J9A/J9B` đi hông `-Y`. |
| `MOD_LCD` | Hiển thị | Màn hình LCD SPI 1.54 inch 240x240 IC ST7789 TFT IPS | `icdayroi.com` (Còn hàng, 110.000đ) | 3.3V SPI / **1** | Nối `J9A` | `CS → GND`, `BLK → NC`; hàn **`R_LCD (10k)` + `C_LCD (100nF)`** tại đầu (`on_board=no`). |
| `MOD_TOF` | Khoảng cách | VL53L0X Cảm Biến Khoảng Cách TOF Laser Radar GY-530 | **`thegioiic.com` (tồn thật 75, 44.460đ)** | I2C `0x29`, 3.3V / **1** | Nối `J9A` | Chuyển từ `dientutuyetnga` sang `thegioiic` để chắc chắn tồn kho thật. |
| `MOD_IMU` | IMU 6 trục | Cảm biến gyroscope 6 trục GY-BMI160 | `icdayroi.com` (Còn hàng, 45.000đ) | I2C `0x69` (`0x68`), 3.3V / **1** | Nối `J12` | Nằm trên `module_tray` dưới carrier. |
| `MOD_ADC` | ADC Cliff | ADS1115 Mạch Chuyển Đổi ADC | `linhkienthuduc.com` (Còn 17, 70.000đ) | I2C `0x48`, 3.3V / **1** | Nối `J11` | Nối cứng `ADDR → GND` tại module. |
| `CLIFF1..4` | Chống rơi | TCRT5000 Cảm Biến Hồng Ngoại Phản Xạ | `thegioiic.com` (tồn 401, 4.560đ) | Cảm biến trần / **4** | Nối `J13, J14` | Không LM393; đọc analog + trừ ánh sáng nền qua `Q1`. |
| `MOD_AMP` | Âm thanh | Mạch khuếch đại âm thanh MAX98357 I2S Class D | `icdayroi.com` (Còn hàng, 75.000đ) | 5V I2S, Adafruit #3006 / **1** | Nối `J10` | `GAIN` hở (9 dB), `SD` mặc định. |
| `SPK1` | Loa | SPK-204 Loa 8 Ohm 1W 20mm | `thegioiic.com` (tồn 354, 6.840đ) | 8Ω 1W, Ø20×4.3 / **1** | Nối `MOD_AMP` | Nằm dưới lưới đỉnh lưng. |
| `MOD_DRV` | Driver DC | Mạch điều khiển động cơ DC DRV8833 | `icdayroi.com` (Còn hàng, 14.000đ) | VM `2.7–10.8V`, 1.5A/kênh / **1** | Nối `J4, J5` | **Bắt buộc dán băng keo Kapton** lên mặt trên module (khe tới carrier `0.40 mm`). |
| `M_L, M_R` | Motor xích | GA12-N20 Động Cơ Giảm Tốc 6VDC, 100 rpm, Trục 3mm | `thegioiic.com` (tồn 98, 67.260đ) | 6V (chạy `+VBAT`) / **2** | Nối `J6, J7` | Chạy thẳng `+VBAT`; hàn `C_M1, C_M2` tại cực motor. |
| `SRV1, SRV2` | Servo | SG90 Động Cơ Servo 180 Độ, 1.2-2.4 Kg.cm, 4.8→6V | `thegioiic.com` (tồn 476, 29.640đ) | 5V / **2** | Nối `J8, J9B` | Cắt đầu DuPont, hàn vào dây `SH 3P` + ống co nhiệt Ø2mm (đúng chuẩn `1=Cam/SIG, 2=Đỏ/+5V, 3=Nâu/GND`). |
| `BAT1` | Pin | Pin Lipo 1200mAh 603450 (dự phòng: `523450` 1000mAh) | `dientutuyetnga.com` (77.000đ) | 1S 3.7V 1200mAh / **1** | Hàn `TP4056 B+/B-` | Nằm trong u lưng. |
| `MOD_CHG` | Sạc & BMS | Mạch sạc bảo vệ pin lithium TP4056 1A cổng TYPE-C | `icdayroi.com` (Còn hàng, 10.000đ) | 1A + DW01/FS8205 / **1** | `OUT+/OUT- → J1`, `IN+ → J15.2` | Cấm cắm sạc mà rút `J15`! |
| `SW1` | Công tắc | SS-12D06G5 Công Tắc Trượt 3 Chân Xuyên Lỗ 1P2T | `thegioiic.com` (tồn 935, 3.420đ) | Chỉ tải `0.36 mA` / **1** | `COM→J15.1`, `ON→OUT+`, **`OFF→NC`** | **Chân `OFF` để trống `NC`** tránh đoản mạch make-before-break! |
| `MOD_BST1, 2` | Boost 5V | MT3608 Mạch Tăng Áp Mini 2A | `thegioiic.com` (tồn 111, 11.400đ) | **`#1 = 5.00 V`**, **`#2 = 5.00 V`** / **2** | Nối `J2, J3` | **Cổng 2 NO-GO:** Nếu cao `> 6.8 mm` (có biến trở `3296W`), chỉnh đúng `5.00 V` ở tải `200 mA`, đo trị số thực `R1` (giữ `R2 = 2.2 kΩ` zin → $R_1 \approx 16.1\text{ k}\Omega$), thay bằng trở cố định 0805. **CẤM hàn `75 kΩ` vào vị trí `R1` (sẽ phóng `21 V` đốt cháy mạch!)**. |
| `C4, C5, C6` | Tụ tại tải | Tụ Hóa 100uF 16V 5x11mm Xuyên Lỗ | `thegioiic.com` (tồn 7.782, 513đ) | `100 µF / 16 V` (3 / **5**) | `Device:C_Polarized` (`on_board=no`) | Hàn sát `SG90 LIFT`, `SG90 HEAD`, `MAX98357A Vin`. |
| `C_M1, C_M2` | Lọc EMI | Tụ Gốm Tròn 100nF (0.1uF) 50V | `thegioiic.com` (tồn 22.285, 144đ) | `100 nF / 50 V` (2 / **10**) | `Device:C` (`on_board=no`) | Hàn trực tiếp ngang 2 cực `M_L` và `M_R`. |
| `R_LCD, C_LCD` | LCD Reset | Lấy từ gói dự phòng `10k 0805` & `100nF 0805` | `thegioiic.com` (0đ phát sinh) | `10 kΩ` + `100 nF` ($\tau = 1\text{ ms}$) | `Device:R` + `Device:C` (`on_board=no`) | Hàn ngay tại module LCD ở đầu (`+3V3 → R_LCD → LCD_RST → C_LCD → GND`). |
| `CAB_SH` | Dây SH1.0 | Dây Bus `SH1.0mm` 20cm (2 đầu): **3P, 4P, 5P, 6P, 7P, 8P** | `dientutuyetnga.com` (3.700–5.500đ/sợi) | Mỗi loại **1 sợi** (cắt đôi được 2 đầu) | — | Bỏ hoàn toàn dây `10P`. 1 sợi `3P` cắt đôi cho `J8` & `J9B`; 1 sợi `6P` cắt đôi cho `J13` & `J14`. |
| `CAB_PH` | Dây PH2.0 | `Cable PH2.0-2P 20CM` + dây silicon `22AWG` / `26AWG` | `icdayroi.com` (1.400đ) + `thegioiic.com` | **3 sợi PH2.0** (`J1, J6, J7`) | — | Dây `J1` cắt ngắn `≤ 3 cm` nối ruột `22AWG` tới `TP4056 OUT+/OUT-`, **bắt buộc kiểm VOM cực tính trước khi cắm (Cổng 3)**! |

*(Tùy chọn dự phòng 950đ: mua thêm 10 con `Điện Trở 4.7 KOhm 0805 1%` ở `thegioiic.com` nếu Cổng 4 đo `R(SDA–3V3) > 5 kΩ`.)*

---

## 2. Bảng Pinout Hoàn chỉnh `U1` (`ESP32-S3-WROOM-1-N16R8 CAM`, 40 chân)

- **Xác nhận sạch 100%:** `GPIO35/36/37` (Octal PSRAM) = **NC** · `GPIO19/20` (USB Native) = **NC** · `GPIO43/44` (UART0/CH340) = **NC** · `GPIO48` (WS2812) = **NC** · `12 chân DVP Camera` (`GPIO6–13, 15–18`) = **NC** · `EN` = **NC**.
- **Tổng:** `16 GPIO` sử dụng + `3 nguồn (3V3, 5V, GND)` + `21 NC` = **40/40 chân không trùng bus, 0 bẫy 5V vào GPIO 3.3V**.
- **Quy ước vật lý `U1`:** 2 hàng `2×20`, pitch `2.54 mm`, row pitch `25.40 mm` (`|Y| = 12.70 mm`), `Pin 1` phía ăng-ten (`X = +8.95`), `Pin 20` phía USB-C (`X = -39.31`). **Tất cả 40 pad: `Ø1.60 mm / drill Ø1.00 mm` (annular ring `0.30 mm`)**.

| Pin (+Y Trái) | Chân Board | Net Carrier | Ràng buộc / An toàn | Pin (−Y Phải) | Chân Board | Net Carrier | Ràng buộc / An toàn |
|---:|---|---|---|---:|---|---|---|
| **1** | `3V3` | `+3V3_LOGIC` | Ngõ ra LDO 3.3V (`C7` + `C10` sát chân) | **21** | `GPIO43` | **NC** | UART0 TX (CH340) — cấm nối |
| **2** | `EN` | **NC** | Reset nội trên board ESP32 | **22** | `GPIO44` | **NC** | UART0 RX (CH340) — cấm nối |
| **3** | `GPIO4` | `I2C_SDA` | I2C chung (`R4 = 10k` lên `+3V3_LOGIC`) | **23** | `GPIO1` | `VBAT_SENSE` | `ADC1_CH0`, chia áp `100k/100k + C9` (`max 2.10 V`) |
| **4** | `GPIO5` | `I2C_SCL` | I2C chung (`R5 = 10k` lên `+3V3_LOGIC`) | **24** | `GPIO2` | `MOT_R_IN2` | `DRV8833 BIN2`, `R9 = 10k` pull-down (route `X ≤ 9.5 mm`) |
| **5** | `GPIO6` | **NC** | CAM `VSYNC` — cấm nối | **25** | `GPIO42` | `I2S_LRCLK` | I2S `LRC` → `MAX98357A` (`J10.4`) |
| **6** | `GPIO7` | **NC** | CAM `HREF` — cấm nối | **26** | `GPIO41` | `I2S_BCLK` | I2S `BCLK` → `MAX98357A` (`J10.3`) |
| **7** | `GPIO15` | **NC** | CAM `XCLK` — cấm nối | **27** | `GPIO40` | `I2S_DOUT` | I2S `DIN` → `MAX98357A` (`J10.5`) |
| **8** | `GPIO16` | **NC** | CAM `Y9` — cấm nối | **28** | `GPIO39` | `LCD_SCLK` | SPI `40 MHz` → `ST7789` (`J9A.3`, không cắm thẻ SD) |
| **9** | `GPIO17` | **NC** | CAM `Y8` — cấm nối | **29** | `GPIO38` | `LCD_MOSI` | SPI `40 MHz` → `ST7789` (`J9A.4`, không cắm thẻ SD) |
| **10** | `GPIO18` | **NC** | CAM `Y7` — cấm nối | **30** | `GPIO37` | **NC** | **Octal PSRAM — CẤM TUYỆT ĐỐI** |
| **11** | `GPIO8` | **NC** | CAM `Y4` — cấm nối | **31** | `GPIO36` | **NC** | **Octal PSRAM — CẤM TUYỆT ĐỐI** |
| **12** | `GPIO3` | `SRV_LIFT_PWM` | Strap JTAG (vô hại), `R10 = 10k` pull-down | **32** | `GPIO35` | **NC** | **Octal PSRAM — CẤM TUYỆT ĐỐI** |
| **13** | `GPIO46` | `SRV_HEAD_PWM` | Strap ROM-log, `R11 = 10k` pull-down | **33** | `GPIO0` | `LCD_DC` | Strap BOOT (`ST7789 DC` trở kháng cao, boot bình thường) |
| **14** | `GPIO9` | **NC** | CAM `Y3` — cấm nối | **34** | `GPIO45` | `IR_EMIT_EN` | **Strap `VDD_SPI` (bắt buộc LOW):** `R12 1k + R13 10k = 11kΩ → GND` |
| **15** | `GPIO10` | **NC** | CAM `Y5` — cấm nối | **35** | `GPIO48` | **NC** | WS2812 on-board — cấm nối |
| **16** | `GPIO11` | **NC** | CAM `Y2` — cấm nối | **36** | `GPIO47` | `MOT_R_IN1` | `DRV8833 BIN1`, `R8 = 10k` pull-down (`3.3V ≥ V_IH 2V`) |
| **17** | `GPIO12` | **NC** | CAM `Y6` — cấm nối | **37** | `GPIO21` | `MOT_L_IN2` | `DRV8833 AIN2`, `R7 = 10k` pull-down |
| **18** | `GPIO13` | **NC** | CAM `PCLK` — cấm nối | **38** | `GPIO20` | **NC** | **USB Native D+** — cấm nối |
| **19** | `GPIO14` | `MOT_L_IN1` | `DRV8833 AIN1`, `R6 = 10k` pull-down | **39** | `GPIO19` | **NC** | **USB Native D−** — cấm nối |
| **20** | `5V` | `+5V_BOARD` | Ngõ vào `~4.70 V` sau `D1` (`C14 + C11` sát nhánh) | **40** | `GND` | `GND` | Mass chính về GND plane 2 lớp (`≥ 2 via` sát chân) |

**Địa chỉ Bus I2C (`GPIO4/5`, 0 trùng lặp):** `OV2640` (`0x30`) · `VL53L0X` (`0x29`) · `GY-BMI160` (`0x69` / `0x68`) · `ADS1115` (`0x48`, `ADDR→GND`).

---

## 3. Đặc tả Netlist Chi tiết Từng Chân (4 Sheet KiCad — Không Phải Đoán 1 Chân Nào)

### 3.1. Kiến trúc Nguồn & Kiểm chứng Toán học 4 Trạng thái (`power.kicad_sch`)

```text
TP4056 OUT+/OUT- ──(22AWG, J1 PH2.0 2P trên F.Cu)──► +VBAT_IN
                                                         │
                                              ┌──────────┴──────────┐
                                         R23 (100k)              [S:2] Q2 (AO3401A) [D:3] ──► +VBAT
                                              │                     [G:1]=PMOS_G                │
                                              └──────────┬───────────────┬──────────────────────┘
                                                         │         C17A||C17B (2×100nF = 200nF)
                                                    R24 (10k)       [Miller Soft-Start ~3.1 ms]
                                                         │
                                                   [C:3] Q3 (MMBT2222A) [E:2] ──► GND
                                                   [B:1]=Q3_B
                                                         ├── R25 (10k) ◄── SW_EN (J15.1 ◄─ SS-12D06G5 COM; ON=OUT+, OFF=NC)
                                                         ├── R26 (100k) ──► GND
                                                         └── [C:3] Q4 (MMBT2222A) [E:2] ──► GND
                                                             [B:1]=Q4_B
                                                                 ├── R27 (10k) ◄── CHG_5V (J15.2 ◄─ TP4056 IN+)
                                                                 └── R28 (10k) ──► GND
```

**Chứng minh 4 trạng thái (`VBAT = 3.0..4.2 V`):**
1. **`SW=OFF, CHG=0V`:** `Q4=OFF`, `Q3=OFF`, `V_GS(Q2)=0.00V` → **`Q2` KHÓA CỨNG**, dòng tĩnh pin `< 1 µA` (0 rò Schottky, 0 rò cầu chia áp `R2/R3`).
2. **`SW=ON, CHG=0V`:** `Q4=OFF`, `Q3` bão hòa ($I_{B3}=223\text{–}343\ \mu\text{A}$, $\beta_{\text{forced}}\le 1.22$) → $V_{GS(Q2)}=-2.68\text{ V}\text{ (@3.0V)}\dots -3.77\text{ V}\text{ (@4.2V)}$. Đơn `AO3401A` ($R_{DS(on),\max}\le 78\text{ m}\Omega$ @3.0V): sụt áp đỉnh `2.5A` chỉ **`0.195 V`** → `+VBAT = 2.805 V > 2.70 V` (an toàn UVLO `DRV8833`). Dòng qua `SS-12D06G5` chỉ **`0.23–0.36 mA`**. Với `C17A||C17B = 200 nF`, $dV/dt \approx 1.36\text{ V/ms}$, $t_{\text{rise}} \approx 3.1\text{ ms}$, inrush nạp toàn bộ `C1 + C2 + C3 + C4..C6 + C14` (`C_eff ≈ 1.45 mF` qua boost diode `MT3608`) bị ghìm ở **`~1.97 A < 3.0 A`** (`DW01` OCP)!
3. **`SW=OFF, CHG=4.5–5.25V`:** `Q4` bão hòa, `Q3=OFF`, `Q2=OFF` (`+VBAT = 0.00V`), dòng tải pin **`0.00 µA`**, dòng bơm ngược pin **`0.00 µA`**.
4. **`SW=ON, CHG=4.5–5.25V`:** `Q4` bão hòa ($I_{B4}=310\text{–}385\ \mu\text{A}$, $I_{C4}\le 415\ \mu\text{A}$, $\beta_{\text{forced}}\le 1.34$) kẹp `Q3_B < 0.08 V` → **`Q3=OFF`, `Q2` KHÓA CỨNG (`+VBAT = 0.00 V`)**. Dòng rò `0.415 mA` (`0.4%` ngưỡng ngắt `100 mA` của `TP4056`) → **ngắt sạc 100% chuẩn xác, 0 bơm ngược pin**.

**Netlist từng chân Sheet 1 (`power.kicad_sch`):**
- `J1 (PH 2P, F.Cu)`: `1 = +VBAT_IN`, `2 = GND`
- `J15 (SH 4P Horizontal, F.Cu)`: `1 = SW_EN`, `2 = CHG_5V`, `3 = GND`, `4 = GND`
- `Q2 (AO3401A, B.Cu)`: `1(G) = PMOS_G`, `2(S) = +VBAT_IN`, `3(D) = +VBAT`
- `R23 (100k)`: `1 = +VBAT_IN`, `2 = PMOS_G`
- `C17A (100nF)`: `1 = PMOS_G`, `2 = +VBAT` | `C17B (100nF)`: `1 = PMOS_G`, `2 = +VBAT`
- `R24 (10k)`: `1 = PMOS_G`, `2 = Q3_C`
- `Q3 (MMBT2222A, B.Cu)`: `1(B) = Q3_B`, `2(E) = GND`, `3(C) = Q3_C`
- `R25 (10k)`: `1 = SW_EN`, `2 = Q3_B` | `R26 (100k)`: `1 = Q3_B`, `2 = GND`
- `Q4 (MMBT2222A, B.Cu)`: `1(B) = Q4_B`, `2(E) = GND`, `3(C) = Q3_B`
- `R27 (10k)`: `1 = CHG_5V`, `2 = Q4_B` | `R28 (10k)`: `1 = Q4_B`, `2 = GND`
- `J2 (MT3608_ACT, 4-pad B.Cu, chỉnh 5.00V)`: `1 = +VBAT`, `2 = GND`, `3 = +5V_ACT`, `4 = GND`
- `J3 (MT3608_LOGIC, 4-pad B.Cu, chỉnh 5.00V)`: `1 = +VBAT`, `2 = GND`, `3 = +5V_LOGIC`, `4 = GND`
- `D1 (SS14, B.Cu)`: `2(A) = +5V_LOGIC`, `1(K) = +5V_BOARD` *(lưu ý `+5V_BOARD ≈ 4.70 V`)*
- `C1 (470µF 16V THT, B.Cu Zone F)`: `1(+) = +VBAT`, `2(-) = GND` | `C8 (100nF)`: `1 = +VBAT`, `2 = GND`
- `C2 (470µF 16V SMD7343, B.Cu)`: `1(+) = +5V_ACT`, `2(-) = GND` | `C15 (100nF)`: `1 = +5V_ACT`, `2 = GND`
- `C3 (100µF 10V Kemet-B, B.Cu)`: `1(+) = +5V_LOGIC`, `2(-) = GND` | `C16 (100nF)`: `1 = +5V_LOGIC`, `2 = GND`
- `C14 (100µF 10V Kemet-B, B.Cu)`: `1(+) = +5V_BOARD`, `2(-) = GND` | `C11 (100nF)`: `1 = +5V_BOARD`, `2 = GND`
- `C7 (100µF 10V Kemet-B, B.Cu)`: `1(+) = +3V3_LOGIC`, `2(-) = GND` | `C10 (100nF)`: `1 = +3V3_LOGIC`, `2 = GND`
- `R2 (100k)`: `1 = +VBAT`, `2 = VBAT_SENSE` | `R3 (100k)`: `1 = VBAT_SENSE`, `2 = GND` | `C9 (100nF)`: `1 = VBAT_SENSE`, `2 = GND`
- `R1 (1k, F.Cu)`: `1 = +3V3_LOGIC`, `2 = LED_PWR_A` | `D2 (LED Đỏ 0805, F.Cu)`: `2(A) = LED_PWR_A`, `1(K) = GND`
- `TP1`: `GND` | `TP2`: `+5V_BOARD` | `TP3`: `+3V3_LOGIC` | `TP4`: `+VBAT` | `TP5`: `+5V_ACT`
- `H1, H2, H3`: Mounting Holes M2 NPTH (không nối net)
- *Off-board (`on_board=no`):* `C4, C5, C6 (3× 100µF 16V THT)`: `1(+) = +5V_ACT`, `2(-) = GND`

### 3.2. Sheet 2 (`mcu.kicad_sch`) — ESP32-S3 Core & Pull-up I2C
- `U1` (`ESP32-S3-CAM_N16R8_Board`, 40 chân): Nối đúng 19 chân theo Bảng §2; gắn cờ `No-Connect (X)` cho đúng 21 chân `NC` (`2, 5..11, 14..18, 21, 22, 30..32, 35, 38, 39`).
- `R4 (10k)`: `1 = +3V3_LOGIC`, `2 = I2C_SDA`
- `R5 (10k)`: `1 = +3V3_LOGIC`, `2 = I2C_SCL`

### 3.3. Sheet 3 (`motion.kicad_sch`) — DRV8833, 2× Motor N20, 2× Servo SG90 & Audio I2S
- `J4 (DRV_PWR, 6-pad B.Cu)`: `1 = +VBAT`, `2 = GND`, `3 = MOT_L_A`, `4 = MOT_L_B`, `5 = MOT_R_A`, `6 = MOT_R_B`
- `J5 (DRV_CTRL, 5-pad B.Cu)`: `1 = MOT_L_IN1`, `2 = MOT_L_IN2`, `3 = MOT_R_IN1`, `4 = MOT_R_IN2`, `5 = DRV_nSLEEP`
- `R6 (10k)`: `MOT_L_IN1 ↔ GND` | `R7 (10k)`: `MOT_L_IN2 ↔ GND` | `R8 (10k)`: `MOT_R_IN1 ↔ GND` | `R9 (10k)`: `MOT_R_IN2 ↔ GND`
- `R14 (10k)`: `+3V3_LOGIC ↔ DRV_nSLEEP`
- `J6 (M_L, PH 2P B.Cu Zone B)`: `1 = MOT_L_A`, `2 = MOT_L_B` *(+ off-board `C_M1 100nF`: `MOT_L_A ↔ MOT_L_B`)*
- `J7 (M_R, PH 2P B.Cu Zone F)`: `1 = MOT_R_A`, `2 = MOT_R_B` *(+ off-board `C_M2 100nF`: `MOT_R_A ↔ MOT_R_B`)*
- `J8 (SRV_LIFT, SH 3P F.Cu)`: `1 = SRV_LIFT_PWM`, `2 = +5V_ACT`, `3 = GND` | `R10 (10k)`: `SRV_LIFT_PWM ↔ GND`
- `J9B (HEAD_SRV_5V, SH 3P F.Cu)`: `1 = SRV_HEAD_PWM`, `2 = +5V_ACT`, `3 = GND` | `R11 (10k)`: `SRV_HEAD_PWM ↔ GND`
- `J10 (SPK / MAX98357A, SH 5P F.Cu)`: `1 = +5V_ACT`, `2 = GND`, `3 = I2S_BCLK`, `4 = I2S_LRCLK`, `5 = I2S_DOUT`

### 3.4. Sheet 4 (`sensors.kicad_sch`) — Head Logic (LCD+ToF), IMU, ADS1115 & 4× Cliff IR
- `J9A (HEAD_LOGIC_3V3, SH 7P F.Cu — THUẦN 3.3V)`: `1 = +3V3_LOGIC`, `2 = GND`, `3 = LCD_SCLK`, `4 = LCD_MOSI`, `5 = LCD_DC`, `6 = I2C_SDA`, `7 = I2C_SCL`
  - *Off-board tại đầu (`on_board=no`):* `R_LCD (10k): +3V3_LOGIC ↔ LCD_RST`; `C_LCD (100nF): LCD_RST ↔ GND`; `LCD_CS → GND`; `LCD_BLK → NC`.
- `J11 (ADS1115, SH 8P F.Cu)`: `1 = +3V3_LOGIC`, `2 = GND`, `3 = I2C_SCL`, `4 = I2C_SDA`, `5 = CLIFF_FL`, `6 = CLIFF_FR`, `7 = CLIFF_RL`, `8 = CLIFF_RR` *(nối `ADDR → GND` tại module → `0x48`)*.
- `J12 (GY-BMI160, 4-pad B.Cu)`: `1 = +3V3_LOGIC`, `2 = GND`, `3 = I2C_SCL`, `4 = I2C_SDA`
- `C12 (100nF)`: `+3V3_LOGIC ↔ GND` (sát `J9A/J12`) | `C13 (100nF)`: `+3V3_LOGIC ↔ GND` (sát `J11/J13/J14`)
- Mạch kích LED IR: `R12 (1k)`: `IR_EMIT_EN ↔ Q1_B` | `R13 (10k)`: `Q1_B ↔ GND` | `Q1 (MMBT2222A)`: `1(B) = Q1_B`, `2(E) = GND`, `3(C) = IR_SW`
- Hạn dòng 4 LED IR: `R15 (180Ω)`: `+5V_BOARD ↔ IR_A_FL` | `R16 (180Ω)`: `+5V_BOARD ↔ IR_A_RL` | `R17 (180Ω)`: `+5V_BOARD ↔ IR_A_FR` | `R18 (180Ω)`: `+5V_BOARD ↔ IR_A_RR`
- Tải 4 phototransistor: `R19 (10k)`: `CLIFF_FL ↔ GND` | `R20 (10k)`: `CLIFF_RL ↔ GND` | `R21 (10k)`: `CLIFF_FR ↔ GND` | `R22 (10k)`: `CLIFF_RR ↔ GND`
- `J13 (CLIFF_L, SH 6P F.Cu)`: `1 = +3V3_LOGIC`, `2 = CLIFF_FL`, `3 = CLIFF_RL`, `4 = IR_A_FL`, `5 = IR_A_RL`, `6 = IR_SW`
- `J14 (CLIFF_R, SH 6P F.Cu)`: `1 = +3V3_LOGIC`, `2 = CLIFF_FR`, `3 = CLIFF_RR`, `4 = IR_A_FR`, `5 = IR_A_RR`, `6 = IR_SW`

**Ma trận Pokayoke Toàn Board (0% khả năng cắm nhầm điện áp):**
`3P = SG90 (J8, J9B đồng chuẩn)` · `4P = PWR_CTRL (J15)` · `5P = SPK (J10)` · `6P = CLIFF (J13, J14 đồng chuẩn)` · `7P = HEAD_LOGIC 3.3V (J9A)` · `8P = ADS1115 (J11)` · `PH 2P F.Cu = PWR_IN (J1)` · `PH 2P B.Cu = Motors (J6, J7 đồng chuẩn)`.

---

## 4. Cổng Kiểm định Phần cứng Bắt buộc (Pre-Fab & Bring-Up Gates)

1. **Cổng 1 — Thước kẹp `ESP32-S3-N16R8 CAM` trước khi đặt PCB (`C-05`):** Đo chiều dài tổng (`58.2 mm` vs `65.5 mm`), khoảng cách `Pin 20 ↔ mép USB-C` (`1.16 mm` vs `10.80 mm`), bước 2 hàng chân `25.40 ± 0.10 mm`, tâm 2 cổng USB-C `Y = ±7.0 mm` và đối chiếu 40 chân thực tế với Bảng §2.
2. **Cổng 2 — Chiều cao & Khóa áp `2× MT3608` (`C-03`):** Đo chiều cao thực tế; nếu `> 6.8 mm` (có biến trở `3296W`), chỉnh `#1 = 5.00 V ± 0.05 V` và **`#2 = 5.00 V (+0.05 / -0.00 V)`** *(dung sai 1 chiều không được tụt dưới `5.00 V` để bảo toàn headroom `AMS1117-3.3` ở tải đỉnh `0.56 A`)* ở tải giả `200 mA`, đo trị số nhánh hồi tiếp `R1` (giữ `R2 = 2.2 kΩ` zin → $R_1 \approx 16.1\text{ k}\Omega$), tháo biến trở và thay điện trở `0805 1%` cố định. *(Cũng xác nhận mua sẵn `C2 = 470µF 16V SMD7343` tại `icdayroi.com` trước khi đặt PCB.)*
3. **Cổng 3 — Smoke-Free Bring-up trước khi hàn `U1`:** Soi đúng **vạch dương (`+`) trên tụ tantalum SMD** (`C2, C3, C7, C14`), cực `D1, C1`, đo VOM đúng cực tính cáp `J1` (`Pin 1 = +`, `Pin 2 = -`) **trước khi cắm**; test đủ 4 trạng thái `Q2/Q3/Q4` với nguồn giới hạn `3.7 V / 0.5 A`.
4. **Cổng 4 — Đo I2C & Boot-Safe trước khi cắm motor:** Đo `R(SDA–3V3)` và `R(SCL–3V3)` khi cắm đủ module (chuẩn `1.5–4.7 kΩ`; nếu `> 5 kΩ` thay `R4/R5` sang `4.7 kΩ`); xác nhận `IN1..4, SRV_LIFT, SRV_HEAD, GPIO45 = 0.00 V` lúc mới cấp điện.

---

## 5. Biên bản Phân xử Chặng 1 (Arbitration Log)

| Tranh chấp | Phe thắng / Phương án chốt | Bằng chứng quyết định |
|---|---|---|
| `D3 SS14` Diode-OR vs `Q3/Q4` (`MMBT2222A`) | **Hardcore-Auditor (`Q3/Q4`)** | `SS14` có $I_{R,\max}=500\ \mu\text{A}$ (tăng gấp đôi mỗi $+10^\circ\text{C}$) kéo tự bật `Q2` khi `SW=OFF` trên `R23=100k` và bơm ngược pin qua `R23`. `Q3/Q4` giá `912đ`, 0 SKU mới, `0.00 µA` rò ngược! |
| `Q5` chống ngược cực nối tiếp `Q2` | **Pragmatist (Bỏ `Q5`, giữ 1× `AO3401A` + `J1 PH 2P`)** | `2× AO3401A` ở `3.0 V` có $R_{\text{tổng}} = 156\text{ m}\Omega$ gây sụt `0.39 V @ 2.5A` → `VM = 2.61 V < 2.70 V` sập UVLO `DRV8833` và nhân đôi nhiệt (`0.81–1.30 W`). `J1` đã khóa cơ khí + Cổng 3 VOM. |
| `C17` Miller Soft-Start (`100 nF` vs `200 nF`) | **Hardcore-Auditor (`C17A \|\| C17B = 200 nF`)** | Boost diode `MT3608` nối DC `+VBAT` tới tụ ngõ ra ($C_{\text{eff}} \approx 1.45\text{ mF}$); `200 nF` (0 SKU mới) hạ inrush từ `~3.5 A` xuống `~1.97 A < 3.0 A` OCP `DW01`. |
| `2× 470µF 7343` vs `All 100µF 10V Kemet-B` | **Hòa giải kỹ thuật (`1× 470µF 16V 7343` cho `C2`, `3× 100µF 10V Kemet-B` cho `C3/C7/C14`, hạ `MT3608 #2 = 5.00 V`)** | Giữ `470µF 16V` low-ESR cho rail xung nặng `+5V_ACT` (`1.65 A`), tránh sụt `2.1 V` của `TAJB` ESR `1.4 Ω`; hạ `MT3608 #2 = 5.00 V` giúp `C3` (`100µF 10V`, tải nhẹ `0.56 A`) đạt đúng `50%` derating, `+5V_BOARD = 4.70 V` vẫn dư `1.4 V` cho LDO 3.3V và tiết kiệm `44 mm²` `B.Cu`! |
| `J15` (`2-pad SMD` vs `SH 4P` ngang) | **Hardcore-Auditor (`SH 4P` ngang `IC8424`, tồn `1.647`)** | `body_shell` và `chassis_base` tách rời khi bảo trì; hàn cứng `J15` sẽ tróc pad làm mất ngầm charge-inhibit (nguy cơ cháy LiPo). Chặng 2 khóa hướng cắm không vướng bó dây `-Y`. |
| `J2/J3` (`3-pad` vs `4-pad`) | **Hardcore-Auditor (`4-pad`)** | Tách `IN−` và `OUT−` ở 2 đầu `MT3608`, tránh ground bounce và nhồi 2 dây 22AWG vào 1 pad (`0 đ`). |
| `J9A/J9B/J8/J1/J4/J5`, `TP6/TP7`, `VL53L0X`, `R_LCD/C_LCD`, `U1` ring `0.30 mm` | **Đồng thuận 100% giữa 2 phe** | Đã hội tụ đầy đủ trong Vòng 2. |

---

## 6. Trạng thái Ký duyệt Dual Sign-Off Chặng 1

| Subagent | Trạng thái | Ghi chú / Lý do |
|---|---|---|
| `Pragmatist` | **`SIGN-OFF`** | Chấp nhận toàn bộ phân xử; chuyển 2 ràng buộc layout sang Chặng 2 (`J15` không vượt `Y = -18.9 mm`, `C2` lọt trọn vùng `4.4 mm` không bóp nguồn `< 0.80 mm`). |
| `Hardcore-Auditor` | **`SIGN-OFF`** | 0 CRITICAL, 0 MAJOR; chuyển ràng buộc dung sai 1 chiều `MT3608 #2 = 5.00 V (+0.05/-0.00 V)` và yêu cầu silkscreen `+ / -` đậm trên `J1` + dấu `+` trên `C2/C3/C7/C14` sang Chặng 2. |
