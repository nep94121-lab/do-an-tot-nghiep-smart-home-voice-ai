# AGENTS.md (Chỉ dẫn tác tử cho dự án Smart Home Voice AI)

Khi bắt đầu phiên làm việc trên project `'đồ án tốt nghiệp'` (`C:\Users\LENOVO\Desktop\đồ án tốt nghiệp`) hoặc thư mục gốc tài sản (`C:\Users\LENOVO\Desktop\DO_AN_SMART_HOME`), hãy đọc trước **`README_BAN_DO_THU_MUC.md`** ngay trong thư mục này để nắm đầy đủ bản đồ tệp và quy trình.

## 1. Vị trí nhanh các thành phần chính

- **Bản đồ chi tiết toàn máy & repo:** `README_BAN_DO_THU_MUC.md` (đồng bộ ở cả `C:\Users\LENOVO\Desktop\đồ án tốt nghiệp\` và `C:\Users\LENOVO\Desktop\DO_AN_SMART_HOME\`).
- **Checkout prod (chỉ đọc, không sửa tay):** `C:\Users\LENOVO\Desktop\đồ án tốt nghiệp` (nhánh `master`, đang phục vụ `http://127.0.0.1:8088` và `https://laptop-6i654f8c.tail3020d6.ts.net`).
- **Khu làm việc git worktree:** `C:\Users\LENOVO\datn-wt\` (luôn tạo worktree mới từ `origin/master`, không sửa trực tiếp checkout prod).
- **Bộ in 3D Demo 2 (7 bàn + ảnh):** `C:\Users\LENOVO\Desktop\FILE_IN_3D_DEMO2\` và bộ kit trọn bộ `C:\Users\LENOVO\Desktop\DO_AN_SMART_HOME\BO_LAP_DAT_DEMO2_20261201\`.
- **PCB Hub DIY v3.1:** `C:\Users\LENOVO\Desktop\DO_AN_SMART_HOME\MACH_HUB_DIY_v3.1\`.
- **Sách hướng dẫn lắp 3D v7 (56 trang):** `C:\Users\LENOVO\Desktop\DO_AN_SMART_HOME\HUONG_DAN_LAP_MO_HINH_3D_v7\` (web `/huong-dan-lap`).
- **Báo cáo ĐATN v7 & APK `v1.1`:** `C:\Users\LENOVO\Desktop\BAN_GIAO_DATN_20261128\`.
- **Dữ liệu runtime ngoài git (cấm di chuyển):** `C:\Users\LENOVO\.smarthome_server\` (SQLite DB, backups, logs, `manual_v6`, `manual_v7`).

## 2. Quy tắc bắt buộc cho mọi tác tử

1. **Model và mức suy luận:** Lead dùng `gemini-4-neon-high` thinking `high`; mọi worker và sub-agent dùng `Model inherit` thinking `high`. Không dùng `xhigh`/`max`, không dùng Hydrogen, không dùng Codex hay Cursor.
2. **Ngôn ngữ:** Viết phản hồi và báo cáo bằng tiếng Việt ngắn gọn, rõ ràng, mọi nhận định đều có bằng chứng kiểm chứng thực tế.
3. **Bảo mật tuyệt đối:** Không mở, không in và không commit `.env*`, `.vercel`, `webhook.json`, khóa API, mật khẩu, token hay mã PIN.
4. **An toàn dữ liệu và git:** Không xóa hoặc sửa dữ liệu DB prod, không bấm `"Xóa nhật ký"`, không `git push --force`, không xóa vĩnh viễn tệp trên máy. Push GitHub qua `schtasks /IT` tương tác; deploy prod phải backup SQLite trước rồi `git pull --ff-only`.
5. **Mục cấm đụng:** `C:\Users\LENOVO\.smarthome_server`, `datn-wt\voices` (và 2 junction `voices`), `test_audio\giong_*`, `datn-wt\benmark`, `Desktop\in 3 d`, `C:\Users\LENOVO\bots`, `Desktop\BA- svđ- trống đồng`, `Desktop\test 4 agron`, `~/.gemini`, `agyhome*`, nhánh `qrfix-20261110` và mọi nhánh chưa merge.
6. **Chống treo:** Luôn đặt `/schedule` đếm ngược và `--timeout` cho mọi tác vụ dài (`pytest`, nén, build, deploy).
