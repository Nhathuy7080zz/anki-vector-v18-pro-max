# 02 — Phản biện Chéo Chiến lược PCB (Hardcore-Auditor → Pragmatist)

> **Bên phản biện:** `Hardcore-Auditor` (Phe An toàn Điện & Cơ khí Khắt khe)
> **Đối tượng kiểm toán:** [`02_pcb_plan_sub1.md`](file:///c:/Users/nhath/Documents/Project/Anki%20Vector%20v18%20Pro%20Max/unified_plan/02_pcb_plan_sub1.md) (`Pragmatist`)
> **Phương pháp:** Chạy kiểm toán toán học trực tiếp trên toàn bộ **74 tọa độ** của `Pragmatist` đối chiếu với file `.kicad_mod` KiCad 10 thực tế (`JST_PH`, `JST_SH`, `CP_Radial_D8.0`, `Kemet-D/B`, `SOT-23`, `0805`) và hình học CAD từ [`cad/dimensions.json`](file:///c:/Users/nhath/Documents/Project/Anki%20Vector%20v18%20Pro%20Max/cad/dimensions.json) + [`cad/src/chassis.py`](file:///c:/Users/nhath/Documents/Project/Anki%20Vector%20v18%20Pro%20Max/cad/src/chassis.py).

---

## 1. Bóc trần 4 Nhóm Lỗi CRITICAL / MAJOR Trong `02_pcb_plan_sub1.md`

### 1.1. [CRITICAL-01] Phương án 2 Lớp (`0 bóp nguồn < 0.80 mm`, `≤ 85 via`) BẤT KHẢ THI Về Mặt Toán học
`Pragmatist` tự mâu thuẫn nghiêm trọng ngay trong cùng một tài liệu:
- Ở §4.1 (dòng 186), `Pragmatist` thừa nhận với **40/40 pad `U1` = `Ø1.60 / drill Ø1.00 mm`** (khóa cứng `SPEC_01`), khe đồng-đồng giữa 2 chân `U1` liên tiếp chỉ còn:
  $$g_{\text{pad-pad}} = 2.54 - 1.60 = \mathbf{0.94\text{ mm}}$$
- Với `Min Clearance = 0.20 mm` mỗi bên (quy định ở §5.1 dòng 220), **bề rộng track lớn nhất chui lọt giữa 2 chân `U1` trên cả `F.Cu` và `B.Cu` chỉ là:**
  $$W_{\max} = 0.94 - 2 \times 0.20 = \mathbf{0.54\text{ mm}} \ll \mathbf{0.80\text{–}1.00\text{ mm}}!$$
- Thế nhưng ở §5.2 (dòng 233–235), `Pragmatist` lại cam kết đi `0.80–1.00 mm` xuyên qua bức tường THT `U1` **tới 5 lần**:
  1. `+VBAT_IN` (`1.00 mm`): từ `J1.1 (-1.05, -15.95)` [ngoài `-Y`] → `Q2.2 (-23.5, -2.6)` [bên trong `U1`].
  2. `+VBAT` (`1.00 mm`): từ `Q2.3 (-23.5, -2.6)` [bên trong `U1`] → `J2.1 (-20.7, -16.45)` [ngoài `-Y`].
  3. `+VBAT` (`1.00 mm`): từ `Q2.3` [bên trong `U1`] → `J3.1 (-19.5, +16.45)` và `C1 (+28.8, +14.35)` [ngoài `+Y`].
  4. `+5V_ACT` (`0.80–1.00 mm`): từ `C2.1 (-6.3, -16.35)` [ngoài `-Y`] → xuyên bụng `U1` → `J10.1 (-29.9, +16.5)` & `J8.2 (+4.0, +16.5)` [ngoài `+Y`].
- **Không có đường vòng ở 2 đầu `U1`:**
  - Đầu phải `+X`: `Pin 1/21` (`X = +8.95`, mép pad `+9.75`) đụng ngay **RF Keepout (`X ≥ +10.00`)** → khe `0.25 mm`, **bịt kín 100%**.
  - Đầu trái `-X`: `Pin 20/40` (`X = -39.31`, mép pad `-40.11`) tới mép board `-41.20` (trừ `EDGE_CLR 0.30` + `CLR 0.20`) chỉ còn **`0.59 mm < 0.80 mm`** — không lọt nổi 1 đường `0.80 mm`, càng không thể nhồi 5 đường nguồn!
- **Xé nát mặt phẳng GND & tăng gấp đôi vòng lặp công suất:** Đặt `Q2` công suất `2.5 A` sâu vào tâm board `(-23.5, -2.6)` cách `J1 (-1.05, -15.95)` tới **`26.1 mm`** ép dòng pin tổng `2.5 A` chạy ngược vào tâm board rồi lại tỏa ngược ra `J2/J3/J4/C1` trên `F.Cu` — cắt nát mặt đồng GND ngay dưới các tuyến nhạy cảm `I2S_BCLK/LRCLK/DOUT` (`U1.25–27`), `LCD_SCLK/MOSI 40 MHz` (`U1.28–29`), và `ADC VBAT_SENSE` (`U1.23`). Thêm vào đó, `Pragmatist` phóng đại giá 4 lớp *"đội 3.5–5×"*: thực tế tại JLCPCB cho board `74.7 × 37.8 mm (< 100 × 100 mm)`, **4 lớp `1.20 mm` (`JLC04121H-7628`) giá đúng `$7 / 5 pcs` — chỉ đắt hơn 2 lớp `$2` đúng `$5` (~`125.000đ`)!**
- **Phán quyết:** **BÁC BỎ 2 LỚP**. Bắt buộc chốt **4 lớp `1.20 mm` (`JLC04121H-7628`: `F.Cu / In1.Cu Solid GND cách 0.21 mm / In2.Cu Power Pour 3–8 mm / B.Cu 1 oz`)** — mặt ngoài vẫn giữ `40/40 pad U1 Ø1.60/1.00` (ring `0.30 mm`), lớp trong bỏ pad NC (`anti-pad Ø1.50` → khe `1.04 mm/khe`) để đổ Power Pour không bóp 1 đoạn nguồn nào và bảo toàn mặt GND nguyên khối 100%!

---

### 1.2. [CRITICAL-02] `C1` tại `(+28.80, +14.35)` Bị Lệch Gốc Footprint — Lòi Ra Ngoài Board `+1.05 mm` & ĐÂM THẲNG Vào Hộp Nhựa `cliff_0` (`carrier_fit.py` FAIL!)
`Pragmatist` nhầm gốc tọa độ của footprint `Capacitor_THT:CP_Radial_D8.0mm_P3.50mm`:
- Đo trực tiếp trong thư viện KiCad 10: **`Pin 1 (+)` nằm tại `(0, 0)`, `Pin 2 (-)` tại `(+3.50, 0)`, tâm thân trụ `Ø8.0 mm` nằm tại `(+1.75, 0)`** (`X_body_local ∈ [-2.25, +5.75]`).
- Với tọa độ `(+28.80, +14.35)` của `Pragmatist`:
  - Tâm trụ `C1` bị đẩy sang **`X = 28.80 + 1.75 = +30.55 mm`**.
  - **Mép phải thân trụ `Ø8.0 mm` vươn tới `X_max = +34.55 mm` → LÒI RA NGOÀI `Edge.Cuts (X = +33.50 mm)` tới `+1.05 mm`!**
  - Kiểm tra đối chiếu với khối cảm biến chống rơi trước-trái **`cliff_0`** từ `cad/src/chassis.py` (dòng 34–61: `x_cliff = 27.675 + 10.90 = 38.575 mm`, `y_cliff = +8.00 mm`, `sx = 5.80, sy = 10.20, fit = 0.30, wall = 1.20, block_top_z = 12.00`):
    - Hộp nhựa `cliff_0` chiếm `X ∈ [34.175, 42.975]`, `Y ∈ [1.40, 14.60]`, `Z ∈ [6.50, 12.00]`.
    - Thân trụ `C1` của `Pragmatist` chiếm `X ∈ [26.55, 34.55]`, `Y ∈ [10.35, 18.35]`, `Z ∈ [7.20, 19.70]`.
    - **Giao cắt cứng 3D (`0.375 mm` ăn sâu vào vách nhựa `cliff_0` ở `X ∈ [34.175, 34.55], Y ∈ [10.35, 14.60], Z ∈ [7.20, 12.00]`) → `carrier_fit.py` CHẮC CHẮN FAIL!**
- **Sửa bắt buộc:** Kéo `C1` về **`(+27.50, +14.40)`** (tâm trụ `(29.25, 14.40)`, `X_body ∈ [25.25, 33.25]` nằm trọn trong mép board `33.50` dư `0.25 mm`, cách hộp nhựa `cliff_0` **`+0.925 mm`**, cách `J7` tại `(+20.60, +16.00)` **`+0.70 mm`**, cách sàn thùng `+0.70 mm`, cách `motor_R` `+3.80 mm`).

---

### 1.3. [CRITICAL-03] 6 Lỗi Chồng Pad / Đè Linh kiện / Lấn Trần Trực tiếp Trong Bảng 74 Tọa độ Của `Pragmatist`
Kiểm tra bằng script đối chiếu từng pad từ file `.kicad_mod` KiCad 10 phơi bày **6 lỗi DRC/cơ khí cứng** trong §3.2 của `02_pcb_plan_sub1.md`:

| # | Vị trí lỗi trong `02_pcb_plan_sub1.md` | Tọa độ hộp đồng/thân thực tế `CAD (X0..X1, Y0..Y1)` [mm] | Lỗi cụ thể (Bằng chứng số học) |
|---|---|---|---|
| 1 | **`J9B (-5.90, -16.50)` vs `J1 (-1.05, -15.95)`** (`F.Cu`) | `J9B` pad MP: `X[-8.80, -3.00], Y[-18.60, -14.40]`<br>`J1` thân nhựa: `X[-3.00, +2.90], Y[-18.75, -14.25]` | **ĐỤNG CỨNG `0.00 mm`!** Thân nhựa `J1` đè thẳng lên mép pad hàn sắt `MP` của `J9B` (`-3.00` vs `-3.00`, chồng courtyard `1.00 mm`), không thể hàn tay `MP` của `J9B`! *(Trái ngược với tuyên bố "dư `0.40 mm`" ở §3.1.)* |
| 2 | **`Q1 (-26.20, -16.30)` vs `R12 (-23.10, -15.25)`** (`B.Cu`) | `Q1`: `X[-27.88, -24.52], Y[-17.75, -14.85]`<br>`R12`: `X[-24.53, -21.67], Y[-16.00, -14.50]` | **CHỒNG PAD DRC FAIL (`-0.01 mm`!)** — chập mối hàn `Q1` và `R12`! |
| 3 | **`Q1 (-26.20, -16.30)` vs `R13 (-23.10, -17.55)`** (`B.Cu`) | `Q1`: `X[-27.88, -24.52], Y[-17.75, -14.85]`<br>`R13`: `X[-24.53, -21.67], Y[-18.30, -16.80]` | **CHỒNG PAD DRC FAIL (`-0.01 mm`!)** — chập mối hàn `Q1` và `R13`! |
| 4 | **`C14 (-29.80, +16.45)` vs `TP2 (-32.60, +14.80)`** (`B.Cu`) | `C14`: `X[-32.01, -27.59], Y[+15.05, +17.85]`<br>`TP2`: `X[-33.35, -31.85], Y[+14.05, +15.55]` | **CHẬP NGẮN MẠCH TRỰC TIẾP!** Chồng đồng `0.16 × 0.50 mm` ngay tại góc pad `+` của tụ Tantalum `C14`! |
| 5 | **`C7 (+9.20, +16.45)` vs `TP3 (+6.20, +16.45)`** (`B.Cu`) | `C7`: `X[+6.99, +11.41], Y[+15.05, +17.85]`<br>`TP3`: `X[+5.45, +6.95], Y[+15.70, +17.20]` | **VI PHẠM DRC CLEARANCE:** khe đồng-đồng chỉ **`0.04 mm < 0.20 mm`**! |
| 6 | **`J12 (+8.42, +10.20)`** (`B.Cu`) & **`C15 (-11.40, -16.45)` vs `C2 (-6.30, -16.35)`** | `J12`: `Y[+8.90, +11.50]`<br>`C15`: `X[-12.15, -10.65]` vs `C2`: `X[-10.46, -2.14]` | `J12` lấn `0.10 mm` vào trần `BMI160` (`Y ≤ 9.00`, khe `1.40 mm`); `C15` cách `C2` chỉ **`0.19 mm < 0.20 mm` DRC** (và phá vỡ lời hứa khe hàn tay `≥ 0.60 mm` của `Pragmatist`!). |

---

### 1.4. [MAJOR-01] `J15` Quay Miệng `-X`, Bác bỏ Cứng `ECO-01`, Sai Sót Chiều Cao `D1` & Lỗi Lật Gương Nhãn `B.SilkS`
1. **`J15` tại `B.Cu (-22.80, -8.25, rot = 90°)` quay miệng `-X`:**
   - Phép xoay `B.Cu, rot = 90°` đẩy pad `MP` phía `+Y` lên tới **`Y = -4.85 mm` (chồng vào vùng `motor_L` `Y = -5.10 mm`)**, và khi cắm phích cái `SHR-04V-S` (`Y ∈ [-11.25, -5.25]`) theo phương `-X`, phích cái trượt cách vỏ kim loại `motor_L` chỉ `0.15 mm` và **vướng trực tiếp dây hàn từ 2 cực terminal `motor_L` (`Y = -6.60 mm`)**, đồng thời bó dây đi về `-X` bị chắn bởi `motor_rail` (`X = -33.98`).
   - **Giải pháp vượt trội hơn:** Đặt **`J15` tại `B.Cu (-24.00, -8.40), rot = 180°`** — cửa cắm hướng thẳng **`-Y`** vào hốc sâu Zone B (`13.20 mm`), toàn bộ thân và pad nằm trong `Y ∈ [-11.18, -5.62]` (sạch `motor_L` `+1.62 mm`, sạch `U1` `+0.72 mm`, không đâm vào cực motor!).
2. **Bác bỏ cứng `ECO-01A` (`MX1.25 4P`) và `ECO-01B` (`PH 3P`):**
   - Vi phạm trực tiếp lệnh **khóa cứng 100% `SPEC_01` (74 footprint, 0 đổi linh kiện)**.
   - Nghiêm trọng hơn về cơ khí: `ECO-01A` đề xuất đặt `MX1.25 4P` đứng ở **`F.Cu (+11.80, +16.50)`** — đó là vùng dưới trần **`deck` chỉ cao `7.40 mm`** (`MX1.25` đứng + phích `5.3 mm` + bán kính uốn 4 dây `~3.5 mm` = `8.8 mm > 7.40 mm` → **CẤN TRẦN `deck`**!), đồng thời **bịt kín hành lang nhánh `+Y`** của `+VBAT` / `MOT_R_A/B` và kéo 2 dây nguồn dài `55 mm` chạy sát vùng ăng-ten RF (`X = +10..+24`)! `ECO-01B` thì phá netlist 4 chân và không còn chỗ dưới `upper_tray`. **Đóng vĩnh viễn `ECO-01`.**
3. **Kiểm tra độ cao `Q2..Q4 / R23..R28 / C17A/B` và `D1` trên vùng `motor_L`:**
   - Theo `cad/src/chassis.py`, `motor_L` chiếm `X ∈ [-33.675, -21.675], Y ∈ [-5.10, +19.20], Z_top = 16.80 mm` (khe `2.90 mm`), và `motor_rail` chiếm `X ∈ [-35.775, -33.975], Z_top = 12.80 mm` (khe **`6.90 mm`**, không phải `7.70 mm` như `Pragmatist` ghi ở §3.2 dòng 128).
   - Về Z-stackup: `Q2..Q4` (`1.1 mm`), `0805` (`0.6 mm`) và `D1` (`2.2 mm` tại `(-35.40, +8.40)`) **đều KHÔNG va chạm cơ khí `motor_L`/`motor_rail`** (`dư 1.80–4.70 mm`). Tuy nhiên đặt `Q2` ở `(-23.5, -2.6)` là **sai lầm về điện học** (kéo dài vòng dòng `2.5 A` gấp đôi) và đặt `D1` cách `J3.3` `22 mm` làm tăng vòng ripple `+5V_LOGIC`.
4. **Lỗi thiếu quy tắc chống lật gương nhãn `B.SilkS` (§4.2 dòng 207–209):**
   - `Pragmatist` liệt kê nhãn `J2, J3, J4, J5` theo thứ tự `Pin 1 → Pin N` (`VM G LA LB RA RB`, `B+ G 5A G`...) nhưng lại đặt các footprint này ở **`B.Cu, rot = 0°`** (nơi `Pin 1` nằm bên **PHẢI** `-X` còn `Pin N` nằm bên **TRÁI** `+X` khi lật bo nhìn trực diện từ mặt đáy!). Thiếu bảng đối chiếu chiều đọc mặt đáy cực kỳ dễ dẫn đến in ngược nhãn `VM ↔ RB` gây **cháy `DRV8833`** khi hàn dây bay.
5. **Lỗi `island_removal_mode = 2` (dòng 40):** Không dùng mức `2` (chỉ xóa đảo `< 10 mm²` — vẫn để sót đảo đồng nổi lớn `12–20 mm²` tạo ăng-ten nhiễu RF/EMI). Bắt buộc đặt **`island_removal_mode = 1 (Always)`**.

---

## 2. Các Mục Hardcore-Auditor CHẤP NHẬN Từ `02_pcb_plan_sub1.md`

Chỉ chấp nhận các hạng mục giữ nguyên biên an toàn điện và cơ khí `100%`:
1. **Đồng thuận tuyệt đối về bản chất vật lý của `J15 (SM04B-SRSS-TB)`:** Hai phe đã độc lập chứng minh bằng `.kicad_mod` KiCad 10 rằng `SM04B` (`5.55 mm > 4.90 mm`) không thể đặt trên `F.Cu` và đồng thuận chuyển `J15` xuống **`B.Cu`** (dùng tọa độ `(-24.00, -8.40), rot = 180°` mở cửa `-Y` thay vì `rot = 90°`).
2. **Chấp nhận tọa độ `J7 (M_R)` tại `B.Cu (+20.50..+20.60, +16.00), rot = 0°`:** Giải quyết dứt điểm lỗi `C-04` (`+0.80 mm` khỏi `corner_notch`, `+0.55 mm` khỏi `MT3608`).
3. **Chấp nhận vị trí `J1` (`PH 2P` đứng) & `J8` (`SH 3P` đứng) trên `F.Cu` dưới `upper_tray` (`17.20 mm`):** Dùng tọa độ `J1 (+0.90, -16.90, rot = 180°)` và `J9B (-6.20, -16.50, rot = 180°)` của `Hardcore-Auditor` để tạo khe `0.55 mm` thân / `1.50 mm` pad (xóa va chạm `0.00 mm` ở bản `Pragmatist`).
4. **Chấp nhận vị trí `D1` ở hốc sau `motor_L` (`(-35.40, +8.40, rot = 90°)`) là hợp lệ về Z-stackup** (khe `6.90 mm`, dư `4.70 mm`), nhưng ưu tiên giữ `D1` ở `(-8.00, +16.45)` trên `module_tray` (khe `4.40 mm`, dư `2.20 mm`) sát `J3.3` để rút ngắn vòng ripple `+5V_LOGIC` từ `22 mm` xuống `4 mm`.
5. **Chấp nhận tiêu chuẩn hàn tay & silkscreen chống `M-06 / M-08`:** `thermal_relief` cho cả SMD & THT (`gap 0.30 mm / bridge 0.35 mm`), in lặp tên 8 cổng `F.Cu` xuống `B.SilkS`, chấm `Pin 1` ngoài thân nhựa, ký hiệu `+ / -` đậm trên `J1`, `S / + / -` trên `J8/J9B`, và dấu `+` đậm trên `B.SilkS` cho 4 tụ Tantalum `C2/C3/C7/C14`.
