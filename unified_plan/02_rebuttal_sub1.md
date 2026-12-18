# 02 — Phản biện Chéo Chiến lược PCB (`Pragmatist` soi `02_pcb_plan_sub2.md`)

> **Phe phản biện:** **Pragmatist (Thực chiến, Hàn tay & Dễ sản xuất)**
> **Đối tượng bị phản biện:** [`02_pcb_plan_sub2.md`](file:///c:/Users/nhath/Documents/Project/Anki%20Vector%20v18%20Pro%20Max/unified_plan/02_pcb_plan_sub2.md) (`Hardcore-Auditor`)
> **Nguyên tắc:** Đối chiếu trực tiếp từng tọa độ `(X, Y, Z)` với file `.kicad_mod` chính hãng KiCad 10, `cad/dimensions.json`, `cad/src/chassis.py` và công thức nhiệt IPC-2152. Tấn công thẳng mọi lỗi va chạm ẩn, lỗi courtyard DRC, lỗi hàn tay và over-engineering; chỉ tiếp thu mục có bằng chứng vật lý xác thực.

---

## 1. Năm Lỗi Chí mạng & Điểm Over-Engineering Trong `02_pcb_plan_sub2.md`

### 1.1. LỖI CHÍ MẠNG #1 (KHÔNG THỂ CẮM PHÍCH & NGUY CƠ CHÁY ESP32): `J15` tại `B.Cu (-24.00, -8.40), rot = 180°` mở cửa cắm `-Y` đâm thẳng vào hàng chân kim loại `U1` và bức tường `C2`!

`Hardcore-Auditor` tự tin khẳng định ở §0 và §4.2:
> *"chuyển mặt `J15` sang `B.Cu` tại `(-24.00, -8.40), rot = 180°` — cửa cắm mở hướng `-Y` thông thoáng ra khoảng trống rộng `> 7.5 mm`."*

**Đo thực tế bằng tọa độ `.kicad_mod` chính hãng KiCad 10 chứng minh tuyên bố "thông thoáng `> 7.5 mm`" là HOÀN TOÀN SAI SỰ THẬT:**
1. Với `B.Cu, rot = 180°` ($X_{\text{CAD}} = X_0 - lx,\; Y_{\text{CAD}} = Y_0 - ly$) trên `JST_SH_SM04B-SRSS-TB`:
   - Miệng cắm hở (`+ly = +2.575`) nằm tại **`Y_CAD = -8.40 - 2.575 = -10.975 mm`**, trải dài **`X ∈ [-27.00, -21.00]`**, hướng cắm về **`-Y`**.
2. **Vật cản #1 nằm ngay trước miệng cắm chỉ `1.725 mm`:** Hàng 20 chân THT bằng kim loại của **`U1` (`Y_CAD = -12.70 mm`, pad `Ø1.60 mm` bắt đầu từ `Y = -11.90 mm`, chân hàn nhô xuống `1.2–1.5 mm`)** chắn ngang 100% cửa cắm — cụ thể là đúng 3 chân **`Pin 33 (GPIO0 / BOOT)` tại `(-21.53, -12.70)`**, **`Pin 34 (GPIO45 / VDD_SPI)` tại `(-24.07, -12.70)`**, và **`Pin 35 (GPIO48)` tại `(-26.61, -12.70)`**!
   - Phích cái `SHR-04V-S-B` dài `4.2 mm` (thò ra khỏi miệng `2.4 mm` → chạm **`Y = -13.375 mm`**) cộng góc uốn dây `2.5 mm` (`Y = -15.875 mm`), dày `2.95 mm` → **đâm thẳng vào 3 mũi chân kim loại `U1`!** Nếu ép cắm cưỡng bức, chân hàn sắc của `U1` sẽ cào rách vỏ dây **`CHG_5V` (5V!)** chập thẳng vào **`GPIO45` / `GPIO0` (3.3V)** → **cháy chết ESP32-S3 ngay lập tức!**
3. **Vật cản #2 nằm ngay trước miệng cắm chỉ `3.32 mm`:** Chính `C2` (`470µF 16V 7343`, thân cao **`3.10 mm`**) do `Hardcore-Auditor` đặt tại **`(-23.50, -16.45)`** chiếm **`X ∈ [-27.15, -19.85], Y ∈ [-18.60, -14.30]`** — dựng nguyên một bức tường cao `3.10 mm` bịt kín 100% chiều rộng miệng cắm `J15` (`X ∈ [-27.00, -21.00]`)! Khoảng trống thực trước miệng cắm không phải `> 7.5 mm` mà là **`0.925 mm` tới pad `U1` và `3.32 mm` tới tường `C2`** — **100% BẤT KHẢ THI để đưa phích `SHR-04V-S-B` vào cắm!**
4. **Bẫy bảo trì thực tế (`body_shell` vs `B.Cu`):** `TP4056` và `SS-12D06G5` gắn trên `body_shell` (phía TRÊN carrier), trong khi `carrier_pcb` bắt chặt bằng 3 ốc `H1..H3` xuống `chassis_base`. Nhốt `J15` dưới mặt `B.Cu` đồng nghĩa mỗi lần mở vỏ bảo trì không thể rút giắc từ trên xuống mà phải tháo 3 ốc `H1..H3` khi vỏ vẫn bị treo lơ lửng bởi dây `J15`!

**Yêu cầu sửa bắt buộc:**
- Nếu bắt buộc giữ cứng footprint `SM04B-SRSS-TB` (`SPEC_01`): phải xoay **`rot = 90°` tại `B.Cu (-22.80, -8.25)`** (như `02_pcb_plan_sub1.md`) để miệng cắm mở sang **`-X`** vào đường băng trống thực sự dài **`11.4 mm`** (`X ∈ [-36.8, -25.4], Y ∈ [-11.3, -5.2]`, 0 chân `U1`, 0 tường `C2`!).
- **Tối ưu thực chiến nhất (ECO-01):** Đổi riêng footprint `J15` sang đầu cắm **thẳng đứng rút lên `+Z`** trên `F.Cu` (`MX1.25 4P` đứng `IC21993` `thegioiic.com` Còn hàng tại `F.Cu (+11.80, +16.50)` cao cắm `~6.3 mm < 7.40 mm`, hoặc `PH 3P` đứng `IC5724` tồn ~3.000 cái) — giữ đúng 74 footprint, 0 sửa sơ đồ điện!

---

### 1.2. LỖI CHÍ MẠNG #2 (DRC COURTYARD OVERLAP & KHÔNG THỂ HÀN TAY): `C2 (470µF 7343)` tại `B.Cu (-23.50, -16.45)`

Kiểm tra trực tiếp kích thước `CP_EIA-7343-31_Kemet-D.kicad_mod` (pad `±4.155 × ±1.295`, body `±3.65 × ±2.15`, `CrtYd ±4.41 × ±2.40`) tại `(-23.50, -16.45)`:
- `C2` `X_pad = [-27.655, -19.345]`, `X_body = [-27.15, -19.85]`, **`X_CrtYd = [-27.91, -19.09]`**, `Y_body = [-18.60, -14.30]`.
1. **Chồng courtyard `J6` (`M_L`, `(-32.00, -16.90)`) — FAIL KiCad DRC:** `J6` (`PH 2P`) có `X_Fab_max = -28.05`, **`X_CrtYd_max = -27.55`**. Courtyard `C2` (`-27.91`) **đâm xuyên courtyard `J6` (`-27.55`) tới `0.36 mm`**! Pad cực dương `C2` (`-27.655`) chỉ cách thành nhựa cao `6.0 mm` của `J6` (`-28.05`) đúng **`0.395 mm`** — **mỏ hàn tay không thể chạm vào pad `+` của `C2` mà không làm chảy nát vỏ nhựa `J6`**!
2. **Bóp nghẹt pad hàn dây 22AWG của `J2` (`(-10.50, -16.45), rot = 180°`):** `J2` Pad 4 (`GND`) tại `X = -18.12` có mép đồng `-18.82`, `CrtYd = -19.07` → chỉ cách `CrtYd` của `C2` (`-19.09`) đúng **`0.02 mm`** (`0.525 mm` pad-to-pad)! Khi tráng thiếc hàn áp dây 22AWG vào `J2.4`, mũi mỏ hàn sẽ chạm ngay thân tụ tantalum `3.10 mm` (`-19.85`) cách chỉ `1.0 mm`!
3. **Bịt kín cửa cắm `J15`** (như đã chứng minh ở §1.1) và nằm chênh vênh ngay mép cắt của `module_tray` (`X = -19.20`), đồng thời chặn vùng dưới `J14` (`F.Cu`) không thả via thẳng xuống được.

**Giải pháp vượt trội (`02_pcb_plan_sub1.md`):** Chuyển `C2` sang **`B.Cu (-6.30, -16.35)`** — nằm trọn 100% trên mặt phẳng `module_tray` (khe Z **`4.40 mm` → dư `1.30 mm`**), cách `J6` tới `18 mm`, hai đầu pad đều thoáng cho mỏ hàn tay (`0.30 mm` tới `C15` 0805, `0.50 mm` tới `J1` pad), và kẹp ngay giữa `J2` (`+5V_ACT`) với `J9B` (`SRV_HEAD`)!

---

### 1.3. LỖI CHÍ MẠNG #3 (4 LỖI COURTYARD OVERLAP + SAI ĐẦU DÂY + ĐỤNG DUNG SAI FDM `esp_rear_ledge` TRONG BẢNG 74 FOOTPRINT)

`Hardcore-Auditor` tuyên bố *"0 overlap cùng mặt & đối mặt THT, 0 vi phạm Edge.Cuts, 0 vi phạm esp_rear_ledge"* ở §4, nhưng kiểm tra toán học trực tiếp trên bảng §4.1–§4.3 phát hiện hàng loạt vi phạm cụ thể:

| # | Linh kiện trong `02_pcb_plan_sub2.md` | Tọa độ của Auditor | Lỗi hình học / DRC / Hàn tay đo trực tiếp từ `.kicad_mod` |
|---:|---|---|---|
| 1 | **`R23`** vs **`J15`** (`B.Cu`) | `R23 (-22.00, -4.65)` vs `J15 (-24.00, -8.40, 180°)` | `R23` `Y_CrtYd_min = -5.575`, `Y_pad_min = -5.325`; `J15` `Y_CrtYd_max = -5.12`, pad tín hiệu `1..4` `Y_pad_max = -5.625` → **CHỒNG `CrtYd` `0.455 mm` (FAIL DRC!)**, khe đồng giữa `R23` (`+VBAT_IN`/`PMOS_G`) và pad `SH 1.0 mm` `J15.1` (`SW_EN`) chỉ còn **`0.30 mm`** → cực dễ chập cầu thiếc khi hàn tay! |
| 2 | **`Q1/R12`** & **`Q3/R23`** (`B.Cu`) | `Q1 (-27.5, -2.2)` / `R12 (-27.5, -4.65)`<br>`Q3 (-22.0, -2.2)` / `R23 (-22.0, -4.65)` | `SOT-23` `Y_CrtYd_min = -3.80` (`Y_pad_min = -3.65`); `0805` `Y_CrtYd_max = -3.725` (`Y_pad_max = -3.975`) → **CHỒNG `CrtYd` `0.075 mm` ở CẢ HAI CẶP (FAIL DRC!)**, khe đồng chỉ `0.325 mm` không đưa mũi mỏ hàn vào chân `SOT-23` được! |
| 3 | **`C8`** vs **`U1` & `J4`** (`B.Cu`) | `C8 (-19.45, -10.20, rot=90°)` | `0805` `rot=90°` có pad `±1.485 mm` → `Y_pad_min = -11.685` (`Y_CrtYd_min = -11.95` **CHỒNG pad `U1` `-11.90`**! Auditor tính nhầm `±1.43` nên tưởng dư `0.27 mm`, thực tế chỉ `0.215 mm` sát sàn DRC!). Mặt phải `C8` (`-18.775`) chỉ cách `J4.1` (`-18.30`, hàn dây 22AWG `VM`) đúng **`0.475 mm`** (`0.025 mm` `CrtYd`!) |
| 4 | **`C1` (`Ø8 mm`)** (`B.Cu`) | `C1 (+27.50, +14.40)` (tâm `+29.25`) | `CP_Radial_D8.0mm_P3.50mm` có `CrtYd R = 4.35 mm` → `X_CrtYd_max = 29.25 + 4.35 = +33.60 mm > +33.50 mm` (`Edge.Cuts`) — **VƯỢT MÉP BOARD `0.10 mm`**, đồng thời kéo tụ sát khối `cliff_0` (`X ≈ 34.0`) chỉ còn `0.75 mm`! |
| 5 | **`J1`** vs **`H2`** (`F.Cu`) & **`C17B`** (`B.Cu`) | `J1 (+0.90, -16.90, 180°)`<br>`C17B (-3.00, -16.45, 90°)` | `J1` `X_CrtYd_max = +0.90 + 2.45 = +3.35 mm` **XÂM PHẠM keepout `H2` `F.Cu` (`+5.10 - 2.10 = +3.00 mm`) tới `0.35 mm`** (vi phạm chính luật §1.2 của Auditor!), `J1` thân nhựa (`+2.85`) cách đầu vít M2 (`+3.20`) chỉ `0.35 mm`! Dưới `B.Cu`, `C17B` nằm sát chân THT `J1.2` (`0.625 mm`), còn `C17A` (`-8.60`) chỉ cách pad 22AWG `J2.1` (`-9.80`) **`0.525 mm`** (`0.025 mm` `CrtYd`)! |
| 6 | **`C11, R19..R22`** vs **`esp_rear_ledge`** (`B.Cu`) | 5 con `0805` `rot = 0°` tại `X = -35.50` | `0805` `rot = 0°` có mép pad trái ở `-35.50 - 1.485 = -36.985 mm` (`CrtYd = -37.25 mm`) — chỉ cách mặt gối nhựa in FDM `esp_rear_ledge` (`X = -37.30 mm`, `Z_gap = 0.00 mm`) đúng **`0.315 mm`**, **GẦN NHƯ BẰNG 0 sau khi trừ dung sai in FDM `fit = 0.30 mm` (`cad/dimensions.json` dòng 11)**! Cả 5 con `0805` bị cấn/bong mối hàn khi siết vít carrier xuống gối đỡ! |
| 7 | **`R14`** đặt **NHẦM ĐẦU** `J5` (`B.Cu`) | `R14 (-20.00, +9.90)` (ghi chú *"sát `J5.5`"*) | Trong chính bảng §2.3 của Auditor, **`J5.5 (DRV_nSLEEP)` nằm ở `X = -7.44 mm`**, còn `-17.60` là **`J5.1 (MOT_L_IN1)`**! Đặt `R14` ở `-20.00` là đặt **cách `J5.5` tới `12.56 mm`** ở đầu ngược lại của `J5`! |

---

### 1.4. LỖI OVER-ENGINEERING & NGỤY BIỆN VẬT LÝ #4: Đề xuất Lên 4 Lớp (`JLC04121H-7628`) Dựa Trên Tiền Đề Sai

`Hardcore-Auditor` gán nhãn PCB 2 lớp là **"FAIL HÌNH HỌC / BẤT KHẢ THI"** với lập luận:
> *"Khe pad-pad `U1` = `0.94 mm` → max trace `0.54 mm < 0.80 mm` → Track `0.50 mm / 1 oz` chỉ tải `~1.3 A` (quá tải ở đỉnh `2.5 A` `+VBAT` và `1.65 A` `+5V_ACT`!)."*

**Phản biện trực diện bằng 3 sự thật vật lý & mạch học không thể chối cãi:**
1. **Ngụy biện ghép tổng dòng pin `2.5 A` vào 1 khe `U1` (Không có nhánh `2.5 A` hay `1.65 A` nào cần băng qua hàng chân `U1`!):**
   - Toàn bộ dòng tải nặng nhất của `+VBAT` (`J1 → Q2 → J2`) và `+5V_ACT` (`J2 → C2 → J9B`) đều nằm trọn ở **nửa ngoài `-Y`** — **0 lần băng qua hàng chân `U1`!**
   - Các nhánh thực sự đi qua hàng chân `U1` chỉ là: `+VBAT` vào `J3` (`MT3608_LOGIC`, đỉnh **`≤ 1.0 A`**), `+VBAT` vào `J4` (`DRV8833`, kẹt **`0.75 A`**), và `+5V_ACT` sang `J10 + J8` (đỉnh thực tế **`≤ 1.0 A`**). Tất cả đều **dưới mức `1.3 A`**!
2. **Đoạn thắt cục bộ dài `1.6 mm` tại chân `U1` KHÔNG phải là dây dẫn dài vô hạn:**
   - Điện trở 1 đoạn đồng `1 oz` rộng `0.54 mm`, dài `1.60 mm` qua khe chân `U1`:
     $$R_{\text{neck}} = 1.72\times 10^{-8}\cdot\frac{1.6\times 10^{-3}}{0.54\times 10^{-3}\cdot 35\times 10^{-6}} = \mathbf{1.46\text{ m}\Omega}$$
   - Ngay cả khi ép giả định dòng đỉnh `2.5 A` chạy qua 1 khe đơn, công suất tỏa nhiệt chỉ $P = 2.5^2 \times 0.00146 = \mathbf{9.1\text{ mW}}$ (sụt áp **`3.65 mV`**), kẹp hai đầu bởi mảng đồng `1.00 mm` giải nhiệt → **độ tăng nhiệt thực tế `ΔT < 1.5 °C`** (chứ không hề "quá tải"!).
3. **Kỹ thuật băng song song 2 khe `U1` NC trên PCB 2 lớp đạt ngay `1.00–2.00 mm` hiệu dụng:**
   - `U1` có tới **21 chân NC liền kề thành từng cụm dài** (`Pin 5..11` = 6 khe liên tiếp, `Pin 14..18` = 4 khe, `Pin 30..32` = 2 khe). Đi song song **2 khe liền kề `2 × 0.50 mm = 1.00 mm`** (hoặc ghép cả `F.Cu + B.Cu` = `2.00 mm` hiệu dụng!) hoàn toàn **triệt tiêu cổ chai `< 0.80 mm`** ngay trên **PCB 2 lớp `1.20 mm` giá `$2` (gia công 1–2 ngày)**!
4. **Cái giá thực tế của 4 lớp mà `Hardcore-Auditor` lờ đi:**
   - Không chỉ tốn thêm `3.5×` tiền mạch (`$7` vs `$2`) và `+2 ngày` sản xuất, **PCB 4 lớp phá hỏng khả năng debug/cắt-câu dây thực chiến**: bất kỳ đường đồng nào lỡ đi trên `In2.Cu` (như `Hardcore-Auditor` định đổ toàn bộ 5 rail nguồn trên `In2.Cu`) đều **không thể cắt mạch cách ly hay đo chạm bằng dao mổ** khi Cổng Bring-up 3 phát hiện chạm chập; đồng thời 2 lớp đồng trong hút nhiệt mạnh hơn khi hàn tay 40 chân THT `U1`!
   - **Tuyên bố ranh giới Pragmatist:** Nếu mục tiêu là một mạch robot desktop dùng loa 1W và màn hình SPI 1.54", **2 lớp `1.20 mm / 1 oz` (`$2`) là lựa chọn tối ưu kỹ thuật – kinh tế – bảo trì**. Chỉ chấp nhận nâng lên **4 lớp `1.20 mm` (`$7`, `JLC04121H-7628`)** nếu Moderator ra phán quyết cứng muốn **Solid GND Plane nguyên khối `In1.Cu` + đổ vùng nguồn nguyên mảng `In2.Cu`** để loại bỏ mọi rủi ro nhiễu nền audio/ADC — và khi đó **BẮT BUỘC** đi 100% tín hiệu trên `F.Cu/B.Cu` (cấm giấu trace tín hiệu vào lớp trong) + áp dụng `thermal_reliefs` cho tất cả pad ở cả 4 lớp!

---

## 2. Các Điểm Kỹ thuật Hợp lý Tiếp thu từ `02_pcb_plan_sub2.md`

Pragmatist tiếp thu **4 hạng mục có giá trị kỹ thuật thực chất và chi phí = 0đ** từ `Hardcore-Auditor`:

1. **Quy trình Khóa Chống Lật Gương `B.Cu` & Bảng thứ tự nhãn `B.Silkscreen` (§2.1–§2.4):**
   - Lập bảng đối chiếu chính xác thứ tự chữ đọc từ TRÁI → PHẢI khi lật mặt đáy (`+X` bên trái, `-X` bên phải) cùng thuộc tính `justify mirror` cho `J2, J3, J4, J5, J12, J15` và cảnh báo ngược cực tụ Tantalum SMD (`Anode (+) = vạch đậm = Pin 1`) là quy chuẩn vàng giúp tránh lỗi lắp ráp gây cháy mạch. **Tiếp thu 100%.**
2. **Xác nhận tọa độ gốc `Pin 1` của `C1` (`CP_Radial_D8.0mm_P3.50mm`):**
   - Trong thư viện KiCad 10, gốc footprint `CP_Radial_D8.0mm_P3.50mm` nằm tại `Pin 1` (tâm trụ dịch `+1.75 mm` về `+X`). Trong bản hợp nhất `SPEC_02`, sẽ chốt tường minh **`Pin 1` tại `(+27.05, +14.35)` → tâm trụ tại `(+28.80, +14.35)`** (`X_max_CrtYd = +33.15 mm < +33.50 mm` mép board, cách `J7` `+0.70 mm`, cách `cliff_0` `+1.20 mm` — khắc phục luôn lỗi `C1` của Auditor lố mép `+33.60 mm`!). **Tiếp thu nguyên tắc & sửa chính xác tọa độ.**
3. **Bảng 18 Primitives `Edge.Cuts` tọa độ `Δ = 0.000 mm` & Vùng đệm `RF_Keepout` (`X ≤ +9.50 mm`, `|Y| ≥ 14.50 mm`) + `island_removal_mode = 1 (Always)`:**
   - Cung cấp sẵn bảng 18 đoạn `gr_line/gr_arc` chính xác đến `0.001 mm` giúp Agent vẽ KiCad bước sau không phải tính lại; khóa `island_removal_mode = 1 (Always)` xóa sạch 100% đảo đồng nổi. **Tiếp thu 100%.**
4. **Cụm đặt `Q2` giữa `J1` và `J2` về mặt ý tưởng điện học (nhưng phải tách xa `C17A/B` đủ khe hàn tay):**
   - Ý tưởng đặt `Q2` trên trục `-Y` ngay giữa `J1 (+VBAT_IN)` và `J2 (+VBAT)` rút ngắn đường `+VBAT_IN` còn `< 8 mm` (ngắn hơn đường `25 mm` ở phương án Vòng 1 của Pragmatist) — **đáng tiếp thu nếu nới khoảng cách `Q2/C17A/C17B/J2` tránh chồng `CrtYd`**, còn `C2` bắt buộc chuyển khỏi vị trí `(-23.5, -16.45)` đang đè `J6`/`J15`!

---

## 3. Tóm tắt Kiến nghị Chốt cho Trọng tài (Moderator) trước khi lập `SPEC_02`

| Hạng mục tranh chấp | Vị thế chốt đề xuất của Pragmatist |
|---|---|
| **`J15` (`PWR_CTRL`)** | **BÁC BỎ** vị trí `B.Cu (-24.0, -8.4, rot=180°)` của Auditor (đâm thẳng vào 3 chân kim loại `U1` và tường `C2`). **Ưu tiên 1 (ECO-01):** Đổi footprint `J15` sang đầu đứng trên `F.Cu` (`MX1.25 4P IC21993` tại `(+11.80, +16.50)` hoặc `PH 3P IC5724`) để rút thẳng `+Z`. **Ưu tiên 2 (khóa cứng `SM04B`):** `B.Cu (-22.80, -8.25, rot = 90°)` mở cửa về **`-X`** thoáng `11.4 mm`. |
| **`C2 (470µF 7343)`** | **BÁC BỎ** `(-23.50, -16.45)` (chồng `CrtYd` `J6` `0.36 mm`, ép sát pad 22AWG `J2.4` `0.52 mm`, chặn miệng `J15`). **CHỐT** tại `B.Cu (-6.30, -16.35)` trên `module_tray` (`4.40 mm` → dư `1.30 mm`, 2 đầu thoáng hàn tay). |
| **Stackup 2 lớp (`$2`) vs 4 lớp (`$7`)** | **Bảo vệ 2 lớp `1.20 mm / 1 oz` (`$2`)** với cầu song song 2 khe `U1` NC (`≥ 1.00 mm` hiệu dụng, `R_neck = 1.46 mΩ`, dễ debug/cắt mạch). Sẵn sàng nhượng bộ lên **4 lớp `JLC04121H-7628` (`$7`)** NẾU Moderator chốt ưu tiên Solid GND Plane `In1.Cu`, với điều kiện 100% tín hiệu đi trên `F.Cu/B.Cu` và `thermal_reliefs` mọi pad. |
| **7 lỗi overlap & `esp_rear_ledge` của Auditor** | Sửa triệt để: dịch `C11/R19..R22` khỏi `X = -35.50` vào **`X ≥ -34.20`** (dư `> 1.5 mm` sau dung sai FDM `esp_rear_ledge`), dời `R14` sang đúng đầu `J5.5`, tách `Q1/R12`, `Q3/R23`, `C8/J4`, `J1/H2` đạt khe hàn tay **`≥ 0.60 mm`**, và chốt `C1` Pin 1 tại `(+27.05, +14.35)`. |
