# 01 — Đề xuất Độc lập BOM & Schematic (Hardcore-Auditor — Phe An toàn Điện & Cơ khí Khắt khe)

> **Vai trò:** Hardcore-Auditor (Zero-Tolerance Electrical & Mechanical Safety)  
> **Dự án:** Desktop Companion Robot — Vector v18 Pro Max (`ESP32-S3-WROOM-1-N16R8 CAM`)  
> **Nguyên tắc khóa cứng:** Không khoan nhượng với mọi lỗi gây cháy chip, nổ tụ tantalum, brownout, cháy công tắc, phồng pin LiPo, cắm nhầm 5V vào GPIO 3.3V, lật gương footprint hoặc va chạm 3D. Mọi linh kiện khóa 100% vào tồn kho xác thực của 4 shop VN (`thegioiic.com`, `icdayroi.com`, `dientutuyetnga.com`, `linhkienthuduc.com`).

---

## 1. Truy sát Mọi Lỗ hổng Chết người ở 2 Bản cũ (`pcb/v1/` và `pcb/v2/`)

Cả hai bộ KiCad cũ đều báo `ERC = 0 / DRC = 0`, nhưng **đều KHÔNG ĐẠT AN TOÀN PHẦN CỨNG** nếu đem đi sản xuất. Dưới đây là bản kết tội kỹ thuật dựa trên số liệu đo thực tế:

### 1.1. Nguy cơ Brownout & Quá tải Pin (`2.5 A` đỉnh / `4.4 A` kẹt đồng thời)
- Ngân sách dòng phía pin LiPo `603450` (1S 3.7V 1200 mAh, mạch bảo vệ `TP4056` + `DW01/FS8205` có ngưỡng OCP $\approx 3.0\text{ A}$):
  - Nhánh `+5V_LOGIC` (`MT3608 #2` @ `5.2 V`, $\eta = 85\%$): đỉnh Wi-Fi TX (`370 mA`) + OV2640 (`60 mA`) + LCD (`30 mA`) + ToF/IMU/ADS (`23 mA`) + 4 LED IR (`80 mA`) = `0.56 A` → **`0.93 A` @3.7V** (`1.04 A` @3.3V phía pin).
  - Nhánh `+5V_ACT` (`MT3608 #1` @ `5.0 V`, $\eta = 85\%$): đỉnh thực tế `0.72 A` → **`1.15 A`** phía pin; kẹt 2× `SG90` (`1.30 A`) + `MAX98357A` max (`0.35 A`) = `1.65 A` → **`2.62 A`** phía pin.
  - Nhánh `VMOT` (`DRV8833` + 2× `GA12-N20` chạy thẳng `+VBAT`): chạy `0.25 A`, khởi động `0.40 A`, kẹt 2 motor **`0.75 A`**.
  - **Tổng dòng pin:** điển hình `0.80 A`, đỉnh thực tế **`2.50 A`**, kẹt đồng thời xấu nhất **`4.40 A`** (vượt OCP `3.0 A` của `DW01` → sập nguồn tức thời nếu không có tụ bulk tách nhánh và kiểm soát inrush).
- **Lỗi `M-02` ở `pcb/v1/`:** `Konnect-EDA` gắn cờ `ERROR rail_missing_decoupling` trên cả `+5V_ACT` (chứa ampli Class-D `MAX98357A` chuyển mạch ~300 kHz và 2 servo) lẫn `+5V_LOGIC` (0 tụ gốm `100 nF`); và `WARNING rail_missing_bulk_capacitance` trên `+5V_BOARD` (sau `D1` `SS14` chỉ có `C11 = 100 nF`, không có tụ bulk hứng xung `80 mA` của 4 LED IR và bước dòng `370 mA` Wi-Fi TX qua LDO ESP32 → gây sụt áp tức thời reset brownout).

### 1.2. Cháy công tắc `SS-12D06G5` (`M-01`) & Phồng/Hỏng pin LiPo qua `TP4056` (`M-07`)
- **`pcb/v1/` dính `M-01`:** Nối trực tiếp toàn bộ dòng pin (`2.5 A` đỉnh, `4.4 A` kẹt) và dòng nạp xung (`inrush`) vào tổng **`1.810 µF`** tụ bulk qua công tắc trượt `SS-12D06G5` (datasheet thực tế chỉ chịu `0.5 A @ 50 VDC`, shop ghi `2 A` — vượt định mức `2×–8×`, chắc chắn cháy rỗ/dính tiếp điểm và gây sụt áp lớn tại tiếp điểm).
- **`pcb/v1/` dính `M-07`:** `TP4056 OUT+` nối thẳng tới tải mà không có `charge-inhibit` hay `load-sharing`. Nếu cắm sạc USB-C khi công tắc đang bật, dòng tiêu thụ hệ thống (`0.4–1.0 A`) lớn hơn ngưỡng kết thúc sạc $I_{\text{term}} = 0.1 \times I_{\text{chg}} = 100\text{ mA}$ của `TP4056` → **IC sạc không bao giờ ngắt ở `4.20 V`**, giữ pin ở điện áp cao liên tục gây phân hủy điện phân, phồng và nguy cơ cháy nổ LiPo. Ngoài ra `J1` chỉ là 2 lỗ hàn dây trần, **0 bảo vệ ngược cực**.

### 1.3. Bẫy Chết Chip & Va chạm Cơ khí Nghiêm trọng ở `pcb/v2/`
`pcb/v2/` cố vá `pcb/v1/` nhưng tạo ra **4 lỗi chết người mới** và bỏ sót `C-04`:
1. **`AGY-02` (Bẫy cắm nhầm cháy ESP32-S3 tức thì):** Tách `J9` (`SH 10P` hết hàng) thành `J9A` (`HEAD_LCD`, 3.3V) và `J9B` (`HEAD_AUX`, chứa **`+5V_ACT`**) nhưng **CẢ HAI cùng dùng `JST-SH 5P` đặt sát cạnh nhau** (`(-14.9, -16.5)` và `(-5.8, -16.5)`), chưa kể `J10` (`SPK`, chứa `+5V_ACT`) **CŨNG là `JST-SH 5P`**! Có tới **3 giắc `SH 5P` giống hệt nhau trên cùng 1 board**: chỉ cần cắm nhầm 1 lần giữa `J9A`/`J9B`/`J10` là bơm trực tiếp **`+5.0 V` vào `GPIO39` (`LCD_SCLK`) hoặc `GPIO40–42` (`I2S`)** (abs max `3.6 V`) → **CHÁY CHẾT ESP32-S3 NGAY LẬP TỨC**.
2. **Khóa linh kiện không xác thực tồn kho:** `pcb/v2/` dùng `WPM2341A` làm MOSFET nguồn `Q2`, **không thấy sẵn tồn kho ở `thegioiic.com` / 4 shop VN**, trong khi `AO3401A` (`30V 4A SOT-23`, `IC11258`) đang tồn tới **1.221 con** ở `thegioiic.com` với giá 2.772đ.
3. **`AGY-01` (3 va chạm cứng `0.00 mm` vào `esp_rear_ledge`):** Đặt `J1` (`JST-PH 2P` tại `(-39.0, -6.0)`), `C2` (`SMD7343` tại `(-37.8, +1.5)`), và `C14` (`Kemet-B` tại `(-39.0, +8.6)`) lên `B.Cu` nằm lọt trong gối đỡ nhựa `esp_rear_ledge` (`X ∈ [-42.5, -37.3], Y ∈ [-11.5, +11.5], Z = 19.70`, khe hở **`0.00 mm`**) → **bẻ gãy carrier PCB hoặc đập vỡ tụ tantalum khi vặn vít `H1..H3`**!
4. **Bỏ sót `C-04` trên `J8` & `J7`:** `pcb/v2/` vẫn giữ nguyên `J8` (`PinHeader 1×3` đứng tại `(2.55, 16.45)`) làm giắc DuPont `SG90` đạt `Z = 37.40 mm` so với đáy `upper_tray` `Z = 38.10 mm` (chỉ còn **`0.70 mm`**, không thể bẻ dây); và chưa giải quyết `J7` (`M_R` giắc cái `PHR-2` cạ `module_tray.corner_notch` `0.13 mm³`). Chưa kể `pcb/v2/` còn lỗi trùng lặp 2 zone GND trên cả `F.Cu` và `B.Cu` và vẫn bóp `+5V_ACT` xuống `0.38–0.50 mm` (`20.77 mm` tổng dài).

### 1.4. Lỗi Tụ Bulk `C2/C3` (`C-03`), Derating Tantalum (`≥ 50%`) & Chiều cao `MT3608`
- **Lỗi `C-03`:** Khoang chứa `2× MT3608` dưới `module_tray` chỉ cao **`14.10 - 6.50 = 7.60 mm`**. Tụ hóa `C2/C3` (`470 µF 16V Ø8.0×12.5 mm`) ở `pcb/v1/` đặt nằm ngang vẫn dày `8.00 mm > 7.60 mm` → **không thể đóng khay**! Đồng thời biến trở `3296W` trên module `MT3608` chuẩn cao `10–11.5 mm` cũng vượt trần `7.60 mm`.
- **Vi phạm Derating Điện áp Tantalum (nguy cơ cháy tụ MnO2):**
  - Tụ tantalum rắn (`MnO2`) trên rail trở kháng thấp (ngõ ra boost / nguồn số) **BẮT BUỘC derating điện áp $\ge 50\%$** ($V_{\text{applied}} \le 0.50 \times V_{\text{rated}}$).
  - **CẤM TUYỆT ĐỐI** tụ tantalum `6.3 V` trên rail `5 V` ($5.0/6.3 = 79.4\%$ → cháy chập khi có xung khởi động). Ngay cả `C7 = 100 µF 6.3 V` ở `pcb/v1/` trên rail `3.3 V` cũng chỉ đạt derating `47.6%` (`< 50%`) và tồn kho chỉ `63` con → **bắt buộc nâng lên `10 V` (`TAJB107M010RNJ`, tồn `1.511` con, derating `67%`)**.
  - **Cảnh báo nghiêm ngặt ở `pcb/v2/` cho `C3` (`+5V_LOGIC = 5.2 V`):** `pcb/v2/` dùng tụ `100 µF 10 V` trên rail `5.2 V` → $5.2/10 = 52\%$ (**derating chỉ `48% < 50%`** và chỉ cần chỉnh nhích biến trở `MT3608 #2` lên `5.5–6.0 V` là tụ rơi vào vùng mất an toàn!). Vì vậy trên `+5V_ACT (5.0 V)` và `+5V_LOGIC (5.2 V)` **BẮT BUỘC dùng tụ tantalum `16 V` (`470 µF 16V SMD7343`, derating `67.5%–68.8%`)**, còn `+5V_BOARD` (`4.85 V` sau sụt áp `D1`) mới dùng `100 µF 10 V` (`TAJB107M010RNJ`, derating `51.5% ≥ 50%`).

### 1.5. Audit Chân ESP32-S3-N16R8, I2C, DRV8833, `LCD_RST` RC & Cực tính
- **Chân cấm ESP32-S3-N16R8 (bắt buộc để `NC` 100% trên carrier):** `GPIO35/36/37` (bus Octal PSRAM 8MB), `GPIO19/20` (USB D−/D+ native ra hốc sau), `GPIO43/44` (UART0 ↔ CH340), `GPIO48` (WS2812 on-board), và 12 chân dữ liệu/sync Camera DVP (`GPIO6–13, 15–18`).
- **Chân Strapping:**
  - `GPIO0` (`LCD_DC`): đầu vào CMOS trở kháng cao của `ST7789` → không kéo thấp khi boot.
  - `GPIO3` (`SRV_LIFT_PWM`): strap JTAG vô hại khi chưa đốt eFuse + `R10 = 10 kΩ` kéo xuống → không giật servo.
  - `GPIO45` (`IR_EMIT_EN`): strap `VDD_SPI` (**bắt buộc `LOW` lúc boot** để Flash/PSRAM chạy `3.3 V`, nếu `HIGH` → chuyển `1.8 V` treo boot!) → `R12 (1k) + R13 (10k) = 11 kΩ` xuống `GND` ép cứng `0.00 V` lúc reset.
  - `GPIO46` (`SRV_HEAD_PWM`): strap ROM-log/boot → `R11 = 10 kΩ` kéo xuống `GND`.
- **Pull-up I2C (`GPIO4/5`) — Tính điện trở song song thực tế:**
  - Bus gồm 4 thiết bị: `OV2640` (`0x30`), `VL53L0X` (`0x29`), `BMI160` (`0x69`), `ADS1115` (`0x48`). Carrier lắp 1 cặp `R4/R5 = 10 kΩ` lên `+3V3_LOGIC`.
  - Trường hợp chuẩn (carrier `10k` $\parallel$ 4 module `10k`): $R_{\text{eq}} = 2.00\text{ k}\Omega \implies I_{OL} = \frac{3.3 - 0.4}{2000} = 1.45\text{ mA} < 3.0\text{ mA}$ (chuẩn I2C Fast-Mode).
  - Trường hợp xấu nhất (carrier `10k` $\parallel$ CAM `4.7k` $\parallel$ BMI160 `4.7k` $\parallel$ VL53L0X `10k` $\parallel$ ADS1115 `10k`): $R_{\text{eq}} = 1.38\text{ k}\Omega \implies I_{OL} = 2.10\text{ mA} < 3.0\text{ mA}$ (vẫn an toàn; nếu carrier lắp `4.7k` ngay từ đầu sẽ tụt xuống `1.19 kΩ` rất sát ngưỡng!).
  - Trường hợp các module không có pull-up ($R_{\text{eq}} = 10\text{ k}\Omega$, $C_b \approx 100\text{ pF}$): $t_r = 0.8473 R_p C_b = 847\text{ ns}$ (đạt 100 kHz, không đạt 400 kHz → cổng kiểm định bắt buộc đo ôm thực tế và đổi `R4/R5` sang `4.7 kΩ` nếu đo `> 5 kΩ`, hoặc tháo bỏ nếu `< 1.2 kΩ`).
- **`DRV8833` `nSLEEP` & `IN1..4`:** Đồng bộ lại lỗi tài liệu `m-02` (`docs/02_bom.md` L41 ghi nhầm kéo xuống): `DRV_nSLEEP` kéo **LÊN `+3V3_LOGIC`** qua `R14 = 10 kΩ`; cả 4 ngõ vào `MOT_L_IN1/2` (`GPIO14/21`) và `MOT_R_IN1/2` (`GPIO47/2`) đều có trạng thái reset Hi-Z và được kéo **XUỐNG `GND`** bởi `R6..R9 = 10 kΩ` → lúc reset `IN1..4 = 0 V`, cầu H ở chế độ **COAST**, cấm tuyệt đối tình trạng giật motor. Hai tụ gốm tròn `100 nF 50V` (`C_M1, C_M2`) bắt buộc hàn thẳng lên 2 cực mỗi motor N20 triệt nhiễu chổi than.
- **`LCD_RST` RC (`m-02`):** Đưa thành linh kiện off-board chính thức trong schematic (`R_LCD = 10 kΩ` lên `+3V3_LOGIC`, `C_LCD = 100 nF` xuống `GND` ngay tại module LCD ở đầu): $\tau = 1.0\text{ ms} \gg 10\text{ }\mu\text{s}$ (`t_RW` tối thiểu của `ST7789`).
- **Cực tính chết người bắt buộc kiểm tra:**
  - **Cảnh báo Tantalum SMD (`C2, C3, C7, C14`):** Khác với tụ hóa trụ nhôm và diode, **vạch in đậm/vát cạnh trên tụ tantalum SMD là cực DƯƠNG (`+`)**! Hàn ngược cực sẽ phát hỏa ngay khi cấp điện.
  - `D1` (`SS14`): `K` (vạch trắng) = `+5V_BOARD`, `A` = `+5V_LOGIC`.
  - `D2` (`LED Đỏ 0805`): `A` = `LED_PWR_A`, `K` (chấm/vạch xanh) = `GND`.
  - `Q1, Q3, Q4` (`MMBT2222A` SOT-23): `1=B, 2=E, 3=C`.
  - `Q2, Q5` (`AO3401A` SOT-23): `1=G, 2=S, 3=D`.
  - `C1` (`470 µF 16V` THT): `Pin 1 (+, chân dài/pad vuông)` = `+VBAT`, `Pin 2 (-, vạch trắng)` = `GND`.
  - `J1` (`PWR_IN`): `1=+VBAT_IN` (Đỏ), `2=GND` (Đen).
  - `J8` (`SRV_LIFT`) & `J9B` (`HEAD_SRV_5V`): `1=PWM_SIG`, `2=+5V_ACT`, `3=GND`.
  - `J10` (`SPK`): `1=+5V_ACT`, `2=GND`, `3=I2S_BCLK`, `4=I2S_LRCLK`, `5=I2S_DOUT`.

---

## 2. Thiết kế Mạch Bảo vệ Nguồn, Soft-Start, Charge-Inhibit & Pokayoke Tuyệt đối

### 2.1. Mạch Công tắc MOSFET P-Channel (`AO3401A`) + Chống Ngược Cực (`Q5`) + Miller Soft-Start + Charge-Inhibit

Thay thế hoàn toàn mạch đóng cắt trực tiếp nguy hiểm ở `pcb/v1/` và linh kiện không rõ tồn kho (`WPM2341A`) ở `pcb/v2/` bằng cấu trúc **Back-to-Back Common-Source `2× AO3401A` + `2× MMBT2222A`**:

```text
+VBAT_IN (J1.1) ──► [Q5: AO3401A] ── VBAT_MID ──► [Q2: AO3401A] ──► +VBAT (VMOT, MT3608 #1/#2)
                     D(3)     S(2)                 S(2)     D(3)
                        G(1)                         G(1)=PMOS_G
                         │                            ├── R23 (100k) ──► VBAT_MID
                     R29 (10k)                        ├── C17 (100nF) ─► +VBAT  [Miller Soft-Start]
                         │                            └── R24 (10k)  ──► Q3.C (MMBT2222A)
                        GND                                               Q3.E ──► GND
                                                                          Q3.B ──┬── R25 (10k) ◄── SW_EN (J15.1)
                                                                                 ├── R26 (100k) ──► GND
                                                                                 └── Q4.C (MMBT2222A)
                                                                                      Q4.E ──► GND
                                                                                      Q4.B ──┬── R27 (10k) ◄── CHG_5V (J15.2)
                                                                                             └── R28 (10k) ──► GND
```

**Lưu ý đấu nối `SS-12D06G5` chống đoản mạch:** Chân `COM` nối `SW_EN` (`J15.1`); chân `ON` nối `TP4056 OUT+` (`+VBAT_IN`); chân `OFF` **ĐỂ TRỐNG (`NC`)** (tuyệt đối không nối `GND` vào chân `OFF` để tránh ngắn mạch chớp nhoáng nếu công tắc rẻ tiền bị make-before-break; `R26 = 100 kΩ` đã kéo `Q3.B` về `0 V`).

#### A. Chứng minh Chống Ngược Cực Tuyệt đối (`Q5` — `AO3401A`)
- **Cực tính đúng (`+VBAT_IN = +3.0..+4.2 V`):** Diode nội của `Q5` (`Anode = D`, `Cathode = S`) phân cực thuận nạp `VBAT_MID` lên $\approx V_{BAT} - 0.7\text{ V} \ge 2.3\text{ V}$. Do `Q5.G = 0 V` (qua `R29 = 10 kΩ`), $V_{GS(Q5)} = -2.3\text{ V} < V_{GS(th),\max} (-1.3\text{ V})$ → `Q5` mở bão hòa, kéo `VBAT_MID` sát `+VBAT_IN` ($V_{GS(Q5)} = -3.0..-4.2\text{ V}$).
- **Cắm/hàn ngược cực (`+VBAT_IN = -3.7 V`, `GND = 0 V`):** `Q5.D = -3.7 V`, `Q5.S = 0 V`, `Q5.G = 0 V`. Diode nội (`D → S`) bị phân cực **NGƯỢC** và $V_{GS} = 0\text{ V}$, $V_{GD} = +3.7\text{ V}$ → `Q5` khóa cứng (`0 mA`). Toàn bộ 4 tụ tantalum (`C2, C3, C7, C14`), `C1`, `DRV8833`, `MT3608` và `ESP32-S3` được bảo vệ 100% không cháy nổ.

#### B. Chứng minh 4 Tổ hợp Trạng thái (`SW = ON/OFF × CHG = 0V/5V`) tại `VBAT = 3.0 V .. 4.2 V`

| Tổ hợp | `SW_EN` | `CHG_5V` | `Q4` (`Inhibit`) | `Q3` (`Enable`) | `V_GS(Q2)` @ `3.0V / 3.7V / 4.2V` | `Q2` & `+VBAT` | Dòng tải trên pin / qua công tắc |
|---|---|---|---|---|---|---|---|
| **1. Tắt bình thường** | Hở (`OFF`) | `0 V` | **OFF** (`R28=10k→GND`) | **OFF** (`R26=100k→GND`) | `0.00 V / 0.00 V / 0.00 V` | **OFF (`0.00 V`)** | Pin: **`< 1 µA`**; Công tắc: `0 mA` |
| **2. Chạy bình thường** | `+VBAT_IN` (`ON`) | `0 V` | **OFF** (`0 V`) | **Bão hòa ON** ($I_{B3}=228\text{–}348\text{ }\mu\text{A}$, $\beta_{\text{forced}} \le 1.2 \ll 100$, $V_{CE3} < 0.05\text{ V}$) | **`-2.68 V / -3.32 V / -3.77 V`** (vượt chuẩn `-2.5 V`!) | **ON (`+VBAT ≈ VBAT_IN`)** | Công tắc chỉ gánh **`0.23–0.36 mA`** (giảm **10.000×** so với `pcb/v1/`!) |
| **3. Sạc chuẩn (`SW=OFF`)** | Hở (`OFF`) | `4.5–5.0 V` | **Bão hòa ON** ($I_{B4}=320\text{–}370\text{ }\mu\text{A}$) | **OFF** (`Q3.B < 0.05 V`) | `0.00 V / 0.00 V / 0.00 V` | **OFF (`0.00 V`)** | Tải trên pin: **`0.00 µA`** (`TP4056` ngắt chuẩn ở `100 mA`) |
| **4. Sạc quên tắt (`SW=ON`)** | `+VBAT_IN` (`ON`) | `4.5–5.0 V` | **Bão hòa ON** ($I_{B4}=320\text{–}370\text{ }\mu\text{A}$, $I_{C4}\le 415\text{ }\mu\text{A}$, $\beta_{\text{forced}} \le 1.3 \ll 100$) | **KHÓA CỨNG OFF** (`Q3.B ≤ 0.08 V << 0.55 V`) | `0.00 V / 0.00 V / 0.00 V` | **KHÓA CỨNG OFF (`0.00 V`)** | Tải rò trên pin: **`0.415 mA`** (`0.4%` ngưỡng `100 mA` của `TP4056` → **ngắt sạc 100% an toàn!**) |

*Lưu ý chống nhiễu rò `TP4056`:* Dùng `R28 = 10 kΩ` (thay vì `100 kΩ`) đòi hỏi dòng rò ngược từ `TP4056 IN+` phải `> 60 µA` (gấp `30×` dòng rò datasheet `< 2 µA`) mới có thể ảnh hưởng `Q4` → miễn nhiễm hoàn toàn với các mạch `TP4056` giá rẻ.

#### C. Tính Sụt áp $I \cdot R_{DS(on)}$, Công suất Tiêu tán $P_D$ & Miller Soft-Start (`C17`)
- Thông số `AO3401A` (`thegioiic.com` IC11258, tồn **1.221**): $V_{DS} = -30\text{ V}$, $I_D = -4.0\text{ A}$ liên tục ($-30\text{ A}$ xung), $R_{DS(on),\max} = 50\text{ m}\Omega$ @$-4.5\text{ V}$ (typ `38 mΩ`), $85\text{ m}\Omega$ @$-2.5\text{ V}$ (typ `52 mΩ`), $P_{D,\max} = 1.4\text{ W}$ ($0.9\text{ W}$ ổn định trên pad nhỏ, $R_{\theta JA} \approx 125^\circ\text{C/W}$).
- Nội suy xấu nhất theo `VBAT`:
  - Tại `3.7 V` ($V_{GS} = -3.32\text{ V}$ trên `Q2`, $-3.7\text{ V}$ trên `Q5`): $R_{DS(on),\max} \approx 65\text{ m}\Omega$ (typ `44 mΩ`).
  - Tại `3.0 V` ($V_{GS} = -2.68\text{ V}$ trên `Q2`, $-3.0\text{ V}$ trên `Q5`): $R_{DS(on),\max} \approx 78\text{ m}\Omega$ (typ `50 mΩ`).
- **Bảng sụt áp & nhiệt độ mối nối trên `Q2` và `Q5` (mỗi con riêng rẽ):**
  - Chạy điển hình (`0.8 A` @ `3.7 V`): $\Delta V_{\text{mỗi con}} = 52\text{ mV}$ (tổng `Q5+Q2` = `104 mV`), $P_D = 0.8^2 \times 0.065 = 41.6\text{ mW}$ ($\Delta T_J \approx 5.2^\circ\text{C}$).
  - Đỉnh thực tế (`2.5 A` @ `3.7 V`): $\Delta V_{\text{mỗi con}} = 162.5\text{ mV}$ (tổng `325 mV`, typ `220 mV` → `+VBAT = 3.38–3.48 V`), $P_D = 2.5^2 \times 0.065 = 406\text{ mW}$ (typ `275 mW`, $\Delta T_J \approx 50.8^\circ\text{C} \implies T_J \approx 76^\circ\text{C} \ll 150^\circ\text{C}$).
  - Kẹt tải trước khi `DW01` ngắt (`3.0 A` @ `3.3 V`, $R_{DS(on),\max} \approx 72\text{ m}\Omega$): $\Delta V_{\text{tổng}} = 432\text{ mV}$ (`+VBAT = 2.87 V > 2.7 V` UVLO của `DRV8833` và `> 2.0 V` của `MT3608`), $P_{D,\text{mỗi con}} = 648\text{ mW} < 900\text{ mW}$ (an toàn cho tới khi `DW01` cắt sau ~10 ms).
- **Tính Miller Soft-Start (`C17 = 100 nF` mắc giữa `PMOS_G` và `+VBAT`, KHÔNG mắc `G-S`):**
  - Tại cao nguyên Miller ($V_G \approx 4.2 - 1.3 = 2.9\text{ V}$): $I_{R24} = \frac{2.9 - 0.05}{10\text{ k}\Omega} = 285\text{ }\mu\text{A}$, $I_{R23} = \frac{1.3}{100\text{ k}\Omega} = 13\text{ }\mu\text{A} \implies I_{\text{Miller}} = 272\text{ }\mu\text{A}$.
  - Tốc độ dốc lên của `+VBAT`: $\frac{dV}{dt} = \frac{I_{\text{Miller}}}{C_{17}} = \frac{272\text{ }\mu\text{A}}{100\text{ nF}} = 2.72\text{ V/ms} \implies t_{\text{rise}}(0\to 4.2\text{ V}) = \mathbf{1.54\text{ ms}}$.
  - Dòng nạp inrush vào `C1` (`470 µF`) + tụ ngõ vào `2× MT3608` (`~50 µF`): $I_{\text{inrush}} = 520\text{ }\mu\text{F} \times 2.72\text{ V/ms} = \mathbf{1.41\text{ A} \ll 3.0\text{ A}}$ (không kích hoạt giả `DW01` OCP!).
  - Năng lượng đóng mạch: $E_{\text{sw}} \approx \frac{1}{2} (520\text{ }\mu\text{F})(4.2)^2 = 4.59\text{ mJ}$ trong `1.54 ms` ($P_{\text{avg}} \approx 3.0\text{ W}$ ở $V_{DS} \le 4.2\text{ V}$, nằm sâu bên trong đường SOA `10 ms` của `AO3401A`).

### 2.2. Giải pháp Pokayoke Tuyệt đối (`HEAD_BUS`, `J1`, `J8`, `J15`) & Sửa dứt điểm `C-04 / C-05 / AGY-01 / AGY-02`

| Cổng | Giải pháp khóa cứng (Zero-Misplug & Zero-Collision) | Chứng minh An toàn Điện & Không gian 3D |
|---|---|---|
| **`J9A` (`HEAD_LOGIC_3V3`)** | **`JST-SH 1.0mm 7P Thẳng Đứng`** (`thegioiic`, tồn **588**; dây 7P `dientutuyetnga`) | **Sửa `C-05` & `AGY-02`:** Chứa **100% tín hiệu `3.3 V`** (`+3V3, GND, SCLK, MOSI, DC, SDA, SCL`). Là **giắc 7P DUY NHẤT** trên toàn board → vật lý bất khả thi để cắm nhầm `+5V_ACT` vào SPI/I2C! Chiều cao mated + dây `~8.5 mm < 10.4 mm` dưới pin. |
| **`J9B` (`HEAD_SRV_5V`)** | **`JST-SH 1.0mm 3P Thẳng Đứng`** (`thegioiic` IC8435, tồn **58**; cắt đôi 1 dây 3P `dientutuyetnga`) | Tách riêng nguồn xung `SG90 HEAD` (`1=PWM, 2=+5V_ACT, 3=GND`) khỏi đường SPI 40 MHz & I2C. Dòng kẹt `0.65 A < 1.0 A` định mức SH. |
| **`J8` (`SRV_LIFT`)** | **ĐỔI từ `PinHeader 1×3` sang `JST-SH 1.0mm 3P Thẳng Đứng`** (`1=PWM, 2=+5V_ACT, 3=GND`) | **Sửa triệt để `C-04`:** Cấm dùng `PinHeader 1×3` đứng (chỉ dư `0.70 mm` dưới `upper_tray`) VÀ **cấm dùng `Right-Angle PinHeader 1×3` hướng `+Y`** (giắc cái DuPont dài `14 mm` + uốn dây `5 mm` vươn tới `Y = 35.45 mm`, đâm thủng vách thân `body_shell` ở `Y = 29.5 mm`!). Với `JST-SH 3P` đứng (`~8.5 mm`), khe hở dưới `upper_tray` tăng lên **`8.70 mm`** (0 nhô ngang!). Trùng số chân `3P` duy nhất với `J9B` nhưng **cùng 100% pinout `SG90` (`S / +5V / GND`)** → đổi nhầm tay↔đầu gây **0 hư hỏng điện**! |
| **`J15` (`PWR_CTRL`)** | **`JST-SH 1.0mm 4P Nằm Ngang`** (`thegioiic` IC8424, tồn **1.647**; dây 4P `dientutuyetnga`) | Là **giắc `4P` DUY NHẤT** trên board (`1=SW_EN, 2=CHG_5V, 3=GND, 4=GND`) → không thể cắm nhầm vào `J9B/J8 (3P)`, `J10 (5P)`, `J13/14 (6P)`, `J9A (7P)`, `J11 (8P)`! Đặt trên `F.Cu` vùng thân phình (`X ≈ -20..-12, Y = -16.5`) hướng `-Y` (đầu giắc cái nhô tới `Y = -20.5 mm`, cách vách trong thân `Y = -27.5 mm` tới `7.0 mm`!). |
| **`J1` (`PWR_IN`)** | **`JST-PH 2.0mm 2P Thẳng`** (`thegioiic`, tồn **2.010**) đặt trên **`F.Cu`** vùng dưới `upper_tray` (`X ∈ [-5.0, +2.0], Y = -16.5`) | **Sửa `AGY-01` & `M-07`:** Hoàn toàn rời khỏi `esp_rear_ledge` (`X < -37.3`)! Vùng dưới `upper_tray` cao **`17.20 mm`** → `PH 2P` đứng + giắc cái + uốn dây `12.0 mm` vẫn dư **`5.20 mm`**! Bề sâu `4.5 mm` lọt dải `4.7 mm` (`Y ∈ [-18.9, -14.2]`). Nằm trên `F.Cu` tách biệt hẳn với `J6/J7` (motor trên `B.Cu`), có thêm `Q5` chống ngược cực 100%. Bắt buộc thay/cắt ngắn dây pigtail `J1` sang `22AWG` (`≤ 6 cm`) để chịu dòng đỉnh `2.5–3.0 A`. |
| **`J7` (`M_R`)** | **`JST-PH 2.0mm 2P Thẳng`** (dịch tọa độ ra xa `corner_notch`) hoặc **`PH 2P Cong`** (tồn **5.822**) trên `B.Cu` | **Sửa `C-04`:** Dịch tâm `J7` từ `(20.1, 15.6)` sang `(20.5, 16.5)` để bao hình giắc cái `PHR-2` (`y_min ≥ 14.3 mm`) cách `module_tray.corner_notch` (`y_min = 13.5 mm`) ít nhất **`0.80 mm`** (0 giao cắt, đồng thời khuyến nghị CAD nới notch xuống `12.5 mm`). |

**Xác minh Ma trận Pokayoke Toàn Board:** `3P = SG90 (J8, J9B đồng chuẩn vô hại)` · `4P = PWR_CTRL (J15)` · `5P = SPK (J10)` · `6P = CLIFF (J13, J14 đồng chuẩn vô hại)` · `7P = HEAD_LOGIC_3V3 (J9A)` · `8P = ADS1115 (J11)` · `PH 2P F.Cu = PWR_IN (J1 + Q5)` · `PH 2P B.Cu = Motors (J6, J7 đồng chuẩn vô hại)`. **XÁC SUẤT CHÁY CHIP DO CẮM NHẦM GIẮC = 0%.**

---

## 3. Bảng BOM Điện tử An toàn Tuyệt đối (Khóa 100% vào 4 Shop VN)

| Designator | Tên đúng ở 4 shop VN | Shop & Tồn kho xác thực | Giá trị & Thông số điện | KiCad Footprint | On-Board? | Lý do an toàn bắt buộc |
|---|---|---|---|---|---|---|
| `U1` | ESP32-S3 WROOM N16R8 CAM Mạch Phát Triển Wifi Bluetooth + Hàng Rào Đực Đơn 2.54mm 40 Chân (×2) | `thegioiic.com` (ESP32: sẵn có, tồn 32; Header 1×40: tồn **8.012**) | 5V vào → LDO 3.3V, 16MB Flash + 8MB Octal PSRAM | `ESP32-S3-CAM_Carrier_2x20_P2.54_Row25.4` (**40/40 pad `Ø1.60/1.00`, ring `0.30 mm`**) | **Có** (hàn xuyên carrier) | Khóa annular ring `≥ 0.30 mm` cho cả 21 chân NC chống bong pad (`M-08`); thân nhựa header `2.5 mm` khớp khe CAD. |
| `Q2, Q5` | AO3401A MOSFET Kênh P 30V 4A SOT-23 (IC11258) | `thegioiic.com` (tồn **1.221**, 2.772đ; mua SL=4 dự phòng) | P-CH `-30V / -4A`, $R_{DS(on)} \le 50\text{ m}\Omega$ @`-4.5V`, $\le 85\text{ m}\Omega$ @`-2.5V` | `Package_TO_SOT_SMD:SOT-23` (`1=G, 2=S, 3=D`) | **Có (`B.Cu`)** | `Q2`: đóng cắt nguồn chính thay công tắc (`M-01`) + charge-inhibit (`M-07`); `Q5`: chống ngược cực 100% bảo vệ 4 tụ tantalum & IC. |
| `Q1, Q3, Q4` | MMBT2222A 1P Transistor NPN 40V 0.6A 3 Chân SOT-23 | `thegioiic.com` (tồn **5.320**, 456đ; mua SL=6 dự phòng) | NPN `40V / 0.6A`, $h_{FE} \ge 100$ | `Package_TO_SOT_SMD:SOT-23` (`1=B, 2=E, 3=C`) | **Có (`B.Cu`)** | `Q1`: đóng cắt low-side 4 LED IR (`80 mA`, cách ly 5V khỏi `GPIO45`); `Q3/Q4`: logic điều khiển `Q2` & khóa tải khi sạc `TP4056` (`M-07`). |
| `D1` | SS14 SMA Diode Schottky 1A 1N5819 | `thegioiic.com` (tồn **16.676**, 342đ; mua SL=3) | Schottky `40V / 1.0A`, $V_F \approx 0.35\text{ V}$ @`0.5A` | `Diode_SMD:D_SMA` (`K` = `+5V_BOARD`) | **Có (`B.Cu`)** | Chặn `5V` USB-C nạp code dội ngược vào ngõ ra `MT3608 #2` khi pin đang tắt. |
| `D2` | LED Đỏ 0805 Dán SMD Trong Suốt | `thegioiic.com` (tồn **43.207**, 262đ; mua SL=3) | Đỏ, $V_F \approx 2.0\text{ V}$, $I_F \approx 1.3\text{ mA}$ | `LED_SMD:LED_0805_2012Metric` | **Có (`F.Cu`)** | Báo có nguồn `+3V3_LOGIC` ngoài vùng che ESP32. |
| `C1` | Tụ Hóa 470uF 16V 8x12.5mm Xuyên Lỗ | `thegioiic.com` (tồn **3.177**, 912đ; mua SL=3) | `470 µF / 16 V` (derating `74%` @4.2V) | `Capacitor_THT:CP_Radial_D8.0mm_P3.50mm` | **Có (`B.Cu` Zone F)** | Bulk rail `+VBAT` / `DRV8833 VM`, lọt hốc sâu `12.5 mm` tại `(27.25, 14.40)`. |
| `C2, C3` | Tụ Tantalum 470uF 16V SMD7343 | `icdayroi.com` (**Còn hàng**, 10.000đ; mua SL=4 dự phòng) | `470 µF / 16 V` (derating **`67.5–68.8%`** @5.0–5.2V), cao `3.1 mm` | `Capacitor_Tantalum_SMD:CP_EIA-7343-31_Kemet-D` | **Có (`B.Cu`, vùng `4.4 mm`)** | **Sửa `C-03` & Derating `≥ 50%`:** Chuyển tụ bulk `+5V_ACT` (`C2`) và `+5V_LOGIC` (`C3`) lên carrier `B.Cu` (dư `1.3 mm` trên `module_tray`, cấm đặt vào `esp_rear_ledge`!). |
| `C7, C14` | Tụ Tantalum 100uF 10V 1411 (`TAJB107M010RNJ`) | `thegioiic.com` (tồn **1.511**, 7.300đ; mua SL=4 dự phòng) | `100 µF / 10 V` (derating `67%` @3.3V, `51.5%` @4.85V), cao `2.1 mm` | `Capacitor_Tantalum_SMD:CP_EIA-3528-21_Kemet-B` | **Có (`B.Cu`, vùng `4.4 mm`)** | `C7`: nâng từ `6.3V` lên `10V` cho `+3V3_LOGIC`; `C14`: bulk mới cho `+5V_BOARD` sau `D1` (**sửa `M-02`**). |
| `C8..C17` | Tụ Gốm 0805 100nF (0.1uF) 50V | `thegioiic.com` (tồn **249.217**, 217đ; mua SL=20) | `100 nF / 50 V` X7R/X5R | `Capacitor_SMD:C_0805_2012Metric` | **Có (`B.Cu`, 10 con: 9 trên carrier + `C_LCD` ngoài)** | `C8..C13`: decoupling `+VBAT, VBAT_SENSE, +3V3, +5V_BOARD, I2C/Cliff`; **`C15` (`+5V_ACT`), `C16` (`+5V_LOGIC`) sửa `M-02`**; **`C17`: Miller soft-start `Q2`**. |
| `R1, R12` | Điện Trở 1 KOhm 0805 1% | `thegioiic.com` (tồn **27.390**, 95đ; mua SL=10) | `1.0 kΩ ±1%`, `0.125 W` | `Resistor_SMD:R_0805_2012Metric` | **Có (`F.Cu/B.Cu`)** | `R1`: hạn dòng `D2` (`1.3 mA`); `R12`: dòng base `Q1` (`2.53 mA`). |
| `R4..R11, R13, R14, R19..R22, R24, R25, R27, R28, R29, R_LCD` | Điện Trở 10 KOhm 0805 1% | `thegioiic.com` (tồn **76.744**, 95đ; mua SL=30) | `10.0 kΩ ±1%`, `0.125 W` | `Resistor_SMD:R_0805_2012Metric` | **Có (`B.Cu`, 19 con on-board + 1 `R_LCD` off-board)** | `R4/R5` pull-up I2C; `R6..R9` pull-down DRV8833 IN1..4; `R10/R11` pull-down servo; `R13` pull-down `Q1.B` (giữ strap `GPIO45=0`); `R14` pull-up `nSLEEP`; `R19..R22` tải cliff; `R24/R25/R27/R28/R29` mạch MOSFET `Q2/Q3/Q4/Q5`. |
| `R2, R3, R23, R26` | Điện Trở 100 KOhm 0805 1% | `thegioiic.com` (tồn **14.476**, 95đ; mua SL=10) | `100 kΩ ±1%`, `0.125 W` | `Resistor_SMD:R_0805_2012Metric` | **Có (`B.Cu`, 4 con)** | `R2/R3`: chia đôi `+VBAT` → `GPIO1` (`≤ 2.10 V`); `R23`: pull-up `PMOS_G` (default OFF); `R26`: pull-down `Q3.B` (default OFF). |
| `R15..R18` | Điện Trở 180 Ohm 0805 1% | `thegioiic.com` (tồn **3.606**, 95đ; mua SL=10) | `180 Ω ±1%`, `0.125 W` (`72 mW` thực tế) | `Resistor_SMD:R_0805_2012Metric` | **Có (`B.Cu`, 4 con)** | Hạn dòng độc lập `~20 mA` cho từng LED IR `TCRT5000` (tránh tranh dòng). |
| *(Dự phòng I2C)* | Điện Trở 4.7 KOhm 0805 1% | `thegioiic.com` (tồn >10.000, 95đ; mua SL=10) | `4.7 kΩ ±1%`, `0.125 W` | `Resistor_SMD:R_0805_2012Metric` | **DNP / Dự phòng** | Đổi thay `R4/R5` nếu đo thực tế `R(SDA–3V3) > 5 kΩ` khi cắm đủ module. |
| `J1, J6, J7` | Đầu PH2.0mm 2 Chân Thẳng Xuyên Lỗ (+ dự phòng PH 2P Cong) | `thegioiic.com` (Thẳng: tồn **2.010**, 182đ; Cong: tồn **5.822**, 228đ; mua SL=4+2) | `2.0 mm` pitch, `2 A` liên tục | `Connector_JST:JST_PH_B2B-PH-K_1x02_P2.00mm_Vertical` | **Có (`J1` trên `F.Cu`; `J6, J7` trên `B.Cu`)** | `J1`: nguồn pin phân cực trên `F.Cu` khe `17.2 mm`; `J6/J7`: 2 motor N20 trên `B.Cu` (dịch `J7` tránh `corner_notch`). |
| `J8, J9B` | Đầu SH1.0mm 3 Chân Dán SMD Thẳng Đứng (IC8435) + Dây Bus SH 3P 20cm | `thegioiic.com` (tồn **58**, 855đ; mua SL=4); dây `dientutuyetnga` | `1.0 mm` pitch, `1 A`/chân | `Connector_JST:JST_SH_BM03B-SRSS-TB_1x03-1MP_P1.00mm_Vertical` | **Có (`F.Cu`, 2 con)** | **Sửa `C-04` & `AGY-02`:** `J8` (`SRV_LIFT`, dư `8.7 mm` dưới `upper_tray`) & `J9B` (`HEAD_SRV_5V`), đồng pinout SG90 vô hại nếu tráo. |
| `J15` | Đầu SH1.0mm 4 Chân Dán SMD Nằm Ngang (IC8424) + Dây Bus SH 4P 20cm | `thegioiic.com` (tồn **1.647**, 855đ; mua SL=2); dây `dientutuyetnga` | `1.0 mm` pitch, `1 A`/chân | `Connector_JST:JST_SH_SM04B-SRSS-TB_1x04-1MP_P1.00mm_Horizontal` | **Có (`F.Cu`)** | Cổng `PWR_CTRL` (`SW_EN, CHG_5V, GND`) **duy nhất 4P** (Pokayoke 100%). |
| `J10` | Đầu SH1.0mm 5 Chân Dán SMD Thẳng Đứng + Dây Bus SH 5P 20cm | `thegioiic.com` (tồn **455**, 1.083đ; mua SL=2); dây `dientutuyetnga` | `1.0 mm` pitch, `1 A`/chân | `Connector_JST:JST_SH_BM05B-SRSS-TB_1x05-1MP_P1.00mm_Vertical` | **Có (`F.Cu`)** | Cổng `SPK` (`MAX98357A`) **duy nhất 5P** (Pokayoke 100%). |
| `J13, J14` | Đầu SH1.0mm 6 Chân Dán SMD Thẳng Đứng + Dây Bus SH 6P 20cm | `thegioiic.com` (tồn **189**, 1.254đ; mua SL=3); dây `dientutuyetnga` | `1.0 mm` pitch, `1 A`/chân | `Connector_JST:JST_SH_BM06B-SRSS-TB_1x06-1MP_P1.00mm_Vertical` | **Có (`F.Cu`, 2 con)** | `CLIFF_L` & `CLIFF_R` (đồng chuẩn pinout, vô hại nếu tráo). |
| `J9A` | Đầu SH1.0mm 7 Chân Dán SMD Thẳng Đứng + Dây Bus SH 7P 20cm | `thegioiic.com` (tồn **588**, 1.254đ; mua SL=2); dây `dientutuyetnga` | `1.0 mm` pitch, `1 A`/chân | `Connector_JST:JST_SH_BM07B-SRSS-TB_1x07-1MP_P1.00mm_Vertical` | **Có (`F.Cu`)** | **Sửa `C-05` & `AGY-02`:** `HEAD_LOGIC_3V3` (LCD + ToF) **duy nhất 7P**, 100% logic 3.3V sạch. |
| `J11` | Đầu SH1.0mm 8 Chân Dán SMD Thẳng Đứng + Dây Bus SH 8P 20cm | `thegioiic.com` (tồn **131**, 1.482đ; mua SL=2); dây `dientutuyetnga` | `1.0 mm` pitch, `1 A`/chân | `Connector_JST:JST_SH_BM08B-SRSS-TB_1x08-1MP_P1.00mm_Vertical` | **Có (`F.Cu`)** | Cổng `ADS1115` **duy nhất 8P** (Pokayoke 100%). |
| `J2, J3, J4, J5, J12` | Pad hàn dây đồng trên PCB (không cần mua đầu nối) | — | Pad `1.8 × 2.6 mm` cho dây `22AWG/26AWG` | Custom `WirePad_1x04` (`J2, J3, J12`), `WirePad_1x05` (`J4`), `WirePad_1x06` (`J5`) | **Có (`B.Cu`)** | Đấu nối ngắn `2× MT3608`, `DRV8833`, `BMI160` nằm ngay dưới carrier (ngoài vùng cấm `DRV8833` `|Y| ≥ 9.5 mm`). |
| `C4, C5, C6` | Tụ Hóa 100uF 16V 5x11mm Xuyên Lỗ | `thegioiic.com` (tồn **7.782**, 513đ; mua SL=5) | `100 µF / 16 V` (derating `69%` @5V) | Off-board (hàn tại chân module tải) | **Không** | Khử sụt áp cục bộ ngay tại 2× `SG90` và `MAX98357A` (nằm ở thân trên & đầu, không vướng khay dưới). |
| `C_M1, C_M2` | Tụ Gốm Tròn 100nF (0.1uF) 50V | `thegioiic.com` (tồn **22.285**, 144đ; mua SL=10) | `100 nF / 50 V` | Off-board (hàn trực tiếp 2 cực motor N20) | **Không** | Triệt xung EMI chổi than tại nguồn trước khi truyền ngược lên carrier. |
| `MOD_CHG` | Mạch sạc bảo vệ pin lithium TP4056 1A cổng TYPE-C | `icdayroi.com` (**Còn hàng**, 10.000đ) | `4.5–5.5 V` vào, sạc `1 A`, `DW01+FS8205` OCP `~3 A` | Off-board (`upper_tray`) | **Không** | Tách `IN+` (`CHG_5V`) đưa về `J15.2` để kích `Q4` khóa tải khi sạc (`M-07`). |
| `MOD_SW` | SS-12D06G5 Công Tắc Trượt 3 Chân Xuyên Lỗ 1P2T | `thegioiic.com` (tồn **935**, 3.420đ) | Chỉ gánh tín hiệu `0.36 mA` (`SW_EN`) | Off-board (hốc sau thân) | **Không** | Không còn gánh dòng công suất (`M-01` giải quyết triệt để). |
| `MOD_BST1, 2` | MT3608 Mạch Tăng Áp Mini 2A | `thegioiic.com` (tồn **111**, 11.400đ × 2) | Chỉnh `#1 = 5.00 V`, `#2 = 5.20 V`; **bắt buộc tháo biến trở `3296W` thay trở cố định 0805** | Off-board (dưới `module_tray`, khe `7.6 mm`) | **Không** | **Sửa `C-03`:** Biến trở `3296W` cao `10–11.5 mm` không lọt `7.6 mm` và có rủi ro trôi áp cháy mạch. |
| `BAT1` | Pin Lipo 1200mAh 603450 (hoặc dự phòng 523450 1000mAh) | `dientutuyetnga.com` (web cho đặt, 77.000đ) | `1S 3.7 V` (`3.0–4.2 V`), `50×34×6 mm` | Off-board (lưng thân) | **Không** | Nguồn chính, nối qua `B+/B-` của `TP4056`. |
| `MOD_DRV, IMU, ADS, AMP, LCD, TOF, CAM, MOT, SRV, CLIFF, SPK` | Giữ nguyên danh mục module đã xác thực sống ở `docs/02_bom.md` (`DRV8833`, `GY-BMI160`, `ADS1115`, `MAX98357`, `ST7789 1.54"`, `VL53L0X GY-530`, `OV2640 75mm`, `2× GA12-N20`, `2× SG90`, `4× TCRT5000`, `SPK-204`, dây `22AWG/26AWG`) | 4 shop VN (đã kiểm định sống 100% trong `docs/02_bom.md`) | Theo thông số `docs/02_bom.md` | Off-board (đấu qua `J2..J14`) | **Không** | Không phát sinh module ngoài 4 shop VN. |

---

## 4. Bảng Pinout Đầy đủ 40 Chân `U1` (`ESP32-S3-WROOM-1-N16R8 CAM`), Bảng I2C & Kiểm định 0 Bẫy 5V

### 4.1. Pinout 40 Chân `U1` (Hàng `+Y`: Pin `1–20`, Hàng `-Y`: Pin `21–40`; `#1` phía ăng-ten `X=+8.95`, `#20` phía USB-C `X=-39.31`)

| Pin | Hàng/Vị trí | Tên trên Board | Net trên Carrier | Hướng / Chức năng | Ràng buộc An toàn Bắt buộc |
|---:|---|---|---|---|---|
| 1 | `+Y #1` | `3V3` | `+3V3_LOGIC` | PWR OUT | Cấp từ LDO on-board; đặt `C7 (100µF 10V)` + `C10 (100nF)` sát chân 1. |
| 2 | `+Y #2` | `EN` | `NC` | Reset nội | Không nối xuống carrier (tránh nhiễu reset). |
| 3 | `+Y #3` | `GPIO4` | `I2C_SDA` | I/O (I2C/SCCB) | Chung bus 4 cảm biến; `R4 (10k)` lên `+3V3_LOGIC`. |
| 4 | `+Y #4` | `GPIO5` | `I2C_SCL` | OUT (I2C/SCCB) | Chung bus 4 cảm biến; `R5 (10k)` lên `+3V3_LOGIC`. |
| 5–11 | `+Y #5..11` | `GPIO6,7,15,16,17,18,8` | `NC` (7 chân) | CAM DVP nội | **CẤM nối mạng** (pad vẫn giữ `Ø1.60/1.00`, ring `0.30 mm`). |
| 12 | `+Y #12` | `GPIO3` | `SRV_LIFT_PWM` | OUT (LEDC) | Strap JTAG (vô hại); `R10 (10k)` pull-down chống giật servo. |
| 13 | `+Y #13` | `GPIO46` | `SRV_HEAD_PWM` | OUT (LEDC) | Strap ROM-log; `R11 (10k)` pull-down chống giật servo. |
| 14–18 | `+Y #14..18` | `GPIO9,10,11,12,13` | `NC` (5 chân) | CAM DVP nội | **CẤM nối mạng** (pad `Ø1.60/1.00`). |
| 19 | `+Y #19` | `GPIO14` | `MOT_L_IN1` | OUT (PWM) | `DRV8833 AIN1`; `R6 (10k)` pull-down (coast khi boot). |
| 20 | `+Y #20` | `5V` | `+5V_BOARD` | PWR IN | Sau `D1 (SS14)`; đặt `C14 (100µF 10V)` + `C11 (100nF)` sát chân 20. |
| 21 | `-Y #1` | `GPIO43` | `NC` | UART0 TX (CH340) | **CẤM nối mạng** — giữ sạch để nạp code & log. |
| 22 | `-Y #2` | `GPIO44` | `NC` | UART0 RX (CH340) | **CẤM nối mạng** — giữ sạch để nạp code & log. |
| 23 | `-Y #3` | `GPIO1` | `VBAT_SENSE` | IN (`ADC1_CH0`) | Chia áp `R2/R3 (100k/100k)` + `C9 (100nF)` → tối đa **`2.10 V ≤ 3.3 V`**. |
| 24 | `-Y #4` | `GPIO2` | `MOT_R_IN2` | OUT (PWM) | `DRV8833 BIN2`; `R9 (10k)` pull-down; route lùi `X < 9.5 mm` khỏi keepout RF (`m-03`). |
| 25 | `-Y #5` | `GPIO42` | `I2S_LRCLK` | OUT (I2S) | Tới `MAX98357A LRC` (`J10.4`). |
| 26 | `-Y #6` | `GPIO41` | `I2S_BCLK` | OUT (I2S) | Tới `MAX98357A BCLK` (`J10.3`). |
| 27 | `-Y #7` | `GPIO40` | `I2S_DOUT` | OUT (I2S) | Tới `MAX98357A DIN` (`J10.5`). |
| 28 | `-Y #8` | `GPIO39` | `LCD_SCLK` | OUT (SPI) | Có pull-up khe SD trên board → chỉ làm ngõ ra SPI; **CẤM cắm thẻ nhớ**. |
| 29 | `-Y #9` | `GPIO38` | `LCD_MOSI` | OUT (SPI) | Có pull-up khe SD trên board → chỉ làm ngõ ra SPI; **CẤM cắm thẻ nhớ**. |
| 30 | `-Y #10` | `GPIO37` | `NC` | **Octal PSRAM** | **CẤM TUYỆT ĐỐI** (chạm là crash PSRAM). |
| 31 | `-Y #11` | `GPIO36` | `NC` | **Octal PSRAM** | **CẤM TUYỆT ĐỐI**. |
| 32 | `-Y #12` | `GPIO35` | `NC` | **Octal PSRAM** | **CẤM TUYỆT ĐỐI**. |
| 33 | `-Y #13` | `GPIO0` | `LCD_DC` | OUT (GPIO) | Strap BOOT; nối vào ngõ vào CMOS trở kháng cao `ST7789 DC`, không kéo thấp. |
| 34 | `-Y #14` | `GPIO45` | `IR_EMIT_EN` | OUT (GPIO) | Strap `VDD_SPI` (**bắt buộc `LOW` khi boot**); `R12 (1k) + R13 (10k)` = `11 kΩ` xuống `GND`. |
| 35 | `-Y #15` | `GPIO48` | `NC` | WS2812 nội | **CẤM nối mạng**. |
| 36 | `-Y #16` | `GPIO47` | `MOT_R_IN1` | OUT (PWM) | `DRV8833 BIN1`; `R8 (10k)` pull-down; mức 3.3V ($> V_{IH} = 2.0\text{ V}$). |
| 37 | `-Y #17` | `GPIO21` | `MOT_L_IN2` | OUT (PWM) | `DRV8833 AIN2`; `R7 (10k)` pull-down. |
| 38 | `-Y #18` | `GPIO20` | `NC` | **USB D+ Native** | **CẤM nối mạng** — giữ nguyên cho USB-C #2. |
| 39 | `-Y #19` | `GPIO19` | `NC` | **USB D− Native** | **CẤM nối mạng** — giữ nguyên cho USB-C #2. |
| 40 | `-Y #20` | `GND` | `GND` | PWR GND | Nối mặt đồng GND 2 lớp + tối thiểu 2 via stitching sát chân 40. |

*Tổng kiểm:* `16` GPIO dùng + `3` chân nguồn (`3V3, 5V, GND`) + `21` chân `NC` = **40 chân khớp 100%**.

### 4.2. Bảng Địa chỉ I2C (`GPIO4 = SDA`, `GPIO5 = SCL`) — 0 Trùng lặp

| Thiết bị | Vị trí lắp | Địa chỉ 7-bit | Cấu hình phần cứng | Rail nguồn |
|---|---|---|---|---|
| `OV2640` (SCCB) | Đầu (cáp FPC 75 mm) | **`0x30`** | Cố định nội bộ | `3.3 V / 1.2 V` (board ESP32) |
| `VL53L0X` (`GY-530`) | Đầu (má phải visor) | **`0x29`** | Mặc định (`XSHUT` hở/kéo lên nội) | `+3V3_LOGIC` (qua `J9A`) |
| `BMI160` (`GY-BMI160`) | `module_tray` (dưới carrier) | **`0x69`** *(hoặc `0x68` nếu SDO=GND — không trùng)* | Mặc định breakout | `+3V3_LOGIC` (qua `J12`) |
| `ADS1115` | `upper_tray` | **`0x48`** | Bắt buộc nối `ADDR → GND` trên dây `J11` | `+3V3_LOGIC` (qua `J11`) |

### 4.3. Kiểm định 0 Bẫy 5V vào GPIO 3.3V
1. **`VBAT_SENSE` (`GPIO1`):** Chia áp `100k / 100k` từ `+VBAT` (max `4.20 V`) → tối đa **`2.10 V`** (`+5V` không bao giờ chạm tới nhánh này).
2. **`IR_EMIT_EN` (`GPIO45`):** Điều khiển `Q1` (`MMBT2222A`) kiểu cực phát chung low-side qua `R12 = 1 kΩ`; collector `Q1` nối cathodes LED IR (từ `+5V_BOARD`), junction B-C luôn phân cực ngược khi `Q1` tắt → `GPIO45` chỉ thấy tối đa `0.7 V` khi ON và `0 V` khi OFF.
3. **`CLIFF` (`TCRT5000` → `ADS1115` → I2C):** Nhánh phototransistor cấp từ `+3V3_LOGIC` qua `R19..R22 = 10 kΩ` xuống `GND` → điện áp vào `ADS1115 A0..A3` tối đa `3.30 V`; `ADS1115` nuôi bằng `+3V3_LOGIC` → SDA/SCL ở mức `3.3 V`.
4. **Ngoại vi nuôi `5V_ACT` (`SG90`, `MAX98357A`) & `VMOT` (`DRV8833`):** Toàn bộ các chân `GPIO3, 46` (SG90 PWM), `GPIO40–42` (I2S), `GPIO2, 14, 21, 47` (DRV8833 IN) đều là **đầu ra 1 chiều (MCU → tải)** vào các ngõ vào logic tương thích 3.3 V và không có điện trở kéo lên `5 V`. Khi ESP32 cắm USB-C còn `+VBAT/+5V_ACT = 0 V`, cả `DRV8833` lẫn `MAX98357A` đều chịu điện áp ngõ vào độc lập với `VDD/VM` theo datasheet.
5. **Pokayoke giắc cắm:** Như chứng minh ở §2.2, **không tồn tại cặp giắc nào có cùng số chân mà khác mức điện áp** → xóa sổ hoàn toàn bẫy `5V → GPIO39` của `pcb/v2/`.

---

## 5. Đặc tả Netlist Chi tiết Từng Chân Theo 4 Khối Mạch

### Khối 1: `power.kicad_sch` (Nguồn, Bảo vệ ngược cực, Công tắc MOSFET, Soft-Start, Charge-Inhibit, Tụ Bulk & Đo Pin)
- **`J1` (`PWR_IN`, `PH 2P` Vertical trên `F.Cu`):** `1 → +VBAT_IN`, `2 → GND`.
- **`J15` (`PWR_CTRL`, `SH 4P` Horizontal trên `F.Cu`):** `1 → SW_EN`, `2 → CHG_5V`, `3 → GND`, `4 → GND`.
- **Chống ngược cực (`Q5` `AO3401A`):** `Q5.3 (D) → +VBAT_IN`, `Q5.2 (S) → VBAT_MID`, `Q5.1 (G) → Q5_G`; `R29 (10k): Q5_G ↔ GND`.
- **Công tắc MOSFET & Soft-Start (`Q2` `AO3401A`):** `Q2.2 (S) → VBAT_MID`, `Q2.3 (D) → +VBAT`, `Q2.1 (G) → PMOS_G`; `R23 (100k): VBAT_MID ↔ PMOS_G`; `C17 (100nF): PMOS_G ↔ +VBAT`.
- **Logic điều khiển & Charge-Inhibit (`Q3, Q4` `MMBT2222A`):**
  - `R24 (10k): PMOS_G ↔ Q3_C`; `Q3.3 (C) → Q3_C`, `Q3.2 (E) → GND`, `Q3.1 (B) → Q3_B`.
  - `R25 (10k): SW_EN ↔ Q3_B`; `R26 (100k): Q3_B ↔ GND`.
  - `Q4.3 (C) → Q3_B`, `Q4.2 (E) → GND`, `Q4.1 (B) → Q4_B`.
  - `R27 (10k): CHG_5V ↔ Q4_B`; `R28 (10k): Q4_B ↔ GND`.
- **Kết nối 2× `MT3608` (WirePad `B.Cu`):**
  - **`J2` (`MT3608_ACT`, 4 pad):** `1 → +VBAT` (IN+), `2 → GND` (IN−), `3 → +5V_ACT` (OUT+), `4 → GND` (OUT−).
  - **`J3` (`MT3608_LOGIC`, 4 pad):** `1 → +VBAT` (IN+), `2 → GND` (IN−), `3 → +5V_LOGIC` (OUT+), `4 → GND` (OUT−).
- **Chống dội ngược USB & Báo nguồn:**
  - `D1` (`SS14`): `2 (A) → +5V_LOGIC`, `1 (K) → +5V_BOARD`.
  - `R1 (1k)`: `+3V3_LOGIC ↔ LED_PWR_A`; `D2` (`LED Đỏ`): `2 (A) → LED_PWR_A`, `1 (K) → GND`.
- **Tụ Bulk & Decoupling nguồn chính:**
  - `+VBAT`: `C1` (`470µF 16V` THT: `1=+VBAT, 2=GND`) + `C8` (`100nF`: `+VBAT ↔ GND`).
  - `+5V_ACT`: `C2` (`470µF 16V` SMD7343: `1=+5V_ACT, 2=GND`) + `C15` (`100nF`: `+5V_ACT ↔ GND`) + off-board `C4, C5, C6` (`3× 100µF 16V`).
  - `+5V_LOGIC`: `C3` (`470µF 16V` SMD7343: `1=+5V_LOGIC, 2=GND`) + `C16` (`100nF`: `+5V_LOGIC ↔ GND`).
  - `+5V_BOARD`: `C14` (`100µF 10V` Kemet-B: `1=+5V_BOARD, 2=GND`) + `C11` (`100nF`: `+5V_BOARD ↔ GND`).
  - `+3V3_LOGIC`: `C7` (`100µF 10V` Kemet-B: `1=+3V3_LOGIC, 2=GND`) + `C10` (`100nF`: `+3V3_LOGIC ↔ GND`).
- **Đo áp pin:** `R2 (100k): +VBAT ↔ VBAT_SENSE`; `R3 (100k): VBAT_SENSE ↔ GND`; `C9 (100nF): VBAT_SENSE ↔ GND`.

### Khối 2: `mcu.kicad_sch` (ESP32-S3-N16R8 CAM `U1` & Pull-up I2C)
- **`U1` (40 chân):** Nối đúng 19 chân theo Bảng §4.1 (`Pin 1=+3V3_LOGIC`, `Pin 20=+5V_BOARD`, `Pin 40=GND`, 16 chân GPIO), gắn cờ `No-Connect` (`X`) đầy đủ cho đúng 21 chân `NC`.
- **Pull-up I2C chung bus:** `R4 (10k): +3V3_LOGIC ↔ I2C_SDA`; `R5 (10k): +3V3_LOGIC ↔ I2C_SCL`.
- **Lỗ bắt vít cơ khí (`H1, H2, H3`):** `MountingHole_2.2mm_M2_Pad` (không nối GND để tránh chạm ốc kim loại, hoặc chỉ lỗ khoan không mạ NPTH `Ø2.20 mm` với vòng keepout `R = 2.80 mm` cả 2 mặt).

### Khối 3: `motion.kicad_sch` (DRV8833, 2× Motor N20, 2× Servo SG90, Ampli I2S MAX98357A)
- **Pull-down khởi động an toàn & Pull-up `nSLEEP`:**
  - `R6 (10k): MOT_L_IN1 ↔ GND`; `R7 (10k): MOT_L_IN2 ↔ GND`.
  - `R8 (10k): MOT_R_IN1 ↔ GND`; `R9 (10k): MOT_R_IN2 ↔ GND`.
  - `R14 (10k): +3V3_LOGIC ↔ DRV_nSLEEP`.
  - `R10 (10k): SRV_LIFT_PWM ↔ GND`; `R11 (10k): SRV_HEAD_PWM ↔ GND`.
- **Giao tiếp `DRV8833` (2 hàng WirePad `B.Cu`, đặt ở `|Y| ≥ 9.5 mm` ngoài trần `DRV8833`):**
  - **`J4` (`DRV_PWR_OUT`, 5 pad):** `1 → +VBAT` (`VM`), `2 → GND`, `3 → MOT_L_A` (`AOUT1`), `4 → MOT_L_B` (`AOUT2`), `5 → DRV_nSLEEP` (`EEP/nSLEEP`). *(Hoặc gom `AOUT1/2, BOUT1/2` theo đúng mặt cạnh thật của module `DRV8833` trong Chặng 2 để dây bay thẳng không chéo!)*
  - **`J5` (`DRV_CTRL_OUT`, 6 pad):** `1 → MOT_L_IN1` (`AIN1`), `2 → MOT_L_IN2` (`AIN2`), `3 → MOT_R_IN1` (`BIN1`), `4 → MOT_R_IN2` (`BIN2`), `5 → MOT_R_A` (`BOUT1`), `6 → MOT_R_B` (`BOUT2`).
- **Đầu nối 2 motor N20 (`PH 2P` Vertical trên `B.Cu`):**
  - **`J6` (`M_L`, Zone B):** `1 → MOT_L_A`, `2 → MOT_L_B` (+ off-board `C_M1 100nF` hàn ngang cực motor).
  - **`J7` (`M_R`, Zone F dịch `(20.5, 16.5)`):** `1 → MOT_R_A`, `2 → MOT_R_B` (+ off-board `C_M2 100nF` hàn ngang cực motor).
- **Đầu nối 2 Servo SG90 (`SH 3P` Vertical trên `F.Cu`, đồng pinout):**
  - **`J8` (`SRV_LIFT`):** `1 → SRV_LIFT_PWM`, `2 → +5V_ACT`, `3 → GND` (+ off-board `C4 100µF 16V`).
  - **`J9B` (`HEAD_SRV_5V`):** `1 → SRV_HEAD_PWM`, `2 → +5V_ACT`, `3 → GND` (+ off-board `C5 100µF 16V`).
- **Đầu nối Ampli `MAX98357A` (`J10`, `SH 5P` Vertical trên `F.Cu`):**
  - `1 → +5V_ACT`, `2 → GND`, `3 → I2S_BCLK`, `4 → I2S_LRCLK`, `5 → I2S_DOUT` (+ off-board `C6 100µF 16V`; `GAIN` & `SD` để mặc định trên module Adafruit #3006).

### Khối 4: `sensors.kicad_sch` (HEAD_LOGIC LCD+ToF, BMI160, ADS1115, 4× TCRT5000 & Mạch lái LED IR)
- **`J9A` (`HEAD_LOGIC_3V3`, `SH 7P` Vertical trên `F.Cu`):**
  - `1 → +3V3_LOGIC`, `2 → GND`, `3 → LCD_SCLK`, `4 → LCD_MOSI`, `5 → LCD_DC`, `6 → I2C_SDA`, `7 → I2C_SCL`.
  - Off-board tại đầu (vẽ symbol tường minh): `R_LCD (10k): +3V3_LOGIC ↔ LCD_RST`; `C_LCD (100nF): LCD_RST ↔ GND`; `LCD_CS → GND`; `LCD_BLK → NC`.
- **`J12` (`BMI160`, 4 WirePad trên `B.Cu` ở `|Y| ≥ 9.5 mm`):** `1 → +3V3_LOGIC`, `2 → GND`, `3 → I2C_SDA`, `4 → I2C_SCL`.
- **`J11` (`ADS1115`, `SH 8P` Vertical trên `F.Cu`):**
  - `1 → +3V3_LOGIC`, `2 → GND` (nối chung `ADDR` về `GND` tại module → `0x48`), `3 → I2C_SDA`, `4 → I2C_SCL`, `5 → CLIFF_FL` (`A0`), `6 → CLIFF_RL` (`A1`), `7 → CLIFF_FR` (`A2`), `8 → CLIFF_RR` (`A3`).
- **Mạch lái 4 LED IR & 4 kênh phototransistor `TCRT5000`:**
  - `R12 (1k): IR_EMIT_EN ↔ Q1_B`; `R13 (10k): Q1_B ↔ GND`; `Q1` (`MMBT2222A`): `1(B)=Q1_B, 2(E)=GND, 3(C)=IR_SW`.
  - `R15..R18 (4× 180Ω)`: `+5V_BOARD` → `IR_A_FL, IR_A_RL, IR_A_FR, IR_A_RR`.
  - `R19..R22 (4× 10k)`: `CLIFF_FL, CLIFF_RL, CLIFF_FR, CLIFF_RR` → `GND`.
  - **`J13` (`CLIFF_L`, `SH 6P` Vertical trên `F.Cu`):** `1 → +3V3_LOGIC`, `2 → CLIFF_FL`, `3 → CLIFF_RL`, `4 → IR_A_FL`, `5 → IR_A_RL`, `6 → IR_SW`.
  - **`J14` (`CLIFF_R`, `SH 6P` Vertical trên `F.Cu`):** `1 → +3V3_LOGIC`, `2 → CLIFF_FR`, `3 → CLIFF_RR`, `4 → IR_A_FR`, `5 → IR_A_RR`, `6 → IR_SW`.
- **Decoupling cục bộ cảm biến:** `C12 (100nF): +3V3_LOGIC ↔ GND` (sát `J11/J12`), `C13 (100nF): +3V3_LOGIC ↔ GND` (sát `J9A/J13/J14`).

---

## 6. Cổng Kiểm định Phần cứng Bắt buộc (Hardware Sign-Off Gates Trước Khi Đặt Mạch)

**CHẶN ĐẶT PCB (NO-GO) NẾU CHƯA HOÀN TẤT ĐỦ 4 CỔNG SAU:**

1. **Cổng 1 — Kiểm tra Thước kẹp Board `ESP32-S3-N16R8 CAM` thực tế (`C-05`):**
   - Đo chính xác chiều dài tổng (`58.2 mm` bản ngắn vs `65.5 mm` bản dài — chênh lệch `+9.6 mm` ở đuôi USB-C!).
   - Đo khoảng cách tâm `Pin 20` (`5V/GND`) tới mép ngoài cổng USB-C (`1.16 mm` vs `10.80 mm`): nếu là bản dài `65.5 mm`, cắm vào `U1` hiện tại sẽ đâm xuyên vách sau `body_shell` tới **`6.1 mm`**!
   - Xác nhận bước hàng chân `25.40 mm ± 0.10 mm`, khoảng cách `Pin 1` tới mép PCB đen và mũi ăng-ten, tâm 2 cổng USB-C (`Y = ±7.0 mm`), và đối chiếu in lụa đủ 40 chân trên board thật với Bảng §4.1.
2. **Cổng 2 — Kiểm định Chiều cao & Khóa Điện áp `2× MT3608` (`C-03`):**
   - Đo chiều cao thực tế `MT3608` mua về: nếu `> 6.8 mm` (chắc chắn nếu có biến trở xanh `3296W` `10–11.5 mm`), **BẮT BUỘC** hiệu chỉnh `MT3608 #1 = 5.00 V ± 0.05 V` và `MT3608 #2 = 5.20 V ± 0.05 V` ở tải giả `200 mA`, đo trị số nhánh hồi tiếp `FB`, sau đó **tháo bỏ hoàn toàn `3296W`** và hàn điện trở cố định `0805 1%` ($V_{\text{OUT}} = 0.6(1 + R_1/R_2)$) để lọt khoang `7.60 mm` và loại trừ vĩnh viễn nguy cơ trôi biến trở phóng `12–24 V` đốt hệ thống!
3. **Cổng 3 — Kiểm định Nguồn Không Tải (Smoke-Free Power Bring-up) Trước Khi Hàn `U1`:**
   - Soi kính lúp xác nhận đúng chiều vạch **`+`** của 4 tụ tantalum (`C2, C3, C7, C14`), chiều `D1`, `Q2/Q5` và cực tính `J1`.
   - Cấp nguồn giới hạn dòng `3.7 V / 0.5 A` vào `J1` (chưa cắm ESP32/module), đo xác thực **đủ 4 trạng thái** của Bảng §2.1B (`SW=ON/OFF × CHG=0V/5V`), xác nhận trạng thái 4 (`SW=ON + CHG=5V`) khóa cứng `+VBAT = 0.00 V`, và thử cấp ngược `-3.7 V` (giới hạn `100 mA`) xác nhận `Q5` chặn `0 mA`.
4. **Cổng 4 — Đo Trở Kháng I2C & Boot-Safe Trước Khi Cắm Motor:**
   - Khi cắm đủ `ESP32-S3 + VL53L0X + BMI160 + ADS1115` (tắt nguồn), đo `R(I2C_SDA – +3V3)` và `R(I2C_SCL – +3V3)`: phải nằm trong **`1.5 kΩ – 4.7 kΩ`** (ngoài khoảng thì thay `R4/R5` sang `4.7 kΩ` hoặc tháo bỏ).
   - Xác nhận điện áp `MOT_L_IN1/2`, `MOT_R_IN1/2`, `SRV_LIFT_PWM`, `SRV_HEAD_PWM`, `GPIO45` đều **`= 0.00 V`** khi bật nguồn chưa chạy firmware trước khi cắm giắc `J6/J7/J8/J9B`.
