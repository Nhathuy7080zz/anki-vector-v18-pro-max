# 01 — Phân tích 13 repo tham khảo

> Giai đoạn 1 / `PROJECT_WORKFLOW.md`. Ngày phân tích: 2026-12-16.
> Toàn bộ repo được clone `--depth 1` vào `research/repos/<owner>_<repo>/` (victor và ElectronBot dùng sparse-checkout vì quá lớn: victor có 21 726 file).
> Mọi hằng số dưới đây được trích trực tiếp từ mã nguồn, kèm đường dẫn file để kiểm chứng lại.

---

## 0. Bảng tổng quan

| # | Repo | Loại | Lấy gì | Bỏ gì |
|---|------|------|--------|-------|
| 1 | kercre123/victor | Mã nguồn gốc Anki Vector | Mô hình cảm xúc (5 trục, decay graph), event→affector có phạt lặp, behavior stack, Get-In/Loop/Get-Out, kênh animation 33 Hz, ngưỡng cliff/IMU/touch | Toàn bộ vision/neural net, AVS/Alexa, cloud, Webots |
| 2 | zayfod/pycozmo | SDK Cozmo (Python) | Khuôn mặt thủ tục 2×19 tham số + nội suy, generator saccade/chớp mắt, hằng số cơ khí lift/head, Brain reaction queue | Giao thức UDP Cozmo, audiokinetic WEM |
| 3 | ElroyChenWI/esp32-robot-eyes | Mắt ESP32-S3 + ST7789 | Bảng `Shape` 5 tham số/mood, làm mượt `1-exp(-dt/τ)`, timing chớp mắt 70/20/100 ms, double-blink 15 % | Style "Glossy" tốn fill-rate |
| 4 | playfultechnology/esp32-eyes | Mắt OLED kiểu Cozmo | 18 cảm xúc, `EyeConfig` 12 tham số, roulette-wheel chọn cảm xúc theo trọng số, kiến trúc Face→Behavior→Expression→Look/Blink assistant | u8g2 đơn sắc |
| 5 | jagsme/esp_32_eyes | Mắt ESP32-S3 + ST7789 2" | `lerp(current,target,t)` toàn cấu hình, iris màu theo cảm xúc, ~50 KB flash | Điều khiển qua WiFi/HTTP (không cần) |
| 6 | FluxGarage/RoboEyes | Thư viện mắt OLED | API tối giản: mood (DEFAULT/TIRED/ANGRY/HAPPY) × 8 hướng nhìn, autoblinker/idle có biến thiên, "curiosity" (mắt ngoài to lên khi nhìn ngang) | Giới hạn OLED 1-bit |
| 7 | entireio/marvin | Pet bánh xích ESP32-S3 | Kích thước cơ khí thật (đo STL), DRV8833 + nSLEEP pull-down, pull-down servo, bài học **brown-out** | Toàn bộ server/agent/LLM/voice |
| 8 | jeevan9s/penguin-bot | Rover ESP32-S3 2S | Chuỗi nguồn 2S (TVS→RPP→π-filter→buck 5 V→LDO 3V3), cắt nguồn động cơ bằng MOSFET, MCP23017 mở rộng GPIO khi dùng camera DVP, nhiều ToF dùng XSHUT | Chân chống/leg, dashboard web |
| 9 | solitary-dev-50/tongdou | Robot mini 1S ESP32-S3 | Chuỗi nguồn **1S**: TP4057 → MT3608 boost 5 V → chọn nguồn USB/pin (AO3401) → AP2112K 3V3, chia áp ADC pin, AT8833 + QMI8658A | Radar LD2412, voice/wake-word, server |
| 10 | hermanumrao/ESP32_deskbot | Deskbot N20 + ToF 8×8 | Fuzzy obstacle avoid trên VL53L5CX, IMU+mag | ESP32 cũ (không S3), Cytron MDD3A cồng kềnh |
| 11 | espressif2022/esp_sparkbot | BSP SparkBot (ESP32-S3 N16R8) | **Pin map đã kiểm chứng** cho N16R8 + OV2640 + LCD 1.3" 240×240 SPI 80 MHz | Codec ES8311 (ta dùng MAX98357A) |
| 12 | peng-zhihui/ElectronBot | Robot để bàn 6 DOF | Biểu cảm **Enter-Loop-Exit**, mặt kính tròn 31.5 mm, mẹo lắp servo trong thân chật | STM32F4 + USB-HS, servo độ chế |
| 13 | nazirlouis/digit | Robot xích Zumo + XIAO S3 | Logic lùi mép bàn có giới hạn (100 mm, 25 mm/s), watchdog, tách "an toàn cục bộ" khỏi "ra quyết định" | Gemini cloud, reSpeaker |

---

## 1. Nhóm kiến trúc tính cách

### 1.1 kercre123/victor (Anki Vector)

**File đã soi:** `docs/architecture/{emotions,behaviors,animations,proceduralFace}.md`, `clad/src/clad/types/emotionTypes.clad`, `resources/config/engine/mood_config.json`, `resources/config/engine/emotionevents/*.json`, `engine/moodSystem/*`, `engine/components/sensors/{cliff,imu,touch,prox,range}SensorComponent.cpp`, `robot/supervisor/src/imuFilter.cpp`, `animProcess/src/cozmoAnim/animation/*`, `cannedAnimLib/proceduralFace/*`, `resources/config/engine/behaviorComponent/behaviors/victorBehaviorTree/{highLevelAI.json,reactions/*}`.

**Hệ chỉ số nội tại (Mood Manager)**
- 5 trục cảm xúc (`emotionTypes.clad`): `Happy`, `Confident`, `Social`, `Stimulated`, `Trust`. Giá trị ∈ [-1, 1]; âm là cảm xúc đối nghịch (Happy↔Sad, Confident↔Frustrated, Social↔Lonely).
- Mỗi trục tự **phân rã về 0** theo `decayGraph` dạng TimeRatio (trục x = giây kể từ sự kiện gần nhất, y = tỉ lệ giữ lại). Ví dụ trong `mood_config.json`:
  - default: (0 s→1.0)(10→1.0)(30→0.9)(75→0.6)(150→0)
  - Social: (0→1)(10→1)(20→0.6)(60→0.2)(100→0) — cô đơn nhanh.
  - Confident: (0→1)(30→1)(60→0.5)(70→0).
- **Sự kiện → affector**: mỗi sự kiện (file `emotionevents/*.json`) cộng delta vào từng trục và có `repetitionPenalty` (đồ thị theo giây kể từ lần trước). Ví dụ `CliffReact`: Happy −0.12, Stimulated +0.04; penalty (0 s→0)(10 s→0.3)(60 s→1.0) ⇒ phản ứng lặp liên tục sẽ không làm robot "trầm cảm".
- Các sự kiện tương tác đáng chép: `PettingStarted`, `PettingBlissLevelIncrease`, `PettingReachedMaxBliss`, `ReactToPickedUp`, `RobotShaken`, `InitialHeldInPalmReaction`, `ReactToJoltInPalm`, `ExploringExamineObstacle`.
- Ghi chú lịch sử trong `emotions.md`: Anki **giảm vai trò** của mood trong chọn hành vi vì khó phủ hết tổ hợp; mood chủ yếu dùng để **chọn biến thể animation** (vd. animation lái xe theo mood). ⇒ Bản tự chế nên dùng mood làm *trọng số chọn animation*, còn chuyển trạng thái hành vi dùng điều kiện tường minh.

**Hệ hành vi (Behavior stack)**
- Stack hành vi: nhiều behavior *active*, chỉ behavior cuối stack *in control*; luôn có ít nhất `Wait`. Mỗi behavior có `WantsToBeActivated()`, `wantsToCancelSelfCondition`, và khai báo trước tập delegate.
- `highLevelAI.json` là máy trạng thái cấp cao: `Observing`, `Exploring`, `Socializing`, `PlayingWithCube`, `ObservingOnCharger`, `BoredOfExploring`, `BoredOfObserving`… chuyển trạng thái bằng điều kiện compound (Emotion, BatteryLevel, OnCharger, timer/cooldown).
- `reactions/` là lớp **ngắt ưu tiên cao** đè lên mọi trạng thái: `reactToCliff`, `stuckOnEdge`, `reactToRobotOnBack/OnFace/OnSide`, `reactToRobotShaken`, `reactToPutDown`, `reactToUnexpectedMovement`, `reactToObstacle`, `reactToPlacedOnSlope`, `reactToDarkness`…
- `reactToCliff.json`: lùi `60 mm` ở `100 mm/s`, chỉ kích hoạt khi `OffTreadsState == OnTreads`.

**Animation & đồng bộ Mắt + Chuyển động + Âm thanh**
- Animation = tập **track** trên cùng trục thời gian: Head, Lift, BodyMotion, Face (ProceduralFace hoặc ảnh), Audio, BackpackLights, Event. Keyframe căn theo bội số 33 ms (tick **33 Hz**, đồng hồ lấy từ audio).
- Chạy trong **tiến trình animation riêng** (`animProcess`) để timing không bị engine làm trễ ⇒ trên ESP32-S3: dành một task FreeRTOS ưu tiên cao, ghim core 1 cho animation/display/audio; core 0 cho cảm biến + hành vi.
- **Layering** (`trackLayerManagers/`): chồng lớp face/audio/backpack lên animation đang chạy (vd. mắt chớp/nhìn quanh chồng lên animation đi).
- **Get-In / Loop / Get-Out** (`animationWrappers/behaviorAnimGetInLoop.*`): ví dụ `ReactToShake_GetIn` → `ReactToShake_Lvl{1,2,3}Loop` → GetOut. Đây chính là cơ chế "Vào-Lặp-Ra" mà workflow yêu cầu.

**Cảm biến — ngưỡng thực tế**
- *Cliff* (`cliffSensorComponent.cpp`): 4 cảm biến; lọc IIR `0.75`; **ngưỡng thích nghi** = giá trị min quan sát + delta (35 bình thường, 20 trên mặt tối khi max < 250 hoặc robot nghiêng > 7°); cập nhật ngưỡng ≤ 1 lần/giây.
- *IMU* (`robot/supervisor/src/imuFilter.cpp`): complementary filter pitch 0.98 (0.998 khi đang chạy), roll 0.75/0.9; **phát hiện bị nhấc** khi gia tốc vượt {5000, 5000, 12000} mm/s² (40 mẫu liên tiếp khi đang chạy) hoặc gyro > 10 °/s khi bánh đứng yên (20 mẫu), hoặc ≥ 3 cliff đổi trạng thái cùng lúc; **rơi tự do** khi |a| < 6000 mm/s² (trễ lên 9000), giữ 150 ms thì "gồng" (brace); **va chạm** |a| > 22 000 mm/s²; **chọc/poke** đỉnh gyro > 5 °/s trong ≤ 75 ms, cooldown 1 s.
- *Touch* (`touchSensorComponent.cpp`): baseline tự hiệu chuẩn (lọc nhanh 0.01 / chậm 0.001), chênh > 25 so với baseline, cần 4 mẫu liên tiếp để xác nhận ⇒ chỉ tham khảo: bản thiết kế này đã bỏ cảm biến chạm.

**Lấy / bỏ:** lấy mô hình mood + event + decay, stack hành vi + lớp reaction, Get-In/Loop/Get-Out, tick 33 Hz + layering, các ngưỡng cảm biến. Bỏ toàn bộ vision/neural nets, voice/AVS, cube, cloud.

### 1.2 zayfod/pycozmo

**File đã soi:** `pycozmo/procedural_face.py`, `pycozmo/expressions/expressions.py`, `pycozmo/emotions.py`, `pycozmo/brain.py`, `pycozmo/behavior.py`, `pycozmo/robot.py`, `docs/architecture.md`.

- **ProceduralFace**: canvas 128×64, mắt mặc định 28×40 px; mỗi mắt 13 tham số (center x/y, scale x/y, angle, 4 lower/upper inner/outer radius x/y…) + 2 mí × 3 tham số (y, angle, bend) = **19 tham số/mắt**, cộng 5 tham số toàn mặt (center, scale, angle). `interpolate(from, to, steps)` nội suy tuyến tính toàn vector tham số ⇒ mọi biểu cảm chuyển mượt vào nhau.
- **ProceduralFaceGenerator**: saccade ngẫu nhiên (±10 px ngang, ±50 dọc), 2 mắt kéo lại gần 12 px, **mắt phía đang nhìn phóng to tới 1.25×, mắt kia thu nhỏ** (hiệu ứng phối cảnh), chuyển trong `FRAME_RATE/5` frame, pause ngẫu nhiên tới 2 s, chớp mắt xác suất 1/5 với scale_y → 0.01 trong `FRAME_RATE/6` frame.
- 22 biểu cảm định nghĩa sẵn (Neutral, Anger, Sadness, Happiness, Surprise, Disgust, Fear, Pleading, Vulnerability, Despair, Guilt, Disappointment, Embarrassment, Horror, Skepticism, Annoyance, Fury, Suspicion, Rejection, Boredom…) ⇒ có thể port thẳng bảng tham số.
- **Brain**: hàng đợi reaction (thread riêng) → `process_emotion_event` (cộng affector) → `process_reaction` (map trigger → behavior). Cliff chỉ phản ứng khi `!picked_up && moving` (tránh báo động giả khi bị cầm lên).
- **Hằng số cơ khí Cozmo** (`robot.py`): đầu −25°…+44.5°; lift cao 32…92 mm; **tay lift dài 66 mm, trục cao 45 mm**; vết bánh 45 mm; tốc độ bánh tối đa 200 mm/s; 30 fps. ⇒ Dùng làm tỉ lệ chuẩn cho tay nâng bản tự chế.

---

## 2. Nhóm mắt biểu cảm thủ tục

| Repo | Màn | Mô hình tham số | Làm mượt | Hành vi tự động |
|---|---|---|---|---|
| ElroyChenWI/esp32-robot-eyes (`src/RobotEyes.{h,cpp}`) | ST7789 2.4" 240×320, LovyanGFX, ~38 fps @ 40 MHz SPI | `Shape{top, bottom, tilt, scale, pupil}` × 6 mood | `a = 1-exp(-dt/0.12)` cho shape (~0.3 s), `τ=0.05` cho gaze (saccade) | Chớp mắt 70 ms đóng/20 ms giữ/100 ms mở, mỗi 2–5.5 s, 15 % chớp đôi; liếc mắt mỗi 0.8–3.5 s; tự đổi mood 8–14 s |
| playfultechnology/esp32-eyes (`EyeConfig.h`, `FaceEmotions.hpp`, `FaceBehavior.cpp`) | OLED 128×64 u8g2 | `EyeConfig` 12 tham số (offset, size, slope top/bottom, radius, inverse-radius cắt mí) × 18 cảm xúc | Transition nội suy | Roulette-wheel chọn cảm xúc theo trọng số; Look/Blink assistant tách riêng |
| jagsme/esp_32_eyes (`emotion_eyes/*`) | Waveshare ESP32-S3 + ST7789T3 2" | 9 số/cảm xúc + màu iris/pupil | `lerp(current,target,t)` | Chớp + tự đảo con ngươi; ~50 KB flash |
| FluxGarage/RoboEyes (`src/FluxGarage_RoboEyes.h`) | OLED | width/height/borderradius/space + mood × 8 hướng | Tween nội bộ | Autoblinker/idle với interval+variation, "curiosity", "cyclops", laugh/confused anim |

**Kết luận cho bản tự chế:** hợp nhất thành một `EyeRig` ~16 tham số/mắt (lấy khung pycozmo/victor) nhưng render bằng primitive đơn giản (rounded-rect + 2 polygon mí cắt) như ElroyChenWI để đạt ≥ 30 fps trên SPI 80 MHz; màu iris theo trục mood (jagsme); auto-blink + saccade + curiosity scale (RoboEyes/pycozmo). Màn **ST7789 1.54"–1.69" 240×240/240×280** là tỉ lệ gần mặt Vector nhất (Vector gốc ≈ 184×96, tỉ lệ ~2:1 — ta dùng vùng vẽ 240×120 giữa màn và để đen viền).

---

## 3. Nhóm phần cứng, nguồn, cảm biến & cơ khí

### 3.1 entireio/marvin — pet bánh xích ESP32-S3
- **Cơ khí** (`hardware/mechanical/stl`, đo bằng trimesh): thân 73.0×56.1×28.1 mm; ốp xích 73.2×29.6×28.0 mm; bánh 21.3 mm Ø × 16.2 mm; mắt xích TPU 13.8 mm rộng; đầu 74×70×28 mm; cổ 33×39×34 mm. ⇒ Một robot xích dài ~73 mm là khả thi với N20.
- In: PLA 0.08 mm, 3 tường, 20–40 % infill; mắt xích **bắt buộc TPU** ("in cứng thì robot không quẹo được").
- **Điện** (`hardware/electronics/README.md`, `firmware/README.md`): DRV8833 cho 2 động cơ; servo SG90 cho pan/tilt; MAX98357A cấp từ **5 V có tụ riêng 100 µF + 0.1 µF**.
- **Bài học quan trọng nhất:** "vấn đề độ tin cậy lớn nhất là **brown-out**: servo và động cơ cùng kéo dòng làm sụt rail và reset ESP32" ⇒ phải cho logic **regulator riêng + tụ bulk**.
- nSLEEP/EEP của DRV8833 phải có **pull-down 10 kΩ ngoài** (pull-down nội 500 kΩ quá yếu) để động cơ không giật lúc boot/nạp; **pull-down cho chân tín hiệu servo**; không dùng GPIO19/20 (USB) cho servo; GPIO3 là strapping.

### 3.2 jeevan9s/penguin-bot — ESP32-S3, pin 2S
- Chuỗi nguồn: TVS → chống ngược cực P-MOSFET → π-filter (100 µF + ferrite + 0.1 µF) → BMS HY2120 → buck TPS5405 5 V → OR-ing LM66100 (USB/pin) → LDO AMS1117 3V3.
- **Rail động cơ VMOT có công tắc P/N-MOSFET do MCU điều khiển** (mặc định tắt khi GPIO float) ⇒ áp dụng: cắt nguồn servo/motor khi ngủ.
- Camera DVP chiếm ~13 GPIO ⇒ phải dùng **MCP23017** để mở rộng; 3 ToF VL53L0X dùng chân XSHUT để đổi địa chỉ I2C. Lỗi rev1: header cam ngược, DRV8833 thiếu GND, buzzer/LED cần clock nhưng nối vào MCP.
- ⇒ Bản tự chế phải lập **ngân sách GPIO** cẩn thận vì N16R8 mất GPIO33–37 cho Octal PSRAM.

### 3.3 solitary-dev-50/tongdou — robot mini 1S ESP32-S3 (kích cỡ cầm tay)
- Sơ đồ `hardware/schematic/tongdou-pcb-v8-schematic-power.pdf` (đã đọc):
  - Pin Li-ion 1S → **MT3608 boost 5 V** (L 4.7 µH, SS24 Schottky, chia áp 110k/15k, tụ 22 µF × 2).
  - USB-C 16 pin, CC1/CC2 = 5.1 kΩ (Rd).
  - **TP4057** sạc, PROG 5.1 kΩ; chia áp ADC pin 100k/100k (3.0–4.2 V → 1.5–2.1 V).
  - **Tự chọn nguồn USB/pin** bằng AO3401A + SS24, công tắc trượt SK12D07 cắt rail.
  - **AP2112K-3.3** LDO lấy từ +5 V.
- Linh kiện khác: AT8833CT (≈DRV8833) có nFAULT, QMI8658A IMU, NS4168 I2S amp, mic PDM.
- ⇒ Đây là kiến trúc 1S gọn nhất phù hợp robot ~100 mm; khác biệt cần cải tiến: TongDou dùng **chung** 5 V cho logic và động cơ ⇒ ta tách thành 2 boost.

### 3.4 hermanumrao/ESP32_deskbot
- ESP32 WROOM + camera + VL53L5CX 8×8 (fuzzy obstacle avoidance) + ISM330DHCX + MMC5983MA + 2×N20 + Cytron MDD3A.
- Lấy: ý tưởng fuzzy steering trên ToF; bỏ: driver MDD3A (to), ESP32 cũ.

### 3.5 espressif2022/esp_sparkbot — BSP chính hãng cho ESP32-S3 N16R8
Pin map đã chạy thật (`include/bsp/esp_sparkbot_bsp.h`):

| Chức năng | GPIO |
|---|---|
| I2C SCL/SDA | 5 / 4 |
| LCD SPI MOSI/CLK/CS/DC/BL | 47 / 21 / 44 / 43 / 46 (RST = NC), SPI3, **80 MHz** |
| Camera XCLK/PCLK/VSYNC/HSYNC | 15 / 13 / 6 / 7 |
| Camera D0–D7 | 11, 9, 8, 10, 12, 18, 17, 16 |
| I2S SCLK/MCLK/LRCK/DOUT/DIN | 39 / 45 / 41 / 42 / 40 |
| Nút | 0 (BOOT), 1 (ADC ladder 4 nút) |

⇒ Chứng minh N16R8 đủ chân cho camera DVP + LCD + I2S + I2C; chân 43/44 (UART0) có thể dùng cho LCD khi nạp qua USB native.

### 3.6 peng-zhihui/ElectronBot
- Biểu cảm chia **Enter → Loop → Exit**, entry/exit nối liền mạch (`4.CAD-Model/Emoji/`) — trùng với Get-In/Loop/Get-Out của Vector.
- Kính mặt tròn Ø 31.5 mm mua sẵn; ổ bi 6×10×3 (vai), 25×32×4 (eo); vít M2×25 nửa ren làm thanh đẩy.
- Lắp ráp: "thân quá chật nên phải cắt bớt tai bắt servo, cố định bằng keo nóng" ⇒ trong CAD phải **thiết kế hốc servo bỏ tai** hoặc chừa đủ tai.
- Servo độ chế (đọc chiết áp bằng ADC + PID trên STM32F0) — bỏ, dùng servo thường.

### 3.7 nazirlouis/digit — robot xích Zumo 2040 + XIAO ESP32-S3
- Tách **an toàn cục bộ** (Zumo: mép bàn, watchdog, phanh) khỏi **ra quyết định** (XIAO/cloud) — mọi lệnh chuyển động có giới hạn (90°/rẽ, 30 cm tiến, 10 cm lùi, 90 s/tác vụ).
- `edge_retreat.py`: lùi tối đa 100 mm khi gặp mép, tốc 25 mm/s, settle 2.5 s; `expression_motion.py`: động tác biểu cảm ≤ 2 s, loop gap ≤ 50 ms.
- Màn Waveshare 1.69" ST7789V2 240×280 dùng ngang làm mặt ⇒ xác nhận lựa chọn màn 1.69".

---

## 4. Tổng hợp: cách tạo "tính cách năng động"

### 4.1 Ba tầng điều khiển (rút từ victor + pycozmo + digit)

```
┌──────────────── Core 0 ─────────────────────────────┐   ┌──────── Core 1 (ưu tiên cao) ───────┐
│ Sensor task 100 Hz: IMU, cliff×4, ToF, pin           │   │ Animation streamer 33 Hz            │
│   └─► Safety layer (cứng, không bị hành vi ghi đè):  │   │  tracks: Face | Head | Lift | Body | │
│        cliff → phanh + lùi 60 mm; nhấc/rơi → tắt     │   │          Audio | Event              │
│        motor; pin yếu → về Sleep                      │   │  layers: blink, saccade, look-at    │
│ Event bus ─► Mood (5 trục, decay graph, penalty)     │   │  → ST7789 (DMA, double buffer PSRAM)│
│        └─► Behavior stack + Reactions (ưu tiên)      ├──►│  → servo/N20 setpoints               │
│                └─► chọn clip Get-In/Loop/Get-Out      │   │  → I2S MAX98357A (bíp thủ tục)      │
└──────────────────────────────────────────────────────┘   └─────────────────────────────────────┘
```

### 4.2 Hệ chỉ số nội tại (đề xuất)
- 5 trục victor giữ nguyên (`Happy, Confident, Social, Stimulated, Trust`) + 1 trục "năng lượng" (Energy) gắn với pin và thời gian hoạt động — Energy thấp kéo về trạng thái ngủ/ngáp.
- Mỗi event có affector + repetition penalty; decay graph TimeRatio như `mood_config.json`.
- Mood **không trực tiếp chọn hành vi**; nó (a) chọn biến thể clip (vui → mắt cong, đi nhanh; buồn → mí sụp, đi chậm), (b) điều chỉnh xác suất roulette-wheel của hành vi idle (playfultechnology), (c) điều kiện chuyển trạng thái cấp cao (victor `conditionType: Emotion`).

### 4.3 Máy trạng thái hành vi cấp cao
`Sleep ⇄ Observing ⇄ Exploring ⇄ Socializing (khi có người trước ToF) → Bored → Observing`; lớp Reaction ngắt chồng lên: `Cliff`, `PickedUp`, `PutDown`, `Falling`, `OnBack/OnSide`, `Shaken`, `Petting`, `Obstacle`, `LowBattery`.

### 4.4 Chuyển cảnh Vào-Lặp-Ra
Mỗi reaction có bộ ba clip `*_GetIn`, `*_Loop` (có thể nhiều cấp như `ReactToShake_Lvl1..3Loop`), `*_GetOut`; clip GetOut kết thúc ở **tư thế trung tính** (mắt neutral, lift thấp, head 0°) để clip kế tiếp luôn nối mượt — giải quyết đúng hạn chế "không có transition tự động" mà `animations.md` của victor thừa nhận.

### 4.5 Đồng bộ Mắt + Chuyển động + Âm thanh
- Một **clip** là JSON keyframe trên các track; tất cả bám một đồng hồ 33 Hz (victor), track audio là nguồn thời gian.
- Âm thanh bíp thủ tục: tổng hợp sóng (sine/square + envelope + pitch glide) theo mood, phát qua I2S ⇒ không cần file WAV lớn.
- Layer tự động (chớp mắt, saccade, nhìn theo ToF) chạy chồng lên clip, bị tắt khi clip khoá track Face.

---

## 5. Kiến trúc cơ-điện tối ưu rút ra cho bản tự chế

| Hạng mục | Quyết định | Căn cứ |
|---|---|---|
| MCU | ESP32-S3 **N16R8** dạng board nhỏ có sẵn đầu FPC camera (ESP32-S3-CAM) | SparkBot pin map; penguin-bot thiếu GPIO khi đi dây DVP rời |
| Màn | ST7789 IPS 1.54"/1.69" SPI 80 MHz, DMA | jagsme, ElroyChenWI, digit |
| Pin | **1S LiPo** (kích thước theo thân) | TongDou cùng cỡ; 2S (penguin) quá to cho thân 100 mm |
| Nguồn | TP4056-TypeC có bảo vệ → công tắc trượt → **2 boost riêng**: 5V_MOTOR (N20 + servo + amp) và 5V_LOGIC → LDO 3V3 trên board ESP32 | Bài học brown-out Marvin; TongDou dùng chung rail |
| Driver | DRV8833 (2.7–10.8 V) có pull-down nSLEEP | Marvin, TongDou (AT8833) |
| Truyền động | 2× N20 + bánh xích (ưu tiên) / bánh cao su, vết bánh ~45–60 mm | Cozmo track 45 mm; Marvin |
| Tay nâng | 1 servo micro, tay dài ~60 mm, trục ~40–45 mm | pycozmo `LIFT_ARM_LENGTH=66, PIVOT=45` |
| Cảm biến | IMU 6 trục I2C, VL53L0X phía trước, 2–4 IR cliff dưới gầm | victor sensor components |
| Âm thanh | MAX98357A + loa 20–28 mm, tụ 100 µF riêng | Marvin |

> Các lựa chọn cụ thể (mã sản phẩm, kích thước) chốt ở Giai đoạn 2 theo hàng thực có tại 4 shop: xem `docs/02_bom.md`.

## Checklist tiến độ
- [x] Giai đoạn 1 — Phân tích 13 repo
- [x] Giai đoạn 2 — BOM + kiến trúc phần cứng + dimensions.json (`docs/02_bom.md`, `docs/02_bom.csv`, `docs/03_hardware_architecture.md`, `cad/dimensions.json`)
- [x] Giai đoạn 3 — CAD + kiểm định + render (`cad/src/`, `cad/export/step/*.step`, `cad/export/reports/checks.md` PASS, `cad/renders/` 11 ảnh, `docs/04_fusion_import_guide.md`)
