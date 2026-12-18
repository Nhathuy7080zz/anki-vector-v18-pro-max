"""Nguồn sự thật duy nhất cho BOM: sinh docs/02_bom.csv và in bảng Markdown + tổng tiền.

Dữ liệu giá/tồn kho được cào ngày 2026-12-16 (xem research/shop_data/*.json và details/);
các dòng linh kiện carrier PCB của GĐ4 cào ngày 2026-12-17 (research/shop_data/s11_gd4_pcb.json).
Chạy:  python research/tools/make_bom.py
"""
import csv
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[2]

TG, ICD, DT, LK = "thegioiic.com", "icdayroi.com", "dientutuyetnga.com", "linhkienthuduc.com"

# (hạng mục, tên đúng như shop, shop, url, đơn giá, SL, tồn kho, điện áp/dòng, kích thước, ghi chú)
BOM = [
    # ---------------- Điều khiển / cảm biến ----------------
    ("MCU", "ESP32-S3 WROOM N16R8 CAM Mạch Phát Triển Wifi Bluetooth", TG,
     "https://www.thegioiic.com/esp32-s3-wroom-n16r8-cam-mach-phat-trien-wifi-bluetooth",
     171360, 1, "32", "5V vào (USB/pin 5V), LDO 3.3V on-board",
     "59.1 x 27.8 x 1.6 PCB (đo ảnh pinout, xem ghi chú)",
     "Bản chỉ board, không kèm camera. Thay thế: dientutuyetnga kit kèm OV2640 205.000đ (cáp camera ngắn ~21mm, không với tới đầu)."),
    ("Camera", "OV2640 Camera Góc 66 Độ Cho ESP32-CAM Dài 75mm", TG,
     "https://www.thegioiic.com/ov2640-camera-goc-66-do-cho-esp32-cam-dai-75mm",
     202000, 1, "18", "3.3V/1.2V từ board",
     "Khối kính ~8 x 8 x 6 (ước lượng ảnh lưới 1cm), cáp FPC 75mm",
     "Cáp 75mm bắt buộc để camera nằm ở đầu (gật) còn board nằm trong thân."),
    ("Màn hình", "Màn hình LCD SPI 1.54 inch 240x240 IC ST7789 TFT IPS", ICD,
     "https://icdayroi.com/man-hinh-lcd-spi-1-54-inch-240x240-ic-st7789-tft-ips",
     110000, 1, "Còn hàng", "3.3V, ~25mA (đèn nền)",
     "Module 43.79 x 32.11 x 5.33; panel 33.72 x 31.52 x 1.5; vùng hiển thị 27.72 x 27.72",
     "Có kích thước cơ khí đầy đủ nhất trong 4 shop. Thay: linhkienthuduc 1.3\" ST7789 93.000đ (AA 23.4x23.4)."),
    ("IMU 6 trục", "Cảm biến gyroscope 6 trục GY-BMI160", ICD,
     "https://icdayroi.com/cam-bien-gyroscope-6-truc-gy-bmi160",
     45000, 1, "Còn hàng", "3–5V, I2C 0x68/0x69", "18 x 13",
     "Thay: GY-521 MPU6050 (dientutuyetnga 58.000đ) – không có kích thước trên shop."),
    ("ToF trước", "VL53L0X Cảm Biến Khoảng Cách TOF Laser Radar GY-530", DT,
     "https://dientutuyetnga.com/products/vl53l0x-cam-bien-khoang-cach-tof-laser-radar-gy-530",
     35000, 1, "Còn hàng (web cho đặt)", "2.8–5V, 20mA, I2C 0x29", "13.3 x 10.5",
     "Thay: icdayroi cùng module 45.000đ; thegioiic 44.460đ (tồn 75)."),
    ("Chống rơi (cliff)", "TCRT5000 Cảm Biến Hồng Ngoại Phản Xạ", TG,
     "https://www.thegioiic.com/tcrt5000-cam-bien-hong-ngoai-phan-xa",
     4560, 4, "401", "LED IR 20mA (Vf~1.25V)", "10.2 x 5.8 x 7.0 (datasheet TCRT5000)",
     "Dùng cảm biến trần (không mạch so sánh) để đọc analog qua ADS1115 + bù ánh sáng nền."),
    ("ADC cho cliff", "ADS1115 Mạch Chuyển Đổi ADC", LK,
     "https://linhkienthuduc.com/san-pham/ads1115-mach-chuyen-doi-adc/",
     70000, 1, "Còn 17", "2–5.5V, I2C 0x48", "28 x 18",
     "Hết GPIO analog vì camera DVP chiếm 14 chân -> 4 cliff đi qua I2C. Thay: dientutuyetnga 65.000đ (28x18)."),
    ("Âm thanh – ampli", "Mạch khuếch đại âm thanh MAX98357 I2S Class D", ICD,
     "https://icdayroi.com/mach-khuech-dai-am-thanh-max98357-i2s-class-d",
     75000, 1, "Còn hàng", "2.5–5.5V, đỉnh ~0.35A @8Ω", "19.4 x 17.8 x 3.0 (layout Adafruit #3006)",
     "Ảnh shop xác nhận layout bản Adafruit. Rẻ hơn: thegioiic 49.020đ (tồn 6, shop không mô tả)."),
    ("Âm thanh – loa", "SPK-204 Loa 8 Ohm 1W 20mm", TG,
     "https://www.thegioiic.com/spk-204-loa-8-ohm-1w-20mm",
     6840, 1, "354", "8Ω, 0.8W định mức / 1W max", "Ø20 x 4.3",
     "Thay: dientutuyetnga loa oval 2030 8R 1W 10.000đ (20x30x5) – tồn hệ thống = 0."),
    # ---------------- Chuyển động ----------------
    ("Động cơ bánh xích", "GA12-N20 Động Cơ Giảm Tốc 6VDC, 100 rpm, Trục 3mm", TG,
     "https://www.thegioiic.com/ga12-n20-dong-co-giam-toc-6vdc-100-rpm-truc-3mm",
     67260, 2, "98", "3–12V (chạy trực tiếp VBAT 3.0–4.2V)", "24.3 x 12 x 10 + trục D3 x 10",
     "Không encoder: hết GPIO (xem 03). Nhanh hơn: dientutuyetnga 6V 200rpm 65.000đ (shop không quản lý tồn)."),
    ("Driver động cơ", "Mạch điều khiển động cơ DC DRV8833", ICD,
     "https://icdayroi.com/mach-dieu-khien-dong-co-dc-drv8833",
     14000, 1, "Còn hàng", "VM 2.7–10.8V, 1.5A/kênh", "18.5 x 16",
     "Bắt buộc kéo xuống nSLEEP (10k) để motor không giật lúc boot."),
    ("Servo nâng tay + gật đầu", "SG90 Động Cơ Servo 180 Độ, 1.2-2.4 Kg.cm, 4.8 → 6V", TG,
     "https://www.thegioiic.com/sg90-dong-co-servo-180-do-1-2-2-4-kg-cm-4-8-6v",
     29640, 2, "476", "4.8–6V, chạy ~0.2A, kẹt ~0.65A", "22.5 x 11.8 x 22.7 thân; tai 32.2",
     "Thay kim loại: dientutuyetnga MG90S 58.000đ (22.8x12.2x28.5) nếu tay nâng bị trượt bánh răng."),
    ("Xích", "Tự in: mắt xích PLA/PETG + chốt bằng sợi nhựa 1.75mm", "(in 3D)", "-",
     0, 1, "-", "-", "32 mắt/bên, bước 6.180, rộng 12",
     "Cả 4 shop KHÔNG có bộ xích mini cho N20 (chỉ có xích xe tăng 20-30cm). Giải thích ở 02_bom.md."),
    # ---------------- Nguồn ----------------
    ("Pin", "Pin Lipo 1200mAh 603450", DT,
     "https://dientutuyetnga.com/products/pin-lipo-1200mah-603450",
     77000, 1, "Còn hàng (web cho đặt)", "1S 3.7V 1200mAh", "50 x 34 x 6",
     "Pin LiPo ở thegioiic đều hết hàng. Thay: dientutuyetnga 523450 1000mAh 70.000đ (50x34x5.2)."),
    ("Sạc + bảo vệ", "Mạch sạc bảo vệ pin lithium TP4056 1A cổng TYPE-C", ICD,
     "https://icdayroi.com/mach-sac-bao-ve-pin-lithium-tp4056-1a-cong-type-c",
     10000, 1, "Còn hàng", "Vào 4.5–5.5V, sạc 1A, có DW01 bảo vệ", "25 x 19 x 10 (theo shop)",
     "Thay: dientutuyetnga TP4056 TypeC 6.000đ (26x17)."),
    ("Boost 5V (x2 rail)", "MT3608 Mạch Tăng Áp Mini 2A", TG,
     "https://www.thegioiic.com/mt3608-mach-tang-ap-mini-2a",
     11400, 2, "111", "Vào 2–24V, chỉnh ra 5.0V", "36 x 17 x 7",
     "1 con cho 5V_ACT (servo + ampli), 1 con cho 5V_LOGIC (ESP32). Motor KHÔNG đi qua boost."),
    ("Công tắc nguồn", "SS-12D06G5 Công Tắc Trượt 3 Chân Xuyên Lỗ ON-ON Chỉnh Ngang 1P2T 2A", TG,
     "https://www.thegioiic.com/ss-12d06g5-cong-tac-truot-3-chan-xuyen-lo-on-on-chinh-ngang-1p2t-2a",
     3420, 1, "935", "2A", "13 x 6.6 x 5 (+cần gạt)", ""),
    ("Diode chống dội ngược", "SS14 SMA Diode Schottky 1A 1N5819", TG,
     "https://www.thegioiic.com/ss14-sma-diode-schottky-1a-1n5819",
     342, 2, "16676", "40V 1A", "SMA (DO-214AC)",
     "D1 trên carrier: +5V_LOGIC -> chân 5V board, chặn USB nạp code chạy ngược vào boost. 1 dự phòng. (GĐ4: thay 1N5819 DO-41 xuyên lỗ.)"),
    ("Tụ bulk", "Tụ Hóa 470uF 16V 8x12.5mm Xuyên Lỗ", TG,
     "https://www.thegioiic.com/tu-hoa-470uf-16v-8x12-5mm-xuyen-lo",
     912, 3, "3177", "16V", "Ø8 x 12.5",
     "C1 trên carrier (+VBAT = VM DRV8833, mặt dưới). C2/C3 hàn song song ngõ ra MT3608#1 (5V_ACT) / #2 (5V_LOGIC)."),
    ("Tụ lọc", "Tụ Hóa 100uF 16V 5x11mm Xuyên Lỗ", TG,
     "https://www.thegioiic.com/tu-hoa-100uf-16v-5x11mm-xuyen-lo",
     513, 3, "7782", "16V", "Ø5 x 11",
     "Hàn ngoài carrier: C4 servo nâng, C5 servo đầu, C6 Vin MAX98357. (GĐ4: tụ 3V3 chuyển sang tantal SMD trên carrier.)"),
    ("Tụ 3V3 (carrier)", "Tụ Tantalum 100uF 6.3V 1411 TAJB107K006RNJ", TG,
     "https://www.thegioiic.com/tu-tantalum-100uf-6-3v-1411-tajb107k006rnj",
     6473, 1, "63", "6.3V (rail 3.3V)", "EIA 3528-21 (vỏ B)",
     "C7 trên carrier, sát chân 3V3 của ESP32. Thay: TAJB107M010RNJ 10V cùng vỏ, 7.300đ (tồn 1511)."),
    ("Tụ gốm SMD (carrier)", "Tụ Gốm 0805 100nF (0.1uF) 50V", TG,
     "https://www.thegioiic.com/tu-gom-0805-100nf-0-1uf-50v",
     217, 10, "249217", "50V", "0805",
     "C8–C13: decoupling VM, 3V3, 5V, cảm biến, chia áp VBAT. 4 dự phòng."),
    ("Tụ gốm", "Tụ Gốm Tròn 100nF (0.1uF) 50V", TG,
     "https://www.thegioiic.com/tu-gom-tron-100nf-0-1uf-50v",
     144, 10, "22285", "50V", "~5 x 3", "Hàn thẳng 2 cực mỗi motor N20 (chống nhiễu chổi than)."),
    ("Điện trở LED IR", "Điện Trở 180 Ohm 0805 1%", TG,
     "https://www.thegioiic.com/dien-tro-180-ohm-0805-1-",
     95, 10, "3606", "0805 (0.125W)", "0805",
     "R15–R18 trên carrier: (5V-1.25-0.2)/180 ≈ 20mA mỗi LED IR (P ≈ 72mW < 125mW)."),
    ("Điện trở kéo", "Điện Trở 10 KOhm 0805 1%", TG,
     "https://www.thegioiic.com/dien-tro-10-kohm-0805-1-",
     95, 20, "76744", "0805", "0805",
     "14 con trên carrier: pull-up I2C x2, kéo xuống IN DRV x4, servo x2, base Q1, nSLEEP, tải phototransistor x4."),
    ("Điện trở chia áp", "Điện Trở 100 KOhm 0805 1%", TG,
     "https://www.thegioiic.com/dien-tro-100-kohm-0805-1-",
     95, 10, "14476", "0805", "0805", "R2/R3 trên carrier: chia đôi VBAT -> GPIO1."),
    ("Điện trở base / LED", "Điện Trở 1 KOhm 0805 1%", TG,
     "https://www.thegioiic.com/dien-tro-1-kohm-0805-1-",
     95, 10, "27390", "0805", "0805", "R12 base Q1, R1 LED nguồn."),
    ("LED báo nguồn", "LED Đỏ 0805 Dán SMD Trong Suốt", TG,
     "https://www.thegioiic.com/led-do-0805-dan-smd-trong-suot",
     262, 2, "43207", "Vf ~2V", "0805", "D2 trên carrier (3V3 qua 1k ≈ 1.3mA). 1 dự phòng."),
    ("Transistor bật IR", "MMBT2222A 1P Transistor NPN 40V 0.6A 3 Chân SOT-23", TG,
     "https://www.thegioiic.com/mmbt2222a-1p-transistor-npn-40v-0-6a-3-chan-sot-23",
     456, 2, "5320", "40V 0.6A", "SOT-23",
     "Q1 trên carrier: low-side 4 LED IR (80mA) – bật/tắt để trừ ánh sáng nền. (GĐ4: thay P2N2222A TO-92.)"),
    # ---------------- Carrier PCB (GĐ4) ----------------
    ("PCB carrier", "Mạch in 2 lớp 1.2mm, 74.7 x 37.8 mm (pcb/v1/export/gerber)", "Gia công ngoài (vd JLCPCB)",
     "-", 0, 1, "-", "-", "74.7 x 37.8 x 1.2",
     "Không có ở 4 shop (chỉ bán linh kiện). Gerber + drill trong pcb/v1/export/gerber/."),
    ("Đầu nối carrier", "Đầu SH1.0mm 5 Chân Dán SMD Thẳng Đứng", TG,
     "https://www.thegioiic.com/dau-sh1-0mm-5-chan-dan-smd-thang-dung",
     1083, 1, "455", "1A/chân", "SH 1.0mm 5P đứng", "J10 SPK (MAX98357)."),
    ("Đầu nối carrier", "Đầu SH1.0mm 6 Chân Dán SMD Thẳng Đứng", TG,
     "https://www.thegioiic.com/dau-sh1-0mm-6-chan-dan-smd-thang-dung",
     1254, 2, "189", "1A/chân", "SH 1.0mm 6P đứng", "J13 CLIFF_L, J14 CLIFF_R."),
    ("Đầu nối carrier", "Đầu SH1.0mm 8 Chân Dán SMD Thẳng Đứng", TG,
     "https://www.thegioiic.com/dau-sh1-0mm-8-chan-dan-smd-thang-dung",
     1482, 1, "131", "1A/chân", "SH 1.0mm 8P đứng", "J11 ADS1115."),
    ("Đầu nối carrier", "Đầu SH1.0mm 10 Chân Dán SMD Thẳng Đứng", TG,
     "https://www.thegioiic.com/dau-sh1-0mm-10-chan-dan-smd-thang-dung",
     1824, 1, "0", "1A/chân", "SH 1.0mm 10P đứng",
     "J9 HEAD_BUS. HẾT HÀNG lúc cào: hỏi shop/đặt trước. Bản nằm ngang 10P còn 206 con (1.710đ) nhưng khác footprint – không thay được nếu chưa sửa PCB."),
    ("Dây SH (carrier)", "SH1.0mm Dây Bus 5 Pin Dài 20cm (2 đầu)", DT,
     "https://dientutuyetnga.com/products/sh1-0mm-day-bus-5-pin-dai-20cm-2-dau",
     3700, 1, "Không hiển thị", "-", "20 cm", "Cắt đôi: đầu cắm J10, đầu kia hàn vào MAX98357."),
    ("Dây SH (carrier)", "SH1.0mm Dây Bus 6 Pin Dài 20cm (2 đầu)", DT,
     "https://dientutuyetnga.com/products/sh1-0mm-day-bus-6-pin-dai-20cm-2-dau",
     4500, 1, "Không hiển thị", "-", "20 cm", "Cắt đôi: 2 dây 10 cm cho CLIFF_L và CLIFF_R, hàn vào TCRT5000."),
    ("Dây SH (carrier)", "SH1.0mm Dây Bus 8 Pin Dài 20cm (2 đầu)", DT,
     "https://dientutuyetnga.com/products/sh1-0mm-day-bus-8-pin-dai-20cm-2-dau",
     5500, 1, "Không hiển thị", "-", "20 cm", "Cắt đôi: đầu cắm J11, đầu kia hàn vào ADS1115."),
    ("Dây SH (carrier)", "SH1.0mm Dây Bus 10 Pin Dài 20cm (2 đầu)", DT,
     "https://dientutuyetnga.com/products/sh1-0mm-day-bus-10-pin-dai-20cm-2-dau",
     6500, 1, "Không hiển thị", "-", "20 cm",
     "HEAD_BUS: bó duy nhất qua khớp cổ (LCD + ToF + servo đầu). Đầu kia hàn vào LCD/VL53L0X/SG90."),
    ("Đầu nối motor", "Đầu PH2.0mm 2 Chân Thẳng Xuyên Lỗ", TG,
     "https://www.thegioiic.com/dau-ph2-0mm-2-chan-thang-xuyen-lo",
     182, 2, "2010", "2A", "PH 2.0mm 2P đứng", "J6 M_L, J7 M_R (mặt dưới carrier)."),
    ("Dây motor", "Cable PH2.0-2P 20CM", ICD,
     "https://icdayroi.com/cable-ph2-0-2p-20cm",
     1400, 2, "Không hiển thị", "-", "20 cm",
     "Đầu cái bấm sẵn: cắt ngắn, hàn vào motor N20. Thay: thegioiic vỏ PH2.0 cái 125đ + kim bấm 171đ (cần kìm bấm)."),
    ("Hàng rào đực", "Hàng Rào Đực Đơn 2.54mm 40 Chân 1 Hàng Cao 11.2mm Xuyên Lỗ Màu Đen", TG,
     "https://www.thegioiic.com/hang-rao-duc-don-2-54mm-40-chan-1-hang-cao-11-2mm-xuyen-lo-mau-den",
     798, 2, "8012", "-", "2.54mm, thân nhựa 2.5mm",
     "Bẻ 2x20 chân hàn ESP32 xuyên carrier (thân nhựa 2.5mm = khe giữa 2 board) + 3 chân J8 SRV_LIFT. Cắt chân thừa dưới carrier ≤ 1.5mm."),
    # ---------------- Cơ khí / dây ----------------
    ("Vít", "Ốc Lục Giác M2 x 6mm DIN912 304", TG,
     "https://www.thegioiic.com/oc-luc-giac-m2-x-6mm-din912-304",
     410, 20, "1890", "-", "M2 x 6, đầu Ø3.8 x 2",
     "Bắt module vào trụ tự ren Ø1.7 trên PLA; 3 con bắt carrier PCB (H1–H3) xuống trụ khay."),
    ("Vít", "Ốc Lục Giác HEX2 M2 x 8mm DIN912", TG,
     "https://www.thegioiic.com/oc-luc-giac-hex2-m2-x-8mm-din912",
     650, 10, "1880", "-", "M2 x 8", "4 vít góc từ đáy: đế → khay sàn → vấu thân."),
    ("Vít", "Ốc Lục Giác HEX2 M2 x 10mm DIN912", TG,
     "https://www.thegioiic.com/oc-luc-giac-hex2-m2-x-10mm-din912",
     650, 6, "1977", "-", "M2 x 10", "Chốt xoay phải của đầu (1 cái), còn lại dự phòng."),
    ("Đai ốc", "Đai Ốc M2 Inox 304", TG,
     "https://www.thegioiic.com/dai-oc-m2-inox-304",
     422, 10, "7576", "-", "M2, lục giác 4 x 1.6", "Dự phòng (CAD hiện dùng vít tự ren, không cần đai ốc)."),
    ("Đai ốc cấy (tùy chọn)", "Đai Ốc Cấy, Trụ Đồng M2 Cái-Cái Dài 3mm V2", TG,
     "https://www.thegioiic.com/dai-oc-cay-tru-dong-m2-cai-cai-dai-3mm-v2",
     467, 10, "2973", "-", "M2 x 3 (OD chưa công bố)", "Chỉ dùng nếu tháo lắp nhiều lần; khi đó khoan lại lỗ theo OD đo thực."),
    ("Dây tín hiệu", "26AWGx1 Dây Điện Silicon Chịu Nhiệt Siêu Mềm Màu Đen Loại Tốt", TG,
     "https://www.thegioiic.com/26awgx1-day-dien-silicon-chiu-nhiet-sieu-mem-mau-den-loai-tot",
     5928, 2, "1594", "-", "OD ~1.3", "Silicon mềm để luồn qua khớp gật đầu."),
    ("Dây tín hiệu", "26AWGx1 Dây Điện Silicon Chịu Nhiệt Siêu Mềm Màu Đỏ Loại Tốt", TG,
     "https://www.thegioiic.com/26awgx1-day-dien-silicon-chiu-nhiet-sieu-mem-mau-do-loai-tot",
     5928, 1, "326", "-", "OD ~1.3", ""),
    ("Dây nguồn", "22AWGx1 Dây Điện Silicon Chịu Nhiệt Siêu Mềm Màu Đỏ Loại Tốt", TG,
     "https://www.thegioiic.com/22awgx1-day-dien-silicon-chiu-nhiet-sieu-mem-mau-do-loai-tot",
     8550, 1, "838", "-", "OD ~1.7", "Pin -> TP4056 -> công tắc -> rail."),
    ("Co nhiệt", "Ống Co Nhiệt 2mm 600V", TG,
     "https://www.thegioiic.com/ong-co-nhiet-2mm-600v",
     1710, 1, "3903", "-", "Ø2", ""),
    ("Nhựa in", "Nhựa in 3D PLA 1.75mm", ICD,
     "https://icdayroi.com/nhua-in-3d-pla-1-75mm",
     249000, 1, "Còn hàng", "-", "cuộn 1kg", "Tùy chọn – bỏ qua nếu đã có nhựa. Robot dùng < 150g."),
]

OPTIONAL = {"Nhựa in", "Đai ốc cấy (tùy chọn)"}
OWNED = {"MCU", "Camera"}  # đã có sẵn: vẫn liệt kê, thành tiền = 0
PENDING = {"PCB carrier"}   # chưa có báo giá (ngoài 4 shop): liệt kê, không cộng vào tổng

HEADER = ["Hạng mục", "Tên linh kiện đúng như shop", "Cửa hàng", "URL trực tiếp", "Giá VNĐ",
          "SL", "Thành tiền VNĐ", "Tồn kho", "Điện áp/Dòng", "Kích thước DxRxC (mm)", "Ghi chú thay thế"]


def fmt(v: int) -> str:
    return f"{v:,}".replace(",", ".")


def main() -> None:
    rows, total, total_core = [], 0, 0
    per_shop: dict[str, int] = {}
    for cat, name, shop, url, price, qty, stock, volt, dim, note in BOM:
        line = 0 if cat in OWNED else price * qty
        if cat in OWNED:
            note = "ĐÃ CÓ SẴN – không tính tiền. " + note
        if cat in PENDING:
            note = "CHƯA CÓ BÁO GIÁ – không cộng vào tổng. " + note
        total += line
        if cat not in OPTIONAL:
            total_core += line
            per_shop[shop] = per_shop.get(shop, 0) + line
        rows.append([cat, name, shop, url, price, qty, line, stock, volt, dim, note])

    out = ROOT / "docs" / "02_bom.csv"
    with out.open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(HEADER)
        w.writerows(rows)
        w.writerow(["TỔNG (bắt buộc)", "", "", "", "", "", total_core, "", "", "", "chưa gồm phí ship"])
        w.writerow(["TỔNG (kể cả tùy chọn)", "", "", "", "", "", total, "", "", "", ""])

    print("| " + " | ".join(HEADER) + " |")
    print("|" + "---|" * len(HEADER))
    for r in rows:
        r2 = list(r)
        r2[3] = f"[link]({r[3]})" if r[3].startswith("http") else r[3]
        r2[4], r2[6] = (fmt(r[4]), fmt(r[6])) if r[0] not in PENDING else ("?", "?")
        print("| " + " | ".join(str(x) for x in r2) + " |")
    print(f"\nTOTAL_CORE={fmt(total_core)}  TOTAL_ALL={fmt(total)}")
    for s, v in sorted(per_shop.items(), key=lambda kv: -kv[1]):
        print(f"  {s}: {fmt(v)}")


if __name__ == "__main__":
    main()
