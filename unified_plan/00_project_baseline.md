# 00 — Hiện trạng Trung lập Dự án (Cold-Start Baseline)

> **Dự án:** Desktop Companion Robot (hướng Anki Vector — `Vector v18 Pro Max`, dùng `ESP32-S3-WROOM-1-N16R8 CAM`)
> **Mục đích tài liệu:** Cung cấp mặt bằng sự thật khách quan, đo trực tiếp từ file nguồn (`PROJECT_WORKFLOW.md`, `docs/`, `cad/dimensions.json`, `cad/src/`, `cad/renders/`, `research/shop_data/`, và đối chiếu trực tiếp hai bộ KiCad 10 hiện có tại `pcb/v1/` và `pcb/v2/` bằng `unified_plan/inspect_existing.py`).
> **Nguyên tắc:** Hai bản PCB cũ (`pcb/v1/` và `pcb/v2/`) chỉ là **tư liệu rút kinh nghiệm** — không ép buộc bảo vệ bản nào. Tuyệt đối **READ-ONLY** toàn bộ file gốc ngoài `unified_plan/`, **không viết firmware**, **không mở KiCad**.

---

## 1. Phạm vi Hệ thống & Khóa Linh kiện

### 1.1 Kiến trúc tổng thể (từ `PROJECT_WORKFLOW.md`, `docs/02_bom.md`, `docs/03_hardware_architecture.md`)
- **Não & Thị giác:** Board phát triển `ESP32-S3 WROOM N16R8 CAM` (đã có sẵn; 16MB Flash + 8MB **Octal PSRAM**; 2× USB-C COM/CH340 + Native; WS2812 trên GPIO48) + Camera `OV2640` góc 66° cáp FPC 75 mm (đã có sẵn).
- **Hiển thị:** LCD IPS SPI 1.54" 240×240 `ST7789` (nằm trên đầu, gật −22°…+35°).
- **Cảm biến:**
  - IMU 6 trục `GY-BMI160` (I2C `0x69`, nằm trên `module_tray` dưới carrier PCB).
  - ToF phía trước `VL53L0X GY-530` (I2C `0x29`, nằm trên đầu).
  - 4× cảm biến chống rơi `TCRT5000` trần (4 góc gầm đế) → đọc analog 4 kênh qua `ADS1115` (I2C `0x48`, nằm trên `upper_tray`) + bật/tắt 4 LED IR bằng transistor NPN `MMBT2222A` (bù ánh sáng nền).
  - **Không có** cảm biến chạm `TTP223` (đã bỏ trước GĐ4), **không có** encoder N20, **không có** mic/LLM.
- **Âm thanh:** Ampli Class-D I2S `MAX98357A` (layout Adafruit #3006, trên `upper_tray`) + Loa `SPK-204` Ø20×4.3 mm 8Ω 1W (dưới lưới đỉnh lưng).
- **Chuyển động:**
  - 2× động cơ giảm tốc `GA12-N20` 6V 100 rpm (so le: trái kéo nhông sau 10T, phải kéo nhông trước 14T; chạy thẳng từ `+VBAT` qua driver `DRV8833` nằm trên `module_tray`).
  - 2× micro servo `SG90` (`SRV_LIFT` tay nâng 0…70° trong thân, `SRV_HEAD` gật đầu −22…+35° trong đầu).
- **Nguồn:** Pin LiPo 1S `603450` 3.7V 1200 mAh → Mạch sạc/bảo vệ `TP4056 Type-C` (DW01 + FS8205, OCP ~3A) → Công tắc trượt `SS-12D06G5` → 3 nhánh tách biệt:
  - `+VBAT` (3.0–4.2V): trực tiếp nuôi `DRV8833` VM (`2× N20`, tránh brownout).
  - `+5V_ACT` (`MT3608 #1`, chỉnh 5.0V): nuôi `2× SG90` + `MAX98357A`.
  - `+5V_LOGIC` (`MT3608 #2`, chỉnh 5.2V) → Diode Schottky `SS14` → `+5V_BOARD` (~4.85V) → chân `5V` board ESP32-S3 → LDO 3.3V on-board → `+3V3_LOGIC` (MCU, Camera, LCD, ToF, BMI160, ADS1115, tải cliff). 4 LED IR lấy từ `+5V_BOARD`.
- **Ngân sách dòng (`docs/03_hardware_architecture.md` §3):**
  - `+3V3_LOGIC` / `+5V_BOARD`: điển hình `0.25A`, đỉnh Wi-Fi TX + 4 LED IR `0.56A` (~`0.93–1.04A` phía pin).
  - `+5V_ACT`: điển hình `0.09A`, đỉnh thực tế `0.72A`, kẹt 2 servo + loa max `1.65A` (~`2.62A` phía pin).
  - `VMOT` (`2× N20` @3.7V): chạy `0.25A`, khởi động `0.40A`, kẹt 2 motor `0.75A`.
  - **Tổng dòng pin:** điển hình `~0.8A`, đỉnh thực tế **`~2.5A`**, xấu nhất kẹt đồng thời **`~4.4A`** (vượt OCP ~3A của DW01 và vượt định mức tiếp điểm `SS-12D06G5`).

### 1.2 Kiểm chứng tồn kho thực tế tại 4 cửa hàng Việt Nam (`research/shop_data/` + tra cứu trực tiếp)
Chỉ được chọn linh kiện từ: `thegioiic.com`, `icdayroi.com`, `dientutuyetnga.com`, `linhkienthuduc.com`.

| Linh kiện ứng viên | Shop xác thực | Giá (VNĐ) | Tồn kho xác thực | Ghi chú quan trọng |
|---|---|---:|---|---|
| `AO3401A` MOSFET Kênh P 30V 4A SOT-23 (IC11258) | `thegioiic.com` | 2.772 | **1.221** | Sẵn hàng lớn; $R_{DS(on)} \le 85\text{ m}\Omega$ @$-2.5\text{ V}$, $\le 50\text{ m}\Omega$ @$-4.5\text{ V}$; `1=G, 2=S, 3=D`. |
| `SI2301DS` MOSFET Kênh P 20V 2.3A SOT-23 | `thegioiic.com` | — | Có danh mục | Dòng thấp hơn `AO3401A` (2.3A < 2.5A đỉnh). |
| `WPM2341A` MOSFET Kênh P SOT-23 (dùng ở `pcb/v2/`) | — | — | **Không thấy sẵn kho ở `thegioiic`** | Không nên khóa cứng `WPM2341A` khi `AO3401A` sẵn 1.221 con! |
| `MMBT2222A` NPN 40V 0.6A SOT-23 | `thegioiic.com` | 456 | **5.320** | Dùng chung SKU cho cả Q1 (IR) và mạch điều khiển nguồn (nếu có). |
| `SS14` SMA Schottky 40V 1A (`1N5819` SMD) | `thegioiic.com` | 342 | **16.676** | `icdayroi`, `dientutuyetnga`, `linhkienthuduc` cũng có. |
| `Tụ Tantalum 100uF 10V 1411` (`TAJB107M010RNJ`, Kemet-B) | `thegioiic.com` | 7.300 | **1.511** | Vỏ 3528-21 (cao max `2.1 mm`). Chịu derating 2× trên rail 5V, 3× trên rail 3.3V! |
| `Tụ Tantalum 100uF 6.3V 1411` (`TAJB107K006RNJ`, Kemet-B) | `thegioiic.com` | 6.473 | 63 | Ít hàng hơn bản 10V và **KHÔNG** đủ derating cho rail 5V. |
| `Tụ Tantalum 470uF 16V SMD7343` (Kemet-D) | `icdayroi.com` | 10.000 | Còn hàng | Vỏ 7343-31 (`7.3×4.3×3.1 mm`), chiếm diện tích lớn và cao `3.1 mm`. |
| `Tụ Hóa 470uF 16V 8x12.5mm` THT | `thegioiic.com` | 912 | **3.177** | Chỉ vừa hốc sâu Zone F (`C1`), **KHÔNG** vừa khoang `7.6 mm` dưới `module_tray`. |
| `Tụ Gốm 0805 100nF 50V` | `thegioiic.com` | 217 | **249.217** | Rẻ, cực sẵn hàng, dễ hàn tay. |
| `Điện trở 0805 1%` (`180Ω`, `1k`, `4.7k`, `10k`, `100k`) | `thegioiic.com` | 95 | 3.600–76.700 | Đủ toàn bộ giá trị chuẩn. |
| `LED Đỏ 0805` | `thegioiic.com` | 262 | **43.207** | Báo nguồn `D2`. |
| `Đầu SH1.0mm 10P Thẳng Đứng` | `thegioiic.com` | 1.824 | **0 (HẾT HÀNG)** | Lỗi **C-05** của bản `pcb/v1/`. |
| `Đầu SH1.0mm 10P Nằm Ngang` | `thegioiic.com` | 1.710 | **206** | Khác footprint bản đứng; cáp ra ngang (cần kiểm tra hướng thoát dây trong CAD). |
| `Đầu SH1.0mm 8P Thẳng Đứng` | `thegioiic.com` | 1.482 | **131** | Dây bus 8P 20cm có ở `dientutuyetnga` (5.500đ). |
| `Đầu SH1.0mm 7P Thẳng Đứng` | `thegioiic.com` | 1.254 | **588** | Dây bus 7P 20cm có ở `dientutuyetnga` (5.000đ). |
| `Đầu SH1.0mm 6P Thẳng Đứng` / `Nằm Ngang` | `thegioiic.com` | 1.254 / 1.083 | **189** / **1.954** | Dây bus 6P 20cm có ở `dientutuyetnga` (4.500đ). |
| `Đầu SH1.0mm 5P Thẳng Đứng` | `thegioiic.com` | 1.083 | **455** | Dây bus 5P 20cm có ở `dientutuyetnga` (3.700đ). |
| `Đầu SH1.0mm 4P Thẳng Đứng` (IC8436) / `Nằm Ngang` (IC8424) | `thegioiic.com` | 855 | Nằm ngang **1.647** | Dây bus 4P 20cm có ở `dientutuyetnga`. |
| `Đầu SH1.0mm 3P Thẳng Đứng` (IC8435) | `thegioiic.com` | 855 | **58** | Dây bus 3P 20cm có ở `dientutuyetnga`. |
| `Đầu PH2.0mm 2P Thẳng` / `Cong` THT | `thegioiic.com` | 182 / 228 | **2.010** / **5.822** | Cáp `PH2.0-2P 20cm` có ở `icdayroi` (1.400đ). |
| `Hàng rào đực 2.54mm 1x40 Thẳng` | `thegioiic.com` | 798 | **8.012** | Hàn `U1` 2×20 xuyên carrier (thân nhựa 2.5 mm = đúng khe CAD). |
| `Jump Đực Đơn Cong 40P 1x40-2.54mm` (Right-Angle) | `dientutuyetnga.com` | — | Có bán | Bẻ 1×3 làm `J8` nằm ngang chống đụng `upper_tray`! (`thegioiic` cũng có `Hàng Rào Đực Đơn 2.54mm 40 Chân Nằm Ngang Dán SMD`). |

---

## 2. Đối chiếu Khách quan Hai Bộ KiCad Hiện có (`pcb/v1/` vs `pcb/v2/`)

Trích xuất trực tiếp từ `.kicad_sch` và `.kicad_pcb` bằng `.\.venv\Scripts\python.exe unified_plan\inspect_existing.py`:

| Hạng mục | Bản 1: `pcb/v1/vector_mainboard/` | Bản 2: `pcb/v2/vector_mainboard/` | Nhận xét kỹ thuật trung lập |
|---|---:|---:|---|
| Tổng symbol schematic | **61** (5 off-board: `C2..C6`) | **78** (3 off-board: `C4..C6`) | `pcb/v2/` thêm +17 symbol (mạch power-switch + charge-inhibit + tách `J9` + thêm tụ lọc + 2 TP). |
| Tổng footprint trên PCB | **56** | **75** | `pcb/v2/` nhồi thêm 19 footprint (chủ yếu ở mặt `B.Cu`). |
| Kích thước `Edge.Cuts` (CAD) | `74.70 × 37.80 mm` (`X∈[-41.2, 33.5]`, `Y∈[-18.9, 18.9]`), 18 prims, dày `1.2 mm`, 2 lớp | Giống hệt `74.70 × 37.80 mm`, 18 prims, dày `1.2 mm`, 2 lớp | Khớp `cad/dimensions.json` `Δ = 0.000 mm`. |
| 3 lỗ vít M2 (`H1, H2, H3`) | `(-1.35, 16.45)`, `(5.10, -16.45)`, `(12.86, -16.45)` (`Δ=0.000 mm`) | Giống hệt (`Δ=0.000 mm`) | Khớp 100% trụ đỡ trên `module_tray`. |
| Pinout `U1` (ESP32-S3 40 pin) | 16 GPIO dùng + 3 nguồn (`3V3/5V/GND`), 21 chân NC | **Giống hệt 100%** (0 khác biệt) | Sạch `GPIO35–37` (PSRAM), `19/20` (USB), `43/44` (UART0), `48` (WS2812), Camera DVP (`6–13,15–18`). |
| `U1` pad / drill / annular ring | 19 chân nối: `1.60/1.00` (ring `0.30 mm`); 21 chân NC: `1.30/1.00` (ring **`0.15 mm`**) | 19 chân nối: `1.60/1.00` (`0.30 mm`); 21 chân NC: `1.44/1.00` (ring `0.22 mm`) | Bản `pcb/v1/` dễ bong pad khi hàn tay (M-08); cần nâng lên `1.55–1.60 mm` (ring `0.275–0.30 mm`). |
| Mạch công tắc nguồn & sạc | `SS-12D06G5` đóng cắt trực tiếp toàn bộ dòng pin → `J1` (2 lỗ hàn trần `F.Cu` tại `(-3.5, -16.45)`). Không có load-sharing / charge-inhibit. | Thêm `J1` (`JST-PH 2P` trên `B.Cu` `(-39.0, -6.0)`), `Q2` (`WPM2341A` P-MOSFET high-side), `Q3/Q4` (`MMBT2222A`), `R23..R28`, `C17` (soft-start), `J15` (`+VBAT_IN, SW_EN, CHG_5V`) → tự ngắt nguồn khi cắm sạc TP4056. | `pcb/v1/` dính **M-01** (cháy công tắc) & **M-07** (overcharge pin LiPo). `pcb/v2/` sửa ý tưởng đúng nhưng chọn `WPM2341A` khó mua ở 4 shop, thêm tới 12 linh kiện (cần xét tối giản hóa hay giữ), và đặt `J1` **ĐÂM THẲNG VÀO `esp_rear_ledge`**! |
| Tụ bulk & decoupling nguồn | Chỉ có `C1` (470µF THT, `+VBAT`), `C7` (100µF 6.3V, `+3V3`), `C8..C13` (100nF). `C2/C3` (470µF Ø8×12.5) đẩy ra ngoài board. Thiếu 100nF trên `+5V_ACT`/`+5V_LOGIC` & thiếu bulk trên `+5V_BOARD`. | Đưa `C2` (`470uF 16V` SMD7343), `C3` (`100uF 10V` Kemet-B), `C14` (`100uF 10V` Kemet-B trên `+5V_BOARD`) lên `B.Cu`; nâng `C7` lên `100uF 10V`; thêm `C15/C16/C17` (100nF). | `pcb/v1/` dính **C-03** (`C2/C3` không lọt khe `7.6 mm`) & **M-02**. `pcb/v2/` đặt `C2` (`-37.8, 1.5`) và `C14` (`-39.0, 8.6`) **ĐÂM THẲNG VÀO `esp_rear_ledge`** (`0.0 mm` khe hở)! |
| Cổng lên đầu (`HEAD_BUS`) | `J9` (`JST-SH 10P` đứng — **HẾT HÀNG `stock=0`**, C-05). | Tách thành `J9A` (`SH 5P` `HEAD_LCD`, 3.3V) + `J9B` (`SH 5P` `HEAD_AUX`, 5V+I2C) đặt sát nhau tại `(-14.9, -16.5)` và `(-5.8, -16.5)`. | `pcb/v2/` tạo **BẪY CẮM NHẦM CHẾT CHIP (POKAYOKE)**: 2 giắc 5P giống hệt nhau cạnh nhau — cắm nhầm sẽ đưa **`+5V_ACT` thẳng vào `GPIO39` (`LCD_SCLK`) → CHÁY ESP32-S3**! |
| Cổng servo nâng (`J8`) | `PinHeader 1x3` đứng tại `(2.55, 16.45)` — đụng `upper_tray` (`0.70 mm`, C-04). | **Vẫn giữ nguyên** `PinHeader 1x3` đứng tại `(2.55, 16.45)`! | Cả 2 bản đều **CHƯA SỬA lỗi C-04**! |
| Track / Via / Zone | 1715 segs (min `0.25 mm`), 171 vias (`0.6/0.3`, 42 GND), 3 zones (`F.Cu`, `B.Cu`, `Keepout`). Power bị bóp `0.40 mm` (`+VBAT` 10.98mm, `+5V_ACT` 15.52mm, `+5V_LOGIC` 5.46mm, `+5V_BOARD` 9.20mm). `connect_pads=thru_hole_only`, `island_removal_mode=0`. | 1486 segs (min `0.20 mm`), 182 vias (`0.6/0.3`, 45 GND), **5 zones (trùng lặp 2 zone F.Cu + 2 zone B.Cu!)**. Power vẫn bị bóp `0.38–0.50 mm` (`+VBAT` 10.79mm, `+5V_ACT` 20.77mm!). `island_removal_mode=0`. | Cả 2 bản đều dính **M-03** (bóp nguồn), **m-03** (`island_removal_mode=0`), và **M-06** (silk tên cổng dưới thân ESP32). `pcb/v2/` còn lỗi trùng zone GND và **3 va chạm cứng vào `esp_rear_ledge`**! |
| ERC / DRC (báo cáo lưu) | ERC 0/0, DRC 0/0/0 | ERC 0/0, DRC 0/0/0 (nhưng chưa chạy kiểm định 3D `carrier_fit.py` sau sửa — 3 va chạm `esp_rear_ledge`!). | Không tin vào DRC=0 nếu bỏ qua kiểm tra 3D CAD và an toàn điện! |

---

## 3. Hiện trạng Cơ khí 3D & Giới hạn Z-Stackup (`cad/dimensions.json`, `cad/src/`, `cad/renders/`)

### 3.1 Hệ trục & Quy đổi tọa độ PCB ↔ CAD
- **Hệ trục CAD 3D:** `X` tiến về mặt robot, `Y` sang trái robot, `Z` hướng lên (`Z = 0` là mặt bàn).
- **Quy đổi KiCad PCB (`user-origin = 100, 100`):**
  $$X_{\text{PCB}} = 100.0 + X_{\text{CAD}}, \qquad Y_{\text{PCB}} = 100.0 - Y_{\text{CAD}}$$
- **Carrier PCB:** `Z_bottom = 19.70 mm`, `Z_top = 20.90 mm` (dày `1.20 mm`). Bao hình `X ∈ [-41.20, +33.50]`, `Y ∈ [-18.90, +18.90]`.
  - Hai hốc góc sau: tâm `(-40.5, ±17.0)`, bán kính `R = 3.10 mm` (tránh trụ vít góc Ø5.6).
  - Khe luồn dây cliff: `X ∈ [-37.459, -34.40], |Y| > 16.40`.
  - Khoét chữ U trước mũi cho ăng-ten ESP32-S3: `X > 10.50, |Y| ≤ 14.00`.
  - Nhánh trước `+Y` (`X ∈ [10.5, 33.5], Y ∈ [9.8..14.0, 18.9]`): chứa `J7 (M_R)` và `C1 (470µF)`.
  - Nhánh trước `-Y` (`X ∈ [10.5, 21.0], Y ∈ [-18.9, -14.0]`): chứa `H3` tại `(12.86, -16.45)`.

### 3.2 Bản đồ Giới hạn Chiều cao Z (Z-Stackup Envelope)

#### A. Mặt DƯỚI Carrier (`B.Cu`, `Z < 19.70 mm` — đo từ mặt dưới PCB hướng xuống)
| Vùng CAD `(X, Y)` | Vật cản phía dưới (`Z_max`) | Khe hở tối đa cho linh kiện `B.Cu` | Ghi chú bắt buộc |
|---|---|---:|---|
| **`esp_rear_ledge`**: `X ∈ [-42.5, -37.3]`, `Y ∈ [-11.5, +11.5]` | Gối đỡ thùng đế (`Z = 19.70`) | **`0.00 mm` (CẤM TUYỆT ĐỐI)** | Bất kỳ linh kiện nào trên `B.Cu` ở đây đều đâm vào nhựa cứng (`pcb/v2/` bị dính `J1, C2, C14`!). |
| **3 trụ đỡ `H1..H3`**: tâm `(-1.35, 16.45)`, `(5.10, -16.45)`, `(12.86, -16.45)`, `R = 2.80 mm` | Trụ `Ø5.0` trên `module_tray` (`Z = 19.70`) | **`0.00 mm` (CẤM TUYỆT ĐỐI)** | Vùng tiếp xúc mặt đỡ vít M2. |
| **Trần `DRV8833`**: `X ∈ [-19.0, -0.5]`, `Y ∈ [-8.0, +8.0]` | Module `DRV8833` (`Z = 15.3..19.3`) | **`0.40 mm` (CẤM LINH KIỆN)** | Chỉ đi đường đồng + soldermask (khuyến nghị dán Kapton); pad dây `J4/J5` đặt ngoài `|Y| ≥ 9.5 mm`. |
| **Trần `BMI160`**: `X ∈ [1.0, 14.0]`, `Y ∈ [-9.0, +9.0]` | Module `BMI160` (`Z = 15.3..18.3`) | **`1.40 mm` (chỉ SMD mỏng ≤ 0.8 mm)** | Tốt nhất giữ trống phần giữa, đặt pad `J12` ở `|Y| ≥ 9.5 mm`. |
| **Khoang trống trên `module_tray`**: `X ∈ [-19.2, +19.2]`, `|Y| ∈ [9.5, 18.6]` & `X ∈ [-36.8, -19.6]`, `|Y| ≤ 11.6` | Mặt `module_tray` (`Z = 15.30`) hoặc `motor_L` (`Z_max ≈ 16.8`) | **`2.90–4.40 mm`** (`4.4 mm` trên khay, `~2.9 mm` trên `motor_L` quanh `X=-34..-22, Y>-6`) | Vừa `0805` (`0.6 mm`), `SOT-23` (`1.1 mm`), `SMA SS14` (`2.2 mm`), `Tantalum Kemet-B` (`2.1 mm`), `WirePad SMD`, thậm chí `Tantalum Kemet-D` (`3.1 mm`) **CHỈ** ở vùng khe `4.4 mm`! |
| **Hốc sâu Zone B (sau-phải)**: `X ∈ [-34.0, -27.5]`, `Y ∈ [-18.6, -13.8]` | Đáy thùng đế (`Z = 6.50`), hở bên cạnh đuôi `motor_L` (`Y_end = -5.1`) | **`~12.5–13.0 mm`** | Vừa `J6` (`JST-PH 2P` đứng + giắc cái + uốn dây ~12 mm). |
| **Hốc sâu Zone F (trước-trái)**: `X ∈ [18.0, 33.5]`, `Y ∈ [9.8, 18.6]` | Đáy thùng đế (`Z = 6.50`), cạnh đuôi `motor_R` (`Y_end = +5.1`), `corner_notch` (`x_min=17.8, y_min=13.5`) | **`~12.5–13.0 mm`** | Vừa `C1` (`Ø8×12.5` tại `(27.25, 14.4)` cách `motor_R` `0.68 mm`, cách sàn `0.70 mm`). Lưu ý `J7` tại `(20.1, 15.6)` bị giắc cái `PHR-2` cạ `corner_notch` (`0.13 mm³`, lỗi **C-04**) → cần dịch `J7` lên `+Y`/`+X` hoặc dùng PH cong! |
| **Khoang dưới `module_tray` (ngoài carrier)**: `Z ∈ [6.50, 14.10]` | Chứa `2× MT3608` (`36×17×7 mm`) | **`7.60 mm` tổng** | **KHÔNG** thể chứa tụ hóa `Ø8×12.5 mm` (`C2/C3`, lỗi **C-03**) hay biến trở 3296W cao 10 mm! |

#### B. Mặt TRÊN Carrier (`F.Cu`, `Z > 20.90 mm` — đo từ mặt trên PCB hướng lên)
| Vùng CAD `(X, Y)` | Vật cản phía trên (`Z_min`) | Khe hở tối đa cho linh kiện `F.Cu` | Ghi chú bắt buộc |
|---|---|---:|---|
| **Dưới board `ESP32-S3-CAM`**: `X ∈ [-40.5, +10.5]`, `Y ∈ [-13.9, +13.9]` | Đáy PCB ESP32 (`Z = 23.40`) trừ `bottom_keepout = 1.4 mm` → `Z = 22.00` | **`1.10 mm` (CẤM LINH KIỆN & CẤM NHÃN SILK CỔNG)** | Chỉ đặt 2 hàng lỗ `U1` (`2×20` tại `|Y| = 12.70`). Nhãn silk cổng đặt ở đây bị ESP32 che kín 100% (M-06). |
| **Vùng ăng-ten RF**: `X ∈ [10.0, 24.0]`, `Y ∈ [-13.9, +13.9]` | Ăng-ten PCB ESP32-S3 (`Z = 25.0..28.1`) | **KHOÉT TRỐNG / KEEPOUT ĐỒNG CẢ 2 MẶT** | 0 track, 0 via, 0 pad, 0 copper pour. |
| **Dải mép dưới Pin `603450`**: `X ∈ [-39.7, -5.7]`, `|Y| ∈ [14.2, 18.9]` | Đáy pin LiPo (`Z = 31.30`) | **`10.40 mm`** | Vừa `JST-SH` đứng (`4.3 mm`) + giắc cái + uốn dây 26AWG (`~8.5 mm`, dư `1.9 mm`). |
| **Vùng dưới `upper_tray`**: `X ∈ [-5.7, +6.5]`, `|Y| ∈ [14.2, 18.9]` | Đáy `upper_tray` (`Z = 38.10`) | **`17.20 mm`** | `PinHeader 1x3` đứng + giắc DuPont SG90 cao `16.5 mm` → chỉ còn `0.70 mm` không uốn được dây (lỗi **C-04**) → phải đổi sang **header vuông góc (right-angle)** hoặc `JST-SH 3P`! |
| **Vùng dưới `deck` trước**: `X > 6.5`, `|Y| ∈ [14.2, 18.9]` | Trần trong `deck` (`Z ≈ 28.30`) | **`~7.40 mm`** | Chỉ đặt linh kiện thấp (SMD `D2/R1`, lỗ vít `H3`, đầu nối nằm ngang hoặc chân hàn mặt dưới `J7/C1`). |

### 3.3 Tọa độ Cổng Mặt sau (khóa từ `cad/dimensions.json` & `cad/src/body.py`)
- `ESP32 USB-C #1 (COM/CH340)`: `Y = -7.00 mm`, `Z = 26.60 mm`, mặt cổng `X = -41.50 mm` (cách mặt hốc `0.5 mm`).
- `ESP32 USB-C #2 (USB Native)`: `Y = +7.00 mm`, `Z = 26.60 mm`, mặt cổng `X = -41.50 mm`.
- `TP4056 USB-C (Sạc)`: `Y = -12.70 mm`, `Z = 42.50 mm`, mặt cổng `X = -41.40 mm`.
- `SS-12D06G5 (Khe công tắc trượt)`: `Y = +4.00 mm`, `Z = 41.80 mm`, khe `5.2 × 2.6 mm`.
- **Cổng dây cổ (Head Umbilical):** `body.fpc_slot` ở `X = [19.0, 25.0], Y = [-12.0, +4.0]`; `head.wire_hole` dịch lên `X = [28.51, 33.43]` khi đầu ngẩng `+35°` (khe trên deck còn `3.33 mm`, M-04 — cần tách FPC đi trên `fpc_channel` còn dây `HEAD_BUS` đi dọc hông `-Y` thẳng xuống đầu nối `HEAD` trên mép `-Y` của carrier!).

---

## 4. Danh mục Lỗi Đã Phát Hiện Cần Giải Quyết Triệt Để (từ `docs/07` + `inspect_existing.py`)

### 4.1 Nhóm Lỗi Thuộc Phạm vi Điện / BOM / Carrier PCB (BẮT BUỘC xử lý dứt điểm trong `SPEC_01` & `SPEC_02`)
1. **`C-03` (CRITICAL):** `C2/C3` (`470µF Ø8×12.5`) không lọt khoang `7.6 mm` dưới `module_tray` → phải chuyển tụ bulk sang trên carrier PCB (dạng SMD tantalum vỏ thấp) và kiểm tra chiều cao biến trở `MT3608`.
2. **`C-04` (CRITICAL):** `J8` (`SRV_LIFT`) dạng đứng đụng `upper_tray` (`0.70 mm` khe dây) → đổi sang đầu nối nằm ngang (right-angle) hoặc thấp (`JST-SH 3P`). `J7` (`M_R`) giắc cái cạ `module_tray.corner_notch` (`0.13 mm³`) → dịch tọa độ `J7` hoặc đổi hướng/kiểu chân `PH2.0`.
3. **`C-05` (CRITICAL):** `J9` (`SH 10P` đứng) hết hàng `stock = 0` → thay bằng đầu nối có sẵn hàng ở 4 shop VN nhưng **TUYỆT ĐỐI KHÔNG** dùng 2 giắc 5P giống nhau (lỗi pokayoke chết chip ở `pcb/v2/`!). Đồng thời đặt **Cổng kiểm định thước kẹp bắt buộc** cho board `ESP32-S3-CAM` (`58.2 mm` vs `65.5 mm`, lệch đuôi USB-C `+9.6 mm`).
4. **`AGY-01` (CRITICAL — phát hiện mới từ `pcb/v2/`):** `J1`, `C2`, `C14` trên `B.Cu` đâm xuyên trực tiếp vào gối đỡ `esp_rear_ledge` (`X∈[-42.5, -37.3], |Y|≤11.5, Z=19.7`). `SPEC_02` bắt buộc khóa vùng cấm linh kiện `B.Cu` này (`0.00 mm`).
5. **`AGY-02` (CRITICAL — phát hiện mới từ `pcb/v2/`):** `J9A` (`HEAD_LCD`, 3.3V) và `J9B` (`HEAD_AUX`, `+5V_ACT`) cùng là `JST-SH 5P` đặt sát nhau → cắm nhầm 1 lần là đưa `5V` vào `GPIO39` cháy ESP32-S3! Phải dùng **số chân bất đối xứng** (vd `7P` + `3P`, hoặc `6P` + `4P`) hoặc `10P` ngang nếu đủ khe!
6. **`M-01` (MAJOR):** Công tắc `SS-12D06G5` quá tải dòng đỉnh (`2.5–4.4A`) + inrush tụ → phải có MOSFET P-channel sẵn ở 4 shop (`AO3401A`, 4A, tồn 1.221 ở `thegioiic.com`) + soft-start thay thế tải dòng trực tiếp qua công tắc.
7. **`M-02` (MAJOR):** Thiếu `100 nF` decoupling trên `+5V_ACT`, `+5V_LOGIC` và thiếu tụ bulk trên `+5V_BOARD` (sau `D1`).
8. **`M-03` (MAJOR):** Đường nguồn `+VBAT/+5V_ACT/+5V_LOGIC/+5V_BOARD` bị bóp xuống `0.38–0.40 mm` dọc đường và chuyển lớp bằng via đơn → phải giữ `≥ 0.80 mm` (chỉ thắt cục bộ sát pad) + tối thiểu 2 via song song tại chỗ chuyển lớp rail công suất.
9. **`M-06` (MAJOR):** Toàn bộ 7 nhãn cổng `F.Silkscreen` bị thân board ESP32-S3 che kín; `J8` thiếu nhãn `S / + / -`; `J9..J14` thiếu chấm Pin 1 ngoài.
10. **`M-07` (MAJOR):** Sạc `TP4056` không có mạch chia tải / ngắt tải khi sạc (`charge-inhibit` / `load-sharing`), và `J1` không chống ngược cực.
11. **`M-08` (MAJOR):** 21 pad NC của `U1` vòng đồng quá mảnh (`0.15 mm` ở `pcb/v1/`, `0.22 mm` ở `pcb/v2/`) và zone GND dùng `thru_hole_only` (pad SMD GND nối đặc khó hàn tay).
12. **`m-03` (MINOR):** `island_removal_mode = 0`, `pcb/v2/` bị trùng lặp 2 zone GND mỗi lớp, và trace `MOT_R_IN2` tiến sát biên RF Keepout (`0.58 mm`).

### 4.2 Nhóm Lỗi Thuộc `cad/` (Ghi chú Đồng bộ — KHÔNG sửa file `cad/` ở phiên này)
- `C-01` (`lift_frame` liền mảnh gãy PLA), `C-02` (`upper_tray` không vặn được vít từ trên & thiếu gá giữ `TP4056`/`SS-12D06G5`), `C-05` (`esp_front_stop` lệch `7.8 mm`), `M-04` (`fpc_slot` hẹp khi ngẩng `+35°`), `M-05` (một số thành vỏ mỏng `0.6–1.2 mm`). Các mục này được ghi rõ trong phần "Ghi chú đồng bộ CAD" ở `SPEC_02`, không đụng vào thư mục `cad/`.
