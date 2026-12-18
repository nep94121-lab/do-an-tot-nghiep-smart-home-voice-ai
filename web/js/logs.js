    (function installLogsAuthFetchInterceptor() {
      if (typeof window === 'undefined' || typeof window.fetch !== 'function' || window._shLogsAuthFetchWrapped) {
        return;
      }
      const originalFetch = window.fetch.bind(window);
      function resolveActiveSessionToken() {
        try {
          const ss = window.sessionStorage && window.sessionStorage.getItem('session_token');
          if (ss) return ss;
        } catch (_e) {}
        try {
          const ls = window.localStorage && window.localStorage.getItem('session_token');
          if (ls) return ls;
          const rawAuth = window.localStorage && window.localStorage.getItem('smarthome_auth_session');
          if (rawAuth) {
            const parsed = JSON.parse(rawAuth);
            if (parsed && typeof parsed === 'object') {
              const tok = parsed.session_token || parsed.session_id || (parsed.session && parsed.session.session_id);
              if (tok) return String(tok);
            }
          }
        } catch (_e2) {}
        return '';
      }
      const wrappedFetch = function (input, init) {
        const urlStr = typeof input === 'string' ? input : (input && input.url ? input.url : '');
        if (urlStr.startsWith('/api/') || urlStr.includes('/api/')) {
          const nextInit = Object.assign({ credentials: 'same-origin' }, init || {});
          const headersObj = Object.assign({}, nextInit.headers || {});
          const token = resolveActiveSessionToken();
          if (token && !headersObj['X-Session-Token'] && !headersObj['x-session-token']) {
            headersObj['X-Session-Token'] = token;
          }
          nextInit.headers = headersObj;
          return originalFetch(input, nextInit);
        }
        return originalFetch(input, init);
      };
      window.fetch = wrappedFetch;
      window._shLogsAuthFetchWrapped = true;
    })();

    let activeCategory = '';
    let lastLoadedLogs = [];
    let isLogsAdminAuthorized = false;

    function showLogsActionStatus(msg, isError = true) {
      const box = document.getElementById('logsActionStatus');
      if (!box) return;
      const safeText = maskSensitiveLogText(msg || '');
      if (!safeText) {
        box.textContent = '';
        box.hidden = true;
        if (box.style) box.style.display = 'none';
        return;
      }
      box.textContent = safeText;
      box.hidden = false;
      box.className = isError ? 'logs-status-banner' : 'logs-status-banner is-info';
      if (box.style) box.style.display = 'block';
    }

    function setLogsAdminUiState(isAdmin, isLoading = false) {
      isLogsAdminAuthorized = Boolean(isAdmin);
      const adminMenu = document.getElementById('logsAdminMenu');
      const adminSummary = document.getElementById('logsAdminSummary');
      const adminPanel = document.getElementById('logsAdminPanel');
      const adminHint = document.getElementById('logsAdminHint');
      const headerActions = document.getElementById('logsHeaderActions');
      const adminShell = document.getElementById('logsAdminShell');
      const accessGate = document.getElementById('logsAccessDeniedGate');
      const loadingState = document.getElementById('logsLoadingState');

      if (loadingState) {
        loadingState.hidden = !isLoading;
        if (loadingState.style) loadingState.style.display = isLoading ? '' : 'none';
      }

      if (!isLogsAdminAuthorized) {
        if (headerActions) {
          headerActions.hidden = true;
          if (headerActions.style) headerActions.style.display = 'none';
        }
        if (adminShell) {
          adminShell.hidden = true;
          if (adminShell.style) adminShell.style.display = 'none';
        }
        if (accessGate) {
          accessGate.hidden = Boolean(isLoading);
          if (accessGate.style) accessGate.style.display = isLoading ? 'none' : '';
        }
        if (adminMenu) {
          adminMenu.open = false;
          adminMenu.className = 'menu is-disabled';
          if (typeof adminMenu.removeAttribute === 'function') adminMenu.removeAttribute('open');
        }
        if (adminPanel) {
          adminPanel.hidden = true;
          if (adminPanel.style) adminPanel.style.display = 'none';
        }
        if (adminHint) {
          adminHint.hidden = false;
          adminHint.textContent = 'Chỉ Chủ nhà (Cấp 1)';
          if (adminHint.style) adminHint.style.display = 'inline-flex';
        }
        if (adminSummary && typeof adminSummary.setAttribute === 'function') {
          adminSummary.setAttribute('aria-disabled', 'true');
        }
        const btnMore = document.getElementById('btnLogsLoadMore');
        if (btnMore) {
          btnMore.disabled = false;
          btnMore.textContent = 'Xem thêm sự kiện';
          if (btnMore.style) btnMore.style.opacity = '1';
        }
        const infoEl = document.getElementById('logsPaginationInfo');
        if (infoEl) infoEl.textContent = 'Hiển thị 0 / 0 sự kiện';
      } else {
        if (headerActions) {
          headerActions.hidden = false;
          if (headerActions.style) headerActions.style.display = '';
        }
        if (adminShell) {
          adminShell.hidden = false;
          if (adminShell.style) adminShell.style.display = '';
        }
        if (accessGate) {
          accessGate.hidden = true;
          if (accessGate.style) accessGate.style.display = 'none';
        }
        if (adminMenu) adminMenu.className = 'menu';
        if (adminPanel) {
          adminPanel.hidden = false;
          if (adminPanel.style) adminPanel.style.display = '';
        }
        if (adminHint) {
          adminHint.hidden = true;
          if (adminHint.style) adminHint.style.display = 'none';
        }
        if (adminSummary && typeof adminSummary.setAttribute === 'function') {
          adminSummary.setAttribute('aria-disabled', 'false');
        }
      }
    }

    async function readSafeJson(res) {
      if (!res || typeof res.json !== 'function') return {};
      try {
        return await res.json();
      } catch (_e) {
        return {};
      }
    }

    function resolveLogsHttpError(res, data, fallbackMsg) {
      const serverErr = data && typeof data.error === 'string' ? data.error.trim() : '';
      if (res && (res.status === 401 || res.status === 403)) {
        return serverErr || fallbackMsg;
      }
      return serverErr || `${fallbackMsg} (HTTP ${res ? res.status : 'ERR'})`;
    }

    function copyTextValue(val) {
      if (!val) return;
      navigator.clipboard.writeText(val).catch(() => {});
    }

    function deriveResultStatus(item) {
      const text = `${item.event || ''} ${item.detail || ''} ${item.level || ''}`.toUpperCase();
      if (text.includes('BLOCK') || text.includes('DENIED') || text.includes('FAIL') || text.includes('ERR') || text.includes('TỪ CHỐI')) {
        return { label: 'Thất bại', cls: 'danger' };
      }
      if (text.includes('WARN') || text.includes('RETRY') || text.includes('THỬ LẠI')) {
        return { label: 'Cần kiểm tra', cls: 'warn' };
      }
      return { label: 'Thành công', cls: '' };
    }

    let currentPage = 1;
    const pageSize = 20;

    function escapeHtml(text) {
      return String(text ?? '')
        .replace(/&/g, '&amp;')
        .replace(/</g, '&lt;')
        .replace(/>/g, '&gt;')
        .replace(/"/g, '&quot;')
        .replace(/'/g, '&#39;');
    }

    function maskSensitiveLogText(text) {
      if (!text) return '';
      return String(text)
        .replace(/\b([A-Za-z0-9._%+-]+)@([A-Za-z0-9.-]+\.[A-Za-z]{2,})\b/g, (_m, local, domain) => `${String(local).charAt(0)}***@${domain}`)
        .replace(/(Mã\s*OTP(?:\s*[^:\d\n]{0,30})?[:=]\s*)(\d{4,8})/gi, '$1******')
        .replace(/(\bOTP\s*[:=]\s*)(\d{4,8})/gi, '$1******')
        .replace(/(Bảng\s*Test\s*\()(\d{4,8})(\))/gi, '$1******$3')
        .replace(/(Mật khẩu gợi ý:\s*)([^\s\)]+)/gi, '$1******')
        .replace(/(Gợi ý mật khẩu:\s*)([^\s\)]+)/gi, '$1******')
        .replace(/(Mật khẩu:\s*)([^\s\)]+)/gi, '$1******')
        .replace(/((?:password|password_plain_hint|password_hint|hint|secret|token|otp|otp_code|mat_khau|mk)["']?\s*[:=]\s*["'])([^"']+)(["'])/gi, '$1******$3')
        .replace(/(\b(?:password|password_plain_hint|password_hint|hint|secret|token|otp|otp_code|mat_khau|mk)\b["']?\s*[:=]\s*)(?!["'])([^\s,;}\]\)"']+)/gi, '$1******')
        .replace(/\u2794/g, '->')
        .replace(/[\u{1F300}-\u{1FAFF}\u2600-\u27BF\u2B00-\u2BFF\u231A-\u23FF\u200D\u2139\uFE0F]+\s*/gu, '')
        .replace(/ {2,}/g, ' ')
        .trim();
    }

    function toggleLogDetailRow(idx) {
      const row = document.getElementById(`log-detail-${idx}`);
      if (row) row.classList.toggle('open');
    }

    function getFilteredLogs() {
      const dateRange = document.getElementById('logDateRange')?.value || 'all';
      if (dateRange === 'all') return lastLoadedLogs;
      const now = new Date();
      return lastLoadedLogs.filter(item => {
        if (!item.time) return true;
        const timeStr = String(item.time).replace(' ', 'T');
        const d = new Date(timeStr);
        if (isNaN(d.getTime())) return true;
        if (dateRange === 'today') {
          return d.toDateString() === now.toDateString();
        } else if (dateRange === '7d') {
          const diffMs = now.getTime() - d.getTime();
          return diffMs <= 7 * 24 * 3600 * 1000 && diffMs >= 0;
        }
        return true;
      });
    }

    function renderLogsPage() {
      if (!isLogsAdminAuthorized) {
        return false;
      }
      const logTbody = document.getElementById('auditLogsTbody');
      const mobileCards = document.getElementById('mobileLogCards');
      if (!logTbody || !mobileCards) return;

      logTbody.innerHTML = '';
      mobileCards.innerHTML = '';

      const filtered = getFilteredLogs();
      const total = filtered.length;
      const visibleCount = Math.min(currentPage * pageSize, total);
      const visibleLogs = filtered.slice(0, visibleCount);

      const infoEl = document.getElementById('logsPaginationInfo');
      if (infoEl) {
        infoEl.textContent = `Hiển thị ${visibleLogs.length} / ${total} sự kiện`;
      }

      const btnMore = document.getElementById('btnLogsLoadMore');
      if (btnMore) {
        if (visibleLogs.length >= total) {
          btnMore.disabled = true;
          btnMore.textContent = 'Đã hiển thị tất cả';
          btnMore.style.opacity = '0.5';
        } else {
          btnMore.disabled = false;
          btnMore.textContent = `Xem thêm sự kiện (${total - visibleLogs.length} còn lại)`;
          btnMore.style.opacity = '1';
        }
      }

      if (visibleLogs.length === 0) {
        logTbody.innerHTML = '<tr><td colspan="4" style="color:var(--muted);">Chưa có sự kiện</td></tr>';
        mobileCards.innerHTML = '<div style="color:var(--muted);">Chưa có sự kiện</div>';
      } else {
        visibleLogs.forEach((item, idx) => {
          const status = deriveResultStatus(item);
          const evText = maskSensitiveLogText(item.event || 'Sự kiện');
          const actorText = maskSensitiveLogText(item.actor || 'Hệ thống');
          const detText = maskSensitiveLogText(item.detail || 'Không có mô tả bổ sung.');
          const safeTime = escapeHtml(item.time || '—');
          const safeEv = escapeHtml(evText);
          const safeActor = escapeHtml(actorText);
          const safeDet = escapeHtml(detText);
          const tr = document.createElement('tr');
          tr.className = 'log-row';
          tr.onclick = () => toggleLogDetailRow(idx);
          tr.innerHTML = `
            <td>${safeTime}</td>
            <td style="font-weight:500;">${safeEv}</td>
            <td>${safeActor}</td>
            <td><span class="result-text ${status.cls}">${status.label}</span></td>
          `;
          const detailTr = document.createElement('tr');
          detailTr.className = 'log-detail-row';
          detailTr.id = `log-detail-${idx}`;
          detailTr.innerHTML = `
            <td colspan="4">
              <div>${safeDet}</div>
            </td>
          `;
          logTbody.appendChild(tr);
          logTbody.appendChild(detailTr);

          const mCard = document.createElement('div');
          mCard.className = 'mobile-log-card';
          mCard.innerHTML = `
            <div class="mobile-log-line1">
              <span>${safeEv}</span>
              <span class="result-text ${status.cls}">${status.label}</span>
            </div>
            <div class="mobile-log-line2">
              <span>${safeActor}</span>
              <span>${safeTime}</span>
            </div>
          `;
          mobileCards.appendChild(mCard);
        });
      }
    }

    function loadMoreLogs() {
      if (!isLogsAdminAuthorized) {
        showLogsActionStatus('Yêu cầu đăng nhập quyền Chủ nhà (Cấp 1) để xem thêm sự kiện.', true);
        return false;
      }
      currentPage = 999999;
      renderLogsPage();
      return true;
    }

    async function loadDashboard() {
      const qEl = document.getElementById('logSearchInput');
      const q = qEl && qEl.value ? qEl.value.trim() : '';
      const url = `/api/logs/dashboard?category=${encodeURIComponent(activeCategory)}&q=${encodeURIComponent(q)}`;
      const controller = typeof AbortController !== 'undefined' ? new AbortController() : null;
      const timerId = controller ? setTimeout(() => controller.abort(), 15000) : null;
      let res;
      let data = {};
      try {
        res = await fetch(url, controller ? { signal: controller.signal } : undefined);
        data = await readSafeJson(res);
      } catch (err) {
        setLogsAdminUiState(false, false);
        lastLoadedLogs = [];
        const errMsg = (err && err.name === 'AbortError')
          ? 'Tải nhật ký quá thời gian (15 giây). Vui lòng thử lại.'
          : 'Không thể kết nối máy chủ để tải nhật ký.';
        const gateMsg = document.getElementById('logsAccessDeniedMsg');
        if (gateMsg) gateMsg.textContent = errMsg;
        showLogsActionStatus(errMsg, true);
        const logTbody = document.getElementById('auditLogsTbody');
        const mobileCards = document.getElementById('mobileLogCards');
        if (logTbody) logTbody.innerHTML = `<tr><td colspan="4" style="color:var(--danger);">${escapeHtml(errMsg)}</td></tr>`;
        if (mobileCards) mobileCards.innerHTML = `<div style="color:var(--danger);">${escapeHtml(errMsg)}</div>`;
        return false;
      } finally {
        if (timerId !== null) clearTimeout(timerId);
      }
      if (!res || !res.ok || (data && data.ok === false)) {
        setLogsAdminUiState(false, false);
        if (window.SmartHomeNavGuard) {
          if (res && res.status === 403 && typeof window.SmartHomeNavGuard.syncFromServer === 'function') {
            window.SmartHomeNavGuard.syncFromServer();
          } else if (typeof window.SmartHomeNavGuard.applyNavAuthState === 'function') {
            window.SmartHomeNavGuard.applyNavAuthState({ authenticated: false });
          }
        }
        lastLoadedLogs = [];
        const errMsg = maskSensitiveLogText((data && data.error) || `Yêu cầu đăng nhập quyền Chủ nhà (HTTP ${res ? res.status : 'ERR'})`);
        const gateMsg = document.getElementById('logsAccessDeniedMsg');
        if (gateMsg) gateMsg.textContent = errMsg;
        const logTbody = document.getElementById('auditLogsTbody');
        const mobileCards = document.getElementById('mobileLogCards');
        const safeErr = escapeHtml(errMsg);
        if (logTbody) {
          logTbody.innerHTML = `<tr><td colspan="4" style="color:var(--danger);">${safeErr}</td></tr>`;
        }
        if (mobileCards) {
          mobileCards.innerHTML = `<div style="color:var(--danger);">${safeErr}</div>`;
        }
        return false;
      }
      setLogsAdminUiState(true, false);
      if (window.SmartHomeNavGuard && typeof window.SmartHomeNavGuard.applyNavAuthState === 'function') {
        window.SmartHomeNavGuard.applyNavAuthState({ authenticated: true, tier: 1, role: 'owner' });
      }

      const kpiServerClock = document.getElementById('kpiServerClock');
      if (kpiServerClock) kpiServerClock.textContent = `${data.server_time_vn || '--:--:--'}`;
      const kpiServerState = document.getElementById('kpiServerState');
      if (kpiServerState) kpiServerState.textContent = data.hardware_database?.server_connected ? 'Đã kết nối' : 'Mất kết nối';
      const kpiTimerCount = document.getElementById('kpiTimerCount');
      if (kpiTimerCount) kpiTimerCount.textContent = data.automation_database?.active_timers_count ?? 0;

      const kpiTotalLogs = document.getElementById('kpiCardTotalLogs');
      if (kpiTotalLogs) kpiTotalLogs.textContent = data.total_logs ?? 0;

      const kpiDevices = document.getElementById('kpiCardDevices');
      if (kpiDevices) {
        const devs = data.hardware_database?.devices || {};
        const devList = Object.values(devs);
        const totalDevs = devList.length || 6;
        const activeDevs = devList.filter(d => d.state === 'ON' || d.state === 'OPEN').length;
        kpiDevices.textContent = `${activeDevs}/${totalDevs} Bật`;
      }

      const kpiSecurity = document.getElementById('kpiCardSecurity');
      if (kpiSecurity) {
        kpiSecurity.textContent = data.hardware_database?.server_connected ? 'An toàn' : 'Ngoại tuyến';
      }

      const kpiServerTime = document.getElementById('kpiCardServerTime');
      if (kpiServerTime) {
        kpiServerTime.textContent = data.server_time_vn || '--:--:--';
      }

      const rCounts = (data.automation_database?.word_mappings_count || 0)
        + (data.automation_database?.custom_aliases_count || 0)
        + (data.automation_database?.if_else_rules_count || 0)
        + (data.automation_database?.system_directives_count || 0);
      const kpiRuleCount = document.getElementById('kpiRuleCount');
      if (kpiRuleCount) kpiRuleCount.textContent = rCounts;
      const kpiKbCount = document.getElementById('kpiKbCount');
      if (kpiKbCount) kpiKbCount.textContent = `${(data.knowledge_base || []).length} mục`;
      const kpiLogCount = document.getElementById('kpiLogCount');
      if (kpiLogCount) kpiLogCount.textContent = data.total_logs ?? 0;

      if (data.sqlite_Wal) {
        const sq = data.sqlite_Wal;
        const kpiSqliteMode = document.getElementById('kpiSqliteMode');
        if (kpiSqliteMode) kpiSqliteMode.textContent = `${(sq.journal_mode || 'wal').toUpperCase()} (${sq.size_kb || 0} KB)`;
        const sumDiv = document.getElementById('sqliteTablesSummary');
        if (sumDiv) {
          sumDiv.innerHTML = '';
          Object.entries(sq.tables || {}).forEach(([tbl, cnt]) => {
            const span = document.createElement('code');
            span.textContent = `${tbl}: ${cnt}`;
            sumDiv.appendChild(span);
          });
        }
      }

      lastLoadedLogs = data.audit_logs || [];
      currentPage = 1;
      renderLogsPage();

      const kpiAudioDsp = document.getElementById('kpiAudioDsp');
      if (kpiAudioDsp) {
        const dspVal = data.audio_telemetry && data.audio_telemetry.dsp_ms;
        kpiAudioDsp.textContent = (dspVal !== null && dspVal !== undefined && Number.isFinite(Number(dspVal)))
          ? `${dspVal} ms`
          : '--';
      }
      const kpiAudioSnr = document.getElementById('kpiAudioSnr');
      if (kpiAudioSnr) {
        const snrVal = data.audio_telemetry && data.audio_telemetry.snr_db;
        kpiAudioSnr.textContent = (snrVal !== null && snrVal !== undefined && Number.isFinite(Number(snrVal)))
          ? `${snrVal} dB`
          : '--';
      }

      const poolsDiv = document.getElementById('poolsContainer');
      if (poolsDiv) {
        poolsDiv.innerHTML = '';
        (data.connection_pools || []).forEach(p => {
          const div = document.createElement('div');
          div.className = 'tech-kv';
          const latTxt = (p.latency_ms !== null && p.latency_ms !== undefined && Number.isFinite(Number(p.latency_ms)))
            ? `${p.latency_ms} ms`
            : '--';
          div.innerHTML = `<span>${p.pool_name}</span><code>${p.status} · ${latTxt}</code>`;
          poolsDiv.appendChild(div);
        });
      }

      const hardwareDbPre = document.getElementById('hardwareDbPre');
      if (hardwareDbPre) {
        hardwareDbPre.textContent = JSON.stringify({
          hardware_database: data.hardware_database,
          automation_database: data.automation_database
        }, null, 2);
      }

      const kbTbody = document.getElementById('kbTbody');
      if (kbTbody) {
        kbTbody.innerHTML = '';
        const tierLabelMap = { 1: 'Chủ nhà', 2: 'Gia đình', 3: 'Khách' };
        (data.knowledge_base || []).forEach(k => {
          const tr = document.createElement('tr');
          tr.innerHTML = `
            <td><code>${k.id}</code></td>
            <td>${k.topic}</td>
            <td>${tierLabelMap[k.min_tier] || 'Khách'}</td>
            <td>${k.content}</td>
          `;
          kbTbody.appendChild(tr);
        });
      }

      const filesTbody = document.getElementById('storageFilesTbody');
      if (filesTbody) {
        filesTbody.innerHTML = '';
        (data.storage_files || []).forEach(f => {
          const tr = document.createElement('tr');
          tr.innerHTML = `
            <td><code>${f.name}</code></td>
            <td>${f.purpose}</td>
            <td>${f.size_kb} KB</td>
            <td><code>${f.modified_vn}</code></td>
          `;
          filesTbody.appendChild(tr);
        });
      }
      return true;
    }

    async function addKnowledgeEntry() {
      const topic = document.getElementById('kbTopic').value.trim();
      const keywords = document.getElementById('kbKeywords').value.trim();
      const content = document.getElementById('kbContent').value.trim();
      const min_tier = parseInt(document.getElementById('kbTier').value, 10);
      if (!topic || !content) {
        showLogsActionStatus('Vui lòng nhập đầy đủ chủ đề và nội dung hướng dẫn.', true);
        return false;
      }

      const res = await fetch('/api/logs/knowledge/add', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ topic, keywords, content, min_tier })
      });
      const data = await readSafeJson(res);
      if (!res.ok || (data && data.ok === false)) {
        if (res.status === 401 || res.status === 403) {
          showLogsActionStatus('Bạn cần đăng nhập quyền Chủ nhà để cập nhật cấu hình trợ lý', true);
        } else {
          showLogsActionStatus(resolveLogsHttpError(res, data, 'Không lưu được cấu hình trợ lý'), true);
        }
        return false;
      }
      document.getElementById('kbTopic').value = '';
      document.getElementById('kbKeywords').value = '';
      document.getElementById('kbContent').value = '';
      showLogsActionStatus('Đã lưu mục cấu hình trợ lý.', false);
      await loadDashboard();
      return true;
    }

    async function seedDemoLog() {
      const res = await fetch('/api/logs/append', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          category: 'HARDWARE_QUERY',
          event: 'Bật đèn phòng khách',
          actor: 'Chủ nhà',
          detail: 'Thành công',
          level: 'INFO'
        })
      });
      const data = await readSafeJson(res);
      if (!res.ok || (data && data.ok === false)) {
        if (res.status === 401 || res.status === 403) {
          showLogsActionStatus('Bạn cần đăng nhập quyền Chủ nhà để ghi nhật ký', true);
        } else {
          showLogsActionStatus(resolveLogsHttpError(res, data, 'Không ghi được nhật ký mẫu'), true);
        }
        return false;
      }
      showLogsActionStatus('Đã ghi sự kiện mẫu vào nhật ký.', false);
      await loadDashboard();
      return true;
    }

    async function clearCustomLogs() {
      const res = await fetch('/api/logs/clear', { method: 'POST' });
      const data = await readSafeJson(res);
      if (!res.ok || (data && data.ok === false)) {
        if (res.status === 401 || res.status === 403) {
          showLogsActionStatus('Bạn cần đăng nhập quyền Chủ nhà để xóa nhật ký', true);
        } else {
          showLogsActionStatus(resolveLogsHttpError(res, data, 'Không xóa được nhật ký'), true);
        }
        return false;
      }
      showLogsActionStatus('Đã xóa nhật ký tùy chỉnh.', false);
      await loadDashboard();
      return true;
    }

    function confirmClearLogs() {
      if (!isLogsAdminAuthorized) {
        showLogsActionStatus('Bạn cần đăng nhập quyền Chủ nhà để xóa nhật ký', true);
        return;
      }
      if (window.confirm('Bạn có chắc muốn xóa nhật ký?')) {
        clearCustomLogs();
      }
    }

    function exportLogsCsv() {
      if (!isLogsAdminAuthorized) {
        showLogsActionStatus('Cần đăng nhập để xuất nhật ký', true);
        return false;
      }
      const rows = [['Thời gian', 'Danh mục', 'Sự kiện', 'Thiết bị / người dùng', 'Kết quả', 'Chi tiết']];
      (lastLoadedLogs || []).forEach(item => {
        const st = deriveResultStatus(item);
        rows.push([
          item.time || '',
          item.category || item.cat || '',
          maskSensitiveLogText(item.event || ''),
          maskSensitiveLogText(item.actor || ''),
          st.label,
          maskSensitiveLogText(item.detail || '')
        ]);
      });
      const csv = rows.map(r => r.map(v => `"${String(v).replace(/"/g, '""')}"`).join(',')).join('\n');
      const blob = new Blob(['\uFEFF' + csv], { type: 'text/csv;charset=utf-8;' });
      const a = document.createElement('a');
      a.href = URL.createObjectURL(blob);
      a.download = 'nhat_ky_nha_thong_minh.csv';
      document.body.appendChild(a);
      a.click();
      a.remove();
    }

    function setLogCategoryFilter(cat) {
      activeCategory = cat || '';
      const sel = document.getElementById('logCategorySelect');
      if (sel) sel.value = activeCategory;
      const pills = document.querySelectorAll('.filter-pill');
      pills.forEach(p => {
        if ((!activeCategory && p.id === 'btnFilterAll') || (activeCategory && p.getAttribute('onclick')?.includes(`'${activeCategory}'`))) {
          p.classList.add('active');
          p.classList.remove('secondary');
        } else {
          p.classList.remove('active');
          p.classList.add('secondary');
        }
      });
      loadDashboard();
    }

    function setSqlQuery(sql) {
      document.getElementById('sqlQueryInput').value = sql;
      executeCustomSql();
    }

    async function executeCustomSql() {
      const sqlInput = document.getElementById('sqlQueryInput');
      const sql = sqlInput && sqlInput.value ? sqlInput.value.trim() : '';
      if (!sql) return;
      const res = await fetch('/api/logs/sql_query', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ sql })
      });
      const data = await readSafeJson(res);
      const thead = document.getElementById('sqlResultThead');
      const tbody = document.getElementById('sqlResultTbody');
      thead.innerHTML = '';
      tbody.innerHTML = '';

      if (!res.ok || !data.ok) {
        const msg = res.status === 401 || res.status === 403
          ? ((data && data.error) || 'Bạn cần đăng nhập quyền Chủ nhà để truy vấn dữ liệu')
          : resolveLogsHttpError(res, data, 'Không thực thi được truy vấn SQL');
        tbody.innerHTML = `<tr><td style="color:var(--danger);">${escapeHtml(maskSensitiveLogText(msg))}</td></tr>`;
        if (res.status === 401 || res.status === 403) {
          showLogsActionStatus('Bạn cần đăng nhập quyền Chủ nhà để truy vấn nhật ký', true);
        }
        return;
      }
      const rows = data.rows || [];
      if (rows.length === 0) {
        tbody.innerHTML = `<tr><td style="color:var(--muted);">Chưa có sự kiện</td></tr>`;
        return;
      }
      const cols = Object.keys(rows[0]);
      thead.innerHTML = `<tr>${cols.map(c => `<th>${escapeHtml(c)}</th>`).join('')}</tr>`;
      rows.forEach(r => {
        const tr = document.createElement('tr');
        tr.innerHTML = cols.map(c => `<td><code>${r[c] !== null && r[c] !== undefined ? escapeHtml(maskSensitiveLogText(String(r[c]))) : '—'}</code></td>`).join('');
        tbody.appendChild(tr);
      });
    }

    let searchDebounceTimer = null;
    let _logsPageInitialized = false;
    function initLogsPageOnce() {
      if (_logsPageInitialized) {
        Promise.resolve(loadDashboard()).then((ok) => {
          if (ok) executeCustomSql();
        });
        return;
      }
      _logsPageInitialized = true;
      setLogsAdminUiState(false, true);

      const adminMenu = document.getElementById('logsAdminMenu');
      const adminSummary = document.getElementById('logsAdminSummary');
      if (adminSummary && typeof adminSummary.addEventListener === 'function') {
        adminSummary.addEventListener('click', (e) => {
          if (!isLogsAdminAuthorized) {
            if (e && typeof e.preventDefault === 'function') e.preventDefault();
            if (adminMenu) adminMenu.open = false;
            showLogsActionStatus('Chỉ Chủ nhà (Cấp 1) mới sử dụng được menu Quản trị.', true);
          }
        });
      }
      if (adminMenu && typeof adminMenu.addEventListener === 'function') {
        adminMenu.addEventListener('toggle', () => {
          if (!isLogsAdminAuthorized && adminMenu.open) {
            adminMenu.open = false;
            showLogsActionStatus('Chỉ Chủ nhà (Cấp 1) mới sử dụng được menu Quản trị.', true);
          }
        });
      }

      const searchInput = document.getElementById('logSearchInput');
      if (searchInput) {
        searchInput.addEventListener('input', () => {
          clearTimeout(searchDebounceTimer);
          searchDebounceTimer = setTimeout(() => {
            loadDashboard();
          }, 250);
        });
      }
      const dateRangeSelect = document.getElementById('logDateRange');
      if (dateRangeSelect) {
        dateRangeSelect.addEventListener('change', () => {
          currentPage = 1;
          renderLogsPage();
        });
      }
      Promise.resolve(loadDashboard()).then((ok) => {
        if (ok) {
          executeCustomSql();
        }
      });
    }
    if (document.readyState === 'loading') {
      window.addEventListener('DOMContentLoaded', initLogsPageOnce);
    } else {
      initLogsPageOnce();
    }
    window.addEventListener('smarthome:spa-navigated', (ev) => {
      if (ev && ev.detail && ev.detail.to === '/logs') {
        initLogsPageOnce();
      }
    });

// Window exports for inline event handlers
window.showLogsActionStatus = showLogsActionStatus;
window.setLogsAdminUiState = setLogsAdminUiState;
window.copyTextValue = copyTextValue;
window.deriveResultStatus = deriveResultStatus;
window.toggleLogDetailRow = toggleLogDetailRow;
window.loadDashboard = loadDashboard;
window.addKnowledgeEntry = addKnowledgeEntry;
window.seedDemoLog = seedDemoLog;
window.clearCustomLogs = clearCustomLogs;
window.confirmClearLogs = confirmClearLogs;
window.exportLogsCsv = exportLogsCsv;
window.setLogCategoryFilter = setLogCategoryFilter;
window.setSqlQuery = setSqlQuery;
window.executeCustomSql = executeCustomSql;
window.renderLogsPage = renderLogsPage;
window.loadMoreLogs = loadMoreLogs;
window.getFilteredLogs = getFilteredLogs;
window.maskSensitiveLogText = maskSensitiveLogText;
