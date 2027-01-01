# Bộ Hồ Sơ Báo Cáo Đồ Án Tốt Nghiệp (`docs/bao_cao/`) — Chuẩn Trường Điện – Điện tử (HUST)

Thư mục này chứa kịch bản tái tạo tự động Báo cáo Đồ án Tốt nghiệp (`.docx` và `.pdf`), bộ sinh sơ đồ kỹ thuật chuẩn IEEE/UML bằng Playwright Chromium (`generate_clean_diagrams.py`), bộ xuất PDF cập nhật 4 mục lục qua LibreOffice UNO (`export_docx_to_pdf_uno.py`), toàn bộ tài nguyên hình ảnh và các mô-đun nội dung bám sát mẫu `GraduationThesisTemplate` (Trường Điện – Điện tử, Đại học Bách khoa Hà Nội).

## 1. Cấu trúc thư mục

```text
docs/bao_cao/
├── README.md                                  # Tài liệu hướng dẫn này
├── LOGO_SOURCES.md                            # Nguồn URL, giấy phép, ngày tải và SHA-256 của logo HUST & công nghệ lõi
├── build_graduation_report.py                 # Kịch bản python-docx tái chạy được (mặc định line_spacing=1.2)
├── generate_clean_diagrams.py                 # Bộ sinh sơ đồ IEEE/UML vector (HTML/CSS + SVG, Playwright 3× DPR)
├── export_docx_to_pdf_uno.py                  # Cập nhật 2 lượt 4 mục lục & xuất PDF qua LibreOffice UNO (+ giữ updateFields)
├── Bao_Cao_DATN_Smart_Home_Voice_AI.docx      # Tệp báo cáo Word đầu ra (70 trang PDF tương ứng, 4/4 mục lục thật)
├── Bao_Cao_DATN_Smart_Home_Voice_AI.pdf       # Tệp PDF xuất trực tiếp từ LibreOffice UNO
├── report_sections/                           # Các mô-đun nội dung & định dạng OOXML
│   ├── docx_helpers.py                        # A4, lề 3.5/2.5/2.0/2.0 cm, mirrorMargins, TNR 13 pt, Consolas 10 pt, TOC/SEQ
│   ├── code_excerpts.py                       # Trích trực tiếp 13 đoạn mã thật từ repo (HEAD 0961f57)
│   ├── front_matter.py                        # Bìa chính/phụ SEEE + 3 phiếu hành chính + Mở đầu + Mục lục + La Mã i..iv
│   ├── chapters_1_2.py                        # Chương 1 (Tổng quan) & Chương 2 (Khảo sát và phân tích yêu cầu)
│   ├── chapter_3.py                           # Chương 3 (Phần cứng thật 5+2+2, DNP J9–J12/J15, Q1 S9013, firmware 0961f57)
│   ├── chapter_4.py                           # Chương 4 (Kiến trúc 4 tầng, UML Sequence, SQLite WAL, Android v1.4, so sánh)
│   └── chapters_5_6_refs.py                   # Chương 5 (Thực nghiệm live), KẾT LUẬN, 28 TLTK IEEE, PHỤ LỤC A/B/C
└── assets/
    ├── logos/                                 # Logo HUST chính thức và biểu trưng công nghệ cốt lõi
    ├── diagrams/                              # Sơ đồ 4 tầng, UML Sequence, khối phần cứng IEEE, lưu đồ ISO 5807
    ├── software/                              # Schematic vector PCB Hub DIY v3.1, Crow's-foot ERD, Offline FSM, RBAC/QR
    └── demo/                                  # Lưới linh kiện 4×3 thật, đấu nối 2D (không loa/mic), tổ hợp PCB, hướng dẫn 5V/1N5822, Web/APK
```

## 2. Quy chuẩn định dạng & dữ liệu thực tế

- **Khổ giấy & Lề trang:** A4 (`21,0 × 29,7 cm`), lề Trái `3,5 cm`, Phải `2,5 cm`, Trên `2,0 cm`, Dưới `2,0 cm`, bật `Mirror Margins` cho in 2 mặt.
- **Phông chữ & Đoạn văn:** `Times New Roman 13 pt`, giãn dòng `1,2`, `space_after = 6 pt`, thụt đầu dòng `1,0 cm`, căn đều (`Justify`). `H1` `16 pt` Bold IN HOA giữa; `H2` `14 pt` Bold; `H3` `13 pt` Bold Italic; `H4` `13 pt` Italic.
- **Chú thích & 4 mục lục tự động:** Phân cách bằng dấu cách (`Hình x.y ...` dưới hình, `Bảng x.y ...` / `Đoạn mã x.y ...` trên bảng/code, `12 pt` Italic). Đủ 4 trường Word thật (`MỤC LỤC`, `DANH MỤC HÌNH VẼ`, `DANH MỤC BẢNG BIỂU`, `DANH MỤC ĐOẠN MÃ`), gói gọn đúng 1 trang mỗi danh mục (`i–iv`).
- **Đánh số trang:** Bìa chính/phụ + 3 phiếu hành chính (`Nhiệm vụ ĐATN`, `Phiếu CBHD`, `Phiếu CBPB`) + Lời cam đoan/cảm ơn/tóm tắt + `MỤC LỤC` (không số); `i–iv` (La Mã thường); `1–57` (Ả-rập: Chương 1–5 + `KẾT LUẬN` + `TÀI LIỆU THAM KHẢO` `[1]–[28]` chuẩn IEEE + `PHỤ LỤC A/B/C`).
- **Phần cứng & phần mềm thực tế (`HEAD 0961f57`):** Nguyên mẫu đã hàn chạy thật nguồn `5V 2A` tại `J1` (5 chấp hành + 2 cảm biến + 2 LED chỉ thị, `Q1 S9013`, `SG90 500–2400 µs`, `D0 Active-HIGH`, `D4 Active-LOW`, `D4 STS` trên `SD3/GPIO10`). Các cổng `J9–J12` (`Relay 2`, `PAM8403`, loa `8 Ω`) và `J15` (`KY-037`) được đánh dấu rõ là dự phòng không lắp (`DNP`). Máy chủ `FastAPI v3.9.0`, `SQLite 3.54.1 WAL`, `Gemini 3.8 Live`, `whisper_small`, Android `v1.4` (`versionCode: 5`).
- **Trường chờ sinh viên tự bổ sung:** `[ĐIỀN: ...]` (MSSV, `@sis.hust.edu.vn`, Chuyên ngành/Lớp, GVHD, Bộ môn, CBPB, ngày ký) và 2 khung ảnh camera thật (`Hình 5.1`, `Hình 5.2`).

## 3. Lệnh dựng lại toàn bộ

```powershell
# Bước 1: Sinh lại bộ sơ đồ IEEE/UML và chuẩn bị ảnh
C:\ProgramData\miniconda3\python.exe docs\bao_cao\generate_clean_diagrams.py

# Bước 2: Dựng tệp .docx
C:\ProgramData\miniconda3\python.exe docs\bao_cao\build_graduation_report.py --summary-json build_summary.json

# Bước 3: Cập nhật 2 lượt 4 mục lục + giữ <w:updateFields/> + xuất .pdf qua LibreOffice UNO
"C:\Program Files\LibreOffice\program\python.exe" docs\bao_cao\export_docx_to_pdf_uno.py `
    docs\bao_cao\Bao_Cao_DATN_Smart_Home_Voice_AI.docx `
    docs\bao_cao\Bao_Cao_DATN_Smart_Home_Voice_AI.pdf
```
