# 02. Báo Cáo Đồ Án Tốt Nghiệp

Tài liệu này cho biết vị trí mọi bản sao của **Báo cáo Đồ án Tốt nghiệp** (phiên bản 2, 64 trang theo mẫu Trường Điện - Điện tử, Đại học Bách khoa Hà Nội), cấu trúc các chương, danh mục hình ảnh và cách cập nhật hình khi có thay đổi phần cứng.

> **CẢNH BÁO QUAN TRỌNG VỀ HÌNH VẼ LED TRẠNG THÁI D4:**
> Hiện tại một số hình vẽ trong báo cáo vẫn **chưa có LED trạng thái D4 (đỏ, SD3/GPIO10, R11 220 Ω)** (ví dụ `kicad_3d_top.png`, các ảnh chụp Web 3D, ảnh lắp ghép PCB với 14 module `pcb_modules_wired_*` và ảnh mô hình lắp ráp in 3D). **Một phiên làm việc khác (`viz18`) đang xử lý cập nhật các hình này.**
> **KHÔNG tự chạy dựng lại báo cáo** trong lúc phiên đó chưa hoàn tất để tránh ghi đè dữ liệu.

---

## 1. Vị Trí Các Bản Báo Cáo Hiện Có

| Vị trí lưu trữ | Tệp hiện có | Dung lượng | Ghi chú sử dụng |
| :--- | :--- | :---: | :--- |
| **Trong kho mã nguồn** (`docs\bao_cao\`) | `Bao_Cao_DATN_Smart_Home_Voice_AI.docx` | `4,766,034 B` | Bản Word v2 mới nhất (cập nhật v3.9.0, 64 trang) |
| **Trong kho mã nguồn** (`docs\bao_cao\`) | `Bao_Cao_DATN_Smart_Home_Voice_AI.pdf` | `4,469,180 B` | Bản PDF xuất từ DOCX trên, đủ 4 mục lục tự động |
| **Thư mục bàn giao Desktop** (`C:\Users\LENOVO\Desktop\BAN_GIAO_DATN_20261128\`) | `Bao_Cao_DATN_Smart_Home_Voice_AI.docx` và `.pdf` | `4,766,034 B` / `4,469,180 B` | Bản bàn giao chính thức, có mã kiểm tra trong `SHA256SUMS.txt` |
| **Bản sao lưu v2 trước v3.9.0** (`BAN_GIAO_DATN_20261128\`) | `Bao_Cao_DATN_Smart_Home_Voice_AI_v2.docx` và `.pdf` | `4,678,180 B` / `4,449,082 B` | Bản dự phòng trước đợt cập nhật LED D4 và `"Jeb"` |
| **Bản sao lưu v1 gốc** (`BAN_GIAO_DATN_20261128\`) | `Bao_Cao_DATN_Smart_Home_Voice_AI_v1.docx` và `.pdf` | `18,270,948 B` / `9,487,582 B` | Bản gốc đầu tiên (giữ lại làm đối chiếu, không nộp bản này) |
| **Ngoài màn hình Desktop** | `C:\Users\LENOVO\Desktop\Bao_Cao_DATN_Smart_Home_Voice_AI.docx` | `4,766,034 B` | Bản sao nhanh bản v2 mới nhất đặt trực tiếp ngoài Desktop |

*Lưu ý khi mở in:* Trước khi nộp chính thức, sinh viên cần điền các ô tô nền vàng `[ĐIỀN: ...]` (MSSV, lớp/ngành, GVHD, ngày tháng) và chèn 2 ảnh chụp sản phẩm thật vào hai khung nét đứt `[ẢNH THỰC TẾ: ...]` ở Chương 5.

---

## 2. Quy Trình Dựng Lại Báo Cáo (Tham Khảo Sau Khi Xong Đợt Sửa Hình)

Quy trình dựng báo cáo gồm 2 bước (được mô tả trong `docs\bao_cao\README.md` và `C:\Users\LENOVO\Desktop\BAN_GIAO_DATN_20261128\README.md`):

### Bước 1: Sinh tệp Word `.docx` bằng Python
Kịch bản nguồn có thật trong repo tại `docs\bao_cao\build_graduation_report.py` (sử dụng `python-docx` và tự động nén ảnh vào `docs\bao_cao\assets\optimized\`):

```powershell
python docs/bao_cao/build_graduation_report.py --summary-json build_summary.json
```

Các tham số dòng lệnh chính được hỗ trợ trong `build_graduation_report.py`:
- `--output`: đường dẫn tệp `.docx` đầu ra (mặc định `docs/bao_cao/Bao_Cao_DATN_Smart_Home_Voice_AI.docx`).
- `--assets-dir`: thư mục ảnh nguồn (mặc định `docs/bao_cao/assets`).
- `--apk-screens-dir`: thư mục chứa ảnh chụp màn hình Android APK.
- `--line-spacing`: giãn dòng thân bài (mặc định `1.3` theo chuẩn HUST).

### Bước 2: Cập nhật 4 mục lục trường Word và xuất PDF
Cả `docs\bao_cao\README.md` (dòng 48-51) và `C:\Users\LENOVO\Desktop\BAN_GIAO_DATN_20261128\README.md` (dòng 47-50) đều ghi lệnh dùng LibreOffice headless UNO:

```powershell
& "C:\Program Files\LibreOffice\program\python.exe" export_report_v2_lo_uno.py `
    docs/bao_cao/Bao_Cao_DATN_Smart_Home_Voice_AI.docx `
    docs/bao_cao/Bao_Cao_DATN_Smart_Home_Voice_AI.pdf
```

> **Trạng thái kiểm chứng kịch bản PDF:** Tệp `export_report_v2_lo_uno.py` **không tồn tại trong kho mã nguồn `doc18`** `(chưa xác minh trong repo doc18)`. Lệnh trên hiện chỉ được ghi nhận qua tài liệu `docs\bao_cao\README.md` và `BAN_GIAO_DATN_20261128\README.md`. Nếu dựng lại báo cáo mà chưa tìm thấy kịch bản này, cần mở tệp `.docx` bằng Microsoft Word (nhấn `Ctrl+A` rồi `F9` để cập nhật 4 mục lục) và chọn xuất PDF thủ công.

---

## 3. Bản Đồ Các Chương Và Mô-đun Sinh Báo Cáo

Toàn bộ nội dung Word được lắp ghép bởi `docs\bao_cao\build_graduation_report.py` từ 7 tệp Python trong `docs\bao_cao\report_sections\`:

| Tệp trong `docs\bao_cao\report_sections\` | Phần / Chương phụ trách | Nội dung chính |
| :--- | :--- | :--- |
| `docx_helpers.py` | Định dạng chuẩn HUST | Khổ A4, lề `3,5 / 2,0 / 2,0 / 2,0 cm`, Times New Roman `13 pt`, đoạn mã Consolas `10 pt`, tự nén ảnh, tạo 4 trường `TOC` |
| `code_excerpts.py` | Trích mã nguồn thật | Cắt trực tiếp 10-30 dòng mã từ `firmware/` và `backend/` (gồm `computeStatusLedOn` và `wake_word_gate.py`) để tạo 8 đoạn mã văn bản |
| `front_matter.py` | Phần đầu (La Mã `i..ix`) | Bìa chính, bìa phụ (logo HUST thật), Đề tài tốt nghiệp, Lời cam đoan/cảm ơn, 4 danh mục tự động (`MỤC LỤC`, `HÌNH VẼ`, `BẢNG BIỂU`, `ĐOẠN MÃ`) |
| `chapters_1_2.py` | **Chương 1** & **Chương 2** | Chương 1: *Tổng quan về đề tài*. Chương 2: *Khảo sát và phân tích yêu cầu* (phân quyền 3 cấp, bài toán người dùng) |
| `chapter_3.py` | **Chương 3** | *Công nghệ và linh kiện sử dụng*: trọng tâm mạch điện tử ESP8266, KiCad PCB Hub DIY v3.1, 40 dây SSOT, BOM 49 linh kiện hàn, firmware |
| `chapter_4.py` | **Chương 4** | *Thiết kế và triển khai*: kiến trúc hệ thống, giọng nói `"Jeb"`, CSDL SQLite WAL, chế độ ngoại tuyến, vỏ in 3D (`<= 1` trang), so sánh sản phẩm |
| `chapters_5_6_refs.py` | **Chương 5**, **Chương 6** & **Tài liệu tham khảo** | Chương 5: *Kết quả và đánh giá* (Web 3D, Android APK, bảng kiểm thử, 2 khung ảnh thật). Chương 6: *Kết luận và hướng phát triển*. Danh mục tài liệu tham khảo |

---

## 4. Tổng Quan Kho Ảnh Báo Cáo (`docs\bao_cao\assets\`)

Kho ảnh nguồn trong `docs\bao_cao\assets\` hiện có **90 tệp** chia thành **4 nhóm chính** (báo cáo v2 đầu ra chọn chèn **26 hình đánh số**, gồm 2 khung ảnh thực tế ở Chương 5 và 3 ảnh Android APK lấy từ thư mục `screens`):

| Thư mục con trong `assets\` | Số tệp | Nhóm nội dung chính | Các tệp tiêu biểu |
| :--- | :---: | :--- | :--- |
| `demo\` | **33** | Ảnh mạch KiCad, sơ đồ 2D, mô hình Blender/In 3D, PrusaSlicer và giao diện Web | `kicad_2d_copper_layout.png`, `kicad_3d_iso.png`, `kicad_3d_top.png`, `wiring_diagram_2d.png`, `pcb_modules_wired_3d_iso.png`, `pcb_modules_wired_top.png`, `blender_cutaway_14modules.png`, `in3d_assembled_house.png`, `web_3d_desktop_light.png`, `web_3d_door_open.png`, `web_wokwi_pcb_direct.png` |
| `diagrams\` | **5** | Sơ đồ khối và lưu đồ tiếng Việt vẽ mới cho báo cáo v2 | `diag_hw_block.png`, `diag_fw_flow.png`, `diag_system_block.png`, `diag_voice_e2e.png`, `house_3d_assembled_clean.png` |
| `software\` | **11** | Sơ đồ nguyên lý KiCad, ERD SQLite, RBAC QR, Offline FSM và ảnh CLI | `sw_kicad_schematic.png`, `sw_arch_db_erd.png`, `sw_arch_rbac_qr.png`, `sw_arch_offline_fsm.png`, `sw_fastapi_openapi.png` |
| `logos\` | **41** | Biểu trưng chính thức (PNG + SVG) có nguồn xác minh trong `LOGO_SOURCES.md` | `logo_hust.png`, `logo_fastapi.png`, `logo_kicad.png`, `logo_gemini.png`, `logo_android.png`, `logo_kotlin.png` |

---

## 5. Cách Cập Nhật Một Hình Vẽ Khi Phần Cứng Thay Đổi

Khi có thay đổi phần cứng (như đợt bổ sung LED trạng thái D4 trên PCB Hub DIY v3.1), thực hiện đúng 5 bước sau trong một **git worktree mới** (không làm trực tiếp trên bản production):

1. **Xuất lại ảnh gốc từ công cụ thiết kế:**
   - Sơ đồ nguyên lý, mạch 2D/3D KiCad: chạy kịch bản xuất KiCad từ `hardware\kicad\smarthome_hub\`.
   - Sơ đồ 40 dây 2D: chạy `scripts\generate_wiring_docs.py` rồi chuyển PNG.
   - Mô hình 3D nhà / lắp ghép dây: kết xuất lại từ Blender (`hardware\blender\`) và chụp lại ảnh Web 3D.
2. **Thay thế đúng tên tệp** trong `docs\bao_cao\assets\demo\`, `diagrams\` hoặc `software\` (đối chiếu đường dẫn ảnh trong `report_sections\chapter_*.py`).
3. **Cập nhật chú thích và mô tả chữ** trong `report_sections\chapter_3.py`, `chapter_4.py` hoặc `chapters_5_6_refs.py` nếu số lượng chân, linh kiện hoặc tên phiên bản PCB thay đổi.
4. **Xóa bộ nhớ đệm ảnh nén cũ** trong `docs\bao_cao\assets\optimized\` (nếu có) để `build_graduation_report.py` nén lại từ ảnh mới.
5. **Chạy lại bước dựng `.docx` và xuất `.pdf`**, sau đó kiểm tra trực quan từng trang có hình vừa thay và đảm bảo 4 mục lục cập nhật đúng số trang (ngưỡng báo cáo 55-65 trang, 0 từ khóa nội bộ như `Tailscale`, `Vercel`, `Antigravity`, `worktree`).
