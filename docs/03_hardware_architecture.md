# 03 — Kiến trúc phần cứng — Vector v18 Pro Max

> Phạm vi: điện + bố trí cơ khí mức khối. **Không có firmware** (cấm theo workflow). Mọi linh kiện tham chiếu `docs/02_bom.md`; mọi kích thước/toạ độ nằm trong `cad/dimensions.json`.

## 1. Sơ đồ khối hệ thống

```
                         ┌────────────────────── ĐẦU (head_housing, gật -25°…+35°) ───────────────────────┐
                         │  LCD 1.54" ST7789 240x240 (SPI)     OV2640 66° (DVP, cáp FPC 75mm)            │
                         │  VL53L0X ToF (I2C) – má trái         SG90 "HEAD" (trong đầu, sừng bắt vào cổ)   │
                         └───────────────▲───────────────────────────▲───────────────────────────────────┘
                     10 dây silicon 26AWG│ + FPC 24 pin qua khe cổ   │
┌────────────────────────────────────────┴───────────────────────────┴───────────────────────────────────┐
│ THÂN (body_shell)                                                                                      │
│   ESP32-S3-WROOM-1 N16R8 (board CAM, nằm phẳng dưới mũi)  ── UART0/CH340 (USB-C sau, qua ống dẫn)    │
│   SG90 "LIFT" (balo sau)   MAX98357A ─► loa SPK-204 Ø20 (lưới trên balo)                               │
│   Khay trên: TP4056 Type-C (cổng sạc sau) · MAX98357 · 2× MT3608 dựng cạnh vách · SS-12D06G5 (lưng)  │
├────────────────────────────────────────────────────────────────────────────────────────────────────────┤
│ ĐẾ (chassis_base)                                                                                      │
│   LiPo 603450 1200mAh (hốc giữa, nắp đáy)   2× N20 (so le trước-phải / sau-trái)   4× TCRT5000 (4 góc) │
│   Carrier PCB 2 lớp (GĐ4, z 19.7): đế cắm ESP32 2×20 + JST + lọc nguồn · khay dưới: DRV8833 · BMI160│
└────────────────────────────────────────────────────────────────────────────────────────────────────────┘
```

## 2. Cây nguồn (tách động cơ khỏi logic 3.3 V)

```
 USB-C (sạc) ──► TP4056 1A ──B+/B-──► LiPo 1S 603450 1200mAh (3.0–4.2 V)
                    │  (DW01 + FS8205: chống xả sâu / quá dòng / ngắn mạch)
                 OUT+/OUT-
                    │
              SS-12D06G5 (ON/OFF)
                    │
                VBAT_SW 3.0–4.2 V ── 100k ─┬─ 100k ── GND   (+100nF, trên carrier)
                    │                     └──► GPIO1 (VBAT_SENSE, ADC1_CH0)
      ┌─────────────┼──────────────────────────────┬────────────────────────────────────┐
      │             │                              │                                    │
  470µF/16V    MT3608 #1  (chỉnh 5.0 V)        MT3608 #2 (chỉnh 5.2 V)                  │
  (C1, carrier)  (hàn ngoài board: C2…C6 = tụ hoá tại chân tải, xem docs/06)           │
      │             │                              │                                    │
  DRV8833 VM    5V_ACT ── 470µF                 5V_LOGIC ── 470µF                       │
  (VMOT=VBAT)       ├── 100µF ─ SG90 LIFT          │                                    │
      │             ├── 100µF ─ SG90 HEAD        SS14 = 1N5819 SMA (chặn USB dội ngược)  │
  N20 L / N20 R     └── 100µF ─ MAX98357 Vin       │                                    │
  (mỗi motor 100nF                               5V_BOARD ─► chân 5V board ESP32-S3     │
   hàn tại cực)                                    │          └─► LDO on-board ─► 3V3   │
                                                   │               ├─ ESP32-S3 + PSRAM  │
                                                   │               ├─ 100µF tantal C7 (carrier)│
                                                   │               ├─ OV2640 (qua FPC)  │
                                                   │               ├─ LCD ST7789        │
                                                   │               ├─ VL53L0X, BMI160   │
                                                   │               ├─ ADS1115          │
                                                   │               └─ 4× tải 10k cliff  │
                                                   └─ 4× (180Ω + LED IR TCRT5000) ─► MMBT2222A (SOT-23) ─► GND
                                                                       (base 1k ◄─ GPIO45, 10k base→GND)
 Nối đất: dây vào chỉ một đường J1 (PWR_IN) từ OUT- TP4056; trên carrier là mặt đồng GND 2 lớp + via khâu (GĐ4).
```

Lý do từng quyết định:
1. **Motor chạy thẳng VBAT** qua DRV8833 (VM 2.7–10.8 V): dòng khởi động/kẹt của N20 không đi qua boost nào → không kéo sụt 5V_LOGIC. Đây là bài học brown-out của repo Marvin (GĐ1).
2. **Hai MT3608 độc lập**: servo + ampli (nhiễu, dòng xung lớn) ở `5V_ACT`; ESP32/camera/LCD ở `5V_LOGIC`. 3.3 V chỉ sinh ra bởi LDO trên board từ `5V_LOGIC` → sạch.
3. **MT3608 #2 chỉnh 5.2 V** để bù sụt áp diode Schottky SS14/1N5819 (~0.35 V) → 5V_BOARD ≈ 4.85 V, vẫn đủ headroom cho LDO 3.3 V.
4. **SS14 (1N5819 bản SMA, D1 trên carrier)**: khi cắm USB vào cổng CH340 để nạp code, 5 V của USB không chạy ngược vào đầu ra MT3608 (đang tắt).
5. **LED IR lấy từ 5V_BOARD**, không lấy từ 3V3 → xung 80 mA của 4 LED không làm gợn 3V3 (ADC/camera).

## 3. Ngân sách dòng (ước tính từ datasheet/thông số shop)

| Tải | Rail | Điển hình | Đỉnh thực tế | Xấu nhất |
|---|---|---|---|---|
| ESP32-S3 + PSRAM (WiFi tắt; đỉnh = TX WiFi) | 3V3 | 100 mA | 370 mA | 370 mA |
| OV2640 (đang chụp) | 3V3 | 60 mA | 60 mA | 60 mA |
| LCD 1.54" IPS (đèn nền) | 3V3 | 30 mA | 30 mA | 30 mA |
| VL53L0X (đo liên tục, shop: 20 mA) | 3V3 | 20 mA | 20 mA | 20 mA |
| BMI160 + ADS1115 + tải cliff | 3V3 | 3 mA | 3 mA | 3 mA |
| **Tổng 3V3 → qua LDO, tính ở 5V_BOARD** | | **0.21 A** | **0.48 A** | 0.48 A |
| 4 LED IR (180 Ω, 20 mA/con, bật ~50%) | 5V_BOARD | 40 mA | 80 mA | 80 mA |
| **5V_LOGIC tổng** | | 0.25 A | 0.56 A | 0.56 A |
| → dòng pin (5.2 V, hiệu suất 85%, pin 3.7 V) | VBAT | **0.41 A** | **0.93 A** | 1.04 A @3.3 V |
| 2× SG90 (giữ / chạy / kẹt 0.65 A mỗi con) | 5V_ACT | 0.02 A | 0.50 A | 1.30 A |
| MAX98357 + loa 8 Ω (beep / 1 W / 1 W) | 5V_ACT | 0.07 A | 0.22 A | 0.35 A |
| → dòng pin (5.0 V, 85%) | VBAT | 0.14 A | **1.15 A** | 2.62 A |
| 2× N20 6V-100rpm chạy ở 3.7 V (chạy / khởi động / kẹt) | VMOT | 0.25 A | 0.40 A | 0.75 A |
| **TỔNG DÒNG PIN** | | **≈ 0.8 A** (đang chạy) | **≈ 2.5 A** | **≈ 4.4 A** |

- **Xấu nhất 4.4 A vượt ngưỡng OCP của DW01 (~3 A)** → mạch bảo vệ sẽ ngắt. Đây là tình huống "2 servo kẹt + 2 motor kẹt + loa max + WiFi TX" cùng lúc. Quy tắc thiết kế (để GĐ firmware sau này tuân thủ, không viết code ở đây): không cho servo chạm cữ cơ khí (giới hạn góc trong phần mềm nằm *bên trong* hành trình đã kiểm tra ở `cad/`), soft-start PWM motor, không phát âm lượng tối đa khi 2 servo cùng chạy.
- **Thời lượng pin** (60% đứng biểu cảm 0.45 A, 30% chạy 1.1 A, 10% đỉnh 1.8 A ⇒ trung bình ≈ 0.78 A): 1200 mAh × 85% / 0.78 A ≈ **78 phút**. Sạc 1 A ⇒ ≈ 1.5–1.8 h.
- **Dây**: đường VBAT/VMOT dùng 22AWG silicon (chịu > 5 A đoạn ngắn), tín hiệu 26AWG.

## 4. Phân bổ GPIO ESP32-S3 (board N16R8 CAM) — bản audit GĐ4

Chân bị chiếm sẵn bởi board: Flash 26–32 và PSRAM octal 33–37 (**cấm dùng**: N16R8 là Octal PSRAM nên GPIO35/36/37 thuộc bus PSRAM); camera DVP 14 chân; UART0 43/44 nối CH340 (giữ để nạp code); GPIO48 nối WS2812 trên board. Còn **14 chân** cho carrier, dùng đủ **14**.

> **Sửa so với bản GĐ3 (lý do, ghi theo yêu cầu GĐ4 "nếu docs/03 gán nhầm chân cấm thì sửa tài liệu và ghi rõ lý do trước khi vẽ schematic"):**
> 1. Bản cũ gán **GPIO19/20 cho motor phải**. GPIO19/20 là USB D−/D+ native, và CAD v2 đưa cổng USB-C native ra hốc sau để cắm được → hai chân này phải để trống cho USB. Motor phải chuyển sang GPIO47/GPIO2.
> 2. Bỏ `DRV_nSLEEP` khỏi GPIO: nSLEEP của DRV8833 nối cứng lên 3V3 qua 10k trên carrier; thay vào đó **4 chân IN có 10k kéo xuống** trên carrier (cộng với kéo xuống nội ~100k của DRV8833) → lúc reset/boot mọi IN = 0 → motor ở chế độ coast, không giật. Tiết kiệm 1 chân để bù cho 19/20.
> 3. Motor trái rời khỏi GPIO38/39: hai chân này nối khe thẻ SD trên board (có điện trở kéo lên) → nếu làm IN của motor thì lúc boot IN = 1 và motor quay. Chuyển 38/39 sang LCD (đầu vào SPI của LCD không gây hại khi bị kéo lên).
> 4. `IR_EMIT_EN` chuyển từ GPIO2 sang **GPIO45** (strap VDD_SPI, phải = 0 lúc boot): mạch base 1k nối tiếp + 10k base→GND tạo đường 11k xuống GND, giữ GPIO45 ở mức thấp đúng yêu cầu strap, đồng thời LED IR tắt khi boot.
> 5. `SERVO_LIFT` chuyển sang GPIO3 (strap JTAG chỉ có hiệu lực khi đã đốt eFuse `STRAP_JTAG_SEL` → mặc định vô hại), 10k kéo xuống để servo không giật lúc boot. `SERVO_HEAD` giữ GPIO46 (strap ROM-log/boot, mặc định kéo xuống) + 10k kéo xuống.

| GPIO | Chân board (hàng, số) | Tín hiệu | Kiểu | Ràng buộc / lý do |
|---|---|---|---|---|
| 0 | −Y #13 | LCD_DC | OUT | Strap BOOT (board có pull-up + nút BOOT). Chân DC của LCD là đầu vào trở kháng cao → không kéo GPIO0 xuống, boot bình thường. |
| 1 | −Y #3 | VBAT_SENSE | ADC1_CH0 | Chia áp 100k/100k từ VBAT_SW + 100nF lọc. 4.2 V → 2.1 V, trong dải ADC (11 dB). ADC1 dùng được khi bật WiFi. |
| 2 | −Y #4 | MOT_R_IN2 (BIN2) | PWM | 10k kéo xuống trên carrier. (Nếu board có LED on-board ở GPIO2 thì LED nháy theo PWM, vô hại.) |
| 3 | +Y #12 | SERVO_LIFT | PWM (LEDC) | Strap JTAG (vô hại khi chưa đốt eFuse). 10k kéo xuống. |
| 4 | +Y #3 | I2C_SDA (= CAM SIOD) | I/O | Bus chung: OV2640 0x30, VL53L0X 0x29, BMI160 0x69, ADS1115 0x48 — không trùng. Pull-up **10k (R4/R5) lên 3V3 trên carrier**, một bộ duy nhất cho cả bus. Module ADS1115 / GY-530 / GY-BMI160 thường có sẵn 10k → song song ≈ 2.5k (dòng kéo xuống ~1.3 mA, < 3 mA của chuẩn). Chọn 10k thay vì 4.7k để tổng không tụt xuống ~1.9k khi ghép đủ 3 module. Khi nhận hàng, đo điện trở SDA–3V3 lúc đã cắm đủ module: nếu > 5k (module không có pull-up) thì đổi R4/R5 sang 4.7k (cùng footprint 0805) hoặc chạy bus 100 kHz. |
| 5 | +Y #4 | I2C_SCL (= CAM SIOC) | OUT | Như trên. |
| 6, 7, 8–13, 15–18 | | CAM VSYNC, HREF, Y4, Y3, Y5, Y2, Y6, PCLK, XCLK, Y9, Y8, Y7 | — | Cố định theo board, **không đưa xuống carrier** (lỗ trên carrier có pad nhưng không nối mạng). |
| 14 | +Y #19 | MOT_L_IN1 (AIN1) | PWM | 10k kéo xuống. |
| 19 / 20 | −Y #19 / #18 | USB D− / D+ native | — | **Để trống** cho cổng USB-C native ở hốc sau. Carrier không nối 2 chân này. |
| 21 | −Y #17 | MOT_L_IN2 (AIN2) | PWM | 10k kéo xuống. |
| 35, 36, 37 | −Y #12/#11/#10 | PSRAM octal | — | **CẤM**. Carrier không nối. |
| 38 | −Y #9 | LCD_MOSI | SPI | Nối khe SD trên board (kéo lên) → làm đầu ra SPI thì vô hại; **không cắm thẻ nhớ**. |
| 39 | −Y #8 | LCD_SCLK | SPI | Như trên. 40 MHz đủ cho 240×240. |
| 40 | −Y #7 | I2S_DOUT → MAX98357 DIN | I2S | Như trên (SD). |
| 41 | −Y #6 | I2S_BCLK | I2S | |
| 42 | −Y #5 | I2S_LRCLK | I2S | |
| 43 / 44 | −Y #1 / #2 | UART0 TX/RX ↔ CH340 | — | Giữ cho nạp code/log; carrier không nối. |
| 45 | −Y #14 | IR_EMIT_EN | OUT | Strap VDD_SPI: **bắt buộc mức thấp lúc boot** (flash 3.3 V). 1k → base MMBT2222A (Q1, SOT-23 trên carrier), 10k base→GND. |
| 46 | +Y #13 | SERVO_HEAD | PWM (LEDC) | Strap ROM-log/boot → 10k kéo xuống. Tín hiệu đi trong bó HEAD_BUS. |
| 47 | −Y #16 | MOT_R_IN1 (BIN1) | PWM | N16R8 có VDD_SPI 3.3 V nên GPIO47 là mức 3.3 V (≥ V_IH 2 V của DRV8833). 10k kéo xuống. |
| 48 | −Y #15 | WS2812 on-board | OUT | Đèn trạng thái nội bộ; carrier không nối. |
| 3V3 / EN / 5V / GND | +Y #1 / +Y #2 / +Y #20 / −Y #20 | Nguồn | — | 5V ← `+5V_BOARD` (sau D1 SS14); 3V3 của LDO on-board → `+3V3_LOGIC` cấp cho cảm biến/LCD; EN không nối. |

Ghi chú vị trí chân (đo trên ảnh pinout, sai số ±0.5 mm — **phải đo lại bằng thước kẹp khi nhận hàng**, xem §8): 2 hàng 2×20 bước 2.54 mm, cách nhau 25.4 mm (|y| = 12.7). Chân #1 ở phía anten (x = 8.95 trong hệ trục robot), chân #20 ở phía cổng USB-C (x = −39.31). Hàng +Y (trái robot): 3V3, EN, 4, 5, 6, 7, 15, 16, 17, 18, 8, 3, 46, 9, 10, 11, 12, 13, 14, 5V. Hàng −Y: 43, 44, 1, 2, 42, 41, 40, 39, 38, 37, 36, 35, 0, 45, 48, 47, 21, 20, 19, GND.

Chân LCD còn lại: CS → GND (một thiết bị trên bus), RST → RC (10k lên 3V3 + 100nF xuống GND) tại đầu, BLK để hở (module tự kéo lên). MAX98357: GAIN hở (9 dB), SD để mặc định (board có điện trở kéo → chế độ (L+R)/2).

**Hết chân dự phòng.** Nếu sau này cần thêm I/O (ví dụ encoder), gắn PCF8574/MCP23017 vào bus I2C sẵn có — đúng cách repo penguin-bot đã làm (GĐ1).

## 5. Dây đi qua khớp cổ (thân ↔ đầu)

| Nhóm | Dây | Ghi chú |
|---|---|---|
| Camera | FPC 24 pin dài 75 mm | Từ camera (góc dưới trái visor) về lỗ đáy đầu (x 19–25, sát trục gật). Đi xuống khe deck, chạy trong rãnh 12×8 mm phía trên module ESP32 (chừa 1.2 mm), về đầu nối FPC ở x −12.4. Bán kính uốn ≥ 5 mm. |
| LCD | SCLK, MOSI, DC, 3V3, GND | 26AWG silicon mềm, đi cùng đường FPC. |
| ToF | SDA, SCL (chung 3V3/GND với LCD) | |
| Servo đầu | 5V_ACT, GND, SIGNAL | Servo nằm trong đầu, sừng bắt cố định vào cột cổ trái. |
| **Tổng** | **10 dây + 1 FPC** | Lỗ đáy đầu nằm sát trục gật (27.2, 50) nên chiều dài dây gần như không đổi khi gật −22…+35°. |

## 6. Bố trí cơ khí mức khối, bản v2 "chibi Vector" (toạ độ chi tiết: `cad/dimensions.json` → `layout`)

Hệ trục: **X tiến, Y trái, Z lên**, gốc ở tâm robot trên mặt bàn. Kích thước tổng 95.6 × 74.4 × 76.0 mm (gồm tay nâng).

| Vùng | Linh kiện | Lý do |
|---|---|---|
| Thùng đế | 2 N20 so le: trái kéo nhông sau 10 răng, phải kéo nhông trước 14 răng. 4 TCRT5000 nhìn xuống | Hai motor không vừa đối đầu trên cùng một trục. **Hệ quả: xích phải nhanh hơn xích trái 1.389× ở cùng tốc độ motor; firmware phải bù.** |
| Xích | Bước 6.1803, 30 mắt/bên, nhông trước to / sau nhỏ (dáng giọt nước) | Mũi cao, đuôi thấp, đỡ dáng chibi. |
| Khay module (z 14.1–15.3) và lòng thùng | DRV8833 (x −19…−0.5) và BMI160 (x 1…14) trên khay, ngay dưới carrier; 2× MT3608 dưới khay (ACT bên −y, LOGIC bên +y); 3 trụ đỡ carrier Ø5 tại H1…H3; khoét góc +x+y cho JST M_R | Dây module bay lên pad hàn J2–J5/J12 ở mặt dưới carrier, khe dây khay x ±17. |
| **Carrier PCB (GĐ4, z 19.7–20.9)** | 2 lớp 1.2 mm, x −41.2…33.5, \|y\| ≤ 18.9 (nhánh trước +y ôm C1 470µF). Mặt trên: 2 hàng lỗ 2×20 cho ESP32, 5 JST-SH dọc mép (SPK, CLIFF_L, ADS, CLIFF_R, HEAD_BUS), header 3 chân SRV_LIFT. Không có cổng TOUCH (TTP223 đã bỏ). Mặt dưới: JST-PH M_L (vùng B, sâu 13 mm), JST-PH M_R + C1 (vùng F), pad dây MT3608/DRV/IMU, linh kiện 0805 | Đỡ bằng gối sau trên thùng (top z 19.7) + 3 vít M2 xuống trụ khay; cột vít góc sau thu Ø5.6 phía trên z 19.4 để lọt hốc r3.1 ở góc carrier. File: `pcb/v1/vector_mainboard`, STEP `pcb/v1/export/mainboard.step`. |
| Thân, sát sàn (z 23.4) | Board ESP32-S3 hàn xuyên carrier bằng chính 2 hàng chân đực 2.54 đi kèm board (thân nhựa header 2.5 mm = khe giữa 2 board; CAD v2 không chừa đủ cao cho socket cái 8.5 mm), x −40.5…18.6; mặt trên carrier dưới ESP để trống linh kiện; anten thò trước carrier, vùng cấm đồng x ≥ 10 | 2 cổng USB-C ra thẳng hốc sau, mặt cổng cách mặt hốc 0.5 mm, không có ống dẫn. |
| Lưng (mai rùa) | Pin, ADS1115 (chỗ perfboard cũ, x −9.85..8.15; khay trên nối dài tới x 6.5, module nhô 1.65 mm; dummy dày 3.0 mm = PCB 1.6 + chip VSSOP-10 ≤ 1.1 mm theo datasheet TI, đo lại khi nhận hàng), MAX98357, TP4056 (cổng sạc ra hốc sau), loa SPK-204 dưới lưới kín đáo, công tắc trượt trong hốc sau | Trọng tâm thấp, cổng gom vào một hốc vát mép. Perfboard bỏ hẳn (thay bằng carrier). |
| Vai | SG90 nâng (trục +Y); sừng nằm ngoài vách trong bầu vai của hub, vòm servo che bằng váy hub lún vào hốc vách | Hành trình 0…70° không đụng nóc lưng; không lộ servo. |
| Đầu (62×40, sâu, thuôn về sau) | LCD sau visor đen cong; camera (góc dưới trái) + ToF (góc dưới phải) đối xứng sau visor; SG90 đầu dựng đứng; 2 cột cổ vào đầu qua khe quét | Đầu ôm sát vai, gật −22…+35° quanh (27.2, 50). |

## 7. Chi phí
Tổng BOM bắt buộc **785.049 VNĐ** (ESP32-S3 + camera đã có sẵn nên tính 0đ; chưa gồm ship và tiền gia công PCB carrier) — chi tiết `docs/02_bom.md`.

## 8. Kiểm tra khi nhận hàng (trước khi in vỏ lần cuối)
1. Đo board ESP32-S3: dài/rộng/dày, vị trí 2 cổng USB-C, đầu nối FPC → sửa `components.esp32s3_cam_board` trong `dimensions.json` (hiện là số đo từ ảnh).
2. Đo module LCD: lệch tâm vùng hiển thị so với PCB → sửa `components.lcd_154`.
3. Đo khối kính camera → sửa `components.ov2640_75mm`.
4. Đo SG90 (vị trí tai, chiều cao bánh răng) → sửa `components.sg90`.
5. Chạy `python cad/src/build_all.py` → xem lại báo cáo đâm xuyên trong `cad/export/reports/`.
6. **Carrier (GĐ4)**: trước khi đặt mạch, đo lại khoảng cách 2 hàng chân ESP32 (25.4?) và vị trí chân #1 so với mép anten; nếu lệch → sửa footprint `ESP32-S3-CAM_Carrier_2x20_P2.54_Row25.4` trong `pcb/v1/tools/gen_pcb.py`, chạy lại `gen_pcb.py` + DRC. Kiểm tra module DRV8833/BMI160/MT3608 thực tế nằm lọt dải dưới carrier (khe 4.4 mm trên khay).
7. Đo bề dày module ADS1115 (mặt linh kiện, kể cả mối hàn dây trên hàng lỗ 10 chân): CAD đang lấy 3.0 mm; nếu > 3.0 → sửa `components.ads1115.T` và chạy lại `build_all.py` (vỏ thân phía trên ADS chỉ còn ~0.33 mm, servo nâng cách 0.75 mm theo z).
