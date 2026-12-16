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
│   Khay sàn (dưới board): ADS1115 · DRV8833 · BMI160 · mạch đục lỗ (LED IR + chia áp)                 │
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
                VBAT_SW 3.0–4.2 V ── 100k ─┬─ 100k ── GND
                    │                     └──► GPIO1 (VBAT_SENSE, ADC1_CH0)
      ┌─────────────┼──────────────────────────────┬────────────────────────────────────┐
      │             │                              │                                    │
  470µF/16V    MT3608 #1  (chỉnh 5.0 V)        MT3608 #2 (chỉnh 5.2 V)                  │
      │             │                              │                                    │
  DRV8833 VM    5V_ACT ── 470µF                 5V_LOGIC ── 470µF                       │
  (VMOT=VBAT)       ├── 100µF ─ SG90 LIFT          │                                    │
      │             ├── 100µF ─ SG90 HEAD        1N5819 (chặn USB dội ngược)            │
  N20 L / N20 R     └── 100µF ─ MAX98357 Vin       │                                    │
  (mỗi motor 100nF                               5V_BOARD ─► chân 5V board ESP32-S3     │
   hàn tại cực)                                    │          └─► LDO on-board ─► 3V3   │
                                                   │               ├─ ESP32-S3 + PSRAM  │
                                                   │               ├─ OV2640 (qua FPC)  │
                                                   │               ├─ LCD ST7789        │
                                                   │               ├─ VL53L0X, BMI160   │
                                                   │               ├─ ADS1115          │
                                                   │               └─ 4× tải 10k cliff  │
                                                   └─ 4× (180Ω + LED IR TCRT5000) ─► P2N2222A ─► GND
                                                                       (base 1k ◄─ GPIO2)
 Nối đất: hình sao tại OUT- của TP4056. Dây GND motor (22AWG) và GND logic (26AWG) chỉ gặp nhau ở điểm sao.
```

Lý do từng quyết định:
1. **Motor chạy thẳng VBAT** qua DRV8833 (VM 2.7–10.8 V): dòng khởi động/kẹt của N20 không đi qua boost nào → không kéo sụt 5V_LOGIC. Đây là bài học brown-out của repo Marvin (GĐ1).
2. **Hai MT3608 độc lập**: servo + ampli (nhiễu, dòng xung lớn) ở `5V_ACT`; ESP32/camera/LCD ở `5V_LOGIC`. 3.3 V chỉ sinh ra bởi LDO trên board từ `5V_LOGIC` → sạch.
3. **MT3608 #2 chỉnh 5.2 V** để bù sụt áp 1N5819 (~0.35 V) → 5V_BOARD ≈ 4.85 V, vẫn đủ headroom cho LDO 3.3 V.
4. **1N5819**: khi cắm USB vào cổng CH340 để nạp code, 5 V của USB không chạy ngược vào đầu ra MT3608 (đang tắt).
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

## 4. Phân bổ GPIO ESP32-S3 (board N16R8 CAM)

Chân bị chiếm sẵn bởi board: Flash 26–32 và PSRAM octal 33–37 (cấm dùng); camera DVP 14 chân; UART0 43/44 nối CH340 (giữ lại để nạp code). Còn đúng **17 chân**, đã dùng **16**, trống **1** (GPIO14).

| GPIO | Tín hiệu | Kiểu | Ràng buộc / lý do |
|---|---|---|---|
| 0 | LCD_DC | OUT | Strap BOOT (board có pull-up + nút BOOT). DC là đầu vào trở kháng cao → không ảnh hưởng boot. |
| 1 | VBAT_SENSE | ADC1_CH0 | Chia áp 100k/100k; ADC1 dùng được khi bật WiFi. |
| 2 | IR_EMIT_EN | OUT | 1k → base P2N2222A; LED on-board GPIO2 nháy theo (vô hại). |
| 3 | DRV_nSLEEP | OUT | **10k kéo xuống bắt buộc**: giữ DRV8833 ngủ suốt lúc boot (chân IN đang bị kéo lên bởi khe thẻ SD/USB). Strap JTAG chỉ có hiệu lực khi đã đốt eFuse → mặc định vô hại. |
| 4 | I2C_SDA (= CAM SIOD) | I/O | Bus chung: OV2640 0x30, VL53L0X 0x29, BMI160 0x69 (0x68 nếu SA0→GND), ADS1115 0x48. Không trùng địa chỉ. |
| 5 | I2C_SCL (= CAM SIOC) | OUT | Như trên. |
| 6, 7, 8–13, 15–18 | CAM VSYNC, HREF, Y4, Y3, Y5, Y2, Y6, PCLK, XCLK, Y9, Y8, Y7 | — | Cố định theo board (đã đối chiếu ảnh pinout icdayroi + dientutuyetnga). |
| 14 | (trống) | — | Dự phòng. |
| 19 | MOT_R_IN1 (BIN1) | PWM | Là USB D− → **không dùng cổng USB native**; chỉ nạp qua cổng CH340. |
| 20 | MOT_R_IN2 (BIN2) | PWM | USB D+ (có pull-up khi boot) → an toàn nhờ nSLEEP kéo xuống. |
| 21 | LCD_SCLK | SPI | SPI2 qua GPIO matrix, 40 MHz đủ cho 240×240. |
| 38 | MOT_L_IN1 (AIN1) | PWM | Nối khe thẻ SD trên board → **không cắm thẻ nhớ**. |
| 39 | MOT_L_IN2 (AIN2) | PWM | Như trên. |
| 40 | I2S_DOUT → MAX98357 DIN | I2S | Như trên (SD). |
| 41 | I2S_BCLK | I2S | |
| 42 | I2S_LRCLK | I2S | |
| 43 / 44 | UART0 TX/RX ↔ CH340 | — | Giữ cho nạp code/log. |
| 45 | SERVO_HEAD | PWM (LEDC) | Strap VDD_SPI: **bắt buộc mức thấp lúc boot** (flash 3.3 V) → 10k kéo xuống. |
| 46 | SERVO_LIFT | PWM (LEDC) | Strap ROM/boot → 10k kéo xuống. |
| 47 | LCD_MOSI | SPI | N16R8 có VDD_SPI 3.3 V nên GPIO47/48 là mức 3.3 V. |
| 48 | WS2812 on-board | OUT | Đèn trạng thái nội bộ (board nằm kín dưới mũi, ánh sáng hắt qua khe cáp FPC; không mở cửa sổ riêng). |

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
| Khay module (z 14.1–15.3) và lòng thùng | ADS1115, DRV8833, BMI160 trên khay; 2× MT3608 trong lòng thùng dưới khay | Dưới board, dây motor/cảm biến lên qua khe. |
| Thân, sát sàn (z 23.4) | Board ESP32-S3 nằm phẳng, x −40.5…17.6. Đỡ bằng gối sau trên thùng, cột kẹp trên khay (x −16) và 2 gân chặn mép trước treo từ deck | 2 cổng USB-C ra thẳng hốc sau, mặt cổng cách mặt hốc 0.5 mm, không có ống dẫn. |
| Lưng (mai rùa) | Pin, perfboard, MAX98357, TP4056 (cổng sạc ra hốc sau), loa SPK-204 dưới lưới kín đáo, công tắc trượt trong hốc sau | Trọng tâm thấp, cổng gom vào một hốc vát mép. |
| Vai | SG90 nâng (trục +Y); sừng nằm ngoài vách trong bầu vai của hub, vòm servo che bằng váy hub lún vào hốc vách | Hành trình 0…70° không đụng nóc lưng; không lộ servo. |
| Đầu (62×40, sâu, thuôn về sau) | LCD sau visor đen cong; camera (góc dưới trái) + ToF (góc dưới phải) đối xứng sau visor; SG90 đầu dựng đứng; 2 cột cổ vào đầu qua khe quét | Đầu ôm sát vai, gật −22…+35° quanh (27.2, 50). |

## 7. Chi phí
Tổng BOM bắt buộc **1.121.126 VNĐ** (chưa ship) — chi tiết `docs/02_bom.md`.

## 8. Kiểm tra khi nhận hàng (trước khi in vỏ lần cuối)
1. Đo board ESP32-S3: dài/rộng/dày, vị trí 2 cổng USB-C, đầu nối FPC → sửa `components.esp32s3_cam_board` trong `dimensions.json` (hiện là số đo từ ảnh).
2. Đo module LCD: lệch tâm vùng hiển thị so với PCB → sửa `components.lcd_154`.
3. Đo khối kính camera → sửa `components.ov2640_75mm`.
4. Đo SG90 (vị trí tai, chiều cao bánh răng) → sửa `components.sg90`.
5. Chạy `python cad/src/build_all.py` → xem lại báo cáo đâm xuyên trong `cad/export/reports/`.
