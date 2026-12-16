# PROJECT_WORKFLOW.md — Dự án Desktop Companion Robot (Hướng Anki Vector)

## 0. Ràng buộc cứng (Hard Constraints)
- **PHẠM VI GIAI ĐOẠN NÀY:** Nghiên cứu repo tham khảo -> Chốt kiến trúc & danh sách linh kiện (BOM) từ đúng 4 cửa hàng chỉ định -> Trích xuất kích thước cơ khí -> Viết code dựng 3D khung vỏ/cơ cấu xuất `.step` cho Autodesk Fusion.
- **CẤM VIẾT CODE FIRMWARE:** Tuyệt đối KHÔNG viết code C/C++/ESP-IDF/Arduino/Verilog điều khiển robot ở giai đoạn này. Chỉ được phép viết script phục vụ cào dữ liệu (nếu cần) và script Python dựng hình CAD 3D.
- **Độ trung thực dữ liệu:** Mọi linh kiện trong BOM phải có URL sống, giá thực tế, tình trạng còn hàng và thông số kích thước xác thực từ trang sản phẩm hoặc datasheet. Không bịa URL, không tự đoán kích thước linh kiện nếu chưa đối chiếu.
- **Nền tảng cốt lõi:** Vi điều khiển chính là **ESP32-S3** (ưu tiên bản 16MB Flash / 8MB PSRAM). Không làm trợ lý giọng nói LLM kiểu loa thông minh; tập trung 100% vào tính cách năng động tự chủ (mắt thủ tục mượt, di chuyển bánh xích/xe mini, tay nâng/gật đầu, né mép bàn, né vật cản, tương tác vuốt ve/nhấc bổng, âm thanh bíp biểu cảm).

---

## Giai đoạn 1: Cào & Phân tích kho tri thức GitHub
**Mục tiêu:** Đọc mã nguồn, sơ đồ mạch, tài liệu và file cơ khí của toàn bộ danh sách repo dưới đây. Không đọc lướt README — phải kiểm tra cấu trúc thư mục, file pinout, file cảm biến, kiến trúc hành vi và cơ cấu cơ khí.

### Danh sách Repo bắt buộc nghiên cứu
1. **Kiến trúc tính cách & hành vi cốt lõi:**
   - `https://github.com/kercre123/victor` (soi `animProcess`, phân lớp hành vi, chuyển trạng thái cảm xúc)
   - `https://github.com/zayfod/pycozmo` (soi `procedural_face.py`, `procedural_face_expressions.py`, cliff sensor, IMU, cơ cấu lift)
2. **Hệ thống mắt biểu cảm thủ tục (không dùng GIF):**
   - `https://github.com/ElroyChenWI/esp32-robot-eyes`
   - `https://github.com/playfultechnology/esp32-eyes`
   - `https://github.com/jagsme/esp_32_eyes`
   - `https://github.com/FluxGarage/RoboEyes`
3. **Phần cứng, nguồn, cảm biến & cơ khí 3D:**
   - `https://github.com/entireio/marvin`
   - `https://github.com/jeevan9s/penguin-bot`
   - `https://github.com/solitary-dev-50/tongdou`
   - `https://github.com/hermanumrao/ESP32_deskbot`
   - `https://github.com/espressif2022/esp_sparkbot`
   - `https://github.com/peng-zhihui/ElectronBot`
   - `https://github.com/nazirlouis/digit`

### Sản phẩm đầu ra Giai đoạn 1
- `docs/01_repo_analysis.md`: Tóm tắt chi tiết từng repo (lấy được gì, bỏ gì), phân tích cách tạo tính cách năng động (hệ thống chỉ số nội tại, chuyển cảnh Vào-Lặp-Ra, đồng bộ Mắt + Chuyển động + Âm thanh) và rút ra kiến trúc cơ-điện tối ưu cho bản tự chế.

---

## Giai đoạn 2: Săn linh kiện & Chốt BOM từ 4 cửa hàng Việt Nam
**Mục tiêu:** Chọn đầy đủ linh kiện mua được ngay tại Việt Nam để lắp thành một con robot hoàn chỉnh, đồng bộ điện áp và kích thước gọn trong lòng bàn tay (nhắm tới kích thước tổng thể quanh mức 80–110 mm mỗi chiều kiểu Vector).

### Danh sách 4 cửa hàng được phép tìm kiếm (KHÔNG lấy nguồn ngoài 4 web này trừ khi báo cáo rõ món đó cả 4 shop đều tuyệt chủng)
1. `https://www.thegioiic.com/`
2. `https://icdayroi.com/`
3. `https://dientutuyetnga.com/`
4. `https://linhkienthuduc.com/`

### Các nhóm linh kiện bắt buộc phải phủ đủ
1. **Não & Hiển thị:** ESP32-S3 N16R8 (module/board nhỏ gọn phù hợp nhét khung) + Màn hình LCD SPI màu (1.3"–1.69" IPS ST7789 hoặc màn vuông/chữ nhật hợp tỷ lệ mặt Vector).
2. **Thị giác & Giác quan:**
   - Camera (OV2640 hoặc OV5640 nếu tương thích board).
   - IMU 6 trục (MPU6050 / ICM-20948 / QMI8658...) để bắt trạng thái bị nhấc, nghiêng, va chạm.
   - Cảm biến chống rơi mép bàn (2–4 mắt hồng ngoại mini TCRT5000 dạng nhỏ / cảm biến vật cản IR dưới gầm).
   - Cảm biến đo khoảng cách phía trước (VL53L0X / VL53L1X hoặc ToF ma trận nếu shop có).
   - Cảm biến chạm điện dung (TTP223) gắn dưới đỉnh lưng/đầu để vuốt ve.
3. **Âm thanh biểu cảm:** Mạch khuếch đại I2S MAX98357A + loa mini 8Ω 1W–3W (đường kính 20–28mm hoặc loa hình chữ nhật nhỏ).
4. **Cơ cấu chuyển động:**
   - 2 động cơ giảm tốc mini N20 (ưu tiên bản có encoder nếu có, hoặc N20 thường tốc độ 100–300 RPM) + driver động cơ nhỏ (DRV8833 / TB6612FNG).
   - Bộ bánh xích mini (hoặc cặp bánh xe cao su + bánh dẫn hướng dễ kiếm trong 4 shop, ưu tiên bánh xích nếu có sẵn kit).
   - 1–2 micro servo (MG90S / SG90 nhông kim loại càng tốt) cho tay nâng (lift arm) và/hoặc gật đầu.
5. **Hệ thống nguồn & Kết nối (tách nguồn logic và động cơ):**
   - Pin LiPo 1S (3.7V) hoặc 2S (7.4V) dung lượng phù hợp kích thước thân.
   - Mạch sạc + bảo vệ pin (TP4056 / IP5306 / mạch sạc 2S Type-C) + mạch hạ/tăng áp ổn định 5V cho động cơ và 3.3V sạch cho ESP32-S3.
   - Công tắc nguồn trượt mini, ốc vít M2/M2.5, đồng trụ, dây nối, tụ lọc chống sụt áp.

### Sản phẩm đầu ra Giai đoạn 2
- `docs/02_bom.md` và `docs/02_bom.csv`: Bảng linh kiện chi tiết gồm `[Hạng mục | Tên linh kiện đúng như shop | Cửa hàng | URL trực tiếp | Giá VNĐ | Tồn kho | Điện áp/Dòng | Kích thước DxRxC (mm) | Ghi chú thay thế]`.
- `docs/03_hardware_architecture.md`: Sơ đồ khối nguồn, phân bổ chân GPIO trên ESP32-S3 (đảm bảo không xung đột SPI/I2C/I2S/PWM/Camera), ước tính dòng đỉnh và tổng chi phí.
- `cad/dimensions.json`: File JSON khóa cứng toàn bộ kích thước thực tế (mm), vị trí lỗ bắt vít, kích thước màn hình vùng hiển thị (active area), trục động cơ, kích thước pin và khoảng hở đi dây để script 3D đọc trực tiếp vào.

---

## Giai đoạn 3: Thiết kế 3D khung robot bằng Code (Xuất sang Autodesk Fusion)
**Mục tiêu:** Dùng Python CAD tham số (**CadQuery** hoặc **build123d** — bắt buộc là hệ B-Rep solid, CẤM dùng OpenSCAD/trimesh tạo lưới STL thô) để dựng toàn bộ khung vỏ, cụm cơ khí và xuất file **`.step`** sạch để import trực tiếp vào Autodesk Fusion.

### Yêu cầu kỹ thuật CAD bắt buộc
1. **Parametric 100%:** Đọc toàn bộ thông số từ `cad/dimensions.json`. Khi đổi kích thước pin hay màn hình trong JSON và chạy lại script, toàn bộ hốc gắn phải tự cập nhật theo.
2. **Thiết kế thân thiện với in 3D (FDM) & lắp ráp thật:**
   - Độ dày thành vỏ tối thiểu 2.0–2.4 mm.
   - Khe hở lắp ghép (clearance/tolerance): +0.25 mm đến +0.35 mm cho khe nhét linh kiện và khớp trượt; lỗ vít chuẩn M2/M2.5 (có tính sẵn kích thước cho ốc tự ren hoặc đai ốc/heat-set insert).
   - Chia cụm module rời để in không cần quá nhiều support và dễ tháo mở sửa mạch:
     1. `chassis_base.step`: Khung gầm chứa 2 động cơ N20, hốc pin, rãnh bắt 2–4 cảm biến chống rơi ở 4 góc/mép trước-sau, nắp gầm.
     2. `body_shell.step`: Thân trên có hốc cố định board ESP32-S3, driver động cơ, loa + lưới thoát âm, cổng USB-C hở ra ngoài để nạp code/sạc, công tắc nguồn và bề mặt mỏng dưới đỉnh cho cảm biến chạm TTP223.
     3. `head_housing.step`: Cụm đầu nghiêng tạo dáng Vector, mặt kính/viền giữ màn hình ST7789, lỗ ống kính camera thẳng trục, lỗ cảm biến ToF phía trước, khớp nối với servo gật đầu (nếu dùng).
     4. `lift_arm.step`: Cánh tay nâng 2 bên nối đồng trục qua servo nâng hạ, không cạ vào màn hình hay bánh xích khi quay hết hành trình.
     5. `drive_train.step`: Bánh chủ động, bánh bị động, khung đỡ bánh xích (hoặc cụm bánh xe).
     6. `dummy_electronics.step`: Các khối giả lập (placeholder solid) đúng kích thước thật của pin, ESP32-S3, màn hình, N20, servo, loa đặt đúng tọa độ lắp ráp để kiểm tra đâm xuyên.
     7. `full_assembly.step`: File lắp ráp tổng thể giữ nguyên cây thành phần (multi-body/sub-assembly) để mở trong Autodesk Fusion bật/tắt từng chi tiết.
3. **Kiểm định hình học tự động (Bắt buộc trước khi báo xong):**
   - Viết script kiểm tra giao cắt (boolean intersection check) giữa các khối linh kiện giả lập và vỏ nhựa -> thể tích giao cắt phải bằng `0` (trừ vùng cố định ốc).
   - Kiểm tra tầm quay của cánh tay nâng ở góc thấp nhất và cao nhất không va chạm đầu/thân/bánh.
   - Xuất ảnh render đa góc nhìn (`isometric`, `front`, `side`, `top`, `exploded` / `section_cut`) vào thư mục `cad/renders/` và tự kiểm tra trực quan để chắc chắn tỷ lệ đẹp, cân đối, đúng dáng Vector chứ không bị dị dạng.

### Sản phẩm đầu ra Giai đoạn 3
- Thư mục `cad/src/`: Mã nguồn Python (CadQuery/build123d) chia module sạch sẽ kèm `requirements.txt` và `build_all.py`.
- Thư mục `cad/export/step/`: Toàn bộ các file `.step` riêng lẻ + `full_assembly.step`.
- Thư mục `cad/renders/`: Ảnh render kiểm tra ngoại hình và mặt cắt bên trong.
- `docs/04_fusion_import_guide.md`: Hướng dẫn ngắn mở `full_assembly.step` trong Autodesk Fusion, danh sách thông số dung sai đã áp dụng và những vị trí cần đo lại bằng thước kẹp trước khi in 3D.

---

## Quy tắc dừng & Báo cáo (Checkpoint Gates)
- Sau mỗi giai đoạn (1, 2, 3), cập nhật trạng thái `[x]` vào checklist tiến độ.
- Nếu phát hiện linh kiện bị hết hàng ở cả 4 shop hoặc kích thước không đủ chỗ nhét vào thân robot, phải ghi rõ phương án thay thế trong báo cáo chứ không âm thầm bỏ qua.
- **KẾT THÚC TẠI CUỐI GIAI ĐOẠN 3.** Không tự ý chuyển sang viết firmware hay khởi tạo project ESP-IDF/PlatformIO.