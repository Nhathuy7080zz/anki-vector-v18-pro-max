# 05 – QA độc lập bằng agy-minion (thiết kế lại v2 "chibi")

Tài liệu ghi lại toàn bộ lịch sử phản hồi QA và các điểm đã sửa cho bản thiết kế lại v2 (thay cho bản "xe tăng" v1).

## Cách chạy QA

- `cad/src/qa_gallery.py` sinh trang `cad/renders/qa_gallery.html`. Trang gồm:
  - 13 ảnh render;
  - bảng kết quả `checks.json`;
  - trích `dimensions.json`.
- Trang được phục vụ cục bộ qua `python -m http.server 8765` tại `cad/renders/`.
- agy-minion (`agy_browser_qa`, Edge headless) mở trang, soi trực tiếp từng ảnh và chấm theo 5 hạng mục (a)–(e) của yêu cầu.

## Trạng thái kiểm tra tự động trước QA (checks.py, bản build cuối)

| Hạng mục | Kết quả |
|---|---|
| Hình học | 169 chi tiết, 0 lỗi; chi tiết in = 1 solid |
| Vỏ thân lồi ra ngoài khối bao (trừ cột cổ) | 0.0 mm³ |
| Đâm xuyên tĩnh | 564 cặp, 0 va chạm |
| Quét gật đầu −22…+35° (bước 2.5°) | 0 va chạm; khe hở đầu–thân nhỏ nhất 0.5 mm (khe trượt cột cổ) |
| Quét tay nâng 0…70° | 0 va chạm; khe hở nhỏ nhất: thân 0.2 mm (chốt D6 trong lỗ D6.4), đầu 3.2 mm, xích 3.49 mm |
| Lưới tay nâng × gật đầu (5°) | 195 tư thế, 0 va chạm, khe hở nhỏ nhất 3.1 mm |
| Đọc lại STEP | 7/7 file khớp số solid và thể tích, tất cả valid |

## Tự soi ảnh trước khi gửi QA (đã sửa)

| Phát hiện | Sửa |
|---|---|
| Sừng servo nâng không quét đủ 70° trong lưng: chạm khay trên và góc bo nóc | Đưa sừng ra ngoài vách thân, giấu trong bầu vai (shroud) liền tay nâng. Tay nâng dời ra y = 34.2–37.2, ra ngoài dải xích |
| Khe cột cổ lộ servo đầu (xanh) qua khe hở trên u lưng | Hạ góc thân cột cổ 205° → 215°: khe nằm dưới mép u lưng / ở mặt đáy đầu |
| PCB tím ToF lộ qua cửa sổ | Cửa sổ ToF thu về 4.6 × 2.6 (ôm chip 4.4 × 2.4) ở cả vách đầu lẫn visor |
| Lỗ vít trục gật lộ ở hai bên đầu | Thêm nắp tròn `pivot_cap_L/R` |
| Mặt cắt loft cuối trùng lòng trong nên hở, lộ pin ở mặt trước u lưng | Lòng trong cắt tại x = 15 − 2.2, tạo vách trước |
| Cổng USB-C TP4056 lùi sâu, lộ PCB qua lỗ thô | TP4056 dời ra sau; lỗ ôm sát vỏ cổng (9.6 × 3.8); cổng lùi 0.6 mm sau mặt hốc |
| Sừng servo đầu quẹt thành trong đầu khi cúi −22…−15° (checks FAIL) | Đưa sừng vào dao quét khe cột cổ (phóng to 0.5 mm) → 0 va chạm |

## Lịch sử phản hồi agy-minion

### Lượt 0 – bị chặn quyền (chưa có đánh giá)

- Lệnh: `agy_browser_qa` với url `http://127.0.0.1:8765/qa_gallery.html` và checklist (a)–(e).
- Kết quả: `ok: false`, `permission_notices` / `denied_actions`: `execute_url` bị auto-deny trong chế độ headless. agy không mở được trang nên không có nhận xét nào.
- Xử lý: theo quy tắc, **không** tự nới quyền. Đã báo người dùng và chờ quyết định.
- Người dùng yêu cầu thêm đúng 1 dòng `"execute_url(http://127.0.0.1:8765/*)"` vào `permissions.allow` của `C:\Users\nhath\.gemini\antigravity-cli\settings.json` (không sửa gì khác).

### Lượt 1 – FAIL (2 major, 3 minor)

agy-minion đã mở đủ 13 ảnh (HTTP 200). Kết luận: **FAIL**. Tỉ lệ, động học, đóng gói và STEP đều tốt; lỗi nằm ở chỗ lộ linh kiện.

| Mục | Nhận định của agy-minion |
|---|---|
| (a) Dễ thương / tỉ lệ | PASS – đọc ra "pet chibi họ Anki Vector", không còn dáng xe tăng. Đầu chiếm ~45–50% khối nhìn trước, visor đen gần hết bề ngang, lưng mai rùa có dải vuốt, nhông trước 14T > sau 10T |
| (b) Lộ linh kiện | **FAIL** – xem 2 lỗi major bên dưới. Camera/ToF đối xứng ở 2 góc dưới visor, không lộ PCB; không lộ sừng servo; hốc cổng sau có vát mép |
| (c) Đóng gói / đường cáp | PASS – 0 va chạm tĩnh; cáp FPC đi qua lỗ đáy đầu (x 19–25) xuống khe deck sát trục gật, biên độ nhỏ |
| (d) Cơ khí / hướng gật | PASS – 4 tư thế cực hạn không va chạm; `pose_head_down` cúi xuống, `pose_head_up` ngửa lên, đúng quy ước |
| (e) In FDM / STEP | PASS – vỏ 2.2 mm; 7/7 file STEP đọc lại khớp solid, valid |

**Major:**
1. Vòm servo nâng màu xanh lộ ở khe giữa hub tay nâng trái (+Y) và vai thân (`top.png`, `rear.png`).
2. PCB xanh lá của ESP32 lộ quanh cổng USB-C dưới trong hốc sau (`rear.png`). Cổng nằm sâu khoảng 23 mm trong ống dẫn (`section_y0.png`), cáp USB-C có đầu to khó cắm tới.

**Minor (không bắt buộc sửa):**
- Viền PCB xanh dương mảnh quanh cổng TP4056.
- Lỗ vít M2 bên phải sau đầu để trống, nhìn thấy màu xanh lá bên trong.
- Khe hở FDM sát: tay nâng–thân 0.2 mm (khe chốt trong lỗ), đầu–thân 0.5 mm, kẹp LCD dày 0.6 mm, vách mái mỏng dưới dải vuốt.
- Cần support khi in tay nâng / tai cột cổ / ổ loa.
- Đường nối mặt cong mờ ở hông thân sau cổ.
- Ngoài ra trang tổng hợp báo `favicon.ico` 404. Đây là lỗi của trang tĩnh, không phải của thiết kế.

**Sửa sau lượt 1:**

| Lỗi | Sửa (CAD) |
|---|---|
| Major 1 – vòm servo xanh | Hub trái thêm **váy** (skirt) Ø14.4/Ø12.4 lún 1.0 mm vào **hốc** Ø15.0 trên vách thân, khe 0.3 mm. Nhìn vào khe chỉ thấy đáy hốc màu xám, vòm servo Ø11.8 nằm gọn trong váy |
| Major 2 – cổng USB ESP32 | **Lùi cả board ESP32 về sau 22.9 mm** (`pcb_rear_x` −17.6 → −40.5): mặt cổng USB-C nằm sau mặt hốc 0.5 mm, **bỏ ống dẫn**. Mỗi cổng có **bậc lõm** 12.95×7.1 (vừa đầu cáp chuẩn USB-IF 12.35×6.5) và **lỗ ôm vỏ cổng** 9.6×3.8, nên chỉ thấy kim loại. Hốc sau mở rộng đối xứng (y ±19.5) để lộ cả 2 cổng của board: COM và USB native |
| Đỡ board sau khi dời | Gối đỡ mép sau nối vách sau của thùng. Cột kẹp trên khay giữ nguyên ở x −16. Thêm 2 gân **chặn mép trước** treo từ trần deck để chịu lực cắm cáp. Bỏ cột trước trên thùng |
| Đường cáp FPC | Rãnh 12×8 mm dưới trần deck: chừa 1.2 mm phía trên module, trần còn dày 1.2 mm. Cáp từ lỗ đáy đầu xuống khe deck, đi trên module về đầu nối FPC ở x −12.4 |
| Minor TP4056 | Thêm bậc lõm cho đầu cáp như trên. TP dời y −13.5 → −12.7 để bậc nằm gọn trong hốc |
| favicon 404 | Trang tổng hợp thêm `<link rel="icon" href="data:,">` |
| Kiểm tra nhanh sau sửa | Static: 547 cặp, 0 va chạm; chi tiết in 1 solid |

### Lượt 2 – **PASS** (0 critical, 0 major)

- Kiểm tra tự động trước lượt 2: `checks.py` **PASS**.
  - 169 chi tiết, 0 lỗi; static 547 cặp, 0 va chạm.
  - Quét gật đầu, quét tay nâng, lưới 195 tư thế: 0 va chạm.
  - 7/7 file STEP hợp lệ.
- Hai lần gọi đầu bị agy cắt ở giới hạn cứng khoảng 14 phút 45 giây (`print_timeout`, chưa có kết luận). Lỗi nằm ở công cụ, không phải ở thiết kế.
- Lần gọi thứ ba thu hẹp phạm vi xuống 5 ảnh liên quan đến vùng đã sửa và bảng kiểm tra: `rear`, `top`, `iso_rear_right`, `section_y0`, `iso_front_left`. Các mục (a), (c), (d), (e) đã PASS ở lượt 1 và không bị ảnh hưởng.

**Kết luận của agy-minion:** OVERALL VERDICT **PASS**.
- Major 1 đã sửa: không còn thấy servo xanh ở `rear`, `top`, `iso_rear_right`, `iso_front_left`. Váy hub ngồi gọn trong hốc vách.
- Major 2 đã sửa: hốc sau rộng, đối xứng, gồm 2 cổng ESP32, 1 cổng TP4056 và công tắc. Cổng nông, viền gọn. `section_y0` xác nhận board đã lùi về sau, không còn ống dẫn, đóng gói hợp lý.
- Bảng kiểm tra: tất cả 0 va chạm, 7 STEP hợp lệ.
- Vẫn đọc ra "pet chibi kiểu Anki Vector" (không thoái lui).

**Minor còn lại (đã chấp nhận, không bắt buộc sửa):**
1. Viền hở in 0.3 mm quanh 3 cổng USB-C: thấy một đường chỉ mảnh màu PCB. Đây là dung sai lắp 0.25–0.35 mm theo yêu cầu.
2. Lỗ vít M2 bên phải nắp lưng đầu trống, nhìn thấy màu xanh bên trong; vít lắp vào sẽ lấp kín.

## Tổng hợp

| Lượt | Kết luận | Critical | Major | Minor |
|---|---|---:|---:|---:|
| 0 | bị chặn quyền `execute_url` | – | – | – |
| 1 | FAIL | 0 | 2 | 5 |
| 2 | **PASS** | 0 | 0 | 2 |
