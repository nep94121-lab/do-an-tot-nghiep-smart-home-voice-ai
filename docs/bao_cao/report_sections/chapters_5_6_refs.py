"""Chapters 5, Conclusion, IEEE References & Appendices for the HUST SEEE Graduation Report.

Grounded in verified live telemetry, git HEAD 0961f57, Android APK v1.4 (versionCode 5),
physical soldered Hub DIY v3.1 prototype (5 actuators + 2 sensors + 2 status LEDs),
and the 28 sequential IEEE references from ieee_refs_plan.json.
"""

from __future__ import annotations

import pathlib
from typing import Sequence

from docx.enum.table import WD_ALIGN_VERTICAL, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Cm, Pt, RGBColor

from .docx_helpers import (
    FONT_NAME,
    TEXT_WIDTH_CM,
    ReportBuilder,
    optimize_image_for_docx,
    set_cell_margins,
    set_row_cant_split,
    set_run_font,
    set_table_borders,
)


# Verbatim 28 IEEE references ordered by first sequential appearance across Chapters 1-5
# (embedded directly from ieee_refs_plan.json so builds never depend on external files).
_IEEE_REFERENCES: tuple[str, ...] = (
    'Espressif Systems, "ESP8266EX Technical Reference Manual," Version 1.7, Espressif Systems, 2023. [Online]. Available: https://www.espressif.com/en/support/documents/technical-documents',
    'Google AI for Developers, "Gemini Live API and Google GenAI Python SDK Documentation," Google LLC, 2026. [Online]. Available: https://ai.google.dev/gemini-api/docs',
    'Three.js Authors, "Three.js JavaScript 3D Library Documentation." [Online]. Available: https://threejs.org/docs/',
    'JetBrains and Google Developers, "Kotlin Language Reference and Jetpack Compose Material 3 Guide," Android Developers. [Online]. Available: https://developer.android.com/compose',
    'S. Ramírez, "FastAPI — High Performance Python ASGI Web Framework Documentation," 2026. [Online]. Available: https://fastapi.tiangolo.com/',
    'D. R. Hipp et al., "SQLite Write-Ahead Logging (WAL) and Foreign Key Support Documentation," SQLite Consortium. [Online]. Available: https://www.sqlite.org/wal.html',
    'KiCad Developers Team, "KiCad 10.0 Electronic Design Automation Documentation — Schematic Capture, PCB Layout, and ERC/DRC." [Online]. Available: https://docs.kicad.org/',
    'PlatformIO Labs, "PlatformIO Core Documentation — Espressif 8266 Platform." [Online]. Available: https://docs.platformio.org/en/latest/platforms/espressif8266.html',
    'D. F. Ferraiolo, R. Sandhu, S. Gavrila, D. R. Kuhn, and R. Chandramouli, "Proposed NIST Standard for Role-Based Access Control," ACM Trans. Inf. Syst. Secur., vol. 4, no. 3, pp. 224–274, Aug. 2001.',
    'D. M\'Raihi, S. Machani, M. Pei, and J. Rydell, "TOTP: Time-Based One-Time Password Algorithm," IETF, RFC 6238, May 2011. [Online]. Available: https://datatracker.ietf.org/doc/html/rfc6238',
    'I. Fette and A. Melnikov, "The WebSocket Protocol," IETF, RFC 6455, Dec. 2011. [Online]. Available: https://datatracker.ietf.org/doc/html/rfc6455',
    'OWASP Foundation, "OWASP Application Security Verification Standard (ASVS)," Version 4.0.3, 2021. [Online]. Available: https://owasp.org/www-project-application-security-verification-standard/',
    'NodeMCU Team, "NodeMCU v2 Amica (ESP-12E / CP2102) Hardware Specification and Pinout Reference," GitHub Open Hardware Documentation. [Online]. Available: https://github.com/nodemcu/nodemcu-devkit-v1.0',
    'Aosong Electronics, "DHT11 Digital Humidity and Temperature Sensor Technical Manual," Guangzhou Aosong Electronics Co., Ltd.',
    'Texas Instruments, "LM393 Dual Differential Comparators Datasheet," Texas Instruments Inc. [Online]. Available: https://www.ti.com/product/LM393',
    'TowerPro, "SG90 9g Micro Servo Technical Specifications (4.8–6.0 V DC, 50 Hz PWM)." [Online]. Available: https://www.towerpro.com.tw/product/sg90-7/',
    'Vishay Semiconductors, "1N4001 through 1N4007 General Purpose Plastic Rectifiers Datasheet," Vishay Intertechnology, Inc. [Online]. Available: https://www.vishay.com/en/product/88503/',
    'Jiangsu Changjiang Electronics Technology (CJ) / Unisonic Technologies, "S9013 NPN Epitaxial Silicon Transistor Datasheet (TO-92 Low-Side Switching Driver)."',
    'OASIS Standard, "MQTT Version 3.1.1," OASIS Open, Oct. 2014. [Online]. Available: https://docs.oasis-open.org/mqtt/mqtt/v3.1.1/os/mqtt-v3.1.1-os.html',
    'WHATWG, "Server-Sent Events — HTML Living Standard." [Online]. Available: https://html.spec.whatwg.org/multipage/server-sent-events.html',
    'A. Radford, J. W. Kim, T. Xu, G. Brockman, C. McLeavey, and I. Sutskever, "Robust Speech Recognition via Large-Scale Weak Supervision," in Proc. Int. Conf. Machine Learning (ICML), 2023, pp. 28492–28518.',
    'Prusa Research, "PrusaSlicer Documentation." [Online]. Available: https://help.prusa3d.com/category/prusaslicer_204',
    'Google LLC, "Google Home — Manage People, Permissions, and Routines Help Documentation." [Online]. Available: https://support.google.com/googlehome/answer/9155535 (accessed Jan. 2027).',
    'Amazon.com, "Alexa Developer Official Site and Alexa Routines Guide." [Online]. Available: https://developer.amazon.com/en-US/alexa (accessed Jan. 2027).',
    'Xiaomi Corporation, "Xiaomi Smart Home Hub 2 — Product Specifications." [Online]. Available: https://www.mi.com/global/product/xiaomi-smart-home-hub-2/ (accessed Jan. 2027).',
    'Tuya Inc., "Tuya Global AIoT Platform and Developer Documentation Center." [Online]. Available: https://developer.tuya.com/en/docs/iot (accessed Jan. 2027).',
    'Lumi Vietnam JSC, "Lumi SmartHome Official Portal." [Online]. Available: https://lumi.vn/ (accessed Jan. 2027).',
    'Bkav Corporation, "Bkav SmartHome Official Portal." [Online]. Available: https://smarthome.com.vn/ (accessed Jan. 2027).',
)


_APK_ROW_SPECS: tuple[tuple[str, str], ...] = (
    (
        "apk_01_home_sensors.jpg",
        "(a) Trang chủ & cảm biến\n(ảnh máy ảo v1.x cũ, còn KY-037)",
    ),
    (
        "apk_02_voice_multiturn.jpg",
        "(b) Trợ lý giọng nói 7 lượt\n& xác nhận lệnh tùy chỉnh",
    ),
    (
        "apk_03_guest_rbac.jpg",
        "(c) Phiên Khách Cấp 3 qua QR\n(chỉ hiển thị 2 đèn)",
    ),
)


def _add_unnumbered_h1(rb: ReportBuilder, title: str) -> None:
    """Call add_unnumbered_h1 when available, falling back to add_unnumbered_chapter."""
    fn = getattr(rb, "add_unnumbered_h1", None)
    if callable(fn):
        fn(title)
    else:
        rb.add_unnumbered_chapter(title)


def _resolve_apk_image(
    filename: str,
    demo_dir: pathlib.Path,
    run_dir: pathlib.Path | None = None,
    apk_screens_dir: pathlib.Path | None = None,
) -> pathlib.Path | None:
    """Locate one Android APK screenshot across preferred asset directories."""
    candidates: list[pathlib.Path] = [demo_dir / filename]
    if apk_screens_dir is not None:
        candidates.append(apk_screens_dir / filename)
    if run_dir is not None:
        candidates.append(run_dir / "screens" / filename)
        candidates.append(run_dir / filename)
    for path in candidates:
        if path.is_file():
            return path
    return None


def _add_photo_placeholder(
    rb: ReportBuilder,
    label: str,
    sublabel: str,
    caption: str,
    height_cm: float = 3.8,
    width_cm: float = 14.2,
) -> str:
    """Insert a dashed real-photo placeholder box and numbered Figure caption."""
    rb.add_dashed_box(label, sublabel, height_cm=height_cm, width_cm=width_cm)
    return rb._add_seq_caption("Hình", caption, keep_with_next=False)


def _add_apk_row_3col(
    rb: ReportBuilder,
    items: Sequence[tuple[pathlib.Path | None, str]],
    caption: str,
    col_img_width_cm: float = 4.65,
) -> str:
    """Render 3 Android APK screenshots side-by-side in a borderless 3-column row."""
    ncols = len(items)
    col_w = TEXT_WIDTH_CM / max(ncols, 1)

    tbl = rb.doc.add_table(rows=1, cols=ncols)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl.autofit = False
    set_table_borders(tbl, val="none", sz="0", color="FFFFFF")
    row = tbl.rows[0]
    set_row_cant_split(row)

    for ci, (img_path, subcap) in enumerate(items):
        cell = row.cells[ci]
        cell.width = Cm(col_w)
        cell.vertical_alignment = WD_ALIGN_VERTICAL.TOP
        set_cell_margins(cell, top=30, bottom=30, left=45, right=45)

        p_img = cell.paragraphs[0]
        p_img.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p_img.paragraph_format.first_line_indent = Cm(0)
        p_img.paragraph_format.space_before = Pt(2)
        p_img.paragraph_format.space_after = Pt(3)
        p_img.paragraph_format.line_spacing = 1.0
        p_img.paragraph_format.keep_with_next = True

        if img_path is not None and img_path.is_file():
            embed_path, w_px, h_px, sz = optimize_image_for_docx(
                img_path, rb.optimize_dir, kind="app_ui"
            )
            run = p_img.add_run()
            run.add_picture(str(embed_path), width=Cm(col_img_width_cm))
            rb.embedded_images.append(
                {
                    "source_file": img_path.name,
                    "embedded_file": embed_path.name,
                    "kind": "app_ui",
                    "caption": f"{caption} — {subcap.splitlines()[0]}",
                    "chapter": rb.current_chapter,
                    "width_px": w_px,
                    "height_px": h_px,
                    "size_bytes": sz,
                }
            )
        else:
            r_miss = p_img.add_run("[CHƯA CÓ ẢNH APK]")
            set_run_font(r_miss, size_pt=9.5, italic=True, color=RGBColor(0x64, 0x74, 0x8B))

        for line in subcap.split("\n"):
            p_sub = cell.add_paragraph()
            p_sub.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p_sub.paragraph_format.first_line_indent = Cm(0)
            p_sub.paragraph_format.space_before = Pt(0)
            p_sub.paragraph_format.space_after = Pt(1)
            p_sub.paragraph_format.line_spacing = 1.08
            r_sub = p_sub.add_run(line)
            set_run_font(r_sub, size_pt=9.5, italic=True, color=RGBColor(0x33, 0x41, 0x55))

    return rb._add_seq_caption("Hình", caption, keep_with_next=False)


def build_chapter_5(
    rb: ReportBuilder,
    assets_dir: pathlib.Path,
    run_dir: pathlib.Path | None = None,
    apk_screens_dir: pathlib.Path | None = None,
) -> None:
    """Build Chapter 5: Kết quả thử nghiệm và đánh giá."""
    demo_dir = assets_dir / "demo"

    rb.add_chapter(5, "KẾT QUẢ THỬ NGHIỆM VÀ ĐÁNH GIÁ")
    rb.add_para(
        "Trong Chương 5, em trình bày toàn bộ kết quả thực nghiệm thu được sau khi hoàn thiện hàn lắp bo mạch "
        "vật lý Hub DIY v3.1, nạp firmware thực tế lên NodeMCU ESP8266 v2 Amica (commit 0961f57), triển khai "
        "máy chủ FastAPI v3.9.0 và phát hành ứng dụng di động Android v1.4. Nội dung chương gồm ba phần chính: "
        "Mục 5.1 mô tả cấu hình nguyên mẫu phần cứng đã vận hành thực tế với nguồn 5V 2A; Mục 5.2 trình bày "
        "giao diện Web 3D cùng ba màn hình đại diện của ứng dụng Android kèm ghi chú trung thực về phiên bản ảnh; "
        "Mục 5.3 tổng hợp số liệu kiểm thử trực tuyến, nhật ký sửa lỗi tích hợp, kiểm thử giọng nói tiếng Việt "
        "và đánh giá đối chiếu mức độ hoàn thành so với các mục tiêu đặt ra ở Chương 2."
    )

    # ===== 5.1 KẾT QUẢ HOÀN THIỆN MẠCH ĐIỆN TỬ VÀ NGUYÊN MẪU VẬT LÝ =====
    rb.add_h2("5.1. Kết quả hoàn thiện mạch điện tử và nguyên mẫu vật lý")
    rb.add_para(
        "Bo mạch trung tâm PCB Hub DIY v3.1 kích thước 100 × 80 × 1,6 mm (phíp đồng FR4 một lớp B.Cu, bố trí "
        "7 cầu nhảy JP1–JP7, hồ sơ thiết kế KiCad 10.0 đạt 0 ERC / 0 DRC [7]) đã được gia công, hàn trực tiếp "
        "linh kiện cắm lỗ mặt đồng và lắp đặt hoàn chỉnh NodeMCU ESP8266 v2 Amica [1]. Toàn bộ hệ thống nhận "
        "nguồn ngoài một chiều ổn định 5V 2A qua domino vặn vít J1, được lọc xung dòng đỉnh bởi tụ hóa C1, C2 "
        "(470 µF 16V) và tụ gốm cao tần C3 (100 nF). Firmware biên dịch bằng PlatformIO ở chế độ flash DIO "
        "(board_build.flash_mode = dio, tốc độ giám sát Serial 115200 bps) đã được nạp trực tiếp lên vi điều khiển "
        "và vận hành ổn định trong mạng nội bộ."
    )
    rb.add_para(
        "Trên nguyên mẫu vật lý đang chạy thực tế, em tối ưu cấu hình còn đúng 5 thiết bị chấp hành, 2 cảm biến "
        "môi trường và 2 đèn LED chỉ thị trạng thái ngay trên bo: cửa chính dùng Servo SG90 ở chân D1/GPIO5 "
        "(hiệu chuẩn độ rộng xung 500–2400 µs, CLOSED = 0°, OPEN = 90°) [16]; đèn phòng khách ở chân D0/GPIO16 "
        "đấu Active-HIGH qua điện trở R1 220 Ω; đèn phòng ngủ ở chân D4/GPIO2 đấu Active-LOW qua R2 220 Ω kèm "
        "R7 10 kΩ giữ mức HIGH khi khởi động; máy bơm nước mini 5V điều khiển qua tiếp điểm Relay 1 ở chân "
        "D6/GPIO12 có diode 1N4007 (D1) dập xung ngược; và còi báo động chủ động 5V ở chân D8/GPIO15 lái cực âm "
        "bằng transistor NPN Q1 mã S9013 (TO-92) [18] kèm diode 1N4007 (D2). Cần lưu ý trung thực rằng chữ in lụa "
        "trên bản phôi PCB gốc và dòng chú thích cũ trong tệp esp8266_smarthome.ino:17 còn ghi S8050, trong khi "
        "linh kiện thực tế được hàn trên bo là S9013 NPN tương đương để đảm bảo khả năng chịu dòng cuộn còi."
    )
    rb.add_para(
        "Hai cảm biến vật lý đang hoạt động gồm cảm biến nhiệt độ – độ ẩm DHT11 nối cổng J13 (D2/GPIO4, trở kéo "
        "lên R3 10 kΩ) [14] và cảm biến độ ẩm đất YL-69 kèm mạch so sánh LM393 nối cổng J14 (A0/ADC0, cấp nguồn "
        "bắt buộc 3,3V và lọc nhiễu bằng tụ C7 100 nF) [15]. Hai LED chỉ thị gồm LED xanh D3 báo nguồn +5V qua "
        "R8 1 kΩ và LED đỏ 5 mm D4 STS báo mất kết nối mạng/máy chủ đấu từ chân SD3/GPIO10 (Active-HIGH qua "
        "R11 220 Ω). Các vị trí mở rộng trên phôi PCB gồm J9–J10 (Relay 2), J11–J12 (mạch khuếch đại PAM8403 "
        "và loa 8 Ω) cùng J15 (cảm biến âm thanh KY-037/KY-038) được để trống có chủ đích (DNP) nhằm giảm dòng "
        "đỉnh 5V và tinh gọn nguyên mẫu; toàn bộ luồng thu – phát giọng nói chạy hoàn toàn trên Web và ứng dụng "
        "Android. Hai khung nét đứt dưới đây được giữ lại để bổ sung ảnh chụp trực tiếp bằng camera của nguyên mẫu "
        "vật lý ngoài đời thực."
    )

    _add_photo_placeholder(
        rb,
        label="[ẢNH THỰC TẾ — Sinh viên bổ sung ảnh chụp trực tiếp nguyên mẫu]",
        sublabel="Ảnh chụp cận cảnh bo mạch PCB Hub DIY v3.1 đã hàn mặt đồng, cắm NodeMCU v2 và cấp nguồn 5V 2A tại J1",
        caption="Ảnh thực tế PCB Hub DIY v3.1 sau khi hàn (5V 2A)",
        height_cm=3.8,
    )
    _add_photo_placeholder(
        rb,
        label="[ẢNH THỰC TẾ — Sinh viên bổ sung ảnh chụp trực tiếp nguyên mẫu]",
        sublabel="Ảnh chụp tổng thể mô hình nguyên mẫu hoàn chỉnh (5 chấp hành, 2 cảm biến, 2 LED) khi đang vận hành",
        caption="Ảnh chụp tổng thể mô hình nguyên mẫu hoàn chỉnh khi vận hành",
        height_cm=3.8,
    )

    # ===== 5.2 KẾT QUẢ GIAO DIỆN WEB 3D VÀ ỨNG DỤNG DI ĐỘNG ANDROID v1.4 =====
    rb.add_h2("5.2. Kết quả giao diện Web 3D và ứng dụng di động Android v1.4")
    rb.add_para(
        "Giao diện Web điều khiển của hệ thống được xây dựng trên nền Three.js [3] và kết nối thời gian thực với "
        "máy chủ FastAPI qua WebSocket/SSE, đồng thời tích hợp trợ lý giọng nói sử dụng Gemini Live API [2] và mô "
        "hình nhận dạng tiếng Việt whisper_small [21]. Bên cạnh điều khiển thiết bị và quan sát thông số cảm biến, "
        "hệ thống cung cấp khu vực tự động hóa (hẹn giờ, lịch trình, luật liên kết, lệnh tùy chỉnh), trang quản trị "
        "phân quyền 3 tầng kèm mã QR mời khách và trang mô phỏng đấu nối phần cứng. Hình 5.3 và Hình 5.4 là các "
        "ảnh chụp giao diện sắc nét được giữ nguyên từ phiên kiểm thử Web; Hình 5.5 đến Hình 5.7 là ảnh chụp "
        "giao diện tham chiếu đời trước, được chú thích trung thực rõ những điểm khác biệt so với nguyên mẫu rút gọn."
    )

    rb.add_figure(
        demo_dir / "web_auth_rbac.png",
        "Giao diện quản trị phiên đăng nhập và phân quyền 3 tầng trên Web (mục Quản lý mã QR đang ở trạng thái thu gọn)",
        max_width_cm=13.2,
        max_height_cm=6.2,
        kind="web_ui",
    )
    rb.add_figure(
        demo_dir / "web_automation_panel.png",
        "Giao diện bảng tự động hóa trên Web (ảnh chụp ở trạng thái chờ/rỗng với 4 bộ đếm hiển thị giá trị 0)",
        max_width_cm=13.2,
        max_height_cm=6.2,
        kind="web_ui",
    )
    rb.add_figure(
        demo_dir / "web_3d_desktop_light.png",
        "Giao diện Web 3D tham chiếu đời trước (dropdown hiển thị mẫu thiết kế đầy đủ 15 cổng / 40 dây và mô-đun dự phòng)",
        max_width_cm=12.6,
        max_height_cm=5.8,
        kind="web_ui",
    )
    rb.add_figure(
        demo_dir / "web_3d_door_open.png",
        "Ảnh chụp tham chiếu Web 3D giữa quá trình chuyển trạng thái cửa chính (hoạt ảnh 3D đã xoay 90° nhưng thẻ nút bên dưới chưa kịp làm mới nhãn)",
        max_width_cm=12.6,
        max_height_cm=5.8,
        kind="web_ui",
    )
    rb.add_figure(
        demo_dir / "web_wokwi_pcb_direct.png",
        "Giao diện mô phỏng đấu nối tham chiếu trên Web theo bản vẽ đầy đủ 15 cổng PCB gốc (một số nhãn phía trên/dưới bị cắt bởi khung chụp)",
        max_width_cm=12.6,
        max_height_cm=5.8,
        kind="web_ui",
    )

    rb.add_para(
        "Song song với giao diện Web, ứng dụng di động Android thuần được viết bằng Kotlin và Jetpack Compose "
        "Material 3 [4] (mã gói vn.edu.hust.seee.smarthome). Bản phát hành chính thức đang phân phối qua kênh OTA "
        "nội bộ /api/app/latest là phiên bản v1.4 (versionCode 5, dung lượng 15.955.832 byte, mã băm SHA-256 "
        "rút gọn 1dfa04e13864106a..., phát hành ngày 31/12/2026), kế thừa trình xem nhẹ /view3d trong WebView "
        "(từ v1.3) và cơ chế tự cập nhật trong ứng dụng (từ v1.2). Điểm cải tiến quan trọng của v1.4 (commit 57d49fe) "
        "là sinh mã client_id mới mỗi lần mở ứng dụng và bù lệch đồng hồ client_ts_ms so với máy chủ, loại bỏ triệt "
        "để lỗi công tắc tự hoàn tác do gói tin cũ (stale_ignored). Ba ảnh chụp màn hình ứng dụng Android được xếp "
        "ngang trên một hàng ở Hình 5.8 để dễ quan sát; riêng ảnh (a) là ảnh chụp kiểm thử máy ảo đời trước (v1.x) "
        "nên vẫn còn thẻ cảm biến KY-037 và bộ đếm 0/6, trong khi bản nguyên mẫu thực tế chỉ dùng 5 chấp hành và 2 cảm biến."
    )

    apk_items: list[tuple[pathlib.Path | None, str]] = [
        (_resolve_apk_image(fname, demo_dir, run_dir, apk_screens_dir), subcap)
        for fname, subcap in _APK_ROW_SPECS
    ]
    _add_apk_row_3col(
        rb,
        apk_items,
        caption="Ba màn hình đại diện ứng dụng Android (a) Trang chủ cảm biến v1.x cũ, (b) Hội thoại giọng nói 7 lượt, (c) Khách Cấp 3 qua QR",
        col_img_width_cm=4.65,
    )

    # ===== 5.3 KẾT QUẢ KIỂM THỬ THỰC NGHIỆM VÀ ĐÁNH GIÁ =====
    rb.add_h2("5.3. Kết quả kiểm thử thực nghiệm và đánh giá")
    rb.add_para(
        "Tại thời điểm kiểm chứng trực tiếp ngày 01/01/2027 (nhánh master, commit 0961f57), máy chủ FastAPI v3.9.0 [5] "
        "chạy trên môi trường Python 3.14.10 (cổng 8088, kết hợp kênh Tailscale HTTPS) ở trạng thái healthy, cơ sở "
        "dữ liệu SQLite 3.54.1 bật chế độ WAL gồm 26 bảng [6], dịch vụ nhận dạng giọng nói sẵn sàng (stt_warm = true, "
        "mô hình whisper_small, thời gian khởi động nguội 2.543,2 ms), mô hình thoại trực tiếp là gemini-3.8-live "
        "với giọng đọc duy nhất Aoede. Kiểm tra bảo mật tại điểm cuối GET /api/state khi không đính kèm token hoặc "
        "khóa phần cứng trả về đúng HTTP 401 Unauthorized, xác nhận cơ chế khóa truy cập RBAC theo chuẩn OWASP ASVS [12] "
        "hoạt động chính xác."
    )
    rb.add_para(
        "Trên phần cứng thật, nút vi điều khiển esp8266_node_01 (địa chỉ nội bộ 192.168.2.249) duy trì trạng thái "
        "ONLINE, hardware_attached = true, lwt_online = true, offline_mode = false, thời gian chờ heartbeat là 30,0 s, "
        "chỉ số RSSI đạt -37 dBm lúc 22:11 ngày 01/01/2027 (dao động -37 đến -38 dBm; phiên đo trước khi đặt xa bộ "
        "phát đạt -61 dBm). Đáng chú ý, bộ đếm offline_resync_count bằng 0 cho thấy sau các bản vá, mạch không còn "
        "tự kích hoạt máy bơm tưới cây khi mới khởi động lại. Số liệu cảm biến đo trực tiếp ở phiên kiểm chứng là "
        "DHT11 đạt 22,2 °C và 66 %RH (phiên 31/12/2026 ghi nhận 25,8 °C và 62 %RH), cảm biến độ ẩm đất LM393/YL-69 "
        "đọc mức 0 % (đất khô). Quá trình tích hợp phần cứng – phần mềm đã phát hiện và khắc phục triệt để sáu lỗi "
        "kỹ thuật thực tế như tổng hợp trong Bảng 5.1."
    )

    rb.add_table(
        "Nhật ký chẩn đoán và khắc phục các lỗi tích hợp thực tế trên nhánh chính",
        ["Hạng mục / Commit", "Hiện tượng thực tế", "Giải pháp đã triển khai", "Kết quả xác minh"],
        [
            (
                "Payload ESP8266 & tràn millis() (fc51bbb)",
                "GET /api/state mang bản đồ client_seqs phình to gây áp lực RAM ESP8266; phép trừ millis() 32-bit bị underflow khiến bơm/còi tự ngắt sớm",
                "Rút gọn payload phần cứng xuống 852–1.539 B cho X-Hardware-Key; sửa điều kiện hết hạn trong offline_fsm.h an toàn tràn 32-bit",
                "ESP8266 đồng bộ ổn định, không reset, thời gian ngắt bơm/còi chính xác",
            ),
            (
                "Hoàn tác công tắc Android v1.4 (57d49fe)",
                "Khi mở lại app Android và gạt công tắc, trạng thái bật bị trả về tắt do gói tin bị đánh dấu stale_ignored",
                "Tạo client_id mới mỗi phiên mở app, bù lệch đồng hồ client_ts_ms trong DeviceSyncReconciler.kt và SnapshotParser.kt",
                "Phát hành APK v1.4 (versionCode 5), đồng bộ công tắc hai chiều ổn định",
            ),
            (
                "Hiệu chuẩn Servo SG90 (99ea5fc, 077b9f1)",
                "Hành trình quay không đủ góc 90° hoặc ngược chiều chốt cửa thực tế",
                "Gắn xung doorServo.attach(D1, 500, 2400, 500) và chuẩn hóa góc CLOSED = 0°, OPEN = 90°",
                "Đóng/mở cơ khí dứt khoát đúng hành trình thiết kế",
            ),
            (
                "Bơm tự bật khi boot/online (44d6b95, 3a23010)",
                "Đất khô (0 %) làm logic soil_auto_offline tự bật máy bơm khi vừa khởi động hoặc vẫn đang online",
                "Chỉ cho phép soil_auto_offline chạy khi mất kết nối thực sự ≥ 15 s (WIFI_AP_FALLBACK_AFTER_MS = 15000UL)",
                "offline_resync_count = 0, hết hiện tượng bơm tự bật/tắt liên tục",
            ),
            (
                "Chẩn đoán LED đỏ D4 STS (0961f57)",
                "Cần tách biệt lỗi phần cứng LED D4 (SD3/GPIO10) với lỗi trạng thái mạng",
                "Bổ sung lệnh Serial STATUS_LED_ON/OFF/AUTO cùng lệnh HW_DIAG kiểm tra nhanh",
                "Kiểm tra cưỡng bức ON/OFF và trả về AUTO thành công qua UART",
            ),
            (
                "OTP Gmail thật & nạp .env (fc51bbb)",
                "Cần gửi mã OTP đặt lại mật khẩu qua Gmail thật và hiển thị rõ lỗi SMTP/API khi thất bại",
                "Tích hợp gws CLI + danh sách cho phép REAL_EMAIL_ALLOWLIST, tự nạp lại .env.production trong run_server_headless.ps1",
                "HTTP 200, sent_real_gmail = true, thành công 2/2 tài khoản Gmail thử nghiệm",
            ),
        ],
        col_widths_cm=[3.2, 4.1, 4.6, 3.1],
        font_pt=8.7,
    )

    rb.add_para(
        "Bên cạnh việc vận hành trực tiếp với phần cứng, em thực hiện bộ kiểm thử tự động pytest (trên tổng 118 tệp "
        "kiểm thử test_*.py trong kho mã nguồn), kiểm thử luồng điều khiển tay/tự động hóa trên Web Cấp 1, kiểm thử "
        "phát thanh Aoede live và kiểm thử nhận dạng tệp WAV tiếng Việt thật. Toàn bộ số liệu đo thực tế được trình "
        "bày ở Bảng 5.2. Riêng xác thực OTP qua Gmail thật theo cơ chế TOTP [10] và gws CLI chỉ được phép gửi tới "
        "2 tài khoản Gmail đã xác thực trong danh sách cho phép REAL_EMAIL_ALLOWLIST nhằm đảm bảo an toàn dữ liệu và "
        "quyền riêng tư."
    )

    rb.add_table(
        "Tổng hợp kết quả kiểm thử tự động, phần cứng, giọng nói và OTP thực nghiệm",
        ["Hạng mục kiểm thử", "Phạm vi và dữ liệu đo", "Kết quả", "Nhận xét kỹ thuật"],
        [
            (
                "pytest nhánh chính (Python 3.14.10)",
                "test_offline_board_behavior, test_away_mode_policy, test_phase5_r3_otp_email, test_phase6_r1_allowlist_isolation",
                "80 passed\n(40,89 s)",
                "4 cảnh báo không nghiêm trọng; Python 3.11 ngoài PATH không chạy được do cú pháp f-string mới ở vietnamese_policy.py:1724",
            ),
            (
                "pytest QR / Khách Cấp 3",
                "test_milestone_m2_qr_guest.py và test_phase7_guest_qr.py",
                "31 passed\n(64,71 s)",
                "Truy cập /guest thiếu token bị chặn cứng HTTP 403",
            ),
            (
                "Logic cửa ngoại tuyến firmware",
                "Kiểm tra khóa cứng mở cửa khi mất mạng, giới hạn bơm ≤ 120 s và còi ≤ 30 s",
                "14 passed",
                "Đảm bảo trạng thái an toàn tối thiểu khi ngắt kết nối máy chủ",
            ),
            (
                "Web Cấp 1 & 5 thiết bị thật",
                "Bật/tắt đèn PK, đèn PN, mở/đóng cửa SG90, bơm (~1,5 s), còi (~1,5 s); audit_logs ID 69119–69129",
                "5/5 đạt",
                "Không lỗi console hay HTTP ≥ 400; kết thúc đều về OFF/CLOSED",
            ),
            (
                "Luật liên kết & CRUD lệnh tùy chỉnh",
                "IF Đèn phòng khách=OFF tắt Đèn phòng ngủ (ID 69132–69133); tạo/xóa lệnh tạm (ID 69135–69139)",
                "Đạt\n(+0,9 ms)",
                "Độ trễ lan truyền luật liên kết trên máy chủ dưới 1 ms",
            ),
            (
                "Trợ lý text (/api/text_command)",
                "4 lệnh: bật đèn PK, hỏi nhiệt độ, mở cửa chính, tắt tất cả (ID 69143–69151)",
                "4/4 HTTP 200",
                "Thời gian phản hồi 465–1.194 ms, trả đúng nhiệt độ 25,8 °C phiên đo",
            ),
            (
                "TTS giọng Aoede live",
                "/api/voice/aoede_phrase; kiểm tra chặn câu ngoài allowlist khi chưa đăng nhập",
                "HTTP 200\n(67,5 ms)",
                "Trả 111.524 B âm thanh thật; yêu cầu không hợp lệ bị chặn HTTP 400",
            ),
            (
                "STT WAV tiếng Việt (whisper_small)",
                "4 tệp WAV qua transcribe_vietnamese_audio: bật đèn PK, hỏi nhiệt độ, tắt tất cả, mở cửa",
                "3/4 đạt",
                "Ca 06_mo_cua.wav (56 KB, 2.041,0 ms) bị cổng gate_short_uncorrob:whisper_small cắt (is_noise = true)",
            ),
            (
                "OTP Gmail thật\n(REAL_EMAIL_ALLOWLIST)",
                "Gửi và xác thực mã OTP đặt lại mật khẩu qua gws CLI với 2 tài khoản Gmail đã xác thực",
                "2/2 đạt",
                "HTTP 200, sent_real_gmail = true, tự nạp lại .env.production",
            ),
        ],
        col_widths_cm=[3.9, 4.2, 2.2, 4.7],
        font_pt=8.6,
        center_cols=(2,),
    )

    rb.add_para(
        "Kết quả nhận dạng giọng nói STT đạt 3/4 câu lệnh tiếng Việt thật cho thấy hạn chế cụ thể cần ghi nhận trung "
        "thực: câu lệnh rất ngắn 06_mo_cua.wav (dung lượng 56 KB, hai âm tiết) bị bộ lọc chống nhiễu "
        "gate_short_uncorrob:whisper_small gán nhãn is_noise = true và loại bỏ trước khi đưa tới bộ phân tích lệnh. "
        "Ngoài ra, ba giới hạn kiểm thử chưa thể xác minh trực tiếp trong phiên gồm: việc triển khai tự động lên "
        "Vercel chưa xác nhận do CLI vercel.cmd đang ở trạng thái đăng xuất; đo trực tiếp độ trễ chân GPIO bằng cách "
        "hỏi liên tục /offline/status chu kỳ 250 ms gây nghẽn web server đơn luồng của ESP8266 (37/69 yêu cầu quá "
        "thời gian chờ) nên chuyển sang đối chiếu qua audit_logs trong SQLite; và giao diện trình duyệt hiện thu âm "
        "micro trực tiếp nên 4 tệp WAV được kiểm qua hàm production transcribe_vietnamese_audio thay vì tải lên qua UI."
    )
    rb.add_para(
        "Khi đặt cạnh các nền tảng nhà thông minh thương mại đã khảo sát ở Chương 4, mô hình của đồ án không thay thế "
        "các sản phẩm đạt chứng nhận an toàn điện 220V AC hoặc hệ sinh thái đa giao thức Zigbee/Matter, nhưng nổi bật "
        "ở tính minh bạch toàn phần từ mạch in PCB đến mã nguồn, chi phí phần cứng thấp, khả năng chạy hoàn toàn độc "
        "lập trên mạng nội bộ với cơ chế khóa cửa ngoại tuyến và phân quyền QR động 10 giây. Việc lược bỏ PAM8403, "
        "Relay 2 và KY-037 khỏi nguyên mẫu thật giúp giảm tải nguồn 5V 2A và hạn chế nhiễu âm, đổi lại âm thanh phản "
        "hồi phải phát qua loa điện thoại hoặc trình duyệt. Bảng 5.3 tổng hợp mức độ hoàn thành so với mục tiêu Chương 2."
    )

    rb.add_table(
        "Đánh giá mức độ hoàn thành mục tiêu của Đồ án Tốt nghiệp",
        ["Hạng mục", "Mục tiêu đặt ra", "Kết quả đạt được thực tế", "Trạng thái"],
        [
            (
                "PCB Hub DIY v3.1",
                "Bo mạch gọn, chân an toàn boot, tích hợp bảo vệ tải, không dùng breadboard",
                "Đã gia công hàn mặt đồng, cấp nguồn 5V 2A tại J1, hoạt động với 5 chấp hành, 2 cảm biến và 2 LED (J9–J12, J15 để trống DNP)",
                "Hoàn thành\n(đã hàn chạy thật)",
            ),
            (
                "Firmware ESP8266",
                "Lưu Wi-Fi động bằng LittleFS, khóa cửa và tự ngắt tải khi mất kết nối",
                "Đã nạp commit 0961f57 chạy ONLINE (-37 dBm), SG90 500–2400 µs, chống tràn millis(), trễ 15 s offline trước bơm, lệnh chẩn đoán D4 STS",
                "Hoàn thành\n(đã nạp chạy thật)",
            ),
            (
                "Máy chủ FastAPI & SQLite",
                "Điều khiển tập trung, lưu trữ bền vững, tự động hóa đa dạng",
                "FastAPI v3.9.0 + SQLite 3.54.1 WAL (26 bảng), luật liên kết +0,9 ms, 80 passed pytest nhánh chính và 31 passed QR/Khách",
                "Hoàn thành",
            ),
            (
                "Trợ lý giọng nói tiếng Việt",
                "Hiểu lệnh tự nhiên, phản hồi giọng nói thật, tạo lệnh tùy chỉnh 1 lần xác nhận",
                "Gemini 3.8 Live + giọng Aoede (67,5 ms, 111.524 B) + whisper_small (3/4 WAV đạt; ghi nhận điểm cần chỉnh với câu ngắn)",
                "Hoàn thành",
            ),
            (
                "Bảo mật RBAC & OTP Gmail",
                "Phân quyền 3 tầng, mã QR động chống chụp lại, khôi phục mật khẩu OTP",
                "GET /api/state thiếu token trả 401; /guest thiếu token trả 403; OTP Gmail thật qua gws CLI đạt 2/2 tài khoản REAL_EMAIL_ALLOWLIST",
                "Hoàn thành",
            ),
            (
                "Giao diện Web 3D & Android",
                "Điều khiển trực quan trên máy tính/điện thoại và cập nhật dễ dàng",
                "Web 3D chạy LAN/Tailscale; Android APK v1.4 (versionCode 5, 15.955.832 B) có OTA, /view3d và bù lệch đồng hồ đồng bộ",
                "Hoàn thành\n(v1.4 OTA)",
            ),
            (
                "Hồ sơ ảnh chụp nguyên mẫu",
                "Hoàn thiện bộ ảnh chụp trực tiếp sản phẩm thực tế trong báo cáo",
                "Nguyên mẫu đã vận hành 5V 2A; giữ 2 khung Hình 5.1–5.2 để sinh viên chèn ảnh chụp camera trực tiếp trước khi in nộp",
                "Cần bổ sung ảnh",
            ),
        ],
        col_widths_cm=[3.2, 3.8, 5.5, 2.5],
        font_pt=8.8,
        center_cols=(3,),
    )

    rb.add_para(
        "Kết luận Chương 5: Toàn bộ chuỗi phần cứng – firmware – máy chủ – giao diện Web 3D – ứng dụng Android v1.4 "
        "đã được tích hợp, vận hành thực tế và kiểm chứng bằng số liệu đo độc lập tại commit 0961f57. Các lỗi quan trọng "
        "khi ghép nối mạch thật (tràn số millis(), hành trình SG90, tự bật bơm khi boot, phình tải /api/state và hoàn tác "
        "công tắc trên Android) đều đã được xử lý triệt để. Những hạn chế còn lại như cổng lọc STT câu rất ngắn, mức "
        "điện áp mô hình 5V DC và hai khung ảnh chụp thực tế được ghi nhận rõ ràng để làm cơ sở đánh giá ở phần Kết luận."
    )


def build_conclusion(rb: ReportBuilder) -> None:
    """Build unnumbered KẾT LUẬN section (no chapter number per SEEE standard)."""
    _add_unnumbered_h1(rb, "KẾT LUẬN")

    rb.add_h2("Kết luận chung")
    rb.add_para(
        "Sau quá trình nghiên cứu, thiết kế và thực nghiệm, đồ án đã hoàn thiện hệ thống nhà thông minh điều khiển "
        "bằng giọng nói tiếng Việt tích hợp mô hình 3D và ứng dụng Android v1.4. Về phần cứng, nguyên mẫu vật lý "
        "trên bo PCB Hub DIY v3.1 (100 × 80 mm) đã được hàn mặt đồng, cấp nguồn 5V 2A tại domino J1 và nạp firmware "
        "commit 0961f57 lên NodeMCU ESP8266 v2 Amica. Hệ thống vận hành ổn định 5 thiết bị chấp hành (cửa Servo SG90 "
        "500–2400 µs, đèn phòng khách D0 Active-HIGH, đèn phòng ngủ D4 Active-LOW, máy bơm qua Relay 1 có diode 1N4007, "
        "còi 5V qua transistor S9013 có diode 1N4007), 2 cảm biến (DHT11 và LM393/YL-69 cấp 3,3V) cùng 2 LED chỉ thị "
        "(LED nguồn xanh D3 và LED báo mất mạng đỏ D4 STS trên SD3/GPIO10)."
    )
    rb.add_para(
        "Về phần mềm, máy chủ FastAPI v3.9.0 kết hợp cơ sở dữ liệu SQLite 3.54.1 chế độ WAL (26 bảng) đã đáp ứng "
        "đầy đủ luồng điều khiển thủ công, tự động hóa đa dạng (hẹn giờ, lịch trình, luật liên kết đạt độ trễ +0,9 ms, "
        "lệnh tùy chỉnh xác nhận một lần), trợ lý giọng nói Gemini 3.8 Live giọng Aoede (phản hồi TTS 67,5 ms) và nhận "
        "dạng whisper_small. Hệ thống thực thi nghiêm ngặt phân quyền 3 tầng (Chủ nhà, Thành viên, Khách qua mã QR động "
        "TOTP 10 giây) cùng đặt lại mật khẩu OTP qua Gmail thật với danh sách cho phép REAL_EMAIL_ALLOWLIST. Kết quả "
        "kiểm thử tự động đạt 80 passed trên nhánh chính, 31 passed cho phân hệ QR/Khách, 14 passed cho logic cửa "
        "ngoại tuyến firmware và đồng bộ ổn định với ứng dụng Android v1.4 (versionCode 5)."
    )

    rb.add_h2("Hạn chế còn tồn tại")
    rb.add_bullet(
        "Quy mô điện áp mô hình thử nghiệm: ",
        "Phần cứng hiện tại làm việc ở điện áp một chiều 5V DC / 3,3V DC để đảm bảo an toàn khi trình diễn, chưa "
        "đóng cắt trực tiếp các thiết bị điện lưới xoay chiều 220V AC trong hộ gia đình thực tế.",
    )
    rb.add_bullet(
        "Thu – phát âm thanh phụ thuộc thiết bị người dùng: ",
        "Do đã lược bỏ mạch khuếch đại PAM8403, Relay 2, loa 8 Ω và cảm biến âm thanh KY-037 khỏi nguyên mẫu hàn thật "
        "(giữ cổng dự phòng DNP trên PCB), việc ra lệnh và nghe phản hồi giọng nói hiện thực hiện qua micro/loa của "
        "điện thoại Android hoặc trình duyệt Web.",
    )
    rb.add_bullet(
        "Độ nhạy của cổng lọc STT với câu lệnh rất ngắn: ",
        "Khi kiểm thử với tệp WAV thật bằng whisper_small, 3/4 câu đạt chính xác nhưng câu 2 âm tiết 06_mo_cua.wav "
        "bị cổng gate_short_uncorrob:whisper_small phân loại nhầm là nhiễu và cắt bỏ.",
    )
    rb.add_bullet(
        "Hoàn thiện tài liệu trực quan và kiểm chứng ngoài phạm vi phiên: ",
        "Báo cáo vẫn còn 2 khung chờ ảnh chụp camera trực tiếp của nguyên mẫu vật lý (Hình 5.1 và Hình 5.2), chưa hoàn "
        "tất lắp ráp toàn bộ vỏ in 3D thương phẩm, chưa xác nhận trạng thái triển khai mới trên Vercel do CLI đang đăng xuất "
        "và ảnh chụp Web 3D/APK (a) còn chứa một số chi tiết giao diện tham chiếu đời trước.",
    )

    rb.add_h2("Hướng phát triển")
    rb.add_bullet(
        "Mở rộng phần cứng dự phòng và vỏ in 3D: ",
        "Lắp bổ sung các cổng DNP J9–J12 (Relay 2, PAM8403, loa 8 Ω) và J15 (KY-037) khi nâng cấp nguồn cấp độc lập; "
        "hoàn thiện bộ vỏ in 3D PLA gọn kín kèm giá đỡ cố định bo mạch và cảm biến.",
    )
    rb.add_bullet(
        "Tăng cường an toàn điện và bảo vệ nguồn: ",
        "Bổ sung diode chống ngược cực Schottky 1N5822 kết hợp cầu chì tự phục hồi (PTC) ở ngõ vào 5V J1; khi mở rộng "
        "sang tải 220V AC cần thiết kế bo rơ-le cách ly quang có khe cách điện đạt chuẩn công nghiệp.",
    )
    rb.add_bullet(
        "Nâng cấp bảo mật mạng nội bộ và giao thức: ",
        "Áp dụng mã hóa TLS cục bộ kết hợp MQTT broker riêng có xác thực chứng chỉ thay cho HTTP nội bộ giữa ESP8266 "
        "và máy chủ, đồng thời tối ưu cập nhật firmware từ xa qua mạng (OTA) có kiểm tra chữ ký.",
    )
    rb.add_bullet(
        "Cải tiến VAD và nhận dạng giọng nói câu ngắn: ",
        "Tinh chỉnh ngưỡng cổng lọc nhiễu gate_short_uncorrob kết hợp danh sách từ khóa điều khiển ngắn đặc thù tiếng "
        "Việt (như \"mở cửa\", \"tắt đèn\") để cải thiện tỷ lệ nhận dạng từ 3/4 lên mức ổn định cao hơn; xa hơn có thể "
        "tích hợp nhận dạng từ khóa đánh thức chạy cục bộ trên dòng vi điều khiển ESP32-S3.",
    )

    rb.add_h2("Kiến nghị và đề xuất")
    rb.add_para(
        "Đối với việc sử dụng mô hình trong giảng dạy và trình diễn học thuật, em kiến nghị giữ nguyên giới hạn nguồn "
        "5V 2A ổn định và thực hiện đầy đủ thao tác rút cáp micro-USB trước khi cấp nguồn ngoài tại J1, đồng thời kiểm "
        "tra nhanh trạng thái đèn đỏ D4 STS cùng lệnh HW_DIAG qua Serial khi di chuyển mô hình sang mạng Wi-Fi mới. "
        "Trước khi nhân rộng ra môi trường thực tế có nhiều người dùng, cần hoàn thiện kiểm thử hồi quy giao diện cho "
        "bộ thẻ thiết bị rút gọn, bật sao lưu định kỳ cơ sở dữ liệu SQLite và duy trì nguyên tắc quản lý bí mật môi "
        "trường tách biệt khỏi kho mã nguồn."
    )


# Backwards-compatible alias in case external callers still import build_chapter_6.
build_chapter_6 = build_conclusion


def build_references(
    rb: ReportBuilder,
    comparison_sources_path: pathlib.Path | None = None,
) -> None:
    """Build unnumbered IEEE TÀI LIỆU THAM KHẢO with hanging indent (28 verbatim entries)."""
    del comparison_sources_path  # Intentionally unused: all 28 IEEE refs are embedded verbatim.
    _add_unnumbered_h1(rb, "TÀI LIỆU THAM KHẢO")

    for idx, ref_text in enumerate(_IEEE_REFERENCES, start=1):
        p = rb.doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.LEFT
        p.paragraph_format.left_indent = Cm(0.95)
        p.paragraph_format.first_line_indent = Cm(-0.95)
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(4.0)
        p.paragraph_format.line_spacing = 1.15
        r_num = p.add_run(f"[{idx}]\t")
        set_run_font(r_num, size_pt=12, bold=True, font_name=FONT_NAME)
        r_body = p.add_run(ref_text)
        set_run_font(r_body, size_pt=12, bold=False, font_name=FONT_NAME)


def build_appendix(rb: ReportBuilder) -> None:
    """Build unnumbered PHỤ LỤC containing Appendix A, B, and C."""
    _add_unnumbered_h1(rb, "PHỤ LỤC")

    # ===== PHỤ LỤC A =====
    rb.add_h2("Phụ lục A. Bảng ánh xạ chân GPIO và đầu nối PCB Hub DIY v3.1")
    rb.add_para(
        "Bảng dưới đây tổng hợp toàn bộ ánh xạ chân vi điều khiển NodeMCU ESP8266 v2 Amica và 15 cổng kết nối "
        "J1–J15 trên thiết kế gốc bo mạch PCB Hub DIY v3.1, phân tách minh bạch giữa phần đang vận hành trên "
        "nguyên mẫu vật lý và các vị trí để trống dự phòng (DNP).",
        indent_cm=0.0,
    )
    rb.add_table(
        None,
        ["Cổng / Chân", "GPIO MCU", "Macro / Netlist", "Chức năng & Ghi chú kỹ thuật", "Trạng thái nguyên mẫu"],
        [
            ("J1 (1–2)", "VIN / GND", "PWR_5V_IN", "Domino nguồn ngoài +5V 2A, lọc C1/C2 470 µF + C3 100 nF", "Đang dùng"),
            ("D3 (bo)", "VIN → GND", "LED_PWR_GRN", "LED xanh 3 mm báo nguồn +5V qua R8 1 kΩ", "Đang dùng"),
            ("J3 (1–3)", "D1 / GPIO5", "PIN_MAIN_DOOR_SERVO", "Servo SG90 cửa chính, xung 500–2400 µs (0°/90°)", "Đang dùng"),
            ("J4 (1–2)", "D0 / GPIO16", "PIN_LIVING_LIGHT", "Đèn LED phòng khách, Active-HIGH qua R1 220 Ω", "Đang dùng"),
            ("J5 (1–2)", "D4 / GPIO2", "PIN_BEDROOM_LIGHT", "Đèn LED phòng ngủ, Active-LOW qua R2 220 Ω + R7 10 kΩ", "Đang dùng"),
            ("J7 (1–3)", "D6 / GPIO12", "PIN_GARDEN_PUMP", "Điều khiển cuộn Relay 1 (5V, Active-HIGH)", "Đang dùng"),
            ("J8 (1–2)", "Tiếp điểm NO", "RLY1_SW", "Đóng cắt +5V từ Relay 1 (COM–NO) ra bơm", "Đang dùng"),
            ("J2 (1–2)", "PUMP_5V", "PUMP_OUT", "Domino máy bơm 5V + diode dập xung D1 1N4007", "Đang dùng"),
            ("J6 (1–2)", "D8 / GPIO15", "PIN_ALARM_SIREN", "Còi 5V low-side Q1 S9013 (NPN) + R9/R10 + D2 1N4007", "Đang dùng"),
            ("J13 (1–3)", "D2 / GPIO4", "PIN_DHT11", "Cảm biến DHT11 3,3V + trở kéo lên R3 10 kΩ", "Đang dùng"),
            ("J14 (1–3)", "A0 / ADC0", "PIN_SOIL_MOISTURE", "LM393/YL-69 cấp nghiêm ngặt 3,3V + lọc C7 100 nF", "Đang dùng"),
            ("D4 STS (bo)", "SD3 / GPIO10", "PIN_STATUS_LED", "LED đỏ 5 mm báo mất mạng, Active-HIGH R11 220 Ω, flash DIO", "Đang dùng"),
            ("J9 (1–3)", "D7 / GPIO13", "PIN_SPEAKER_AMP", "Cuộn Relay 2 (PC817) đóng cắt nguồn mạch khuếch đại loa", "DNP dự phòng"),
            ("J10 (1–2)", "Tiếp điểm NO", "RLY2_SW", "Đóng cắt nhánh AMP_5V sang J11", "DNP dự phòng"),
            ("J11 (1–2)", "AMP_5V", "PAM8403_PWR", "Nguồn +5V cho PAM8403 kèm C6 100 nF, C9 100 µF", "DNP dự phòng"),
            ("J12 (1–2)", "D3 / GPIO0", "PIN_AUDIO_PWM", "Ngõ âm tần qua C4/R5/R6/C5 (giữ INPUT an toàn boot)", "DNP dự phòng"),
            ("J15 (1–3)", "D5 / GPIO14", "PIN_KY037_DO", "Cảm biến âm thanh KY-037/KY-038 (ngõ DO 3,3V)", "DNP dự phòng"),
        ],
        col_widths_cm=[2.0, 2.1, 3.9, 4.7, 2.3],
        font_pt=8.4,
        center_cols=(0, 1, 4),
    )

    # ===== PHỤ LỤC B =====
    rb.add_h2("Phụ lục B. Bảng đấu nối dây nguyên mẫu vật lý hoàn thiện")
    rb.add_para(
        "Phụ lục B chỉ liệt kê các dây nối đang lắp đặt và vận hành thực tế trên nguyên mẫu vật lý (5 thiết bị chấp "
        "hành, 2 cảm biến, 2 LED chỉ thị trên bo và nguồn 5V 2A tại J1). Các đường dây thuộc nhánh dự phòng DNP "
        "(PAM8403, Relay 2, loa 8 Ω, KY-037) không đưa vào bảng lắp ráp thực tế. Lưu ý: Q1 hàn thực tế là S9013 NPN "
        "(in lụa bo gốc ghi S8050); đèn phòng khách D0 đấu Active-HIGH, đèn phòng ngủ D4 đấu Active-LOW.",
        indent_cm=0.0,
    )
    rb.add_table(
        None,
        ["TT", "Đầu nối PCB", "Thiết bị / Chân đích", "Lưới / Cực tính", "Ghi chú an toàn"],
        [
            ("1", "J1.1", "Nguồn 5V 2A (+5V)", "VIN (+5V)", "Rút USB trước khi cấp nguồn ngoài"),
            ("2", "J1.2", "Nguồn 5V 2A (GND)", "GND chung", "Nối chung mass toàn hệ thống"),
            ("3", "J3.1", "Servo SG90 (PWM vàng/cam)", "D1 / GPIO5", "500–2400 µs (CLOSED=0°, OPEN=90°)"),
            ("4", "J3.2", "Servo SG90 (VCC đỏ)", "VIN (+5V, lọc C1)", "Tránh sụt áp làm reset ESP8266"),
            ("5", "J3.3", "Servo SG90 (GND nâu/đen)", "GND", "Đi cặp sát dây nguồn"),
            ("6", "J4.1", "LED phòng khách (Anode +)", "D0 / GPIO16 qua R1 220 Ω", "Active-HIGH (mức 1 = sáng)"),
            ("7", "J4.2", "LED phòng khách (Cathode -)", "GND", "Không bỏ qua điện trở R1"),
            ("8", "J5.1", "LED phòng ngủ (Anode +)", "+3V3 qua R2 220 Ω", "Nguồn treo +3,3V an toàn boot"),
            ("9", "J5.2", "LED phòng ngủ (Cathode -)", "D4 / GPIO2 + R7 10 kΩ", "Active-LOW (mức 0 = sáng)"),
            ("10", "J7.1", "Relay 1 bơm (VCC)", "VIN (+5V)", "Cấp từ nhánh nguồn 5V lọc C2"),
            ("11", "J7.2", "Relay 1 bơm (GND)", "GND", "Mass chung với PCB"),
            ("12", "J7.3", "Relay 1 bơm (IN)", "D6 / GPIO12", "Active-HIGH"),
            ("13", "J8.1", "Relay 1 bơm (COM)", "VIN (+5V)", "Chân chung tiếp điểm công suất"),
            ("14", "J8.2", "Relay 1 bơm (NO)", "PUMP_5V → J2.1 + D1", "Thường mở, ngắt khi boot"),
            ("15", "J2.1", "Máy bơm mini 5V (+)", "PUMP_5V (sau Relay 1)", "Gắn D1 1N4007 song song ngược"),
            ("16", "J2.2", "Máy bơm mini 5V (-)", "GND (cực A diode D1)", "Tự ngắt tối đa sau 120 s"),
            ("17", "J6.1", "Còi chủ động 5V (+)", "+5V (cực K diode D2)", "Đúng cực dương của còi"),
            ("18", "J6.2", "Còi chủ động 5V (-)", "D8 / GPIO15 qua Q1 S9013", "Low-side NPN + R9 10 kΩ, R10 1 kΩ"),
            ("19", "J13.1", "DHT11 (VCC)", "+3V3 (lọc C8 100 nF)", "Cấp 3,3V từ NodeMCU"),
            ("20", "J13.2", "DHT11 (DATA)", "D2 / GPIO4 + R3 10 kΩ", "Giao tiếp 1-Wire kéo lên sẵn"),
            ("21", "J13.3", "DHT11 (GND)", "GND", "Mass cảm biến"),
            ("22", "J14.1", "LM393 đất (VCC)", "+3V3 (bắt buộc 3,3V)", "CẤM cấp 5V tránh hỏng ADC0"),
            ("23", "J14.2", "LM393 đất (GND)", "GND", "Chân DO để trống"),
            ("24", "J14.3", "LM393 đất (AO)", "A0 / ADC0 + C7 100 nF", "Lọc nhiễu tín hiệu tương tự"),
            ("25", "Đầu dò A", "YL-69 (nhánh 1)", "Nối trực tiếp LM393 Probe+", "Dây liên module ngoài PCB"),
            ("26", "Đầu dò B", "YL-69 (nhánh 2)", "Nối trực tiếp LM393 Probe-", "Dây liên module ngoài PCB"),
        ],
        col_widths_cm=[0.9, 1.9, 3.8, 4.1, 4.3],
        font_pt=8.4,
        center_cols=(0, 1),
    )

    # ===== PHỤ LỤC C =====
    rb.add_h2("Phụ lục C. Nhật ký sửa lỗi tích hợp và kết quả kiểm thử tổng hợp (0961f57 / APK v1.4)")
    rb.add_para(
        "Bảng sau ghi nhận chuỗi commit hoàn thiện từ bản v1.2 đến commit HEAD 0961f57 trên nhánh master, phục vụ "
        "truy vết nguồn gốc các bản vá đã kiểm chứng ở Chương 5.",
        indent_cm=0.0,
    )
    rb.add_table(
        None,
        ["Commit", "Ngày", "Phạm vi thay đổi", "Nội dung kỹ thuật chính & Xác minh"],
        [
            ("645f737", "20/12/2026", "Web / Android v1.2", "Đồng bộ biểu tượng Web/Android, favicon và bổ sung cập nhật APK OTA trong app"),
            ("1a5eca9", "20/12/2026", "3D / Android v1.3", "Thêm trình xem nhẹ /view3d trong WebView và nút Xem 3D trên ứng dụng Android"),
            ("fc51bbb", "31/12/2026", "Backend / FW / Service", "Rút gọn /api/state (852–1.539 B), sửa tràn millis() 32-bit, nạp lại .env.production, hiển thị lỗi OTP"),
            ("57d49fe", "31/12/2026", "Android v1.4 (vc 5)", "Sinh client_id mới mỗi lần mở app và bù lệch đồng hồ client_ts_ms (15.955.832 B)"),
            ("44d6b95", "31/12/2026", "Firmware ESP8266", "Giới hạn logic soil_auto_offline chỉ kích hoạt khi mất mạng (không tự bật bơm lúc online)"),
            ("99ea5fc", "31/12/2026", "Firmware ESP8266", "Hiệu chuẩn xung Servo SG90 thành 500–2400 µs để đạt hành trình thực 90°"),
            ("d7d0f70", "31/12/2026", "Firmware ESP8266", "Thử nghiệm đảo chiều đóng/mở cửa chính theo kết cấu cơ khí"),
            ("3a23010", "31/12/2026", "Firmware ESP8266", "Yêu cầu mất kết nối thực sự ≥ 15 s (WIFI_AP_FALLBACK_AFTER_MS) trước khi tự tưới offline"),
            ("077b9f1", "31/12/2026", "Firmware ESP8266", "Chốt góc cuối cùng Servo SG90: CLOSED = 0°, OPEN = 90°"),
            ("0961f57", "31/12/2026", "Firmware ESP8266", "Thêm lệnh Serial STATUS_LED_ON/OFF/AUTO chẩn đoán LED đỏ D4 STS (SD3/GPIO10)"),
        ],
        col_widths_cm=[1.9, 2.2, 3.2, 7.7],
        font_pt=8.4,
        center_cols=(0, 1),
    )
    rb.add_para(
        "Ghi chú môi trường kiểm chứng cuối (01/01/2027): Python 3.14.10 (miniconda3), FastAPI 0.168.0 (server v3.9.0), "
        "SQLite 3.54.1 (WAL, 26 bảng), pytest nhánh chính 80 passed (40,89 s), QR/Khách 31 passed (64,71 s), logic cửa "
        "ngoại tuyến 14 passed, ESP8266 ONLINE RSSI -37 dBm (offline_resync_count = 0), STT whisper_small 3/4 WAV đạt, "
        "TTS Aoede 67,5 ms (111.524 B), OTP Gmail thật 2/2 tài khoản REAL_EMAIL_ALLOWLIST.",
        indent_cm=0.0,
        space_after=4.0,
    )
