# 🏛️ KẾ HOẠCH KIẾN TRÚC & CHUẨN HÓA SẢN PHẨM THƯƠNG MẠI (`/speckit.plan`)
**Tên sản phẩm:** **Bách Khoa Smart Home Voice AI — Commercial Edition (v3.8)**
**Tiêu chuẩn áp dụng:** GitHub Spec Kit (`github/spec-kit` 9-Step SDD) × System Design Primer × Made-With-ML CI/CD
**Hiến pháp ràng buộc:** [`.specify/memory/constitution.md`](.specify/memory/constitution.md)
**Rule dự án (Workspace-only):** [`.agents/rules/smart-home-do-an.md`](.agents/rules/smart-home-do-an.md)

---

## 1. Rà Soát Tổng Thể & Sắp Xếp 6 Trụ Cột Sản Phẩm (Không Chắp Vá — Zero-Patchwork)

Toàn bộ kho mã nguồn được quy hoạch chuẩn hóa thành **6 Trụ cột độc lập (Modular Commercial Architecture)**, mỗi tệp có một trách nhiệm duy nhất (Single Responsibility Principle) và giao tiếp qua hợp đồng dữ liệu cố định:

| Trụ cột (Slice) | Thành phần & File cốt lõi | Chuẩn Thương Mại Hóa (Commercial-Ready) |
| :--- | :--- | :--- |
| **Slice A — Sinh Trắc Học Giọng Nói Kép 2 Tầng (Voice Biometrics DSP)** | • [`simulator/voice_auth.py`](simulator/voice_auth.py)<br>• [`simulator/data/voiceprints.json`](simulator/data/voiceprints.json) | • Khử ồn quạt Wiener (`~1.2ms`) + Lọc Tầng 1 (`26-dim Mel`) + Lọc Tầng 2 (`64-dim MFCC + Formants`).<br>• Khử nhảy nửa quãng tám (`Sub-harmonic Octave Guard`) cho giọng nam trầm thực tế.<br>• Khóa cứng mẫu giả lập Cấp 2/3 không cho cướp giọng thật của Chủ nhà Cấp 1.<br>• Chặn người lạ 3 mức: Lần 1 cảnh báo, Lần 2 chốt hạ, Lần 3+ im lặng tuyệt đối. |
| **Slice B — Cầu Nối Thời Gian Thực Gemini 3.8 Live & MQTT Broker** | • [`simulator/server.py`](simulator/server.py)<br>• [`simulator/mqtt_bridge.py`](simulator/mqtt_bridge.py) | • Vòng lặp `gemini_receive_loop` tự phục hồi kết nối ngầm, giữ WebSocket `/ws` trên trình duyệt xanh 100%.<br>• Cổng `_ensure_current_mic_utterance_verified` kiểm tra quyền giọng nói đúng 1 lần/câu trước khi gọi Tool hoặc phát tiếng.<br>• Đồng bộ 10 MQTT Topics chuẩn QoS1/Retain với mạch phần cứng. |
| **Slice C — Động Cơ Luật, Phân Quyền 3 Tầng, Link Mời & OAuth Gmail OTP** | • [`simulator/rule_engine.py`](simulator/rule_engine.py)<br>• [`simulator/auth_3layer.py`](simulator/auth_3layer.py)<br>• [`simulator/knowledge_rag.py`](simulator/knowledge_rag.py) | • Phân quyền 3 Tầng chặt chẽ (Cấp 1 Admin tối cao, Cấp 2 Thành viên cô lập bể riêng, Cấp 3 Khách).<br>• Link mời phân cấp (`Cấp 1 -> Cấp 2, 3`, `Cấp 2 -> Cấp 3`, `Cấp 3 -> Không có`).<br>• Đăng ký Google OAuth + Gửi/Đọc mã OTP 6 số qua Gmail thật + Giữ thu âm câu mẫu trang đầu.<br>• Ra lệnh giọng nói khóa/mở lại quyền tức thì (tài khoản còn nhưng hiện không có quyền). |
| **Slice D — Giao Diện Thương Mại Đa Nền Tảng (Web 3D, Auth Portal, Wokwi, Mobile)** | • [`simulator/static/index.html`](simulator/static/index.html) & [`app.js`](simulator/static/app.js)<br>• [`simulator/static/auth.html`](simulator/static/auth.html)<br>• [`simulator/static/wokwi.html`](simulator/static/wokwi.html) & [`logs.html`](simulator/static/logs.html)<br>• [`mobile_app/index.html`](mobile_app/index.html) & [`android_app/`](android_app) | • Mô hình Biệt thự 3D Blender PBR (`smarthome_villa.glb`) đồng bộ 1:1 với 7 thiết bị & 3 cảm biến.<br>• Thanh thu âm giọng thật Cấp 1/2/3 ngay đầu trang chủ + Trung tâm `/auth` + Mạch `/wokwi` + Quản trị `/logs`. |
| **Slice E — Firmware Nhúng ESP8266 Offline-Safe & CSDL Quan Hệ 3NF** | • [`firmware_esp8266/esp8266_smarthome/esp8266_smarthome.ino`](firmware_esp8266/esp8266_smarthome/esp8266_smarthome.ino)<br>• [`simulator/database_sqlite.py`](simulator/database_sqlite.py) | • Khi mất kết nối Server (`Offline`), tự động đóng khóa cứng Cửa chính + Còi báo động, chạy Tiny-DSP `16.4ms` chỉ duyệt Cấp 1 & 2.<br>• SQLite `smarthome.db` 8 bảng chuẩn 3NF, `WAL` mode, `Foreign Keys ON`. |
| **Slice F — Hệ Thống Kiểm Định Tự Động 6 Cổng & Đóng Gói Phát Hành** | • [`scripts/speckit_converge.py`](scripts/speckit_converge.py)<br>• [`scripts/code_graph_guard.py`](scripts/code_graph_guard.py)<br>• [`scripts/test_simulator_e2e.py`](scripts/test_simulator_e2e.py)<br>• [`scripts/test_auth_3layer_and_invite.py`](scripts/test_auth_3layer_and_invite.py)<br>• [`scripts/devops_pipeline.py`](scripts/devops_pipeline.py) | • Tự động kiểm tra cú pháp, bảo mật Zero-Leak, 5 cổng hợp đồng liên tầng, 14 kịch bản Auth 3 Lớp, 45+ kịch bản E2E, kiểm toán hội tụ Spec Kit + Live Server HTTP/WS và xuất gói `dist/smarthome-voice-ai-release.zip` kèm biên lai `SHA-256`. |

---

## 2. Quy Trình Ra Quyết Định Chia Việc (Single Agent vs. Subagent Team)

Mỗi khi có yêu cầu sửa chữa hoặc nâng cấp mới, chiếu theo bảng sau để quyết định:
1. **Nếu chỉ chạm 1 Slice (Đơn tầng):** Agent chính sửa trực tiếp $\rightarrow$ Chạy ngay `speckit_converge.py` (Nhanh, gọn, chính xác).
2. **Nếu chạm $\ge 2$ Slices (Liên tầng):** Khởi chạy **Subagent Team (`Model: "inherit"`)** chia theo đúng từng Slice ở mục 1 để các Agent làm song song mà không bao giờ sửa đè lên file của nhau, cuối cùng hội tụ bằng `speckit_converge.py` và `devops_pipeline.py`.
