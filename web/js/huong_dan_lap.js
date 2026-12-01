(function initManualV7Viewer() {
  "use strict";

  const DEFAULT_TOTAL_PAGES = 56;
  const STORAGE_PAGE_KEY = "smarthome_manual_v7_page";
  const ZOOM_LEVELS = [1, 1.5, 2, 3];

  const DEFAULT_CHAPTERS = [
    { id: "cover", code: "Bìa", short: "Bìa", title: "Bìa sách · Hướng dẫn lắp Demo 2 (v7)", start_page: 1, end_page: 1, steps: "", highlight: false },
    { id: "parts_index", code: "Bảng tra mã", short: "Bảng tra mã", title: "Bảng tra mã chi tiết khắc chìm SSOT 01–34 (24A/24B)", start_page: 2, end_page: 4, steps: "34 mã / 53 chi tiết", highlight: false },
    { id: "inventory", code: "Kiểm kê", short: "7 bàn & 16 MĐ", title: "Kiểm kê 7 bàn in 220×220 mm (~499 g PLA) & 16 mô-đun điện tử", start_page: 5, end_page: 5, steps: "PLATE01–07", highlight: false },
    { id: "ch1", code: "Chương 1", short: "Ch.1 Đế phẳng", title: "Chương 1: Lắp đế phẳng không chân đế (P01A + P01B)", start_page: 6, end_page: 9, steps: "Bước 01–03", highlight: false },
    { id: "ch2", code: "Chương 2", short: "Ch.2 Tường nhà", title: "Chương 2: Dựng hệ tường nhà & khóa kẹp góc", start_page: 10, end_page: 17, steps: "Bước 04–10", highlight: false },
    { id: "ch3", code: "Chương 3", short: "Ch.3 Đèn & CB", title: "Chương 3: Đèn LED 5 mm, còi 5V & cảm biến tường", start_page: 18, end_page: 22, steps: "Bước 11–14", highlight: false },
    { id: "ch4", code: "Chương 4", short: "Ch.4 Khoang KT", title: "Chương 4: Khoang kỹ thuật gọn trên đế P01A", start_page: 23, end_page: 31, steps: "Bước 15–22", highlight: false },
    { id: "ch5", code: "Chương 5", short: "Ch.5 Cửa + Servo", title: "Chương 5 (Trọng tâm): Cửa chính & Servo SG90 đồng tâm", start_page: 32, end_page: 45, steps: "Bước 23–35 (13 bước)", highlight: true },
    { id: "ch6", code: "Chương 6", short: "Ch.6 Mặt nạ & Dây", title: "Chương 6: Mặt nạ P15 liền mảnh & đi 40 dây theo nhóm", start_page: 46, end_page: 55, steps: "Bước 36–44", highlight: false },
    { id: "final", code: "Nghiệm thu", short: "Nghiệm thu", title: "Hoàn thiện mô hình & kiểm tra an toàn trước cấp nguồn 5V 2A", start_page: 56, end_page: 56, steps: "", highlight: false },
  ];

  const state = {
    totalPages: DEFAULT_TOTAL_PAGES,
    chapters: DEFAULT_CHAPTERS.slice(),
    currentPage: 1,
    zoom: 1,
    panX: 0,
    panY: 0,
    isFullscreen: false,
    preloaded: new Set(),
    loadSeq: 0,
  };

  const dom = {
    chapterStrip: document.getElementById("chapterStrip"),
    chapterDrawer: document.getElementById("chapterDrawer"),
    chapterDrawerList: document.getElementById("chapterDrawerList"),
    drawerBackdrop: document.getElementById("drawerBackdrop"),
    btnToggleChapters: document.getElementById("btnToggleChapters"),
    btnCloseChapters: document.getElementById("btnCloseChapters"),
    btnDownloadPdf: document.getElementById("btnDownloadPdf"),
    pdfBtnLabel: document.getElementById("pdfBtnLabel"),
    currentChapterBadge: document.getElementById("currentChapterBadge"),
    viewerViewport: document.getElementById("viewerViewport"),
    pageCanvas: document.getElementById("pageCanvas"),
    pageImg: document.getElementById("manualPageImg"),
    pageLoading: document.getElementById("pageLoading"),
    pageError: document.getElementById("pageError"),
    pageErrorText: document.getElementById("pageErrorText"),
    btnRetryPage: document.getElementById("btnRetryPage"),
    btnPrevPage: document.getElementById("btnPrevPage"),
    btnNextPage: document.getElementById("btnNextPage"),
    pageJumpForm: document.getElementById("pageJumpForm"),
    pageInput: document.getElementById("pageInput"),
    pageTotalLabel: document.getElementById("pageTotalLabel"),
    pageRangeSlider: document.getElementById("pageRangeSlider"),
    btnZoomOut: document.getElementById("btnZoomOut"),
    btnZoomReset: document.getElementById("btnZoomReset"),
    btnZoomIn: document.getElementById("btnZoomIn"),
    btnFullscreen: document.getElementById("btnFullscreen"),
    btnExitFullscreen: document.getElementById("btnExitFullscreen"),
  };

  function pad2(n) {
    return String(n).padStart(2, "0");
  }

  function clampPage(n) {
    const num = Number(n);
    if (!Number.isFinite(num)) return 1;
    return Math.max(1, Math.min(state.totalPages, Math.round(num)));
  }

  function pageImageUrl(pageNum) {
    return `/manual-v7/pages/page_${pad2(pageNum)}.webp`;
  }

  function findChapterForPage(pageNum) {
    for (const ch of state.chapters) {
      if (pageNum >= ch.start_page && pageNum <= ch.end_page) {
        return ch;
      }
    }
    return state.chapters[0];
  }

  function parseInitialPage() {
    const hashMatch = /#p=(\d+)/i.exec(window.location.hash || "");
    if (hashMatch) return clampPage(Number(hashMatch[1]));
    const params = new URLSearchParams(window.location.search || "");
    const qPage = params.get("p") || params.get("page");
    if (qPage) return clampPage(Number(qPage));
    try {
      const saved = window.sessionStorage.getItem(STORAGE_PAGE_KEY);
      if (saved) return clampPage(Number(saved));
    } catch (_) {}
    return 1;
  }

  function persistPage(pageNum) {
    try {
      window.sessionStorage.setItem(STORAGE_PAGE_KEY, String(pageNum));
    } catch (_) {}
    const nextHash = `#p=${pageNum}`;
    if (window.location.hash !== nextHash) {
      try {
        window.history.replaceState(null, "", `${window.location.pathname}${window.location.search}${nextHash}`);
      } catch (_) {}
    }
  }

  function clampPan() {
    if (state.zoom <= 1) {
      state.panX = 0;
      state.panY = 0;
      return;
    }
    const vw = dom.viewerViewport ? dom.viewerViewport.clientWidth : 600;
    const vh = dom.viewerViewport ? dom.viewerViewport.clientHeight : 400;
    const maxX = Math.max(40, (vw * (state.zoom - 1)) / 2 + 40);
    const maxY = Math.max(40, (vh * (state.zoom - 1)) / 2 + 40);
    state.panX = Math.max(-maxX, Math.min(maxX, state.panX));
    state.panY = Math.max(-maxY, Math.min(maxY, state.panY));
  }

  function applyTransform() {
    clampPan();
    if (dom.pageCanvas) {
      dom.pageCanvas.style.transform = `translate3d(${state.panX}px, ${state.panY}px, 0) scale(${state.zoom})`;
    }
    if (dom.viewerViewport) {
      dom.viewerViewport.classList.toggle("is-zoomed", state.zoom > 1);
    }
    if (dom.btnZoomReset) {
      dom.btnZoomReset.textContent = `${Math.round(state.zoom * 100)}%`;
    }
    if (dom.btnZoomOut) dom.btnZoomOut.disabled = state.zoom <= ZOOM_LEVELS[0];
    if (dom.btnZoomIn) dom.btnZoomIn.disabled = state.zoom >= ZOOM_LEVELS[ZOOM_LEVELS.length - 1];
  }

  function setZoom(nextZoom) {
    const clamped = Math.max(ZOOM_LEVELS[0], Math.min(ZOOM_LEVELS[ZOOM_LEVELS.length - 1], nextZoom));
    state.zoom = Math.round(clamped * 100) / 100;
    if (state.zoom <= 1) {
      state.panX = 0;
      state.panY = 0;
    }
    applyTransform();
  }

  function stepZoom(delta) {
    if (delta > 0) {
      const higher = ZOOM_LEVELS.find((z) => z > state.zoom + 0.01);
      if (higher) setZoom(higher);
    } else {
      for (let i = ZOOM_LEVELS.length - 1; i >= 0; i -= 1) {
        if (ZOOM_LEVELS[i] < state.zoom - 0.01) {
          setZoom(ZOOM_LEVELS[i]);
          return;
        }
      }
    }
  }

  function preloadNeighbors(pageNum) {
    const candidates = [pageNum + 1, pageNum - 1, pageNum + 2];
    for (const p of candidates) {
      if (p < 1 || p > state.totalPages || state.preloaded.has(p)) continue;
      state.preloaded.add(p);
      const im = new Image();
      im.decoding = "async";
      im.src = pageImageUrl(p);
    }
  }

  function renderChapters() {
    if (dom.chapterStrip) {
      dom.chapterStrip.innerHTML = "";
      for (const ch of state.chapters) {
        const btn = document.createElement("button");
        btn.type = "button";
        const isIdx = ch.id === "parts_index";
        btn.className = `chapter-chip${ch.highlight ? " is-highlight" : ""}${isIdx ? " is-index" : ""}`;
        btn.setAttribute("role", "tab");
        btn.dataset.chapterId = ch.id;
        btn.dataset.startPage = String(ch.start_page);
        btn.innerHTML = `<span>${ch.short}</span><span class="chip-pg">Tr.${pad2(ch.start_page)}</span>`;
        btn.addEventListener("click", () => {
          goToPage(ch.start_page);
        });
        dom.chapterStrip.appendChild(btn);
      }
    }

    if (dom.chapterDrawerList) {
      dom.chapterDrawerList.innerHTML = "";
      for (const ch of state.chapters) {
        const btn = document.createElement("button");
        btn.type = "button";
        const isIdx = ch.id === "parts_index";
        btn.className = `drawer-item${ch.highlight ? " is-highlight" : ""}${isIdx ? " is-index" : ""}`;
        btn.dataset.chapterId = ch.id;
        btn.dataset.startPage = String(ch.start_page);
        const rangeText =
          ch.start_page === ch.end_page
            ? `Trang ${pad2(ch.start_page)}`
            : `Trang ${pad2(ch.start_page)}–${pad2(ch.end_page)}`;
        const stepPart = ch.steps ? ` · ${ch.steps}` : "";
        btn.innerHTML = `
          <div class="drawer-item-top">
            <span>${ch.title}</span>
            <span>${rangeText}</span>
          </div>
          <div class="drawer-item-meta">${ch.code}${stepPart}</div>
        `;
        btn.addEventListener("click", () => {
          goToPage(ch.start_page);
          setDrawerOpen(false);
        });
        dom.chapterDrawerList.appendChild(btn);
      }
    }
  }

  function updateActiveChapterUi(pageNum) {
    const active = findChapterForPage(pageNum);
    if (dom.currentChapterBadge && active) {
      const label = active.code === active.short ? active.code : `${active.code} · ${active.short.replace(/^Ch\.\d+\s*/i, "")}`;
      dom.currentChapterBadge.textContent = `${label} · Trang ${pad2(pageNum)} / ${pad2(state.totalPages)}`;
      dom.currentChapterBadge.classList.toggle("is-highlight", Boolean(active.highlight));
    }

    if (dom.chapterStrip && active) {
      dom.chapterStrip.querySelectorAll(".chapter-chip").forEach((el) => {
        const isCurrent = el.dataset.chapterId === active.id;
        el.classList.toggle("is-active", isCurrent);
        el.setAttribute("aria-selected", isCurrent ? "true" : "false");
        if (isCurrent && typeof el.scrollIntoView === "function") {
          el.scrollIntoView({ behavior: "smooth", block: "nearest", inline: "center" });
        }
      });
    }

    if (dom.chapterDrawerList && active) {
      dom.chapterDrawerList.querySelectorAll(".drawer-item").forEach((el) => {
        el.classList.toggle("is-active", el.dataset.chapterId === active.id);
      });
    }
  }

  function showLoading(isLoading) {
    if (dom.pageLoading) dom.pageLoading.hidden = !isLoading;
  }

  function showError(message) {
    if (dom.pageErrorText) dom.pageErrorText.textContent = message;
    if (dom.pageError) dom.pageError.hidden = false;
  }

  function hideError() {
    if (dom.pageError) dom.pageError.hidden = true;
  }

  function loadPageImage(pageNum) {
    if (!dom.pageImg) return;
    const seq = ++state.loadSeq;
    const url = pageImageUrl(pageNum);
    hideError();
    showLoading(true);
    dom.pageImg.alt = `Hướng dẫn lắp mô hình 3D Demo 2 v7 - Trang ${pageNum} trên ${state.totalPages}`;

    const onLoad = () => {
      if (seq !== state.loadSeq) return;
      showLoading(false);
      hideError();
      state.preloaded.add(pageNum);
      preloadNeighbors(pageNum);
    };

    const onError = () => {
      if (seq !== state.loadSeq) return;
      showLoading(false);
      showError(`Không tải được trang ${pad2(pageNum)}. Kiểm tra kết nối rồi thử lại.`);
    };

    dom.pageImg.onload = onLoad;
    dom.pageImg.onerror = onError;

    if (dom.pageImg.getAttribute("src") === url && dom.pageImg.complete && dom.pageImg.naturalWidth > 0) {
      onLoad();
      return;
    }
    dom.pageImg.setAttribute("src", url);
  }

  function goToPage(targetPage) {
    const p = clampPage(targetPage);
    state.currentPage = p;
    state.zoom = 1;
    state.panX = 0;
    state.panY = 0;
    applyTransform();

    if (dom.pageInput) dom.pageInput.value = String(p);
    if (dom.pageRangeSlider) dom.pageRangeSlider.value = String(p);
    if (dom.btnPrevPage) dom.btnPrevPage.disabled = p <= 1;
    if (dom.btnNextPage) dom.btnNextPage.disabled = p >= state.totalPages;

    updateActiveChapterUi(p);
    persistPage(p);
    loadPageImage(p);
  }

  function setDrawerOpen(open) {
    if (dom.chapterDrawer) dom.chapterDrawer.hidden = !open;
    if (dom.drawerBackdrop) dom.drawerBackdrop.hidden = !open;
    if (dom.btnToggleChapters) {
      dom.btnToggleChapters.setAttribute("aria-expanded", open ? "true" : "false");
    }
  }

  function applyFullscreenState(active) {
    state.isFullscreen = Boolean(active);
    document.body.classList.toggle("is-fullscreen", state.isFullscreen);
    if (dom.btnExitFullscreen) dom.btnExitFullscreen.hidden = !state.isFullscreen;
    if (dom.btnFullscreen) {
      dom.btnFullscreen.setAttribute("aria-pressed", state.isFullscreen ? "true" : "false");
      dom.btnFullscreen.textContent = state.isFullscreen ? "Thu gọn" : "Toàn màn hình";
    }
    window.setTimeout(() => applyTransform(), 60);
  }

  function toggleFullscreen() {
    if (!state.isFullscreen) {
      applyFullscreenState(true);
      const root = document.documentElement;
      if (root && typeof root.requestFullscreen === "function" && !document.fullscreenElement) {
        root.requestFullscreen().catch(() => {});
      }
    } else {
      applyFullscreenState(false);
      if (document.fullscreenElement && typeof document.exitFullscreen === "function") {
        document.exitFullscreen().catch(() => {});
      }
    }
  }

  function bindGestures() {
    if (!dom.viewerViewport) return;

    let pointerActive = false;
    let startX = 0;
    let startY = 0;
    let origPanX = 0;
    let origPanY = 0;
    let moved = false;

    dom.viewerViewport.addEventListener("pointerdown", (ev) => {
      if (ev.button !== 0 && ev.pointerType === "mouse") return;
      pointerActive = true;
      startX = ev.clientX;
      startY = ev.clientY;
      origPanX = state.panX;
      origPanY = state.panY;
      moved = false;
      if (state.zoom > 1) {
        dom.viewerViewport.classList.add("is-dragging");
      }
    });

    dom.viewerViewport.addEventListener("pointermove", (ev) => {
      if (!pointerActive) return;
      const dx = ev.clientX - startX;
      const dy = ev.clientY - startY;
      if (Math.abs(dx) > 8 || Math.abs(dy) > 8) {
        moved = true;
      }
      if (state.zoom > 1) {
        state.panX = origPanX + dx;
        state.panY = origPanY + dy;
        applyTransform();
      }
    });

    const endPointer = (ev) => {
      if (!pointerActive) return;
      pointerActive = false;
      dom.viewerViewport.classList.remove("is-dragging");
      const dx = ev.clientX - startX;
      const dy = ev.clientY - startY;

      if (state.zoom === 1 && moved && Math.abs(dx) >= 48 && Math.abs(dx) > Math.abs(dy) * 1.2) {
        if (dx < 0) {
          goToPage(state.currentPage + 1);
        } else {
          goToPage(state.currentPage - 1);
        }
        return;
      }

      if (!moved && ev.target && !ev.target.closest("button")) {
        setZoom(state.zoom > 1 ? 1 : 2);
      }
    };

    dom.viewerViewport.addEventListener("pointerup", endPointer);
    dom.viewerViewport.addEventListener("pointercancel", () => {
      pointerActive = false;
      dom.viewerViewport.classList.remove("is-dragging");
    });

    dom.viewerViewport.addEventListener(
      "wheel",
      (ev) => {
        if (ev.ctrlKey) {
          ev.preventDefault();
          stepZoom(ev.deltaY < 0 ? 1 : -1);
        }
      },
      { passive: false }
    );
  }

  function bindEvents() {
    if (dom.btnPrevPage) {
      dom.btnPrevPage.addEventListener("click", () => goToPage(state.currentPage - 1));
    }
    if (dom.btnNextPage) {
      dom.btnNextPage.addEventListener("click", () => goToPage(state.currentPage + 1));
    }
    if (dom.pageJumpForm && dom.pageInput) {
      dom.pageJumpForm.addEventListener("submit", (ev) => {
        ev.preventDefault();
        goToPage(dom.pageInput.value);
      });
      dom.pageInput.addEventListener("change", () => goToPage(dom.pageInput.value));
    }
    if (dom.pageRangeSlider) {
      dom.pageRangeSlider.addEventListener("input", () => {
        if (dom.pageInput) dom.pageInput.value = dom.pageRangeSlider.value;
      });
      dom.pageRangeSlider.addEventListener("change", () => goToPage(dom.pageRangeSlider.value));
    }
    if (dom.btnZoomIn) dom.btnZoomIn.addEventListener("click", () => stepZoom(1));
    if (dom.btnZoomOut) dom.btnZoomOut.addEventListener("click", () => stepZoom(-1));
    if (dom.btnZoomReset) dom.btnZoomReset.addEventListener("click", () => setZoom(1));
    if (dom.btnFullscreen) dom.btnFullscreen.addEventListener("click", toggleFullscreen);
    if (dom.btnExitFullscreen) dom.btnExitFullscreen.addEventListener("click", toggleFullscreen);
    if (dom.btnRetryPage) dom.btnRetryPage.addEventListener("click", () => loadPageImage(state.currentPage));
    if (dom.btnToggleChapters) {
      dom.btnToggleChapters.addEventListener("click", () => {
        const isHidden = dom.chapterDrawer ? dom.chapterDrawer.hidden : true;
        setDrawerOpen(isHidden);
      });
    }
    if (dom.btnCloseChapters) dom.btnCloseChapters.addEventListener("click", () => setDrawerOpen(false));
    if (dom.drawerBackdrop) dom.drawerBackdrop.addEventListener("click", () => setDrawerOpen(false));

    document.addEventListener("fullscreenchange", () => {
      if (!document.fullscreenElement && state.isFullscreen) {
        applyFullscreenState(false);
      }
    });

    document.addEventListener("keydown", (ev) => {
      if (ev.target && (ev.target.tagName === "INPUT" || ev.target.tagName === "TEXTAREA")) {
        return;
      }
      if (ev.key === "ArrowRight") {
        ev.preventDefault();
        goToPage(state.currentPage + 1);
      } else if (ev.key === "ArrowLeft") {
        ev.preventDefault();
        goToPage(state.currentPage - 1);
      } else if (ev.key === "Home") {
        ev.preventDefault();
        goToPage(1);
      } else if (ev.key === "End") {
        ev.preventDefault();
        goToPage(state.totalPages);
      } else if (ev.key === "+" || ev.key === "=") {
        ev.preventDefault();
        stepZoom(1);
      } else if (ev.key === "-") {
        ev.preventDefault();
        stepZoom(-1);
      } else if (ev.key === "Escape") {
        if (dom.chapterDrawer && !dom.chapterDrawer.hidden) {
          setDrawerOpen(false);
        } else if (state.isFullscreen) {
          toggleFullscreen();
        } else if (state.zoom > 1) {
          setZoom(1);
        }
      }
    });

    window.addEventListener("hashchange", () => {
      const m = /#p=(\d+)/i.exec(window.location.hash || "");
      if (m) {
        const target = clampPage(Number(m[1]));
        if (target !== state.currentPage) {
          goToPage(target);
        }
      }
    });

    const handleViewportChange = () => {
      applyTransform();
      persistPage(state.currentPage);
    };
    window.addEventListener("resize", handleViewportChange);
    window.addEventListener("orientationchange", handleViewportChange);
  }

  function hydrateManifest() {
    fetch("/api/manual-v7/manifest", { cache: "no-cache" })
      .then((res) => (res.ok ? res.json() : null))
      .then((data) => {
        if (!data || !data.ok) return;
        if (Number.isInteger(data.total_pages) && data.total_pages > 0) {
          state.totalPages = data.total_pages;
          if (dom.pageInput) dom.pageInput.max = String(state.totalPages);
          if (dom.pageRangeSlider) dom.pageRangeSlider.max = String(state.totalPages);
          if (dom.pageTotalLabel) dom.pageTotalLabel.textContent = `/ ${state.totalPages}`;
        }
        if (Array.isArray(data.chapters) && data.chapters.length > 0) {
          state.chapters = data.chapters;
          renderChapters();
          updateActiveChapterUi(state.currentPage);
        }
        if (dom.pdfBtnLabel && data.pdf_size_mb) {
          dom.pdfBtnLabel.textContent = `Tải PDF (${data.pdf_size_mb} MB)`;
        }
      })
      .catch(() => {});
  }

  renderChapters();
  bindGestures();
  bindEvents();
  goToPage(parseInitialPage());
  hydrateManifest();

  const api = {
    goToPage,
    setZoom,
    toggleFullscreen,
    getState: () => ({
      currentPage: state.currentPage,
      totalPages: state.totalPages,
      zoom: state.zoom,
      isFullscreen: state.isFullscreen,
      version: "v7",
    }),
  };
  window.ManualV7Viewer = api;
  window.ManualV6Viewer = api;
})();
