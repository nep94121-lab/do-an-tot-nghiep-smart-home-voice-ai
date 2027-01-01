#!/usr/bin/env python3
"""Generate IEEE/UML publication-grade technical diagrams and prepare verified assets.

Renders crisp HTML/CSS + orthogonal inline SVG diagrams via Playwright (Google Chrome)
at device_scale_factor=3 on a pure white (#FFFFFF) canvas with automated bounding-box
overlap and clipping checks before every screenshot.
"""
from __future__ import annotations

import base64
import io
import os
import shutil
import sys
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFont
from playwright.sync_api import sync_playwright

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
ROOT = Path(r"C:\Users\Dell\datn-ws")
BAO_CAO_DIR = ROOT / "docs" / "bao_cao"
ASSETS_DIR = BAO_CAO_DIR / "assets"
DIAGRAMS_DIR = ASSETS_DIR / "diagrams"
SOFTWARE_DIR = ASSETS_DIR / "software"
DEMO_DIR = ASSETS_DIR / "demo"

BRAIN_DIR = Path(r"C:\Users\Dell\.gemini\antigravity\brain\22adbf14-f471-4058-b290-f060e00a3100")
DOCX_MEDIA_DIR = BRAIN_DIR / "scratch" / "extracted_docx_media"

SRC_WIRING = BRAIN_DIR / "SO_DO_NOI_MODULE_CHUAN_KHONG_LOA_MIC_v3.1.png"
SRC_PCB_COMPOSITE = BRAIN_DIR / "BO_ANH_DEN_CAM_3D_HUB_DIY_v3.1.png"
SRC_POWER_GUIDE = BRAIN_DIR / "HUONG_DAN_DAU_NGUON_5V_J1_VA_DIODE_1N5822.png"
SRC_COMPONENTS_GRID = DEMO_DIR / "components_shopee_grid.png"

CHROME_CANDIDATES = [
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
]

DEVICE_SCALE_FACTOR = 3

# ---------------------------------------------------------------------------
# Shared IEEE / UML CSS Theme (Restrained HUST Engineering Palette)
# ---------------------------------------------------------------------------
COMMON_CSS = r"""
* { box-sizing: border-box; margin: 0; padding: 0; }
html, body {
  background: #FFFFFF;
  color: #0F172A;
  font-family: 'Segoe UI', Arial, sans-serif;
  -webkit-font-smoothing: antialiased;
}
#canvas {
  position: relative;
  background: #FFFFFF;
  overflow: hidden;
}
.mono { font-family: 'Consolas', 'Courier New', monospace; }
.title-bar {
  position: absolute;
  left: 24px; right: 24px; top: 12px;
  border-bottom: 1.5px solid #1E3A5F;
  padding-bottom: 5px;
  display: flex;
  justify-content: space-between;
  align-items: baseline;
  gap: 12px;
  white-space: nowrap;
}
.title-main {
  font-size: 13.6px;
  font-weight: 700;
  color: #1E3A5F;
  letter-spacing: 0.15px;
}
.title-sub {
  font-size: 9.2px;
  color: #475569;
  font-weight: 500;
}
.footnote {
  position: absolute;
  left: 24px; right: 24px; bottom: 10px;
  border: 1px dashed #94A3B8;
  background: #F8FAFC;
  color: #475569;
  font-size: 9.2px;
  line-height: 1.3;
  padding: 4px 10px;
  border-radius: 2px;
}
.node {
  position: absolute;
  border: 1px solid #1E3A5F;
  background: #F8FAFC;
  border-radius: 3px;
  padding: 6px 8px;
}
.node-teal {
  border-color: #0F766E;
  background: #F0FDFA;
}
.node-slate {
  border-color: #64748B;
  background: #FFFFFF;
}
.node-crimson {
  border-color: #B91C1C;
  background: #FEF2F2;
}
.node-amber {
  border-color: #B45309;
  background: #FFFBEB;
}
.node-white {
  border-color: #CBD5E1;
  background: #FFFFFF;
}
.node-title {
  font-size: 11px;
  font-weight: 700;
  color: #0F172A;
  line-height: 1.25;
}
.node-sub {
  font-size: 9.2px;
  color: #475569;
  line-height: 1.3;
  margin-top: 2px;
}
.pill {
  display: inline-block;
  padding: 1px 4px;
  border-radius: 2px;
  font-size: 8px;
  font-weight: 700;
  font-family: 'Consolas', monospace;
  letter-spacing: 0.2px;
}
.pill-navy { background: #EFF6FF; color: #1E3A5F; border: 0.75px solid #93C5FD; }
.pill-teal { background: #CCFBF1; color: #0F766E; border: 0.75px solid #5EEAD4; }
.pill-red  { background: #FEE2E2; color: #B91C1C; border: 0.75px solid #FCA5A5; }
.pill-amb  { background: #FEF3C7; color: #B45309; border: 0.75px solid #FCD34D; }
.pill-gray { background: #F1F5F9; color: #475569; border: 0.75px solid #CBD5E1; }
svg.layer {
  position: absolute;
  left: 0; top: 0;
  pointer-events: none;
}
"""

def wrap_html(width: int, height: int, body_html: str, extra_css: str = "") -> str:
    return f"""<!DOCTYPE html>
<html lang="vi">
<head>
<meta charset="utf-8" />
<style>
{COMMON_CSS}
#canvas {{ width: {width}px; height: {height}px; }}
{extra_css}
</style>
</head>
<body>
<div id="canvas">
{body_html}
</div>
</body>
</html>
"""

# ---------------------------------------------------------------------------
# In-browser JS Bounding-Box Overlap & Clipping Guard
# ---------------------------------------------------------------------------
OVERLAP_CHECK_JS = r"""
() => {
  const canvas = document.getElementById('canvas');
  const cr = canvas.getBoundingClientRect();
  const issues = [];
  const tol = 1.5;

  // 1. Check data-check boxes inside canvas & non-overlapping with siblings
  const boxes = Array.from(document.querySelectorAll('[data-check]')).map(el => ({
    id: el.getAttribute('data-check'),
    group: el.getAttribute('data-group') || 'default',
    rect: el.getBoundingClientRect(),
    el
  }));

  for (const b of boxes) {
    const r = b.rect;
    if (r.width === 0 || r.height === 0) continue;
    if (r.left < cr.left - tol || r.top < cr.top - tol || r.right > cr.right + tol || r.bottom > cr.bottom + tol) {
      issues.push(`CLIP [${b.id}]: (${r.left.toFixed(1)},${r.top.toFixed(1)})-(${r.right.toFixed(1)},${r.bottom.toFixed(1)}) outside canvas ${cr.width}x${cr.height}`);
    }
  }

  for (let i = 0; i < boxes.length; i++) {
    for (let j = i + 1; j < boxes.length; j++) {
      const a = boxes[i], b = boxes[j];
      if (a.group !== b.group) continue;
      if (a.el.contains(b.el) || b.el.contains(a.el)) continue;
      const ra = a.rect, rb = b.rect;
      const ox = Math.min(ra.right, rb.right) - Math.max(ra.left, rb.left);
      const oy = Math.min(ra.bottom, rb.bottom) - Math.max(ra.top, rb.top);
      if (ox > tol && oy > tol) {
        issues.push(`OVERLAP [${a.id}] <-> [${b.id}] (${ox.toFixed(1)}x${oy.toFixed(1)}px)`);
      }
    }
  }

  // 2. Check SVG text clipping & pairwise overlap inside same SVG
  const svgs = Array.from(document.querySelectorAll('svg'));
  for (const svg of svgs) {
    if (svg.getAttribute('data-skip-text-check') === '1') continue;
    const sr = svg.getBoundingClientRect();
    const texts = Array.from(svg.querySelectorAll('text')).filter(t => t.textContent.trim().length > 0 && !t.hasAttribute('data-skip-check'));
    const tboxes = texts.map(t => ({ txt: t.textContent.trim().slice(0, 32), r: t.getBoundingClientRect(), t }));
    for (const tb of tboxes) {
      const r = tb.r;
      if (r.width === 0 || r.height === 0) continue;
      if (r.left < cr.left - tol || r.top < cr.top - tol || r.right > cr.right + tol || r.bottom > cr.bottom + tol) {
        issues.push(`SVG_TEXT_CLIP ["${tb.txt}"]: outside canvas`);
      }
    }
    for (let i = 0; i < tboxes.length; i++) {
      for (let j = i + 1; j < tboxes.length; j++) {
        const a = tboxes[i], b = tboxes[j];
        if (a.t.contains(b.t) || b.t.contains(a.t)) continue;
        const ox = Math.min(a.r.right, b.r.right) - Math.max(a.r.left, b.r.left);
        const oy = Math.min(a.r.bottom, b.r.bottom) - Math.max(a.r.top, b.r.top);
        if (ox > 1.5 && oy > 1.5) {
          issues.push(`SVG_TEXT_OVERLAP ["${a.txt}"] <-> ["${b.txt}"] (${ox.toFixed(1)}x${oy.toFixed(1)}px)`);
        }
      }
    }
  }

  // 3. Check scroll overflow on canvas
  if (canvas.scrollWidth > canvas.clientWidth + 1 || canvas.scrollHeight > canvas.clientHeight + 1) {
    issues.push(`CANVAS_OVERFLOW: scroll ${canvas.scrollWidth}x${canvas.scrollHeight} > client ${canvas.clientWidth}x${canvas.clientHeight}`);
  }

  // 4. Check text boxes overflowing their own .node container
  for (const el of document.querySelectorAll('.node')) {
    if (el.scrollHeight > el.clientHeight + 2 || el.scrollWidth > el.clientWidth + 2) {
      const lbl = el.getAttribute('data-check') || el.innerText.slice(0, 28).replace(/\s+/g, ' ');
      issues.push(`NODE_OVERFLOW [${lbl}]: scroll ${el.scrollWidth}x${el.scrollHeight} > client ${el.clientWidth}x${el.clientHeight}`);
    }
  }

  return issues;
}
"""

def find_chrome() -> str:
    for c in CHROME_CANDIDATES:
        if os.path.exists(c):
            return c
    raise FileNotFoundError("No Chromium/Chrome/Edge executable found.")


def render_diagram(page, out_path: Path, html: str, width: int, height: int) -> None:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    page.set_viewport_size({"width": width, "height": height})
    page.set_content(html, wait_until="load")
    page.wait_for_timeout(80)
    issues = page.evaluate(OVERLAP_CHECK_JS)
    if issues:
        print(f"[QA FAIL] {out_path.name}:")
        for msg in issues:
            print(f"   - {msg}")
        raise RuntimeError(f"Layout guard failed for {out_path.name}: {len(issues)} issue(s)")
    page.screenshot(path=str(out_path), type="png", clip={"x": 0, "y": 0, "width": width, "height": height})
    with Image.open(out_path) as im:
        sz = im.size
    print(f"[OK] {out_path.relative_to(ROOT)} -> {sz[0]}x{sz[1]} px, {out_path.stat().st_size:,} B")


# ---------------------------------------------------------------------------
# 1. diag_system_block.png — 4-Layer Horizontal Architectural Swimlane
# ---------------------------------------------------------------------------
def build_system_block() -> tuple[str, int, int]:
    W, H = 960, 560
    extra_css = """
    .lane {
      position: absolute; left: 24px; right: 24px;
      border: 1px solid #CBD5E1; background: #FFFFFF;
    }
    .lane-hdr {
      position: absolute; left: 0; top: 0; bottom: 0; width: 108px;
      border-right: 1px solid #CBD5E1;
      display: flex; flex-direction: column; justify-content: center;
      padding: 0 8px;
    }
    .lane-num { font-size: 9px; font-weight: 700; color: #1E3A5F; text-transform: uppercase; letter-spacing: 0.6px; }
    .lane-name { font-size: 11px; font-weight: 700; color: #0F172A; margin-top: 2px; line-height: 1.2; }
    .lane-desc { font-size: 8.4px; color: #64748B; margin-top: 2px; line-height: 1.25; }
    .chip {
      position: absolute;
      border: 1px solid #CBD5E1;
      background: #F8FAFC;
      border-radius: 2px;
      padding: 5px 7px;
      top: 10px; bottom: 10px;
    }
    .chip-navy { border-color: #1E3A5F; background: #EFF6FF; }
    .chip-teal { border-color: #0F766E; background: #F0FDFA; }
    .chip-amb  { border-color: #B45309; background: #FFFBEB; }
    .chip-red  { border-color: #B91C1C; background: #FEF2F2; }
    .chip-t { font-size: 10px; font-weight: 700; color: #0F172A; line-height: 1.2; }
    .chip-b { font-size: 8.6px; color: #475569; line-height: 1.32; margin-top: 3px; }
    .link-lbl {
      position: absolute;
      font-family: 'Consolas', monospace;
      font-size: 8px;
      color: #1E3A5F;
      background: #FFFFFF;
      border: 0.75px solid #CBD5E1;
      padding: 1px 5px;
      border-radius: 2px;
    }
    """
    body = f"""
    <div class="title-bar">
      <div class="title-main">KIẾN TRÚC TỔNG THỂ HỆ THỐNG (4 TẦNG)</div>
      <div class="title-sub">Server v3.9.0 (<span class="mono">0961f57</span>) · Android v1.4 · Hub DIY v3.1 (5 chấp hành · 2 cảm biến)</div>
    </div>

    <!-- Lane 1: Presentation -->
    <div class="lane" style="top:54px; height:84px;">
      <div class="lane-hdr" style="background:#EFF6FF;">
        <div class="lane-num">Tầng 1</div>
        <div class="lane-name">Giao diện &amp; Trình bày</div>
        <div class="lane-desc">Người dùng cuối</div>
      </div>
      <div class="chip chip-navy" data-check="l1_web" data-group="l1" style="left:120px; width:256px;">
        <div class="chip-t">Web Dashboard &amp; Mô hình 3D</div>
        <div class="chip-b">HTML5 / Three.js (<span class="mono">/view3d</span>), bảng điều khiển 5 thiết bị, nhật ký <span class="mono">audit_logs</span>, quản trị QR &amp; tài khoản.</div>
      </div>
      <div class="chip chip-navy" data-check="l1_app" data-group="l1" style="left:388px; width:262px;">
        <div class="chip-t">Ứng dụng Android (<span class="mono">v1.4 · code 5</span>)</div>
        <div class="chip-b">Kotlin / WebView tích hợp 3D, nhận diện giọng nói rảnh tay, OTA updater (<span class="mono">/api/app/latest</span>).</div>
      </div>
      <div class="chip" data-check="l1_guest" data-group="l1" style="left:662px; width:238px;">
        <div class="chip-t">Phiên Khách QR (<span class="mono">/guest?token</span>)</div>
        <div class="chip-b">Truy cập tạm thời bằng QR + PIN, giới hạn cứng 2 đèn (PK, PN), tự hết hạn hoặc thu hồi tức thì.</div>
      </div>
    </div>

    <!-- Connector 1 -> 2 -->
    <svg class="layer" width="{W}" height="{H}" viewBox="0 0 {W} {H}">
      <defs>
        <marker id="arrN" viewBox="0 0 8 8" refX="7" refY="4" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
          <path d="M0,1 L7,4 L0,7 z" fill="#1E3A5F"/>
        </marker>
        <marker id="arrT" viewBox="0 0 8 8" refX="7" refY="4" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
          <path d="M0,1 L7,4 L0,7 z" fill="#0F766E"/>
        </marker>
      </defs>
      <!-- Lane 1 <-> Lane 2 vertical arrows -->
      <line x1="272" y1="138" x2="272" y2="168" stroke="#1E3A5F" stroke-width="1.3" marker-start="url(#arrN)" marker-end="url(#arrN)"/>
      <line x1="543" y1="138" x2="543" y2="168" stroke="#1E3A5F" stroke-width="1.3" marker-start="url(#arrN)" marker-end="url(#arrN)"/>
      <line x1="805" y1="138" x2="805" y2="168" stroke="#1E3A5F" stroke-width="1.3" marker-start="url(#arrN)" marker-end="url(#arrN)"/>
      <!-- Lane 2 <-> Lane 3 -->
      <line x1="272" y1="268" x2="272" y2="298" stroke="#0F766E" stroke-width="1.3" marker-start="url(#arrT)" marker-end="url(#arrT)"/>
      <line x1="543" y1="268" x2="543" y2="298" stroke="#0F766E" stroke-width="1.3" marker-start="url(#arrT)" marker-end="url(#arrT)"/>
      <line x1="805" y1="268" x2="805" y2="298" stroke="#0F766E" stroke-width="1.3" marker-start="url(#arrT)" marker-end="url(#arrT)"/>
      <!-- Lane 3 <-> Lane 4 -->
      <line x1="340" y1="382" x2="340" y2="412" stroke="#1E3A5F" stroke-width="1.3" marker-start="url(#arrN)" marker-end="url(#arrN)"/>
      <line x1="690" y1="382" x2="690" y2="412" stroke="#1E3A5F" stroke-width="1.3" marker-start="url(#arrN)" marker-end="url(#arrN)"/>
    </svg>

    <div class="link-lbl" style="left:282px; top:146px;">HTTPS / WSS</div>
    <div class="link-lbl" style="left:553px; top:146px;">REST + Audio 24 kHz</div>
    <div class="link-lbl" style="left:815px; top:146px;">QR Token</div>

    <!-- Lane 2: Service & AI -->
    <div class="lane" style="top:168px; height:100px;">
      <div class="lane-hdr" style="background:#F0FDFA;">
        <div class="lane-num" style="color:#0F766E;">Tầng 2</div>
        <div class="lane-name">Dịch vụ &amp; Trí tuệ AI</div>
        <div class="lane-desc">Máy chủ Laptop</div>
      </div>
      <div class="chip chip-teal" data-check="l2_api" data-group="l2" style="left:120px; width:190px;">
        <div class="chip-t">FastAPI Core (<span class="mono">v3.9.0</span>)</div>
        <div class="chip-b">ASGI cổng <span class="mono">:8088</span>, Actuate-First, kiểm tra phiên &amp; điều phối lệnh, quản lý <span class="mono">device_state</span> theo <span class="mono">version</span>.</div>
      </div>
      <div class="chip chip-teal" data-check="l2_ai" data-group="l2" style="left:320px; width:205px;">
        <div class="chip-t">AI Giọng nói &amp; STT</div>
        <div class="chip-b"><b>Gemini 3.8 Live</b> (giọng <b>Aoede 24 kHz</b>) gọi công cụ trực tiếp; STT cục bộ <span class="mono">whisper_small</span> (~2,5 s khởi động).</div>
      </div>
      <div class="chip" data-check="l2_db" data-group="l2" style="left:535px; width:175px;">
        <div class="chip-t">SQLite WAL (26 bảng)</div>
        <div class="chip-b">Lưu người dùng, phiên, <span class="mono">invites</span>, <span class="mono">otp_challenges</span>, <span class="mono">devices</span>, lịch sử &amp; <span class="mono">audit_logs</span>.</div>
      </div>
      <div class="chip" data-check="l2_auto" data-group="l2" style="left:720px; width:180px;">
        <div class="chip-t">Tự động hóa &amp; Kịch bản</div>
        <div class="chip-b"><span class="mono">TimersPool</span>, <span class="mono">RulesPool</span>, <span class="mono">compound_automation_rules</span>, <span class="mono">custom_commands</span> (xác nhận 1 lần).</div>
      </div>
    </div>

    <div class="link-lbl" style="left:282px; top:276px; color:#0F766E;">RBAC &amp; OTP Check</div>
    <div class="link-lbl" style="left:553px; top:276px; color:#0F766E;">WS /ws (+ SSE dự phòng)</div>
    <div class="link-lbl" style="left:815px; top:276px; color:#0F766E;">State Queue</div>

    <!-- Lane 3: Network & Security -->
    <div class="lane" style="top:298px; height:84px;">
      <div class="lane-hdr" style="background:#F8FAFC;">
        <div class="lane-num">Tầng 3</div>
        <div class="lane-name">Mạng, Bảo mật &amp; Đồng bộ</div>
        <div class="lane-desc">LAN &amp; Ngoại tuyến</div>
      </div>
      <div class="chip chip-navy" data-check="l3_sec" data-group="l3" style="left:120px; width:260px;">
        <div class="chip-t">Bảo mật HTTPS / WSS &amp; RBAC 3 cấp</div>
        <div class="chip-b">Cấp 1 (5/5 thiết bị) · Cấp 2 (3/5) · Cấp 3 (2/5). Xác thực OTP Gmail (<span class="mono">gws</span>) + khóa tốc độ đăng nhập.</div>
      </div>
      <div class="chip chip-teal" data-check="l3_lan" data-group="l3" style="left:392px; width:266px;">
        <div class="chip-t">Đồng bộ LAN HTTP (<span class="mono">/api/state</span>)</div>
        <div class="chip-b">NodeMCU hỏi trạng thái rút gọn định kỳ qua HTTP LAN (giữ <span class="mono">client_seq</span> &amp; <span class="mono">client_ts_ms</span>); hỗ trợ tùy chọn MQTT.</div>
      </div>
      <div class="chip chip-amb" data-check="l3_off" data-group="l3" style="left:670px; width:230px;">
        <div class="chip-t">Dự phòng Ngoại tuyến (≥ 15 s)</div>
        <div class="chip-b">Tự phát <span class="mono">SmartHome-Offline-AP</span>, khóa mở cửa chính, tưới đất tự động &amp; đồng bộ bù khi có mạng.</div>
      </div>
    </div>

    <div class="link-lbl" style="left:350px; top:390px;">LAN HTTP /api/state (JSON gọn)</div>
    <div class="link-lbl" style="left:700px; top:390px;">Fallback SoftAP (Offline)</div>

    <!-- Lane 4: Embedded Hardware -->
    <div class="lane" style="top:412px; height:102px;">
      <div class="lane-hdr" style="background:#FFFBEB;">
        <div class="lane-num" style="color:#B45309;">Tầng 4</div>
        <div class="lane-name">Phần cứng Nhúng Thực tế</div>
        <div class="lane-desc">Đã hàn &amp; vận hành</div>
      </div>
      <div class="chip chip-amb" data-check="l4_mcu" data-group="l4" style="left:120px; width:195px;">
        <div class="chip-t">NodeMCU ESP8266 v2 Amica</div>
        <div class="chip-b">Lắp trên <b>PCB Hub DIY v3.1</b> (100×80 mm, 1L B.Cu). Nguồn chính <b>DC 5V 2A</b> tại domino <span class="mono">J1</span>, nạp <span class="mono">flash_mode=dio</span>.</div>
      </div>
      <div class="chip" data-check="l4_act" data-group="l4" style="left:325px; width:275px;">
        <div class="chip-t">5 Thiết bị chấp hành</div>
        <div class="chip-b">
          • <span class="mono">main_door</span>: Servo SG90 (<span class="mono">D1/J3</span>, 0°/90°)<br/>
          • <span class="mono">living_room_light</span> (<span class="mono">D0/J4</span>, HIGH) · <span class="mono">bedroom_light</span> (<span class="mono">D4/J5</span>, LOW)<br/>
          • <span class="mono">garden_pump</span> (<span class="mono">D6/J7–J8–J2</span>, Relay 1) · <span class="mono">alarm_siren</span> (<span class="mono">D8/J6</span>, Q1 S9013)
        </div>
      </div>
      <div class="chip" data-check="l4_sen" data-group="l4" style="left:610px; width:150px;">
        <div class="chip-t">2 Cảm biến 3,3 V</div>
        <div class="chip-b">
          • <b>DHT11</b> (<span class="mono">D2 / J13</span>): nhiệt độ, độ ẩm khí.<br/>
          • <b>LM393 / YL-69</b> (<span class="mono">A0 / J14</span>): độ ẩm đất.
        </div>
      </div>
      <div class="chip" data-check="l4_led" data-group="l4" style="left:770px; width:130px;">
        <div class="chip-t">2 LED chỉ thị</div>
        <div class="chip-b">
          • <b>D3 (xanh)</b>: nguồn 5V.<br/>
          • <b>D4 STS (đỏ)</b>: <span class="mono">SD3/GPIO10</span> báo mất mạng.
        </div>
      </div>
    </div>

    <div class="footnote">
      <b>Ghi chú cấu hình dự phòng (DNP — không lắp trên nguyên mẫu vật lý):</b> <span class="mono">J9/J10</span> (Relay 2 · D7), <span class="mono">J11/J12</span> (PAM8403 + loa 8 Ω · D3), <span class="mono">J15</span> (KY-037 · D5). Luồng thoại AI xử lý hoàn toàn trên Web/App. Ký hiệu chữ in lụa bo gốc <span class="mono">Q1 S8050</span> → thực tế hàn <span class="mono">S9013 NPN</span> tương đương.
    </div>
    """
    return wrap_html(W, H, body, extra_css), W, H


# ---------------------------------------------------------------------------
# 2. diag_voice_e2e.png — UML Sequence Diagram (4 Vertical Swimlanes)
# ---------------------------------------------------------------------------
def build_voice_e2e() -> tuple[str, int, int]:
    W, H = 960, 640
    xs = [125, 360, 605, 845]
    headers = [
        ("Web / App Android", "v1.4 · Giọng nói / Text"),
        ("FastAPI + RBAC", "v3.9.0 · SQLite WAL"),
        ("Gemini Live / Whisper", "Aoede 24 kHz · Tool Call"),
        ("NodeMCU ESP8266", "Hub DIY v3.1 · 5 chấp hành"),
    ]
    extra_css = """
    .actor {
      position: absolute; top: 54px; height: 44px; width: 176px;
      border: 1.5px solid #1E3A5F; background: #EFF6FF; border-radius: 3px;
      display: flex; flex-direction: column; justify-content: center; align-items: center;
      text-align: center;
    }
    .actor-t { font-size: 10.5px; font-weight: 700; color: #0F172A; }
    .actor-s { font-size: 8.4px; color: #475569; font-family: 'Consolas', monospace; margin-top: 1px; }
    .msg-lbl {
      position: absolute; font-size: 8.8px; color: #0F172A;
      background: rgba(255, 255, 255, 0.97); padding: 1px 5px; border-radius: 2px;
      white-space: nowrap; line-height: 1.2; z-index: 5;
    }
    .frag-tag {
      position: absolute;
      font-size: 8.8px; font-weight: 700; color: #FFFFFF;
      background: #1E3A5F; padding: 2px 7px; border-radius: 0 0 3px 0;
    }
    .guard {
      position: absolute;
      font-size: 8.6px; font-weight: 700;
      padding: 1px 5px; border-radius: 2px;
      font-family: 'Consolas', monospace;
    }
    """

    actors_html = ""
    for i, (t, s) in enumerate(headers):
        cls = "actor"
        style_extra = ""
        if i == 2:
            style_extra = "border-color:#0F766E; background:#F0FDFA;"
        elif i == 3:
            style_extra = "border-color:#B45309; background:#FFFBEB;"
        actors_html += f"""
        <div class="{cls}" data-check="actor_{i}" data-group="actors" style="left:{xs[i]-88}px; {style_extra}">
          <div class="actor-t">{t}</div>
          <div class="actor-s">{s}</div>
        </div>
        """

    # Message rows (y positions)
    svg_elems = []
    # Vertical lifelines
    for i, x in enumerate(xs):
        svg_elems.append(f'<line x1="{x}" y1="98" x2="{x}" y2="594" stroke="#94A3B8" stroke-width="1.2" stroke-dasharray="4,4"/>')

    # Activation bars (subtle rectangles on lifelines)
    svg_elems.append(f'<rect x="{xs[0]-5}" y="116" width="10" height="464" fill="#EFF6FF" stroke="#1E3A5F" stroke-width="0.9"/>')
    svg_elems.append(f'<rect x="{xs[1]-5}" y="120" width="10" height="456" fill="#EFF6FF" stroke="#1E3A5F" stroke-width="0.9"/>')
    svg_elems.append(f'<rect x="{xs[2]-5}" y="148" width="10" height="62" fill="#F0FDFA" stroke="#0F766E" stroke-width="0.9"/>')
    svg_elems.append(f'<rect x="{xs[2]-5}" y="534" width="10" height="42" fill="#F0FDFA" stroke="#0F766E" stroke-width="0.9"/>')
    svg_elems.append(f'<rect x="{xs[3]-5}" y="294" width="10" height="58" fill="#FFFBEB" stroke="#B45309" stroke-width="0.9"/>')

    # UML alt fragment box
    svg_elems.append('<rect x="36" y="242" width="888" height="278" fill="none" stroke="#1E3A5F" stroke-width="1.3"/>')
    # Dashed horizontal dividers between alt compartments
    svg_elems.append('<line x1="36" y1="366" x2="924" y2="366" stroke="#64748B" stroke-width="1" stroke-dasharray="5,4"/>')
    svg_elems.append('<line x1="36" y1="436" x2="924" y2="436" stroke="#64748B" stroke-width="1" stroke-dasharray="5,4"/>')
    # Subtle semantic tints inside alt bands
    svg_elems.append('<rect x="37" y="243" width="886" height="122" fill="#F0FDFA" fill-opacity="0.38"/>')
    svg_elems.append('<rect x="37" y="367" width="886" height="68" fill="#FEF2F2" fill-opacity="0.50"/>')
    svg_elems.append('<rect x="37" y="437" width="886" height="82" fill="#FFFBEB" fill-opacity="0.45"/>')

    def h_arrow(x1, x2, y, color="#1E3A5F", dashed=False, marker="arrN"):
        dash = 'stroke-dasharray="5,3"' if dashed else ''
        return f'<line x1="{x1}" y1="{y}" x2="{x2}" y2="{y}" stroke="{color}" stroke-width="1.35" {dash} marker-end="url(#{marker})"/>'

    def self_arrow(x, y, h=22, color="#1E3A5F", marker="arrN"):
        return f'<path d="M {x+5},{y} L {x+44},{y} L {x+44},{y+h} L {x+5},{y+h}" fill="none" stroke="{color}" stroke-width="1.3" marker-end="url(#{marker})"/>'

    # Arrows
    svg_elems.append(h_arrow(xs[0]+5, xs[1]-5, 128, "#1E3A5F", False, "arrN"))       # 1
    svg_elems.append(h_arrow(xs[1]+5, xs[2]-5, 160, "#0F766E", False, "arrT"))       # 2
    svg_elems.append(h_arrow(xs[2]-5, xs[1]+5, 194, "#0F766E", True, "arrT"))        # 3
    svg_elems.append(self_arrow(xs[1], 210, 20, "#1E3A5F", "arrN"))                  # 4 (RBAC self-check)

    # Branch A: Valid
    svg_elems.append(self_arrow(xs[1], 272, 18, "#0F766E", "arrT"))                  # 5 DB WAL write
    svg_elems.append(h_arrow(xs[1]+5, xs[3]-5, 304, "#0F766E", False, "arrT"))       # 6 enqueue /api/state
    svg_elems.append(h_arrow(xs[3]-5, xs[1]+5, 328, "#B45309", True, "arrA"))        # 7 HTTP poll + ack
    svg_elems.append(h_arrow(xs[1]-5, xs[0]+5, 350, "#0F766E", True, "arrT"))        # 8 WS /ws (+ SSE)

    # Branch B: HTTP 403
    svg_elems.append(self_arrow(xs[1], 390, 18, "#B91C1C", "arrR"))                  # 9 audit_logs deny
    svg_elems.append(h_arrow(xs[1]-5, xs[0]+5, 420, "#B91C1C", True, "arrR"))        # 10 HTTP 403

    # Branch C: Custom command 1x confirm
    svg_elems.append(self_arrow(xs[1], 460, 18, "#B45309", "arrA"))                  # 11 pending_confirmations
    svg_elems.append(h_arrow(xs[1]-5, xs[0]+5, 488, "#B45309", True, "arrA"))        # 12 hỏi xác nhận 1 lần
    svg_elems.append(h_arrow(xs[0]+5, xs[1]-5, 510, "#1E3A5F", False, "arrN"))       # 13 xác nhận -> chạy chuỗi

    # Final Voice response
    svg_elems.append(h_arrow(xs[1]+5, xs[2]-5, 544, "#0F766E", False, "arrT"))       # 14 tổng hợp phản hồi
    svg_elems.append(h_arrow(xs[2]-5, xs[0]+5, 570, "#0F766E", True, "arrT"))        # 15 Aoede 24 kHz

    lbls_html = f"""
    <div class="msg-lbl" data-check="m1" data-group="msgs" style="left:140px; top:111px;"><b>1.</b> Âm thanh / văn bản tiếng Việt + token</div>
    <div class="msg-lbl" data-check="m2" data-group="msgs" style="left:376px; top:143px;"><b>2.</b> STT <span class="mono">whisper_small</span> / luồng Live</div>
    <div class="msg-lbl" data-check="m3" data-group="msgs" style="left:376px; top:177px;"><b>3.</b> Ý định + <span class="mono">tool_call</span> thiết bị</div>
    <div class="msg-lbl" data-check="m4" data-group="msgs" style="left:410px; top:211px; color:#1E3A5F;"><b>4.</b> RBAC: Cấp 1 (5/5) · Cấp 2 (3/5) · Cấp 3 (2/5)</div>

    <div class="frag-tag" style="left:36px; top:242px;">alt</div>
    <div class="guard" style="left:68px; top:245px; color:#0F766E; background:#CCFBF1; border:0.75px solid #5EEAD4;">[Hợp lệ — Actuate-First]</div>
    <div class="msg-lbl" data-check="m5" data-group="msgs" style="left:410px; top:261px; color:#0F766E;"><b>5.</b> Ghi DB SQLite WAL (<span class="mono">version++</span>)</div>
    <div class="msg-lbl" data-check="m6" data-group="msgs" style="left:450px; top:288px;"><b>6.</b> Cập nhật hàng đợi <span class="mono">/api/state</span> (JSON gọn)</div>
    <div class="msg-lbl" data-check="m7" data-group="msgs" style="left:444px; top:312px; color:#B45309;"><b>7.</b> <span class="mono">GET /api/state</span> → kích hoạt 5 chấp hành (ACK)</div>
    <div class="msg-lbl" data-check="m8" data-group="msgs" style="left:140px; top:333px; color:#0F766E;"><b>8.</b> Đẩy đồng bộ <span class="mono">WebSocket /ws</span> (+ SSE dự phòng)</div>

    <div class="guard" style="left:44px; top:370px; color:#B91C1C; background:#FEE2E2; border:0.75px solid #FCA5A5;">[HTTP 403 — Từ chối RBAC]</div>
    <div class="msg-lbl" data-check="m9" data-group="msgs" style="left:410px; top:391px; color:#B91C1C;"><b>9.</b> Chặn thực thi, ghi <span class="mono">audit_logs</span></div>
    <div class="msg-lbl" data-check="m10" data-group="msgs" style="left:142px; top:403px; color:#B91C1C;"><b>10.</b> Trả <span class="mono">HTTP 403 Forbidden</span> + lý do tiếng Việt</div>

    <div class="guard" style="left:44px; top:440px; color:#B45309; background:#FEF3C7; border:0.75px solid #FCD34D;">[Lệnh tùy chỉnh — Xác nhận 1 lần]</div>
    <div class="msg-lbl" data-check="m11" data-group="msgs" style="left:410px; top:461px; color:#B45309;"><b>11.</b> Tạo <span class="mono">pending_confirmations</span></div>
    <div class="msg-lbl" data-check="m12" data-group="msgs" style="left:142px; top:471px; color:#B45309;"><b>12.</b> Hỏi xác nhận 1 lần các bước sẽ thực hiện</div>
    <div class="msg-lbl" data-check="m13" data-group="msgs" style="left:142px; top:493px;"><b>13.</b> Người dùng đồng ý → chạy chuỗi lệnh</div>

    <div class="msg-lbl" data-check="m14" data-group="msgs" style="left:376px; top:527px; color:#0F766E;"><b>14.</b> Trả kết quả thực thi → tổng hợp giọng nói</div>
    <div class="msg-lbl" data-check="m15" data-group="msgs" style="left:140px; top:551px; color:#0F766E;"><b>15.</b> Phản hồi <b>Aoede 24 kHz</b> + văn bản</div>
    """

    body = f"""
    <div class="title-bar">
      <div class="title-main">SƠ ĐỒ TUẦN TỰ ĐIỀU KHIỂN GIỌNG NÓI (UML SEQUENCE)</div>
      <div class="title-sub">Actuate-First · RBAC 3 cấp · HTTP <span class="mono">/api/state</span> + WS <span class="mono">/ws</span></div>
    </div>
    {actors_html}
    <svg class="layer" width="{W}" height="{H}" viewBox="0 0 {W} {H}">
      <defs>
        <marker id="arrN" viewBox="0 0 8 8" refX="7" refY="4" markerWidth="6" markerHeight="6" orient="auto">
          <path d="M0,1 L7,4 L0,7 z" fill="#1E3A5F"/>
        </marker>
        <marker id="arrT" viewBox="0 0 8 8" refX="7" refY="4" markerWidth="6" markerHeight="6" orient="auto">
          <path d="M0,1 L7,4 L0,7 z" fill="#0F766E"/>
        </marker>
        <marker id="arrR" viewBox="0 0 8 8" refX="7" refY="4" markerWidth="6" markerHeight="6" orient="auto">
          <path d="M0,1 L7,4 L0,7 z" fill="#B91C1C"/>
        </marker>
        <marker id="arrA" viewBox="0 0 8 8" refX="7" refY="4" markerWidth="6" markerHeight="6" orient="auto">
          <path d="M0,1 L7,4 L0,7 z" fill="#B45309"/>
        </marker>
      </defs>
      {''.join(svg_elems)}
    </svg>
    {lbls_html}
    <div class="footnote">
      <b>Lưu ý:</b> Cấp 1 (Chủ nhà): 5 thiết bị (Cửa, Còi, Bơm, Đèn PK, Đèn PN) · Cấp 2 (Thành viên): 3 thiết bị (Bơm, Đèn PK, Đèn PN) · Cấp 3 (Khách QR): 2 đèn (PK, PN). Xác nhận 1 lần chỉ áp dụng khi tạo/chạy lệnh tùy chỉnh mới; các lệnh bật/tắt đơn hợp lệ thực thi ngay (Actuate-First).
    </div>
    """
    return wrap_html(W, H, body, extra_css), W, H


# ---------------------------------------------------------------------------
# 3. diag_hw_block.png — IEEE Electronic Hardware Block Diagram
# ---------------------------------------------------------------------------
def build_hw_block() -> tuple[str, int, int]:
    W, H = 960, 580
    extra_css = """
    .col-lbl {
      position: absolute; top: 56px;
      font-size: 9.5px; font-weight: 700; color: #1E3A5F;
      text-transform: uppercase; letter-spacing: 0.6px;
      border-bottom: 1px solid #CBD5E1; padding-bottom: 2px;
    }
    .pin-stub {
      font-family: 'Consolas', monospace;
      font-size: 8.5px; color: #0F172A; font-weight: 700;
    }
    .blk-badge {
      font-family: 'Consolas', monospace; font-size: 8px;
      color: #475569; margin-top: 2px;
    }
    """

    # Right side output cards (7 cards evenly spaced)
    right_cards = [
        ("r_sg90", 80, "Servo SG90 — Cửa chính", "J3 · 500–2400 µs · 0° Đóng / 90° Mở", "D1 / GPIO5", "node-navy"),
        ("r_led_pk", 142, "LED Phòng khách (Active-HIGH)", "J4 · R1 220 Ω · chân dài (+)", "D0 / GPIO16", "node"),
        ("r_led_pn", 204, "LED Phòng ngủ (Active-LOW)", "J5 · R2 220 Ω + R7 10 kΩ pull-up", "D4 / GPIO2", "node"),
        ("r_pump", 266, "Bơm chìm 5V + Relay 1 + 1N4007", "J7/J8/J2 · Active-HIGH · tối đa 120 s", "D6 / GPIO12", "node-teal"),
        ("r_siren", 328, "Còi chủ động 5V + Q1 S9013 NPN", "J6 · R10 1 kΩ, R9 10 kΩ, D2 1N4007", "D8 / GPIO15", "node-crimson"),
        ("r_sts", 390, "LED đỏ D4 STS (báo mất mạng)", "R11 220 Ω · Active-HIGH · flash_mode=dio", "SD3 / GPIO10", "node-amber"),
        ("r_pwr_led", 452, "LED xanh D3 PWR (báo nguồn)", "R8 1 kΩ · sáng khi có nguồn 5V tại J1", "+5V Rail", "node-slate"),
    ]
    # Vertical center of right cards
    right_ys = [c[1] + 25 for c in right_cards]
    # Matching left inputs
    left_cards = [
        ("l_pwr", 140, 68, "Nguồn chính DC 5V 2A", "Domino J1 (DC-022) · Tụ C1/C2 470 µF<br/>+ C3 100 nF · Schottky 1N5822 tùy chọn", "node-amber"),
        ("l_dht", 252, 68, "Cảm biến DHT11 (3,3 V)", "Đầu cắm J13 · Nhiệt độ &amp; độ ẩm khí<br/>R3 10 kΩ kéo lên 3,3 V · 1-Wire", "node-teal"),
        ("l_soil", 364, 68, "Cảm biến đất LM393 / YL-69", "Đầu cắm J14 · Nguồn 3,3 V bắt buộc<br/>Ngõ AO (lọc C7 100 nF) → ngưỡng 40/70%", "node-teal"),
    ]
    left_ys = [174, 286, 398]

    mcu_x, mcu_y, mcu_w, mcu_h = 330, 108, 250, 370

    # Orthogonal SVG wires
    svg = []
    # Left inputs -> MCU (straight horizontal!)
    wire_colors_l = ["#B91C1C", "#0F766E", "#0F766E"]
    wire_labels_l = ["+5V / GND", "D2 / GPIO4", "A0 / ADC0"]
    for i, ly in enumerate(left_ys):
        c = wire_colors_l[i]
        svg.append(f'<line x1="250" y1="{ly}" x2="{mcu_x}" y2="{ly}" stroke="{c}" stroke-width="1.6" marker-end="url(#arr_{i})"/>')
        svg.append(f'<rect x="256" y="{ly-14}" width="66" height="12" fill="#FFFFFF" rx="1"/>')
        svg.append(f'<text x="289" y="{ly-5}" text-anchor="middle" font-family="Consolas,monospace" font-size="8" font-weight="700" fill="{c}">{wire_labels_l[i]}</text>')

    # MCU -> Right outputs (straight horizontal — zero crossing!)
    wire_colors_r = ["#1E3A5F", "#1E3A5F", "#1E3A5F", "#0F766E", "#B91C1C", "#B45309", "#64748B"]
    for i, cdef in enumerate(right_cards):
        ry = right_ys[i]
        col = wire_colors_r[i]
        pin_lbl = cdef[4]
        svg.append(f'<line x1="{mcu_x+mcu_w}" y1="{ry}" x2="670" y2="{ry}" stroke="{col}" stroke-width="1.5" marker-end="url(#arrR_{i})"/>')
        svg.append(f'<rect x="{mcu_x+mcu_w+6}" y="{ry-13}" width="78" height="11" fill="#FFFFFF" rx="1"/>')
        svg.append(f'<text x="{mcu_x+mcu_w+45}" y="{ry-5}" text-anchor="middle" font-family="Consolas,monospace" font-size="7.8" font-weight="700" fill="{col}">{pin_lbl}</text>')

    markers = ""
    for i, c in enumerate(wire_colors_l):
        markers += f'<marker id="arr_{i}" viewBox="0 0 8 8" refX="7" refY="4" markerWidth="6" markerHeight="6" orient="auto"><path d="M0,1 L7,4 L0,7 z" fill="{c}"/></marker>'
    for i, c in enumerate(wire_colors_r):
        markers += f'<marker id="arrR_{i}" viewBox="0 0 8 8" refX="7" refY="4" markerWidth="6" markerHeight="6" orient="auto"><path d="M0,1 L7,4 L0,7 z" fill="{c}"/></marker>'

    # Left cards HTML
    l_html = ""
    for cid, cy, ch, title, sub, cls in left_cards:
        l_html += f"""
        <div class="node {cls}" data-check="{cid}" data-group="blk" style="left:24px; top:{cy}px; width:226px; height:{ch}px;">
          <div class="node-title">{title}</div>
          <div class="node-sub">{sub}</div>
        </div>
        """

    # Right cards HTML
    r_html = ""
    for cid, cy, title, sub, pin_lbl, cls in right_cards:
        extra_cls = "node" if cls == "node-navy" else f"node {cls}"
        r_html += f"""
        <div class="{extra_cls}" data-check="{cid}" data-group="blk" style="left:670px; top:{cy}px; width:266px; height:50px;">
          <div class="node-title" style="font-size:10px;">{title}</div>
          <div class="node-sub" style="font-size:8.4px;">{sub}</div>
        </div>
        """

    # Internal MCU pin stubs aligned with left_ys / right_ys
    pin_html = ""
    l_stubs = [("VIN / GND", 174), ("D2 (GPIO4)", 286), ("A0 (ADC0)", 398)]
    for lbl, py in l_stubs:
        pin_html += f'<div class="pin-stub" style="position:absolute; left:8px; top:{py-mcu_y-7}px;">{lbl}</div>'
    r_stubs = [("D1 (GPIO5)", 105), ("D0 (GPIO16)", 167), ("D4 (GPIO2)", 229), ("D6 (GPIO12)", 291), ("D8 (GPIO15)", 353), ("SD3 (GPIO10)", 415), ("+5V", 477)]
    # Clamp D1 y inside MCU (mcu_y=108 -> adjust mcu_y to 78, h=426)
    mcu_y, mcu_h = 78, 426
    pin_html = ""
    for lbl, py in l_stubs:
        pin_html += f'<div class="pin-stub" style="position:absolute; left:8px; top:{py-mcu_y-7}px;">{lbl}</div>'
    for lbl, py in r_stubs:
        pin_html += f'<div class="pin-stub" style="position:absolute; right:8px; top:{py-mcu_y-7}px; text-align:right;">{lbl}</div>'

    body = f"""
    <div class="title-bar">
      <div class="title-main">SƠ ĐỒ KHỐI PHẦN CỨNG — ESP8266 v2 &amp; HUB DIY v3.1</div>
      <div class="title-sub">2 Cảm biến 3,3 V · 5 Chấp hành · 2 LED chỉ thị · 100×80 mm (1L B.Cu)</div>
    </div>

    <div class="col-lbl" style="left:24px; width:226px;">Nguồn &amp; Cảm biến đầu vào</div>
    <div class="col-lbl" style="left:{mcu_x}px; width:{mcu_w}px; text-align:center;">Bộ điều khiển trung tâm</div>
    <div class="col-lbl" style="left:670px; width:266px;">Chấp hành &amp; Chỉ thị (5 + 2)</div>

    <svg class="layer" width="{W}" height="{H}" viewBox="0 0 {W} {H}">
      <defs>{markers}</defs>
      {''.join(svg)}
    </svg>

    {l_html}

    <!-- Center MCU block -->
    <div class="node" data-check="mcu_core" data-group="blk" style="left:{mcu_x}px; top:{mcu_y}px; width:{mcu_w}px; height:{mcu_h}px; border-width:1.8px; background:#EFF6FF;">
      <div style="position:absolute; left:72px; right:72px; top:146px; text-align:center; border:1px solid #93C5FD; background:#FFFFFF; padding:10px 6px; border-radius:2px;">
        <div style="font-size:12px; font-weight:700; color:#1E3A5F;">ESP8266EX</div>
        <div style="font-size:9px; font-weight:700; color:#0F172A; margin-top:2px;">NodeMCU v2 Amica</div>
        <div style="font-size:8px; color:#475569; margin-top:4px; line-height:1.35;">
          Wi-Fi 2.4 GHz<br/>
          CPU 80 MHz · 3,3 V logic<br/>
          <span class="mono">flash_mode=dio</span><br/>
          Hub DIY v3.1 (2×15)
        </div>
      </div>
      {pin_html}
    </div>

    {r_html}

    <div class="footnote">
      <b>Cổng dự phòng không lắp (DNP):</b> <span class="mono">J9/J10</span> (Relay 2 · D7/GPIO13), <span class="mono">J11/J12</span> (PAM8403 + Loa 8 Ω · D3/GPIO0), <span class="mono">J15</span> (KY-037 · D5/GPIO14).
      &nbsp;|&nbsp; <b>Lưu ý tách nhãn D4:</b> <span class="mono">D4 (GPIO2)</span> = LED phòng ngủ Active-LOW; <span class="mono">D4 STS (SD3/GPIO10)</span> = LED đỏ báo mất mạng.
      &nbsp;|&nbsp; <b>Transistor Q1:</b> chữ in lụa bo gốc ghi <span class="mono">S8050</span>, nguyên mẫu thực tế hàn <span class="mono">S9013 NPN</span> tương đương.
    </div>
    """
    return wrap_html(W, H, body, extra_css), W, H


# ---------------------------------------------------------------------------
# 4. diag_fw_flow.png — ISO 5807 Structured Flowchart
# ---------------------------------------------------------------------------
def build_fw_flow() -> tuple[str, int, int]:
    W, H = 960, 620
    extra_css = """
    .fc-box {
      position: absolute;
      border: 1.3px solid #1E3A5F;
      background: #F8FAFC;
      border-radius: 2px;
      padding: 6px 8px;
      display: flex; flex-direction: column; justify-content: center;
      text-align: center;
    }
    .fc-term {
      border-radius: 22px;
      border-width: 1.6px;
      background: #EFF6FF;
    }
    .fc-t { font-size: 9.8px; font-weight: 700; color: #0F172A; line-height: 1.25; }
    .fc-s { font-size: 8.4px; color: #475569; line-height: 1.3; margin-top: 2px; }
    .dm-lbl {
      position: absolute;
      font-size: 9px; font-weight: 700; color: #1E3A5F;
      text-align: center; line-height: 1.2;
      display: flex; align-items: center; justify-content: center;
    }
    .br-lbl {
      position: absolute; font-size: 8.4px; font-weight: 700;
      padding: 0 3px; background: #FFFFFF; border-radius: 2px;
    }
    .col-cap {
      position: absolute; top: 52px; font-size: 9px; font-weight: 700;
      color: #64748B; text-transform: uppercase; letter-spacing: 0.5px;
    }
    """

    # Column 1 (left): setup() x-center = 165
    # Column 2 (mid): loop() & ONLINE/DEGRADED x-center = 485
    # Column 3 (right): OFFLINE_AP & soil auto x-center = 795
    c1, c2, c3 = 165, 485, 795

    def diamond_svg(cx, cy, rx, ry, stroke="#1E3A5F", fill="#EFF6FF"):
        pts = f"{cx},{cy-ry} {cx+rx},{cy} {cx},{cy+ry} {cx-rx},{cy}"
        return f'<polygon points="{pts}" fill="{fill}" stroke="{stroke}" stroke-width="1.4"/>'

    svg = [
        # Start -> Init pins -> Init servo/sensors -> WiFi -> loop entry
        f'<line x1="{c1}" y1="110" x2="{c1}" y2="142" stroke="#1E3A5F" stroke-width="1.35" marker-end="url(#arrN)"/>',
        f'<line x1="{c1}" y1="224" x2="{c1}" y2="256" stroke="#1E3A5F" stroke-width="1.35" marker-end="url(#arrN)"/>',
        f'<line x1="{c1}" y1="334" x2="{c1}" y2="366" stroke="#1E3A5F" stroke-width="1.35" marker-end="url(#arrN)"/>',
        # From Connect Wi-Fi (c1, y=422) orthogonally up-right to Read sensors (c2, y=104)
        f'<path d="M {c1+116},394 L 315,394 L 315,104 L {c2-116},104" fill="none" stroke="#1E3A5F" stroke-width="1.35" marker-end="url(#arrN)"/>',

        # Read sensors -> Diamond 1 (Wi-Fi / Server OK?)
        f'<line x1="{c2}" y1="138" x2="{c2}" y2="176" stroke="#1E3A5F" stroke-width="1.35" marker-end="url(#arrN)"/>',
        diamond_svg(c2, 224, 92, 48, "#1E3A5F", "#EFF6FF"),

        # Diamond 1 YES (down) -> ONLINE_SYNC
        f'<line x1="{c2}" y1="272" x2="{c2}" y2="322" stroke="#0F766E" stroke-width="1.4" marker-end="url(#arrT)"/>',
        # Diamond 1 NO (right) -> Diamond 2 (Mất mạng >= 15 s?)
        f'<line x1="{c2+92}" y1="224" x2="{c3-86}" y2="224" stroke="#B45309" stroke-width="1.4" marker-end="url(#arrA)"/>',
        diamond_svg(c3, 224, 86, 48, "#B45309", "#FFFBEB"),

        # Diamond 2 NO (up) -> DEGRADED_RETRY (<15 s)
        f'<line x1="{c3}" y1="176" x2="{c3}" y2="142" stroke="#B45309" stroke-width="1.35" marker-end="url(#arrA)"/>',
        # Diamond 2 YES (down) -> OFFLINE_AP_AUTO
        f'<line x1="{c3}" y1="272" x2="{c3}" y2="306" stroke="#B91C1C" stroke-width="1.4" marker-end="url(#arrR)"/>',
        # OFFLINE_AP -> Diamond 3 (Độ ẩm đất < 40%?)
        f'<line x1="{c3}" y1="378" x2="{c3}" y2="404" stroke="#B91C1C" stroke-width="1.35" marker-end="url(#arrR)"/>',
        diamond_svg(c3, 444, 88, 40, "#0F766E", "#F0FDFA"),

        # Diamond 3 YES (down) -> Soil Auto Pump
        f'<line x1="{c3}" y1="484" x2="{c3}" y2="508" stroke="#0F766E" stroke-width="1.35" marker-end="url(#arrT)"/>',
        # Diamond 3 NO (left) -> Safety caps check (c2, 444)
        f'<line x1="{c3-88}" y1="444" x2="{c2+116}" y2="444" stroke="#475569" stroke-width="1.3" marker-end="url(#arrS)"/>',

        # ONLINE_SYNC -> Safety caps check (straight down)
        f'<line x1="{c2}" y1="406" x2="{c2}" y2="424" stroke="#0F766E" stroke-width="1.3" marker-end="url(#arrT)"/>',

        # Return bus from Safety caps, Soil Pump, and DEGRADED_RETRY back to top of loop()
        # 1. DEGRADED_RETRY left -> top of Read sensors
        f'<path d="M {c3-122},104 L {c2+116},104" fill="none" stroke="#B45309" stroke-width="1.25" stroke-dasharray="4,3" marker-end="url(#arrA)"/>',
        # 2. Soil Auto Pump bottom -> left -> up return rail at x=336 -> Read sensors
        f'<path d="M {c3-122},534 L 336,534 L 336,120 L {c2-116},120" fill="none" stroke="#64748B" stroke-width="1.2" stroke-dasharray="4,3" marker-end="url(#arrS)"/>',
        # 3. Safety caps left -> join return rail at x=336
        f'<line x1="{c2-116}" y1="454" x2="336" y2="454" stroke="#64748B" stroke-width="1.2" stroke-dasharray="4,3"/>',
        # Small dot at junction
        '<circle cx="336" cy="454" r="2.6" fill="#64748B"/>',
    ]

    body = f"""
    <div class="title-bar">
      <div class="title-main">LƯU ĐỒ THUẬT TOÁN FIRMWARE ESP8266 (ISO 5807)</div>
      <div class="title-sub">Không chặn (<span class="mono">millis()</span> 32-bit) · Relay 1 = OFF khi boot · Bỏ KY-037 / PAM8403 / Relay 2</div>
    </div>

    <div class="col-cap" style="left:{c1-116}px;">A. Khởi tạo setup()</div>
    <div class="col-cap" style="left:{c2-116}px;">B. Vòng lặp loop() &amp; Đồng bộ</div>
    <div class="col-cap" style="left:{c3-122}px;">C. Ngoại tuyến &amp; Bảo vệ</div>

    <svg class="layer" width="{W}" height="{H}" viewBox="0 0 {W} {H}">
      <defs>
        <marker id="arrN" viewBox="0 0 8 8" refX="7" refY="4" markerWidth="6" markerHeight="6" orient="auto"><path d="M0,1 L7,4 L0,7 z" fill="#1E3A5F"/></marker>
        <marker id="arrT" viewBox="0 0 8 8" refX="7" refY="4" markerWidth="6" markerHeight="6" orient="auto"><path d="M0,1 L7,4 L0,7 z" fill="#0F766E"/></marker>
        <marker id="arrA" viewBox="0 0 8 8" refX="7" refY="4" markerWidth="6" markerHeight="6" orient="auto"><path d="M0,1 L7,4 L0,7 z" fill="#B45309"/></marker>
        <marker id="arrR" viewBox="0 0 8 8" refX="7" refY="4" markerWidth="6" markerHeight="6" orient="auto"><path d="M0,1 L7,4 L0,7 z" fill="#B91C1C"/></marker>
        <marker id="arrS" viewBox="0 0 8 8" refX="7" refY="4" markerWidth="6" markerHeight="6" orient="auto"><path d="M0,1 L7,4 L0,7 z" fill="#64748B"/></marker>
      </defs>
      {''.join(svg)}
    </svg>

    <!-- Column A -->
    <div class="fc-box fc-term" data-check="start" data-group="fc" style="left:{c1-116}px; top:70px; width:232px; height:40px;">
      <div class="fc-t">BẮT ĐẦU — Cấp nguồn 5V 2A (J1)</div>
    </div>

    <div class="fc-box" data-check="init_pins" data-group="fc" style="left:{c1-116}px; top:142px; width:232px; height:82px;">
      <div class="fc-t">Cấu hình chân an toàn (Boot Safe)</div>
      <div class="fc-s">
        <span class="mono">Relay 1 (D6) = OFF</span> · <span class="mono">Còi (D8) = LOW</span><br/>
        Đèn PK (<span class="mono">D0</span>) = LOW · Đèn PN (<span class="mono">D4</span>) = HIGH<br/>
        LED D4 STS (<span class="mono">SD3/GPIO10</span>) = ON (<span class="mono">dio</span>)
      </div>
    </div>

    <div class="fc-box" data-check="init_dev" data-group="fc" style="left:{c1-116}px; top:256px; width:232px; height:78px;">
      <div class="fc-t">Khởi tạo cơ cấu &amp; cảm biến</div>
      <div class="fc-s">
        Gắn Servo <b>SG90</b> (<span class="mono">D1: 500–2400 µs</span>)<br/>
        Đặt cửa chính về <b>0° (ĐÓNG)</b><br/>
        Bật <b>DHT11</b> (<span class="mono">D2</span>) &amp; đọc mẫu <b>ADC</b> (<span class="mono">A0</span>)
      </div>
    </div>

    <div class="fc-box" data-check="init_wifi" data-group="fc" style="left:{c1-116}px; top:366px; width:232px; height:56px;">
      <div class="fc-t">Kết nối Wi-Fi &amp; đặt hẹn <span class="mono">millis()</span></div>
      <div class="fc-s">Khởi động bộ đếm chu kỳ không chặn<br/>(trừ <span class="mono">uint32_t</span> an toàn tràn 49 ngày)</div>
    </div>

    <!-- Legend box in Column A bottom -->
    <div class="node node-white" data-check="legend" data-group="fc" style="left:{c1-116}px; top:474px; width:232px; height:86px; padding:7px 9px;">
      <div style="font-size:8.8px; font-weight:700; color:#1E3A5F; margin-bottom:5px;">KÝ HIỆU CHUẨN ISO 5807</div>
      <div style="display:flex; align-items:center; gap:7px; font-size:8.3px; color:#475569; margin-bottom:4px;">
        <span style="display:inline-block; width:24px; height:11px; border:1.2px solid #1E3A5F; border-radius:6px; background:#EFF6FF;"></span> Điểm bắt đầu / kết thúc
      </div>
      <div style="display:flex; align-items:center; gap:7px; font-size:8.3px; color:#475569; margin-bottom:4px;">
        <span style="display:inline-block; width:24px; height:11px; border:1.2px solid #1E3A5F; border-radius:1px; background:#F8FAFC;"></span> Bước xử lý / lệnh IO
      </div>
      <div style="display:flex; align-items:center; gap:7px; font-size:8.3px; color:#475569;">
        <span style="display:inline-block; width:14px; height:14px; border:1.2px solid #1E3A5F; background:#EFF6FF; transform:rotate(45deg) scale(0.72); margin:0 5px;"></span> Điều kiện rẽ nhánh
      </div>
    </div>

    <!-- Column B -->
    <div class="fc-box" data-check="read_sen" data-group="fc" style="left:{c2-116}px; top:70px; width:232px; height:68px; background:#F0FDFA; border-color:#0F766E;">
      <div class="fc-t">Đọc cảm biến &amp; sự kiện vòng lặp</div>
      <div class="fc-s"><b>DHT11</b> (<span class="mono">D2</span>) · <b>LM393/YL-69</b> (<span class="mono">A0</span>)<br/>Kiểm tra trạng thái Wi-Fi &amp; server <span class="mono">:8088</span></div>
    </div>

    <div class="dm-lbl" style="left:{c2-64}px; top:202px; width:128px; height:44px;">Wi-Fi / Server<br/>hoạt động OK?</div>

    <div class="br-lbl" style="left:{c2+8}px; top:284px; color:#0F766E;">Có</div>
    <div class="br-lbl" style="left:{c2+110}px; top:206px; color:#B45309;">Không</div>

    <div class="fc-box" data-check="online_box" data-group="fc" style="left:{c2-116}px; top:322px; width:232px; height:84px; border-color:#0F766E; background:#F0FDFA;">
      <div class="fc-t">ONLINE_SYNC — Điều khiển từ Server</div>
      <div class="fc-s">
        LED D4 STS = <b>OFF</b> · <span class="mono">GET /api/state</span><br/>
        Điều khiển <b>5 chấp hành</b> (Cửa, 2 Đèn, Bơm, Còi)<br/>
        Đẩy bù sự kiện offline nếu vừa kết nối lại
      </div>
    </div>

    <div class="fc-box" data-check="safety_box" data-group="fc" style="left:{c2-116}px; top:424px; width:232px; height:62px;">
      <div class="fc-t">Giám sát giới hạn an toàn (Watchdog)</div>
      <div class="fc-s">
        Tự ngắt <b>Bơm ≤ 120 s</b> · <b>Còi ≤ 30 s</b><br/>
        Lưu trạng thái vào ring buffer 16 mục
      </div>
    </div>

    <!-- Column C -->
    <div class="fc-box" data-check="degraded_box" data-group="fc" style="left:{c3-122}px; top:70px; width:244px; height:72px; border-color:#B45309; background:#FFFBEB;">
      <div class="fc-t">DEGRADED_RETRY (&lt; 15 s)</div>
      <div class="fc-s">
        Thử kết nối lại với backoff <b>1 s → 30 s</b><br/>
        Chưa bật SoftAP · giữ tải an toàn<br/>
        <span class="mono">millis()</span> chờ chu kỳ kế tiếp
      </div>
    </div>

    <div class="dm-lbl" style="left:{c3-60}px; top:202px; width:120px; height:44px; color:#B45309;">Mất mạng<br/>≥ 15 giây?</div>
    <div class="br-lbl" style="left:{c3+8}px; top:152px; color:#B45309;">Không</div>
    <div class="br-lbl" style="left:{c3+8}px; top:280px; color:#B91C1C;">Có</div>

    <div class="fc-box" data-check="offline_box" data-group="fc" style="left:{c3-122}px; top:306px; width:244px; height:72px; border-color:#B91C1C; background:#FEF2F2;">
      <div class="fc-t">OFFLINE_AP_AUTO (≥ 15 s)</div>
      <div class="fc-s">
        LED D4 STS = <b>ON</b> · Bật <span class="mono">SmartHome-Offline-AP</span><br/>
        Khóa lệnh mở cửa chính (<span class="mono">DOOR_OPEN=false</span>)<br/>
        Chỉ cho phép đèn/bơm cục bộ
      </div>
    </div>

    <div class="dm-lbl" style="left:{c3-58}px; top:425px; width:116px; height:38px; color:#0F766E;">Độ ẩm đất<br/>&lt; 40%?</div>
    <div class="br-lbl" style="left:{c3+8}px; top:488px; color:#0F766E;">Có</div>
    <div class="br-lbl" style="left:{c3-118}px; top:426px; color:#475569;">Không</div>

    <div class="fc-box" data-check="pump_auto" data-group="fc" style="left:{c3-122}px; top:508px; width:244px; height:52px; border-color:#0F766E; background:#F0FDFA;">
      <div class="fc-t">Tưới tự động (<span class="mono">soil_auto_offline</span>)</div>
      <div class="fc-s">Bật Relay 1 khi &lt; 40% · Tắt khi ≥ 70% hoặc 120 s</div>
    </div>

    <div class="footnote">
      <b>Ghi chú đối chiếu firmware:</b> <span class="mono">WIFI_AP_FALLBACK_AFTER_MS = 15000</span>, <span class="mono">PUMP_MAX_CONTINUOUS_RUN_MS = 120000</span>, <span class="mono">SIREN_MAX_OFFLINE_RUN_MS = 30000</span>. Đã loại bỏ nhánh xử lý <span class="mono">KY-037 (D5)</span> và <span class="mono">Relay 2 loa (D7)</span> vì không lắp trên nguyên mẫu vật lý.
    </div>
    """
    return wrap_html(W, H, body, extra_css), W, H


# ---------------------------------------------------------------------------
# 5. sw_arch_offline_fsm.png — UML State Machine Diagram
# ---------------------------------------------------------------------------
def build_offline_fsm() -> tuple[str, int, int]:
    W, H = 960, 520
    extra_css = """
    .st {
      position: absolute;
      border: 1.5px solid #1E3A5F;
      background: #FFFFFF;
      border-radius: 9px;
      overflow: hidden;
    }
    .st-hdr {
      font-family: 'Consolas', monospace;
      font-size: 10px; font-weight: 700;
      padding: 4px 8px;
      border-bottom: 1px solid #CBD5E1;
      background: #EFF6FF;
      color: #1E3A5F;
      text-align: center;
    }
    .st-body {
      font-size: 8.5px; color: #334155;
      line-height: 1.35;
      padding: 5px 8px;
    }
    .tr-lbl {
      position: absolute;
      font-size: 8px; color: #0F172A;
      background: #FFFFFF; border: 0.75px solid #CBD5E1;
      border-radius: 2px; padding: 1.5px 5px;
      line-height: 1.25;
      font-family: 'Consolas', monospace;
    }
    """

    # Positions (left, top, width, height)
    # Row 1: Init dot -> BOOT_SAFE -> ONLINE_SYNC -> DEGRADED_RETRY
    # Row 2: RECONNECT_RESYNC (under ONLINE_SYNC) <- OFFLINE_AP_AUTO (under DEGRADED_RETRY)
    svg = [
        # Initial pseudostate
        '<circle cx="44" cy="148" r="9" fill="#0F172A"/>',
        '<line x1="53" y1="148" x2="78" y2="148" stroke="#0F172A" stroke-width="1.5" marker-end="url(#arrK)"/>',
        # BOOT_SAFE -> ONLINE_SYNC
        '<line x1="258" y1="148" x2="340" y2="148" stroke="#0F766E" stroke-width="1.5" marker-end="url(#arrT)"/>',
        # ONLINE_SYNC -> DEGRADED_RETRY (top arrow)
        '<line x1="576" y1="126" x2="670" y2="126" stroke="#B45309" stroke-width="1.5" marker-end="url(#arrA)"/>',
        # DEGRADED_RETRY -> ONLINE_SYNC (bottom arrow)
        '<line x1="670" y1="170" x2="576" y2="170" stroke="#0F766E" stroke-width="1.5" marker-end="url(#arrT)"/>',
        # DEGRADED_RETRY -> OFFLINE_AP_AUTO (down)
        '<line x1="798" y1="222" x2="798" y2="296" stroke="#B91C1C" stroke-width="1.5" marker-end="url(#arrR)"/>',
        # OFFLINE_AP_AUTO -> RECONNECT_RESYNC (left)
        '<line x1="670" y1="366" x2="576" y2="366" stroke="#0F766E" stroke-width="1.5" marker-end="url(#arrT)"/>',
        # RECONNECT_RESYNC -> ONLINE_SYNC (up)
        '<line x1="458" y1="296" x2="458" y2="222" stroke="#1E3A5F" stroke-width="1.5" marker-end="url(#arrN)"/>',
        # Self-loop on OFFLINE_AP_AUTO (soil auto) on left-bottom corner? Put cleanly on bottom!
        '<path d="M 730,436 L 730,460 L 866,460 L 866,436" fill="none" stroke="#B91C1C" stroke-width="1.3" marker-end="url(#arrR)"/>',
        # BOOT_SAFE -> OFFLINE_AP_AUTO orthogonal dashed shortcut if Wi-Fi fails >=15s at boot
        '<path d="M 168,222 L 168,396 L 340,396" fill="none" stroke="none"/>',
        '<path d="M 168,222 L 168,454 L 680,454" fill="none" stroke="#64748B" stroke-width="1.2" stroke-dasharray="4,3" marker-end="url(#arrS)"/>',
    ]

    body = f"""
    <div class="title-bar">
      <div class="title-main">MÁY TRẠNG THÁI NGOẠI TUYẾN &amp; PHỤC HỒI (UML FSM)</div>
      <div class="title-sub"><span class="mono">offline_fsm.h</span> · <span class="mono">offline_safety_config.h</span> · 5 thiết bị chấp hành thực tế</div>
    </div>

    <svg class="layer" width="{W}" height="{H}" viewBox="0 0 {W} {H}">
      <defs>
        <marker id="arrK" viewBox="0 0 8 8" refX="7" refY="4" markerWidth="6" markerHeight="6" orient="auto"><path d="M0,1 L7,4 L0,7 z" fill="#0F172A"/></marker>
        <marker id="arrN" viewBox="0 0 8 8" refX="7" refY="4" markerWidth="6" markerHeight="6" orient="auto"><path d="M0,1 L7,4 L0,7 z" fill="#1E3A5F"/></marker>
        <marker id="arrT" viewBox="0 0 8 8" refX="7" refY="4" markerWidth="6" markerHeight="6" orient="auto"><path d="M0,1 L7,4 L0,7 z" fill="#0F766E"/></marker>
        <marker id="arrA" viewBox="0 0 8 8" refX="7" refY="4" markerWidth="6" markerHeight="6" orient="auto"><path d="M0,1 L7,4 L0,7 z" fill="#B45309"/></marker>
        <marker id="arrR" viewBox="0 0 8 8" refX="7" refY="4" markerWidth="6" markerHeight="6" orient="auto"><path d="M0,1 L7,4 L0,7 z" fill="#B91C1C"/></marker>
        <marker id="arrS" viewBox="0 0 8 8" refX="7" refY="4" markerWidth="6" markerHeight="6" orient="auto"><path d="M0,1 L7,4 L0,7 z" fill="#64748B"/></marker>
      </defs>
      {''.join(svg)}
    </svg>

    <!-- BOOT_SAFE -->
    <div class="st" data-check="st_boot" data-group="st" style="left:78px; top:76px; width:180px; height:146px;">
      <div class="st-hdr">BOOT_SAFE</div>
      <div class="st-body">
        <b>entry /</b><br/>
        • <span class="mono">Relay 1 (D6) = OFF</span><br/>
        • <span class="mono">Còi (D8) = LOW</span><br/>
        • <span class="mono">SG90 (D1) = 0°</span> (đóng)<br/>
        • <span class="mono">D0=LOW</span>, <span class="mono">D4=HIGH</span><br/>
        • <span class="mono">LED D4 STS = ON</span>
      </div>
    </div>

    <!-- ONLINE_SYNC -->
    <div class="st" data-check="st_online" data-group="st" style="left:340px; top:76px; width:236px; height:146px; border-color:#0F766E;">
      <div class="st-hdr" style="background:#F0FDFA; color:#0F766E;">ONLINE_SYNC</div>
      <div class="st-body">
        <b>do /</b><br/>
        • <span class="mono">LED D4 STS = OFF</span> (đã kết nối)<br/>
        • Hỏi <span class="mono">HTTP GET /api/state</span><br/>
        • Thực thi <b>5 thiết bị</b> từ Server<br/>
        • Gửi <b>DHT11</b> (D2) + <b>Soil LM393</b> (A0)<br/>
        • RBAC kiểm soát tập trung tại Server
      </div>
    </div>

    <!-- DEGRADED_RETRY -->
    <div class="st" data-check="st_deg" data-group="st" style="left:670px; top:76px; width:256px; height:146px; border-color:#B45309;">
      <div class="st-hdr" style="background:#FFFBEB; color:#B45309;">DEGRADED_RETRY (&lt; 15 s)</div>
      <div class="st-body">
        <b>do /</b><br/>
        • Đếm <span class="mono">now_ms - disconnected_since_ms</span><br/>
        • Backoff kết nối lại: <span class="mono">1 s → 30 s</span><br/>
        • Giữ trạng thái an toàn hiện hành<br/>
        • Chưa kích hoạt SoftAP dự phòng<br/>
        • Giám sát <span class="mono">PUMP_MAX 120s / SIREN_MAX 30s</span>
      </div>
    </div>

    <!-- RECONNECT_RESYNC -->
    <div class="st" data-check="st_resync" data-group="st" style="left:340px; top:296px; width:236px; height:140px; border-color:#1E3A5F;">
      <div class="st-hdr">RECONNECT_RESYNC</div>
      <div class="st-body">
        <b>entry /</b><br/>
        • Xả ring buffer (tối đa <b>16 sự kiện</b>)<br/>
        • Tăng bộ đếm <span class="mono">offline_resync_count++</span><br/>
        • Đối chiếu trạng thái DB ↔ phần cứng<br/>
        • Tắt SoftAP, chuyển <span class="mono">LED D4 STS = OFF</span><br/>
        • Trả quyền điều khiển về RBAC Server
      </div>
    </div>

    <!-- OFFLINE_AP_AUTO -->
    <div class="st" data-check="st_off" data-group="st" style="left:670px; top:296px; width:256px; height:140px; border-color:#B91C1C;">
      <div class="st-hdr" style="background:#FEF2F2; color:#B91C1C;">OFFLINE_AP_AUTO (≥ 15 s)</div>
      <div class="st-body">
        <b>entry /</b> bật <span class="mono">SmartHome-Offline-AP</span><br/>
        • <span class="mono">LED D4 STS = ON</span> (đỏ báo mất mạng)<br/>
        • <b>Khóa mở cửa</b> (<span class="mono">DOOR_OPEN = false</span>)<br/>
        • <span class="mono">soil_auto_offline</span>: bật &lt;40% / tắt ≥70%<br/>
        • An toàn: <span class="mono">PUMP_MAX 120s · SIREN_MAX 30s</span><br/>
        • Ghi sự kiện vào ring buffer (16 mục)
      </div>
    </div>

    <!-- Transition Labels -->
    <div class="tr-lbl" data-check="t1" data-group="tr" style="left:264px; top:122px; color:#0F766E;">wifi_ok<br/>/ server_up</div>
    <div class="tr-lbl" data-check="t2" data-group="tr" style="left:584px; top:98px; color:#B45309;">hb_miss<br/>/ start_timer</div>
    <div class="tr-lbl" data-check="t3" data-group="tr" style="left:584px; top:176px; color:#0F766E;">server_ok<br/>[t &lt; 15 s]</div>
    <div class="tr-lbl" data-check="t4" data-group="tr" style="left:806px; top:242px; color:#B91C1C;">[elapsed ≥ 15 s]<br/>/ enable_SoftAP</div>
    <div class="tr-lbl" data-check="t5" data-group="tr" style="left:583px; top:332px; color:#0F766E;">server_ok<br/>/ flush_queue</div>
    <div class="tr-lbl" data-check="t6" data-group="tr" style="left:466px; top:242px; color:#1E3A5F;">resync_done<br/>/ online_mode</div>
    <div class="tr-lbl" data-check="t7" data-group="tr" style="left:708px; top:449px; color:#B91C1C;">soil &lt; 40% / pump ON · ≥ 70% hoặc 120s / OFF</div>
    <div class="tr-lbl" data-check="t8" data-group="tr" style="left:244px; top:443px; color:#475569;">boot_timeout [no Wi-Fi ≥ 15 s] / fallback AP</div>

    <div class="footnote">
      <b>Hằng số kiểm chứng:</b> <span class="mono">WIFI_AP_FALLBACK_AFTER_MS = 15000</span> · <span class="mono">PUMP_MAX_CONTINUOUS_RUN_MS = 120000</span> · <span class="mono">SIREN_MAX_OFFLINE_RUN_MS = 30000</span> · <span class="mono">OFFLINE_EVENT_RING_CAPACITY = 16</span> · <span class="mono">OFFLINE_MAIN_DOOR_OPEN_ALLOWED = false</span>. Cảm biến ngoại tuyến chỉ gồm DHT11 &amp; LM393/YL-69.
    </div>
    """
    return wrap_html(W, H, body, extra_css), W, H


# ---------------------------------------------------------------------------
# 6. sw_arch_db_erd.png — Clean Crow's-Foot ERD (Real 26-table SQLite WAL DB)
# ---------------------------------------------------------------------------
def build_db_erd() -> tuple[str, int, int]:
    W, H = 960, 610
    extra_css = """
    .ent {
      position: absolute;
      border: 1.2px solid #1E3A5F;
      background: #FFFFFF;
      border-radius: 2px;
      overflow: hidden;
    }
    .ent-hdr {
      font-family: 'Consolas', monospace;
      font-size: 9.2px; font-weight: 700;
      padding: 3px 6px;
      background: #EFF6FF;
      color: #1E3A5F;
      border-bottom: 1px solid #93C5FD;
      display: flex; justify-content: space-between;
    }
    .ent-hdr-teal { background: #F0FDFA; color: #0F766E; border-bottom-color: #5EEAD4; }
    .ent-hdr-amb  { background: #FFFBEB; color: #B45309; border-bottom-color: #FCD34D; }
    .ent-row {
      font-family: 'Consolas', monospace;
      font-size: 7.9px;
      color: #1E293B;
      padding: 1.8px 6px;
      border-bottom: 0.5px solid #F1F5F9;
      display: flex; align-items: center; gap: 4px;
      line-height: 1.25;
      white-space: nowrap;
    }
    .k-pk { color: #B91C1C; font-weight: 700; min-width: 16px; }
    .k-fk { color: #0F766E; font-weight: 700; min-width: 16px; }
    .k-sp { min-width: 16px; }
    .ty { margin-left: auto; color: #64748B; font-size: 7.3px; }
    .grp-lbl {
      position: absolute; top: 44px; font-size: 8.6px; font-weight: 700;
      color: #64748B; text-transform: uppercase; letter-spacing: 0.5px;
    }
    """

    def ent(cid, x, y, w, name, rows, hdr_cls="", tag=""):
        rhtml = ""
        for kind, col, typ in rows:
            kc = "k-pk" if kind == "PK" else ("k-fk" if kind == "FK" else "k-sp")
            kl = kind if kind in ("PK", "FK") else ""
            rhtml += f'<div class="ent-row"><span class="{kc}">{kl}</span><span>{col}</span><span class="ty">{typ}</span></div>'
        tag_html = f'<span style="font-size:7.6px; color:#64748B;">{tag}</span>' if tag else ""
        return f"""
        <div class="ent" data-check="{cid}" data-group="ent" style="left:{x}px; top:{y}px; width:{w}px;">
          <div class="ent-hdr {hdr_cls}"><span>{name}</span>{tag_html}</div>
          {rhtml}
        </div>
        """

    entities = [
        # Col 1: Auth & RBAC (y shifted +10px below top bus y=64)
        ent("roles", 24, 78, 230, "roles", [
            ("PK", "role_code", "TEXT"),
            ("", "tier (1/2/3)", "INT"),
            ("", "display_name_vi", "TEXT"),
        ], "", "3 cấp"),
        ent("users", 24, 162, 230, "users", [
            ("PK", "user_id", "TEXT"),
            ("FK", "role_code", "TEXT"),
            ("", "email · tier", "TEXT/INT"),
            ("", "password_hash", "TEXT"),
            ("", "is_allowlisted", "INT"),
            ("", "is_active", "INT"),
        ]),
        ent("sessions", 24, 296, 230, "sessions", [
            ("PK", "session_id", "TEXT"),
            ("FK", "user_id", "TEXT"),
            ("FK", "invite_jti", "TEXT"),
            ("", "tier · source", "INT/TEXT"),
            ("", "expires_at", "REAL"),
            ("", "revoked_at", "REAL"),
        ]),
        ent("invites", 24, 428, 230, "invites (QR/PIN)", [
            ("PK", "jti", "TEXT"),
            ("FK", "owner_user_id", "TEXT"),
            ("", "token_hash", "TEXT"),
            ("", "tier · revoked", "INT"),
            ("", "expires_at", "REAL"),
        ], "ent-hdr-amb", "QR"),

        # Col 2: Devices & Audit
        ent("devices", 340, 78, 265, "devices", [
            ("PK", "device_id", "TEXT"),
            ("", "device_name", "TEXT"),
            ("", "gpio_pin (D0,D1,D4,D6,D8)", "TEXT"),
            ("", "min_tier_required", "INT"),
            ("", "offline_controllable", "INT"),
        ], "ent-hdr-teal", "5 lắp thật*"),
        ent("device_state", 340, 208, 265, "device_state", [
            ("PK", "device_id", "TEXT"),
            ("", "state · version", "TEXT/INT"),
            ("", "last_client_id", "TEXT"),
            ("", "last_client_seq", "INT"),
            ("", "last_client_ts_ms", "INT"),
        ], "ent-hdr-teal", "1:1"),
        ent("otp_challenges", 340, 336, 265, "otp_challenges", [
            ("PK", "challenge_id", "TEXT"),
            ("", "email · purpose", "TEXT"),
            ("", "otp_hash · otp_salt", "TEXT"),
            ("", "expires_at · used", "REAL/INT"),
            ("", "failed_attempts", "INT"),
        ], "ent-hdr-amb", "OTP Gmail"),
        ent("audit_logs", 340, 456, 265, "audit_logs", [
            ("PK", "log_id", "INT"),
            ("FK", "user_id · tier", "TEXT/INT"),
            ("", "category · event_type", "TEXT"),
            ("", "ts_iso · summary", "TEXT"),
        ], "", "Chỉ ghi thêm"),

        # Col 3: Automation & Voice Commands
        ent("automation_rules", 690, 78, 246, "automation_rules", [
            ("PK", "rule_id", "TEXT"),
            ("FK", "owner_user_id", "TEXT"),
            ("FK", "when_device_id", "TEXT"),
            ("FK", "then_device_id", "TEXT"),
            ("", "delay_seconds · enabled", "REAL/INT"),
        ], "ent-hdr-teal"),
        ent("compound_automation_rules", 690, 204, 246, "compound_automation_rules", [
            ("PK", "rule_id", "TEXT"),
            ("FK", "owner_user_id", "TEXT"),
            ("", "logic (AND/OR)", "TEXT"),
            ("", "conditions_json", "TEXT"),
            ("", "actions_json · hysteresis", "TEXT"),
        ], "ent-hdr-teal"),
        ent("timers_pool", 690, 330, 246, "timers_pool", [
            ("PK", "timer_id", "TEXT"),
            ("FK", "owner_user_id", "TEXT"),
            ("FK", "device_id", "TEXT"),
            ("", "fire_at_epoch · status", "REAL/TEXT"),
        ]),
        ent("custom_commands", 690, 434, 246, "custom_commands", [
            ("PK", "command_id", "TEXT"),
            ("FK", "owner_user_id", "TEXT"),
            ("", "phrase_norm", "TEXT"),
            ("", "steps_json · enabled", "TEXT/INT"),
        ]),
    ]

    def crow_right(x, y, col="#475569"):
        return f'<path d="M {x-7},{y-4} L {x},{y} L {x-7},{y+4} M {x-9},{y-4} L {x-9},{y+4}" fill="none" stroke="{col}" stroke-width="1.1"/>'

    def one_v(x, y, col="#475569"):
        return f'<line x1="{x-5}" y1="{y}" x2="{x+5}" y2="{y}" stroke="{col}" stroke-width="1.2"/>'

    def one_h(x, y, col="#475569"):
        return f'<line x1="{x}" y1="{y-5}" x2="{x}" y2="{y+5}" stroke="{col}" stroke-width="1.2"/>'

    svg = [
        # roles (bottom) 1 -- * users (top)
        '<line x1="139" y1="142" x2="139" y2="162" stroke="#1E3A5F" stroke-width="1.2"/>',
        one_v(139, 146, "#1E3A5F"),
        '<path d="M 135,155 L 139,162 L 143,155" fill="none" stroke="#1E3A5F" stroke-width="1.1"/>',

        # users (bottom) 1 -- * sessions (top)
        '<line x1="139" y1="274" x2="139" y2="296" stroke="#1E3A5F" stroke-width="1.2"/>',
        one_v(139, 278, "#1E3A5F"),
        '<path d="M 135,289 L 139,296 L 143,289" fill="none" stroke="#1E3A5F" stroke-width="1.1"/>',

        # invites (top) 1 -- * sessions (bottom)
        '<line x1="139" y1="428" x2="139" y2="408" stroke="#B45309" stroke-width="1.2"/>',
        one_v(139, 424, "#B45309"),
        '<path d="M 135,415 L 139,408 L 143,415" fill="none" stroke="#B45309" stroke-width="1.1"/>',

        # users (left bus x=12) -> invites (owner_user_id)
        '<path d="M 24,210 L 12,210 L 12,472 L 24,472" fill="none" stroke="#64748B" stroke-width="1.1"/>',
        one_h(21, 210, "#64748B"),
        '<path d="M 17,468 L 24,472 L 17,476" fill="none" stroke="#64748B" stroke-width="1.1"/>',

        # users -> audit_logs (via gutter 1: x=278)
        '<path d="M 254,228 L 278,228 L 278,494 L 340,494" fill="none" stroke="#475569" stroke-width="1.15"/>',
        one_h(259, 228, "#475569"),
        crow_right(340, 494, "#475569"),

        # devices (bottom) 1 -- 1 device_state (top)
        '<line x1="472" y1="178" x2="472" y2="208" stroke="#0F766E" stroke-width="1.3"/>',
        one_v(472, 183, "#0F766E"),
        one_v(472, 203, "#0F766E"),

        # devices -> automation_rules (via gutter 2: x=632)
        '<path d="M 605,114 L 632,114 L 632,128 L 690,128" fill="none" stroke="#0F766E" stroke-width="1.2"/>',
        one_h(610, 114, "#0F766E"),
        crow_right(690, 128, "#0F766E"),

        # devices -> timers_pool (via gutter 2: x=646)
        '<path d="M 605,136 L 646,136 L 646,378 L 690,378" fill="none" stroke="#0F766E" stroke-width="1.15"/>',
        one_h(610, 136, "#0F766E"),
        crow_right(690, 378, "#0F766E"),

        # users -> automation_rules/compound/timers/custom via clean rail y=65 (below grp-lbl!)
        '<path d="M 254,194 L 298,194 L 298,65 L 664,65 L 664,478 L 690,478" fill="none" stroke="#1E3A5F" stroke-width="1.1" stroke-dasharray="4,3"/>',
        '<line x1="664" y1="108" x2="690" y2="108" stroke="#1E3A5F" stroke-width="1.1" stroke-dasharray="4,3"/>',
        '<line x1="664" y1="244" x2="690" y2="244" stroke="#1E3A5F" stroke-width="1.1" stroke-dasharray="4,3"/>',
        '<line x1="664" y1="360" x2="690" y2="360" stroke="#1E3A5F" stroke-width="1.1" stroke-dasharray="4,3"/>',
        one_h(259, 194, "#1E3A5F"),
        crow_right(690, 108, "#1E3A5F"),
        crow_right(690, 244, "#1E3A5F"),
        crow_right(690, 360, "#1E3A5F"),
        crow_right(690, 478, "#1E3A5F"),
        '<circle cx="664" cy="108" r="2.2" fill="#1E3A5F"/>',
        '<circle cx="664" cy="244" r="2.2" fill="#1E3A5F"/>',
        '<circle cx="664" cy="360" r="2.2" fill="#1E3A5F"/>',
    ]

    body = f"""
    <div class="title-bar">
      <div class="title-main">LƯỢC ĐỒ THỰC THỂ (CROW'S-FOOT ERD) — SQLITE WAL (26 BẢNG)</div>
      <div class="title-sub"><span class="mono">smarthome.db</span> · 12 bảng lõi · Đã bỏ <span class="mono">ky037_sound_events</span></div>
    </div>

    <div class="grp-lbl" style="left:24px;">Nhóm 1: Xác thực &amp; RBAC</div>
    <div class="grp-lbl" style="left:340px;">Nhóm 2: Thiết bị, OTP &amp; Nhật ký</div>
    <div class="grp-lbl" style="left:690px;">Nhóm 3: Tự động hóa &amp; Lệnh</div>

    <svg class="layer" width="{W}" height="{H}" viewBox="0 0 {W} {H}">
      {''.join(svg)}
    </svg>

    {''.join(entities)}

    <div class="footnote">
      <b>*Ghi chú:</b> Bảng <span class="mono">devices</span> vận hành thực tế <b>5 thiết bị</b> (<span class="mono">main_door, living_room_light, bedroom_light, garden_pump, alarm_siren</span>); dòng dự phòng <span class="mono">speaker_amp (D7)</span> không lắp phần cứng.
      <b>14 bảng phụ khác trong 26 bảng WAL:</b> <span class="mono">rules_pool, schedules, pending_confirmations, user_sessions, aoede_audio_cache, voiceprints, trusted_devices, owner_pin_security, login_rate_limits, knowledge_rag, ir_remote_codes, system_kv_meta, system_state_meta, schema_migrations</span>. Nét đứt xanh: khóa ngoại <span class="mono">owner_user_id</span>.
    </div>
    """
    return wrap_html(W, H, body, extra_css), W, H


# ---------------------------------------------------------------------------
# 7. sw_arch_rbac_qr.png — Split Technical Plate (RBAC Matrix + QR Lifecycle)
# ---------------------------------------------------------------------------
def build_rbac_qr() -> tuple[str, int, int]:
    W, H = 960, 480
    extra_css = """
    .sec-hdr {
      position: absolute; top: 56px;
      font-size: 10.5px; font-weight: 700; color: #1E3A5F;
      border-bottom: 1.2px solid #1E3A5F; padding-bottom: 3px;
    }
    table.rbac {
      position: absolute; left: 24px; top: 82px; width: 572px;
      border-collapse: collapse; font-size: 9px;
    }
    table.rbac th {
      background: #EFF6FF; color: #1E3A5F; font-weight: 700;
      border: 1px solid #94A3B8; padding: 5px 6px; text-align: center;
      line-height: 1.2;
    }
    table.rbac th.left { text-align: left; width: 222px; }
    table.rbac td {
      border: 1px solid #CBD5E1; padding: 4.5px 6px; text-align: center;
      color: #0F172A; background: #FFFFFF;
    }
    table.rbac td.left { text-align: left; font-weight: 500; }
    table.rbac tr.grp td {
      background: #F1F5F9; color: #475569; font-weight: 700;
      font-size: 8px; text-transform: uppercase; letter-spacing: 0.5px;
      text-align: left; padding: 3px 6px;
    }
    .ok { color: #0F766E; font-weight: 700; background: #F0FDFA !important; }
    .no { color: #B91C1C; font-weight: 700; background: #FEF2F2 !important; }
    .own { color: #B45309; font-weight: 700; background: #FFFBEB !important; }
    .qr-step {
      position: absolute; left: 636px; width: 300px;
      border: 1.2px solid #1E3A5F; background: #F8FAFC;
      border-radius: 3px; padding: 7px 10px;
    }
    .qr-num {
      display: inline-block; width: 17px; height: 17px; line-height: 17px;
      text-align: center; border-radius: 50%;
      background: #1E3A5F; color: #FFFFFF; font-size: 9px; font-weight: 700;
      margin-right: 6px;
    }
    .qr-t { font-size: 10px; font-weight: 700; color: #0F172A; display: flex; align-items: center; }
    .qr-b { font-size: 8.5px; color: #475569; margin-top: 3px; line-height: 1.32; padding-left: 23px; }
    """

    rows = [
        ("grp", "5 Thiết bị chấp hành thực tế (nguyên mẫu đã hàn)"),
        ("Cửa chính · SG90 (<span class='mono'>D1/J3</span>)", "ok", "✓ Mở/Đóng", "no", "✕ HTTP 403", "no", "✕ HTTP 403"),
        ("Còi báo động (<span class='mono'>D8/J6 · Q1 S9013</span>)", "ok", "✓ Bật/Tắt", "no", "✕ HTTP 403", "no", "✕ HTTP 403"),
        ("Bơm tưới cây · Relay 1 (<span class='mono'>D6/J7–J8</span>)", "ok", "✓ Bật/Tắt", "ok", "✓ Bật/Tắt", "no", "✕ HTTP 403"),
        ("Đèn phòng khách (<span class='mono'>D0/J4 · HIGH</span>)", "ok", "✓ Bật/Tắt", "ok", "✓ Bật/Tắt", "ok", "✓ Bật/Tắt"),
        ("Đèn phòng ngủ (<span class='mono'>D4/J5 · LOW</span>)", "ok", "✓ Bật/Tắt", "ok", "✓ Bật/Tắt", "ok", "✓ Bật/Tắt"),
        ("grp", "Quyền hệ thống, tự động hóa &amp; quản trị"),
        ("Quy tắc &amp; Hẹn giờ (<span class='mono'>rules/timers</span>)", "ok", "✓ Toàn bộ", "own", "◐ Của mình", "no", "✕ HTTP 403"),
        ("Lệnh tùy chỉnh (xác nhận 1 lần)", "ok", "✓ Tạo/Chạy", "own", "◐ Của mình", "no", "✕ HTTP 403"),
        ("Nhật ký kiểm toán (<span class='mono'>audit_logs</span>)", "ok", "✓ Xem hết", "no", "✕ HTTP 403", "no", "✕ HTTP 403"),
        ("Tạo / Thu hồi mã QR &amp; PIN", "ok", "✓ Toàn quyền", "no", "✕ HTTP 403", "no", "✕ HTTP 403"),
        ("Quản trị tài khoản &amp; Allowlist", "ok", "✓ Toàn quyền", "no", "✕ HTTP 403", "no", "✕ HTTP 403"),
    ]
    tr_html = ""
    for item in rows:
        if item[0] == "grp":
            tr_html += f'<tr class="grp"><td colspan="4">{item[1]}</td></tr>'
        else:
            tr_html += f'<tr><td class="left">{item[0]}</td><td class="{item[1]}">{item[2]}</td><td class="{item[3]}">{item[4]}</td><td class="{item[5]}">{item[6]}</td></tr>'

    # Right column QR arrows
    svg = [
        '<line x1="616" y1="56" x2="616" y2="424" stroke="#CBD5E1" stroke-width="1"/>',
        '<line x1="786" y1="146" x2="786" y2="170" stroke="#1E3A5F" stroke-width="1.4" marker-end="url(#arrN)"/>',
        '<line x1="786" y1="234" x2="786" y2="258" stroke="#0F766E" stroke-width="1.4" marker-end="url(#arrT)"/>',
        '<line x1="786" y1="322" x2="786" y2="346" stroke="#B91C1C" stroke-width="1.4" marker-end="url(#arrR)"/>',
    ]

    body = f"""
    <div class="title-bar">
      <div class="title-main">PHÂN QUYỀN RBAC 3 CẤP &amp; VÒNG ĐỜI TRUY CẬP KHÁCH QR</div>
      <div class="title-sub">Nguồn sự thật máy chủ: <span class="mono">tier_permissions.py</span> · <span class="mono">session.tier ≤ device.min_tier</span></div>
    </div>

    <div class="sec-hdr" style="left:24px; width:572px;">A. Ma trận quyền truy cập 3 cấp (5 thiết bị lắp thật + 5 nhóm quyền)</div>
    <div class="sec-hdr" style="left:636px; width:300px;">B. Vòng đời phiên Khách QR (<span class="mono">invites</span>)</div>

    <table class="rbac" data-check="rbac_tbl" data-group="main">
      <thead>
        <tr>
          <th class="left">Thiết bị / Nhóm chức năng</th>
          <th>Cấp 1 · Chủ nhà<br/><span style="font-size:7.6px;font-weight:400;">ADMIN (5/5)</span></th>
          <th>Cấp 2 · Thành viên<br/><span style="font-size:7.6px;font-weight:400;">MEMBER (3/5)</span></th>
          <th>Cấp 3 · Khách QR<br/><span style="font-size:7.6px;font-weight:400;">GUEST (2/5)</span></th>
        </tr>
      </thead>
      <tbody>{tr_html}</tbody>
    </table>

    <svg class="layer" width="{W}" height="{H}" viewBox="0 0 {W} {H}">
      <defs>
        <marker id="arrN" viewBox="0 0 8 8" refX="7" refY="4" markerWidth="6" markerHeight="6" orient="auto"><path d="M0,1 L7,4 L0,7 z" fill="#1E3A5F"/></marker>
        <marker id="arrT" viewBox="0 0 8 8" refX="7" refY="4" markerWidth="6" markerHeight="6" orient="auto"><path d="M0,1 L7,4 L0,7 z" fill="#0F766E"/></marker>
        <marker id="arrR" viewBox="0 0 8 8" refX="7" refY="4" markerWidth="6" markerHeight="6" orient="auto"><path d="M0,1 L7,4 L0,7 z" fill="#B91C1C"/></marker>
      </defs>
      {''.join(svg)}
    </svg>

    <div class="qr-step" data-check="qr1" data-group="qr" style="top:82px; height:64px;">
      <div class="qr-t"><span class="qr-num">1</span>Tạo QR + PIN (Chủ nhà)</div>
      <div class="qr-b">Sinh <span class="mono">jti</span> + thời hạn (<span class="mono">expires_at</span>), lưu băm SHA-256 <span class="mono">token_hash</span> trong bảng <span class="mono">invites</span>.</div>
    </div>

    <div class="qr-step" data-check="qr2" data-group="qr" style="top:170px; height:64px; border-color:#1E3A5F; background:#EFF6FF;">
      <div class="qr-t"><span class="qr-num">2</span>Quét <span class="mono" style="margin-left:4px;">/guest?token=...</span></div>
      <div class="qr-b">Khách quét bằng điện thoại; Server kiểm tra chữ ký, chưa thu hồi (<span class="mono">revoked=0</span>) và còn hạn.</div>
    </div>

    <div class="qr-step" data-check="qr3" data-group="qr" style="top:258px; height:64px; border-color:#0F766E; background:#F0FDFA;">
      <div class="qr-t"><span class="qr-num" style="background:#0F766E;">3</span>Phiên tạm chỉ 2 đèn (<span class="mono" style="margin-left:3px;">tier=3</span>)</div>
      <div class="qr-b">Cấp <span class="mono">sessions</span> gắn <span class="mono">invite_jti</span>. Chỉ thấy &amp; điều khiển Đèn PK + Đèn PN; chặn cứng <span class="mono">HTTP 403</span> phần còn lại.</div>
    </div>

    <div class="qr-step" data-check="qr4" data-group="qr" style="top:346px; height:64px; border-color:#B91C1C; background:#FEF2F2;">
      <div class="qr-t"><span class="qr-num" style="background:#B91C1C;">4</span>Hết hạn / Thu hồi tức thì</div>
      <div class="qr-b">Đặt <span class="mono">revoked=1</span> trên <span class="mono">invites</span> và hủy ngay mọi <span class="mono">sessions</span> liên kết (<span class="mono">revoked_at</span>), ghi <span class="mono">audit_logs</span>.</div>
    </div>

    <div class="footnote">
      <b>Chính sách Fail-Closed:</b> Mọi thiết bị không khớp khóa trong <span class="mono">DEVICE_MIN_TIER</span> mặc định yêu cầu <b>Cấp 1</b>. Khi thiết bị ngoại tuyến (SoftAP), kiểm tra vai trò tắt tạm thời nhưng vẫn khóa cứng cửa chính (<span class="mono">OFFLINE_MAIN_DOOR_OPEN_ALLOWED = false</span>). Đã lược bỏ <span class="mono">speaker_amp / PAM8403 (D7)</span> khỏi nguyên mẫu vật lý.
    </div>
    """
    return wrap_html(W, H, body, extra_css), W, H


# ---------------------------------------------------------------------------
# 8. sw_kicad_schematic.png — Simplified IEEE Vector Schematic (Hub DIY v3.1)
# ---------------------------------------------------------------------------
def build_kicad_schematic() -> tuple[str, int, int]:
    W, H = 1040, 650
    extra_css = """
    .sec-tag {
      position: absolute;
      z-index: 5;
      font-size: 8.4px; font-weight: 700; color: #1E3A5F;
      background: #EFF6FF; border: 0.85px solid #93C5FD;
      padding: 1.5px 6px; border-radius: 2px;
    }
    .dnp-box {
      position: absolute;
      left: 690px; top: 530px; width: 326px; height: 58px;
      border: 1.2px dashed #94A3B8; background: #F8FAFC;
      padding: 6px 8px; border-radius: 2px;
    }
    .tblk {
      position: absolute;
      left: 24px; right: 24px; bottom: 12px; height: 42px;
      border: 1.2px solid #1E3A5F; background: #FFFFFF;
      display: grid; grid-template-columns: 1.8fr 1fr 0.9fr 1fr;
    }
    .tblk > div {
      border-right: 1px solid #CBD5E1; padding: 3px 8px;
      display: flex; flex-direction: column; justify-content: center;
    }
    .tblk > div:last-child { border-right: none; }
    .tb-k { font-size: 7.2px; color: #64748B; text-transform: uppercase; letter-spacing: 0.4px; }
    .tb-v { font-size: 8.8px; font-weight: 700; color: #0F172A; font-family: 'Consolas', monospace; }
    """

    # Build pure precision IEEE SVG schematic (zero overlaps!)
    # Left Power & Sensors: x = 24..300
    # Center MCU U1: x = 358..568, y = 135..465
    # Right Actuators & LEDs: x = 640..1016
    s = []

    def txt(x, y, t, size=8.2, fill="#0F172A", weight="400", anchor="start", mono=True):
        ff = "Consolas,monospace" if mono else "'Segoe UI',Arial,sans-serif"
        return f'<text x="{x}" y="{y}" font-family="{ff}" font-size="{size}" font-weight="{weight}" fill="{fill}" text-anchor="{anchor}">{t}</text>'

    def gnd_sym(x, y):
        return (
            f'<line x1="{x}" y1="{y}" x2="{x}" y2="{y+8}" stroke="#334155" stroke-width="1.2"/>'
            f'<line x1="{x-7}" y1="{y+8}" x2="{x+7}" y2="{y+8}" stroke="#334155" stroke-width="1.4"/>'
            f'<line x1="{x-4.5}" y1="{y+11.5}" x2="{x+4.5}" y2="{y+11.5}" stroke="#334155" stroke-width="1.2"/>'
            f'<line x1="{x-2}" y1="{y+15}" x2="{x+2}" y2="{y+15}" stroke="#334155" stroke-width="1"/>'
        )

    def res_h(x, y, w=28, lbl=""):
        # IEC rectangular resistor horizontal centered at y
        out = f'<rect x="{x}" y="{y-4.5}" width="{w}" height="9" fill="#FFFFFF" stroke="#1E3A5F" stroke-width="1.2"/>'
        if lbl:
            out += txt(x + w/2, y - 7, lbl, 7.2, "#1E3A5F", "700", "middle")
        return out

    def res_v(x, y, h=24, lbl="", side="right"):
        out = f'<rect x="{x-4.5}" y="{y}" width="9" height="{h}" fill="#FFFFFF" stroke="#1E3A5F" stroke-width="1.2"/>'
        if lbl:
            if side == "right":
                out += txt(x + 7, y + h/2 + 2.5, lbl, 7.1, "#1E3A5F", "700", "start")
            else:
                out += txt(x - 7, y + h/2 + 2.5, lbl, 7.1, "#1E3A5F", "700", "end")
        return out

    def cap_v(x, y, lbl="", polar=False):
        # vertical capacitor from y to y+20; label placed cleanly to the RIGHT (never on GND stem!)
        out = (
            f'<line x1="{x}" y1="{y}" x2="{x}" y2="{y+8}" stroke="#334155" stroke-width="1.2"/>'
            f'<line x1="{x-7}" y1="{y+8}" x2="{x+7}" y2="{y+8}" stroke="#334155" stroke-width="1.6"/>'
            f'<line x1="{x-7}" y1="{y+12}" x2="{x+7}" y2="{y+12}" stroke="#334155" stroke-width="1.6"/>'
            f'<line x1="{x}" y1="{y+12}" x2="{x}" y2="{y+20}" stroke="#334155" stroke-width="1.2"/>'
        )
        if polar:
            out += txt(x - 10, y + 7, "+", 8, "#B91C1C", "700", "middle")
        if lbl:
            out += txt(x + 9, y + 13, lbl, 6.4, "#475569", "700", "start")
        return out

    def conn_box(x, y, w, pins, title, col="#1E3A5F", bg="#F8FAFC"):
        h = len(pins) * 18 + 6
        out = f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{bg}" stroke="{col}" stroke-width="1.3" rx="1"/>'
        out += txt(x + w/2, y - 4, title, 7.6, col, "700", "middle")
        for idx, pl in enumerate(pins):
            py = y + 12 + idx * 18
            out += f'<circle cx="{x+8}" cy="{py}" r="2.2" fill="#FFFFFF" stroke="{col}" stroke-width="1"/>'
            out += txt(x + 14, py + 2.5, pl, 7.2, "#0F172A", "700", "start")
        return out, h

    def led_h(x, y, lbl="", col="#0F766E"):
        # Diode pointing right
        out = (
            f'<polygon points="{x},{y-5.5} {x},{y+5.5} {x+11},{y}" fill="{col}" fill-opacity="0.22" stroke="{col}" stroke-width="1.2"/>'
            f'<line x1="{x+11}" y1="{y-5.5}" x2="{x+11}" y2="{y+5.5}" stroke="{col}" stroke-width="1.4"/>'
            f'<line x1="{x+4}" y1="{y-8}" x2="{x+8}" y2="{y-12}" stroke="{col}" stroke-width="0.9"/>'
            f'<line x1="{x+8}" y1="{y-6}" x2="{x+12}" y2="{y-10}" stroke="{col}" stroke-width="0.9"/>'
        )
        if lbl:
            out += txt(x + 5.5, y + 14, lbl, 6.9, col, "700", "middle")
        return out

    def diode_v_up(x, y, lbl=""):
        # Flyback diode pointing UP (cathode at top y)
        out = (
            f'<line x1="{x-5.5}" y1="{y}" x2="{x+5.5}" y2="{y}" stroke="#B91C1C" stroke-width="1.5"/>'
            f'<polygon points="{x-5.5},{y+11} {x+5.5},{y+11} {x},{y}" fill="#FEF2F2" stroke="#B91C1C" stroke-width="1.2"/>'
        )
        if lbl:
            out += txt(x + 8, y + 8, lbl, 6.8, "#B91C1C", "700", "start")
        return out

    # ===================== 1. POWER RAIL (TOP-LEFT) =====================
    s.append('<rect x="24" y="64" width="280" height="196" fill="#FFFFFF" stroke="#CBD5E1" stroke-width="1" rx="2"/>')
    s.append(conn_box(38, 102, 74, ["1:+5V", "2:GND"], "J1 PWR_5V_IN", "#B91C1C", "#FEF2F2")[0])
    # +5V rail top
    s.append('<line x1="112" y1="114" x2="290" y2="114" stroke="#B91C1C" stroke-width="1.7"/>')
    s.append(txt(126, 107, "+5V (2A DC)", 7.5, "#B91C1C", "700"))
    # GND rail from J1.2
    s.append('<line x1="112" y1="132" x2="128" y2="132" stroke="#334155" stroke-width="1.3"/>')
    s.append('<line x1="128" y1="132" x2="128" y2="178" stroke="#334155" stroke-width="1.3"/>')
    s.append(gnd_sym(128, 178))
    # Bulk caps C1, C2, C3 (spaced cleanly for right-side labels!)
    for cx, lbl, pol in [(138, "C1 470µ", True), (182, "C2 470µ", True), (226, "C3 100n", False)]:
        s.append(f'<circle cx="{cx}" cy="114" r="2.1" fill="#B91C1C"/>')
        s.append(f'<line x1="{cx}" y1="114" x2="{cx}" y2="138" stroke="#B91C1C" stroke-width="1.1"/>')
        s.append(cap_v(cx, 138, lbl, pol))
        s.append(gnd_sym(cx, 158))
    # Green Power LED D3 + R8 1k (label on RIGHT — zero collision with C3!)
    s.append('<circle cx="274" cy="114" r="2.1" fill="#B91C1C"/>')
    s.append('<line x1="274" y1="114" x2="274" y2="134" stroke="#B91C1C" stroke-width="1.1"/>')
    s.append(res_v(274, 134, 24, "R8 1k", "right"))
    s.append('<line x1="274" y1="158" x2="274" y2="174" stroke="#334155" stroke-width="1.1"/>')
    # vertical green LED D3
    s.append('<polygon points="269,174 279,174 274,185" fill="#DCFCE7" stroke="#15803D" stroke-width="1.2"/>')
    s.append('<line x1="269" y1="185" x2="279" y2="185" stroke="#15803D" stroke-width="1.4"/>')
    s.append(txt(274, 200, "D3 PWR", 6.9, "#15803D", "700", "middle"))
    s.append(gnd_sym(274, 204))
    s.append(txt(40, 232, "Chú ý: Rút Micro-USB trước khi cấp 5V tại J1", 7.3, "#B91C1C", "700", "start", False))
    s.append(txt(40, 246, "Tùy chọn ngoài: Diode Schottky 1N5822 (3A) trên dây đỏ", 7.2, "#475569", "400", "start", False))

    # ===================== 2. SENSORS (BOTTOM-LEFT) =====================
    s.append('<rect x="24" y="280" width="280" height="202" fill="#FFFFFF" stroke="#CBD5E1" stroke-width="1" rx="2"/>')
    # J13 DHT11 (3.3V)
    s.append(conn_box(38, 316, 86, ["1:+3V3", "2:D2_DHT", "3:GND"], "J13 DHT11", "#0F766E", "#F0FDFA")[0])
    s.append('<line x1="124" y1="328" x2="186" y2="328" stroke="#0F766E" stroke-width="1.2"/>')
    s.append(txt(192, 331, "+3V3", 7.2, "#0F766E", "700"))
    s.append('<line x1="124" y1="346" x2="298" y2="346" stroke="#0F766E" stroke-width="1.4"/>')
    # R3 10k pull-up between 3V3 and D2_DHT
    s.append('<circle cx="164" cy="328" r="2" fill="#0F766E"/>')
    s.append('<circle cx="164" cy="346" r="2" fill="#0F766E"/>')
    s.append(res_v(164, 328, 18, "R3 10k", "right"))
    s.append('<line x1="124" y1="364" x2="138" y2="364" stroke="#334155" stroke-width="1.2"/>')
    s.append(gnd_sym(138, 364))
    s.append(txt(248, 340, "D2/GPIO4", 7.2, "#0F766E", "700", "middle"))

    # J14 LM393 / YL-69 (3.3V)
    s.append(conn_box(38, 404, 86, ["1:+3V3", "2:GND", "3:AO"], "J14 SOIL_A0", "#0F766E", "#F0FDFA")[0])
    s.append('<line x1="124" y1="416" x2="186" y2="416" stroke="#0F766E" stroke-width="1.2"/>')
    s.append(txt(192, 419, "+3V3 (bắt buộc)", 7.0, "#0F766E", "700"))
    s.append('<line x1="124" y1="434" x2="138" y2="434" stroke="#334155" stroke-width="1.2"/>')
    s.append(gnd_sym(138, 434))
    s.append('<line x1="124" y1="452" x2="298" y2="452" stroke="#0F766E" stroke-width="1.4"/>')
    # C7 100nF filter on AO
    s.append('<circle cx="196" cy="452" r="2" fill="#0F766E"/>')
    s.append(cap_v(196, 452, "C7 100n", False))
    s.append(gnd_sym(196, 472))
    s.append(txt(254, 446, "A0/ADC0", 7.2, "#0F766E", "700", "middle"))

    # ===================== 3. CENTER MCU U1 =====================
    mx, my, mw, mh = 362, 108, 204, 386
    s.append(f'<rect x="{mx}" y="{my}" width="{mw}" height="{mh}" fill="#EFF6FF" stroke="#1E3A5F" stroke-width="1.8" rx="3"/>')
    s.append(txt(mx + mw/2, my + 24, "U1 · NodeMCU v2", 10.5, "#1E3A5F", "700", "middle", False))
    s.append(txt(mx + mw/2, my + 38, "ESP8266EX (2×15, 22,86 mm)", 7.6, "#475569", "400", "middle", False))
    s.append(f'<line x1="{mx+12}" y1="{my+48}" x2="{mx+mw-12}" y2="{my+48}" stroke="#93C5FD" stroke-width="1"/>')

    # Left MCU pins (align cleanly with left rails)
    l_pins = [
        (114, "VIN (5V)", "#B91C1C"),
        (158, "GND", "#334155"),
        (206, "3V3 OUT", "#0F766E"),
        (346, "D2 / GPIO4", "#0F766E"),
        (452, "A0 / ADC0", "#0F766E"),
    ]
    for py, pl, pc in l_pins:
        s.append(f'<circle cx="{mx}" cy="{py}" r="2.8" fill="#FFFFFF" stroke="{pc}" stroke-width="1.3"/>')
        s.append(txt(mx + 8, py + 2.8, pl, 7.6, pc, "700", "start"))
    # Connect left net stubs from panels into MCU
    s.append(f'<line x1="290" y1="114" x2="{mx}" y2="114" stroke="#B91C1C" stroke-width="1.5"/>')
    s.append(f'<line x1="336" y1="158" x2="{mx}" y2="158" stroke="#334155" stroke-width="1.3"/>')
    s.append(gnd_sym(336, 158))
    s.append(f'<line x1="322" y1="206" x2="{mx}" y2="206" stroke="#0F766E" stroke-width="1.3"/>')
    s.append(txt(318, 209, "+3V3", 7.2, "#0F766E", "700", "end"))
    s.append(f'<line x1="298" y1="346" x2="{mx}" y2="346" stroke="#0F766E" stroke-width="1.4"/>')
    s.append(f'<line x1="298" y1="452" x2="{mx}" y2="452" stroke="#0F766E" stroke-width="1.4"/>')

    # Right MCU pins (align cleanly with right circuits)
    r_pins = [
        (132, "D1 / GPIO5", "#1E3A5F"),
        (196, "D0 / GPIO16", "#1E3A5F"),
        (256, "D4 / GPIO2", "#1E3A5F"),
        (338, "D8 / GPIO15", "#B91C1C"),
        (430, "D6 / GPIO12", "#0F766E"),
        (482, "SD3 / GPIO10", "#B45309"),
    ]
    for py, pl, pc in r_pins:
        s.append(f'<circle cx="{mx+mw}" cy="{py}" r="2.8" fill="#FFFFFF" stroke="{pc}" stroke-width="1.3"/>')
        s.append(txt(mx + mw - 8, py + 2.8, pl, 7.6, pc, "700", "end"))

    # Boot-safe summary inside U1 (clean vertical clearance between D4=256 and D8=338)
    s.append(f'<rect x="{mx+14}" y="268" width="{mw-28}" height="56" fill="#FFFFFF" stroke="#CBD5E1" stroke-width="0.9" rx="2"/>')
    s.append(txt(mx + mw/2, 280, "Trạng thái khởi động an toàn", 7.1, "#1E3A5F", "700", "middle", False))
    s.append(txt(mx + mw/2, 291, "flash_mode = dio (giữ SD3)", 6.6, "#475569", "400", "middle"))
    s.append(txt(mx + mw/2, 301, "D4(GPIO2) HIGH -> Đèn PN OFF", 6.5, "#475569", "400", "middle"))
    s.append(txt(mx + mw/2, 311, "D8(GPIO15) LOW -> Còi OFF", 6.5, "#475569", "400", "middle"))
    s.append(txt(mx + mw/2, 321, "D6(GPIO12) -> Relay 1 OFF", 6.5, "#475569", "400", "middle"))

    # D3/D5/D7 DNP note inside U1 bottom
    s.append(txt(mx + mw/2, 376, "Chân dự phòng (DNP):", 7.0, "#64748B", "700", "middle", False))
    s.append(txt(mx + mw/2, 390, "D3(GPIO0) · D5(GPIO14) · D7(GPIO13)", 6.8, "#94A3B8", "400", "middle"))
    s.append(txt(mx + mw/2, 404, "→ không đấu tải ngoài", 6.9, "#94A3B8", "400", "middle", False))

    # ===================== 4. RIGHT ACTUATORS & LEDs =====================
    # J3 Servo SG90 (y=132)
    s.append('<rect x="626" y="64" width="390" height="82" fill="#FFFFFF" stroke="#CBD5E1" stroke-width="1" rx="2"/>')
    s.append(f'<line x1="{mx+mw}" y1="132" x2="720" y2="132" stroke="#1E3A5F" stroke-width="1.4"/>')
    s.append(txt(640, 125, "D1_SERVO", 7.0, "#1E3A5F", "700"))
    s.append(conn_box(720, 82, 92, ["1:S (D1)", "2:+5V", "3:GND"], "J3 SG90", "#1E3A5F", "#EFF6FF")[0])
    s.append('<line x1="720" y1="94" x2="704" y2="94" stroke="#1E3A5F" stroke-width="1.1"/>')
    s.append('<line x1="704" y1="94" x2="704" y2="132" stroke="#1E3A5F" stroke-width="1.1"/>')
    s.append('<circle cx="704" cy="132" r="2" fill="#1E3A5F"/>')
    s.append(txt(828, 102, "Servo SG90 (Cửa chính)", 8.0, "#0F172A", "700", "start", False))
    s.append(txt(828, 116, "500–2400 µs · 0° Đóng / 90° Mở", 7.4, "#475569", "400", "start", False))
    s.append(txt(828, 130, "Nguồn 5V lấy trực tiếp sau tụ C1/C2", 7.2, "#64748B", "400", "start", False))

    # J4 LED Living Room (D0 Active-HIGH, y=196)
    s.append('<rect x="626" y="156" width="390" height="58" fill="#FFFFFF" stroke="#CBD5E1" stroke-width="1" rx="2"/>')
    s.append(f'<line x1="{mx+mw}" y1="196" x2="656" y2="196" stroke="#1E3A5F" stroke-width="1.4"/>')
    s.append(res_h(656, 196, 30, "R1 220Ω"))
    s.append('<line x1="686" y1="196" x2="720" y2="196" stroke="#1E3A5F" stroke-width="1.3"/>')
    s.append(conn_box(720, 168, 92, ["1:+ (D0)", "2:GND"], "J4 LED_PK", "#1E3A5F", "#EFF6FF")[0])
    s.append(txt(828, 184, "Đèn phòng khách (Active-HIGH)", 8.0, "#0F172A", "700", "start", False))
    s.append(txt(828, 198, "D0=HIGH → sáng · chân dài nối J4.1", 7.3, "#475569", "400", "start", False))

    # J5 LED Bedroom (D4 Active-LOW, y=256)
    s.append('<rect x="626" y="222" width="390" height="62" fill="#FFFFFF" stroke="#CBD5E1" stroke-width="1" rx="2"/>')
    s.append(f'<line x1="{mx+mw}" y1="256" x2="720" y2="256" stroke="#1E3A5F" stroke-width="1.4"/>')
    s.append('<circle cx="670" cy="256" r="2" fill="#1E3A5F"/>')
    s.append(res_v(670, 232, 24, "R7 10k", "left"))
    s.append(txt(670, 229, "+3V3", 6.7, "#0F766E", "700", "middle"))
    s.append(conn_box(720, 234, 92, ["1:3V3 (R2)", "2:- (D4)"], "J5 LED_PN", "#1E3A5F", "#EFF6FF")[0])
    s.append(txt(828, 250, "Đèn phòng ngủ (Active-LOW)", 8.0, "#0F172A", "700", "start", False))
    s.append(txt(828, 264, "R2 220Ω nối +3V3 · R7 10k kéo lên an toàn boot", 7.2, "#475569", "400", "start", False))

    # J6 Buzzer + Q1 S9013 NPN + D2 1N4007 (D8, y=338)
    s.append('<rect x="626" y="292" width="390" height="92" fill="#FFFFFF" stroke="#CBD5E1" stroke-width="1" rx="2"/>')
    s.append(f'<line x1="{mx+mw}" y1="338" x2="646" y2="338" stroke="#B91C1C" stroke-width="1.4"/>')
    s.append(res_h(646, 338, 28, "R10 1k"))
    s.append('<line x1="674" y1="338" x2="704" y2="338" stroke="#B91C1C" stroke-width="1.2"/>')
    # R9 10k pull-down at base
    s.append('<circle cx="684" cy="338" r="2" fill="#B91C1C"/>')
    s.append(res_v(684, 340, 22, "R9 10k", "left"))
    s.append(gnd_sym(684, 362))
    # NPN Transistor Q1 S9013 symbol
    qx, qy = 708, 338
    s.append(f'<circle cx="{qx+8}" cy="{qy}" r="12" fill="#FEF2F2" stroke="#B91C1C" stroke-width="1.2"/>')
    s.append(f'<line x1="{qx+2}" y1="{qy-7}" x2="{qx+2}" y2="{qy+7}" stroke="#B91C1C" stroke-width="1.8"/>')
    s.append(f'<line x1="{qx+2}" y1="{qy-3}" x2="{qx+12}" y2="{qy-11}" stroke="#B91C1C" stroke-width="1.3"/>')
    s.append(f'<line x1="{qx+2}" y1="{qy+3}" x2="{qx+12}" y2="{qy+11}" stroke="#B91C1C" stroke-width="1.3"/>')
    s.append(txt(qx + 8, qy - 16, "Q1 S9013*", 6.9, "#B91C1C", "700", "middle"))
    # Emitter -> GND
    s.append(f'<line x1="{qx+12}" y1="{qy+11}" x2="{qx+12}" y2="362" stroke="#334155" stroke-width="1.2"/>')
    s.append(gnd_sym(qx+12, 362))
    # Collector -> J6.2 (BUZZ_K) + flyback D2 (shifted right for clear D2 1N4007 label!)
    s.append(f'<line x1="{qx+12}" y1="{qy-11}" x2="{qx+12}" y2="326" stroke="#B91C1C" stroke-width="1.2"/>')
    s.append('<line x1="720" y1="326" x2="796" y2="326" stroke="#B91C1C" stroke-width="1.2"/>')
    s.append('<circle cx="748" cy="326" r="2" fill="#B91C1C"/>')
    s.append('<line x1="748" y1="308" x2="748" y2="326" stroke="#B91C1C" stroke-width="1.1"/>')
    s.append(diode_v_up(748, 310, "D2 1N4007"))
    s.append('<line x1="748" y1="308" x2="796" y2="308" stroke="#B91C1C" stroke-width="1.1"/>')
    s.append(conn_box(796, 298, 86, ["1:+5V", "2:BUZZ_K"], "J6 BUZZ_D8", "#B91C1C", "#FEF2F2")[0])
    s.append(txt(894, 322, "Còi chủ động 5V", 8.0, "#0F172A", "700", "start", False))
    s.append(txt(894, 336, "Lái low-side NPN", 7.3, "#475569", "400", "start", False))
    s.append(txt(894, 350, "*Bo gốc ghi S8050", 7.0, "#B91C1C", "700", "start", False))
    s.append(txt(894, 362, "thực tế lắp S9013", 7.0, "#B91C1C", "700", "start", False))

    # J7 / J8 / J2 Relay 1 + Pump 5V + D1 1N4007 (D6, y=430)
    s.append('<rect x="626" y="392" width="390" height="72" fill="#FFFFFF" stroke="#CBD5E1" stroke-width="1" rx="2"/>')
    s.append(f'<line x1="{mx+mw}" y1="430" x2="656" y2="430" stroke="#0F766E" stroke-width="1.4"/>')
    s.append(conn_box(656, 398, 72, ["1:+5V", "2:GND", "3:IN(D6)"], "J7 RLY1", "#0F766E", "#F0FDFA")[0])
    s.append(conn_box(742, 408, 66, ["1:+5V", "2:NO→P"], "J8 SW", "#0F766E", "#F0FDFA")[0])
    s.append('<line x1="808" y1="438" x2="862" y2="438" stroke="#0F766E" stroke-width="1.3"/>')
    # D1 1N4007 flyback across pump
    s.append('<circle cx="826" cy="438" r="2" fill="#B91C1C"/>')
    s.append(diode_v_up(826, 440, "D1"))
    s.append(gnd_sym(826, 450))
    s.append(conn_box(862, 412, 74, ["1:PUMP+", "2:GND"], "J2 PUMP", "#0F766E", "#F0FDFA")[0])
    s.append(txt(944, 428, "Bơm 5V", 8.0, "#0F172A", "700", "start", False))
    s.append(txt(944, 442, "tối đa 120 s", 7.1, "#475569", "400", "start", False))
    s.append(txt(944, 454, "D1: 1N4007", 6.9, "#B91C1C", "700", "start"))

    # D4 STS Red LED (SD3/GPIO10, y=482)
    s.append('<rect x="626" y="472" width="390" height="46" fill="#FFFFFF" stroke="#CBD5E1" stroke-width="1" rx="2"/>')
    s.append(f'<line x1="{mx+mw}" y1="482" x2="656" y2="482" stroke="#B45309" stroke-width="1.4"/>')
    s.append(res_h(656, 482, 30, "R11 220Ω"))
    s.append('<line x1="686" y1="482" x2="718" y2="482" stroke="#B45309" stroke-width="1.3"/>')
    s.append(led_h(718, 482, "D4 STS", "#B91C1C"))
    s.append('<line x1="729" y1="482" x2="758" y2="482" stroke="#334155" stroke-width="1.2"/>')
    s.append(gnd_sym(758, 482))
    s.append(txt(782, 492, "LED đỏ 5 mm báo mất mạng (Active-HIGH · SD3/GPIO10)", 7.8, "#0F172A", "700", "start", False))
    s.append(txt(782, 505, "Phải biên dịch flash_mode = dio (không xung đột flash)", 7.2, "#475569", "400", "start", False))

    # Small schematic legend strip bottom-left (no overlap with title block)
    s.append('<rect x="24" y="530" width="654" height="58" fill="#F8FAFC" stroke="#CBD5E1" stroke-width="0.9" rx="2"/>')
    s.append(txt(36, 548, "QUY ƯỚC SƠ ĐỒ NGUYÊN LÝ RÚT GỌN (VẼ LẠI VECTOR CHUẨN IEEE):", 7.6, "#1E3A5F", "700", "start", False))
    s.append(txt(36, 563, "• Đỏ: nhánh nguồn +5V / lái còi NPN (D8)   • Xanh ngọc: cảm biến 3,3V & Relay 1 bơm (D6)   • Xanh navy: Servo (D1) & 2 đèn (D0, D4)   • Vàng: LED D4 STS (SD3)", 7.3, "#334155", "400", "start", False))
    s.append(txt(36, 577, "• Đã tách rõ từng khối và loại bỏ chồng lấp nhãn từ bản chụp KiCad gốc (Rev 3.0 → Rev 3.1). Các mối nối nguồn nội bộ 5V/GND/3V3 được giản lược thành ký hiệu nhãn mạng.", 7.2, "#64748B", "400", "start", False))

    body = f"""
    <div class="title-bar">
      <div class="title-main">SƠ ĐỒ NGUYÊN LÝ RÚT GỌN — BO MẠCH HUB DIY v3.1 (CHUẨN IEEE)</div>
      <div class="title-sub">Khối nguồn J1 · ESP8266 v2 · 5 chấp hành · 2 cảm biến · 2 LED · Đánh dấu DNP rõ ràng</div>
    </div>

    <div class="sec-tag" style="left:32px; top:52px;">1. NGUỒN 5V 2A &amp; LỌC NGUỒN</div>
    <div class="sec-tag" style="left:32px; top:269px; color:#0F766E; background:#F0FDFA; border-color:#5EEAD4;">2. CẢM BIẾN 3,3 V (DHT11 &amp; LM393)</div>
    <div class="sec-tag" style="left:372px; top:94px;">3. VI ĐIỀU KHIỂN TRUNG TÂM</div>
    <div class="sec-tag" style="left:634px; top:52px;">4. CƠ CẤU CHẤP HÀNH &amp; CHỈ THỊ (5 + 1)</div>

    <svg class="layer" width="{W}" height="{H}" viewBox="0 0 {W} {H}" data-skip-text-check="1">
      {''.join(s)}
    </svg>

    <div class="dnp-box" data-check="dnp_box" data-group="s">
      <div style="font-size:7.8px; font-weight:700; color:#475569; text-transform:uppercase; letter-spacing:0.4px;">DNP — Cổng dự phòng không lắp trên nguyên mẫu</div>
      <div class="mono" style="font-size:7.6px; color:#64748B; margin-top:4px; line-height:1.4;">
        J9/J10: Relay 2 (D7/GPIO13) &nbsp;·&nbsp; J11/J12: PAM8403 + Loa 8 Ω (D3)<br/>
        J15: Cảm biến âm thanh KY-037 (D5/GPIO14)
      </div>
    </div>

    <div class="tblk" data-check="tblk" data-group="s">
      <div><span class="tb-k">Tên bản vẽ</span><span class="tb-v">SmartHome Hub DIY v3.1 — Simplified Schematic</span></div>
      <div><span class="tb-k">Bo mạch / Phiên bản</span><span class="tb-v">100×80 mm · 1L B.Cu · Rev 3.1</span></div>
      <div><span class="tb-k">Ngày kiểm chứng</span><span class="tb-v">01/01/2027</span></div>
      <div><span class="tb-k">Đơn vị</span><span class="tb-v">SEEE — ĐHBK Hà Nội</span></div>
    </div>
    """
    return wrap_html(W, H, body, extra_css), W, H


# ---------------------------------------------------------------------------
# 9. components_grid_actual.png — 4x3 IEEE Catalog of 12 ACTUAL Built Groups
# ---------------------------------------------------------------------------
def crop_b64(img: Image.Image, box: tuple[int, int, int, int], mask_seal: bool = False, fix_s8050_label: bool = False) -> str:
    crop = img.crop(box).convert("RGB")
    if mask_seal:
        # Cleanly replace buzzer top sticker with uniform dark matte housing + sound hole
        dr = ImageDraw.Draw(crop)
        w, h = crop.size
        px = crop.load()
        xs, ys = [], []
        for y in range(h):
            for x in range(w):
                r, g, b = px[x, y]
                if r < 70 and g < 70 and b < 75:
                    xs.append(x)
                    ys.append(y)
        if xs and ys:
            bx0, bx1, by0, by1 = min(xs), max(xs), min(ys), max(ys)
            bcx, bcy = (bx0 + bx1) / 2, (by0 + by1) / 2
            br = max(bx1 - bx0, by1 - by0) * 0.49
            # Remove any protruding blue sticker ink pixels anywhere outside buzzer rim
            for y in range(h):
                for x in range(w):
                    r, g, b = px[x, y]
                    if b > r + 20 and b > g + 8:
                        px[x, y] = (255, 255, 255)
            # Clean matte dark buzzer body + center sound aperture
            dr.ellipse((bcx - br, bcy - br, bcx + br, bcy + br), fill=(30, 34, 40), outline=(48, 52, 60), width=2)
            hr = br * 0.22
            dr.ellipse((bcx - hr, bcy - hr, bcx + hr, bcy + hr), fill=(12, 14, 18), outline=(65, 70, 78), width=1)
    if fix_s8050_label:
        # Replace baked-in "Q1 S8050 TO-92" caption under transistor WITHOUT touching "D1–D2 1N4007"
        dr = ImageDraw.Draw(crop)
        w, h = crop.size
        dr.rectangle((0, h - 24, int(w * 0.232), h), fill=(255, 255, 255))
        try:
            fnt = ImageFont.truetype(r"C:\Windows\Fonts\segoeuib.ttf", 11)
        except OSError:
            fnt = ImageFont.load_default()
        dr.text((10, h - 19), "Q1 S9013 TO-92", fill=(185, 28, 28), font=fnt)
    buf = io.BytesIO()
    crop.save(buf, format="PNG")
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode("ascii")


def build_components_grid_actual() -> tuple[str, int, int]:
    W, H = 960, 640
    grid_img = Image.open(SRC_COMPONENTS_GRID).convert("RGB")
    pcb_img = Image.open(SRC_PCB_COMPOSITE).convert("RGB")

    # Clean panel 4 crop from BO_ANH_DEN_CAM_3D_HUB_DIY_v3.1.png (skip green header bar!)
    pw, ph = pcb_img.size
    pcb_3d_b64 = crop_b64(pcb_img, (int(pw * 0.52), int(ph * 0.556), int(pw * 0.985), int(ph * 0.962)))

    # Crops from components_shopee_grid.png (2200x1480)
    items = [
        ("01", "NodeMCU ESP8266 v2 Amica", "Vi điều khiển chính · 2×15 chân · Wi-Fi 2.4 GHz<br/>Nạp <span class='mono'>flash_mode=dio</span>", crop_b64(grid_img, (115, 190, 440, 345)), "Thực tế"),
        ("02", "PCB Hub DIY v3.1 (100×80 mm)", "1 lớp đồng B.Cu · 10 cổng hoạt động<br/>5 cổng dự phòng (J9–J12, J15) để trống", pcb_3d_b64, "3D KiCad"),
        ("03", "Nguồn DC 5V 2A + Giắc DC-022", "Cấp nguồn chính vào domino <span class='mono'>J1</span><br/>(Tùy chọn diode Schottky 1N5822 ngoài)", crop_b64(grid_img, (580, 190, 1060, 345)), "Thực tế"),
        ("04", "Động cơ Servo SG90 (9g)", "Cửa chính (<span class='mono'>D1 / J3</span>) · PWM 50 Hz<br/><span class='mono'>500–2400 µs</span> (0° Đóng / 90° Mở)", crop_b64(grid_img, (1660, 515, 2120, 670)), "Thực tế"),
        ("05", "Cảm biến DHT11 (3,3 V)", "Nhiệt độ &amp; độ ẩm không khí (<span class='mono'>D2 / J13</span>)<br/>Điện trở kéo lên <span class='mono'>R3 10 kΩ</span> trên bo", crop_b64(grid_img, (1140, 190, 1590, 345)), "Thực tế"),
        ("06", "Cảm biến đất LM393 / YL-69", "Đo độ ẩm đất (<span class='mono'>A0 / J14</span>) · nguồn <b>3,3 V</b><br/>Ngõ AO lọc <span class='mono'>C7 100 nF</span> (40% / 70%)", crop_b64(grid_img, (1645, 190, 2145, 345)), "Thực tế"),
        ("07", "Relay 1 kênh xanh 5V", "Đóng cắt bơm (<span class='mono'>D6 / J7–J8</span>) · Active-HIGH<br/>Tiếp điểm COM–NO (bỏ chân NC)", crop_b64(grid_img, (100, 845, 480, 1000)), "Thực tế"),
        ("08", "Bơm chìm mini 3–6 V + Ống", "Cấp nước tưới vườn (<span class='mono'>J2</span>) · ống 6/8 mm<br/>Bảo vệ chạy liên tục tối đa <b>120 s</b>", crop_b64(grid_img, (1125, 515, 1590, 670)), "Thực tế"),
        ("09", "Còi báo động chủ động 5V", "TMB12A05 (<span class='mono'>D8 / J6</span>) · tự ngắt <b>30 s</b><br/><i>(Đã bóc tem bảo vệ trước khi sử dụng)</i>", crop_b64(grid_img, (1180, 845, 1520, 1000), mask_seal=True), "Thực tế"),
        ("10", "2 LED phòng + LED D4 STS", "PK (<span class='mono'>D0</span>, HIGH) · PN (<span class='mono'>D4</span>, LOW)<br/>LED đỏ <b>D4 STS</b> (<span class='mono'>SD3</span>) + <b>D3</b> xanh nguồn", crop_b64(grid_img, (1645, 845, 2145, 1000)), "Thực tế"),
        ("11", "Transistor Q1 S9013 + 1N4007", "<b>Q1 S9013 NPN</b> lái còi (thay S8050)<br/>Diode D1/D2 1N4007 · tụ 470 µF &amp; 100 nF", crop_b64(grid_img, (55, 1165, 535, 1320), fix_s8050_label=True), "Thực tế"),
        ("12", "Dây nối Dupont &amp; Header 2,54 mm", "Cáp cái–cái / đực–cái (≤ 30 cm)<br/>7 cầu nhảy 22 AWG trên bo (JP1–JP7)", crop_b64(grid_img, (630, 1165, 1015, 1320)), "Thực tế"),
    ]

    extra_css = """
    .grid {
      position: absolute; left: 24px; right: 24px; top: 56px; height: 536px;
      display: grid;
      grid-template-columns: repeat(4, 1fr);
      grid-template-rows: repeat(3, 1fr);
      gap: 10px;
    }
    .card {
      border: 1px solid #CBD5E1;
      background: #FFFFFF;
      border-radius: 2px;
      overflow: hidden;
      display: flex;
      flex-direction: column;
    }
    .card-top {
      display: flex; justify-content: space-between; align-items: center;
      padding: 3px 6px;
      border-bottom: 0.75px solid #E2E8F0;
      background: #F8FAFC;
    }
    .cid {
      font-family: 'Consolas', monospace;
      font-size: 8.5px; font-weight: 700; color: #1E3A5F;
    }
    .ctag {
      font-size: 7.4px; font-weight: 700; color: #0F766E;
      background: #F0FDFA; border: 0.75px solid #99F6E4;
      padding: 0.5px 4px; border-radius: 2px;
    }
    .cimg {
      flex: 1;
      display: flex; align-items: center; justify-content: center;
      padding: 5px;
      background: #FFFFFF;
      overflow: hidden;
    }
    .cimg img {
      max-width: 100%; max-height: 92px;
      object-fit: contain; display: block;
    }
    .cmeta {
      padding: 4px 7px 6px;
      border-top: 0.75px solid #F1F5F9;
      background: #FFFFFF;
    }
    .ctitle { font-size: 9px; font-weight: 700; color: #0F172A; line-height: 1.2; }
    .cdesc  { font-size: 7.8px; color: #475569; line-height: 1.3; margin-top: 2px; }
    """

    cards_html = ""
    for cid, title, desc, b64, tag in items:
        tag_style = "color:#1E3A5F; background:#EFF6FF; border-color:#BFDBFE;" if tag != "Thực tế" else ""
        cards_html += f"""
        <div class="card" data-check="comp_{cid}" data-group="grid">
          <div class="card-top">
            <span class="cid">NHÓM {cid}</span>
            <span class="ctag" style="{tag_style}">{tag}</span>
          </div>
          <div class="cimg"><img src="{b64}" alt="{title}"/></div>
          <div class="cmeta">
            <div class="ctitle">{title}</div>
            <div class="cdesc">{desc}</div>
          </div>
        </div>
        """

    body = f"""
    <div class="title-bar">
      <div class="title-main">12 NHÓM LINH KIỆN THỰC TẾ — NGUYÊN MẪU HUB DIY v3.1</div>
      <div class="title-sub">Đã lắp &amp; cấp nguồn 5V 2A · Không liệt kê mô-đun dự phòng chưa lắp</div>
    </div>
    <div class="grid">{cards_html}</div>
    <div class="footnote">
      <b>Phạm vi lắp đặt thực tế:</b> Chỉ gồm <b>12 nhóm linh kiện</b> đang hoạt động trên nguyên mẫu vật lý (5 chấp hành, 2 cảm biến, 2 LED chỉ thị, MCU, PCB, nguồn &amp; dây).
      <b>Không lắp:</b> cảm biến âm thanh <span class="mono">KY-037 (J15)</span>, mạch khuếch đại <span class="mono">PAM8403 + loa 8 Ω (J11/J12)</span>, và <span class="mono">Relay 2 (J9/J10)</span>.
    </div>
    """
    return wrap_html(W, H, body, extra_css), W, H


# ---------------------------------------------------------------------------
# Copy & Patch Verified Reference Assets
# ---------------------------------------------------------------------------
def copy_and_patch_assets() -> None:
    DEMO_DIR.mkdir(parents=True, exist_ok=True)

    # 1. wiring_diagram_2d.png ← SO_DO_NOI_MODULE + crisp S9013 note in Card 8
    im = Image.open(SRC_WIRING).convert("RGBA")
    overlay = Image.new("RGBA", im.size, (0, 0, 0, 0))
    dr = ImageDraw.Draw(overlay)
    try:
        font_b = ImageFont.truetype(r"C:\Windows\Fonts\segoeuib.ttf", 19)
    except OSError:
        font_b = ImageFont.load_default()
    # Inside Card 8 (right column, clean empty white area below "Lái qua Q1 S8050 + D2 1N4007 trên bo.")
    bx0, by0, bx1, by1 = 1990, 862, 2498, 900
    dr.rounded_rectangle((bx0, by0, bx1, by1), radius=5, fill=(254, 242, 242, 255), outline=(185, 28, 28, 255), width=2)
    dr.text((bx0 + 14, by0 + 7), "→ Nguyên mẫu thật lắp Q1 S9013 NPN tương đương", fill=(153, 27, 27, 255), font=font_b)
    out_wiring = Image.alpha_composite(im, overlay).convert("RGB")
    dst_wiring = DEMO_DIR / "wiring_diagram_2d.png"
    out_wiring.save(dst_wiring, format="PNG", optimize=True)
    print(f"[PATCH] {dst_wiring.relative_to(ROOT)} -> {out_wiring.size[0]}x{out_wiring.size[1]} px, {dst_wiring.stat().st_size:,} B")

    # 2. Direct verified copies
    copies = [
        (SRC_PCB_COMPOSITE, DEMO_DIR / "pcb_hub_v31_composite.png"),
        (SRC_POWER_GUIDE, DEMO_DIR / "power_5v_j1_diode_guide.png"),
        (DOCX_MEDIA_DIR / "image29.jpg", DEMO_DIR / "apk_01_home_sensors.jpg"),
        (DOCX_MEDIA_DIR / "image30.jpg", DEMO_DIR / "apk_02_voice_multiturn.jpg"),
        (DOCX_MEDIA_DIR / "image31.jpg", DEMO_DIR / "apk_03_guest_rbac.jpg"),
    ]
    for src, dst in copies:
        shutil.copy2(src, dst)
        with Image.open(dst) as cim:
            sz = cim.size
        print(f"[COPY] {dst.relative_to(ROOT)} -> {sz[0]}x{sz[1]} px, {dst.stat().st_size:,} B")


def main() -> None:
    chrome = find_chrome()
    print(f"Using browser: {chrome}")
    jobs = [
        (DIAGRAMS_DIR / "diag_system_block.png", build_system_block),
        (DIAGRAMS_DIR / "diag_voice_e2e.png", build_voice_e2e),
        (DIAGRAMS_DIR / "diag_hw_block.png", build_hw_block),
        (DIAGRAMS_DIR / "diag_fw_flow.png", build_fw_flow),
        (SOFTWARE_DIR / "sw_arch_offline_fsm.png", build_offline_fsm),
        (SOFTWARE_DIR / "sw_arch_db_erd.png", build_db_erd),
        (SOFTWARE_DIR / "sw_arch_rbac_qr.png", build_rbac_qr),
        (SOFTWARE_DIR / "sw_kicad_schematic.png", build_kicad_schematic),
        (DEMO_DIR / "components_grid_actual.png", build_components_grid_actual),
    ]

    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=chrome)
        context = browser.new_context(device_scale_factor=DEVICE_SCALE_FACTOR)
        page = context.new_page()
        for out_path, builder in jobs:
            html, w, h = builder()
            render_diagram(page, out_path, html, w, h)
        browser.close()

    copy_and_patch_assets()
    print("ALL DIAGRAMS & ASSETS GENERATED SUCCESSFULLY.")


if __name__ == "__main__":
    main()
