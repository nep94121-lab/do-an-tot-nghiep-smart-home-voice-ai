# AGENTS.md (Chỉ dẫn tác tử cho dự án Smart Home Voice AI)

Khi bắt đầu phiên làm việc trên repo production `C:\Users\Dell\datn-ws` (máy `DESKTOP-IAVBGCD`, user `Dell`) hoặc tạo worktree trong `C:\Users\Dell\datn-wt\`, hãy đọc trước **`README_BAN_DO_THU_MUC.md`** ngay trong thư mục này để nắm đầy đủ bản đồ tệp và quy trình.

## 1. Vị trí nhanh các thành phần chính (`DESKTOP-IAVBGCD`, user `Dell`)

- **Bản đồ chi tiết toàn máy & repo:** [`README_BAN_DO_THU_MUC.md`](README_BAN_DO_THU_MUC.md) (nằm tại gốc repo `C:\Users\Dell\datn-ws\`).
- **Checkout prod (chỉ đọc, không sửa tay, không chạy `pytest`):** `C:\Users\Dell\datn-ws` (nhánh `master`, đang phục vụ `http://127.0.0.1:8088` qua scheduled task `SmartHomeServer_Permanent` và HTTPS công khai qua Tailscale Funnel).
- **Link public DUY NHẤT:** `https://desktop-iavbgcd.tail3020d6.ts.net` (chuyển hướng qua Vercel **KHÔNG** còn được sử dụng nữa; giữ nguyên `vercel.json`, không chạy lệnh `vercel`).
- **Khu làm việc git worktree:** `C:\Users\Dell\datn-wt\` (luôn tạo worktree mới từ `origin/master`, không sửa trực tiếp checkout prod).
- **Bộ in 3D Demo 2 (7 bàn + ảnh) & Bộ kit lắp đặt Demo 2:** `C:\Users\Dell\Desktop\GOI_BAN_GIAO_DO_AN_20261214\04_IN_3D\FILE_IN_3D_DEMO2\` và `C:\Users\Dell\Desktop\GOI_BAN_GIAO_DO_AN_20261214\03_PHAN_CUNG_PCB\BO_LAP_DAT_DEMO2_20261201\`.
- **PCB Hub DIY v3.1:** `C:\Users\Dell\Desktop\GOI_BAN_GIAO_DO_AN_20261214\03_PHAN_CUNG_PCB\MACH_HUB_DIY_v3.1\` (và thiết kế gốc `hardware/kicad/` trong repo).
- **Sách hướng dẫn lắp 3D v7 (56 trang):** `C:\Users\Dell\Desktop\GOI_BAN_GIAO_DO_AN_20261214\05_HUONG_DAN_LAP_3D\HUONG_DAN_LAP_MO_HINH_3D_v7\` (web `/huong-dan-lap`).
- **Báo cáo ĐATN mới nhất & APK:** `C:\Users\Dell\datn-ws\docs\bao_cao\Bao_Cao_DATN_Smart_Home_Voice_AI.{docx,pdf}` (bản sao `C:\Users\Dell\Desktop\GOI_BAN_GIAO_DO_AN_20261214\02_BAO_CAO\docs_bao_cao\`) và APK trong `C:\Users\Dell\Desktop\GOI_BAN_GIAO_DO_AN_20261214\07_APK\`.
  - *Lưu ý chuyển máy:* Các đường dẫn máy `LENOVO` cũ (`C:\Users\LENOVO\Desktop\đồ án tốt nghiệp`, `Desktop\DO_AN_SMART_HOME`, `Desktop\FILE_IN_3D_DEMO2`, `Desktop\BAN_GIAO_DATN_20261128`, `Desktop\in 3 d`, `laptop-6i654f8c.tail3020d6.ts.net`) **không còn tồn tại** trên máy mới `DESKTOP-IAVBGCD`.
- **Dữ liệu runtime ngoài git (cấm di chuyển/xóa):** `C:\Users\Dell\.smarthome_server\` (`data\smarthome.db`, `backups\`, `logs\`, `manual_v6\`, `manual_v7\`, `.env.production`).
- **Python môi trường:** `C:\ProgramData\miniconda3\python.exe` (chạy `pytest -n auto` chỉ trong worktree, tuyệt đối không chạy trong `C:\Users\Dell\datn-ws`).

## 2. Quy tắc bắt buộc cho mọi tác tử

1. **Model và mức suy luận:** Lead dùng `gemini-4-neon-high` thinking `high`; mọi worker và sub-agent dùng `Model inherit` thinking `high`. Không dùng `xhigh`/`max`, không dùng Hydrogen, không dùng Codex hay Cursor.
2. **Ngôn ngữ:** Viết phản hồi và báo cáo bằng tiếng Việt ngắn gọn, rõ ràng, mọi nhận định đều có bằng chứng kiểm chứng thực tế.
3. **Bảo mật tuyệt đối:** Không mở, không in và không commit `.env*`, `.vercel`, `webhook.json`, khóa API, mật khẩu, token hay mã PIN.
4. **An toàn dữ liệu và git:** Không xóa hoặc sửa dữ liệu DB prod, không bấm `"Xóa nhật ký"`, không `git push --force`, không xóa vĩnh viễn tệp trên máy. Push GitHub bằng `gh` (đã đăng nhập `nep94121-lab`) + `git push`; deploy prod phải backup SQLite trước rồi `git pull --ff-only` và khởi động lại `SmartHomeServer_Permanent`.
5. **Mục cấm đụng:** `C:\Users\Dell\.smarthome_server`, `C:\Users\Dell\datn-wt\voices`, `C:\Users\Dell\datn-ws\voices`, `test_audio\giong_*`, `C:\Users\Dell\datn-wt\benmark`, `C:\Users\Dell\.gemini`, nhánh `qrfix-20261110` và mọi nhánh chưa merge.
6. **Chống treo:** Luôn đặt `/schedule` đếm ngược và `--timeout` cho mọi tác vụ dài (`pytest`, nén, build, deploy).
