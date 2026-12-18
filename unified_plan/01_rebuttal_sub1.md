# 01 — Phản biện Trực diện Đề xuất `Hardcore-Auditor` (Vòng 2 — Phe Pragmatist)

> **Đối tượng phản biện:** `unified_plan/01_bom_sch_sub2.md` (`Hardcore-Auditor`)  
> **Lập trường Pragmatist:** Cắt sạch mọi lớp bảo vệ thừa gây hại ngược về điện áp/nhiệt độ, bóc trần các yêu cầu bố trí bất khả thi trên diện tích `B.Cu` thực tế, khóa chặt tồn kho thật tại 4 shop VN, và chỉ nhượng bộ khi bằng chứng vật lý không thể chối cãi.

---

## 1. Bóc trần 4 điểm Over-Engineering, Tốn Diện tích & Phản tác dụng trong `01_bom_sch_sub2.md`

### 1.1. Đòn đánh #1 — Mắc nối tiếp `2× AO3401A` (`Q5 + Q2`): PHẢN TÁC DỤNG gây sập UVLO `DRV8833` ở pin yếu, tăng gấp đôi nhiệt và hoàn toàn thừa khi `J1` đã phân cực!

Đối thủ nhồi thêm `Q5 (AO3401A)` + `R29 (10k)` nối tiếp trước `Q2` chỉ để chống ngược cực cho một giắc **`JST-PH 2P` đã có ngàm khóa phân cực cơ khí** nối với pin hàn cố định vào `TP4056`. Bằng chứng toán học từ **chính số liệu `AO3401A` đối thủ trích dẫn** (§2.1C) cho thấy `Q5` gây hại trực tiếp cho hệ thống:

1. **Tự đẩy `DRV8833` vào vùng sập `UVLO (< 2.70 V)` khi pin xuống `3.0–3.2 V`:**
   - Ở `VBAT_IN = 3.00 V`, chính đối thủ nội suy $R_{DS(on),\max} = 78\text{ m}\Omega$ **mỗi con** `AO3401A`. Mắc nối tiếp `Q5 + Q2` đẩy tổng điện trở đường nguồn chính lên **$R_{\text{tổng}} = 156\text{ m}\Omega$**.
   - Tại dòng đỉnh thực tế **`2.50 A`** (chưa tính sụt áp trên tiếp điểm `J1`, dây `22AWG` và `FS8205` của `TP4056` thêm `~0.10–0.15 V`):
     $$\Delta V_{Q5+Q2} = 2.50\text{ A} \times 0.156\text{ }\Omega = \mathbf{0.390\text{ V}} \implies V_{\text{BAT}} \le 3.00 - 0.390 = \mathbf{2.61\text{ V} < 2.70\text{ V}}$$
     **Hậu quả:** Kéo tụt `VM` xuống dưới ngưỡng hoạt động tối thiểu **`2.70 V`** của `DRV8833` (`docs/02_bom.md` L41), gây giật/ngắt động cơ sớm khi pin vẫn còn dung lượng! Ở xung `3.0 A` trước khi `DW01` ngắt (tại pin `3.10 V`), `Q5+Q2` làm sụt tới **`0.468 V`**, kéo `+VBAT` còn **`2.63 V < 2.70 V`**.
   - Ngược lại, dùng **1 con `Q2 (AO3401A)` duy nhất** của Pragmatist chỉ sụt `0.195 V` tại `2.5 A` (`+VBAT = 2.805 V > 2.70 V`, dư biên an toàn!).
2. **Nhân đôi công suất tỏa nhiệt trong khoang nhựa PLA kín gió:**
   - Ở `2.5 A @ 3.7 V`: tổng nhiệt trên `Q5 + Q2` là $2 \times 0.406 = \mathbf{0.812\text{ W}}$ (ở `3.0 A` là **`1.30 W`** đặt sát 2 con SOT-23 cạnh nhau trên mặt `B.Cu` kẹp giữa carrier và `module_tray`!). Bỏ `Q5` cắt ngay **50% tổn hao pin và 50% nhiệt lượng**.
3. **Rủi ro ngược cực thực tế gần bằng 0:**
   - Pin `603450` hàn vĩnh viễn vào `TP4056 B+/B-`; dây `TP4056 OUT+/OUT-` cắm vào carrier bằng **`J1 = JST-PH 2P` phân cực cơ khí** (không thể cắm ngược bằng tay). Nguy cơ duy nhất là hàn nhầm 2 dây Đỏ/Đen vào 2 pad `OUT+/OUT-` lúc lắp ban đầu — vốn đã được chặn bằng đồng hồ VOM trong **Cổng Bring-up 3** của chính đối thủ! Bắt toàn bộ robot chịu gấp đôi sụt áp và nhiệt suốt đời chỉ để thay 2 giây đo VOM là **over-engineering phản tác dụng**.

---

### 1.2. Đòn đánh #2 — Cụm `Q3 + Q4` + `R23..R28` + `J15 (SH 4P ngang)`: Tốn gấp ĐÔI diện tích, thêm 22 mối hàn, cấn bó dây cổ `-Y`, nhưng lại rò pin khi sạc NHIỀU HƠN GẤP 69 LẦN!

So sánh định lượng trực diện khối điều khiển nguồn giữa 2 phe:

| Chỉ tiêu đo lường | `Hardcore-Auditor` (`Q5+Q2+Q3+Q4+R23..29+C17+J15 SH4P`) | `Pragmatist` (`Q2+D3 SS14+R23..25+C17+J15 2-pad`) | Chênh lệch |
|---|---:|---:|---|
| Số linh kiện phải mua & hàn | **13 linh kiện** (`4× SOT-23, 8× 0805, 1× SH 4P + 1 cáp 4P`) | **6 linh kiện** (`1× SOT-23, 1× SMA chung SKU, 4× 0805 chung SKU`) | **Cắt 54% linh kiện** |
| Số mối hàn SMD trên PCB | **37 mối hàn** | **15 mối hàn** | **Giảm 22 mối hàn tay** |
| Diện tích courtyard chiếm dụng | **`~138 mm²`** (`96.5 mm²` `B.Cu` + `41.3 mm²` `F.Cu`) | **`~69 mm²`** (`56.2 mm²` `B.Cu` + `12.5 mm²` `F.Cu`) | **Tiết kiệm 50% diện tích** |
| Số SKU mới phát sinh | **+3 SKU** (`AO3401A`, `SH 4P ngang`, `cáp SH 4P`) | **+1 SKU duy nhất** (`AO3401A` tồn 1.221) | **Tối giản SKU cực đại** |
| Dòng rò hút trực tiếp từ **PIN** ở Trạng thái 4 (`SW=ON + sạc 5V`) | **`415 µA`** (`SW_EN` lấy từ `+VBAT_IN` qua `R25 10k` xuống `Q4.C`!) | **`6 µA`** (qua `R23 100k`, còn `0.48 mA` lấy từ **USB 5V sạc**, KHÔNG lấy từ pin!) | **Mạch Auditor rò pin gấp 69×!** |
| Khóa cứng `Q2` trong dải hoạt động `TP4056` (`4.2–5.5 V`) | Khóa cứng | Khóa cứng (`V_G = 4.30V` @USB `4.5V` → $V_{GS} = +0.10\text{ V}$; ngay cả ở `4.3V` vẫn $V_{GS}=-0.1\text{ V} \ll |V_{th,\min}|=0.5\text{ V}$) | **An toàn tương đương 100%** |

**Lật tẩy thêm 2 lỗi thiết kế ở `J15 (JST-SH 4P ngang)` của `Hardcore-Auditor`:**
1. **Nhô ra ngoài mép `-Y` đâm vào luồng đi dây cổ `HEAD_BUS`:** Đối thủ đặt `J15` nằm ngang tại `X = -20..-12, Y = -16.5` trên `F.Cu` quay đầu giắc hướng **`-Y`**, làm đầu giắc cái nhô lòi ra ngoài biên PCB tới `Y = -20.5 mm` — chặn thẳng luồng đi dây 10 sợi `HEAD_BUS` dọc hông `-Y` mà `docs/07` (**M-04**) đã bắt buộc tách khỏi `fpc_channel`!
2. **Kéo 2 dây `GND` thừa (Pin 3 & 4 của `J15`)** từ `upper_tray` xuống carrier khi `J1` ngay bên cạnh đã kéo sẵn `GND 22AWG` từ `TP4056 OUT-` → thêm dây rối, thêm SKU đầu nối + cáp 4P vô ích. Trong khi đó với mạch Pragmatist, `SS-12D06G5` chỉ nối `COM → SW_EN` và `ON → GND` ngay tại `TP4056 OUT-` (chân `OFF` để trống `NC`), nên chỉ cần đúng **2 dây `26AWG` (`SW_EN`, `CHG_5V`) hàn lên 2 pad SMD `J15` sát `J1` (`0 đ`, `0 nhô biên`, `0 SKU`)** — thậm chí hàn nhầm chéo 2 dây này cũng không cháy bất kỳ linh kiện nào!

---

### 1.3. Đòn đánh #3 — Đòi đặt **HAI cục gạch `470µF 16V SMD7343` (`C2` & `C3`, `7.3 × 4.3 × 3.1 mm`)** trên mặt `B.Cu`: BẤT KHẢ THI VỀ DIỆN TÍCH, TỒN KHO MÙ MỜ & OVER-ENGINEERING RAIL `+5V_LOGIC`!

Đây là điểm phi thực tế nặng nhất trong đề xuất của `Hardcore-Auditor`:

1. **Phép đo diện tích thực tế trên `B.Cu` chứng minh không đủ chỗ cho 2 cục gạch `7343` + 12 linh kiện nguồn:**
   - Một tụ `CP_EIA-7343-31_Kemet-D` có thân `7.3 × 4.3 × 3.1 mm`, courtyard hàn tay tối thiểu **`8.5 × 5.2 mm` (`44.2 mm²`/con → `88.4 mm²` cho 2 con)** và bắt buộc đặt ở nơi khe hở `Z > 3.1 mm`.
   - Kiểm tra bản đồ Z-stackup `B.Cu` (`00_project_baseline.md` §3.2A):
     - `esp_rear_ledge` (`X ∈ [-42.5, -37.3], |Y| ≤ 11.5`): **`0.00 mm` — CẤM!**
     - Trên `motor_L` (`X ∈ [-34, -22], Y > -6`): khe chỉ **`~2.90 mm < 3.10 mm` — CẤM `7343`!** (chỉ `Kemet-B` cao `2.1 mm` mới lọt!).
     - Trần `DRV8833` (`X ∈ [-19.0, -0.5], |Y| ≤ 8.0`): **`0.40 mm` — CẤM!**
     - Trần `BMI160` (`X ∈ [1.0, 14.0], |Y| ≤ 9.0`): **`1.40 mm` — CẤM!**
     - Hai dải mép ngoài hàng chân `U1` (`|Y| ∈ [13.97, 18.90]`): bề rộng thực dụng chỉ **`4.93 mm < 5.20 mm` courtyard vỏ `7343`** (và còn bị lỗ vít `H1..H3`, pad xuyên lỗ `J1`, `J6`, `J7`, `C1` chiếm chỗ)!
   - Kết quả: trên toàn bộ mặt `B.Cu`, vùng duy nhất có khe `4.4 mm` rộng hơn `5.2 mm` chỉ còn lại **một ô hẹp `X ∈ [-36.8, -19.6], Y ∈ [-11.6, -6.0]` (`17.2 × 5.6 mm`)**! Chính `pcb/v2/` mới cố nhét **1 con `7343`** đã hết chỗ phải đẩy nó đâm xuyên vào `esp_rear_ledge`; nay `Hardcore-Auditor` đòi nhồi tới **2 cục gạch `7343`** cộng thêm `Q5, Q2, Q3, Q4, R23..29, C7, C14, D1, J2, J3, J4, J5` → **chắc chắn bế tắc layout ở Chặng 2 hoặc ép bóp nát đường nguồn `< 0.40 mm` tái phạm lỗi `M-03`!**
2. **Rủi ro tồn kho & khó hàn tay của vỏ `7343`:**
   - `470µF 16V SMD7343` tại `icdayroi.com` chỉ báo `"Còn hàng"` (không công bố tồn kho thật, khác hẳn **`1.511 con`** xác thực tại `thegioiic.com` của `TAJB107M010RNJ 100µF 10V Kemet-B`).
   - Chân `J-lead` gập dưới bụng của vỏ gạch `7343` hấp thụ nhiệt mạnh, rất khó kiểm tra mối hàn khi hàn tay bằng mỏ hàn thường.
3. **`470 µF` trên `+5V_LOGIC` (`C3`) là over-engineering phi lý:**
   - Rail `+5V_LOGIC` chỉ kéo tối đa **`0.56 A`** (điển hình `0.25 A`), đứng trước `D1`, phía sau `D1` đã có `C14 (100 µF)` trên `+5V_BOARD` và `C7 (100 µF)` trên `+3V3_LOGIC`, bản thân module `MT3608 #2` đã có sẵn tụ gốm `22 µF` ở ngõ ra! Nhét cục gạch `470 µF` vào `C3` không cải thiện thêm độ ổn định cho ESP32 mà chỉ phá nát layout `B.Cu` và tăng dòng khởi động `MT3608 #2`.

---

### 1.4. Đòn đánh #4 — Các chi tiết rườm rà thừa thãi khác

1. **Tăng `J2` & `J3` (`MT3608`) lên 4 pad (`IN+, IN-, OUT+, OUT-`):** Trên module `MT3608 Mini 2A`, `IN−` và `OUT−` nối liền chung 1 mặt đồng `GND` trên chính module. Dùng 3 pad (`+VBAT, GND, +5V`) như Pragmatist tiết kiệm `25%` chiều dài cụm pad `B.Cu` và cắt 2 dây hàn thừa không cần thiết.
2. **Phình SKU phụ kiện không cần thiết trong BOM chính:** Đưa sẵn `Điện trở 4.7k 0805` (DNP) và `PH2.0 Cong` (dự phòng) làm rối giỏ hàng khi `R4/R5 = 10k` và `PH2.0 Thẳng` đã đáp ứng 100% bài toán.
3. **Ép cứng thao tác tháo biến trở `3296W` trên `MT3608` thành điều kiện tuyệt đối ngay ở BOM:** Cần diễn đạt chính xác theo tinh thần thực chiến là **cổng đo kiểm có điều kiện** — chỉ tháo thay cặp trở cố định `0805` nếu module mua thực tế cao `> 7.0 mm` (nếu gập ngang biến trở hoặc lô hàng thấp `≤ 6.8 mm` thì không ép người lắp phá mạch zin tốn công).

---

## 2. Các Điểm Kỹ thuật Pragmatist Đồng ý Tiếp thu từ `Hardcore-Auditor`

Chỉ nhượng bộ tại những điểm có **bằng chứng vật lý/điện không thể bác bỏ**:

1. **Tiếp thu cảnh báo Derating Tantalum `MnO2` ($\ge 50\%$) trên rail `+5V_LOGIC = 5.20 V` (`C3`) — NHƯNG giải quyết bằng cách thực chiến, KHÔNG dùng 2 cục gạch `7343`:**
   - **Lý do tiếp thu:** Bằng chứng $5.20 / 10.0 = 52\%$ (derating `48% < 50%`) cho tụ `MnO2` `10 V` trên ngõ ra boost trở kháng thấp là **hoàn toàn chính xác về mặt vật lý linh kiện**; chỉ cần chỉnh nhích biến trở `MT3608 #2` lên `5.5–6.0 V` là tụ `10 V` rơi vào vùng rủi ro nổ chập!
   - **Giải pháp thỏa hiệp tối ưu (đạt đồng thời Derating $\ge 50\%$ VÀ không phá nát `B.Cu`):**
     - **Với `+5V_LOGIC` (`C3`):** Hạ điện áp mục tiêu `MT3608 #2` từ `5.20 V` xuống **`5.00 V`** → qua `D1 (SS14)` ($V_f \approx 0.30\text{ V}$ @ `0.25–0.56 A`) còn **`+5V_BOARD = 4.70 V`** (vẫn dư `1.40 V` headroom cho LDO 3.3V, lớn hơn dropout max `1.2 V` của `AMS1117-3.3`!). Khi đó `C3 = TAJB107M010RNJ (100µF 10V Kemet-B)` đạt đúng chuẩn **`50%` derating** (`5.00 / 10.0`) mà không cần cục gạch `7343` thứ 2!
     - **Với `+5V_ACT` (`C2`, rail xung servo/loa `5.0 V`):** Giữ phương án mặc định của Pragmatist (`C2A + C2B = 2× 100µF 10V Kemet-B`, derating đúng `50%` ở `5.00 V` + `300 µF` tại tải = `500 µF`, thấp `2.1 mm`, tồn `1.511` con). **CHỈ chấp nhận** đổi sang **1 con duy nhất `C2 = 470µF 16V SMD7343`** (bỏ `C2A/C2B`, tuyệt đối KHÔNG đặt cho `C3`) nếu ở Chặng 2 kiểm tra đặt lọt 100% trong ô trống `4.4 mm` (`X ∈ [-36.8, -19.6], Y ∈ [-11.6, -6.0]`) mà không đụng `esp_rear_ledge`, không đụng `motor_L` và không bóp đường nguồn `< 0.80 mm`!
2. **Tiếp thu đưa mạch RC `LCD_RST` (`R_LCD = 10k`, `C_LCD = 100nF` off-board) thành symbol tường minh trong schematic (`m-02`):** Không phát sinh thêm SKU hay chi phí (dùng từ gói dự phòng 0805), giúp đồng bộ tuyệt đối giữa schematic, BOM và hướng dẫn lắp đầu robot.
3. **Tiếp thu bộ 4 Cổng kiểm định phần cứng (Hardware Sign-Off Gates) & Lưu ý đấu nối `SS-12D06G5` để trống chân `OFF` (`NC`) + cảnh báo vạch dương (`+`) tụ Tantalum:** Chi phí `0 đ`, giá trị thực chiến cực cao khi hàn tay và bring-up lần đầu (đặc biệt: đo thước kẹp `ESP32-S3-CAM` trước khi xuất Gerber, kiểm tra chiều cao `MT3608`, đo ôm bus I2C `1.5–4.7 kΩ`, và kiểm tra cực dương vạch đậm tụ Tantalum trước khi cấp điện).

---

## 3. Khóa Chốt Điểm Đồng thuận Nền tảng (Đã thống nhất 100% giữa 2 phe)

Trước khi bước vào Chặng Tổng hợp `SPEC_01`, cả 2 phe đã **độc lập hội tụ hoàn toàn** ở các quyết định cốt lõi sau:
- **Pokayoke đầu nối:** `J9A = SH 7P` (thuần 3.3V) + `J9B = SH 3P` (`SRV_HEAD`) + `J8 = SH 3P` (`SRV_LIFT`, loại bỏ cả `PinHeader` đứng lẫn ngang) + `J10 = SH 5P` + `J13/14 = SH 6P` + `J11 = SH 8P` → **0% khả năng cắm nhầm 5V vào GPIO 3.3V**.
- **Vị trí `J1` & `J7`:** `J1 = PH2.0 2P` đứng trên **`F.Cu`** dưới `upper_tray` (dư `5.2 mm`, sạch `esp_rear_ledge`); dịch `J7` (`M_R`) trên `B.Cu` tránh `corner_notch`.
- **MOSFET nguồn & Soft-Start:** Dùng `AO3401A` (`thegioiic` tồn **1.221**, xóa sổ `WPM2341A`) kèm tụ **Miller Soft-Start `C17 = 100 nF` mắc `Gate–Drain`** ($t_{\text{rise}} \approx 1.5\text{ ms}$, $I_{\text{inrush}} \approx 1.2–1.4\text{ A}$).
- **40 chân `U1` & lọc nền:** Sạch tuyệt đối `GPIO35–37`, `19/20`, `43/44`, `48`, 12 chân DVP; 40/40 pad nâng `Ø1.60/1.00 mm` (ring `0.30 mm`); `C7` nâng `10 V`; bổ sung `C14, C15, C16`.
