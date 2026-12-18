# Vector v18 Pro Max

Robot để bàn kiểu Anki Vector dùng board ESP32-S3 N16R8 CAM. Repo chứa nghiên cứu, BOM, CAD 3D, mạch carrier và các vòng QA. Chưa có firmware: đây là quy tắc của `PROJECT_WORKFLOW.md`.

## Sơ đồ thư mục

| Thư mục | Nội dung |
|---|---|
| `PROJECT_WORKFLOW.md` | Yêu cầu và quy trình các giai đoạn |
| `docs/` | 01 phân tích repo · 02 BOM · 03 kiến trúc phần cứng / GPIO · 04 hướng dẫn import Fusion · 05 QA CAD · 06 QA PCB v1 (agy-minion) · 07 kiểm toán độc lập v1 |
| `research/` | Script cào giá shop, dữ liệu shop (`shop_data/`), danh sách repo tham khảo (`repos/README.md`) |
| `cad/` | CadQuery (`src/`), `dimensions.json`, STEP (`export/step/`), báo cáo va chạm (`export/reports/`), ảnh render |
| `pcb/v1/` | Carrier PCB bản đầu (GĐ4): KiCad project, script sinh mạch (`tools/`), Gerber/STEP/PDF (`export/`), ảnh (`renders/`) |
| `pcb/v2/` | Carrier PCB do agy sửa sau kiểm toán (schematic và PCB sửa ngày 17/12) |
| `qa/v1/` | Script và dữ liệu kiểm toán độc lập cho `pcb/v1` (kết quả trong `docs/07`) |
| `qa/v2/` | Script lập kế hoạch / route của agy cho `pcb/v2` (`full_route_plan.json`, `pcb_edit_plan.json`) |
| `unified_plan/` | Baseline trung lập so sánh v1 với v2 và spec đóng băng cho bản PCB tiếp theo (`SPEC_01`, `SPEC_02`) |

## Lưu ý khi dùng

- **CAD dùng `pcb/v1/export/mainboard.step`** (khai báo trong `cad/dimensions.json` → `carrier_pcb.step`). Đây là bản đã qua `carrier_fit` và `checks.py`.
- **`pcb/v2/export` và `pcb/v2/renders` là bản xuất cũ** (sáng 17/12, trùng v1). Chúng được tạo trước khi agy sửa schematic và PCB, nên chưa phản ánh v2.
- **Không chạy `pcb/v2/tools/gen_schematic.py` hay `gen_pcb.py`.** Đây là bản sao script của v1: chạy sẽ sinh lại mạch theo logic v1 và ghi đè phần agy đã sửa tay. Với v2, chỉ dùng `export_pcb.py` / `qa_page.py` để xuất lại.
- **Chạy script từ gốc repo bằng venv**, ví dụ `.venv/Scripts/python.exe pcb/v1/tools/qa_page.py`. Đường dẫn trong script tự tính theo vị trí file.
- **Trang review PCB:** chạy `python -m http.server 8765 --bind 127.0.0.1` tại gốc repo, rồi mở `http://127.0.0.1:8765/pcb/v1/export/review.html`.
