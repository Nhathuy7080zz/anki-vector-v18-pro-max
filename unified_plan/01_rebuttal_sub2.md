# 01 — Phản biện Trực diện Đề xuất `Pragmatist` (Hardcore-Auditor Rebuttal)

> **Đối tượng bị kiểm toán:** `unified_plan/01_bom_sch_sub1.md` (`Pragmatist`)  
> **Bên phản biện:** Hardcore-Auditor (An toàn Điện & Cơ khí Khắt khe)  
> **Kết luận ngắn:** Việc cắt bỏ `Q3/Q4` để dựng mạch **`Diode-OR` bằng `SS14`** cùng quyết định **cắt bỏ bảo vệ ngược cực `Q5`**, **hạ tụ bulk xuống `100 µF 10V` (`TAJB`) trên rail `5.0–5.2 V`**, **hàn cứng `J15` thành 2 pad SMD**, và **ghi sai cặp trở `10k/75k` cho `MT3608`** đã tạo ra **6 lỗ hổng chí mạng** có khả năng làm robot tự kích nguồn khi đang tắt, đốt cháy 5 tụ tantalum, sập nguồn dưới tải servo/Wi-Fi, hoặc phóng **`21 V`** hủy diệt toàn bộ mạch.

---

## 1. Truy sát Toán học Từng Nút Mạch `Diode-OR Gate Inhibit` (`Q2 + D3 SS14 + R23..R25 + C17`)

Sơ đồ của `Pragmatist` (`01_bom_sch_sub1.md` §4.1, §4.3):
- `Q2 (AO3401A)`: `S = +VBAT_IN`, `D = +VBAT`, `G = Q2_GATE`
- `R23 = 100 kΩ` (`+VBAT_IN ↔ Q2_GATE`), `R24 = 10 kΩ` (`Q2_GATE ↔ SW_EN`), `R25 = 100 kΩ` (`CHG_5V ↔ GND`)
- `D3 (SS14)`: `Anode = CHG_5V`, `Cathode = Q2_GATE`
- `C17 = 100 nF` (`Q2_GATE ↔ +VBAT`)

### 1.1. LỖ HỔNG CHÍ MẠNG #1: Rò ngược Schottky `D3 (SS14)` trên nút `100 kΩ` → Robot TỰ BẬT KHI `SW = OFF` & Chạy nhiệt (Thermal Runaway)!

Kiểm tra **Trạng thái 1 (`SW = OFF`, `CHG_5V = 0 V`, `VBAT_IN = 3.0–4.2 V`)**:
- `Pragmatist` tuyên bố (§4.2 L190): *"`R23 (100k)` kéo `V_G = V_BAT_IN` → $V_{GS} = 0\text{ V}$ → $I_{leak} < 1\ \mu\text{A}$."*
- **NHẬN ĐỊNH NÀY SAI BÉT VÌ BỎ QUÊN DÒNG RÒ NGƯỢC $I_R$ CỦA DIODE SCHOTTKY CÔNG SUẤT `SS14` (`1N5819`)!**
- Lúc `SW = OFF, CHG_5V = 0 V`, `D3 (SS14)` bị phân cực ngược trực tiếp từ `Q2_GATE` (`+4.2 V`) xuống `GND` (qua `R25 = 100 kΩ`):
  - Theo datasheet chuẩn `SS14 / 1N5819` (Vishay/ON/Diodes Inc): dòng rò ngược tối đa ở $25^\circ\text{C}$ là **$I_{R,\max} = 500\ \mu\text{A}$** (`10–50 µA` điển hình ở `4.2 V` với hàng chợ 342đ), và **tăng gấp đôi mỗi $+10^\circ\text{C}$** (đạt **`500–2.000 µA`** ở $65\text{–}75^\circ\text{C}$, $10\text{ mA}$ ở $100^\circ\text{C}$ — nhiệt độ rất bình thường trong vỏ PLA kín ngay sau khi vừa sạc pin `TP4056` hoặc vừa chạy xong!).
  - Theo datasheet `AO3401A`: ngưỡng bắt đầu mở là **$V_{GS(th),\min} = -0.50\text{ V}$**, điển hình **$-0.90\text{ V}$**, tối đa **$-1.30\text{ V}$**.
- **Tính điện áp tại nút `Q2_GATE` khi có dòng rò $I_R$ qua `D3`:**
  $$V_{GS(Q2)} = -I_R \times R_{23} = -I_R \times 100\text{ k}\Omega$$
  - Chỉ cần **$I_R = 5\ \mu\text{A}$** → $V_{GS} = \mathbf{-0.50\text{ V}}$ (`Q2` bắt đầu rò mở trong vùng tuyến tính!).
  - Chỉ cần **$I_R = 10\ \mu\text{A}$** → $V_{GS} = \mathbf{-1.00\text{ V}}$ (`Q2` mở bán dẫn vùng tuyến tính → sụt áp lớn trên `Q2` làm nóng chính `Q2` và `D3` nằm ngay cạnh trên `B.Cu` → nhiệt độ tăng → $I_R$ của `SS14` vọt lên hàng trăm $\mu\text{A}$ → **vòng hồi tiếp dương chạy nhiệt Thermal Runaway**!).
  - Khi $I_R \ge 21\ \mu\text{A}$ (`R23 = R25 = 100 kΩ` chia đôi `4.2 V`): $V_{GS} = \mathbf{-2.10\text{ V}}$ → **`Q2` BẬT TOÀN PHẦN DÙ CÔNG TẮC ĐANG Ở VỊ TRÍ OFF!** Robot tự khởi động lại trong tủ/trên bàn và xả cạn pin tới chết!

### 1.2. Bảng kiểm chứng đủ 4 trạng thái & Thế cờ bí (Catch-22) không thể cứu chữa của `Diode-OR`

| Trạng thái (`VBAT = 3.0..4.2 V`) | Nút `CHG_5V` | Nút `Q2_GATE` | $V_{GS(Q2)}$ | Dòng bất thường & Phán quyết lỗi |
|---|---|---|---|---|
| **1. `SW=OFF`, `CHG=0V`** | `0 .. 2.1 V` (kéo bởi $I_R$ của `D3`) | `VBAT - I_R·100k` | **`-0.5 V` đến `-2.1 V`** (khi $I_R = 5..21\ \mu\text{A}$) | **FAIL CHÍ MẠNG:** Rò ngược `SS14` tự kéo mở `Q2` khi máy tắt, xả cạn pin hoặc đốt nóng `Q2` vùng tuyến tính! |
| **2. `SW=ON`, `CHG=0V`** | `0 .. 0.38 V` | `0.27..0.38 V` (`R23/R24`) | `-2.73..-3.82 V` | Hoạt động bình thường (`I_SW = 27..38 µA`), NHƯNG inrush thực bị tính thiếu `2.8×` (xem §1.3). |
| **3. `SW=OFF`, `CHG=5.0–5.25V`** | `5.0–5.25 V` | `4.80–5.05 V` ($V_f \approx 0.2\text{V}$) | `+0.60..+2.05 V` (`< +12V` abs max — không hỏng Gate) | **BƠM NGƯỢC VÀO PIN (`BYPASS TP4056`):** Dòng `6–20.5 µA` đi ngược từ `USB 5V → D3 → R23 → +VBAT_IN` (bỏ qua IC sạc `TP4056`). Nếu cắm sạc lâu (qua đêm/nhiều ngày), dòng này vượt dòng tự xả/DW01 làm áp pin trôi dần vượt `4.20 V` chạm ngưỡng OVP `4.30 V`! |
| **4. `SW=ON`, `CHG=4.5–5.25V`** | `4.5–5.25 V` | `4.25–5.00 V` ($I_{D3} \approx 0.47\text{ mA}$) | `+0.05..+2.00 V` | **BIÊN AN TOÀN MỎNG DÍNH:** Ở USB sụt áp `4.50 V` (cáp dài/cổng máy tính) & `SS14` có $V_f = 0.25\text{–}0.30\text{ V}$ ở `0.5 mA` (lạnh) → `V_G = 4.20 V`, $V_{GS} = 0.00\text{ V}$; nếu USB tụt `4.35 V` thì $V_G = 4.05\text{ V} \Rightarrow V_{GS} = -0.15\text{ V}$, và nếu `D3` thay bằng diode rò thấp `1N4148` ($V_f = 0.65\text{ V}$) thì $V_G = 3.85\text{ V} \Rightarrow V_{GS} = -0.35\text{..-0.50 V}$ → **rò mở khi sạc!** |

**Chứng minh Catch-22 (Bất khả thi để vá mạch `Diode-OR`):**
- Muốn chống lỗi rò ngược `SS14` (#1) bằng cách hạ `R23` xuống `10 kΩ` → lập tức **PHÁ HỎNG** cả trạng thái 2 (`R23/R24 = 10k/10k` làm $|V_{GS}|$ tại `3.0 V` tụt xuống `1.50 V`, `Q2` cháy!) lẫn trạng thái 3 (dòng bơm ngược bypass `TP4056` vọt lên **`85–205 µA`**, chắc chắn overcharge phồng pin LiPo!).
- Muốn thay `SS14` bằng diode tín hiệu `1N4148` (rò thấp) → `V_f = 0.70 V` làm **PHÁ HỎNG** trạng thái 4 ở USB `4.5 V` ($V_{GS} \to -0.45\text{ V}$ sát ngưỡng mở `-0.50 V`) và thêm SKU mới không có trong BOM!
- **Kết luận đanh thép:** Phải **BÁC BỎ HOÀN TOÀN mạch `Diode-OR` (`D3 SS14`)** và quay về cặp `Q3 + Q4` (`MMBT2222A`, tồn `5.320`, giá chỉ **912 đ** cho cả 2 con!) — cách ly 100% giữa `CHG_5V` và `Q2_GATE`: **`0.00 µA`** rò ngược Schottky khi tắt, **`0.00 µA`** bơm ngược vào pin khi sạc, và khóa cứng `V_GS = 0.00 V` tuyệt đối ngay cả khi USB sụt xuống tận `3.5 V`!

### 1.3. LỖ HỔNG #2: Tính thiếu `2.8×` điện dung nạp Inrush qua mạch Boost `MT3608`!
- Trong §4.2 L198, `Pragmatist` chỉ tính `C1 = 470 µF` để ra $I_{\text{inrush}} = 470\ \mu\text{F} \times 2.5\text{ V/ms} = 1.18\text{ A}$.
- **BỎ QUÊN BẢN CHẤT MẠCH BOOST KHÔNG ĐỒNG BỘ (`MT3608`):** Mọi mạch `MT3608` đều có đường dẫn DC trực tiếp `VIN (+VBAT) → Cuộn cảm L → Diode Schottky → VOUT`. Khi `+VBAT` tăng từ `0 → 4.2 V`, dòng từ `Q2` đồng thời nạp trực tiếp **toàn bộ tụ ngõ ra** sau cả 2 `MT3608` (`C2A+C2B = 200 µF`, `C4+C5+C6 = 300 µF`, `C3 = 100 µF`, `C14 = 100 µF`, `C7 = 100 µF`, cộng `~44 µF` ngõ vào 2 boost) → **tổng điện dung nạp thực tế $C_{\text{eff}} \approx 1.314\ \mu\text{F}$** (không phải `470 µF`!).
- Dòng inrush thực tế của bản `Pragmatist`:
  $$I_{\text{inrush,real}} = 1.314\ \mu\text{F} \times 2.5\text{ V/ms} = \mathbf{3.29\text{ A} > 3.0\text{ A (DW01 OCP)}!!}$$
- *Ghi chú tự kiểm khắt khe (áp dụng chung cho bản hợp nhất):* Để cắt dòng inrush thực xuống `< 2.0 A` với tổng điện dung toàn hệ thống `~1.300–1.800 µF`, tụ Miller `C17` trên `Q2 (G–D)` nên nâng lên **`200 nF`** (`2× 100 nF 0805` song song, không phát sinh SKU mới) → $t_{\text{rise}} \approx 3.1\text{ ms}$, $I_{\text{inrush}} \approx 1.7\text{–}2.3\text{ A} < 3.0\text{ A}$ (vẫn nằm gọn trong SOA `10 ms` của `AO3401A`).

### 1.4. LỖ HỔNG #3: Bỏ `Q5` (Chống ngược cực) trong khi cắm 5 Tụ Tantalum lên Board + Hàn cứng `J15` trên `F.Cu`
1. **5 quả bom cháy nổ khi hàn nhầm cực dây `J1`:** `Pragmatist` tuyên bố `J1` (`PH2.0 2P`) "chống ngược cực 100%" nhưng ở dòng BOM L91 lại tự yêu cầu **cắt ngắn `Cable PH2.0-2P` nối ruột `22AWG` hàn tay vào `TP4056 OUT+/OUT-`**! Dây `PH2.0-2P` chợ VN nổi tiếng hay tráo chiều dây Đỏ/Đen giữa Pin 1 và Pin 2. Không có `Q5` (`AO3401A`, giá chỉ **2.772 đ**, dùng chung SKU với `Q2`!), chỉ 1 lỗi hàn nhầm dây vào `TP4056` sẽ cho dòng ngược chạy thẳng qua **diode nội của `Q2` → cuộn cảm/diode của `MT3608` → kích nổ cháy toàn bộ 5 tụ tantalum (`C2A, C2B, C3, C7, C14`) + `C1` + `DRV8833` + `ESP32-S3`** trong vài mili-giây! Đánh đổi rủi ro cháy cả board `~785.000 đ` để tiết kiệm **2.772 đ** (`0.35%` BOM) là **tiết kiệm tự sát**!
2. **Lỗi cơ khí DFA và lỗi chết âm thầm của `J15` (`2-pad SMD` hàn chết):** `TP4056` & `SS-12D06G5` gắn trong **`body_shell`** (`upper_tray`), còn carrier PCB bắt vít cố định trong **`chassis_base`** (`module_tray`). `Pragmatist` biến `J1` thành giắc cắm rút nhanh nhưng lại hàn chết `J15` lên 2 pad SMD `1.6×2.6 mm` trên `F.Cu`! Chỉ cần nhấc vỏ `body_shell` 2–3 lần để sửa mạch là 2 sợi dây `SW_EN / CHG_5V` sẽ **xé tróc pad đồng `J15` khỏi PCB**. Nguy hiểm hơn: nếu pad `CHG_5V` đứt ngầm, robot vẫn bật/chạy bình thường nhưng **mất hoàn toàn chức năng charge-inhibit** → phồng/cháy LiPo âm thầm! `J15` **BẮT BUỘC phải là đầu nối cắm rút được (`JST-SH 4P Nằm Ngang`, `IC8424`, tồn `1.647`, duy nhất 4P → Pokayoke 100%)**.

---

## 2. Truy sát Quyết định Hạ cấp Tụ Bulk về `100 µF 10V Kemet-B` (`TAJB107M010RNJ`)

### 2.1. LỖ HỔNG #4: Vi phạm Quy tắc Derating Tantalum `≥ 50%` trên `+5V_LOGIC (5.2 V)` và `+5V_ACT (5.0 V + gai cảm ứng)`
- `Pragmatist` ghi sai sự thật trong bảng BOM L53: *"derating $\ge 2\times$ cho rail 5V"*.
- Sự thật toán học:
  - Trên `+5V_LOGIC = 5.20 V` (sai số `±3%` → tới `5.36 V`): $5.20 / 10.0 = \mathbf{52.0\%}$ (tới `53.6%`) → **derating chỉ `46.4–48.0% < 50%`**! Chỉ cần nhiễu quá điều chỉnh khởi động `MT3608` đạt `5.6–6.0 V`, tụ MnO2 `10 V` chạy ở `60%` điện áp định mức → nguy cơ chập cháy tụ cực cao.
  - Trên `+5V_ACT = 5.00 V`: 2 servo `SG90` xả xung back-EMF cảm ứng đẩy đỉnh rail lên `5.5–6.2 V` → tụ `10 V` không còn biên an toàn `50%`.
  - Chỉ `+3V3_LOGIC (3.3 V → 33%)` và `+5V_BOARD (4.85 V sau D1 → 48.5%)` mới đạt chuẩn derating `≥ 50%` với tụ `10 V`!

### 2.2. LỖ HỔNG #5: Tính sai ESR `2.8×` và Sụt áp `2.1 V` trên `+5V_ACT` (`200 µF`) & Cắt `79%` Tụ `+5V_LOGIC` (`100 µF`)
- Trong §4.2 L204, `Pragmatist` bịa ra ESR song song của `2× TAJB107M010RNJ` là `0.25 Ω` (tức mỗi con `0.50 Ω`), rồi lại chỉ thử tải nhẹ `0.72 A` trong `50 µs` và cộng gộp `C4+C5+C6` (`300 µF` nằm cách `10–20 cm` dây `26AWG`!) như thể đặt ngay chân `MT3608`!
- **Số liệu datasheet thực tế của `TAJB107M010RNJ` (AVX dòng TAJ chuẩn, KHÔNG phải dòng TPS low-ESR):**
  - **$ESR_{\max} = \mathbf{1.40\ \Omega}$ @100 kHz** (gấp **2.8 lần** con số `0.50 Ω` mà `Pragmatist` tự giả định!).
  - Hai con `C2A || C2B` trên carrier có $C = 200\ \mu\text{F}$ và **$ESR = \mathbf{0.70\ \Omega}$**.
- **Tính sụt áp thực khi 2× `SG90` khởi động/kẹt + `MAX98357A` đỉnh (`I_step = 1.30–1.65 A`, `docs/03` §3):**
  - Ngay trên carrier (`200 µF`, `0.70 Ω`), riêng sụt áp tức thời trên ESR đã là $1.65\text{ A} \times 0.70\ \Omega = \mathbf{1.16\text{ V}}$!
  - Kể cả tính gộp `C4..C6` (`3× 100 µF` hóa Ø5×11, ESR $\approx 1.0\ \Omega$/con + điện trở dây `26AWG` $\approx 0.1\ \Omega$ → $ESR_{\text{eq}} \approx 0.27\ \Omega$, $C_{\text{tot}} = 500\ \mu\text{F}$) trong xung khởi động servo `500 µs`:
    $$\Delta V = \frac{1.65\text{ A} \times 500\ \mu\text{s}}{500\ \mu\text{F}} + 1.65\text{ A} \times 0.27\ \Omega = 1.65 + 0.45 = \mathbf{2.10\text{ V}} \implies V_{+5V\_ACT} \text{ tụt xuống } \mathbf{2.90\text{ V}}!$$
  - Trên `+5V_LOGIC`: `Pragmatist` cắt từ `470 µF` xuống còn **`100 µF`** (giảm **`78.7%`**!) với 1 con `TAJB` ESR **`1.40 Ω`**. Khi ESP32 phát Wi-Fi TX (`370 mA`) + bật 4 LED IR (`80 mA`) = `0.45 A`, riêng sụt áp ESR trước `D1` đã vọt lên `0.45 × 1.40 = 0.63 V`!
- **Bác bỏ ngụy biện cơ khí của `Pragmatist` chống `SMD7343` (`3.1 mm`):** `Pragmatist` viện cớ *"vượt khe `2.90 mm` vùng `motor_L`"* — đánh tráo khái niệm! Không ai ép đặt `C2/C3` lên đầu `motor_L` khi mặt `B.Cu` phía trên `module_tray` có hơn **`700 mm²`** với khe hở **`4.40 mm`** (`X ∈ [-19.2, +19.2], |Y| ∈ [9.5, 18.6]` và `X ∈ [-36.8, -19.6], Y ∈ [-13.5, -6.5]`). Tụ **`470 µF 16V SMD7343` (`3.1 mm`, `icdayroi` Còn hàng, ESR thấp `~0.15–0.3 Ω`, derating `67.5–68.8%`)** dư tới **`1.30 mm`** chiều cao và cho tổng điện dung `+5V_ACT` đạt **`770 µF`** (dư sức gánh 2× SG90 + MAX98357A)!

---

## 3. Các Lỗi Ẩn Khác Trong BOM, Netlist & Lắp ráp của `Pragmatist`

1. **LỖ HỔNG #6 — Bẫy Phóng Áp `21.05 V` từ Ghi chú Sai `MT3608` (`10k/75k` ở BOM L87):**
   - `Pragmatist` ghi ở L87: *"tháo [biến trở] thay cặp trở 0805 cố định (`10k/75k` → `5.1V`)"*.
   - **SAI NGUY HIỂM CHẾT NGƯỜI:** (a) Giá trị `75 kΩ` hoàn toàn không có trong BOM 4 giá trị của chính `Pragmatist`! (b) Trên module `MT3608` thật, điện trở dưới $R_2 = 2.2\text{ k}\Omega$ hàn sẵn cố định trên mạch, biến trở `3296W` chỉ nối vị trí $R_1$ (`VOUT–FB`). Nếu người lắp tháo biến trở và hàn `75 kΩ` vào đó mà giữ nguyên `2.2 kΩ` trên board: $V_{\text{OUT}} = 0.6 \times (1 + 75/2.2) = \mathbf{21.05\text{ V}}$ → **ĐỐT SẠCH MỌI LINH KIỆN TRONG 1 GIÂY!** Phải bắt buộc quy trình đo chính xác $R_1/R_2$ trên mạch thật sau khi chỉnh `5.00 V` / `5.20 V` rồi mới thay điện trở tương ứng (vd với $R_2 = 2.2\text{ k}\Omega$: $R_1 = 16.1\text{ k}\Omega$ cho `5.0 V`, `16.9 kΩ` cho `5.2 V`).
2. **Gộp `IN−` và `OUT−` của `MT3608` vào 1 Pad `GND` (`J2/J3` 3-pad ở L221, L223):**
   - Hai chân `IN−` (dòng xung switching `1.2 MHz`, `2.6 A`) và `OUT−` (`1.65 A`) nằm ở **2 đầu đối diện** cách nhau `36 mm` trên module `MT3608`. Bắt nhồi 2 sợi `22AWG` vào 1 pad SMD `1.6×2.6 mm` vừa dễ bong pad/mối hàn lạnh, vừa ép dòng xung hồi cao tần chạy dọc dây đơn gây ground bounce vào tầng I2S/ADC. Giữ **4 pad riêng (`IN+, IN−, OUT+, OUT−`)** tốn `0 đ` và bảo toàn đường hồi dòng sạch!
3. **Bỏ quên Symbol `LCD_RST` RC (`m-02`), Biên `J7` quá mỏng & Thiếu Keepout `H1..H3`:**
   - Netlist §4.3 bỏ quên không đưa `R_LCD (10k)` + `C_LCD (100nF)` vào khối `sensors` (lặp lại lỗi `m-02`).
   - Dịch `J7` chỉ tới `(20.20, 16.20)` cho khe hở tới `corner_notch` chỉ `0.50 mm` (quá sát sai số chân voi FDM `±0.35 mm`) → cần đẩy lên `(20.50, 16.50)` (`0.80 mm` biên an toàn).
   - `H1..H3` chưa khóa cứng vòng cấm đồng/linh kiện `R = 2.80 mm` trên `B.Cu` (trụ đỡ `Ø5.0 mm`, `0.00 mm` khe hở) và `Ø4.2 mm` trên `F.Cu` (đầu vít M2 DIN912 `Ø3.8 mm`).
   - Thiếu hoàn toàn **Cổng Smoke-Free Bring-up** trước khi hàn `U1` (kiểm tra cực dương vạch tantalum, kiểm tra 4 trạng thái công tắc/charge-inhibit, đo ôm I2C `1.5–4.7 kΩ`, đo `IN1..4 = 0 V` trước khi cắm motor).

---

## 4. Các Điểm ĐỒNG Ý Chấp nhận Rút gọn từ `Pragmatist` (Bảo toàn 100% Biên An toàn)

Hardcore-Auditor chỉ chấp nhận cắt giảm khi chứng minh được **0% suy giảm biên an toàn điện và cơ khí**:

1. **CHẤP NHẬN cắt bỏ `TP6, TP7` (từ `pcb/v2/`):** Mọi rail nguồn đã đo kiểm trực tiếp được trên chân `J1..J3`, `D1`, `C1/C2/C3/C7/C14`, `U1`. Tiết kiệm diện tích `B.Cu`, không ảnh hưởng an toàn.
2. **CHẤP NHẬN đồng thuận kiến trúc đầu nối Pokayoke (`J9A = SH 7P`, `J9B & J8 = SH 3P` đứng đồng pinout `SG90`, `J1 = PH2.0 2P` đứng trên `F.Cu` dưới `upper_tray`):** Cả 2 phe độc lập tính ra cùng một nghiệm tối ưu duy nhất đúng hình học 3D (xóa sổ `C-04`, `C-05`, `AGY-01`, `AGY-02`, tránh bẫy `PinHeader` ngang đâm thủng vách thân). *(Lưu ý giữ nguyên yêu cầu `J15 = SH 4P` ngang cắm rút được, KHÔNG chấp nhận 2 pad hàn chết `J15`!)*
3. **CHẤP NHẬN phân nhóm `J4` (6-pad công suất `DRV8833`: `+VBAT, GND, MOT_L_P/N, MOT_R_P/N`) và `J5` (5-pad tín hiệu: `IN1..4, nSLEEP`):** Khớp đúng 2 cạnh vật lý đối diện của module `DRV8833` và tách hẳn dây công suất cầu H khỏi dây PWM 3.3V (sạch nhiễu hơn việc trộn `BOUT` vào `J5`).
4. **CHẤP NHẬN chuyển mua `VL53L0X GY-530` tại `thegioiic.com` (tồn thật `75`, 44.460 đ):** Loại bỏ rủi ro hết hàng/chờ nhập từ `dientutuyetnga.com`, gom đơn tốt hơn.
5. **CHẤP NHẬN hợp nhất `C7 (+3V3)` và `C14 (+5V_BOARD)` về cùng 1 mã `TAJB107M010RNJ` (`100 µF 10V Kemet-B`, tồn `1.511`):** Đạt derating `67%` trên `3.3 V` và `51.5% ≥ 50%` trên `4.85 V`. *(Cương quyết GIỮ `470 µF 16V SMD7343` cho `C2` trên `+5V_ACT` và `C3` trên `+5V_LOGIC` để đạt derating `67.5–68.8%` và chống sập áp servo/Wi-Fi!)*
