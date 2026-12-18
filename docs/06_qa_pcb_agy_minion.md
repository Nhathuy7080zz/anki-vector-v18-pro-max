# 06 – QA độc lập carrier mainboard PCB bằng agy-minion (GĐ4)

Tài liệu ghi lại cách kiểm tra, các điểm tự sửa trước QA và toàn bộ phản hồi của agy-minion cho carrier PCB `pcb/v1/vector_mainboard`.

GĐ4 chỉ làm mạch. Không có code firmware (C/C++/ESP-IDF/Arduino) nào được viết.

## Công cụ và cách làm

**KiCad và Konnect**
- KiCad 10.0.9.
- Konnect-EDA MCP chạy **file mode**. IPC API của KiCad chưa bật (`KiCad API not enabled`), nên không dùng IPC và cũng không dùng SWIG.
- Konnect dùng cho: tạo project, đặt luật / netclass ban đầu, ERC, DRC, snapshot PDF.

**Script dựng mạch (chỉ dựng ECAD, không phải firmware)**
- `pcb/v1/tools/gen_schematic.py`: schematic 4 sheet.
  - power
  - mcu
  - motion
  - sensors / head bus
- `pcb/v1/tools/gen_pcb.py`: outline theo `cad/dimensions.json`, đặt linh kiện, router và đổ đồng GND.
  - Router: PathFinder trên lưới 0.254 mm; GND được đàm phán chung với tín hiệu.
  - Sau route: nới rộng track nguồn, khâu via GND, nối đảo GND.
  - `ensure_project_rules()` ghi lại luật JLCPCB và netclass vào `.kicad_pro` mỗi lần chạy.
- `pcb/v1/tools/export_pcb.py`: xuất qua `kicad-cli`.
  - `pcb/v1/export/mainboard.step`
  - Gerber 9 lớp + khoan + job
  - SVG / PDF
  - ảnh 3D `pcb/v1/renders/pcb_3d_*.png`

**Trang review cho QA**
- `pcb/v1/tools/qa_page.py` sinh `pcb/v1/export/review.html`. Mọi số liệu đọc thẳng từ file thiết kế, không nhập tay:
  - ERC / DRC
  - bảng GPIO trích từ docs/03
  - ảnh schematic, ảnh PCB
  - bảng đo độ rộng track nguồn
  - vùng cấm anten
  - đối chiếu cơ khí với `dimensions.json` và kết quả va chạm CAD
  - silkscreen
  - danh sách linh kiện
- Trang được phục vụ cục bộ: `python -m http.server 8765 --bind 127.0.0.1` tại gốc dự án.
- agy-minion (`agy_browser_qa`, Edge headless, viewport desktop) chấm theo 6 hạng mục (a)–(f) của yêu cầu GĐ4.

## Trạng thái kiểm tra tự động (bản cuối)

| Hạng mục | Kết quả |
|---|---|
| ERC (Konnect `run_erc`, 4 sheet) | 0 lỗi, 0 cảnh báo (`pcb/v1/export/erc_report.json`) |
| DRC `kicad-cli --severity-all --schematic-parity` | 0 vi phạm, 0 chưa nối, 0 lệch schematic (`pcb/v1/export/drc_report.json`) |
| DRC Konnect `run_drc` (refill zone) | 0 lỗi, 0 cảnh báo, 0 chưa nối, 0 parity (`pcb/v1/export/drc_report_konnect.json`) |
| Board | 74.7 × 37.8 mm, 2 lớp, dày 1.2 mm. CAD x −41.2..33.5, \|y\| ≤ 18.9; z 19.7..20.9 |
| Luật (JLCPCB 2 lớp) | Clearance 0.2; track tối thiểu 0.2; via 0.6/0.3; lỗ–lỗ 0.25; đồng–mép 0.3 |
| Netclass | Default 0.25; `PWR_0.8mm` 0.8 (+VBAT, +5V_ACT, +5V_LOGIC, +5V_BOARD); `MOTOR_0.6mm` 0.6 (MOT_x_A/B); `PWR_3V3` 0.5 (+3V3_LOGIC) |
| Đoạn thắt 0.4 mm ngoài vùng cho phép | 0.0 mm trên mọi net nguồn (vùng cho phép xem mục "Tự soi" bên dưới) |
| Vùng cấm anten (CAD x 10..24, \|y\| ≤ 13.9) | 0 track, 0 via, 0 pad; zone GND bị cắt bởi keepout `ANTENNA_KEEPOUT` |
| Route | 1715 đoạn track, 171 via (GND 42, trong đó 17 via khâu). GND đổ đồng 2 mặt |
| CAD `checks.py` (toàn robot, có carrier) | **PASS**. 169 chi tiết, 0 lỗi. Static: 543 cặp, 0 va chạm. Quét gật đầu, quét tay nâng, lưới 195 tư thế: 0 va chạm. 7/7 STEP đọc lại khớp số solid và thể tích |
| CAD `carrier_fit.py` (42 khối của `mainboard.step`) | **PASS**, 0 mm³ giao. Khay module / thùng: tiếp xúc mặt (gối đỡ). Các khe nhỏ nhất: MT3608 logic 0.15, vỏ thân 0.19, DRV8833 0.40, motor L/R 0.60/0.68, BMI160 0.88, board ESP32 1.19 mm |

## Tự soi trước khi gửi QA (đã sửa)

| Phát hiện | Sửa |
|---|---|
| Silk khung U1 đè pad 20/40 | Khung silk bắt đầu tại x −22.86 |
| D1 báo `lib_footprint_mismatch` do làm tròn số | `sexp.py` ghi số với 10 chữ số thập phân, giữ nguyên số của thư viện |
| 18 đảo GND không nối: túi đồng ~0.25 mm bị track tín hiệu vây | GND được đàm phán chung với tín hiệu (ưu tiên thấp nhất), thêm rip-up cục bộ, xáo thứ tự và khôi phục trạng thái tốt nhất. Hội tụ 0 vi phạm. Thêm bước nối đảo GND |
| Via khâu GND rơi vào mảnh đồng không pad → KiCad xoá mảnh đó, via treo | Chỉ giữ via khâu nằm trong mảnh đồng thuộc nhóm có pad, ở cả 2 lớp |
| **Track nguồn bị thắt 0.4 mm dọc đường** (+VBAT có 21 mm hẹp, +3V3 có 5 mm hẹp xa pad). Router cho phép thắt ở bất kỳ đâu, chỉ phạt nhẹ | Chỉ cho thắt (1) trong bán kính 1.6 mm quanh pad / via của chính net và (2) khi băng qua 2 hàng chân ESP32 \|y\| = 12.7. Lý do (2): khe giữa 2 pad Ø1.6 bước 2.54 chỉ 0.94 mm < track + 2 × 0.2; hai đầu hàng là vùng cấm anten và mép board. Thêm bước nới rộng sau route, đo khoảng cách chính xác (không qua lưới). Kết quả: cột "hẹp chỗ khác" = 0 |
| Track 1.0 mm cho +VBAT/+5V_ACT không route được nếu không thắt | Rail nguồn đặt 0.8 mm, nằm trong khoảng yêu cầu 0.8–1.2. Pha motor đặt 0.6 mm: dòng kẹt N20 ≤ 0.75 A/con (docs/03 §3, docs/02 §4), 1 oz lớp ngoài 0.6 mm chịu ~1.9 A ở +10 °C (IPC-2221). +VBAT bị DW01 ngắt ở ~3 A; 0.8 mm 1 oz ở 3 A nóng khoảng +20 °C, chỉ trong quá độ. Muốn dư thì đặt đồng 2 oz ở JLCPCB |
| Model 3D C1 chỉ cao 8.09 mm, trong khi BOM là 8 × 12.5 mm | Phóng model theo z (12.6 / 8.09) để `carrier_fit` thấy đúng chiều cao |
| docs/03 ghi pull-up I2C 4.7k, schematic là 10k | Thống nhất 10k và ghi lý do (module thường đã có 10k → song song ~2.5k). Đo khi nhận hàng |
| ADS1115 dời lên khay trên đâm vỏ thân 5.3 mm³; khay nối dài tới x 8.5 đâm vỏ thân 10.8 mm³ (`checks.py` FAIL) | Khay trên lùi mép trước về x 6.5. ADS1115 đặt tại (−0.85, 0, 40.85). Bề dày dummy 4.0 mm vốn là ước lượng không có nguồn → 3.0 mm (PCB 1.6 + ADS1115 VSSOP-10 cao tối đa 1.1 mm theo datasheet TI + dư 0.3). Thử lùi ADS 1 mm thì đâm servo nâng 2.4 mm³ nên không dùng. Khe cuối: vỏ 0.33, MAX98357 0.45, servo nâng 0.75 mm. docs/03 §8 thêm mục đo lại bề dày ADS1115 |
| `checks.py` FAIL ở bước đọc lại STEP: `dummy_electronics` lệch 13.4 mm³ | Lỗi ở phép đối chiếu. Phía kỳ vọng dùng `Volume()` của cả compound carrier: các solid KiCad dùng chung mặt nên ra 3516.96. Phía đọc lại cộng từng solid: 3530.38. Sửa để hai phía cùng cộng theo từng solid |
| KiCad GUI đang mở project (PID 12336, mở lúc 07:23) ghi đè `vector_mainboard.kicad_pro` về mặc định 3 lần: mất netclass, clearance 0, mép 0.5 | Không đụng vào process của người dùng. `gen_pcb.py` thêm `ensure_project_rules()` ghi lại luật và netclass mỗi lần chạy. Mọi DRC ở bảng trên chạy ngay sau khi ghi lại luật |

## Lịch sử phản hồi agy-minion

### Lượt 0 – timeout (chưa có đánh giá)

- `agy_browser_qa` với url `http://127.0.0.1:8765/pcb/export/review.html` và checklist (a)–(f), timeout 900 s.
- Kết quả: `print_timeout` sau 14 phút 45 giây. agy đã đọc khoảng 317k token (trang có SVG và schematic lớn) nhưng chưa kịp trả báo cáo. Không có `permission_notices` / `denied_actions`.
- Xử lý: gọi lại với timeout 1800 s, kèm hướng dẫn đọc bảng bằng text, chỉ xem ảnh bằng mắt và không phân tích mã nguồn SVG/PDF. Phạm vi kiểm tra giữ nguyên.

### Lượt 1 – FAIL (1 major, 4 minor; (a)–(f) đều PASS)

| Mục | Nhận định của agy-minion |
|---|---|
| (a) GPIO / strapping | PASS. GPIO35/36/37, 19/20, 43/44 không nối xuống carrier; GPIO0/3/45/46 được kéo đúng mức lúc boot; không có chân tranh chấp |
| (b) Nguồn | PASS. Motor chạy từ +VBAT qua DRV8833; +5V_ACT tách khỏi +5V_LOGIC → SS14 → 5V board → LDO 3V3; có bulk và decoupling |
| (c) Kết nối / cực tính | PASS. Một bộ pull-up 10k; UART0 không xuống carrier; I2S đúng hướng; cực tính PWR_IN, JST, C1/C7, D1/D2, Q1 đúng |
| (d) Layout | PASS. Vùng anten sạch; độ rộng đạt; tách vùng công suất |
| (e) Cơ khí | PASS. Outline / lỗ / tâm ESP khớp; CAD 0 giao; cổng USB-C và công tắc không bị che |
| (f) Silkscreen | PASS. Đủ nhãn, TOUCH không áp dụng |

**Major (hạ tầng trang, không phải thiết kế):** `/favicon.ico` 404 gây 1 lỗi console.

**Minor:**
1. Via GND khoan đè chữ `B+` cạnh J2 BOOST_ACT, đọc thành `3+`.
2. C1 470 µF cách VM của DRV8833 (J4) khoảng 45 mm. Đã có C8 100 nF sát J4.
3. Trên sch_1, nhãn `+5V_LOGIC` đè giá trị D1. C4/C5/C6 chưa ghi rõ là "ngoài carrier".
4. Chữ `SDA` / `SCL` dính nhau; `M_L` chạm viền silk J6.

**Sửa sau lượt 1:**

| Lỗi | Sửa |
|---|---|
| Major – favicon 404 | Trang review thêm `<link rel='icon' href='data:,'>` |
| Minor 1 – `B+` đọc thành `3+` | Sửa dù agy xếp minor: đây là nhãn ngõ vào pin, đọc nhầm thành 3V3 có thể gây đấu sai. Via đó thuộc đường route GND, nên không dời via mà dời nhãn. `gen_pcb.label_pos()` dịch nhãn **theo chiều ngang** (song song hàng pad) tối đa 0.6 mm tới chỗ hộp chữ không chạm via và không chạm nhãn khác. Lần thử đầu cho dịch cả theo chiều dọc thì tạo 5 lỗi `silk_overlap` / `silk_over_copper`, nên đã bỏ. Kết quả: `B+` −0.6, `5A` −0.3, `SLP` +0.3, `SDA` +0.3 (tách luôn `SDA` / `SCL`), `-` của PWR_IN −0.3. DRC 0/0/0 |
| Minor 2, 3, 4 (phần M_L) | Không sửa (minor). Xem "Minor còn lại" |

### Lượt 2 – **PASS** (0 critical, 0 major, 0 lỗi console)

- (a)–(f): PASS, kèm bằng chứng số liệu và ảnh tương tự lượt 1. agy đọc thêm sch_2 để xác nhận các điện trở kéo: R10 (GPIO3), R11 (GPIO46), R12 1k + R13 10k (GPIO45).
- Điểm sửa sau lượt 1: (1) không còn lỗi console hay 404; (2) `B+` không còn bị via đè, đọc rõ; (3) `SDA` / `SCL` đã tách: đều PASS.
- 11/11 request HTTP 200, không tràn ngang, 10/10 ảnh tải được.

**Minor còn lại (chấp nhận, không bắt buộc sửa):**
1. C1 xa J4 khoảng 45 mm. Đây là chỗ duy nhất đủ cao cho tụ đứng Ø8 × 12.5 (mũi trước carrier, trên vùng anten không có đồng). Gần J4 đã có C8 100 nF, và module DRV8833 thường có sẵn tụ trên VM. Khi chạy thử nên đo gợn +VBAT tại J4 lúc motor kẹt; nếu cần thì hàn thêm tụ ngay chân VM của module.
2. Chữ `M_L` chạm mép viền silk J6. Không chạm pad; DRC silk không báo.
3. Trên sch_1, nhãn D1 hơi đè nhãn `+5V_LOGIC`. Chỉ là ảnh schematic, ERC = 0.
4. Bảng GPIO trên trang review hiện nguyên dấu `**` của Markdown. Chỉ là trình bày trang review.

## Tổng hợp

| Lượt | Kết luận | Critical | Major | Minor |
|---|---|---:|---:|---:|
| 0 | timeout `print_timeout` (chưa có đánh giá) | – | – | – |
| 1 | FAIL | 0 | 1 (favicon) | 4 |
| 2 | **PASS** | 0 | 0 | 4 |

## Việc cần làm khi nhận hàng / đặt mạch

- Đo lại khoảng cách 2 hàng chân ESP32 (25.4?) và vị trí chân #1 trước khi đặt mạch (docs/03 §8 mục 6).
- ESP32 hàn **xuyên carrier** bằng chính 2 hàng header đực của board. Cắt chân thừa dưới carrier ≤ 1.5 mm vì chân không có trong `mainboard.step`.
- Đo bề dày ADS1115 (docs/03 §8 mục 7).
- Đo điện trở SDA–3V3 khi đã cắm đủ module. Nếu > 5k thì đổi R4/R5 sang 4.7k.
- JST-SH 10P đứng (J9 HEAD_BUS) đang hết hàng ở thegioiic lúc cào giá; PCB carrier chưa có báo giá (docs/02 §4.11).
