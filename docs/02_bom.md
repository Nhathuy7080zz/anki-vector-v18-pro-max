# 02 — BOM (Bill of Materials) — Vector v18 Pro Max

> Ngày cào dữ liệu: **2026-12-16**; các dòng phục vụ carrier PCB (GĐ4) cào **2026-12-17** (`research/shop_data/s11_gd4_pcb.json`). Nguồn duy nhất: thegioiic.com, icdayroi.com, dientutuyetnga.com, linhkienthuduc.com.
> Bảng dưới được **sinh tự động** bởi `research/tools/make_bom.py` (cùng nội dung với `docs/02_bom.csv`). Muốn sửa BOM thì sửa script rồi chạy lại, đừng sửa tay hai file.
> Toàn bộ 49 URL đã được kiểm tra sống (HTTP 200, tiêu đề trang khớp tên sản phẩm) ngay sau khi chốt (lần cuối 2026-12-17).

## 1. Tóm tắt chi phí

| Nhóm | VNĐ |
|---|---|
| **Tổng bắt buộc** (không tính nhựa in, đai ốc cấy tùy chọn; ESP32-S3 + camera OV2640 đã có sẵn nên tính 0đ) | **785.049** |
| Tổng kể cả tùy chọn (cuộn PLA 1 kg + 10 đai ốc cấy) | 1.038.719 |
| Theo shop (phần bắt buộc): thegioiic | 326.049 |
| icdayroi | 256.800 |
| dientutuyetnga | 132.200 |
| linhkienthuduc | 70.000 |
| PCB carrier 2 lớp (gia công ngoài 4 shop) | **chưa báo giá – không cộng vào tổng** |

Chưa gồm phí vận chuyển. Giá thegioiic đã gồm VAT; linhkienthuduc ghi rõ "chưa gồm VAT". Một số shop có số lượng mua tối thiểu cho linh kiện rời (điện trở, ốc) — đã đặt SL = 10 cho các món này nên không vướng.

## 2. Quy ước cột "Tồn kho"

- **Số nguyên** (thegioiic, linhkienthuduc): số lượng tồn kho thật hiển thị trên trang sản phẩm.
- **"Còn hàng"** (icdayroi): trả về từ endpoint tồn kho của shop (`quanly.icdayroi.com/numstock?id=…`), shop không công bố số lượng.
- **"Còn hàng (web cho đặt)"** (dientutuyetnga, nền Haravan): `available = true` nhưng tồn hệ thống âm/0 với chính sách `continue` — shop nhận đặt, có thể phải chờ nhập. Mọi món loại này đều có phương án thay thế ghi ở cột cuối.

## 3. Bảng BOM chi tiết

| Hạng mục | Tên linh kiện đúng như shop | Cửa hàng | URL trực tiếp | Giá VNĐ | SL | Thành tiền VNĐ | Tồn kho | Điện áp/Dòng | Kích thước DxRxC (mm) | Ghi chú thay thế |
|---|---|---|---|---|---|---|---|---|---|---|
| MCU | ESP32-S3 WROOM N16R8 CAM Mạch Phát Triển Wifi Bluetooth | thegioiic.com | [link](https://www.thegioiic.com/esp32-s3-wroom-n16r8-cam-mach-phat-trien-wifi-bluetooth) | 171.360 | 1 | 0 | 32 | 5V vào (USB/pin 5V), LDO 3.3V on-board | 59.1 x 27.8 x 1.6 PCB (đo ảnh pinout, xem ghi chú) | ĐÃ CÓ SẴN – không tính tiền. Bản chỉ board, không kèm camera. Thay thế: dientutuyetnga kit kèm OV2640 205.000đ (cáp camera ngắn ~21mm, không với tới đầu). |
| Camera | OV2640 Camera Góc 66 Độ Cho ESP32-CAM Dài 75mm | thegioiic.com | [link](https://www.thegioiic.com/ov2640-camera-goc-66-do-cho-esp32-cam-dai-75mm) | 202.000 | 1 | 0 | 18 | 3.3V/1.2V từ board | Khối kính ~8 x 8 x 6 (ước lượng ảnh lưới 1cm), cáp FPC 75mm | ĐÃ CÓ SẴN – không tính tiền. Cáp 75mm bắt buộc để camera nằm ở đầu (gật) còn board nằm trong thân. |
| Màn hình | Màn hình LCD SPI 1.54 inch 240x240 IC ST7789 TFT IPS | icdayroi.com | [link](https://icdayroi.com/man-hinh-lcd-spi-1-54-inch-240x240-ic-st7789-tft-ips) | 110.000 | 1 | 110.000 | Còn hàng | 3.3V, ~25mA (đèn nền) | Module 43.79 x 32.11 x 5.33; panel 33.72 x 31.52 x 1.5; vùng hiển thị 27.72 x 27.72 | Có kích thước cơ khí đầy đủ nhất trong 4 shop. Thay: linhkienthuduc 1.3" ST7789 93.000đ (AA 23.4x23.4). |
| IMU 6 trục | Cảm biến gyroscope 6 trục GY-BMI160 | icdayroi.com | [link](https://icdayroi.com/cam-bien-gyroscope-6-truc-gy-bmi160) | 45.000 | 1 | 45.000 | Còn hàng | 3–5V, I2C 0x68/0x69 | 18 x 13 | Thay: GY-521 MPU6050 (dientutuyetnga 58.000đ) – không có kích thước trên shop. |
| ToF trước | VL53L0X Cảm Biến Khoảng Cách TOF Laser Radar GY-530 | dientutuyetnga.com | [link](https://dientutuyetnga.com/products/vl53l0x-cam-bien-khoang-cach-tof-laser-radar-gy-530) | 35.000 | 1 | 35.000 | Còn hàng (web cho đặt) | 2.8–5V, 20mA, I2C 0x29 | 13.3 x 10.5 | Thay: icdayroi cùng module 45.000đ; thegioiic 44.460đ (tồn 75). |
| Chống rơi (cliff) | TCRT5000 Cảm Biến Hồng Ngoại Phản Xạ | thegioiic.com | [link](https://www.thegioiic.com/tcrt5000-cam-bien-hong-ngoai-phan-xa) | 4.560 | 4 | 18.240 | 401 | LED IR 20mA (Vf~1.25V) | 10.2 x 5.8 x 7.0 (datasheet TCRT5000) | Dùng cảm biến trần (không mạch so sánh) để đọc analog qua ADS1115 + bù ánh sáng nền. |
| ADC cho cliff | ADS1115 Mạch Chuyển Đổi ADC | linhkienthuduc.com | [link](https://linhkienthuduc.com/san-pham/ads1115-mach-chuyen-doi-adc/) | 70.000 | 1 | 70.000 | Còn 17 | 2–5.5V, I2C 0x48 | 28 x 18 | Hết GPIO analog vì camera DVP chiếm 14 chân -> 4 cliff đi qua I2C. Thay: dientutuyetnga 65.000đ (28x18). |
| Âm thanh – ampli | Mạch khuếch đại âm thanh MAX98357 I2S Class D | icdayroi.com | [link](https://icdayroi.com/mach-khuech-dai-am-thanh-max98357-i2s-class-d) | 75.000 | 1 | 75.000 | Còn hàng | 2.5–5.5V, đỉnh ~0.35A @8Ω | 19.4 x 17.8 x 3.0 (layout Adafruit #3006) | Ảnh shop xác nhận layout bản Adafruit. Rẻ hơn: thegioiic 49.020đ (tồn 6, shop không mô tả). |
| Âm thanh – loa | SPK-204 Loa 8 Ohm 1W 20mm | thegioiic.com | [link](https://www.thegioiic.com/spk-204-loa-8-ohm-1w-20mm) | 6.840 | 1 | 6.840 | 354 | 8Ω, 0.8W định mức / 1W max | Ø20 x 4.3 | Thay: dientutuyetnga loa oval 2030 8R 1W 10.000đ (20x30x5) – tồn hệ thống = 0. |
| Động cơ bánh xích | GA12-N20 Động Cơ Giảm Tốc 6VDC, 100 rpm, Trục 3mm | thegioiic.com | [link](https://www.thegioiic.com/ga12-n20-dong-co-giam-toc-6vdc-100-rpm-truc-3mm) | 67.260 | 2 | 134.520 | 98 | 3–12V (chạy trực tiếp VBAT 3.0–4.2V) | 24.3 x 12 x 10 + trục D3 x 10 | Không encoder: hết GPIO (xem 03). Nhanh hơn: dientutuyetnga 6V 200rpm 65.000đ (shop không quản lý tồn). |
| Driver động cơ | Mạch điều khiển động cơ DC DRV8833 | icdayroi.com | [link](https://icdayroi.com/mach-dieu-khien-dong-co-dc-drv8833) | 14.000 | 1 | 14.000 | Còn hàng | VM 2.7–10.8V, 1.5A/kênh | 18.5 x 16 | Bắt buộc kéo xuống nSLEEP (10k) để motor không giật lúc boot. |
| Servo nâng tay + gật đầu | SG90 Động Cơ Servo 180 Độ, 1.2-2.4 Kg.cm, 4.8 → 6V | thegioiic.com | [link](https://www.thegioiic.com/sg90-dong-co-servo-180-do-1-2-2-4-kg-cm-4-8-6v) | 29.640 | 2 | 59.280 | 476 | 4.8–6V, chạy ~0.2A, kẹt ~0.65A | 22.5 x 11.8 x 22.7 thân; tai 32.2 | Thay kim loại: dientutuyetnga MG90S 58.000đ (22.8x12.2x28.5) nếu tay nâng bị trượt bánh răng. |
| Xích | Tự in: mắt xích PLA/PETG + chốt bằng sợi nhựa 1.75mm | (in 3D) | - | 0 | 1 | 0 | - | - | 32 mắt/bên, bước 6.180, rộng 12 | Cả 4 shop KHÔNG có bộ xích mini cho N20 (chỉ có xích xe tăng 20-30cm). Giải thích ở 02_bom.md. |
| Pin | Pin Lipo 1200mAh 603450 | dientutuyetnga.com | [link](https://dientutuyetnga.com/products/pin-lipo-1200mah-603450) | 77.000 | 1 | 77.000 | Còn hàng (web cho đặt) | 1S 3.7V 1200mAh | 50 x 34 x 6 | Pin LiPo ở thegioiic đều hết hàng. Thay: dientutuyetnga 523450 1000mAh 70.000đ (50x34x5.2). |
| Sạc + bảo vệ | Mạch sạc bảo vệ pin lithium TP4056 1A cổng TYPE-C | icdayroi.com | [link](https://icdayroi.com/mach-sac-bao-ve-pin-lithium-tp4056-1a-cong-type-c) | 10.000 | 1 | 10.000 | Còn hàng | Vào 4.5–5.5V, sạc 1A, có DW01 bảo vệ | 25 x 19 x 10 (theo shop) | Thay: dientutuyetnga TP4056 TypeC 6.000đ (26x17). |
| Boost 5V (x2 rail) | MT3608 Mạch Tăng Áp Mini 2A | thegioiic.com | [link](https://www.thegioiic.com/mt3608-mach-tang-ap-mini-2a) | 11.400 | 2 | 22.800 | 111 | Vào 2–24V, chỉnh ra 5.0V | 36 x 17 x 7 | 1 con cho 5V_ACT (servo + ampli), 1 con cho 5V_LOGIC (ESP32). Motor KHÔNG đi qua boost. |
| Công tắc nguồn | SS-12D06G5 Công Tắc Trượt 3 Chân Xuyên Lỗ ON-ON Chỉnh Ngang 1P2T 2A | thegioiic.com | [link](https://www.thegioiic.com/ss-12d06g5-cong-tac-truot-3-chan-xuyen-lo-on-on-chinh-ngang-1p2t-2a) | 3.420 | 1 | 3.420 | 935 | 2A | 13 x 6.6 x 5 (+cần gạt) |  |
| Diode chống dội ngược | SS14 SMA Diode Schottky 1A 1N5819 | thegioiic.com | [link](https://www.thegioiic.com/ss14-sma-diode-schottky-1a-1n5819) | 342 | 2 | 684 | 16676 | 40V 1A | SMA (DO-214AC) | D1 trên carrier: +5V_LOGIC -> chân 5V board, chặn USB nạp code chạy ngược vào boost. 1 dự phòng. (GĐ4: thay 1N5819 DO-41 xuyên lỗ.) |
| Tụ bulk | Tụ Hóa 470uF 16V 8x12.5mm Xuyên Lỗ | thegioiic.com | [link](https://www.thegioiic.com/tu-hoa-470uf-16v-8x12-5mm-xuyen-lo) | 912 | 3 | 2.736 | 3177 | 16V | Ø8 x 12.5 | C1 trên carrier (+VBAT = VM DRV8833, mặt dưới). C2/C3 hàn song song ngõ ra MT3608#1 (5V_ACT) / #2 (5V_LOGIC). |
| Tụ lọc | Tụ Hóa 100uF 16V 5x11mm Xuyên Lỗ | thegioiic.com | [link](https://www.thegioiic.com/tu-hoa-100uf-16v-5x11mm-xuyen-lo) | 513 | 3 | 1.539 | 7782 | 16V | Ø5 x 11 | Hàn ngoài carrier: C4 servo nâng, C5 servo đầu, C6 Vin MAX98357. (GĐ4: tụ 3V3 chuyển sang tantal SMD trên carrier.) |
| Tụ 3V3 (carrier) | Tụ Tantalum 100uF 6.3V 1411 TAJB107K006RNJ | thegioiic.com | [link](https://www.thegioiic.com/tu-tantalum-100uf-6-3v-1411-tajb107k006rnj) | 6.473 | 1 | 6.473 | 63 | 6.3V (rail 3.3V) | EIA 3528-21 (vỏ B) | C7 trên carrier, sát chân 3V3 của ESP32. Thay: TAJB107M010RNJ 10V cùng vỏ, 7.300đ (tồn 1511). |
| Tụ gốm SMD (carrier) | Tụ Gốm 0805 100nF (0.1uF) 50V | thegioiic.com | [link](https://www.thegioiic.com/tu-gom-0805-100nf-0-1uf-50v) | 217 | 10 | 2.170 | 249217 | 50V | 0805 | C8–C13: decoupling VM, 3V3, 5V, cảm biến, chia áp VBAT. 4 dự phòng. |
| Tụ gốm | Tụ Gốm Tròn 100nF (0.1uF) 50V | thegioiic.com | [link](https://www.thegioiic.com/tu-gom-tron-100nf-0-1uf-50v) | 144 | 10 | 1.440 | 22285 | 50V | ~5 x 3 | Hàn thẳng 2 cực mỗi motor N20 (chống nhiễu chổi than). |
| Điện trở LED IR | Điện Trở 180 Ohm 0805 1% | thegioiic.com | [link](https://www.thegioiic.com/dien-tro-180-ohm-0805-1-) | 95 | 10 | 950 | 3606 | 0805 (0.125W) | 0805 | R15–R18 trên carrier: (5V-1.25-0.2)/180 ≈ 20mA mỗi LED IR (P ≈ 72mW < 125mW). |
| Điện trở kéo | Điện Trở 10 KOhm 0805 1% | thegioiic.com | [link](https://www.thegioiic.com/dien-tro-10-kohm-0805-1-) | 95 | 20 | 1.900 | 76744 | 0805 | 0805 | 14 con trên carrier: pull-up I2C x2, kéo xuống IN DRV x4, servo x2, base Q1, nSLEEP, tải phototransistor x4. |
| Điện trở chia áp | Điện Trở 100 KOhm 0805 1% | thegioiic.com | [link](https://www.thegioiic.com/dien-tro-100-kohm-0805-1-) | 95 | 10 | 950 | 14476 | 0805 | 0805 | R2/R3 trên carrier: chia đôi VBAT -> GPIO1. |
| Điện trở base / LED | Điện Trở 1 KOhm 0805 1% | thegioiic.com | [link](https://www.thegioiic.com/dien-tro-1-kohm-0805-1-) | 95 | 10 | 950 | 27390 | 0805 | 0805 | R12 base Q1, R1 LED nguồn. |
| LED báo nguồn | LED Đỏ 0805 Dán SMD Trong Suốt | thegioiic.com | [link](https://www.thegioiic.com/led-do-0805-dan-smd-trong-suot) | 262 | 2 | 524 | 43207 | Vf ~2V | 0805 | D2 trên carrier (3V3 qua 1k ≈ 1.3mA). 1 dự phòng. |
| Transistor bật IR | MMBT2222A 1P Transistor NPN 40V 0.6A 3 Chân SOT-23 | thegioiic.com | [link](https://www.thegioiic.com/mmbt2222a-1p-transistor-npn-40v-0-6a-3-chan-sot-23) | 456 | 2 | 912 | 5320 | 40V 0.6A | SOT-23 | Q1 trên carrier: low-side 4 LED IR (80mA) – bật/tắt để trừ ánh sáng nền. (GĐ4: thay P2N2222A TO-92.) |
| PCB carrier | Mạch in 2 lớp 1.2mm, 74.7 x 37.8 mm (pcb/v1/export/gerber) | Gia công ngoài (vd JLCPCB) | - | ? | 1 | ? | - | - | 74.7 x 37.8 x 1.2 | CHƯA CÓ BÁO GIÁ – không cộng vào tổng. Không có ở 4 shop (chỉ bán linh kiện). Gerber + drill trong pcb/v1/export/gerber/. |
| Đầu nối carrier | Đầu SH1.0mm 5 Chân Dán SMD Thẳng Đứng | thegioiic.com | [link](https://www.thegioiic.com/dau-sh1-0mm-5-chan-dan-smd-thang-dung) | 1.083 | 1 | 1.083 | 455 | 1A/chân | SH 1.0mm 5P đứng | J10 SPK (MAX98357). |
| Đầu nối carrier | Đầu SH1.0mm 6 Chân Dán SMD Thẳng Đứng | thegioiic.com | [link](https://www.thegioiic.com/dau-sh1-0mm-6-chan-dan-smd-thang-dung) | 1.254 | 2 | 2.508 | 189 | 1A/chân | SH 1.0mm 6P đứng | J13 CLIFF_L, J14 CLIFF_R. |
| Đầu nối carrier | Đầu SH1.0mm 8 Chân Dán SMD Thẳng Đứng | thegioiic.com | [link](https://www.thegioiic.com/dau-sh1-0mm-8-chan-dan-smd-thang-dung) | 1.482 | 1 | 1.482 | 131 | 1A/chân | SH 1.0mm 8P đứng | J11 ADS1115. |
| Đầu nối carrier | Đầu SH1.0mm 10 Chân Dán SMD Thẳng Đứng | thegioiic.com | [link](https://www.thegioiic.com/dau-sh1-0mm-10-chan-dan-smd-thang-dung) | 1.824 | 1 | 1.824 | 0 | 1A/chân | SH 1.0mm 10P đứng | J9 HEAD_BUS. HẾT HÀNG lúc cào: hỏi shop/đặt trước. Bản nằm ngang 10P còn 206 con (1.710đ) nhưng khác footprint – không thay được nếu chưa sửa PCB. |
| Dây SH (carrier) | SH1.0mm Dây Bus 5 Pin Dài 20cm (2 đầu) | dientutuyetnga.com | [link](https://dientutuyetnga.com/products/sh1-0mm-day-bus-5-pin-dai-20cm-2-dau) | 3.700 | 1 | 3.700 | Không hiển thị | - | 20 cm | Cắt đôi: đầu cắm J10, đầu kia hàn vào MAX98357. |
| Dây SH (carrier) | SH1.0mm Dây Bus 6 Pin Dài 20cm (2 đầu) | dientutuyetnga.com | [link](https://dientutuyetnga.com/products/sh1-0mm-day-bus-6-pin-dai-20cm-2-dau) | 4.500 | 1 | 4.500 | Không hiển thị | - | 20 cm | Cắt đôi: 2 dây 10 cm cho CLIFF_L và CLIFF_R, hàn vào TCRT5000. |
| Dây SH (carrier) | SH1.0mm Dây Bus 8 Pin Dài 20cm (2 đầu) | dientutuyetnga.com | [link](https://dientutuyetnga.com/products/sh1-0mm-day-bus-8-pin-dai-20cm-2-dau) | 5.500 | 1 | 5.500 | Không hiển thị | - | 20 cm | Cắt đôi: đầu cắm J11, đầu kia hàn vào ADS1115. |
| Dây SH (carrier) | SH1.0mm Dây Bus 10 Pin Dài 20cm (2 đầu) | dientutuyetnga.com | [link](https://dientutuyetnga.com/products/sh1-0mm-day-bus-10-pin-dai-20cm-2-dau) | 6.500 | 1 | 6.500 | Không hiển thị | - | 20 cm | HEAD_BUS: bó duy nhất qua khớp cổ (LCD + ToF + servo đầu). Đầu kia hàn vào LCD/VL53L0X/SG90. |
| Đầu nối motor | Đầu PH2.0mm 2 Chân Thẳng Xuyên Lỗ | thegioiic.com | [link](https://www.thegioiic.com/dau-ph2-0mm-2-chan-thang-xuyen-lo) | 182 | 2 | 364 | 2010 | 2A | PH 2.0mm 2P đứng | J6 M_L, J7 M_R (mặt dưới carrier). |
| Dây motor | Cable PH2.0-2P 20CM | icdayroi.com | [link](https://icdayroi.com/cable-ph2-0-2p-20cm) | 1.400 | 2 | 2.800 | Không hiển thị | - | 20 cm | Đầu cái bấm sẵn: cắt ngắn, hàn vào motor N20. Thay: thegioiic vỏ PH2.0 cái 125đ + kim bấm 171đ (cần kìm bấm). |
| Hàng rào đực | Hàng Rào Đực Đơn 2.54mm 40 Chân 1 Hàng Cao 11.2mm Xuyên Lỗ Màu Đen | thegioiic.com | [link](https://www.thegioiic.com/hang-rao-duc-don-2-54mm-40-chan-1-hang-cao-11-2mm-xuyen-lo-mau-den) | 798 | 2 | 1.596 | 8012 | - | 2.54mm, thân nhựa 2.5mm | Bẻ 2x20 chân hàn ESP32 xuyên carrier (thân nhựa 2.5mm = khe giữa 2 board) + 3 chân J8 SRV_LIFT. Cắt chân thừa dưới carrier ≤ 1.5mm. |
| Vít | Ốc Lục Giác M2 x 6mm DIN912 304 | thegioiic.com | [link](https://www.thegioiic.com/oc-luc-giac-m2-x-6mm-din912-304) | 410 | 20 | 8.200 | 1890 | - | M2 x 6, đầu Ø3.8 x 2 | Bắt module vào trụ tự ren Ø1.7 trên PLA; 3 con bắt carrier PCB (H1–H3) xuống trụ khay. |
| Vít | Ốc Lục Giác HEX2 M2 x 8mm DIN912 | thegioiic.com | [link](https://www.thegioiic.com/oc-luc-giac-hex2-m2-x-8mm-din912) | 650 | 10 | 6.500 | 1880 | - | M2 x 8 | 4 vít góc từ đáy: đế → khay sàn → vấu thân. |
| Vít | Ốc Lục Giác HEX2 M2 x 10mm DIN912 | thegioiic.com | [link](https://www.thegioiic.com/oc-luc-giac-hex2-m2-x-10mm-din912) | 650 | 6 | 3.900 | 1977 | - | M2 x 10 | Chốt xoay phải của đầu (1 cái), còn lại dự phòng. |
| Đai ốc | Đai Ốc M2 Inox 304 | thegioiic.com | [link](https://www.thegioiic.com/dai-oc-m2-inox-304) | 422 | 10 | 4.220 | 7576 | - | M2, lục giác 4 x 1.6 | Dự phòng (CAD hiện dùng vít tự ren, không cần đai ốc). |
| Đai ốc cấy (tùy chọn) | Đai Ốc Cấy, Trụ Đồng M2 Cái-Cái Dài 3mm V2 | thegioiic.com | [link](https://www.thegioiic.com/dai-oc-cay-tru-dong-m2-cai-cai-dai-3mm-v2) | 467 | 10 | 4.670 | 2973 | - | M2 x 3 (OD chưa công bố) | Chỉ dùng nếu tháo lắp nhiều lần; khi đó khoan lại lỗ theo OD đo thực. |
| Dây tín hiệu | 26AWGx1 Dây Điện Silicon Chịu Nhiệt Siêu Mềm Màu Đen Loại Tốt | thegioiic.com | [link](https://www.thegioiic.com/26awgx1-day-dien-silicon-chiu-nhiet-sieu-mem-mau-den-loai-tot) | 5.928 | 2 | 11.856 | 1594 | - | OD ~1.3 | Silicon mềm để luồn qua khớp gật đầu. |
| Dây tín hiệu | 26AWGx1 Dây Điện Silicon Chịu Nhiệt Siêu Mềm Màu Đỏ Loại Tốt | thegioiic.com | [link](https://www.thegioiic.com/26awgx1-day-dien-silicon-chiu-nhiet-sieu-mem-mau-do-loai-tot) | 5.928 | 1 | 5.928 | 326 | - | OD ~1.3 |  |
| Dây nguồn | 22AWGx1 Dây Điện Silicon Chịu Nhiệt Siêu Mềm Màu Đỏ Loại Tốt | thegioiic.com | [link](https://www.thegioiic.com/22awgx1-day-dien-silicon-chiu-nhiet-sieu-mem-mau-do-loai-tot) | 8.550 | 1 | 8.550 | 838 | - | OD ~1.7 | Pin -> TP4056 -> công tắc -> rail. |
| Co nhiệt | Ống Co Nhiệt 2mm 600V | thegioiic.com | [link](https://www.thegioiic.com/ong-co-nhiet-2mm-600v) | 1.710 | 1 | 1.710 | 3903 | - | Ø2 |  |
| Nhựa in | Nhựa in 3D PLA 1.75mm | icdayroi.com | [link](https://icdayroi.com/nhua-in-3d-pla-1-75mm) | 249.000 | 1 | 249.000 | Còn hàng | - | cuộn 1kg | Tùy chọn – bỏ qua nếu đã có nhựa. Robot dùng < 150g. |

## 4. Các quyết định thay thế / lựa chọn (giải thích bắt buộc theo workflow)

### 4.1 Bộ xích mini cho N20 — **không có ở cả 4 shop** → tự in 3D
- Đã tìm `xích`, `bánh xích`, `track`, `tank`, `xích cao su` trên cả 4 shop (`research/shop_data/s3_motion.json`). Kết quả chỉ có: xích nhựa đi dây (cable chain), xích cao su cho khung xe tăng 20–30 cm và khung tank trọn bộ quá khổ (> 150 mm). Không có món nào lắp được với N20 trong khổ ~100 mm.
- **Phương án chọn:** mắt xích in PLA/PETG, nối bằng **chốt là đoạn sợi nhựa 1.75 mm** (cùng cuộn nhựa in), nhông 10 răng in PLA bắt thẳng vào trục D3 của N20. Đây chính là cách repo Marvin (GĐ1, `docs/01_repo_analysis.md` mục Marvin) đã làm với khổ xích tương tự (mắt rộng 13.8 mm).
- Thông số: nhông 10 răng, bán kính vòng chốt R = 10 → bước xích = dây cung `p = 2·R·sin18° = 6.180 mm`, 32 mắt/bên (10 mắt ôm 2 nhông + 2×11 mắt chạy thẳng), khoảng cách trục `11·p = 67.98 mm`. Số liệu đóng băng trong `cad/dimensions.json` (mục `drivetrain`), CAD tính lại từ đó nên chiều dài xích luôn là bội số nguyên của bước.
- Cả 4 shop **không bán TPU** (đã tìm "TPU", "nhựa in 3D dẻo") nên không dùng đai TPU liền khối. Nếu bạn có sẵn TPU 95A, file `drive_train.step` vẫn dùng được làm đai liền (bỏ chốt).
- Phương án lùi: bánh xe N20 Ø43 (icdayroi "Bánh xe N20", 8.000đ) + bánh mắt trâu — mất chất Vector nhưng chạy được ngay.

### 4.2 Động cơ không encoder
- Encoder N20 có ở icdayroi (160.000đ) và thegioiic (150.480đ, tồn 50), nhưng mỗi encoder cần 2 GPIO (A/B) → thêm 4 chân. ESP32-S3 sau khi gắn camera DVP (14 chân) chỉ còn 17 chân dùng được và **đã dùng hết 17** (bảng GPIO trong `03_hardware_architecture.md`).
- Bù lại bằng: IMU BMI160 (gyro Z để giữ hướng/quay đúng góc — đúng cách victor dùng IMU cho turn-in-place), ToF phía trước để đo tiến/lùi gần vật, và điều khiển vòng hở theo thời gian cho chuyển động ngắn (Get-In/Loop/Get-Out của animation không cần odometry chính xác).
- Tốc độ: N20 6V 100 rpm chạy thẳng VBAT 3.0–4.2 V → ~52–70 rpm → **55–73 mm/s** với nhông Ø20. Đủ cho hành vi "thú cưng bàn làm việc"; Vector thường di chuyển 40–100 mm/s. Muốn nhanh hơn: bản 6V 200 rpm của dientutuyetnga (65.000đ, shop không quản lý tồn — phải hỏi trước) → ~110–145 mm/s, cùng kích thước, CAD không đổi.

### 4.3 Động cơ chạy thẳng từ pin, không qua boost
- Yêu cầu "tách nguồn động cơ khỏi nguồn logic 3.3V". Motor N20 kẹt ~0.5–0.75 A/con, nếu dồn qua MT3608 cùng servo thì đỉnh > 2.5 A @5V → ~4 A phía pin, vượt giới hạn switch 4 A của MT3608 và gây sụt áp — chính là lỗi brown-out đã ghi nhận ở repo Marvin.
- Vì vậy: **VBAT (sau bảo vệ DW01 + công tắc) → DRV8833 → motor** trực tiếp (DRV8833 chịu VM 2.7–10.8 V). Hai MT3608 riêng: `5V_ACT` (2 servo + ampli) và `5V_LOGIC` (chỉ ESP32 + camera + LCD + cảm biến qua LDO trên board). Sơ đồ ở `03_hardware_architecture.md`.

### 4.4 Kích thước board ESP32-S3 N16R8 CAM — **không shop nào công bố**
- Cả 4 shop chỉ đăng pinout. Đã đo trên ảnh pinout của dientutuyetnga (`research/shop_data/images/dttn_s3cam_desc2_conv.jpg`) lấy bước chân 2.54 mm làm thước: 17.526 px/bước → 6.90 px/mm → **27.8 × 59.1 mm** (gồm cả cổng USB-C nhô). Đánh dấu `confidence: image_measured` trong `dimensions.json`; khe CAD có dung sai +0.5 mm thay vì +0.3 mm cho riêng món này. **Đo lại bằng thước kẹp khi nhận hàng** rồi sửa đúng 2 số trong `dimensions.json` → chạy lại `build_all.py`.
- Chọn bản "chỉ board" của thegioiic (171.360đ) + camera cáp 75 mm (202.000đ) thay vì kit kèm camera 205.000đ của dientutuyetnga, vì kit dùng cáp ~21 mm — camera phải nằm trên đầu (gật được) còn board nằm trong thân, cáp ngắn không với tới.

### 4.5 Camera OV2640 — không có bản vẽ cơ khí
- Shop chỉ công bố: 1/4", FOV 66°, f/2.4, cáp 75 mm. Khối kính ước lượng **≈ 8 × 8 mm** từ ảnh sản phẩm ESP32-CAM trên nền lưới 1 cm của thegioiic (`research/shop_data/images/tgic_ov2640_75_25854.jpg`). Hốc CAD để 8.6 × 8.6, lỗ kính Ø7.2 có vát côn theo góc 66° để vỏ không che hình.

### 4.6 Ampli MAX98357
- Shop không ghi kích thước. Ảnh của icdayroi trùng 100% layout Adafruit #3006 (7 chân LRC/BCLK/DIN/GAIN/SD/GND/Vin, 2 lỗ bắt vít, cọc loa +/–). Lấy kích thước bản gốc **19.4 × 17.8 × 3.0 mm** từ trang Adafruit (datasheet của chính thiết kế đó).

### 4.7 Loa
- Chọn **SPK-204 Ø20 × 4.3 mm** (thegioiic, tồn 354) thay cho loa oval 2030 của dientutuyetnga vì loa oval có tồn hệ thống = 0 và Ø20 dễ làm lưới tản âm tròn trên đỉnh đầu.

### 4.8 Pin
- Mọi pin LiPo ở thegioiic đều hết hàng. Chọn **603450 1200 mAh (50 × 34 × 6)** của dientutuyetnga: vừa khít lòng đế 38 mm giữa hai motor, đủ ~60–90 phút hoạt động (ước tính ở `03`). Thay thế cùng shop: 523450 1000 mAh (dày 5.2 mm).

### 4.9 Cliff sensor dùng TCRT5000 trần + ADS1115 thay cho module TCRT5000 có LM393
- Module có LM393 chỉ cho ra ngưỡng số cố định → không làm được ngưỡng thích nghi như victor (`cliffSensorThreshold` tự hiệu chỉnh theo mặt bàn). Đọc analog 4 kênh qua ADS1115 (I2C, chung bus với camera SCCB/IMU/ToF) và bật/tắt LED IR bằng 1 transistor để trừ ánh sáng nền.

### 4.10 Ốc vít
- Dùng ốc lục giác M2 DIN912 vặn **tự ren vào lỗ mồi Ø1.7 mm** trên nhựa in (đủ chắc cho PLA/PETG, không cần đai ốc cấy). Đai ốc cấy M2 × 3 của thegioiic để tùy chọn vì shop không công bố đường kính ngoài — không đoán kích thước để vẽ lỗ.

### 4.11 Carrier PCB (GĐ4) — thay đổi so với BOM GĐ2
- **Bỏ** board đục lỗ 5×7 cm: mạch phân phối nguồn + cliff/IR nay nằm trên carrier 2 lớp (`pcb/v1/vector_mainboard`, 74.7 × 37.8 × 1.2 mm). Giá gia công **chưa có** (không shop nào trong 4 shop nhận làm PCB) → để "?" và không cộng vào tổng; file sản xuất ở `pcb/v1/export/gerber/`.
- **Linh kiện rời chuyển sang SMD trên carrier**: điện trở THT 1/4W → 0805 (cùng giá trị), tụ gốm 100nF → 0805, 1N5819 DO-41 → **SS14 SMA** (cùng đặc tính 40 V/1 A, chính là 1N5819 bản dán), P2N2222A TO-92 → **MMBT2222A SOT-23** (cùng chip 2N2222A, 40 V/0.6 A), tụ 100µF cho 3V3 → **tantal 100µF 6.3 V vỏ B** (cao 1.9 mm, dán mặt dưới carrier trong dải mép −y, không cần lỗ xuyên). Thêm LED đỏ 0805 báo nguồn.
- **Giữ ngoài board** (hàn tại tải, xem `OFF_BOARD` trong `pcb/v1/tools/gen_schematic.py`): 470µF ở ngõ ra 2 MT3608 (C2, C3) và 3 tụ 100µF tại 2 servo + MAX98357 (C4–C6). Chỉ C1 470µF (VM DRV8833) nằm trên carrier.
- **Đầu nối**: 5 đầu JST-SH 1.0 mm đứng (SPK 5P, CLIFF_L/R 6P, ADS 8P, HEAD_BUS 10P) + 2 đầu PH 2.0 mm đứng cho 2 motor. Dây SH 2 đầu 20 cm cắt đôi để có đuôi hàn vào module. **SH 10P đứng đang hết hàng** ở thegioiic lúc cào → phải hỏi shop/đặt trước; bản nằm ngang còn hàng nhưng khác footprint.
- **ESP32 hàn xuyên carrier** bằng hàng rào đực 2.54 mm (thân nhựa 2.5 mm chính là khe giữa 2 board trong CAD v2). Không dùng socket cái 8.5 mm vì CAD không chừa đủ chiều cao. Cắt chân thừa dưới carrier ≤ 1.5 mm để không đụng khay module.
- **Không có cổng TOUCH**: cảm biến chạm TTP223 đã bị bỏ khỏi dự án trước GĐ4, nên carrier không có đầu nối TOUCH.

## 5. Những gì KHÔNG có trong BOM (cố ý)
- Encoder, màn hình to hơn 1.54", micro, loa > 1 W: không cần cho tính cách tự trị, tốn chân/nguồn.
- Module LLM/voice: bị cấm theo workflow (robot 100% tự trị).
- Khung kim loại/acrylic: toàn bộ vỏ là nhựa in, định nghĩa trong `cad/`.
