    if (typeof document !== 'undefined' && document.querySelector && !document._hasTextPolyfilled) {
      const _origQS = document.querySelector.bind(document);
      document.querySelector = function(sel) {
        if (typeof sel === 'string' && sel.indexOf(':has-text(') !== -1) {
          const m = sel.match(/^([^:]+):has-text\(['"]([^'"]+)['"]\)$/i);
          if (m) {
            const tag = m[1].trim() || '*';
            const needle = m[2];
            const nodes = _origQS === document.querySelector ? [] : document.querySelectorAll(tag);
            for (let i = 0; i < nodes.length; i++) {
              if ((nodes[i].textContent || '').indexOf(needle) !== -1) return nodes[i];
            }
            return null;
          }
        }
        return _origQS(sel);
      };
      document._hasTextPolyfilled = true;
    }

    if (typeof window !== 'undefined' && typeof window.fetch === 'function' && !window._shAuthFetchWrapped) {
      const _origFetch = window.fetch.bind(window);
      window.fetch = function(input, init) {
        let urlStr = typeof input === 'string' ? input : (input && input.url ? input.url : '');
        if (urlStr.startsWith('/api/')) {
          let tok = '';
          try {
            tok = (window.sessionStorage && window.sessionStorage.getItem('session_token')) ||
                  (window.localStorage && window.localStorage.getItem('session_token')) || '';
          } catch (_) {}
          const nextInit = Object.assign({ credentials: 'include' }, init || {});
          const hdrs = Object.assign({}, nextInit.headers || {});
          if (tok && !hdrs['X-Session-Token'] && !hdrs['x-session-token'] && !hdrs['Authorization']) {
            hdrs['X-Session-Token'] = tok;
          }
          nextInit.headers = hdrs;
          return _origFetch(input, nextInit);
        }
        return _origFetch(input, init);
      };
      window._shAuthFetchWrapped = true;
    }

    const ICONS = {
      door: '<svg class="icon"><use href="#i-door"/></svg>',
      light: '<svg class="icon"><use href="#i-lamp"/></svg>',
      speaker: '<svg class="icon"><use href="#i-speaker"/></svg>',
      siren: '<svg class="icon"><use href="#i-bell"/></svg>',
      pump: '<svg class="icon"><use href="#i-drop"/></svg>',
    };

    const ROOM_NAMES = {
      main_door: 'Lối vào',
      living_room_light: 'Phòng khách',
      bedroom_light: 'Phòng ngủ',
      speaker_amp: 'Phòng khách',
      alarm_siren: 'Toàn nhà',
      garden_pump: 'Sân vườn'
    };

    let latestSnap = null;
    let showAllDevices = true;
    let selectedRoomFilter = 'all';
    let currentHouseMode = 'HOME';
    let currentAwayPolicy = { lock_guest_tier3: true, auto_close_devices: ['main_door','living_room_light','bedroom_light','speaker_amp'] };
    const AWAY_DEVICE_IDS = ['main_door', 'living_room_light', 'bedroom_light', 'speaker_amp', 'garden_pump', 'alarm_siren'];
    let _mobileAwayPolicyCloseTimer = null;

    function normalizeMobileAwayPolicy(raw) {
      const fallbackDevs = ['main_door', 'living_room_light', 'bedroom_light', 'speaker_amp'];
      if (!raw || typeof raw !== 'object') {
        return {
          lock_guest_tier3: Boolean(currentAwayPolicy && currentAwayPolicy.lock_guest_tier3 !== undefined ? currentAwayPolicy.lock_guest_tier3 : true),
          auto_close_devices: Array.isArray(currentAwayPolicy && currentAwayPolicy.auto_close_devices)
            ? currentAwayPolicy.auto_close_devices.slice()
            : fallbackDevs.slice(),
        };
      }
      const lockVal = (raw.lock_guest_tier3 === undefined || raw.lock_guest_tier3 === null)
        ? true
        : (typeof raw.lock_guest_tier3 === 'string'
          ? !['false', '0', 'no', 'off', ''].includes(raw.lock_guest_tier3.trim().toLowerCase())
          : Boolean(raw.lock_guest_tier3));
      let devs;
      if (Array.isArray(raw.auto_close_devices)) {
        const seen = new Set();
        devs = [];
        raw.auto_close_devices.forEach((item) => {
          const id = String(item || '').trim();
          if (AWAY_DEVICE_IDS.includes(id) && !seen.has(id)) {
            seen.add(id);
            devs.push(id);
          }
        });
      } else {
        devs = fallbackDevs.slice();
      }
      return { lock_guest_tier3: lockVal, auto_close_devices: devs };
    }
    const pendingDeviceMutations = new Map();
    const MUTATION_GUARD_WINDOW_MS = 4000;
    const MOBILE_DEVICE_DEBOUNCE_MS = 20;
    const MOBILE_CLIENT_ID =
      (typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function')
        ? `mob_${crypto.randomUUID()}`
        : `mob_${Date.now()}_${Math.random().toString(36).slice(2, 10)}`;
    const mobileDeviceControlState = {};
    let mobileLastRevisionSeq = 0;
    let mobilePollInFlight = false;
    let _mobileSyncChannel = null;
    try {
      if (typeof BroadcastChannel !== 'undefined') {
        _mobileSyncChannel = new BroadcastChannel('smarthome_realtime_sync');
        if (typeof _mobileSyncChannel.unref === 'function') _mobileSyncChannel.unref();
        _mobileSyncChannel.onmessage = (ev) => {
          const payload = ev && ev.data ? ev.data : null;
          if (!payload || payload.type !== 'state_changed' || payload.origin === MOBILE_CLIENT_ID) return;
          if (!mobileLoggedIn) return;
          if (payload.snapshot && payload.snapshot.devices) {
            renderState(payload.snapshot);
          }
          pollMobileSecurityAndTimers(true);
        };
      }
    } catch (_) {
      _mobileSyncChannel = null;
    }
    function publishMobileRealtimeSync(snapshot = null) {
      try {
        if (_mobileSyncChannel) {
          _mobileSyncChannel.postMessage({
            type: 'state_changed',
            origin: MOBILE_CLIENT_ID,
            ts: Date.now(),
            snapshot: snapshot && snapshot.devices ? snapshot : null,
          });
        }
      } catch (_) {}
    }
    if (typeof document !== 'undefined' && typeof document.addEventListener === 'function') {
      document.addEventListener('visibilitychange', () => {
        if (document.visibilityState === 'visible' && mobileLoggedIn) {
          pollMobileSecurityAndTimers(true);
        }
      });
    }
    if (typeof window !== 'undefined' && typeof window.addEventListener === 'function') {
      window.addEventListener('focus', () => {
        if (mobileLoggedIn) pollMobileSecurityAndTimers(true);
      });
    }
    if (typeof window !== 'undefined') {
      window.__mobileDeviceControlState = mobileDeviceControlState;
      window.__mobileClientId = MOBILE_CLIENT_ID;
    }
    let mobileHistoryItems = [
      { time: new Date().toLocaleTimeString('vi-VN', { hour: '2-digit', minute: '2-digit' }), event: 'Đồng bộ trạng thái nhà', result: 'Thành công', type: 'device' }
    ];
    let mobileHistoryFilter = 'all';
    let isMobileListening = false;
    let ws = null;
    let mobileGeminiLiveConnected = false;
    function isMobileGeminiLiveReady() {
      return Boolean(mobileLoggedIn && ws && ws.readyState === WebSocket.OPEN && mobileGeminiLiveConnected);
    }
    let mobileMediaStream = null;
    let mobileAudioContext = null;
    let mobileAudioProcessor = null;
    let mobileLoggedIn = false;
    let mobileLoggedInEmail = '';
    let mobileRole = null;
    let mobileTier = null;
    let mobileDisplayName = '';
    let mobilePendingOtpEmail = '';
    let mobileSessionGeneration = 0;
    let mobilePollIntervalId = null;

    function isHttpOk(res) {
      return Boolean(res && (res.ok !== undefined ? res.ok : (res.status !== undefined ? (res.status >= 200 && res.status < 300) : true)));
    }

    function getMobileTierLabel(tier, roleName) {
      const t = Number(tier);
      if (t === 1 || roleName === 'owner') return 'Chủ nhà';
      if (t === 2 || roleName === 'family') return 'Thành viên gia đình';
      if (t === 3 || roleName === 'guest') return 'Khách';
      return 'Thành viên';
    }

    function clearMobileClientTokens() {
      try {
        if (typeof sessionStorage !== 'undefined') {
          sessionStorage.removeItem('mobileLoggedIn');
          sessionStorage.removeItem('mobileLoggedInEmail');
          sessionStorage.removeItem('session_token');
          sessionStorage.removeItem('sh_session_token');
        }
      } catch (_) {}
      try {
        if (typeof localStorage !== 'undefined') {
          localStorage.removeItem('smarthome_auth_session');
          localStorage.removeItem('session_token');
          localStorage.removeItem('sh_session_token');
          localStorage.removeItem('auth3_session');
          localStorage.removeItem('mobileLoggedIn');
          localStorage.removeItem('mobileLoggedInEmail');
        }
      } catch (_) {}
    }

    let _mobileSse = null;
    let _mobileSseConnected = false;
    let _mobileSseReconnectTimer = null;

    function closeMobileSse() {
      _mobileSseConnected = false;
      if (_mobileSseReconnectTimer) {
        clearTimeout(_mobileSseReconnectTimer);
        _mobileSseReconnectTimer = null;
      }
      if (_mobileSse) {
        try { _mobileSse.close(); } catch (_) {}
        _mobileSse = null;
      }
    }

    function clearMobileAuthState() {
      mobileSessionGeneration += 1;
      mobileLoggedIn = false;
      mobileLoggedInEmail = '';
      mobileRole = null;
      mobileTier = null;
      mobileDisplayName = '';
      closeMobileSse();
      if (ws) {
        try { ws.onclose = null; ws.close(); } catch (_) {}
        ws = null;
      }
      clearMobileClientTokens();
    }

    function showMobileActionError(msg, requireLogin = false) {
      ['mobileActionStatus', 'mobileDevicesAuthStatus'].forEach((elId) => {
        const el = document.getElementById(elId);
        if (!el) return;
        if (!msg) {
          el.hidden = true;
          el.innerHTML = '';
          return;
        }
        el.hidden = false;
        el.textContent = '';
        const span = document.createElement('span');
        span.textContent = msg;
        el.appendChild(span);
        if (requireLogin) {
          const btn = document.createElement('button');
          btn.type = 'button';
          btn.className = 'btn primary';
          btn.style.marginLeft = '8px';
          btn.style.padding = '4px 10px';
          btn.style.fontSize = '12px';
          btn.textContent = 'Đăng nhập';
          btn.onclick = () => openMobileLoginGate(true);
          el.appendChild(btn);
        }
      });
    }

    function guardMobileUnauthHash() {
      if (mobileLoggedIn) return;
      try {
        if (window.location && window.location.hash && window.location.hash.length > 1) {
          if (window.history && typeof window.history.replaceState === 'function') {
            window.history.replaceState(null, '', window.location.pathname + window.location.search);
          }
        }
      } catch (_) {}
    }

    function setMobileProtectedShellHidden(isHidden) {
      const main = document.getElementById('mobileMainContent');
      const nav = document.getElementById('mobileBottomNav');
      [main, nav].forEach((el) => {
        if (!el) return;
        if (typeof el.setAttribute === 'function' && typeof el.removeAttribute === 'function') {
          if (isHidden) {
            el.setAttribute('aria-hidden', 'true');
            el.setAttribute('inert', '');
          } else {
            el.removeAttribute('aria-hidden');
            el.removeAttribute('inert');
          }
        }
        el.hidden = !!isHidden;
      });
    }

    function openMobileLoginGate(focusInput = true) {
      const gate = document.getElementById('mobileLoginGate');
      if (gate) gate.hidden = false;
      setMobileProtectedShellHidden(true);
      guardMobileUnauthHash();
      cancelMobileOtpPanel(true);
      if (focusInput) {
        const emailEl = document.getElementById('mobileLoginEmail');
        if (emailEl && typeof emailEl.focus === 'function') {
          try { emailEl.focus(); } catch (_) {}
        }
      }
    }

    function handleMobileUnauthorized(msg) {
      clearMobileAuthState();
      updateMobileAuthUiState(false);
      showMobileActionError(msg || 'Vui lòng đăng nhập để tiếp tục.', true);
      openMobileLoginGate(true);
      const loginMsg = document.getElementById('mobileLoginMsg');
      if (loginMsg && msg) {
        loginMsg.style.color = 'var(--danger)';
        loginMsg.textContent = msg;
      }
    }

    let mobileOtpCooldownTimer = null;

    function startMobileOtpCooldown(seconds) {
      const sendBtn = document.getElementById('btnMobileSendOtp');
      let remaining = Math.max(1, parseInt(seconds || 60, 10) || 60);
      if (mobileOtpCooldownTimer) clearInterval(mobileOtpCooldownTimer);
      if (!sendBtn) return;
      sendBtn.disabled = true;
      sendBtn.textContent = `Gửi lại (${remaining}s)`;
      mobileOtpCooldownTimer = setInterval(() => {
        remaining -= 1;
        if (remaining <= 0) {
          clearInterval(mobileOtpCooldownTimer);
          mobileOtpCooldownTimer = null;
          sendBtn.disabled = false;
          sendBtn.textContent = 'Gửi lại mã OTP';
        } else {
          sendBtn.textContent = `Gửi lại (${remaining}s)`;
        }
      }, 1000);
    }

    function showMobileOtpPanel(email, initialMsg = '') {
      mobilePendingOtpEmail = email || '';
      const loginForm = document.getElementById('mobileLoginForm');
      const regForm = document.getElementById('mobileRegisterForm');
      const forgotPanel = document.getElementById('mobileForgotPasswordPanel');
      const otpPanel = document.getElementById('mobileOtpPanel');
      const otpInput = document.getElementById('mobileOtpInput');
      const otpStatus = document.getElementById('mobileOtpStatus');
      if (loginForm) loginForm.style.display = 'none';
      if (regForm) regForm.style.display = 'none';
      if (forgotPanel) forgotPanel.style.display = 'none';
      if (otpPanel) {
        otpPanel.hidden = false;
        otpPanel.style.display = 'grid';
      }
      if (otpInput) {
        otpInput.value = '';
        if (typeof otpInput.focus === 'function') {
          try { otpInput.focus(); } catch (_) {}
        }
      }
      if (otpStatus) {
        otpStatus.style.color = initialMsg ? 'var(--accent)' : 'var(--muted)';
        otpStatus.textContent = initialMsg || 'Đang gửi mã OTP tới Gmail Chủ nhà...';
      }
    }

    function cancelMobileOtpPanel(keepMsg = false) {
      mobilePendingOtpEmail = '';
      if (mobileOtpCooldownTimer) {
        clearInterval(mobileOtpCooldownTimer);
        mobileOtpCooldownTimer = null;
      }
      const sendBtn = document.getElementById('btnMobileSendOtp');
      if (sendBtn) {
        sendBtn.disabled = false;
        sendBtn.textContent = 'Gửi lại mã OTP';
      }
      const loginForm = document.getElementById('mobileLoginForm');
      const otpPanel = document.getElementById('mobileOtpPanel');
      const otpInput = document.getElementById('mobileOtpInput');
      const otpStatus = document.getElementById('mobileOtpStatus');
      if (otpPanel) {
        otpPanel.hidden = true;
        otpPanel.style.display = 'none';
      }
      if (loginForm) loginForm.style.display = 'grid';
      if (otpInput) otpInput.value = '';
      if (otpStatus && !keepMsg) otpStatus.textContent = '';
    }

    async function sendMobileLayer2Otp() {
      const statusEl = document.getElementById('mobileOtpStatus');
      const sendBtn = document.getElementById('btnMobileSendOtp');
      const email = (mobilePendingOtpEmail || (document.getElementById('mobileLoginEmail') || {}).value || '').trim();
      if (!email) {
        if (statusEl) {
          statusEl.style.color = 'var(--danger)';
          statusEl.textContent = 'Thiếu email tài khoản để gửi OTP.';
        }
        return;
      }
      if (sendBtn) { sendBtn.disabled = true; sendBtn.textContent = 'Đang gửi OTP...'; }
      try {
        const res = await fetch('/api/auth3/layer2_send_otp', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ email, source: 'Mobile App' }),
        });
        const data = await res.json().catch(() => ({}));
        if (isHttpOk(res) && data.ok) {
          if (statusEl) {
            statusEl.style.color = 'var(--accent)';
            statusEl.textContent = data.message || (
              data.masked_email
                ? ('Đã gửi mã OTP 6 số tới ' + data.masked_email + ', hiệu lực 5 phút')
                : 'Đã gửi mã OTP 6 số tới Gmail Chủ nhà, hiệu lực 5 phút'
            );
          }
          const cooldownSec = Number(data.cooldown_remaining_seconds ?? data.retry_after_seconds ?? 60);
          if (cooldownSec > 0) {
            startMobileOtpCooldown(cooldownSec);
          } else if (sendBtn) {
            sendBtn.disabled = false;
            sendBtn.textContent = 'Gửi lại mã OTP';
          }
        } else {
          if (statusEl) {
            statusEl.style.color = 'var(--danger)';
            statusEl.textContent = data.error || data.message || 'Không gửi được mã OTP Gmail.';
          }
          const retrySec = Number(data.cooldown_remaining_seconds ?? data.retry_after_seconds ?? 0);
          if (res.status === 429 && retrySec > 0) {
            startMobileOtpCooldown(retrySec);
          } else if (sendBtn) {
            sendBtn.disabled = false;
            sendBtn.textContent = 'Gửi lại mã OTP';
          }
        }
      } catch (_) {
        if (statusEl) {
          statusEl.style.color = 'var(--danger)';
          statusEl.textContent = 'Lỗi kết nối máy chủ khi gửi OTP.';
        }
        if (sendBtn) { sendBtn.disabled = false; sendBtn.textContent = 'Gửi lại mã OTP'; }
      }
    }

    async function verifyMobileLayer2Otp() {
      const otpInput = document.getElementById('mobileOtpInput');
      const statusEl = document.getElementById('mobileOtpStatus');
      const verifyBtn = document.getElementById('btnMobileVerifyOtp');
      const email = (mobilePendingOtpEmail || (document.getElementById('mobileLoginEmail') || {}).value || '').trim();
      const otpCode = (otpInput ? otpInput.value : '').trim();
      if (!email) {
        if (statusEl) { statusEl.style.color = 'var(--danger)'; statusEl.textContent = 'Vui lòng đăng nhập lại Bước 1.'; }
        return;
      }
      if (!/^\d{6}$/.test(otpCode)) {
        if (statusEl) { statusEl.style.color = 'var(--danger)'; statusEl.textContent = 'Vui lòng nhập đúng 6 chữ số OTP.'; }
        return;
      }
      if (verifyBtn) { verifyBtn.disabled = true; verifyBtn.textContent = 'Đang xác nhận...'; }
      try {
        const res = await fetch('/api/auth3/layer2_verify_otp', {
          method: 'POST',
          credentials: 'same-origin',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ email, otp_code: otpCode, purpose: 'layer2_login', source: 'Mobile App' }),
        });
        const data = await res.json().catch(() => ({}));
        if (isHttpOk(res) && data.ok && data.session_token) {
          const acct = data.account || {};
          mobileSessionGeneration += 1;
          mobilePendingOtpEmail = '';
          if (typeof sessionStorage !== 'undefined' && data.session_token) {
            sessionStorage.setItem('session_token', data.session_token);
          }
          try {
            if (typeof localStorage !== 'undefined' && data.session_token) {
              localStorage.setItem('session_token', data.session_token);
            }
          } catch (_) {}
          const verified = await fetchServerSessionRole({
            authenticated: true,
            email: acct.email || email,
            display_name: acct.display_name || '',
            tier: Number(data.tier || acct.tier || 1),
            role: Number(data.tier || acct.tier || 1) === 1 ? 'owner' : 'member',
          });
          if (!verified) {
            if (statusEl) {
              statusEl.style.color = 'var(--danger)';
              statusEl.textContent = 'Không thể xác minh phiên đăng nhập từ máy chủ.';
            }
          } else {
            cancelMobileOtpPanel(true);
            if (statusEl) statusEl.textContent = '';
          }
        } else {
          const retryAfter = res.headers && res.headers.get ? res.headers.get('Retry-After') : '';
          const lockoutHint = res.status === 429 && retryAfter ? ` (Thử lại sau ${retryAfter}s)` : '';
          if (statusEl) {
            statusEl.style.color = 'var(--danger)';
            statusEl.textContent = (data.error || data.message || 'Mã OTP không đúng hoặc đã hết hạn.') + lockoutHint;
          }
        }
      } catch (_) {
        if (statusEl) {
          statusEl.style.color = 'var(--danger)';
          statusEl.textContent = 'Lỗi kết nối máy chủ khi xác nhận OTP.';
        }
      }
      if (verifyBtn) { verifyBtn.disabled = false; verifyBtn.textContent = 'Xác nhận OTP & Đăng nhập'; }
    }

    async function fetchServerSessionRole(fallbackAuth = null) {
      const reqGen = mobileSessionGeneration;
      let res = null;
      try {
        res = await fetch('/api/session/role', { method: 'GET', credentials: 'include' });
        if (res && res.status === 405) {
          res = await fetch('/api/session/role', {
            method: 'POST',
            credentials: 'include',
            headers: { 'Content-Type': 'application/json' },
            body: '{}',
          });
        }
      } catch (_) {
        res = null;
      }
      if (reqGen !== mobileSessionGeneration) return mobileLoggedIn;
      let data = null;
      if (res) {
        try { data = await res.json(); } catch (_) { data = null; }
      }
      if (reqGen !== mobileSessionGeneration) return mobileLoggedIn;

      const explicitUnauthorized = Boolean(
        res && (res.status === 401 || res.status === 403 || (data && data.authenticated === false))
      );
      if (explicitUnauthorized) {
        clearMobileAuthState();
        updateMobileAuthUiState(false);
        const main = document.getElementById('mobileMainContent');
        const nav = document.getElementById('mobileBottomNav');
        const gate = document.getElementById('mobileLoginGate');
        if (main) main.hidden = true;
        if (nav) nav.hidden = true;
        if (gate) gate.hidden = false;
        return false;
      }

      if (isHttpOk(res) && data && data.authenticated === true) {
        const tierNum = Number(data.tier) || (data.role === 'owner' ? 1 : data.role === 'family' ? 2 : data.role === 'guest' ? 3 : null);
        mobileLoggedIn = true;
        mobileLoggedInEmail = String(data.email || '');
        mobileDisplayName = String(data.display_name || '');
        mobileRole = data.role || (tierNum === 1 ? 'owner' : tierNum === 2 ? 'family' : tierNum === 3 ? 'guest' : null);
        mobileTier = tierNum;
        try {
          if (typeof sessionStorage !== 'undefined') {
            sessionStorage.setItem('mobileLoggedIn', '1');
            if (mobileLoggedInEmail) sessionStorage.setItem('mobileLoggedInEmail', mobileLoggedInEmail);
          }
        } catch (_) {}
        showMobileActionError('');
        showMobileMainContent();
        return true;
      }

      if (fallbackAuth && fallbackAuth.authenticated === true && !explicitUnauthorized) {
        mobileLoggedIn = true;
        mobileLoggedInEmail = String(fallbackAuth.email || '');
        mobileDisplayName = String(fallbackAuth.display_name || '');
        mobileTier = Number(fallbackAuth.tier) || null;
        mobileRole = fallbackAuth.role || (mobileTier === 1 ? 'owner' : mobileTier === 2 ? 'family' : mobileTier === 3 ? 'guest' : null);
        showMobileActionError('');
        showMobileMainContent();
        return true;
      }

      clearMobileAuthState();
      updateMobileAuthUiState(false);
      setMobileProtectedShellHidden(true);
      guardMobileUnauthHash();
      const gate = document.getElementById('mobileLoginGate');
      if (gate) gate.hidden = false;
      return false;
    }

    /* ═══════════════════════════════════════════
       LOGIN GATE
       ═══════════════════════════════════════════ */
    async function submitMobileLogin(e) {
      if (e) e.preventDefault();
      const emailEl = document.getElementById('mobileLoginEmail');
      const passEl = document.getElementById('mobileLoginPassword');
      const msgEl = document.getElementById('mobileLoginMsg');
      const btnEl = document.getElementById('mobileLoginBtn');
      const email = (emailEl ? emailEl.value : '').trim();
      const password = (passEl ? passEl.value : '').trim();
      if (!email || !password) {
        if (msgEl) { msgEl.style.color = 'var(--danger)'; msgEl.textContent = 'Vui lòng nhập email và mật khẩu.'; }
        return;
      }
      if (msgEl) { msgEl.style.color = 'var(--muted)'; msgEl.textContent = ''; }
      if (btnEl) { btnEl.disabled = true; btnEl.textContent = 'Đang đăng nhập...'; }
      try {
        const res = await fetch('/api/auth3/layer1_login', {
          method: 'POST',
          credentials: 'same-origin',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ email, password, login_method: 'password', source: 'Mobile App', send_gmail: false }),
        });
        const data = await res.json().catch(() => ({}));
        if (res.status === 429) {
          const retryAfter = res.headers && res.headers.get ? res.headers.get('Retry-After') : '';
          const waitTxt = retryAfter ? ` (Thử lại sau ${retryAfter}s)` : '';
          if (msgEl) {
            msgEl.style.color = 'var(--danger)';
            msgEl.textContent = (data.error || data.message || 'Tài khoản tạm thời bị khóa do nhập sai nhiều lần.') + waitTxt;
          }
        } else if (!isHttpOk(res) || !data.ok) {
          if (msgEl) {
            msgEl.style.color = 'var(--danger)';
            msgEl.textContent = data.error || data.message || 'Sai email hoặc mật khẩu.';
          }
        } else if (data.otp_required === true) {
          mobileLoggedIn = false;
          mobileRole = null;
          mobileTier = null;
          const targetEmail = (data.account && data.account.email) || email;
          const sentNotice = data.otp_sent === true
            ? (
                data.message || (
                  data.masked_email
                    ? ('Đã gửi mã OTP 6 số tới ' + data.masked_email + ', hiệu lực 5 phút')
                    : 'Đã gửi mã OTP 6 số tới Gmail Chủ nhà, hiệu lực 5 phút'
                )
              )
            : '';
          showMobileOtpPanel(targetEmail, sentNotice);
          if (data.otp_sent === true) {
            const firstCd = Number(data.cooldown_remaining_seconds ?? 60);
            if (firstCd > 0) startMobileOtpCooldown(firstCd);
          } else {
            await sendMobileLayer2Otp();
          }
        } else {
          const acct = data.account || {};
          const resolvedEmail = acct.email || email;
          const resolvedTier = Number(data.tier || acct.tier || 0) || null;
          mobileSessionGeneration += 1;
          if (typeof sessionStorage !== 'undefined') {
            sessionStorage.setItem('mobileLoggedIn', '1');
            sessionStorage.setItem('mobileLoggedInEmail', resolvedEmail);
            if (data.session_token) sessionStorage.setItem('session_token', data.session_token);
          }
          try {
            if (typeof localStorage !== 'undefined' && data.session_token) {
              localStorage.setItem('session_token', data.session_token);
            }
          } catch (_) {}
          await fetchServerSessionRole({
            authenticated: true,
            email: resolvedEmail,
            display_name: acct.display_name || '',
            tier: resolvedTier,
            role: resolvedTier === 1 ? 'owner' : resolvedTier === 2 ? 'family' : resolvedTier === 3 ? 'guest' : null,
          });
        }
      } catch (err) {
        if (msgEl) { msgEl.style.color = 'var(--danger)'; msgEl.textContent = 'Lỗi kết nối server.'; }
      }
      if (btnEl) { btnEl.disabled = false; btnEl.textContent = 'Đăng nhập'; }
    }

    function togglePasswordVisibility(inputId, btn) {
      const input = document.getElementById(inputId);
      if (!input) return;
      const showPassword = input.type === 'password';
      input.type = showPassword ? 'text' : 'password';
      if (btn) {
        const targetSymbol = showPassword ? '#i-eye-off' : '#i-eye';
        if (typeof btn.setAttribute === 'function') {
          btn.setAttribute('aria-label', showPassword ? 'Ẩn mật khẩu' : 'Hiện mật khẩu');
        }
        const useEl = typeof btn.querySelector === 'function' ? btn.querySelector('use') : null;
        if (useEl) {
          useEl.setAttribute('href', targetSymbol);
          useEl.setAttribute('xlink:href', targetSymbol);
        } else if (typeof btn.innerHTML !== 'undefined') {
          btn.innerHTML = `<svg class="icon" style="width:18px;height:18px;" aria-hidden="true"><use href="${targetSymbol}"></use></svg>`;
        }
      }
    }

    function switchMobileLoginTab(tab) {
      const loginForm = document.getElementById('mobileLoginForm');
      const regForm = document.getElementById('mobileRegisterForm');
      const otpPanel = document.getElementById('mobileOtpPanel');
      const forgotPanel = document.getElementById('mobileForgotPasswordPanel');
      const btnLogin = document.getElementById('btnMobileTabLogin');
      const btnReg = document.getElementById('btnMobileTabRegister');
      if (otpPanel) { otpPanel.hidden = true; otpPanel.style.display = 'none'; }
      if (forgotPanel) forgotPanel.style.display = 'none';
      if (tab === 'login') {
        if (loginForm) loginForm.style.display = 'grid';
        if (regForm) regForm.style.display = 'none';
        if (btnLogin) btnLogin.className = 'btn primary';
        if (btnReg) btnReg.className = 'btn secondary';
      } else {
        if (loginForm) loginForm.style.display = 'none';
        if (regForm) regForm.style.display = 'grid';
        if (btnLogin) btnLogin.className = 'btn secondary';
        if (btnReg) btnReg.className = 'btn primary';
      }
    }

    function onMobileRegTierChange() {
      const tierEl = document.getElementById('mobileRegTier');
      const helperEl = document.getElementById('mobileRegisterHelper');
      if (!tierEl || !helperEl) return;
      const t = parseInt(tierEl.value || '2', 10);
      if (t === 1) {
        helperEl.textContent = 'Tài khoản Chủ nhà dùng email quản trị đã cấu hình và cần xác thực OTP khi đăng nhập.';
      } else {
        helperEl.textContent = 'Tài khoản mới đăng ký cần chờ Chủ nhà phê duyệt cấp quyền trước khi đăng nhập.';
      }
    }

    async function submitMobileRegister(e) {
      if (e) e.preventDefault();
      const tierEl = document.getElementById('mobileRegTier');
      const nameEl = document.getElementById('mobileRegName');
      const emailEl = document.getElementById('mobileRegEmail');
      const pwEl = document.getElementById('mobileRegPassword');
      const pwConfirmEl = document.getElementById('mobileRegConfirmPassword');
      const msgEl = document.getElementById('mobileRegMsg');
      const btnEl = document.getElementById('mobileRegisterBtn');

      const tier = tierEl ? parseInt(tierEl.value || '2', 10) : 2;
      const displayName = nameEl ? nameEl.value.trim() : 'Thành viên mới';
      const email = emailEl ? emailEl.value.trim() : '';
      const password = pwEl ? pwEl.value : '';
      const confirmPassword = pwConfirmEl ? pwConfirmEl.value : '';

      const strictEmailRe = /^[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+$/;
      if (!email || !strictEmailRe.test(email)) {
        if (msgEl) {
          msgEl.style.color = 'var(--danger)';
          msgEl.textContent = 'Vui lòng nhập địa chỉ Email hợp lệ!';
        }
        return;
      }
      if (!password || password.length < 6) {
        if (msgEl) {
          msgEl.style.color = 'var(--danger)';
          msgEl.textContent = 'Mật khẩu phải có từ 6 ký tự trở lên!';
        }
        return;
      }
      if (!confirmPassword) {
        if (msgEl) {
          msgEl.style.color = 'var(--danger)';
          msgEl.textContent = 'Vui lòng nhập đầy đủ email và cả 2 ô mật khẩu.';
        }
        return;
      }
      if (password !== confirmPassword) {
        if (msgEl) {
          msgEl.style.color = 'var(--danger)';
          msgEl.textContent = 'Hai ô mật khẩu không khớp nhau! Vui lòng nhập giống nhau 100%.';
        }
        return;
      }

      if (btnEl) { btnEl.disabled = true; btnEl.textContent = 'Đang xử lý...'; }
      try {
        const params = typeof window !== 'undefined' && window.location && window.location.search ? new URLSearchParams(window.location.search) : null;
        const inviteToken = params ? (params.get('invite_token') || params.get('token') || params.get('invite') || '').trim() : '';
        const reqBody = {
          email,
          display_name: displayName,
          target_tier: tier,
          password,
          confirm_password: confirmPassword,
        };
        if (inviteToken) reqBody.invite_token = inviteToken;
        const res = await fetch('/api/auth3/register_or_set_password', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(reqBody),
        });
        const data = await res.json();
        if (isHttpOk(res) && data.ok) {
          const hasActiveSession = Boolean(data.session_token && data.permission_active !== false);
          if (hasActiveSession) {
            const acct = data.account || {};
            const resolvedEmail = acct.email || email;
            const resolvedTier = Number(data.tier || acct.tier || tier || 2);
            mobileSessionGeneration += 1;
            mobileLoggedIn = true;
            mobileLoggedInEmail = resolvedEmail;
            mobileDisplayName = acct.display_name || name || '';
            mobileTier = resolvedTier;
            mobileRole = resolvedTier === 1 ? 'owner' : resolvedTier === 2 ? 'family' : 'guest';
            if (typeof sessionStorage !== 'undefined') {
              sessionStorage.setItem('mobileLoggedIn', '1');
              sessionStorage.setItem('mobileLoggedInEmail', resolvedEmail);
              sessionStorage.setItem('session_token', data.session_token);
            }
            if (typeof localStorage !== 'undefined') {
              localStorage.setItem('session_token', data.session_token);
            }
            if (msgEl) {
              msgEl.style.color = 'var(--accent)';
              msgEl.textContent = data.message || 'Đặt mật khẩu thành công!';
            }
            setTimeout(showMobileMainContent, 500);
          } else {
            clearMobileAuthState();
            updateMobileAuthUiState(false);
            if (msgEl) {
              msgEl.style.color = 'var(--muted)';
              msgEl.textContent = data.message || 'Đã tạo tài khoản. Chờ chủ nhà cấp quyền trước khi đăng nhập.';
            }
          }
        } else {
          if (msgEl) {
            msgEl.style.color = 'var(--danger)';
            msgEl.textContent = data.error || 'Không lưu được mật khẩu.';
          }
        }
      } catch (err) {
        if (msgEl) {
          msgEl.style.color = 'var(--danger)';
          msgEl.textContent = 'Lỗi kết nối máy chủ.';
        }
      }
      if (btnEl) { btnEl.disabled = false; btnEl.textContent = 'Đăng ký tài khoản'; }
    }

    async function submitMobileChangePassword(e) {
      if (e) e.preventDefault();
      const emailEl = document.getElementById('mobileChangeEmail');
      const pw1El = document.getElementById('mobileChangeNewPassword');
      const pw2El = document.getElementById('mobileChangeConfirmPassword');
      const msgEl = document.getElementById('mobileChangePasswordMsg');
      const btnEl = document.getElementById('mobileChangePasswordBtn');

      const email = (emailEl ? emailEl.value : '').trim();
      const pw1 = pw1El ? pw1El.value : '';
      const pw2 = pw2El ? pw2El.value : '';

      if (!email || !pw1 || !pw2) {
        if (msgEl) {
          msgEl.style.color = 'var(--danger)';
          msgEl.textContent = 'Vui lòng nhập email và cả 2 ô mật khẩu.';
        }
        return;
      }
      if (pw1 !== pw2) {
        if (msgEl) {
          msgEl.style.color = 'var(--danger)';
          msgEl.textContent = 'Hai ô mật khẩu không khớp nhau!';
        }
        return;
      }

      if (btnEl) { btnEl.disabled = true; btnEl.textContent = 'Đang đổi mật khẩu...'; }
      try {
        const res = await fetch('/api/auth3/register_or_set_password', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            email,
            password: pw1,
            confirm_password: pw2,
          }),
        });
        const data = await res.json();
        if (data.ok) {
          if (msgEl) {
            msgEl.style.color = 'var(--accent)';
            msgEl.textContent = 'Đổi mật khẩu thành công!';
          }
        } else {
          if (msgEl) {
            msgEl.style.color = 'var(--danger)';
            msgEl.textContent = data.error || 'Không đổi được mật khẩu.';
          }
        }
      } catch (err) {
        if (msgEl) {
          msgEl.style.color = 'var(--danger)';
          msgEl.textContent = 'Lỗi kết nối máy chủ.';
        }
      }
      if (btnEl) { btnEl.disabled = false; btnEl.textContent = 'Xác nhận đổi mật khẩu'; }
    }

    let forgotEmail = '';
    let forgotOtpCountdownTimer = null;
    let voiceSheetTimer = null;
    let voiceSheetSec = 0;
    let voiceSheetStream = null;
    let voiceSheetAnimFrame = null;
    let qrCameraStream = null;

    let latestMobileBoardHealth = null;
    let mobileLastOfflineResyncCount = 0;

    function ensureMobileOfflineStyles() {
      if (typeof document === 'undefined' || !document.head) return;
      if (document.getElementById('sh-mobile-offline-style')) return;
      const st = document.createElement('style');
      st.id = 'sh-mobile-offline-style';
      st.textContent = `
        .dev-row.board-offline { border-color: rgba(180, 35, 24, 0.35); background: var(--danger-soft, #fef2f2); cursor: not-allowed; }
        .dev-row.board-offline .switch { opacity: 0.45; }
        .dev-name-row { display: flex; align-items: center; gap: 6px; flex-wrap: wrap; }
        .device-offline-badge { display: inline-flex; align-items: center; padding: 1px 6px; border-radius: 999px; font-size: 10px; font-weight: 600; line-height: 1.4; background: var(--danger-soft, #fef2f2); color: var(--danger, #b42318); border: 1px solid rgba(180, 35, 24, 0.32); white-space: nowrap; }
        .device-last-seen { font-size: 10px; line-height: 1.35; color: var(--muted, #55676d); margin-top: 2px; }
      `;
      document.head.appendChild(st);
    }

    function isMobileBoardOffline(dev, boardHealth = latestMobileBoardHealth) {
      if (dev && dev.board_online === false) return true;
      if (boardHealth && boardHealth.online === false) return true;
      return false;
    }

    function getMobileLastSeenVi(dev, boardHealth = latestMobileBoardHealth) {
      return String(
        (dev && dev.last_seen_vi) ||
        (boardHealth && boardHealth.last_seen_vi) ||
        ''
      ).trim();
    }

    function formatMobileBoardOfflineWarning(dev, boardHealth = latestMobileBoardHealth) {
      const devName = (dev && dev.name) || 'Thiết bị';
      const lastSeen = getMobileLastSeenVi(dev, boardHealth);
      return lastSeen
        ? `${devName} hiện đang mất kết nối (lần cuối: ${lastSeen}), chưa thể điều khiển lúc này.`
        : `${devName} hiện đang mất kết nối, chưa thể điều khiển lúc này.`;
    }

    function updateMobileAuthUiState(serverConnected = true, boardHealth = latestMobileBoardHealth) {
      const isAuthed = Boolean(mobileLoggedIn);
      const isOwner = isAuthed && Number(mobileTier) === 1;
      const isBoardOffline = Boolean(boardHealth && boardHealth.online === false);
      const isEffectiveOffline = !isAuthed || !serverConnected || isBoardOffline;
      const badgeIds = ['espBadge', 'mobileDevicesConnBadge', 'mobileVoiceConnBadge', 'mobileAccountConnBadge'];
      badgeIds.forEach((bId) => {
        const el = document.getElementById(bId);
        if (!el) return;
        const label = !isAuthed
          ? 'Chưa đăng nhập'
          : !serverConnected
            ? 'Mất kết nối'
            : isBoardOffline
              ? 'Mạch mất kết nối'
              : 'Đã kết nối';
        el.innerHTML = `<span class="dot"></span>${label}`;
        if (el.classList) {
          if (typeof el.classList.toggle === 'function') {
            el.classList.toggle('offline', isEffectiveOffline);
          } else if (isEffectiveOffline) {
            if (typeof el.classList.add === 'function') el.classList.add('offline');
          } else if (typeof el.classList.remove === 'function') {
            el.classList.remove('offline');
          }
        }
      });

      const voiceBadge = document.getElementById('voiceStateBadge');
      if (voiceBadge && (!isAuthed || voiceBadge.textContent === 'Chưa đăng nhập')) {
        voiceBadge.textContent = isAuthed ? 'Sẵn sàng' : 'Chưa đăng nhập';
      }

      if (typeof document !== 'undefined' && typeof document.querySelectorAll === 'function') {
        document.querySelectorAll('[data-owner-only="true"]').forEach((el) => {
          el.hidden = !isOwner;
        });
      }

      const btnLogout = document.getElementById('mobileBtnLogout');
      const btnOpenLogin = document.getElementById('mobileBtnOpenLogin');
      if (btnLogout) btnLogout.hidden = !isAuthed;
      if (btnOpenLogin) btnOpenLogin.hidden = isAuthed;

      if (!isAuthed) {
        updateAccountProfile('Chưa đăng nhập', '', '—');
      }
    }

    function showMobileMainContent() {
      const gate = document.getElementById('mobileLoginGate');
      if (gate) gate.hidden = true;
      setMobileProtectedShellHidden(false);
      switchMobileTab('home');
      const roleLabel = mobileLoggedIn ? getMobileTierLabel(mobileTier, mobileRole) : 'Chưa đăng nhập';
      const durLabel = !mobileLoggedIn ? '—' : (Number(mobileTier) === 1 ? 'Không giới hạn' : (Number(mobileTier) === 3 ? 'Tạm thời' : 'Theo quyền tài khoản'));
      updateAccountProfile(roleLabel, mobileLoggedIn ? mobileLoggedInEmail : '', durLabel);
      updateMobileAuthUiState(mobileLoggedIn);
      initMobileApp();
    }

    function checkMobileSession() {
      // Fail-closed: derive authentication, role, tier exclusively from server /api/session/role
      setMobileProtectedShellHidden(true);
      guardMobileUnauthHash();
      updateMobileAuthUiState(false);
      return fetchServerSessionRole();
    }

    function isMobileLoginGateActive() {
      const gate = document.getElementById('mobileLoginGate');
      const main = document.getElementById('mobileMainContent');
      return Boolean((gate && !gate.hidden) || (main && main.hidden));
    }

    function switchMobileTab(tabKey, tabBtn = null) {
      if (!mobileLoggedIn && isMobileLoginGateActive()) {
        openMobileLoginGate(false);
        return;
      }
      const tabs = ['home', 'devices', 'voice', 'account'];
      tabs.forEach(t => {
        const view = document.getElementById(`tabView${t.charAt(0).toUpperCase() + t.slice(1)}`);
        if (view) view.hidden = (t !== tabKey);
      });
      document.querySelectorAll('.bottom-nav .nav-tab').forEach(b => {
        if (b.getAttribute('data-tab') === tabKey || (tabBtn && b === tabBtn)) {
          b.classList.add('active');
        } else {
          b.classList.remove('active');
        }
      });
    }

    function scrollToSection(id, startMic = false, tabEl = null) {
      if (!mobileLoggedIn && isMobileLoginGateActive()) {
        openMobileLoginGate(false);
        return;
      }
      if (id === 'secHome') {
        switchMobileTab('home', tabEl);
      } else if (id === 'secDevices' || id === 'secSchedule') {
        switchMobileTab('devices', tabEl);
      } else if (id === 'secVoice') {
        switchMobileTab('voice', tabEl);
        if (startMic) {
          openVoiceBottomSheet();
        }
      } else if (id === 'secAuth' || id === 'secHistory') {
        switchMobileTab('account', tabEl);
      } else {
        const el = document.getElementById(id);
        if (el && typeof el.scrollIntoView === 'function') {
          el.scrollIntoView({ behavior: 'smooth', block: 'start' });
        }
      }
    }

    function updateAccountProfile(role, email, duration) {
      const roleEl = document.getElementById('mobileProfileRole');
      const emailEl = document.getElementById('mobileProfileEmail');
      const durEl = document.getElementById('mobileProfileDuration');
      const actorBadge = document.getElementById('mobileActorBadge');
      const regNameEl = document.getElementById('mobileVoiceRegName');
      const safeRole = role || 'Chưa đăng nhập';
      if (roleEl) roleEl.textContent = safeRole;
      if (actorBadge) actorBadge.textContent = safeRole;
      if (regNameEl) regNameEl.textContent = safeRole;
      if (emailEl) {
        if (!email) {
          emailEl.textContent = '—';
        } else {
          const parts = email.split('@');
          if (parts.length === 2 && parts[0].length > 1) {
            emailEl.textContent = `${parts[0][0]}***@${parts[1]}`;
          } else {
            emailEl.textContent = email;
          }
        }
      }
      if (durEl) durEl.textContent = duration || '—';
    }

    function toggleDetailsSection(id) {
      const el = document.getElementById(id);
      if (!el) return;
      el.open = true;
      if (typeof el.scrollIntoView === 'function') {
        el.scrollIntoView({ behavior: 'smooth', block: 'start' });
      }
    }

    function submitMobileLogout() {
      clearMobileAuthState();
      if (mobilePollIntervalId) {
        clearInterval(mobilePollIntervalId);
        mobilePollIntervalId = null;
      }
      _mobileAppInited = false;
      if (typeof sessionStorage !== 'undefined') {
        sessionStorage.clear();
      }
      try {
        if (typeof window !== 'undefined' && typeof window.fetch === 'function' && window.location && window.location.host) {
          Promise.resolve(window.fetch('/api/auth/logout', { method: 'POST', credentials: 'include' })).catch(() => {});
        }
      } catch (_) {}
      try {
        document.cookie = 'smarthome_session=; expires=Thu, 01 Jan 1970 00:00:00 UTC; path=/;';
        document.cookie = 'session_token=; expires=Thu, 01 Jan 1970 00:00:00 UTC; path=/;';
        document.cookie = 'sh_session_token=; expires=Thu, 01 Jan 1970 00:00:00 UTC; path=/;';
        document.cookie = 'mobileLoggedIn=; expires=Thu, 01 Jan 1970 00:00:00 UTC; path=/;';
        document.cookie = 'mobileLoggedInEmail=; expires=Thu, 01 Jan 1970 00:00:00 UTC; path=/;';
      } catch (_) {}

      // Reset login & OTP fields and messages
      const emailInput = document.getElementById('mobileLoginEmail');
      const passInput = document.getElementById('mobileLoginPassword');
      if (emailInput) emailInput.value = '';
      if (passInput) passInput.value = '';
      const loginMsg = document.getElementById('mobileLoginMsg');
      if (loginMsg) loginMsg.textContent = '';
      cancelMobileOtpPanel();

      // Reset register form fields
      const regName = document.getElementById('mobileRegName');
      const regEmail = document.getElementById('mobileRegEmail');
      const regPass = document.getElementById('mobileRegPassword');
      const regConf = document.getElementById('mobileRegConfirmPassword');
      if (regName) regName.value = '';
      if (regEmail) regEmail.value = '';
      if (regPass) regPass.value = '';
      if (regConf) regConf.value = '';

      // Reset forgot fields
      const forgotEmailInput = document.getElementById('mobileForgotEmail');
      const forgotOtp = document.getElementById('mobileForgotOtp');
      const forgotPass = document.getElementById('mobileForgotNewPassword');
      const forgotConf = document.getElementById('mobileForgotConfirmPassword');
      if (forgotEmailInput) forgotEmailInput.value = '';
      if (forgotOtp) forgotOtp.value = '';
      if (forgotPass) forgotPass.value = '';
      if (forgotConf) forgotConf.value = '';

      showMobileActionError('');
      updateMobileAuthUiState(false);

      const gate = document.getElementById('mobileLoginGate');
      setMobileProtectedShellHidden(true);
      guardMobileUnauthHash();
      if (gate) gate.hidden = false;
    }

    /* ═══════════════════════════════════════════
       M3: QUÊN MẬT KHẨU & GMAIL OTP (3 BƯỚC)
       ═══════════════════════════════════════════ */
    function clearMobileLoginErrors() {
      ['mobileLoginMsg', 'mobileOtpStatus'].forEach((elId) => {
        const el = document.getElementById(elId);
        if (!el) return;
        el.textContent = '';
        el.style.color = '';
      });
      showMobileActionError('');
    }

    function openForgotPassword() {
      clearMobileLoginErrors();
      const loginForm = document.getElementById('mobileLoginForm');
      const regForm = document.getElementById('mobileRegisterForm');
      const otpPanel = document.getElementById('mobileOtpPanel');
      const forgotPanel = document.getElementById('mobileForgotPasswordPanel');
      const stepEmail = document.getElementById('mobileForgotStepEmail');
      const stepOtp = document.getElementById('mobileForgotStepOtp');
      const stepReset = document.getElementById('mobileForgotStepReset');
      const stepLabel = document.getElementById('mobileForgotStepLabel');
      const stepDesc = document.getElementById('mobileForgotStepDesc');
      const emailMsg = document.getElementById('mobileForgotEmailMsg');
      const otpMsg = document.getElementById('mobileForgotOtpMsg');
      const resetMsg = document.getElementById('mobileForgotResetMsg');

      if (loginForm) loginForm.style.display = 'none';
      if (regForm) regForm.style.display = 'none';
      if (otpPanel) { otpPanel.hidden = true; otpPanel.style.display = 'none'; }
      if (forgotPanel) forgotPanel.style.display = 'block';
      if (stepEmail) stepEmail.style.display = 'grid';
      if (stepOtp) stepOtp.style.display = 'none';
      if (stepReset) stepReset.style.display = 'none';
      if (stepLabel) stepLabel.textContent = 'Bước 1/3';
      if (stepDesc) stepDesc.textContent = 'Nhập email để nhận mã xác nhận Gmail OTP.';
      if (emailMsg) emailMsg.textContent = '';
      if (otpMsg) otpMsg.textContent = '';
      if (resetMsg) resetMsg.textContent = '';
    }

    function closeForgotPassword() {
      clearMobileLoginErrors();
      const loginForm = document.getElementById('mobileLoginForm');
      const forgotPanel = document.getElementById('mobileForgotPasswordPanel');
      if (forgotPanel) forgotPanel.style.display = 'none';
      if (loginForm) loginForm.style.display = 'grid';
      if (forgotOtpCountdownTimer) {
        clearInterval(forgotOtpCountdownTimer);
        forgotOtpCountdownTimer = null;
      }
    }

    function forgotBackToEmail() {
      const stepEmail = document.getElementById('mobileForgotStepEmail');
      const stepOtp = document.getElementById('mobileForgotStepOtp');
      const stepReset = document.getElementById('mobileForgotStepReset');
      const stepLabel = document.getElementById('mobileForgotStepLabel');
      const stepDesc = document.getElementById('mobileForgotStepDesc');
      if (stepEmail) stepEmail.style.display = 'grid';
      if (stepOtp) stepOtp.style.display = 'none';
      if (stepReset) stepReset.style.display = 'none';
      if (stepLabel) stepLabel.textContent = 'Bước 1/3';
      if (stepDesc) stepDesc.textContent = 'Nhập email để nhận mã xác nhận Gmail OTP.';
    }

    async function submitForgotSendOtp() {
      const emailInput = document.getElementById('mobileForgotEmail');
      const msgEl = document.getElementById('mobileForgotEmailMsg');
      const btn = document.getElementById('mobileBtnForgotSendOtp');
      const resendBtn = document.getElementById('mobileBtnForgotResendOtp');
      const email = (emailInput ? emailInput.value : '').trim();
      if (!email) {
        if (msgEl) { msgEl.style.color = 'var(--danger)'; msgEl.textContent = 'Vui lòng nhập địa chỉ email.'; }
        return;
      }
      forgotEmail = email;
      if (btn) {
        btn.disabled = true;
        btn.innerHTML = '<span class="btn-spinner"></span> Đang gửi mã...';
        btn.classList.add('loading');
      }
      if (resendBtn) {
        resendBtn.disabled = true;
      }
      try {
        const res = await fetch('/api/auth3/forgot_password_send_otp', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ email, send_gmail: true })
        });
        const data = await res.json().catch(() => ({}));
        if (isHttpOk(res) && data.ok && (!data.gmail_delivery || data.gmail_delivery.sent_real_gmail !== false)) {
          const stepEmail = document.getElementById('mobileForgotStepEmail');
          const stepOtp = document.getElementById('mobileForgotStepOtp');
          const stepLabel = document.getElementById('mobileForgotStepLabel');
          const stepDesc = document.getElementById('mobileForgotStepDesc');
          const sentText = document.getElementById('mobileForgotEmailSentText');
          const otpMsg = document.getElementById('mobileForgotOtpMsg');
          if (msgEl) msgEl.textContent = '';
          if (otpMsg) { otpMsg.style.color = 'var(--accent)'; otpMsg.textContent = 'Đã gửi mã OTP tới Gmail của bạn.'; }
          if (stepEmail) stepEmail.style.display = 'none';
          if (stepOtp) stepOtp.style.display = 'grid';
          if (stepLabel) stepLabel.textContent = 'Bước 2/3';
          if (stepDesc) stepDesc.textContent = 'Nhập mã 6 số đã gửi tới Gmail của bạn.';
          if (sentText) {
            const parts = email.split('@');
            sentText.textContent = parts.length === 2 && parts[0].length > 1 ? `${parts[0][0]}***@${parts[1]}` : email;
          }
          let countdown = Number(data.cooldown_remaining_seconds) || 60;
          if (resendBtn) {
            resendBtn.disabled = true;
            resendBtn.textContent = `Gửi lại mã (${countdown}s)`;
            if (forgotOtpCountdownTimer) clearInterval(forgotOtpCountdownTimer);
            forgotOtpCountdownTimer = setInterval(() => {
              countdown--;
              if (countdown <= 0) {
                clearInterval(forgotOtpCountdownTimer);
                forgotOtpCountdownTimer = null;
                resendBtn.disabled = false;
                resendBtn.textContent = 'Gửi lại mã';
              } else {
                resendBtn.textContent = `Gửi lại mã (${countdown}s)`;
              }
            }, 1000);
          }
        } else {
          if (msgEl) {
            msgEl.style.color = 'var(--danger)';
            msgEl.textContent = data.error || (data.gmail_delivery && data.gmail_delivery.note) || 'Không gửi được OTP.';
          }
          const serverCooldown = Number(data.cooldown_remaining_seconds || 0);
          if (serverCooldown > 0 && resendBtn) {
            let countdown = serverCooldown;
            resendBtn.disabled = true;
            resendBtn.textContent = `Gửi lại mã (${countdown}s)`;
            if (forgotOtpCountdownTimer) clearInterval(forgotOtpCountdownTimer);
            forgotOtpCountdownTimer = setInterval(() => {
              countdown--;
              if (countdown <= 0) {
                clearInterval(forgotOtpCountdownTimer);
                forgotOtpCountdownTimer = null;
                resendBtn.disabled = false;
                resendBtn.textContent = 'Gửi lại mã';
              } else {
                resendBtn.textContent = `Gửi lại mã (${countdown}s)`;
              }
            }, 1000);
          } else if (resendBtn && !forgotOtpCountdownTimer) {
            resendBtn.disabled = false;
          }
        }
      } catch (err) {
        if (msgEl) { msgEl.style.color = 'var(--danger)'; msgEl.textContent = 'Lỗi kết nối máy chủ.'; }
        if (resendBtn && !forgotOtpCountdownTimer) {
          resendBtn.disabled = false;
        }
      }
      if (btn) {
        btn.disabled = false;
        btn.innerHTML = 'Gửi mã OTP';
        btn.classList.remove('loading');
      }
    }

    async function submitForgotVerifyOtp() {
      const otpInput = document.getElementById('mobileForgotOtp');
      const msgEl = document.getElementById('mobileForgotOtpMsg');
      const btn = document.getElementById('mobileBtnForgotVerifyOtp');
      const stepOtp = document.getElementById('mobileForgotStepOtp');
      const stepReset = document.getElementById('mobileForgotStepReset');
      const stepLabel = document.getElementById('mobileForgotStepLabel');
      const stepDesc = document.getElementById('mobileForgotStepDesc');
      const otp = (otpInput ? otpInput.value : '').trim();
      if (!forgotEmail) {
        if (msgEl) {
          msgEl.style.color = 'var(--danger)';
          msgEl.textContent = 'Thiếu địa chỉ email. Vui lòng quay lại Bước 1.';
        }
        return;
      }
      if (otp.length !== 6 || !/^\d{6}$/.test(otp)) {
        if (msgEl) {
          msgEl.style.color = 'var(--danger)';
          msgEl.textContent = 'Vui lòng nhập đúng 6 chữ số OTP.';
        }
        return;
      }
      if (msgEl) msgEl.textContent = '';
      if (btn) {
        btn.disabled = true;
        btn.textContent = 'Đang kiểm tra OTP...';
      }
      try {
        const res = await fetch('/api/auth3/layer2_verify_otp', {
          method: 'POST',
          credentials: 'same-origin',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            email: forgotEmail,
            otp_code: otp,
            purpose: 'forgot_password',
            source: 'mobile_app_forgot_step2'
          })
        });
        const data = await res.json().catch(() => ({}));
        if (isHttpOk(res) && data && data.ok) {
          if (stepOtp) stepOtp.style.display = 'none';
          if (stepReset) stepReset.style.display = 'grid';
          if (stepLabel) stepLabel.textContent = 'Bước 3/3';
          if (stepDesc) stepDesc.textContent = 'Nhập mật khẩu mới và xác nhận lại.';
        } else {
          if (stepOtp) stepOtp.style.display = 'grid';
          if (stepReset) stepReset.style.display = 'none';
          if (stepLabel) stepLabel.textContent = 'Bước 2/3';
          const errRaw = (data && (data.error || data.message)) || '';
          const errText = (res.status === 429 || /hết hạn|chưa có/i.test(errRaw))
            ? errRaw
            : 'Mã OTP không chính xác';
          if (msgEl) {
            msgEl.style.color = 'var(--danger)';
            msgEl.textContent = errText;
          }
        }
      } catch (_err) {
        if (stepOtp) stepOtp.style.display = 'grid';
        if (stepReset) stepReset.style.display = 'none';
        if (stepLabel) stepLabel.textContent = 'Bước 2/3';
        if (msgEl) {
          msgEl.style.color = 'var(--danger)';
          msgEl.textContent = 'Lỗi kết nối máy chủ khi kiểm tra OTP.';
        }
      } finally {
        if (btn) {
          btn.disabled = false;
          btn.textContent = 'Xác nhận mã';
        }
      }
    }

    async function submitForgotResetPassword(e) {
      if (e) e.preventDefault();
      const pw1El = document.getElementById('mobileForgotNewPassword');
      const pw2El = document.getElementById('mobileForgotConfirmPassword');
      const msgEl = document.getElementById('mobileForgotResetMsg');
      const otpEl = document.getElementById('mobileForgotOtp');
      const btn = document.getElementById('mobileBtnForgotSubmitReset');

      const pw1 = pw1El ? pw1El.value : '';
      const pw2 = pw2El ? pw2El.value : '';
      const otp = otpEl ? otpEl.value.trim() : '';

      if (!forgotEmail || !/^\d{6}$/.test(otp)) {
        if (msgEl) { msgEl.style.color = 'var(--danger)'; msgEl.textContent = 'Thiếu email hoặc mã OTP 6 chữ số.'; }
        return;
      }
      if (!pw1 || !pw2) {
        if (msgEl) { msgEl.style.color = 'var(--danger)'; msgEl.textContent = 'Vui lòng nhập đầy đủ 2 ô mật khẩu.'; }
        return;
      }
      if (pw1.length < 6) {
        if (msgEl) { msgEl.style.color = 'var(--danger)'; msgEl.textContent = 'Mật khẩu phải có từ 6 ký tự trở lên!'; }
        return;
      }
      if (pw1 !== pw2) {
        if (msgEl) { msgEl.style.color = 'var(--danger)'; msgEl.textContent = 'Hai ô mật khẩu không khớp nhau!'; }
        return;
      }

      if (btn) { btn.disabled = true; btn.textContent = 'Đang đặt mật khẩu...'; }
      try {
        const res = await fetch('/api/auth3/forgot_password_reset', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            email: forgotEmail,
            otp_code: otp,
            otp: otp,
            new_password: pw1,
            confirm_password: pw2
          })
        });
        const data = await res.json().catch(() => ({}));
        if (isHttpOk(res) && data.ok) {
          const successMsg = data.message || 'Đặt lại mật khẩu thành công. Hãy đăng nhập bằng mật khẩu mới.';
          if (msgEl) { msgEl.style.color = 'var(--accent)'; msgEl.textContent = successMsg; }
          if (pw1El) pw1El.value = '';
          if (pw2El) pw2El.value = '';
          if (otpEl) otpEl.value = '';
          setTimeout(() => {
            closeForgotPassword();
            const loginEmail = document.getElementById('mobileLoginEmail');
            if (loginEmail) loginEmail.value = forgotEmail;
            const loginMsg = document.getElementById('mobileLoginMsg');
            if (loginMsg) { loginMsg.style.color = 'var(--accent)'; loginMsg.textContent = successMsg; }
          }, 900);
        } else {
          if (msgEl) { msgEl.style.color = 'var(--danger)'; msgEl.textContent = data.error || 'Đặt mật khẩu thất bại.'; }
        }
      } catch (err) {
        if (msgEl) { msgEl.style.color = 'var(--danger)'; msgEl.textContent = 'Lỗi kết nối máy chủ.'; }
      }
      if (btn) { btn.disabled = false; btn.textContent = 'Đặt mật khẩu mới'; }
    }

    /* ═══════════════════════════════════════════
       M4: BOTTOM SHEET GIỌNG NÓI & BỘ ĐẾM THỜI GIAN
       ═══════════════════════════════════════════ */
    let voiceSheetAudioCtx = null;
    let voiceSheetProcessor = null;
    let voiceSheetPcmChunks = [];

    function setMobileVoiceButtonsVisualState(isActive) {
      ['mobileBtnVoiceSheet', 'btnMobileMic'].forEach((id) => {
        const btn = document.getElementById(id);
        if (btn) {
          if (btn.classList) {
            btn.classList.toggle('active', isActive);
            btn.classList.toggle('on', isActive);
          }
          btn.setAttribute('aria-pressed', isActive ? 'true' : 'false');
          if (btn.dataset) btn.dataset.state = isActive ? 'on' : 'off';
        }
      });
    }

    function openVoiceBottomSheet() {
      if (!mobileLoggedIn) {
        const scrim = document.getElementById('mobileVoiceSheetScrim');
        const sheet = document.getElementById('mobileVoiceBottomSheet');
        if (scrim) scrim.hidden = true;
        if (sheet) sheet.hidden = true;
        setMobileVoiceButtonsVisualState(false);
        showMobileActionError('Vui lòng đăng nhập trước khi sử dụng điều khiển giọng nói.', true);
        openMobileLoginGate(true);
        return;
      }
      setMobileVoiceButtonsVisualState(true);
      const scrim = document.getElementById('mobileVoiceSheetScrim');
      const sheet = document.getElementById('mobileVoiceBottomSheet');
      const title = document.getElementById('mobileVoiceSheetTitle');
      const btnStop = document.getElementById('mobileBtnVoiceSheetStop');
      const btnCancel = document.getElementById('mobileBtnVoiceSheetCancel');
      const btnContinue = document.getElementById('mobileBtnVoiceSheetContinue');
      const btnRetry = document.getElementById('mobileBtnVoiceSheetRetry');
      const btnClose = document.getElementById('mobileBtnVoiceSheetClose');
      const resEl = document.getElementById('mobileVoiceSheetResult');
      const timerCur = document.getElementById('mobileVoiceTimerCur');

      if (scrim) scrim.hidden = false;
      if (sheet) sheet.hidden = false;
      if (title) title.textContent = 'Đang chờ quyền mic';
      if (timerCur) timerCur.textContent = '00:00';
      if (btnStop) btnStop.style.display = 'block';
      if (btnCancel) btnCancel.style.display = 'block';
      if (btnContinue) btnContinue.style.display = 'none';
      if (btnRetry) btnRetry.style.display = 'none';
      if (btnClose) btnClose.style.display = 'none';
      if (resEl) { resEl.style.display = 'none'; resEl.innerHTML = ''; }

      // Keep bars frozen at resting height
      const bars = document.querySelectorAll('#mobileVoiceVolumeBars i');
      if (bars && bars.length) {
        bars.forEach((b) => { b.style.height = '12px'; });
      }

      startVoiceSheetRecording();
    }

    function closeVoiceBottomSheet() {
      setMobileVoiceButtonsVisualState(false);
      const scrim = document.getElementById('mobileVoiceSheetScrim');
      const sheet = document.getElementById('mobileVoiceBottomSheet');
      if (scrim) scrim.hidden = true;
      if (sheet) sheet.hidden = true;
      stopVoiceSheetRecordingClean();
    }

    function stopVoiceSheetRecordingClean() {
      if (voiceSheetTimer) {
        clearInterval(voiceSheetTimer);
        voiceSheetTimer = null;
      }
      if (voiceSheetAnimFrame) {
        const caf = typeof cancelAnimationFrame !== 'undefined' ? cancelAnimationFrame : clearTimeout;
        caf(voiceSheetAnimFrame);
        voiceSheetAnimFrame = null;
      }
      if (voiceSheetProcessor) {
        try { voiceSheetProcessor.disconnect(); } catch (e) {}
        voiceSheetProcessor = null;
      }
      if (voiceSheetAudioCtx) {
        try { voiceSheetAudioCtx.close(); } catch (e) {}
        voiceSheetAudioCtx = null;
      }
      if (voiceSheetStream) {
        try {
          voiceSheetStream.getTracks().forEach(t => t.stop());
        } catch (e) {}
        voiceSheetStream = null;
      }
    }

    function openMobileMicPermissionModal() {
      const modal = document.getElementById('mobileMicPermissionModal');
      if (modal) {
        modal.classList.remove('hidden');
        modal.style.display = 'flex';
        modal.removeAttribute('hidden');
      }
    }

    function closeMobileMicPermissionModal() {
      const modal = document.getElementById('mobileMicPermissionModal');
      if (modal) {
        modal.classList.add('hidden');
        modal.style.display = 'none';
        modal.setAttribute('hidden', 'true');
      }
    }

    async function startVoiceSheetRecording() {
      if (!mobileLoggedIn) {
        closeVoiceBottomSheet();
        showMobileActionError('Vui lòng đăng nhập trước khi sử dụng điều khiển giọng nói.', true);
        openMobileLoginGate(true);
        return;
      }
      stopVoiceSheetRecordingClean();
      voiceSheetSec = 0;
      voiceSheetPcmChunks = [];
      const timerCur = document.getElementById('mobileVoiceTimerCur');
      if (timerCur) timerCur.textContent = '00:00';

      const title = document.getElementById('mobileVoiceSheetTitle');
      if (title) title.textContent = 'Đang chờ quyền mic';

      const bars = document.querySelectorAll('#mobileVoiceVolumeBars i');
      if (bars && bars.length) {
        bars.forEach((b) => { b.style.height = '12px'; });
      }

      let streamObtained = false;
      try {
        if (typeof navigator !== 'undefined' && navigator.mediaDevices && navigator.mediaDevices.getUserMedia) {
          const sheetConstraints = (typeof window !== 'undefined' && window.SmartHomeEchoGuard)
            ? window.SmartHomeEchoGuard.getStandardMicConstraints({ channelCount: 1 })
            : {
                audio: {
                  channelCount: 1,
                  echoCancellation: true,
                  noiseSuppression: true,
                  autoGainControl: false,
                },
              };
          voiceSheetStream = await navigator.mediaDevices.getUserMedia(sheetConstraints);
          streamObtained = !!voiceSheetStream;
        } else {
          throw new Error('getUserMedia not supported');
        }
      } catch (err) {
        // Quyền bị từ chối hoặc lỗi: đóng sheet và hiện modal hướng dẫn cấp quyền
        closeVoiceBottomSheet();
        openMobileMicPermissionModal();
        return;
      }

      if (!streamObtained) {
        closeVoiceBottomSheet();
        openMobileMicPermissionModal();
        return;
      }

      // Đã được cấp quyền mic: chuyển sang "Đang thu âm", kích hoạt thu PCM 16kHz, sóng âm và timer
      if (title) title.textContent = 'Đang thu âm';
      startMobileSpeechRecognitionVi();

      try {
        const AudioCtx = window.AudioContext || window.webkitAudioContext;
        if (AudioCtx) {
          voiceSheetAudioCtx = new AudioCtx({ sampleRate: 16000 });
          if (voiceSheetAudioCtx.state === 'suspended') {
            await voiceSheetAudioCtx.resume();
          }
          const src = voiceSheetAudioCtx.createMediaStreamSource(voiceSheetStream);
          voiceSheetProcessor = voiceSheetAudioCtx.createScriptProcessor(2048, 1, 1);
          let sheetNoiseFloor = 0.003;
          let sheetWasSpeaking = false;
          let sheetSilenceStartMs = 0;
          let sheetStopping = false;
          voiceSheetProcessor.onaudioprocess = (ev) => {
            if (!voiceSheetStream || sheetStopping) return;
            const rawIn = ev.inputBuffer.getChannelData(0);
            const actualSr = voiceSheetAudioCtx ? voiceSheetAudioCtx.sampleRate : 16000;
            let input = rawIn;
            if (actualSr && actualSr !== 16000) {
              const outLen = Math.max(1, Math.round((rawIn.length * 16000) / actualSr));
              input = new Float32Array(outLen);
              const ratio = rawIn.length / outLen;
              for (let i = 0; i < outLen; i++) {
                input[i] = rawIn[Math.min(rawIn.length - 1, Math.floor(i * ratio))];
              }
            }
            let sumSq = 0;
            const pcm16 = new Int16Array(input.length);
            for (let i = 0; i < input.length; i++) {
              const s = Math.max(-1, Math.min(1, input[i]));
              sumSq += s * s;
              pcm16[i] = s < 0 ? s * 0x8000 : s * 0x7fff;
            }
            const rms = input.length ? Math.sqrt(sumSq / input.length) : 0;
            if (mobileEchoGuard) {
              if (mobileOutAudioCtx) {
                mobileEchoGuard.syncAudioContextPlayback(mobileOutAudioCtx.currentTime, mobileNextPlayTime);
              }
              const gate = mobileEchoGuard.evaluateMicFrame({
                rms: rms,
                frameDurationMs: (input.length / 16000.0) * 1000.0,
                samples: input,
                sampleRate: 16000,
              });
              if (!gate.allowSend) return;
            }
            const sheetThreshold = Math.min(0.04, Math.max(0.0045, sheetNoiseFloor * 2.2));
            const sheetIsSpeech = rms > sheetThreshold;
            if (!sheetIsSpeech) {
              sheetNoiseFloor = Math.min(0.006, sheetNoiseFloor * 0.92 + rms * 0.08);
            }
            const nowSheetMs = performance.now();
            if (sheetIsSpeech) {
              sheetWasSpeaking = true;
              sheetSilenceStartMs = 0;
              voiceSheetPcmChunks.push(new Uint8Array(pcm16.buffer.slice(0)));
            } else if (sheetWasSpeaking) {
              voiceSheetPcmChunks.push(new Uint8Array(pcm16.buffer.slice(0)));
              if (sheetSilenceStartMs === 0) {
                sheetSilenceStartMs = nowSheetMs;
              } else if (nowSheetMs - sheetSilenceStartMs >= 1350) {
                sheetStopping = true;
                stopVoiceRecording();
              }
            }
          };
          src.connect(voiceSheetProcessor);
          if (typeof voiceSheetAudioCtx.createGain === 'function') {
            const sheetZeroGain = voiceSheetAudioCtx.createGain();
            sheetZeroGain.gain.value = 0;
            voiceSheetProcessor.connect(sheetZeroGain);
            sheetZeroGain.connect(voiceSheetAudioCtx.destination);
          } else {
            voiceSheetProcessor.connect(voiceSheetAudioCtx.destination);
          }
        }
      } catch (_) {}

      const raf = typeof requestAnimationFrame !== 'undefined' ? requestAnimationFrame : ((cb) => setTimeout(cb, 100));
      function animateBars() {
        if (!voiceSheetStream) return;
        if (bars && bars.length) {
          bars.forEach((b, idx) => {
            const h = Math.floor(12 + Math.sin(Date.now() / 150 + idx) * 20 + Math.random() * 22);
            b.style.height = `${Math.max(8, Math.min(60, h))}px`;
          });
        }
        voiceSheetAnimFrame = raf(animateBars);
      }
      animateBars();

      voiceSheetTimer = setInterval(() => {
        voiceSheetSec++;
        const sStr = String(voiceSheetSec).padStart(2, '0');
        if (timerCur) timerCur.textContent = `00:${sStr}`;
        if (voiceSheetSec >= 20) {
          stopVoiceRecording();
        }
      }, 1000);
    }

    async function stopVoiceRecording() {
      const recordedDuration = voiceSheetSec;
      const capturedChunks = voiceSheetPcmChunks.slice(0);
      voiceSheetPcmChunks = [];
      stopMobileSpeechRecognitionVi();
      const spokenInSheet = (mobileSpeechTranscript || '').trim();
      mobileSpeechTranscript = '';
      stopVoiceSheetRecordingClean();

      const title = document.getElementById('mobileVoiceSheetTitle');
      const btnStop = document.getElementById('mobileBtnVoiceSheetStop');
      const btnCancel = document.getElementById('mobileBtnVoiceSheetCancel');
      const btnContinue = document.getElementById('mobileBtnVoiceSheetContinue');
      const btnRetry = document.getElementById('mobileBtnVoiceSheetRetry');
      const btnClose = document.getElementById('mobileBtnVoiceSheetClose');
      const resEl = document.getElementById('mobileVoiceSheetResult');

      if (title) title.textContent = 'Đang kiểm tra...';
      if (btnStop) btnStop.style.display = 'none';
      if (btnCancel) btnCancel.style.display = 'none';

      if (!mobileLoggedIn) {
        closeVoiceBottomSheet();
        showMobileActionError('Vui lòng đăng nhập trước khi sử dụng điều khiển giọng nói.', true);
        openMobileLoginGate(true);
        return;
      }

      const pcm16k_b64 = mobileUint8ChunksToBase64(capturedChunks);
      let isPass = false;
      let roleName = getMobileTierLabel(mobileTier, mobileRole);
      let errMessage = 'Không thu được giọng nói hợp lệ. Vui lòng thử lại.';
      let cmdData = null;

      if (!pcm16k_b64 && !spokenInSheet) {
        isPass = false;
        errMessage = recordedDuration < 1
          ? 'Âm thanh quá ngắn hoặc không thu được micro.'
          : 'Không có âm thanh hoặc nội dung giọng nói để xử lý.';
      } else {
        try {
          cmdData = await executeMobileVoiceCommandHttp({
            pcm16k_b64: pcm16k_b64 || undefined,
            transcript: spokenInSheet || undefined,
            is_live_mic: true,
            from_voice: true,
          });
          if (cmdData && cmdData.speaker_name) {
            roleName = cmdData.speaker_name;
          }
          if (
            cmdData &&
            cmdData.authorized !== false &&
            !cmdData.rbac_blocked &&
            !cmdData.silent &&
            (cmdData.ok === true || cmdData.requires_confirmation === true || cmdData.needs_clarification === true || cmdData.kind === 'small_talk')
          ) {
            isPass = true;
          } else {
            isPass = false;
            errMessage = (cmdData && (cmdData.error || cmdData.rejection_speech || cmdData.exact_spoken_reply || cmdData.reply))
              || 'Không nhận diện được lệnh hoặc phiên không hợp lệ.';
          }
        } catch (e) {
          isPass = false;
          errMessage = 'Lỗi kết nối máy chủ khi xử lý giọng nói.';
        }
      }

      if (title) title.textContent = !isPass ? 'Không thành công'
        : cmdData.requires_confirmation ? 'Chờ xác nhận'
        : cmdData.needs_clarification ? 'Cần làm rõ'
        : 'Đã xử lý';
      if (resEl) {
        resEl.style.display = 'block';
        if (isPass) {
          const saidSummary = (cmdData && cmdData.recognized_text) || spokenInSheet || '';
          const replySummary = (cmdData && (cmdData.exact_spoken_reply || cmdData.reply)) || '';
          resEl.textContent = '';
          const strong = document.createElement('strong');
          strong.textContent = `Đã xử lý · ${roleName}`;
          resEl.appendChild(strong);
          if (saidSummary) {
            resEl.appendChild(document.createElement('br'));
            const sp1 = document.createElement('span');
            sp1.textContent = `Bạn nói: ${saidSummary}`;
            resEl.appendChild(sp1);
          }
          if (replySummary) {
            resEl.appendChild(document.createElement('br'));
            const sp2 = document.createElement('span');
            sp2.textContent = replySummary;
            resEl.appendChild(sp2);
          }
          resEl.style.color = '';
          if (btnContinue) btnContinue.style.display = 'block';
        } else {
          resEl.textContent = `${errMessage}`;
          resEl.style.color = 'var(--danger)';
          if (btnRetry) btnRetry.style.display = 'block';
          if (btnClose) btnClose.style.display = 'block';
        }
      }
      setMobileVoiceButtonsVisualState(false);
      if (isPass && cmdData.recognized_text && !cmdData.requires_confirmation && !cmdData.needs_clarification) {
        setTimeout(() => {
          closeVoiceBottomSheet();
        }, 450);
      }
    }

    function retryVoiceRecording() {
      openVoiceBottomSheet();
    }

    /* ═══════════════════════════════════════════
       M5: CAMERA QUÉT MÃ QR & BẮT TAY KHÁCH (HANDSHAKE)
       ═══════════════════════════════════════════ */
    function openQrScanner() {
      const modal = document.getElementById('mobileQrScannerModal');
      if (modal) modal.hidden = false;
    }

    function closeQrScanner() {
      const modal = document.getElementById('mobileQrScannerModal');
      if (modal) modal.hidden = true;
      stopCameraStream();
    }

    function stopCameraStream() {
      if (qrCameraStream) {
        try {
          qrCameraStream.getTracks().forEach(t => t.stop());
        } catch (e) {}
        qrCameraStream = null;
      }
      const video = document.getElementById('mobileQrVideo');
      const placeholder = document.getElementById('mobileCameraPlaceholderText');
      if (video) { video.srcObject = null; video.style.display = 'none'; }
      if (placeholder) placeholder.style.display = 'block';
    }

    async function startCameraScan() {
      const btn = document.getElementById('mobileBtnStartCamera');
      const video = document.getElementById('mobileQrVideo');
      const placeholder = document.getElementById('mobileCameraPlaceholderText');
      const status = document.getElementById('mobileScannerStatus');

      if (btn) { btn.disabled = true; btn.textContent = 'Đang bật...'; }
      try {
        if (typeof navigator !== 'undefined' && navigator.mediaDevices && navigator.mediaDevices.getUserMedia) {
          qrCameraStream = await navigator.mediaDevices.getUserMedia({
            video: { facingMode: 'environment' }
          });
          if (video) {
            video.srcObject = qrCameraStream;
            video.style.display = 'block';
          }
          if (placeholder) placeholder.style.display = 'none';
          if (status) status.textContent = 'Đang quét mã QR từ camera sau...';
          if (btn) { btn.disabled = false; btn.textContent = 'Đang quét'; }
        } else {
          if (status) status.textContent = 'Trình duyệt chưa hỗ trợ truy cập camera.';
          if (btn) { btn.disabled = false; btn.textContent = 'Bật camera'; }
        }
      } catch (err) {
        if (status) status.textContent = 'Chưa thể bật camera (vui lòng cho phép quyền hoặc nhập mã).';
        if (btn) { btn.disabled = false; btn.textContent = 'Bật camera'; }
      }
    }

    async function manualQrCodeInput() {
      const code = typeof prompt === 'function' ? prompt('Nhập mã token QR hoặc URL lời mời:') : '';
      if (!code || !code.trim()) return;
      let token = code.trim();
      if (token.includes('token=')) {
        const match = token.match(/token=([^&]+)/);
        if (match) token = decodeURIComponent(match[1]);
      }
      await processQrHandshake(token);
    }

    async function processQrHandshake(token) {
      const status = document.getElementById('mobileScannerStatus');
      if (status) status.textContent = 'Đang kiểm tra mã…';
      try {
        const res = await fetch('/api/auth3/guest_handshake', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ token: token, duration: '1d' })
        });
        const data = await res.json().catch(() => ({}));
        if (isHttpOk(res) && data.ok) {
          if (status) status.textContent = 'Bắt tay thành công! Đang chuyển hướng...';
          setTimeout(() => {
            closeQrScanner();
            if (typeof location !== 'undefined') {
              location.href = `/guest?token=${encodeURIComponent(token)}`;
            }
          }, 800);
        } else {
          if (status) {
            status.textContent = data.error || 'Mã QR này không hợp lệ hoặc đã hết hạn.';
            status.style.color = 'var(--danger)';
          }
        }
      } catch (err) {
        if (status) status.textContent = 'Lỗi kết nối kiểm tra mã QR.';
      }
    }

    function toggleShowAllDevices() {
      showAllDevices = !showAllDevices;
      const btn = document.getElementById('btnToggleShowAllDevices');
      if (btn) btn.textContent = showAllDevices ? 'Thu gọn' : 'Xem tất cả';
      if (latestSnap) renderState(latestSnap);
    }

    function filterDevicesByRoom(room, btn) {
      selectedRoomFilter = room;
      showAllDevices = true;
      document.querySelectorAll('#roomFilterPills .pill').forEach(p => p.classList.remove('active'));
      if (btn) btn.classList.add('active');
      if (latestSnap) renderState(latestSnap);
    }

    function addLog(msg, type = 'device', result = 'Thành công') {
      const t = new Date().toLocaleTimeString('vi-VN', { hour: '2-digit', minute: '2-digit' });
      mobileHistoryItems.unshift({ time: t, event: msg, result, type });
      if (mobileHistoryItems.length > 20) mobileHistoryItems.pop();
      renderMobileHistory();
    }

    function filterMobileHistory(kind, btn) {
      mobileHistoryFilter = kind;
      document.querySelectorAll('#secHistory .pill').forEach(p => p.classList.remove('active'));
      if (btn) btn.classList.add('active');
      renderMobileHistory();
    }

    function renderMobileHistory() {
      const box = document.getElementById('mqttLog');
      if (!box) return;
      const list = mobileHistoryItems.filter(i => mobileHistoryFilter === 'all' || i.type === mobileHistoryFilter);
      if (list.length === 0) {
        box.innerHTML = '<div class="log-line"><span class="muted">Chưa có sự kiện</span></div>';
        return;
      }
      box.innerHTML = list.map(i => `
        <div class="log-line">
          <span>${i.time} · ${i.event}</span>
          <span class="muted">${i.result}</span>
        </div>
      `).join('');
    }

    function getMobileDeviceControl(devId, fallbackState = 'OFF') {
      if (!mobileDeviceControlState[devId]) {
        const initSt = String(fallbackState || 'OFF').toUpperCase();
        mobileDeviceControlState[devId] = {
          seq: 0,
          desiredState: initSt,
          confirmedState: initSt,
          serverKnownState: initSt,
          serverKnownVersion: 0,
          serverKnownRevisionSeq: mobileLastRevisionSeq,
          needsServerKnownSync: false,
          lastConfirmedSeq: 0,
          pendingCount: 0,
          debounceTimer: null,
          lastClickTs: 0,
          lastVersion: 0,
        };
      }
      return mobileDeviceControlState[devId];
    }

    function applyMobileDeviceOptimisticUI(devId, nextState, explicitBtnEl = null) {
      const nextIsOn = nextState === 'ON' || nextState === 'OPEN';
      if (latestSnap && Array.isArray(latestSnap.devices)) {
        const d = latestSnap.devices.find(x => x.id === devId);
        if (d) d.state = nextState;
      }

      const grid = document.getElementById('devGrid');
      const card = grid ? grid.querySelector(`[data-device-id="${devId}"]`) : null;
      if (card) {
        card.classList.toggle('on', nextIsOn);
        card.classList.toggle('off', !nextIsOn);
        card.setAttribute('data-state', nextIsOn ? 'on' : 'off');
      }

      if (explicitBtnEl) {
        if (explicitBtnEl.classList) {
          explicitBtnEl.classList.toggle('on', nextIsOn);
          explicitBtnEl.classList.toggle('active', nextIsOn);
          explicitBtnEl.classList.toggle('off', !nextIsOn);
        }
        if (typeof explicitBtnEl.setAttribute === 'function') {
          explicitBtnEl.setAttribute('aria-pressed', nextIsOn ? 'true' : 'false');
        }
        if (explicitBtnEl.dataset) explicitBtnEl.dataset.state = nextIsOn ? 'on' : 'off';
      }
    }

    function reconcileMobileIdleToServerKnown(devId, ctrl, dType = 'light', btnEl = null) {
      if (!ctrl || ctrl.pendingCount > 0 || ctrl.debounceTimer !== null) return false;
      const knownVer = Number(ctrl.serverKnownVersion || 0);
      const curVer = Number(ctrl.lastVersion || 0);
      if (!ctrl.needsServerKnownSync && !(knownVer > 0 && knownVer > curVer)) {
        return false;
      }
      pendingDeviceMutations.delete(devId);
      const authNewer = String(
        ctrl.serverKnownState || ctrl.confirmedState || (dType === 'door' ? 'CLOSED' : 'OFF')
      ).toUpperCase();
      ctrl.confirmedState = authNewer;
      ctrl.desiredState = authNewer;
      ctrl.lastVersion = Math.max(curVer, knownVer);
      ctrl.needsServerKnownSync = false;
      if (latestSnap && Array.isArray(latestSnap.devices)) {
        const sd = latestSnap.devices.find(x => x.id === devId);
        if (sd) {
          sd.state = authNewer;
          sd.version = ctrl.lastVersion;
        }
      }
      applyMobileDeviceOptimisticUI(devId, authNewer, btnEl);
      return true;
    }

    function dispatchMobileDeviceSetState(devId, dName, dType, mySeq, targetState, myTs, btnEl = null) {
      const ctrl = getMobileDeviceControl(devId, targetState);
      if (mySeq < ctrl.seq) return Promise.resolve(null);

      const isTargetOn = targetState === 'ON' || targetState === 'OPEN';
      const action = dType === 'door' ? (isTargetOn ? 'open' : 'close') : (isTargetOn ? 'turn_on' : 'turn_off');
      const reqId = `${MOBILE_CLIENT_ID}:${devId}:${mySeq}`;
      ctrl.pendingCount += 1;

      const rollbackIfLatest = () => {
        if (mySeq !== ctrl.seq) {
          reconcileMobileIdleToServerKnown(devId, ctrl, dType, btnEl);
          return;
        }
        pendingDeviceMutations.delete(devId);
        const hasNewerKnown =
          Number(ctrl.serverKnownVersion || 0) > Number(ctrl.lastVersion || 0) && Boolean(ctrl.serverKnownState);
        const revertState = String(
          hasNewerKnown ? ctrl.serverKnownState : (ctrl.confirmedState || (dType === 'door' ? 'CLOSED' : 'OFF'))
        ).toUpperCase();
        ctrl.confirmedState = revertState;
        ctrl.desiredState = revertState;
        if (hasNewerKnown) {
          ctrl.lastVersion = Math.max(Number(ctrl.lastVersion || 0), Number(ctrl.serverKnownVersion || 0));
        }
        ctrl.needsServerKnownSync = false;
        applyMobileDeviceOptimisticUI(devId, revertState, btnEl);
      };

      return fetch('/api/device', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          device_id: devId,
          action,
          target_state: targetState,
          state: targetState,
          client_id: MOBILE_CLIENT_ID,
          client_seq: mySeq,
          client_ts_ms: myTs,
          request_id: reqId,
          source: 'mobile_app',
        }),
      })
        .then(async res => {
          const data = await res.json().catch(() => ({}));
          return { httpStatus: res.status, okHttp: isHttpOk(res), data };
        })
        .then(({ httpStatus, okHttp, data }) => {
          ctrl.pendingCount = Math.max(0, ctrl.pendingCount - 1);
          if (mySeq < ctrl.seq) {
            reconcileMobileIdleToServerKnown(devId, ctrl, dType, btnEl);
            return data;
          }
          if (!okHttp || !data || data.ok === false || data.error) {
            rollbackIfLatest();
            if (httpStatus === 503 || (data && data.board_offline === true)) {
              if (data && data.board_health) {
                latestMobileBoardHealth = data.board_health;
              }
              if (data && data.snapshot) {
                renderState(data.snapshot);
              }
            }
            const errTxt = (data && (data.error || data.reply || data.exact_spoken_reply || data.message)) ||
              (httpStatus === 401
                ? 'Vui lòng đăng nhập để điều khiển thiết bị.'
                : httpStatus === 403
                  ? 'Bạn không có quyền điều khiển thiết bị này.'
                  : httpStatus === 503
                    ? 'Thiết bị hiện đang mất kết nối, chưa thể điều khiển lúc này.'
                    : 'Không thể điều khiển thiết bị.');
            if (httpStatus === 401) {
              handleMobileUnauthorized(errTxt);
            } else {
              showMobileActionError(errTxt, false);
            }
            addLog(`${dName}: ${errTxt}`, 'device', 'Thất bại');
            return Object.assign({ ok: false, _httpStatus: httpStatus }, data || {});
          }
          const respVer = Number(
            data && data.device_version !== undefined && data.device_version !== null ? data.device_version : 0
          );
          const respRev = Number(
            data && data.revision_seq !== undefined && data.revision_seq !== null
              ? data.revision_seq
              : (data && data.snapshot && data.snapshot.revision_seq ? data.snapshot.revision_seq : 0)
          );
          const maxKnownVer = Math.max(Number(ctrl.lastVersion || 0), Number(ctrl.serverKnownVersion || 0));
          const maxKnownDevRev = Math.max(
            Number(mobileLastRevisionSeq || 0),
            Number(ctrl.serverKnownRevisionSeq || 0)
          );
          const isSupersededResponse =
            (respVer > 0 && maxKnownVer > 0 && respVer < maxKnownVer) ||
            (respRev > 0 &&
              maxKnownDevRev > 0 &&
              respRev < maxKnownDevRev &&
              (respVer === 0 || maxKnownVer === 0 || respVer <= maxKnownVer));
          if (isSupersededResponse) {
            ctrl.lastConfirmedSeq = Math.max(ctrl.lastConfirmedSeq || 0, mySeq);
            ctrl.needsServerKnownSync = true;
            reconcileMobileIdleToServerKnown(devId, ctrl, dType, btnEl);
            return data;
          }
          if (data && data.stale_ignored) {
            pendingDeviceMutations.delete(devId);
            const authState = String((data && data.state) || ctrl.confirmedState || (dType === 'door' ? 'CLOSED' : 'OFF')).toUpperCase();
            ctrl.confirmedState = authState;
            ctrl.desiredState = authState;
            ctrl.serverKnownState = authState;
            ctrl.needsServerKnownSync = false;
            if (respVer > 0) {
              ctrl.lastVersion = Math.max(ctrl.lastVersion, respVer);
              ctrl.serverKnownVersion = Math.max(ctrl.serverKnownVersion || 0, respVer);
            }
            if (respRev > 0) {
              mobileLastRevisionSeq = Math.max(mobileLastRevisionSeq, respRev);
              ctrl.serverKnownRevisionSeq = Math.max(ctrl.serverKnownRevisionSeq || 0, respRev);
            }
            applyMobileDeviceOptimisticUI(devId, authState, btnEl);
            if (data.snapshot) {
              renderState(data.snapshot);
            }
            return data;
          }
          showMobileActionError('');
          const finalState = String((data && data.state) || targetState).toUpperCase();
          ctrl.confirmedState = finalState;
          ctrl.desiredState = finalState;
          ctrl.serverKnownState = finalState;
          ctrl.needsServerKnownSync = false;
          ctrl.lastConfirmedSeq = Math.max(ctrl.lastConfirmedSeq, mySeq);
          if (respVer > 0) {
            ctrl.lastVersion = Math.max(ctrl.lastVersion, respVer);
            ctrl.serverKnownVersion = Math.max(ctrl.serverKnownVersion || 0, respVer);
          }
          if (respRev > 0) {
            mobileLastRevisionSeq = Math.max(mobileLastRevisionSeq, respRev);
            ctrl.serverKnownRevisionSeq = Math.max(ctrl.serverKnownRevisionSeq || 0, respRev);
          }
          if (ctrl.pendingCount === 0 && ctrl.debounceTimer === null) {
            pendingDeviceMutations.delete(devId);
          }
          applyMobileDeviceOptimisticUI(devId, finalState, btnEl);
          if (data && data.snapshot) {
            renderState(data.snapshot);
            publishMobileRealtimeSync(data.snapshot);
          } else {
            publishMobileRealtimeSync(null);
          }
          addLog(`${dName}: ${isTargetOn ? 'Bật' : 'Tắt'}`, 'device', 'Thành công');
          return data;
        })
        .catch(() => {
          ctrl.pendingCount = Math.max(0, ctrl.pendingCount - 1);
          if (mySeq < ctrl.seq) {
            reconcileMobileIdleToServerKnown(devId, ctrl, dType, btnEl);
            return null;
          }
          rollbackIfLatest();
          showMobileActionError('Lỗi kết nối khi điều khiển thiết bị.', false);
          addLog(`${dName}: Lỗi kết nối`, 'device', 'Thất bại');
          return null;
        });
    }

    function scheduleMobileDeviceToggle(devId, btnEl = null, explicitTargetState = null) {
      if (!mobileLoggedIn) {
        const msg = 'Vui lòng đăng nhập để điều khiển thiết bị.';
        showMobileActionError(msg, true);
        addLog(`${devId}: ${msg}`, 'device', 'Thất bại');
        openMobileLoginGate(true);
        return Promise.resolve({ ok: false, error: msg });
      }
      const allDevs = (latestSnap && latestSnap.devices) ? latestSnap.devices : [];
      const d = allDevs.find(x => x.id === devId) || {
        id: devId,
        name: devId,
        type: devId === 'main_door' ? 'door' : (devId === 'speaker_amp' ? 'speaker' : (devId === 'garden_pump' ? 'pump' : (devId === 'alarm_siren' ? 'siren' : 'light'))),
        state: 'OFF',
      };
      if (isMobileBoardOffline(d)) {
        const warnMsg = formatMobileBoardOfflineWarning(d);
        showMobileActionError(warnMsg, false);
        addLog(`${d.name || devId}: ${warnMsg}`, 'device', 'Mất kết nối');
        return Promise.resolve({ ok: false, board_offline: true, error: warnMsg });
      }
      const ctrl = getMobileDeviceControl(devId, d.state);
      const effectiveState =
        ctrl.pendingCount > 0 || ctrl.debounceTimer !== null
          ? ctrl.desiredState || d.state
          : d.state;
      const prevIsOn = effectiveState === 'ON' || effectiveState === 'OPEN';
      let nextState;
      if (explicitTargetState && typeof explicitTargetState === 'string') {
        nextState = explicitTargetState.toUpperCase();
      } else {
        const nextIsOn = !prevIsOn;
        nextState = d.type === 'door' ? (nextIsOn ? 'OPEN' : 'CLOSED') : (nextIsOn ? 'ON' : 'OFF');
      }

      ctrl.seq += 1;
      const mySeq = ctrl.seq;
      const myTs = Date.now();
      ctrl.lastClickTs = myTs;
      ctrl.desiredState = nextState;

      pendingDeviceMutations.set(devId, {
        seq: mySeq,
        targetState: nextState,
        expiresAt: myTs + MUTATION_GUARD_WINDOW_MS,
      });

      applyMobileDeviceOptimisticUI(devId, nextState, btnEl);

      if (ctrl.debounceTimer !== null) {
        clearTimeout(ctrl.debounceTimer);
        ctrl.debounceTimer = null;
      }
      return new Promise(resolve => {
        ctrl.debounceTimer = setTimeout(() => {
          ctrl.debounceTimer = null;
          dispatchMobileDeviceSetState(devId, d.name || devId, d.type, mySeq, nextState, myTs, btnEl).then(resolve);
        }, MOBILE_DEVICE_DEBOUNCE_MS);
      });
    }

    async function toggleMobileDeviceQuick(devId, btnEl) {
      return scheduleMobileDeviceToggle(devId, btnEl);
    }
    if (typeof window !== 'undefined') {
      window.toggleMobileDeviceQuick = toggleMobileDeviceQuick;
    }

    function renderState(snap) {
      if (!snap) return;
      ensureMobileOfflineStyles();
      const prevBoardOnline = latestMobileBoardHealth ? latestMobileBoardHealth.online !== false : true;
      const prevResyncCount = Number(mobileLastOfflineResyncCount || 0);
      if (snap.board_health && typeof snap.board_health === 'object') {
        latestMobileBoardHealth = snap.board_health;
      }
      const nextBoardOnline = latestMobileBoardHealth ? latestMobileBoardHealth.online !== false : true;
      const nextResyncCount = Number((latestMobileBoardHealth && latestMobileBoardHealth.offline_resync_count) || 0);
      const forceBoardResync =
        (prevBoardOnline === false && nextBoardOnline === true) ||
        (nextResyncCount > prevResyncCount);
      if (nextResyncCount > prevResyncCount) {
        mobileLastOfflineResyncCount = nextResyncCount;
      }

      const snapRev = Number(snap.revision_seq || 0);
      const isStaleRevision = !forceBoardResync && snapRev > 0 && mobileLastRevisionSeq > 0 && snapRev < mobileLastRevisionSeq;
      if (snapRev > mobileLastRevisionSeq) {
        mobileLastRevisionSeq = snapRev;
      }

      const rawDevices = Array.isArray(snap.devices) ? snap.devices : [];
      const now = Date.now();
      const allDevices = rawDevices.map(rawD => {
        if (!rawD || !rawD.id) return rawD;
        const d = Object.assign({}, rawD);
        const ctrl = getMobileDeviceControl(d.id, d.state);
        const serverSeq = Number(d.last_client_seq || 0);
        const serverVer = Number(d.version || 0);
        const sameClient = Boolean(d.last_client_id && d.last_client_id === MOBILE_CLIENT_ID);
        if (forceBoardResync) {
          if (ctrl.debounceTimer !== null) {
            clearTimeout(ctrl.debounceTimer);
            ctrl.debounceTimer = null;
          }
          ctrl.pendingCount = 0;
          ctrl.needsServerKnownSync = false;
          ctrl.confirmedState = d.state;
          ctrl.desiredState = d.state;
          ctrl.serverKnownState = String(d.state || '').toUpperCase();
          ctrl.lastVersion = Math.max(Number(ctrl.lastVersion || 0), serverVer);
          ctrl.serverKnownVersion = Math.max(Number(ctrl.serverKnownVersion || 0), serverVer);
          if (snapRev > 0) {
            ctrl.serverKnownRevisionSeq = Math.max(Number(ctrl.serverKnownRevisionSeq || 0), snapRev);
          }
          pendingDeviceMutations.delete(d.id);
          return d;
        }
        const hasPending = ctrl.debounceTimer !== null || ctrl.pendingCount > 0;
        const pendingMut = pendingDeviceMutations.get(d.id);

        if (
          !isStaleRevision &&
          (serverVer > Number(ctrl.serverKnownVersion || 0) ||
            (snapRev > Number(ctrl.serverKnownRevisionSeq || 0) &&
              serverVer >= Number(ctrl.serverKnownVersion || 0)))
        ) {
          ctrl.serverKnownVersion = Math.max(Number(ctrl.serverKnownVersion || 0), serverVer);
          if (snapRev > 0) {
            ctrl.serverKnownRevisionSeq = Math.max(Number(ctrl.serverKnownRevisionSeq || 0), snapRev);
          }
          if (rawD.state) {
            const nextKnownSt = String(rawD.state).toUpperCase();
            ctrl.serverKnownState = nextKnownSt;
            ctrl.confirmedState = nextKnownSt;
          }
          if (hasPending && !(sameClient && serverSeq >= ctrl.seq)) {
            ctrl.needsServerKnownSync = true;
          }
        }

        if (isStaleRevision && latestSnap && Array.isArray(latestSnap.devices)) {
          const prevD = latestSnap.devices.find(x => x.id === d.id);
          if (prevD) {
            if (prevD.state) d.state = prevD.state;
            if (prevD.version !== undefined) d.version = prevD.version;
            if (prevD.last_client_seq !== undefined) d.last_client_seq = prevD.last_client_seq;
            if (prevD.last_client_id !== undefined) d.last_client_id = prevD.last_client_id;
          }
          return d;
        }

        if (hasPending && !(sameClient && serverSeq >= ctrl.seq)) {
          d.state = ctrl.desiredState;
          return d;
        }

        if (serverVer > 0 && ctrl.lastVersion > 0 && serverVer < ctrl.lastVersion) {
          const prevD = (latestSnap && Array.isArray(latestSnap.devices))
            ? latestSnap.devices.find(x => x.id === d.id)
            : null;
          d.state = (prevD && prevD.state) ? prevD.state : (ctrl.confirmedState || d.state);
          d.version = ctrl.lastVersion;
          return d;
        }

        if (
          sameClient &&
          ctrl.lastConfirmedSeq > 0 &&
          serverSeq > 0 &&
          serverSeq < ctrl.lastConfirmedSeq &&
          serverVer <= ctrl.lastVersion
        ) {
          d.state = ctrl.desiredState;
          return d;
        }

        if (pendingMut) {
          if (
            now < pendingMut.expiresAt &&
            (!d.last_client_id || sameClient) &&
            serverSeq < ctrl.seq &&
            serverVer <= ctrl.lastVersion
          ) {
            if (d.state === pendingMut.targetState && !hasPending) {
              pendingDeviceMutations.delete(d.id);
            } else {
              d.state = pendingMut.targetState;
              return d;
            }
          } else if (!hasPending) {
            pendingDeviceMutations.delete(d.id);
          }
        }

        ctrl.confirmedState = d.state;
        ctrl.serverKnownState = String(d.state || '').toUpperCase();
        if (!hasPending) {
          ctrl.desiredState = d.state;
          ctrl.needsServerKnownSync = false;
          if (sameClient && serverSeq > ctrl.seq) ctrl.seq = serverSeq;
        }
        if (sameClient && serverSeq > ctrl.lastConfirmedSeq) ctrl.lastConfirmedSeq = serverSeq;
        if (serverVer > ctrl.lastVersion) ctrl.lastVersion = serverVer;
        ctrl.serverKnownVersion = Math.max(Number(ctrl.serverKnownVersion || 0), ctrl.lastVersion);
        if (snapRev > 0) {
          ctrl.serverKnownRevisionSeq = Math.max(Number(ctrl.serverKnownRevisionSeq || 0), snapRev);
        }
        return d;
      });

      const effectiveSnapRev = isStaleRevision ? mobileLastRevisionSeq : Math.max(snapRev, mobileLastRevisionSeq);
      snap = Object.assign({}, snap, { revision_seq: effectiveSnapRev, devices: allDevices });
      latestSnap = snap;
      const filtered = allDevices.filter(d => {
        const roomLabel = d.room || ROOM_NAMES[d.id] || 'Phòng khách';
        return selectedRoomFilter === 'all' || roomLabel === selectedRoomFilter;
      });
      const visibleDevices = showAllDevices ? filtered : filtered.slice(0, 4);

      const grid = document.getElementById('devGrid');
      if (!grid) return;

      // 2. In-place DOM update without wiping grid.innerHTML
      const currentCards = Array.from(grid.querySelectorAll('[data-device-id]'));
      const visibleIds = new Set(visibleDevices.map(d => d.id));

      // Remove cards that are no longer visible (e.g. room filtering)
      currentCards.forEach((c) => {
        const id = c.getAttribute('data-device-id');
        if (!visibleIds.has(id)) {
          grid.removeChild(c);
        }
      });

      // Update existing cards or append new ones
      visibleDevices.forEach((d) => {
        const isOn = d.state === 'ON' || d.state === 'OPEN';
        const boardOffline = isMobileBoardOffline(d, snap.board_health || latestMobileBoardHealth);
        const lastSeenVi = getMobileLastSeenVi(d, snap.board_health || latestMobileBoardHealth);
        const badgeLabel = String(
          (d && d.connectivity_label_vi) ||
          (latestMobileBoardHealth && latestMobileBoardHealth.status_vi) ||
          'Mất kết nối'
        );
        const roomLabel = d.room || ROOM_NAMES[d.id] || 'Phòng khách';
        const pinShort = d.id === 'speaker_amp' ? 'D7/D3' : (d.gpio ? String(d.gpio).split(' ')[0] : '');
        const subLabel = pinShort ? `${roomLabel} · ${pinShort}` : roomLabel;
        const lastSeenText = lastSeenVi ? `Lần cuối: ${lastSeenVi}` : (boardOffline ? 'Lần cuối: --' : '');
        let card = grid.querySelector(`[data-device-id="${d.id}"]`);

        if (!card) {
          card = document.createElement('div');
          card.setAttribute('data-device-id', d.id);
          card.setAttribute('data-state', isOn ? 'on' : 'off');
          card.setAttribute('data-board-online', boardOffline ? 'false' : 'true');
          card.className = `dev-row ${isOn ? 'on' : 'off'}${boardOffline ? ' board-offline' : ''}`;
          card.innerHTML = `
            <span class="dev-icon">${ICONS[d.type] || (d.id === 'speaker_amp' ? ICONS.speaker : '<svg class="icon"><use href="#i-lamp"/></svg>')}</span>
            <div class="dev-copy">
              <div class="dev-name-row">
                <div class="dev-name">${d.name}</div>
                <span class="device-offline-badge"${boardOffline ? '' : ' hidden'}>${badgeLabel}</span>
              </div>
              <div class="dev-room">${subLabel}</div>
              <div class="device-last-seen"${boardOffline ? '' : ' hidden'}>${lastSeenText}</div>
            </div>
            <span class="switch" aria-hidden="true"></span>
          `;
          if (!card.dataset.toggleListenerBound) {
            card.dataset.toggleListenerBound = '1';
            card._toggleListenerCount = 1;
            card.addEventListener('click', (e) => {
              e.preventDefault();
              toggleDev(d.id);
            });
          }
          grid.appendChild(card);
        } else {
          // In-place update class without rebinding listener
          card.classList.toggle('on', isOn);
          card.classList.toggle('off', !isOn);
          card.classList.toggle('board-offline', boardOffline);
          card.setAttribute('data-state', isOn ? 'on' : 'off');
          card.setAttribute('data-board-online', boardOffline ? 'false' : 'true');
          const nameEl = card.querySelector('.dev-name');
          if (nameEl && nameEl.textContent !== d.name) nameEl.textContent = d.name;
          const roomEl = card.querySelector('.dev-room');
          if (roomEl && roomEl.textContent !== subLabel) roomEl.textContent = subLabel;
          const badgeEl = card.querySelector('.device-offline-badge');
          if (badgeEl) {
            badgeEl.textContent = badgeLabel;
            badgeEl.hidden = !boardOffline;
          }
          const lastSeenEl = card.querySelector('.device-last-seen');
          if (lastSeenEl) {
            lastSeenEl.textContent = lastSeenText;
            lastSeenEl.hidden = !boardOffline;
          }
        }
      });

      const online = snap.server_connected !== false;
      if (snap.authenticated === false && mobileLoggedIn) {
        updateMobileAuthUiState(false, latestMobileBoardHealth);
      } else {
        updateMobileAuthUiState(online, latestMobileBoardHealth);
      }
      if (forceBoardResync && nextBoardOnline) {
        showMobileActionError('');
      }

      if (allDevices) {
        const door = allDevices.find(d => d.id === 'main_door');
        const doorEl = document.getElementById('mobileMainDoorStatus');
        if (doorEl && door) {
          const isDoorOpen = door.state === 'OPEN';
          doorEl.textContent = isDoorOpen ? 'Đang mở' : 'Đang khóa';
          doorEl.style.color = isDoorOpen ? 'var(--danger)' : 'var(--text)';
        }
        const siren = allDevices.find(d => d.id === 'alarm_siren');
        const sirenEl = document.getElementById('mobileAlarmSirenStatus');
        if (sirenEl && siren) {
          const isSirenOn = siren.state === 'ON';
          sirenEl.textContent = isSirenOn ? 'Bật' : 'Tắt';
          sirenEl.style.color = isSirenOn ? 'var(--danger)' : 'var(--text)';
        }
      }

      if (snap.mqtt) {
        const dht = snap.mqtt.dht11_telemetry || {};
        const soil = snap.mqtt.soil_moisture_telemetry || {};
        const snd = snap.mqtt.sound_telemetry || snap.mqtt.ky037_telemetry || (snap.sensors && snap.sensors.sound) || {};
        if (dht.temp_c !== undefined) {
          const tVal = Number(dht.temp_c);
          const tSafe = Number.isFinite(tVal) ? Math.max(0, Math.min(60, tVal)) : 28.5;
          const tEl = document.getElementById('tempVal');
          if (tEl) tEl.textContent = `${tSafe}°C`;
          const dtEl = document.getElementById('mobileDisplayTemp');
          if (dtEl) dtEl.textContent = `${tSafe}°C`;
        }
        if (dht.humidity_pct !== undefined) {
          const hVal = Number(dht.humidity_pct);
          const hSafe = Number.isFinite(hVal) ? Math.max(0, Math.min(100, hVal)) : 65;
          const hEl = document.getElementById('humVal');
          if (hEl) hEl.textContent = `${hSafe}%`;
          const dhEl = document.getElementById('mobileDisplayHum');
          if (dhEl) dhEl.textContent = `${hSafe}%`;
        }
        if (soil.soil_moisture_pct !== undefined) {
          const sVal = Number(soil.soil_moisture_pct);
          const sSafe = Number.isFinite(sVal) ? Math.max(0, Math.min(100, sVal)) : 62;
          const sEl = document.getElementById('soilVal');
          if (sEl) sEl.textContent = `${sSafe}%`;
          const dsEl = document.getElementById('mobileDisplaySoil');
          if (dsEl) dsEl.textContent = `${sSafe}%`;
          const hintEl = document.getElementById('mobileDisplaySoilHint');
          if (hintEl) {
            const stTxt = soil.status_label || (sSafe < 40 ? 'Khô - Cần tưới' : (sSafe >= 70 ? 'Ẩm ướt' : 'Đủ ẩm'));
            hintEl.textContent = `${stTxt} · Bơm <40% · Tắt ≥70%`;
          }
        }
        const sndEl = document.getElementById('mobileDisplaySound');
        const sndMeta = document.getElementById('mobileDisplaySoundMeta');
        const sndCard = document.getElementById('mobileSensorSoundCard');
        const isLoud = Boolean(snd.sound_detected || snd.detected || snd.loud_sound || Number(snd.do_state) === 1);
        if (sndEl) {
          sndEl.textContent = isLoud ? 'Có tiếng động!' : 'Yên tĩnh';
        }
        if (sndCard && sndCard.classList) {
          sndCard.classList.toggle('is-alert', isLoud);
        }
        if (sndMeta) {
          const cnt = Number(snd.event_count || 0);
          sndMeta.textContent = `DO D5 · ${Number.isFinite(cnt) ? cnt : 0} sự kiện`;
        }
      }

      if (snap.away_policy && typeof snap.away_policy === 'object') {
        currentAwayPolicy = normalizeMobileAwayPolicy(snap.away_policy);
      }
      if (typeof renderMobileHouseMode === 'function') {
        renderMobileHouseMode(snap.house_mode || 'HOME', snap.away_policy, snap.current_tier);
      }

      if (typeof renderMobileAutomation === 'function') {
        renderMobileAutomation(snap);
      }
    }

    function renderMobileHouseMode(rawMode, rawPolicy, rawTier) {
      const mode = String(rawMode || currentHouseMode || 'HOME').toUpperCase() === 'AWAY' ? 'AWAY' : 'HOME';
      currentHouseMode = mode;
      if (rawPolicy && typeof rawPolicy === 'object') {
        currentAwayPolicy = normalizeMobileAwayPolicy(rawPolicy);
      }
      let resolvedTier = 0;
      if (rawTier !== undefined && rawTier !== null && rawTier !== '') {
        resolvedTier = Number(rawTier) || 0;
      } else if (latestSnap && latestSnap.current_tier !== undefined && latestSnap.current_tier !== null && latestSnap.current_tier !== '') {
        resolvedTier = Number(latestSnap.current_tier) || 0;
      } else if (mobileTier !== undefined && mobileTier !== null) {
        resolvedTier = Number(mobileTier) || 0;
      }

      const badge = document.getElementById('mobileHouseModeBadge');
      const btnHome = document.getElementById('mobileBtnHouseHome');
      const btnAway = document.getElementById('mobileBtnHouseAway');
      const btnCfg = document.getElementById('mobileBtnAwayConfig');
      const summaryEl = document.getElementById('mobileAwayPolicySummary');
      const guestBanner = document.getElementById('mobileAwayGuestLockBanner');

      if (badge) badge.textContent = mode === 'AWAY' ? 'Vắng nhà (AWAY)' : 'Ở nhà (HOME)';
      if (btnHome && btnHome.classList) btnHome.classList.toggle('accent', mode === 'HOME');
      if (btnAway && btnAway.classList) btnAway.classList.toggle('accent', mode === 'AWAY');
      if (btnCfg) btnCfg.hidden = !(mode === 'AWAY' && resolvedTier === 1);
      if (summaryEl) {
        if (mode === 'AWAY') {
          const count = Array.isArray(currentAwayPolicy.auto_close_devices) ? currentAwayPolicy.auto_close_devices.length : 0;
          const lockTxt = currentAwayPolicy.lock_guest_tier3 ? 'Khóa Khách Cấp 3' : 'Cho phép Khách Cấp 3';
          summaryEl.textContent = count > 0
            ? `Tự đóng/tắt ${count} thiết bị · ${lockTxt}.`
            : `Không tự đóng/tắt thiết bị · ${lockTxt}.`;
        } else {
          summaryEl.textContent = 'Ở nhà: giữ sinh hoạt bình thường, tạm tắt luật đi vắng.';
        }
      }
      if (guestBanner) {
        guestBanner.hidden = !(resolvedTier === 3 && mode === 'AWAY' && Boolean(currentAwayPolicy.lock_guest_tier3));
      }
    }

    function setMobileAwayPolicyFeedback(msg, isError = false, isSuccess = false) {
      const fb = document.getElementById('mobileAwayPolicyFeedback');
      if (!fb) return;
      if (!msg) {
        fb.hidden = true;
        fb.textContent = '';
        return;
      }
      fb.hidden = false;
      fb.textContent = String(msg);
      if (isError) {
        fb.style.background = '#fef2f2';
        fb.style.border = '1px solid #fecaca';
        fb.style.color = '#991b1b';
      } else if (isSuccess) {
        fb.style.background = '#ecfdf5';
        fb.style.border = '1px solid #a7f3d0';
        fb.style.color = '#065f46';
      } else {
        fb.style.background = 'var(--bg)';
        fb.style.border = '1px solid var(--line)';
        fb.style.color = 'var(--text)';
      }
    }

    function openMobileAwayPolicyModal() {
      const modal = document.getElementById('mobileAwayPolicyModal');
      if (!modal) return;
      if (_mobileAwayPolicyCloseTimer) {
        clearTimeout(_mobileAwayPolicyCloseTimer);
        _mobileAwayPolicyCloseTimer = null;
      }
      const lockEl = document.getElementById('mobileAwayLockTier3');
      if (lockEl) lockEl.checked = Boolean(currentAwayPolicy.lock_guest_tier3);
      const selected = new Set(Array.isArray(currentAwayPolicy.auto_close_devices) ? currentAwayPolicy.auto_close_devices : []);
      modal.querySelectorAll('input[name="mobileAwayDevice"]').forEach((cb) => {
        cb.checked = selected.has(cb.value);
      });
      setMobileAwayPolicyFeedback('');
      modal.hidden = false;
    }

    function closeMobileAwayPolicyModal() {
      if (_mobileAwayPolicyCloseTimer) {
        clearTimeout(_mobileAwayPolicyCloseTimer);
        _mobileAwayPolicyCloseTimer = null;
      }
      const modal = document.getElementById('mobileAwayPolicyModal');
      if (modal) modal.hidden = true;
      setMobileAwayPolicyFeedback('');
    }

    async function saveMobileAwayPolicy() {
      const modal = document.getElementById('mobileAwayPolicyModal');
      if (!modal) return false;
      const saveBtn = document.getElementById('mobileBtnSaveAwayPolicy');
      const lockEl = document.getElementById('mobileAwayLockTier3');
      const lock_guest_tier3 = Boolean(lockEl && lockEl.checked);
      const auto_close_devices = Array.from(modal.querySelectorAll('input[name="mobileAwayDevice"]:checked'))
        .map((cb) => String(cb.value || '').trim())
        .filter((id) => AWAY_DEVICE_IDS.includes(id));

      if (saveBtn) saveBtn.disabled = true;
      setMobileAwayPolicyFeedback('Đang lưu cấu hình...', false, false);
      try {
        const res = await fetch('/api/house_mode/policy', {
          method: 'POST',
          credentials: 'same-origin',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ lock_guest_tier3, auto_close_devices }),
        });
        const data = await res.json().catch(() => ({}));
        if (!res.ok || data.ok === false) {
          setMobileAwayPolicyFeedback(data.error || 'Không thể lưu cấu hình Vắng nhà.', true, false);
          return false;
        }
        currentAwayPolicy = normalizeMobileAwayPolicy(data.away_policy || { lock_guest_tier3, auto_close_devices });
        if (data.snapshot) {
          renderState(data.snapshot);
        } else {
          if (latestSnap) {
            latestSnap = Object.assign({}, latestSnap, { away_policy: currentAwayPolicy });
          }
          renderMobileHouseMode(currentHouseMode, currentAwayPolicy, latestSnap && latestSnap.current_tier);
        }
        setMobileAwayPolicyFeedback(data.reply || 'Đã lưu cấu hình chế độ Vắng nhà.', false, true);
        addLog('Cập nhật cấu hình Vắng nhà', 'device', 'Thành công');
        if (_mobileAwayPolicyCloseTimer) clearTimeout(_mobileAwayPolicyCloseTimer);
        _mobileAwayPolicyCloseTimer = setTimeout(() => {
          _mobileAwayPolicyCloseTimer = null;
          closeMobileAwayPolicyModal();
        }, 700);
        return true;
      } catch (_err) {
        setMobileAwayPolicyFeedback('Lỗi kết nối khi lưu cấu hình Vắng nhà.', true, false);
        return false;
      } finally {
        if (saveBtn) saveBtn.disabled = false;
      }
    }

    async function setMobileHouseMode(targetMode) {
      const mode = String(targetMode || 'HOME').toUpperCase() === 'AWAY' ? 'AWAY' : 'HOME';
      try {
        const res = await fetch('/api/house_mode', {
          method: 'POST',
          credentials: 'same-origin',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ mode }),
        });
        const data = await res.json().catch(() => ({}));
        if (!res.ok || data.ok === false) {
          showMobileActionError(data.error || 'Không thể đổi chế độ nhà.', false);
          return false;
        }
        if (data.away_policy && typeof data.away_policy === 'object') {
          currentAwayPolicy = normalizeMobileAwayPolicy(data.away_policy);
        }
        renderMobileHouseMode(data.house_mode || mode, data.away_policy, data.snapshot && data.snapshot.current_tier);
        if (data.snapshot) renderState(data.snapshot);
        addLog(`Chế độ nhà: ${mode}`, 'device', 'Thành công');
        return true;
      } catch (_err) {
        showMobileActionError('Lỗi kết nối khi đổi chế độ nhà.', false);
        return false;
      }
    }
    if (typeof window !== 'undefined') {
      window.renderMobileHouseMode = renderMobileHouseMode;
      window.setMobileHouseMode = setMobileHouseMode;
      window.openMobileAwayPolicyModal = openMobileAwayPolicyModal;
      window.closeMobileAwayPolicyModal = closeMobileAwayPolicyModal;
      window.saveMobileAwayPolicy = saveMobileAwayPolicy;
    }

    async function toggleDev(devId, explicitTargetState = null) {
      return scheduleMobileDeviceToggle(devId, null, explicitTargetState);
    }
    if (typeof window !== 'undefined') {
      window.toggleDev = toggleDev;
    }

    async function fetchInitial() {
      const res = await fetch('/api/state');
      const snap = await res.json();
      renderState(snap);
    }

    function showPwaVoiceResults(said, reply) {
      const emptyEl = document.getElementById('pwaVoiceEmpty');
      const resEl = document.getElementById('pwaVoiceResults');
      if (emptyEl) emptyEl.hidden = true;
      if (resEl) resEl.hidden = false;
      if (said !== null) {
        const uEl = document.getElementById('userSaidText');
        if (uEl) uEl.textContent = said;
      }
      if (reply !== null) {
        const aEl = document.getElementById('aiReply');
        if (aEl) aEl.textContent = reply;
        const rEl = document.getElementById('voiceReply');
        if (rEl) rEl.textContent = reply;
      }
      const homeBanner = document.getElementById('mobileHomeVoiceBanner');
      if (homeBanner && (said || reply)) {
        homeBanner.hidden = false;
        const curSaid = said !== null ? said : ((document.getElementById('userSaidText') || {}).textContent || '');
        const curReply = reply !== null ? reply : ((document.getElementById('aiReply') || {}).textContent || '');
        homeBanner.textContent = `Bạn nói: ${curSaid} · Phản hồi: ${curReply}`;
      }
    }

    function renderMobileDirectVoiceIndicator(listening) {
      const active = Boolean(listening);
      const badgeTxt = active ? 'Đang lắng nghe trực tiếp' : 'Nói trực tiếp';
      const subTxt = active
        ? 'Hội thoại liên tục nhiều lượt, không cần từ gọi'
        : 'VD: "Mở cửa chính", "Bật đèn phòng khách"';
      const pairs = [
        ['mobileVoiceDirectHint', 'mobileVoiceDirectBadge', 'mobileVoiceDirectSub'],
        ['mobileSheetVoiceDirectHint', 'mobileSheetVoiceDirectBadge', 'mobileSheetVoiceDirectSub'],
      ];
      for (const [hintId, badgeId, subId] of pairs) {
        const hintEl = document.getElementById(hintId);
        const badgeEl = document.getElementById(badgeId);
        const subEl = document.getElementById(subId);
        if (hintEl) {
          hintEl.classList.toggle('is-active', active);
          hintEl.setAttribute('data-listening', active ? 'true' : 'false');
        }
        if (badgeEl) badgeEl.textContent = badgeTxt;
        if (subEl) subEl.textContent = subTxt;
      }
    }

    let mobileMicPcmChunks = [];
    let mobileSpeechRec = null;
    let mobileSpeechTranscript = '';

    function startMobileSpeechRecognitionVi() {
      mobileSpeechTranscript = '';
      if (typeof window === 'undefined') return;
      const SpeechRec = window.SpeechRecognition || window.webkitSpeechRecognition;
      if (!SpeechRec) return;
      try {
        mobileSpeechRec = new SpeechRec();
        mobileSpeechRec.lang = 'vi-VN';
        mobileSpeechRec.maxAlternatives = 1;
        mobileSpeechRec.continuous = true;
        mobileSpeechRec.interimResults = true;
        mobileSpeechRec.onresult = (ev) => {
          let combined = '';
          for (let i = ev.resultIndex; i < ev.results.length; i++) {
            combined += ev.results[i][0].transcript + ' ';
          }
          const cleaned = combined.trim();
          if (cleaned) {
            mobileSpeechTranscript = cleaned;
          }
        };
        mobileSpeechRec.onerror = () => {};
        mobileSpeechRec.start();
      } catch (_) {
        mobileSpeechRec = null;
      }
    }

    function stopMobileSpeechRecognitionVi() {
      if (mobileSpeechRec) {
        try {
          mobileSpeechRec.stop();
        } catch (_) {}
        mobileSpeechRec = null;
      }
    }

    function mobileUint8ChunksToBase64(chunks) {
      let totalLen = 0;
      for (const c of chunks) totalLen += c.byteLength;
      if (totalLen === 0) return '';
      const merged = new Uint8Array(totalLen);
      let offset = 0;
      for (const c of chunks) {
        merged.set(c, offset);
        offset += c.byteLength;
      }
      let binary = '';
      const chunkStep = 8192;
      for (let i = 0; i < merged.byteLength; i += chunkStep) {
        binary += String.fromCharCode.apply(null, merged.subarray(i, i + chunkStep));
      }
      return window.btoa(binary);
    }

    let mobileOutAudioCtx = null;
    let mobileNextPlayTime = 0;

    function resampleMobileFloat32AntiAliased(rawInput, actualSr, targetSr = 16000) {
      if (!actualSr || actualSr === targetSr || !rawInput || rawInput.length === 0) {
        return rawInput;
      }
      const outLen = Math.max(1, Math.round((rawInput.length * targetSr) / actualSr));
      const output = new Float32Array(outLen);
      const ratio = rawInput.length / outLen;
      for (let i = 0; i < outLen; i++) {
        const start = i * ratio;
        const end = (i + 1) * ratio;
        const idxStart = Math.max(0, Math.floor(start));
        const idxEnd = Math.min(rawInput.length - 1, Math.ceil(end) - 1);
        if (idxEnd <= idxStart) {
          output[i] = rawInput[idxStart];
        } else {
          let sum = 0;
          let cnt = 0;
          for (let k = idxStart; k <= idxEnd; k++) {
            sum += rawInput[k];
            cnt++;
          }
          output[i] = sum / cnt;
        }
      }
      return output;
    }

    const MOBILE_ECHO_TAIL_HOLD_MS = 400;
    const mobileEchoGuard = (typeof window !== 'undefined' && window.SmartHomeEchoGuard)
      ? window.SmartHomeEchoGuard.createVoiceEchoGuard({
          tailHoldMs: MOBILE_ECHO_TAIL_HOLD_MS,
          onBargeIn: () => {
            clearMobileAudioQueue();
            if (ws && ws.readyState === WebSocket.OPEN) {
              try { ws.send(JSON.stringify({ type: 'barge_in' })); } catch (_) {}
            }
          },
        })
      : null;

    const MOBILE_AUDIO_INITIAL_PREROLL_SEC = 0.04;
    const MOBILE_SILENCE_END_MS = 600;
    const MOBILE_MAX_UTTERANCE_MS = 20000;
    const mobileActiveAudioSources = new Set();
    let mobilePlaybackGeneration = 0;

    const mobileVoiceAudioTelemetry = {
      surface: 'mobile',
      turnId: 0,
      turnActive: false,
      speechEndPerfMs: null,
      firstChunkPerfMs: null,
      lastChunkPerfMs: null,
      ttfaMs: null,
      chunkCount: 0,
      chunkGapsMs: [],
      maxWithinReplyGapMs: 0,
      underrunCount: 0,
      stutterCount: 0,
      serverMaxChunkGapMs: null,
      serverStutterCount: null,
      history: [],
    };
    if (typeof window !== 'undefined') {
      window.__voiceAudioTelemetry = mobileVoiceAudioTelemetry;
    }

    function markMobileVoiceTurnSpeechEnded() {
      mobileVoiceAudioTelemetry.speechEndPerfMs = performance.now();
    }

    function finalizeMobileVoiceAudioTurn(serverMsg) {
      if (serverMsg && typeof serverMsg === 'object') {
        if (typeof serverMsg.max_chunk_gap_ms === 'number') {
          mobileVoiceAudioTelemetry.serverMaxChunkGapMs = serverMsg.max_chunk_gap_ms;
        }
        if (typeof serverMsg.stutter_count === 'number') {
          mobileVoiceAudioTelemetry.serverStutterCount = serverMsg.stutter_count;
        }
      }
      if (mobileVoiceAudioTelemetry.turnActive) {
        mobileVoiceAudioTelemetry.history.push({
          turnId: mobileVoiceAudioTelemetry.turnId,
          ttfaMs: mobileVoiceAudioTelemetry.ttfaMs,
          chunkCount: mobileVoiceAudioTelemetry.chunkCount,
          chunkGapsMs: mobileVoiceAudioTelemetry.chunkGapsMs.slice(),
          maxWithinReplyGapMs: mobileVoiceAudioTelemetry.maxWithinReplyGapMs,
          underrunCount: mobileVoiceAudioTelemetry.underrunCount,
          stutterCount: mobileVoiceAudioTelemetry.stutterCount,
          serverMaxChunkGapMs: mobileVoiceAudioTelemetry.serverMaxChunkGapMs,
          serverStutterCount: mobileVoiceAudioTelemetry.serverStutterCount,
        });
        if (mobileVoiceAudioTelemetry.history.length > 20) {
          mobileVoiceAudioTelemetry.history.shift();
        }
      }
      mobileVoiceAudioTelemetry.turnActive = false;
    }

    function clearMobileAudioQueue() {
      mobilePlaybackGeneration += 1;
      if (mobileEchoGuard) {
        mobileEchoGuard.clearPlayback();
      }
      for (const src of mobileActiveAudioSources) {
        try {
          src.onended = null;
          src.stop(0);
        } catch (_) {}
        try {
          src.disconnect();
        } catch (_) {}
      }
      mobileActiveAudioSources.clear();
      mobileNextPlayTime = 0;
      finalizeMobileVoiceAudioTurn(null);
    }

    function isAllowedMobileAoedeMeta(meta) {
      if (!meta || typeof meta !== 'object') return true;
      const v = String(meta.audio_voice || meta.voice_name || meta.voice || '').trim();
      return !v || v.toLowerCase() === 'aoede';
    }

    function playMobilePcm24kChunk(pcm24kB64, fallbackText = '', meta = null) {
      const ttsToggle = document.getElementById('ttsSpeakToggle');
      if (ttsToggle && ttsToggle.checked === false) return false;
      if (!pcm24kB64) return false;
      if (!isAllowedMobileAoedeMeta(meta)) {
        console.warn('Blocked non-Aoede mobile audio chunk:', meta);
        return false;
      }
      try {
        const AudioCtx = window.AudioContext || window.webkitAudioContext;
        if (!AudioCtx) return false;
        if (!mobileOutAudioCtx) {
          mobileOutAudioCtx = new AudioCtx({ sampleRate: 24000 });
        }
        if (mobileOutAudioCtx.state === 'suspended') {
          try {
            Promise.resolve(mobileOutAudioCtx.resume()).catch(() => {});
          } catch (_) {}
        }
        const binaryStr = window.atob(pcm24kB64);
        const len = binaryStr.length;
        const evenLen = len - (len % 2);
        if (evenLen <= 0) return false;
        const int16Arr = new Int16Array(evenLen / 2);
        for (let i = 0; i < evenLen; i += 2) {
          int16Arr[i / 2] = binaryStr.charCodeAt(i) | (binaryStr.charCodeAt(i + 1) << 8);
        }
        const float32Arr = new Float32Array(int16Arr.length);
        for (let i = 0; i < int16Arr.length; i++) {
          float32Arr[i] = int16Arr[i] / 32768.0;
        }

        const nowPerf = performance.now();
        if (!mobileVoiceAudioTelemetry.turnActive) {
          mobileVoiceAudioTelemetry.turnId += 1;
          mobileVoiceAudioTelemetry.turnActive = true;
          mobileVoiceAudioTelemetry.firstChunkPerfMs = nowPerf;
          mobileVoiceAudioTelemetry.lastChunkPerfMs = nowPerf;
          mobileVoiceAudioTelemetry.ttfaMs = mobileVoiceAudioTelemetry.speechEndPerfMs
            ? Math.max(0, Math.round((nowPerf - mobileVoiceAudioTelemetry.speechEndPerfMs) * 10) / 10)
            : null;
          mobileVoiceAudioTelemetry.chunkCount = 1;
          mobileVoiceAudioTelemetry.chunkGapsMs = [];
          mobileVoiceAudioTelemetry.maxWithinReplyGapMs = 0;
          mobileVoiceAudioTelemetry.underrunCount = 0;
          mobileVoiceAudioTelemetry.stutterCount = 0;
          mobileVoiceAudioTelemetry.serverMaxChunkGapMs = null;
          mobileVoiceAudioTelemetry.serverStutterCount = null;
        } else {
          const gapMs = Math.max(0, Math.round((nowPerf - mobileVoiceAudioTelemetry.lastChunkPerfMs) * 10) / 10);
          mobileVoiceAudioTelemetry.chunkGapsMs.push(gapMs);
          if (gapMs > mobileVoiceAudioTelemetry.maxWithinReplyGapMs) {
            mobileVoiceAudioTelemetry.maxWithinReplyGapMs = gapMs;
          }
          if (gapMs > 300) {
            mobileVoiceAudioTelemetry.stutterCount += 1;
          }
          mobileVoiceAudioTelemetry.lastChunkPerfMs = nowPerf;
          mobileVoiceAudioTelemetry.chunkCount += 1;
        }

        const audioBuffer = mobileOutAudioCtx.createBuffer(1, float32Arr.length, 24000);
        audioBuffer.getChannelData(0).set(float32Arr);
        const source = mobileOutAudioCtx.createBufferSource();
        source.buffer = audioBuffer;
        source.connect(mobileOutAudioCtx.destination);
        mobileActiveAudioSources.add(source);
        source.onended = () => {
          mobileActiveAudioSources.delete(source);
          if (mobileEchoGuard) {
            mobileEchoGuard.noteSourceEnded();
          }
        };
        const now = mobileOutAudioCtx.currentTime;
        if (mobileNextPlayTime <= now) {
          if (mobileVoiceAudioTelemetry.chunkCount > 1 && mobileNextPlayTime > 0) {
            mobileVoiceAudioTelemetry.underrunCount += 1;
            const audibleGapMs = Math.round((now - mobileNextPlayTime) * 10000) / 10;
            if (audibleGapMs > mobileVoiceAudioTelemetry.maxWithinReplyGapMs) {
              mobileVoiceAudioTelemetry.maxWithinReplyGapMs = audibleGapMs;
            }
          }
          const mobileLeadSec = audioBuffer.duration >= 0.8
            ? (now > 0 ? 0.02 : 0.0)
            : MOBILE_AUDIO_INITIAL_PREROLL_SEC;
          mobileNextPlayTime = now + mobileLeadSec;
        }
        const scheduledMobileStartSec = mobileNextPlayTime;
        source.start(scheduledMobileStartSec);
        mobileNextPlayTime = scheduledMobileStartSec + audioBuffer.duration;
        if (mobileEchoGuard) {
          mobileEchoGuard.notePlaybackQueued(audioBuffer.duration * 1000.0, undefined, {
            samples: float32Arr,
            sampleRate: 24000,
            startOffsetMs: Math.max(0, (scheduledMobileStartSec - now) * 1000.0),
          });
          mobileEchoGuard.syncAudioContextPlayback(mobileOutAudioCtx.currentTime, mobileNextPlayTime);
        }
        stopMobileSpeechRecognitionVi();
        if (typeof window !== 'undefined') {
          const rec = {
            voice: 'Aoede',
            model: (meta && meta.audio_model) ? String(meta.audio_model) : 'gemini-3.8-live',
            source: (meta && meta.audio_source) ? String(meta.audio_source) : 'gemini_live_aoede',
            sampleRate: 24000,
            bytes: evenLen,
            text: String(fallbackText || ''),
            ts: Date.now(),
          };
          window.__aoedePlayedChunksCount = Number(window.__aoedePlayedChunksCount || 0) + 1;
          window.__lastPlayedAoedeAudio = rec;
          if (!Array.isArray(window.__aoedePlaybackHistory)) window.__aoedePlaybackHistory = [];
          window.__aoedePlaybackHistory.push(rec);
          if (window.__aoedePlaybackHistory.length > 50) window.__aoedePlaybackHistory.shift();
        }
        return true;
      } catch (_) {
        return false;
      }
    }

    function playMobilePcm24kOrSpeakVi(pcm24kB64, fallbackText, meta = null) {
      const ttsToggle = document.getElementById('ttsSpeakToggle');
      if (ttsToggle && ttsToggle.checked === false) return;
      if (pcm24kB64 && playMobilePcm24kChunk(pcm24kB64, fallbackText, meta)) {
        return;
      }
      const cleanPhrase = String(fallbackText || '').trim();
      if (cleanPhrase && typeof fetch === 'function') {
        fetch('/api/voice/aoede_stream', {
          method: 'POST',
          credentials: 'same-origin',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ phrase: cleanPhrase }),
        })
          .then(async (r) => {
            if (!r || !r.ok || !r.body || typeof r.body.getReader !== 'function') {
              throw new Error('aoede_stream unavailable');
            }
            const reader = r.body.getReader();
            const decoder = new TextDecoder();
            let buf = '';
            let played = 0;
            while (true) {
              const { value, done } = await reader.read();
              if (done) break;
              buf += decoder.decode(value, { stream: true });
              const lines = buf.split('\n');
              buf = lines.pop() || '';
              for (const ln of lines) {
                const s = ln.trim();
                if (!s) continue;
                try {
                  const ev = JSON.parse(s);
                  if (ev && ev.type === 'audio_chunk' && ev.pcm24k_b64 && isAllowedMobileAoedeMeta(ev)) {
                    playMobilePcm24kChunk(ev.pcm24k_b64, cleanPhrase, ev);
                    played += 1;
                  }
                } catch (_) {}
              }
            }
            if (played === 0) throw new Error('empty stream');
          })
          .catch(() => {
            fetch('/api/voice/aoede_phrase', {
              method: 'POST',
              credentials: 'same-origin',
              headers: { 'Content-Type': 'application/json' },
              body: JSON.stringify({ phrase: cleanPhrase }),
            })
              .then((r) => (r && r.ok ? r.json() : null))
              .then((d) => {
                if (d && d.pcm24k_b64 && isAllowedMobileAoedeMeta(d)) {
                  playMobilePcm24kChunk(d.pcm24k_b64, cleanPhrase, d);
                }
              })
              .catch(() => {});
          });
      }
      // Chỉ phát âm thanh 24kHz PCM từ giọng Aoede của Gemini Live (tuyệt đối không dùng browser speechSynthesis)
    }

    function presentMobileVoiceMetaUi(response, data, payload) {
      const badge = document.getElementById('voiceStateBadge');
      const saidText = data.recognized_text || payload?.transcript || 'Khẩu lệnh giọng nói';
      const isUnauth = response.status === 401 || data.authenticated === false;
      const blocked = isUnauth || data.authorized === false || data.rbac_blocked;
      const isPrompt = data.requires_confirmation || data.needs_clarification || data.kind === 'small_talk';
      const isError = Boolean(blocked || (!isPrompt && !data.cancelled && (!isHttpOk(response) || data.ok === false)));
      let spokenReply = data.exact_spoken_reply || data.reply_text || data.reply || '';
      let state = 'Sẵn sàng';
      let logStatus = 'Thành công';
      if (isError) {
        state = isUnauth ? 'Chưa đăng nhập' : 'Thất bại';
        logStatus = 'Thất bại';
        spokenReply ||= data.rejection_speech || data.error || (isUnauth
          ? 'Vui lòng đăng nhập trước khi sử dụng điều khiển giọng nói.'
          : response.status === 403
            ? 'Bạn không có quyền thực hiện lệnh giọng nói này.'
            : response.status === 503
              ? 'Thiết bị đang mất kết nối.'
              : 'Không thể xử lý lệnh giọng nói.');
      } else if (data.silent) {
        logStatus = 'Không có lệnh';
      } else if (data.cancelled) {
        spokenReply ||= 'Đã hủy.';
        state = logStatus = 'Đã hủy';
      } else if (data.requires_confirmation) {
        spokenReply ||= data.prompt_question || "Bạn muốn thực hiện thao tác này? Nói 'có' để xác nhận.";
        state = logStatus = 'Chờ xác nhận';
      } else if (isPrompt) {
        spokenReply ||= data.prompt_question || 'Chào bạn, tôi nghe.';
        logStatus = data.kind === 'small_talk' ? 'Trò chuyện' : 'Cần làm rõ';
      } else {
        spokenReply ||= 'Đã thực hiện.';
      }
      if (badge) badge.textContent = state;
      if (!data.silent) showPwaVoiceResults(saidText, spokenReply);
      if (!isUnauth) showMobileActionError(isError ? spokenReply : '', false);
      if (data.snapshot && !isUnauth) {
        renderState(data.snapshot);
        if (!isError) publishMobileRealtimeSync(data.snapshot);
      }
      const shouldSpeak = !isUnauth && !data.silent && !data.ask_repeat && data.should_reply !== false;
      return { saidText, spokenReply, shouldSpeak, isError, isUnauth, logStatus };
    }

    async function executeMobileVoiceCommandHttp(payload) {
      const badge = document.getElementById('voiceStateBadge');
      if (!mobileLoggedIn) {
        const msg = 'Vui lòng đăng nhập trước khi sử dụng điều khiển giọng nói.';
        if (badge) badge.textContent = 'Chưa đăng nhập';
        showPwaVoiceResults(null, msg);
        showMobileActionError(msg, true);
        openMobileLoginGate(true);
        return { ok: false, authorized: false, error: msg };
      }
      if (!mobileVoiceAudioTelemetry.turnActive) {
        markMobileVoiceTurnSpeechEnded();
      }
      if (badge) badge.textContent = 'Đang xử lý';
      try {
        const generation = ++mobilePlaybackGeneration;
        const reqBody = Object.assign({ from_voice: true }, payload || {});
        const toggle = document.getElementById('ttsSpeakToggle');
        reqBody.play_audio = reqBody.play_audio !== false && (!toggle || toggle.checked !== false);
        let uiState;
        const { data, response, streamed } = await window.postVoiceCommand(
          reqBody,
          (meta, res) => {
            uiState = presentMobileVoiceMetaUi(res, meta, payload);
            return uiState.shouldSpeak;
          },
          (pcm, evMeta) => {
            if (generation === mobilePlaybackGeneration) playMobilePcm24kChunk(pcm, uiState.spokenReply, evMeta);
          }
        );
        addLog(uiState.saidText, 'voice', uiState.logStatus);
        if (uiState.isUnauth) {
          handleMobileUnauthorized(uiState.spokenReply);
        }
        if (generation === mobilePlaybackGeneration && reqBody.play_audio && uiState.shouldSpeak) {
          if (!streamed) playMobilePcm24kOrSpeakVi(data.pcm24k_b64, uiState.spokenReply, data);
          finalizeMobileVoiceAudioTurn(null);
        }
        if (!uiState.isError && !data.snapshot && !data.silent) {
          await fetchInitial();
          publishMobileRealtimeSync(null);
        }
        return uiState.isError
          ? Object.assign({ ok: false, authorized: false, _httpStatus: response.status, error: uiState.spokenReply }, data)
          : data;
      } catch (err) {
        if (badge) badge.textContent = 'Thất bại';
        showPwaVoiceResults(null, 'Lỗi kết nối máy chủ khi gửi lệnh giọng nói.');
        return { ok: false, authorized: false, error: String(err) };
      }
    }
    if (typeof window !== 'undefined') {
      window.executeMobileVoiceCommandHttp = executeMobileVoiceCommandHttp;
    }

    async function toggleMobileVoiceListen() {
      const badge = document.getElementById('voiceStateBadge');
      const label = document.getElementById('btnMobileMicLabel');
      if (!mobileLoggedIn) {
        isMobileListening = false;
        if (badge) badge.textContent = 'Chưa đăng nhập';
        if (label) label.textContent = 'Bắt đầu nói';
        const msg = 'Vui lòng đăng nhập trước khi sử dụng điều khiển giọng nói.';
        showPwaVoiceResults(null, msg);
        showMobileActionError(msg, true);
        openMobileLoginGate(true);
        return;
      }
      isMobileListening = !isMobileListening;

      if (!isMobileListening) {
        if (badge) badge.textContent = 'Sẵn sàng';
        if (label) label.textContent = 'Bắt đầu nói';
        renderMobileDirectVoiceIndicator(false);
        stopMobileSpeechRecognitionVi();
        if (mobileAudioProcessor) {
          mobileAudioProcessor.disconnect();
          mobileAudioProcessor = null;
        }
        if (mobileMediaStream) {
          mobileMediaStream.getTracks().forEach(t => t.stop());
          mobileMediaStream = null;
        }
        if (mobileAudioContext) {
          mobileAudioContext.close();
          mobileAudioContext = null;
        }
        if (isMobileGeminiLiveReady()) {
          ws.send(JSON.stringify({ type: 'mic_speech_ended', stream_end: true }));
        } else {
          const chunks = mobileMicPcmChunks.slice(0);
          mobileMicPcmChunks = [];
          const transcriptHint = (mobileSpeechTranscript || '').trim();
          mobileSpeechTranscript = '';
          const pcm16k_b64 = chunks.length > 0 ? mobileUint8ChunksToBase64(chunks) : '';
          if (!pcm16k_b64 && !transcriptHint) {
            if (badge) badge.textContent = 'Thất bại';
            showPwaVoiceResults(null, 'Không thu được âm thanh micro hoặc kết nối giọng nói chưa sẵn sàng.');
            return;
          }
          await executeMobileVoiceCommandHttp({
            pcm16k_b64: pcm16k_b64 || undefined,
            transcript: transcriptHint || undefined,
            is_live_mic: true,
            from_voice: true,
          });
        }
        return;
      }

      if (badge) badge.textContent = 'Đang nghe';
      if (label) label.textContent = 'Dừng nghe';
      renderMobileDirectVoiceIndicator(true);
      mobileMicPcmChunks = [];
      if (!isMobileGeminiLiveReady()) {
        startMobileSpeechRecognitionVi();
      }

      try {
        if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
          isMobileListening = false;
          stopMobileSpeechRecognitionVi();
          if (badge) badge.textContent = 'Thất bại';
          if (label) label.textContent = 'Bắt đầu nói';
          showPwaVoiceResults(null, 'Trình duyệt không hỗ trợ thu âm micro.');
          openMobileMicPermissionModal();
          return;
        }

        const mobileMicConstraints = (typeof window !== 'undefined' && window.SmartHomeEchoGuard)
          ? window.SmartHomeEchoGuard.getStandardMicConstraints({ channelCount: 1, sampleRate: 16000 })
          : {
              audio: {
                channelCount: 1,
                sampleRate: 16000,
                echoCancellation: true,
                noiseSuppression: true,
                autoGainControl: false,
              },
            };
        mobileMediaStream = await navigator.mediaDevices.getUserMedia(mobileMicConstraints);
        mobileAudioContext = new (window.AudioContext || window.webkitAudioContext)({ sampleRate: 16000 });
        if (mobileAudioContext.state === 'suspended') {
          await mobileAudioContext.resume();
        }
        const source = mobileAudioContext.createMediaStreamSource(mobileMediaStream);
        mobileAudioProcessor = mobileAudioContext.createScriptProcessor(1024, 1, 1);
        let mobileNoiseFloorRms = 0.003;
        let mobileWasSpeaking = false;
        let mobileSpeechStartMs = 0;
        let mobileSilenceStartMs = 0;
        let mobilePreRollChunks = [];
        const sendMobileLiveBytes = (bytesArr, isSpFlag, isBargeFlag) => {
          if (!isMobileGeminiLiveReady() || !bytesArr || !bytesArr.byteLength) return;
          let binary = '';
          for (let i = 0; i < bytesArr.byteLength; i++) {
            binary += String.fromCharCode(bytesArr[i]);
          }
          ws.send(JSON.stringify({
            type: 'mic_chunk',
            pcm16k_b64: window.btoa(binary),
            is_speech: Boolean(isSpFlag),
            barge_in: Boolean(isBargeFlag),
          }));
        };
        mobileAudioProcessor.onaudioprocess = (e) => {
          if (!isMobileListening) return;
          const rawInput = e.inputBuffer.getChannelData(0);
          const actualSr = mobileAudioContext ? mobileAudioContext.sampleRate : 16000;
          const input = resampleMobileFloat32AntiAliased(rawInput, actualSr, 16000);
          let sumSq = 0;
          const pcm16 = new Int16Array(input.length);
          for (let i = 0; i < input.length; i++) {
            const s = Math.max(-1, Math.min(1, input[i]));
            sumSq += s * s;
            pcm16[i] = s < 0 ? s * 0x8000 : s * 0x7fff;
          }
          const rms = input.length ? Math.sqrt(sumSq / input.length) : 0;
          let bargeInTriggered = false;
          if (mobileEchoGuard) {
            if (mobileOutAudioCtx) {
              mobileEchoGuard.syncAudioContextPlayback(mobileOutAudioCtx.currentTime, mobileNextPlayTime);
            }
            const gate = mobileEchoGuard.evaluateMicFrame({
              rms: rms,
              frameDurationMs: (input.length / 16000.0) * 1000.0,
              samples: input,
              sampleRate: 16000,
            });
            if (!gate.allowSend) {
              mobileWasSpeaking = false;
              mobileSilenceStartMs = 0;
              return;
            }
            bargeInTriggered = Boolean(gate.bargeInTriggered);
          } else if (
            mobileOutAudioCtx &&
            mobileNextPlayTime > 0 &&
            mobileOutAudioCtx.currentTime < mobileNextPlayTime + (MOBILE_ECHO_TAIL_HOLD_MS / 1000.0)
          ) {
            mobileWasSpeaking = false;
            mobileSilenceStartMs = 0;
            return;
          }
          const mobileSpeechThreshold = Math.min(0.04, Math.max(0.0045, mobileNoiseFloorRms * 2.2));
          const isMobileSpeech = rms > mobileSpeechThreshold || bargeInTriggered;
          if (!isMobileSpeech) {
            mobileNoiseFloorRms = Math.min(0.006, mobileNoiseFloorRms * 0.92 + rms * 0.08);
          }
          const nowMs = performance.now();
          const bytes = new Uint8Array(pcm16.buffer.slice(0));
          if (!isMobileSpeech && !mobileWasSpeaking) {
            mobilePreRollChunks.push(bytes);
            if (mobilePreRollChunks.length > 4) {
              mobilePreRollChunks.shift();
            }
            return;
          }
          if (isMobileSpeech) {
            if (!mobileWasSpeaking) {
              mobileSpeechStartMs = nowMs;
              while (mobilePreRollChunks.length > 0) {
                const pre = mobilePreRollChunks.shift();
                mobileMicPcmChunks.push(pre);
                sendMobileLiveBytes(pre, true, bargeInTriggered);
              }
            }
            mobileWasSpeaking = true;
            mobileSilenceStartMs = 0;
            mobileMicPcmChunks.push(bytes);
            if (mobileMicPcmChunks.length > 320) {
              mobileMicPcmChunks.shift();
            }
            sendMobileLiveBytes(bytes, true, bargeInTriggered);
            if (mobileSpeechStartMs > 0 && nowMs - mobileSpeechStartMs > MOBILE_MAX_UTTERANCE_MS) {
              mobileWasSpeaking = false;
              mobileSpeechStartMs = 0;
              mobileSilenceStartMs = 0;
              markMobileVoiceTurnSpeechEnded();
              if (isMobileGeminiLiveReady()) {
                ws.send(JSON.stringify({ type: 'mic_speech_ended' }));
              }
            }
          } else if (mobileWasSpeaking) {
            mobileMicPcmChunks.push(bytes);
            if (mobileMicPcmChunks.length > 320) {
              mobileMicPcmChunks.shift();
            }
            sendMobileLiveBytes(bytes, false, false);
            if (mobileSilenceStartMs === 0) {
              mobileSilenceStartMs = nowMs - (input.length / 16000.0) * 1000.0;
            }
            if (nowMs - mobileSilenceStartMs >= MOBILE_SILENCE_END_MS) {
              mobileWasSpeaking = false;
              mobileSpeechStartMs = 0;
              mobileSilenceStartMs = 0;
              markMobileVoiceTurnSpeechEnded();
              if (isMobileGeminiLiveReady()) {
                ws.send(JSON.stringify({ type: 'mic_speech_ended' }));
              }
            }
          }
        };
        source.connect(mobileAudioProcessor);
        if (typeof mobileAudioContext.createGain === 'function') {
          const mobileZeroGain = mobileAudioContext.createGain();
          mobileZeroGain.gain.value = 0;
          mobileAudioProcessor.connect(mobileZeroGain);
          mobileZeroGain.connect(mobileAudioContext.destination);
        } else {
          mobileAudioProcessor.connect(mobileAudioContext.destination);
        }
      } catch (err) {
        isMobileListening = false;
        stopMobileSpeechRecognitionVi();
        if (badge) badge.textContent = 'Thất bại';
        if (label) label.textContent = 'Bắt đầu nói';
        showPwaVoiceResults(null, 'Không thể truy cập micro. Vui lòng cấp quyền micro.');
        openMobileMicPermissionModal();
      }
    }

    async function executeMobileCommand(text, options = {}) {
      const badge = document.getElementById('voiceStateBadge');
      const fromVoice = Boolean(options === true || (options && options.fromVoice === true));
      if (!mobileLoggedIn) {
        const msg = 'Vui lòng đăng nhập trước khi sử dụng điều khiển giọng nói.';
        if (badge) badge.textContent = 'Chưa đăng nhập';
        showPwaVoiceResults(text, msg);
        showMobileActionError(msg, true);
        openMobileLoginGate(true);
        return { ok: false, error: msg };
      }
      const prevBadgeText = badge ? badge.textContent : '';
      const saidEl = document.getElementById('userSaidText');
      const replyEl = document.getElementById('aiReply');
      const emptyEl = document.getElementById('pwaVoiceEmpty');
      const resBox = document.getElementById('pwaVoiceResults');
      const prevSaid = saidEl ? saidEl.textContent : '';
      const prevReply = replyEl ? replyEl.textContent : '';
      const prevEmptyHidden = emptyEl ? emptyEl.hidden : true;
      const prevResHidden = resBox ? resBox.hidden : true;
      if (!fromVoice) {
        showPwaVoiceResults(text, 'Đang xử lý...');
        if (badge) badge.textContent = 'Đang xử lý';
      }
      try {
        const res = await fetch('/api/text_command', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ text, from_voice: fromVoice }),
        });
        const data = await res.json().catch(() => ({}));
        if (data.requires_confirmation === true && res.status !== 401 && data.authorized !== false && !data.rbac_blocked) {
          const confirmReply = data.exact_spoken_reply || data.prompt_question || data.reply || "Bạn muốn thực hiện thao tác này? Nói 'có' để xác nhận.";
          showPwaVoiceResults(text, confirmReply);
          if (badge) badge.textContent = 'Chờ xác nhận';
          showMobileActionError('');
          if (data.snapshot) {
            renderState(data.snapshot);
            publishMobileRealtimeSync(data.snapshot);
          }
          if (data.silent !== true && data.should_reply !== false) {
            playMobilePcm24kOrSpeakVi(data.pcm24k_b64, confirmReply, data);
          }
          addLog(text, 'voice', 'Chờ xác nhận');
          return data;
        }
        if ((data.needs_clarification === true || data.kind === 'small_talk') && res.status !== 401 && data.authorized !== false && !data.rbac_blocked) {
          const infoReply = data.exact_spoken_reply || data.reply || 'Chào bạn, tôi nghe.';
          showPwaVoiceResults(text, infoReply);
          if (badge) badge.textContent = 'Sẵn sàng';
          showMobileActionError('');
          if (data.snapshot) {
            renderState(data.snapshot);
            publishMobileRealtimeSync(data.snapshot);
          }
          if (data.silent !== true && data.should_reply !== false) {
            playMobilePcm24kOrSpeakVi(data.pcm24k_b64, infoReply, data);
          }
          addLog(text, 'voice', data.kind === 'small_talk' ? 'Trò chuyện' : 'Cần làm rõ');
          return data;
        }
        if (!isHttpOk(res) || data.ok === false || data.rbac_blocked) {
          if (data && data.snapshot) {
            renderState(data.snapshot);
          }
          const errReply = data.exact_spoken_reply || data.rejection_speech || data.error ||
            (res.status === 401
              ? 'Vui lòng đăng nhập để điều khiển thiết bị.'
              : res.status === 403
                ? 'Bạn không có quyền thực hiện lệnh này.'
                : res.status === 503
                  ? 'Thiết bị hiện đang mất kết nối, chưa thể điều khiển lúc này.'
                  : 'Không thể thực hiện lệnh.');
          showPwaVoiceResults(text, errReply);
          if (badge) badge.textContent = res.status === 401 ? 'Chưa đăng nhập' : 'Thất bại';
          addLog(text, 'voice', 'Thất bại');
          if (res.status === 401) {
            handleMobileUnauthorized(errReply);
          } else {
            showMobileActionError(errReply, false);
            if (data.silent !== true && data.should_reply !== false) {
              playMobilePcm24kOrSpeakVi(data.pcm24k_b64, errReply, data);
            }
          }
          return Object.assign({ ok: false, _httpStatus: res.status, error: errReply }, data);
        }
        const reply = data.exact_spoken_reply || data.reply_text || data.reply || 'Đã thực hiện lệnh.';
        showPwaVoiceResults(text, reply);
        if (badge) badge.textContent = 'Sẵn sàng';
        showMobileActionError('');
        if (data.snapshot) {
          renderState(data.snapshot);
          publishMobileRealtimeSync(data.snapshot);
        }
        if (data.silent !== true && data.should_reply !== false) {
          playMobilePcm24kOrSpeakVi(data.pcm24k_b64, reply, data);
        }
        addLog(text, 'voice', 'Thành công');
        if (!data.snapshot) {
          await fetchInitial();
          publishMobileRealtimeSync(null);
        }
        return data;
      } catch (err) {
        if (badge) badge.textContent = 'Thất bại';
        showPwaVoiceResults(text, 'Lỗi kết nối máy chủ.');
        return { ok: false, error: String(err) };
      }
    }

    document.getElementById('cmdForm').onsubmit = async (e) => {
      e.preventDefault();
      const inp = document.getElementById('cmdInput');
      const text = inp.value.trim();
      if (!text) return;
      inp.value = '';
      await executeMobileCommand(text);
    };

    const MOBILE_DEV_LABELS = {
      main_door: 'Cửa chính',
      living_room_light: 'Đèn phòng khách',
      bedroom_light: 'Đèn phòng ngủ',
      garden_pump: 'Máy bơm tưới cây',
      alarm_siren: 'Còi báo động',
      speaker_amp: 'Nguồn mạch loa PAM8403',
    };
    const MOBILE_ACT_LABELS = {
      turn_on: 'Bật',
      turn_off: 'Tắt',
      open_door: 'Mở cửa',
      close_door: 'Đóng cửa',
    };

    function escMobileHtml(val) {
      return String(val == null ? '' : val)
        .replace(/&/g, '&amp;')
        .replace(/</g, '&lt;')
        .replace(/>/g, '&gt;')
        .replace(/"/g, '&quot;')
        .replace(/'/g, '&#39;');
    }

    function setMobileAutoFeedback(msg, isErr = false) {
      const fb = document.getElementById('pwaAutoFeedback');
      if (!fb) return;
      if (!msg) {
        fb.hidden = true;
        fb.textContent = '';
        return;
      }
      fb.hidden = false;
      fb.textContent = String(msg);
      fb.style.color = isErr ? 'var(--danger)' : 'var(--accent)';
    }

    function syncMobileAutoModeFields() {
      const modeSel = document.getElementById('pwaAutoMode');
      const mode = modeSel ? modeSel.value : 'timer';
      const gTC = document.getElementById('pwaModeTimerClockGroup');
      const tInp = document.getElementById('pwaSchedTime');
      const cRow = document.getElementById('pwaClockExtraRow');
      const gRule = document.getElementById('pwaModeRuleGroup');
      const gScene = document.getElementById('pwaModeSceneGroup');
      if (gTC) gTC.hidden = mode !== 'timer' && mode !== 'clock';
      if (tInp) tInp.hidden = mode !== 'timer';
      if (cRow) cRow.hidden = mode !== 'clock';
      if (gRule) gRule.hidden = mode !== 'rule';
      if (gScene) gScene.hidden = mode !== 'scene';
      setMobileAutoFeedback('');
    }

    function renderMobileAutomation(snap) {
      if (!snap || typeof document === 'undefined') return;
      const tier = Number(snap.current_tier || mobileTier || 1);
      const uid = String(snap.current_user_id || '');
      const pol = snap.system_policies || {};
      const canTimers = tier <= 2 || Boolean(pol.tier3_can_schedule_timer);
      const canRules = tier <= 2 || Boolean(pol.tier3_can_custom_rules);

      const timers = Array.isArray(snap.timers) ? snap.timers : [];
      const schedules = Array.isArray(snap.schedules) ? snap.schedules : [];
      const rules = Array.isArray(snap.automation_rules) ? snap.automation_rules : [];
      const compoundRules = Array.isArray(snap.compound_rules) ? snap.compound_rules : [];
      const scenes = Array.isArray(snap.scenes || snap.custom_commands) ? (snap.scenes || snap.custom_commands) : [];

      const schedInline = document.getElementById('upcomingScheduleInline');
      if (schedInline) {
        if (timers.length > 0) {
          const t = timers[0];
          schedInline.textContent = `${t.device_name} · ${t.action_vi || t.action} (${t.remaining_seconds}s)`;
        } else if (schedules.length > 0) {
          const sc = schedules[0];
          const dLbl = MOBILE_DEV_LABELS[sc.device_id] || sc.device_id;
          const aLbl = MOBILE_ACT_LABELS[sc.action] || sc.action;
          schedInline.textContent = `${sc.time_hhmm} · ${aLbl} ${dLbl}`;
        } else if (rules.length > 0 || compoundRules.length > 0) {
          schedInline.textContent = `${rules.length + compoundRules.length} luật tự động đang hoạt động`;
        } else if (scenes.length > 0) {
          schedInline.textContent = `${scenes.length} ngữ cảnh tùy chỉnh`;
        } else {
          schedInline.textContent = 'Chưa có lịch';
        }
      }

      const container = document.getElementById('mobileAutoContainers');
      if (container) {
        container.hidden = timers.length === 0 && schedules.length === 0 && rules.length === 0 && compoundRules.length === 0 && scenes.length === 0;
      }

      const tWrap = document.getElementById('mobileTimersWrap');
      const tList = document.getElementById('mobileTimersList');
      if (tWrap) tWrap.hidden = timers.length === 0;
      if (tList) {
        tList.innerHTML = timers.map(t => {
          const tid = String(t.id || t.timer_id || '');
          const delBtn = (canTimers && tid)
            ? `<button type="button" class="mobile-mini-btn danger" data-mob-auto="del-timer" data-mob-id="${escMobileHtml(tid)}">Hủy</button>`
            : '';
          return `<div class="mobile-auto-item"><div class="mobile-auto-meta"><div class="mobile-auto-label">${escMobileHtml(t.device_name)} · ${escMobileHtml(t.action_vi || t.action)}</div><div class="mobile-auto-sub">${escMobileHtml(t.remaining_label || (t.remaining_seconds + 's'))}</div></div><div class="mobile-auto-actions">${delBtn}</div></div>`;
        }).join('');
      }

      const sWrap = document.getElementById('mobileSchedulesWrap');
      const sList = document.getElementById('mobileSchedulesList');
      if (sWrap) sWrap.hidden = schedules.length === 0;
      if (sList) {
        sList.innerHTML = schedules.map(sc => {
          const sid = String(sc.schedule_id || '');
          const dLbl = MOBILE_DEV_LABELS[sc.device_id] || sc.device_id;
          const aLbl = MOBILE_ACT_LABELS[sc.action] || sc.action;
          const canEdit = canTimers && (tier === 1 || String(sc.owner_user_id || '') === uid);
          const enabledFlag = Boolean(sc.enabled);
          const btns = canEdit
            ? `<button type="button" class="mobile-mini-btn" data-mob-auto="toggle-sched" data-mob-id="${escMobileHtml(sid)}" data-mob-enabled="${enabledFlag ? '1' : '0'}">${enabledFlag ? 'Tắt' : 'Bật'}</button><button type="button" class="mobile-mini-btn danger" data-mob-auto="del-sched" data-mob-id="${escMobileHtml(sid)}">Xóa</button>`
            : '';
          return `<div class="mobile-auto-item"><div class="mobile-auto-meta"><div class="mobile-auto-label">${escMobileHtml(sc.time_hhmm)} · ${escMobileHtml(aLbl)} ${escMobileHtml(dLbl)}</div><div class="mobile-auto-sub">${sc.schedule_type === 'daily' ? 'Hàng ngày' : 'Một lần'} · ${enabledFlag ? 'Bật' : 'Tạm dừng'}</div></div><div class="mobile-auto-actions">${btns}</div></div>`;
        }).join('');
      }

      const rWrap = document.getElementById('mobileRulesWrap');
      const rList = document.getElementById('mobileRulesList');
      if (rWrap) rWrap.hidden = rules.length === 0;
      if (rList) {
        rList.innerHTML = rules.map(r => {
          const rid = String(r.rule_id || '');
          const canDel = canRules && rid && (tier === 1 || String(r.owner_user_id || '') === uid);
          const btns = canDel
            ? `<button type="button" class="mobile-mini-btn danger" data-mob-auto="del-rule" data-mob-id="${escMobileHtml(rid)}">Xóa</button>`
            : '';
          const title = r.label || `Khi ${MOBILE_DEV_LABELS[r.when_device_id] || r.when_device_id} ${r.when_state} → ${MOBILE_ACT_LABELS[r.then_action] || r.then_action} ${MOBILE_DEV_LABELS[r.then_device_id] || r.then_device_id}`;
          return `<div class="mobile-auto-item"><div class="mobile-auto-meta"><div class="mobile-auto-label">${escMobileHtml(title)}</div></div><div class="mobile-auto-actions">${btns}</div></div>`;
        }).join('');
      }

      const crWrap = document.getElementById('mobileCompoundRulesWrap');
      const crList = document.getElementById('mobileCompoundRulesList');
      if (crWrap) crWrap.hidden = compoundRules.length === 0;
      if (crList) {
        crList.innerHTML = compoundRules.map(r => {
          const rid = String(r.rule_id || r.id || '');
          const isEnabled = r.enabled === undefined ? true : Boolean(r.enabled);
          const canMod = canRules && rid && (tier === 1 || String(r.owner_user_id || '') === uid);
          const btns = canMod
            ? `<button type="button" class="mobile-mini-btn" data-mob-auto="toggle-compound" data-mob-id="${escMobileHtml(rid)}" data-mob-enabled="${isEnabled ? '1' : '0'}">${isEnabled ? 'Tắt' : 'Bật'}</button><button type="button" class="mobile-mini-btn danger" data-mob-auto="del-compound" data-mob-id="${escMobileHtml(rid)}">Xóa</button>`
            : '';
          const title = r.label || r.name || rid;
          return `<div class="mobile-auto-item ${isEnabled ? '' : 'is-disabled'}"><div class="mobile-auto-meta"><div class="mobile-auto-label">${escMobileHtml(title)}</div><div class="mobile-auto-sub">${escMobileHtml(r.logic || 'AND')} · ${isEnabled ? 'Đang bật' : 'Tạm tắt'}</div></div><div class="mobile-auto-actions">${btns}</div></div>`;
        }).join('');
      }

      const cWrap = document.getElementById('mobileScenesWrap');
      const cList = document.getElementById('mobileScenesList');
      if (cWrap) cWrap.hidden = scenes.length === 0;
      if (cList) {
        cList.innerHTML = scenes.map(sc => {
          const cid = String(sc.command_id || '');
          const isEnabled = sc.enabled === undefined ? true : Boolean(sc.enabled);
          const statusLabel = isEnabled ? 'Đang bật' : 'Đang tắt';
          const stepTxt = String(sc.steps_summary || '').trim() || (Array.isArray(sc.steps) ? sc.steps : [])
            .map(s => `${MOBILE_ACT_LABELS[s.action] || s.action} ${MOBILE_DEV_LABELS[s.device_id] || s.device_id}`)
            .join(', ');
          const canMod = canRules && (tier === 1 || String(sc.owner_user_id || '') === uid);
          const modBtns = canMod
            ? `<button type="button" class="mobile-mini-btn ${isEnabled ? '' : 'accent'}" data-mob-auto="toggle-scene" data-mob-id="${escMobileHtml(cid)}" data-mob-enabled="${isEnabled ? '1' : '0'}">${isEnabled ? 'Tắt' : 'Bật'}</button><button type="button" class="mobile-mini-btn" data-mob-auto="edit-scene" data-mob-id="${escMobileHtml(cid)}">Sửa</button><button type="button" class="mobile-mini-btn danger" data-mob-auto="del-scene" data-mob-id="${escMobileHtml(cid)}">Xóa</button>`
            : '';
          return `<div class="mobile-auto-item ${isEnabled ? '' : 'is-disabled'}"><div class="mobile-auto-meta"><div class="mobile-auto-label">"${escMobileHtml(sc.phrase)}" · ${statusLabel}</div><div class="mobile-auto-sub">${escMobileHtml(stepTxt)}</div></div><div class="mobile-auto-actions"><button type="button" class="mobile-mini-btn accent" data-mob-auto="run-scene" data-mob-id="${escMobileHtml(cid)}" data-mob-enabled="${isEnabled ? '1' : '0'}">Chạy</button>${modBtns}</div></div>`;
        }).join('');
      }
    }

    function clearMobileAutoConfirmBar() {
      const oldBar = document.getElementById('mobileAutoConfirmBar');
      if (oldBar && oldBar.parentNode) oldBar.parentNode.removeChild(oldBar);
    }

    function showMobileAutoConfirmBar(pendingData, onConfirmed) {
      clearMobileAutoConfirmBar();
      const pid = String((pendingData && (pendingData.pending_id || pendingData.confirm_token)) || '');
      if (!pid) return;
      const anchor = document.getElementById('pwaScheduleForm') || document.getElementById('upcomingScheduleInline');
      const host = (anchor && anchor.parentNode) || document.getElementById('tabViewSchedule');
      if (!host) return;
      const bar = document.createElement('div');
      bar.id = 'mobileAutoConfirmBar';
      bar.className = 'mobile-auto-item';
      const meta = document.createElement('div');
      meta.className = 'mobile-auto-meta';
      const lbl = document.createElement('div');
      lbl.className = 'mobile-auto-label';
      lbl.textContent = String((pendingData && (pendingData.prompt_question || pendingData.reply || pendingData.exact_spoken_reply)) || "Bạn muốn thực hiện thao tác này? Nói 'có' để xác nhận.");
      meta.appendChild(lbl);
      const actions = document.createElement('div');
      actions.className = 'mobile-auto-actions';
      const yesBtn = document.createElement('button');
      yesBtn.type = 'button';
      yesBtn.id = 'btnMobileConfirmYes';
      yesBtn.className = 'mobile-mini-btn accent';
      yesBtn.textContent = 'Xác nhận';
      const noBtn = document.createElement('button');
      noBtn.type = 'button';
      noBtn.id = 'btnMobileConfirmNo';
      noBtn.className = 'mobile-mini-btn danger';
      noBtn.textContent = 'Hủy';
      actions.appendChild(yesBtn);
      actions.appendChild(noBtn);
      bar.appendChild(meta);
      bar.appendChild(actions);
      if (anchor && anchor.parentNode === host) {
        host.insertBefore(bar, anchor.nextSibling);
      } else {
        host.appendChild(bar);
      }

      const sendDecision = async (confirmed) => {
        yesBtn.disabled = true;
        noBtn.disabled = true;
        try {
          const res = await fetch('/api/automation/confirm', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ pending_id: pid, confirm_token: pid, confirmed }),
          });
          const data = await res.json().catch(() => ({}));
          clearMobileAutoConfirmBar();
          if (data.snapshot) renderState(data.snapshot);
          if (!confirmed) {
            showPwaVoiceResults('Tự động hóa', data.reply || 'Đã hủy.');
            addLog('Hủy thao tác tự động', 'device', 'Đã hủy');
            return;
          }
          if (!res.ok || data.ok === false) {
            setMobileAutoFeedback(data.error || 'Xác nhận thất bại.', true);
            showMobileActionError(data.error || 'Xác nhận thất bại.', false);
            return;
          }
          setMobileAutoFeedback('');
          if (typeof onConfirmed === 'function') onConfirmed(data);
          const okReply = data.reply || data.exact_spoken_reply || 'Đã xác nhận.';
          showPwaVoiceResults('Tự động hóa', okReply);
          addLog(okReply, 'device', 'Thành công');
          if (!data.snapshot) await fetchInitial();
        } catch (err) {
          clearMobileAutoConfirmBar();
          setMobileAutoFeedback(`Lỗi xác nhận: ${err}`, true);
        }
      };
      yesBtn.addEventListener('click', () => sendDecision(true));
      noBtn.addEventListener('click', () => sendDecision(false));
    }

    async function handleMobileAutoAction(act, itemId, btnEl) {
      if (!itemId) return;
      if (act === 'edit-scene') {
        const scenes = (latestSnap && (latestSnap.scenes || latestSnap.custom_commands)) || [];
        const found = scenes.find(s => String(s.command_id || '') === itemId);
        if (found) {
          const modeSel = document.getElementById('pwaAutoMode');
          const formEl = document.getElementById('pwaScheduleForm');
          if (modeSel) modeSel.value = 'scene';
          syncMobileAutoModeFields();
          if (formEl) formEl.hidden = false;
          const eInp = document.getElementById('pwaSceneEditId');
          const pInp = document.getElementById('pwaScenePhrase');
          const sInp = document.getElementById('pwaSceneSteps');
          if (eInp) eInp.value = itemId;
          if (pInp) pInp.value = found.phrase || '';
          if (sInp) {
            sInp.value = (found.steps || [])
              .map(s => `${MOBILE_ACT_LABELS[s.action] || s.action} ${MOBILE_DEV_LABELS[s.device_id] || s.device_id}`)
              .join(' rồi ');
          }
        }
        return;
      }
      let url = '';
      let method = 'DELETE';
      let body = undefined;
      if (act === 'del-timer') url = `/api/timers/${encodeURIComponent(itemId)}`;
      else if (act === 'del-sched') url = `/api/schedules/${encodeURIComponent(itemId)}`;
      else if (act === 'toggle-sched') {
        url = `/api/schedules/${encodeURIComponent(itemId)}`;
        method = 'PATCH';
        body = JSON.stringify({ enabled: btnEl && btnEl.getAttribute('data-mob-enabled') !== '1' });
      } else if (act === 'del-rule') url = `/api/rules/${encodeURIComponent(itemId)}`;
      else if (act === 'del-compound') url = `/api/compound_rules/${encodeURIComponent(itemId)}`;
      else if (act === 'toggle-compound') {
        url = `/api/compound_rules/${encodeURIComponent(itemId)}`;
        method = 'PATCH';
        body = JSON.stringify({ enabled: btnEl && btnEl.getAttribute('data-mob-enabled') !== '1' });
      }
      else if (act === 'del-scene') url = `/api/scenes/${encodeURIComponent(itemId)}`;
      else if (act === 'toggle-scene') {
        url = `/api/scenes/${encodeURIComponent(itemId)}`;
        method = 'PATCH';
        body = JSON.stringify({ enabled: btnEl && btnEl.getAttribute('data-mob-enabled') !== '1' });
      } else if (act === 'run-scene') {
        if (btnEl && btnEl.getAttribute('data-mob-enabled') === '0') {
          const scenes = (latestSnap && (latestSnap.scenes || latestSnap.custom_commands)) || [];
          const found = scenes.find(s => String(s.command_id || '') === itemId);
          const phraseLbl = (found && found.phrase) || itemId;
          showMobileActionError(`Lệnh '${phraseLbl}' hiện đang bị tắt.`, false);
          return;
        }
        url = `/api/scenes/${encodeURIComponent(itemId)}/run`;
        method = 'POST';
      }
      if (!url) return;
      const res = await fetch(url, {
        method,
        headers: body ? { 'Content-Type': 'application/json' } : {},
        body,
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok || data.ok === false) {
        showMobileActionError(data.error || 'Thao tác tự động thất bại.', false);
        addLog(`Tự động hóa: ${act}`, 'device', 'Thất bại');
        return;
      }
      if (data.requires_confirmation && (data.pending_id || data.confirm_token)) {
        showMobileAutoConfirmBar(data);
        return;
      }
      const reply = data.reply || data.exact_spoken_reply || `Đã thực hiện ${act}.`;
      showPwaVoiceResults(act === 'run-scene' ? 'Chạy ngữ cảnh' : 'Tự động hóa', reply);
      addLog(reply, 'device', 'Thành công');
      if (data.snapshot) renderState(data.snapshot);
      else await fetchInitial();
    }

    async function submitPwaSchedule(e) {
      e.preventDefault();
      const modeSel = document.getElementById('pwaAutoMode');
      const mode = modeSel ? modeSel.value : 'timer';
      const devMap = {
        'Đèn phòng khách': 'living_room_light',
        'Đèn phòng ngủ': 'bedroom_light',
        'Máy bơm tưới cây': 'garden_pump',
        'Tưới cây': 'garden_pump',
        'Nguồn mạch loa PAM8403': 'speaker_amp',
        'Cửa chính': 'main_door',
        'Còi báo động': 'alarm_siren',
      };
      const actMap = {
        'Bật': 'turn_on',
        'Tắt': 'turn_off',
        'Mở cửa': 'open_door',
        'Đóng cửa': 'close_door',
      };

      if (mode === 'timer') {
        const t = document.getElementById('pwaSchedTime').value.trim() || '10 giây nữa';
        const dev = document.getElementById('pwaSchedDevice').value;
        const act = document.getElementById('pwaSchedAction').value;
        document.getElementById('pwaScheduleForm').hidden = true;
        const mSec = t.match(/(\d+(?:\.\d+)?)/);
        const rawNum = mSec ? parseFloat(mSec[1]) : 15;
        const secVal = /phút/i.test(t) ? rawNum * 60 : (/giờ|tiếng/i.test(t) ? rawNum * 3600 : rawNum);
        const res = await fetch('/api/mobile/schedule', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            device_id: devMap[dev] || 'living_room_light',
            action: actMap[act] || (act === 'Tắt' ? 'turn_off' : 'turn_on'),
            seconds: secVal
          })
        });
        const data = await res.json();
        if (data.requires_confirmation && (data.pending_id || data.confirm_token)) {
          const schedInline = document.getElementById('upcomingScheduleInline');
          if (schedInline) schedInline.textContent = data.prompt_question || data.reply || '';
          showMobileAutoConfirmBar(data);
          return;
        }
        const reply = data.exact_spoken_reply || data.reply || data.error || 'Đã đặt lịch.';
        const schedInline = document.getElementById('upcomingScheduleInline');
        if (data.ok === false && schedInline) {
          schedInline.textContent = reply;
        }
        showPwaVoiceResults(`Hẹn ${t} ${act.toLowerCase()} ${dev.toLowerCase()}`, reply);
        addLog(`Hẹn giờ: ${dev} (${act})`, 'device', data.ok === false ? 'Thất bại' : 'Thành công');
        fetchInitial();
        return;
      }

      let url = '/api/schedules';
      let method = 'POST';
      let payload = {};
      if (mode === 'clock') {
        const dev = document.getElementById('pwaSchedDevice').value;
        const act = document.getElementById('pwaSchedAction').value;
        payload = {
          device_id: devMap[dev] || 'living_room_light',
          action: actMap[act] || 'turn_on',
          time_hhmm: (document.getElementById('pwaClockTime') && document.getElementById('pwaClockTime').value) || '07:00',
          schedule_type: (document.getElementById('pwaClockRepeat') && document.getElementById('pwaClockRepeat').value) || 'once',
        };
      } else if (mode === 'rule') {
        url = '/api/rules';
        payload = {
          when_device_id: document.getElementById('pwaRuleWhenDev').value,
          when_state: document.getElementById('pwaRuleWhenState').value,
          then_device_id: document.getElementById('pwaRuleThenDev').value,
          then_action: document.getElementById('pwaRuleThenAction').value,
        };
      } else if (mode === 'scene') {
        const editId = (document.getElementById('pwaSceneEditId') && document.getElementById('pwaSceneEditId').value.trim()) || '';
        url = editId ? `/api/scenes/${encodeURIComponent(editId)}` : '/api/scenes';
        method = editId ? 'PUT' : 'POST';
        payload = {
          phrase: (document.getElementById('pwaScenePhrase') && document.getElementById('pwaScenePhrase').value.trim()) || '',
          steps_text: (document.getElementById('pwaSceneSteps') && document.getElementById('pwaSceneSteps').value.trim()) || '',
        };
        if (!editId && payload.phrase) {
          const normKey = payload.phrase.normalize('NFC').trim().toLowerCase().replace(/\s+/g, ' ');
          const scenes = (latestSnap && (latestSnap.scenes || latestSnap.custom_commands)) || [];
          const hasDup = scenes.some(s => String(s.phrase || '').normalize('NFC').trim().toLowerCase().replace(/\s+/g, ' ') === normKey);
          if (hasDup) {
            const q = `Lệnh '${payload.phrase}' đã tồn tại. Bạn có muốn ghi đè không?`;
            setMobileAutoFeedback(q, true);
            if (!(typeof window.confirm === 'function' && window.confirm(q))) {
              setMobileAutoFeedback(`Đã hủy. Giữ nguyên lệnh '${payload.phrase}' hiện có, không ghi đè.`, true);
              return;
            }
            payload.overwrite = true;
          }
        }
      }
      const sendAutoReq = async () => {
        const r = await fetch(url, {
          method,
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(payload),
        });
        const d = await r.json().catch(() => ({}));
        return { res: r, data: d };
      };
      let { res, data } = await sendAutoReq();
      if (mode === 'scene' && method === 'POST' && !payload.overwrite && (res.status === 409 || data.duplicate === true)) {
        const q = data.error || `Lệnh '${payload.phrase}' đã tồn tại. Bạn có muốn ghi đè không?`;
        setMobileAutoFeedback(q, true);
        if (!(typeof window.confirm === 'function' && window.confirm(q))) {
          setMobileAutoFeedback(`Đã hủy. Giữ nguyên lệnh '${payload.phrase}' hiện có, không ghi đè.`, true);
          return;
        }
        payload.overwrite = true;
        ({ res, data } = await sendAutoReq());
      }
      if (!res.ok || data.ok === false) {
        setMobileAutoFeedback(data.error || 'Không thể lưu tự động hóa.', true);
        addLog(`Tự động hóa (${mode})`, 'device', 'Thất bại');
        return;
      }
      if (data.requires_confirmation && (data.pending_id || data.confirm_token)) {
        setMobileAutoFeedback(data.prompt_question || data.reply || 'Vui lòng xác nhận để lưu.', false);
        showMobileAutoConfirmBar(data, () => {
          if (document.getElementById('pwaSceneEditId')) document.getElementById('pwaSceneEditId').value = '';
          document.getElementById('pwaScheduleForm').hidden = true;
        });
        return;
      }
      setMobileAutoFeedback('');
      if (document.getElementById('pwaSceneEditId')) document.getElementById('pwaSceneEditId').value = '';
      document.getElementById('pwaScheduleForm').hidden = true;
      const okReply = data.reply || data.exact_spoken_reply || 'Đã lưu cấu hình tự động.';
      showPwaVoiceResults(`Lưu ${mode}`, okReply);
      addLog(okReply, 'device', 'Thành công');
      if (data.snapshot) renderState(data.snapshot);
      else await fetchInitial();
    }

    const btnTestDrySoilEl = document.getElementById('btnTestDrySoil');
    if (btnTestDrySoilEl) {
      btnTestDrySoilEl.onclick = async () => {
        await fetch('/api/soil_moisture', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ soil_moisture_pct: 32.0 }),
        });
        showPwaVoiceResults('Kiểm tra độ ẩm đất', 'Độ ẩm đất thấp, đã tự động bật tưới cây.');
        addLog('Tự động bật tưới cây', 'device');
        fetchInitial();
      };
    }

    function onMobileActorChange() {
      const badge = document.getElementById('mobileActorBadge');
      const form = document.getElementById('mobileAddEmailForm');
      const targetTierSel = document.getElementById('mobileTargetTierSelect');
      const msg = document.getElementById('mobileAllowlistMsg');
      const tierInfoEl = document.getElementById('mobileVoiceTierInfo');
      const regNameEl = document.getElementById('mobileVoiceRegName');

      const tier = mobileLoggedIn ? (Number(mobileTier) || 0) : 0;
      const tierDescs = {
        1: 'Cấp 1 — Chủ nhà: toàn quyền điều khiển',
        2: 'Cấp 2 — Gia đình: điều khiển cơ bản',
        3: 'Cấp 3 — Khách: quyền hạn tạm thời'
      };
      const label = mobileLoggedIn ? getMobileTierLabel(tier, mobileRole) : 'Chưa đăng nhập';

      if (badge) badge.textContent = label;
      if (tierInfoEl) tierInfoEl.textContent = tierDescs[tier] || 'Chưa đăng nhập';
      if (regNameEl) regNameEl.textContent = label;

      if (mobileLoggedIn && tier === 1) {
        if (form) form.style.display = 'grid';
        if (targetTierSel) targetTierSel.innerHTML = `<option value="2">Gia đình</option><option value="3">Khách</option>`;
        if (msg) {
          msg.style.color = 'var(--muted)';
          msg.textContent = 'Chủ nhà được thêm Gia đình và Khách.';
        }
      } else {
        if (form) form.style.display = 'none';
        if (msg) {
          msg.style.color = 'var(--danger)';
          msg.textContent = 'Chỉ Chủ nhà (Cấp 1) mới có quyền thêm thành viên.';
        }
      }
    }

    async function submitMobileAddEmail() {
      const msg = document.getElementById('mobileAllowlistMsg');
      if (!mobileLoggedIn || Number(mobileTier) !== 1) {
        if (msg) {
          msg.style.color = 'var(--danger)';
          msg.textContent = 'Chỉ Chủ nhà (Cấp 1) mới có quyền thêm thành viên.';
        }
        return;
      }
      const targetTier = parseInt((document.getElementById('mobileTargetTierSelect') || {}).value || '2', 10);
      const targetEmailEl = document.getElementById('mobileTargetEmail');
      const targetEmail = (targetEmailEl ? targetEmailEl.value : '').trim();
      if (!targetEmail) {
        if (msg) {
          msg.style.color = 'var(--danger)';
          msg.textContent = 'Vui lòng nhập email thành viên.';
        }
        return;
      }
      try {
        const res = await fetch('/api/auth3/family_allowlist/add', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            actor_email: mobileLoggedInEmail,
            target_email: targetEmail,
            target_tier: targetTier,
          }),
        });
        const data = await res.json().catch(() => ({}));
        if (isHttpOk(res) && data.ok) {
          if (msg) {
            msg.style.color = 'var(--accent)';
            msg.textContent = data.message || 'Đã lưu tài khoản thành viên.';
          }
          if (targetEmailEl) targetEmailEl.value = '';
          addLog(`Thêm quyền cho ${targetEmail}`, 'device', 'Thành công');
        } else {
          if (res.status === 401) {
            handleMobileUnauthorized('Vui lòng đăng nhập lại.');
            return;
          }
          if (msg) {
            msg.style.color = 'var(--danger)';
            msg.textContent = data.error || 'Không thể thêm tài khoản.';
          }
        }
      } catch (_) {
        if (msg) {
          msg.style.color = 'var(--danger)';
          msg.textContent = 'Lỗi kết nối máy chủ.';
        }
      }
    }

    async function submitMobileVoiceSample() {
      const box = document.getElementById('mobileVoiceRes');
      const errMsg = 'Tính năng thu mẫu giọng nói trên trình duyệt đã bị tắt.';
      if (box) {
        box.textContent = errMsg;
        box.style.color = 'var(--muted)';
      }
      return { ok: false, error: errMsg };
    }

    async function copyMobileGuestLink() {
      const url = document.getElementById('mobileQrUrlText')?.textContent || location.origin + '/guest';
      try {
        await navigator.clipboard.writeText(url);
        document.getElementById('mobileQrCountdown').textContent = 'Đã sao chép';
      } catch (e) {}
    }

    const proto = location.protocol === 'https:' ? 'wss' : 'ws';

    const isLocalMobileHost = (typeof location !== 'undefined') && (
      location.hostname === 'localhost' || location.hostname === '127.0.0.1'
    );

    const isMobileVercel = (typeof window !== 'undefined') && (
      (typeof location !== 'undefined' && Boolean((location.hostname || location.host || '').includes('vercel.app'))) ||
      Boolean(window._FORCE_HTTP_POLLING)
    );

    function connectMobileSse(explicitTicket = '') {
      if (!mobileLoggedIn || typeof EventSource === 'undefined') return;
      if (_mobileSse && _mobileSse.readyState !== 2 && !explicitTicket) return;
      closeMobileSse();
      try {
        const sseUrl = explicitTicket
          ? `/api/events?ticket=${encodeURIComponent(explicitTicket)}`
          : '/api/events';
        _mobileSse = new EventSource(sseUrl, { withCredentials: true });
        _mobileSse.onopen = () => {
          _mobileSseConnected = true;
        };
        _mobileSse.addEventListener('state_snapshot', (ev) => {
          _mobileSseConnected = true;
          try {
            const msg = JSON.parse(ev.data || '{}');
            if (msg && msg.snapshot && msg.snapshot.devices) {
              renderState(msg.snapshot);
            }
          } catch (_) {}
        });
        _mobileSse.onerror = () => {
          _mobileSseConnected = false;
          closeMobileSse();
          if (mobileLoggedIn && !_mobileSseReconnectTimer) {
            _mobileSseReconnectTimer = setTimeout(async () => {
              _mobileSseReconnectTimer = null;
              if (!mobileLoggedIn) return;
              try {
                const rT = await fetch('/api/auth/ws_ticket', { method: 'POST', credentials: 'include' });
                if (rT && rT.ok) {
                  const dT = await rT.json().catch(() => ({}));
                  if (dT && dT.ticket) {
                    connectMobileSse(dT.ticket);
                    return;
                  }
                }
              } catch (_) {}
              connectMobileSse();
            }, 250);
          }
        };
      } catch (_) {
        _mobileSseConnected = false;
      }
    }

    async function connectMobileWebSocketWithTicket() {
      if (isMobileVercel || (typeof window !== 'undefined' && window._disableWebSocket)) {
        connectMobileWebSocket();
        return;
      }
      let ticket = '';
      try {
        const rT = await fetch('/api/auth/ws_ticket', { method: 'POST', credentials: 'include' });
        if (rT && rT.ok) {
          const dT = await rT.json().catch(() => ({}));
          if (dT && dT.ticket) {
            ticket = String(dT.ticket);
          }
        }
      } catch (_) {}
      connectMobileWebSocket(ticket);
    }

    function connectMobileWebSocket(explicitTicket = '') {
      if (isMobileVercel || (typeof window !== 'undefined' && window._disableWebSocket)) {
        /* On Vercel serverless, skip WebSocket and rely on SSE + HTTP fallback */
        fetchInitial().catch(() => {});
        return;
      }

      mobileGeminiLiveConnected = false;
      const ticketStr = typeof explicitTicket === 'string' ? explicitTicket.trim() : '';
      const wsUrl = ticketStr
        ? `${proto}://${location.host}/ws?ticket=${encodeURIComponent(ticketStr)}`
        : `${proto}://${location.host}/ws`;
      try {
        ws = new WebSocket(wsUrl);
      } catch (_) {
        fetchInitial().catch(() => {});
        return;
      }
      ws.onopen = () => {
        addLog('WebSocket kết nối', 'device', 'Thành công');
      };
      ws.onmessage = (ev) => {
        const msg = JSON.parse(ev.data);
        if (msg.type === 'gemini_status') {
          mobileGeminiLiveConnected = Boolean(msg.connected === true && msg.model);
        }
        if (msg.type === 'state_snapshot') renderState(msg.snapshot);
        if (msg.type === 'house_mode_changed' && msg.house_mode) {
          if (msg.away_policy && typeof msg.away_policy === 'object') {
            currentAwayPolicy = normalizeMobileAwayPolicy(msg.away_policy);
          }
          if (latestSnap) {
            latestSnap = Object.assign({}, latestSnap, {
              house_mode: msg.house_mode,
              away_policy: currentAwayPolicy,
            });
          }
          renderMobileHouseMode(msg.house_mode, msg.away_policy, latestSnap && latestSnap.current_tier);
        }
        if (msg.type === 'away_policy_updated' && msg.away_policy) {
          currentAwayPolicy = normalizeMobileAwayPolicy(msg.away_policy);
          if (latestSnap) {
            latestSnap = Object.assign({}, latestSnap, { away_policy: currentAwayPolicy });
          }
          renderMobileHouseMode(currentHouseMode, currentAwayPolicy, latestSnap && latestSnap.current_tier);
        }
        if (msg.type === 'device_updated' && msg.device_id) {
          const devId = msg.device_id;
          const ctrl = getMobileDeviceControl(devId, msg.new_state || 'OFF');
          const msgVer = Number(msg.version || 0);
          const msgSeq = Number(msg.last_client_seq || 0);
          const msgRev = Number(msg.revision_seq || 0);
          const sameClient = Boolean(msg.last_client_id && msg.last_client_id === MOBILE_CLIENT_ID);
          const hasPending = ctrl.debounceTimer !== null || ctrl.pendingCount > 0;
          if (
            msgVer > Number(ctrl.serverKnownVersion || 0) ||
            (msgRev > Number(ctrl.serverKnownRevisionSeq || 0) && msgVer >= Number(ctrl.serverKnownVersion || 0))
          ) {
            ctrl.serverKnownVersion = Math.max(Number(ctrl.serverKnownVersion || 0), msgVer);
            if (msgRev > 0) {
              ctrl.serverKnownRevisionSeq = Math.max(Number(ctrl.serverKnownRevisionSeq || 0), msgRev);
            }
            if (msg.new_state) {
              const nextKnownSt = String(msg.new_state).toUpperCase();
              ctrl.serverKnownState = nextKnownSt;
              ctrl.confirmedState = nextKnownSt;
            }
            if (hasPending && !(sameClient && msgSeq >= ctrl.seq)) {
              ctrl.needsServerKnownSync = true;
            }
          }
          const pendingMut = pendingDeviceMutations.get(devId);
          const hasActiveHold = Boolean(
            pendingMut &&
            Date.now() < pendingMut.expiresAt &&
            (!msg.last_client_id || sameClient) &&
            msgSeq < ctrl.seq &&
            msgVer <= ctrl.lastVersion
          );
          const isStaleMsg =
            (msgRev > 0 && mobileLastRevisionSeq > 0 && msgRev < mobileLastRevisionSeq) ||
            (msgVer > 0 && ctrl.lastVersion > 0 && msgVer < ctrl.lastVersion) ||
            (sameClient && ctrl.lastConfirmedSeq > 0 && msgSeq > 0 && msgSeq < ctrl.lastConfirmedSeq && msgVer <= ctrl.lastVersion) ||
            (hasPending && !(sameClient && msgSeq >= ctrl.seq)) ||
            hasActiveHold;

          if (!isStaleMsg && msg.new_state) {
            const nextSt = String(msg.new_state).toUpperCase();
            if (msgVer > ctrl.lastVersion) ctrl.lastVersion = msgVer;
            if (msgRev > mobileLastRevisionSeq) mobileLastRevisionSeq = msgRev;
            if (sameClient && msgSeq > ctrl.lastConfirmedSeq) {
              ctrl.lastConfirmedSeq = msgSeq;
              if (msgSeq > ctrl.seq) ctrl.seq = msgSeq;
            }
            ctrl.confirmedState = nextSt;
            if (!hasPending) {
              ctrl.desiredState = nextSt;
              ctrl.needsServerKnownSync = false;
              pendingDeviceMutations.delete(devId);
            }
            if (latestSnap && Array.isArray(latestSnap.devices)) {
              const nextDevs = latestSnap.devices.map(d => {
                if (!d || d.id !== devId) return d;
                return Object.assign({}, d, {
                  state: nextSt,
                  version: msgVer > 0 ? Math.max(Number(d.version || 0), msgVer) : d.version,
                  last_client_seq: msgSeq > 0 ? msgSeq : d.last_client_seq,
                  last_client_id: msg.last_client_id || d.last_client_id,
                });
              });
              renderState(Object.assign({}, latestSnap, {
                revision_seq: msgRev > 0 ? Math.max(Number(latestSnap.revision_seq || 0), msgRev) : latestSnap.revision_seq,
                devices: nextDevs,
              }));
            } else {
              applyMobileDeviceOptimisticUI(devId, nextSt);
            }
            addLog(`${msg.device_name || devId}: ${nextSt}`, 'device');
          }
        }
        if (msg.type === 'input_transcription') {
          showPwaVoiceResults(msg.full_text, null);
        }
        if (msg.type === 'output_transcription') {
          showPwaVoiceResults(null, msg.full_text);
          const badge = document.getElementById('voiceStateBadge');
          if (badge) badge.textContent = 'Sẵn sàng';
        }
        if (msg.type === 'audio_chunk' && msg.pcm24k_b64) {
          window._lastMobileGeminiAudioChunkTs = performance.now();
          playMobilePcm24kChunk(msg.pcm24k_b64, '', msg);
        }
        if (msg.type === 'interrupted') {
          clearMobileAudioQueue();
        }
        if (msg.type === 'turn_complete') {
          finalizeMobileVoiceAudioTurn(msg);
        }
        if (msg.type === 'voice_auth_rejected') {
          const rejText = msg.rejection_speech || 'Xin lỗi, bạn không có quyền thực hiện lệnh này.';
          showPwaVoiceResults(msg.label || null, rejText);
        }
      };
      ws.onclose = () => {
        mobileGeminiLiveConnected = false;
        fetch('/api/state')
          .then(r => (r.ok ? r.json() : Promise.reject()))
          .then(d2 => {
            updateMobileAuthUiState(d2 && d2.server_connected !== false);
            renderState(d2);
          })
          .catch(() => {
            updateMobileAuthUiState(false);
          });
        /* Auto-reconnect fast on direct server hosts when logged in */
        if (!isMobileVercel) {
          setTimeout(() => { if (mobileLoggedIn) connectMobileWebSocketWithTicket(); }, 250);
        }
      };
      ws.onerror = () => {};
    }

    function updateMobileQrCountdownLabel(rem) {
      const cdEl = document.getElementById('mobileQrCountdown');
      if (cdEl) {
        cdEl.textContent = `Đổi mã sau ${rem}s`;
        cdEl.style.color = rem <= 3 ? 'var(--danger)' : 'var(--muted)';
      }
    }

    async function refreshMobileQr10s() {
      // Auto QR polling disabled; Owner creates invites explicitly via POST /api/auth3/guest_invites with PIN
      return;
    }

    let mobileCurrentInviteId = '';
    let mobileQrCountdownTimer = null;

    function setMobileQrStatusTone(statusText, tone = 'info') {
      const statusEl = document.getElementById('mobileQrInviteStatus');
      if (!statusEl) return;
      statusEl.textContent = statusText || '';
      statusEl.classList.remove('is-success', 'is-error', 'is-warning');
      if (tone === 'success') statusEl.classList.add('is-success');
      else if (tone === 'error') statusEl.classList.add('is-error');
      else if (tone === 'warning') statusEl.classList.add('is-warning');
    }

    function setMobileQrBadge(statusKey, summaryText, badgeText) {
      const clsMap = {
        idle: 'mobile-qr-badge-idle',
        active: 'mobile-qr-badge-active',
        warning: 'mobile-qr-badge-warning',
        expired: 'mobile-qr-badge-expired',
        revoked: 'mobile-qr-badge-revoked',
        used: 'mobile-qr-badge-used',
      };
      const cls = clsMap[statusKey] || 'mobile-qr-badge-idle';
      ['mobileQrCountdown', 'mobileQrStatusBadge'].forEach((id) => {
        const el = document.getElementById(id);
        if (!el) return;
        el.classList.remove(
          'mobile-qr-badge-idle',
          'mobile-qr-badge-active',
          'mobile-qr-badge-warning',
          'mobile-qr-badge-expired',
          'mobile-qr-badge-revoked',
          'mobile-qr-badge-used'
        );
        el.classList.add('mobile-qr-badge', cls);
      });
      const cdEl = document.getElementById('mobileQrCountdown');
      const stEl = document.getElementById('mobileQrStatusBadge');
      if (cdEl && summaryText) cdEl.textContent = summaryText;
      if (stEl && badgeText) stEl.textContent = badgeText;
    }

    function formatMobileQrCountdown(secRem) {
      const s = Math.max(0, Math.floor(secRem));
      const d = Math.floor(s / 86400);
      const h = Math.floor((s % 86400) / 3600);
      const m = Math.floor((s % 3600) / 60);
      const r = s % 60;
      const p = (n) => String(n).padStart(2, '0');
      if (d > 0) return `${d} ngày ${p(h)}:${p(m)}:${p(r)}`;
      if (h > 0) return `${p(h)}:${p(m)}:${p(r)}`;
      return `${p(m)}:${p(r)}`;
    }

    function startMobileQrCountdown(expiresAtSec) {
      if (mobileQrCountdownTimer) {
        clearInterval(mobileQrCountdownTimer);
        mobileQrCountdownTimer = null;
      }
      const pill = document.getElementById('mobileQrCountdownPill');
      const pillTxt = document.getElementById('mobileQrCountdownText');
      if (!expiresAtSec || !Number.isFinite(Number(expiresAtSec))) {
        if (pill) pill.hidden = true;
        return;
      }
      const expMs = Number(expiresAtSec) * 1000;
      const tick = () => {
        const remSec = Math.floor((expMs - Date.now()) / 1000);
        if (pill) pill.hidden = false;
        if (remSec <= 0) {
          clearInterval(mobileQrCountdownTimer);
          mobileQrCountdownTimer = null;
          if (pill) {
            pill.classList.remove('is-warning');
            pill.classList.add('is-expired');
          }
          if (pillTxt) pillTxt.textContent = 'Mã QR đã hết hạn';
          setMobileQrBadge('expired', 'Hết hạn', 'Hết hạn');
          setMobileQrStatusTone('Mã QR đã hết hạn. Bấm Làm mới để tạo mã mới.', 'warning');
          const frame = document.getElementById('mobileQrSvgContainer');
          if (frame) frame.classList.remove('is-active');
          return;
        }
        const warn = remSec <= 120;
        const fmt = formatMobileQrCountdown(remSec);
        if (pill) {
          pill.classList.toggle('is-warning', warn);
          pill.classList.remove('is-expired');
        }
        if (pillTxt) pillTxt.textContent = `Còn hiệu lực · ${fmt}`;
        setMobileQrBadge(warn ? 'warning' : 'active', fmt, warn ? 'Sắp hết hạn' : 'Còn hiệu lực');
      };
      tick();
      mobileQrCountdownTimer = setInterval(tick, 1000);
    }

    async function shareMobileGuestLink() {
      const urlEl = document.getElementById('mobileQrUrlText');
      const url = urlEl ? String(urlEl.textContent || '').trim() : '';
      if (!url) {
        setMobileQrStatusTone('Chưa có liên kết mời để chia sẻ. Hãy tạo mã QR trước.', 'warning');
        return;
      }
      if (typeof navigator !== 'undefined' && typeof navigator.share === 'function') {
        try {
          await navigator.share({
            title: 'Lời mời Nhà thông minh',
            text: 'Mở liên kết này để điều khiển thiết bị trong nhà (dùng một lần):',
            url: url,
          });
          setMobileQrStatusTone('Đã chia sẻ liên kết mời thành công.', 'success');
          return;
        } catch (err) {
          if (err && err.name === 'AbortError') return;
        }
      }
      copyMobileGuestLink();
      setMobileQrStatusTone('Đã sao chép liên kết mời để bạn dán và chia sẻ.', 'success');
    }

    async function revokeMobileGuestInvite() {
      if (!mobileCurrentInviteId) {
        setMobileQrStatusTone('Chưa có mã QR đang hoạt động để hủy.', 'warning');
        return;
      }
      try {
        const res = await fetch(`/api/auth3/guest_invites/${encodeURIComponent(mobileCurrentInviteId)}/revoke`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          credentials: 'include',
          body: '{}',
        });
        const d = await res.json().catch(() => ({}));
        if (res.ok && d.ok) {
          mobileCurrentInviteId = '';
          if (mobileQrCountdownTimer) {
            clearInterval(mobileQrCountdownTimer);
            mobileQrCountdownTimer = null;
          }
          const revBtn = document.getElementById('mobileBtnRevokeGuestQr');
          if (revBtn) revBtn.disabled = true;
          const linkEl = document.getElementById('mobileQrOpenLink');
          if (linkEl) linkEl.style.display = 'none';
          const urlEl = document.getElementById('mobileQrUrlText');
          if (urlEl) urlEl.textContent = '';
          const pill = document.getElementById('mobileQrCountdownPill');
          if (pill) pill.hidden = true;
          const frame = document.getElementById('mobileQrSvgContainer');
          if (frame) frame.classList.remove('is-active');
          const guestBadge = document.getElementById('mobileQrGuestNameBadge');
          if (guestBadge) {
            guestBadge.textContent = '';
            guestBadge.hidden = true;
          }
          setMobileQrBadge('revoked', 'Đã hủy', 'Đã hủy');
          setMobileQrStatusTone('Đã hủy mã mời hiện tại.', 'warning');
        } else {
          setMobileQrStatusTone(d.error || 'Không thể hủy mã mời.', 'error');
        }
      } catch (_) {
        setMobileQrStatusTone('Lỗi kết nối khi hủy mã mời.', 'error');
      }
    }

    async function createMobileGuestInvite() {
      const btn = document.getElementById('mobileBtnCreateGuestQr');
      if (!mobileLoggedIn || Number(mobileTier) !== 1) {
        setMobileQrStatusTone('Chỉ Chủ nhà (Cấp 1) mới có quyền tạo lời mời QR.', 'error');
        return;
      }
      const durSel = document.getElementById('mobileGuestDurSelect');
      const tierSel = document.getElementById('mobileQrInviteTierSelect');
      const pinEl = document.getElementById('mobileQrPinInput');
      const pinConfEl = document.getElementById('mobileQrPinConfirmInput');
      const guestNameEl = document.getElementById('mobileQrGuestNameInput');
      const dur = durSel ? durSel.value : '1d';
      const ttlMap = { '10m': 600, '1h': 3600, '1d': 86400, '2d': 172800, '1w': 604800, '1m': 2592000, '1y': 31536000 };
      const ttlSec = ttlMap[dur] || 86400;
      const inviteTier = parseInt((tierSel ? tierSel.value : '3') || '3', 10);
      const pin = (pinEl ? pinEl.value : '').trim();
      const pinConfirm = (pinConfEl ? pinConfEl.value : '').trim();
      const guestName = (guestNameEl ? guestNameEl.value : '').trim().slice(0, 80);

      if (!/^\d{4,6}$/.test(pin)) {
        setMobileQrStatusTone('Vui lòng nhập mã PIN Chủ nhà gồm 4–6 chữ số.', 'error');
        return;
      }
      if (btn) { btn.disabled = true; btn.textContent = 'Đang tạo mã...'; }
      try {
        const res = await fetch('/api/auth3/guest_invites', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            tier: inviteTier,
            ttl_sec: ttlSec,
            duration: dur,
            duration_code: dur,
            pin: pin,
            pin_confirm: pinConfirm || pin,
            guest_name: guestName,
          }),
        });
        const d = await res.json().catch(() => ({}));
        if (!isHttpOk(res) || !d.ok) {
          setMobileQrStatusTone(d.error || 'Không thể tạo lời mời QR.', 'error');
        } else {
          mobileCurrentInviteId = d.invite_id || '';
          const inviteUrl = d.public_guest_url || d.full_url || d.qr_url || d.url || (`/guest?token=${encodeURIComponent(d.token || '')}`);
          const tokEl = document.getElementById('mobileQrTokenText');
          const urlEl = document.getElementById('mobileQrUrlText');
          const linkEl = document.getElementById('mobileQrOpenLink');
          const revBtn = document.getElementById('mobileBtnRevokeGuestQr');
          const expStr = d.expires_at ? new Date(Number(d.expires_at) * 1000).toLocaleString('vi-VN', { hour12: false }) : '';
          const durStr = String(d.duration_label || d.duration_code || dur || '').trim();
          if (tokEl) tokEl.textContent = `${d.token || ''}`;
          if (urlEl) urlEl.textContent = inviteUrl;
          if (linkEl) {
            linkEl.href = inviteUrl;
            linkEl.style.display = 'inline-flex';
          }
          if (revBtn) revBtn.disabled = !mobileCurrentInviteId;
          const qrContainer = document.getElementById('mobileQrSvgContainer');
          if (d.qr_svg && qrContainer) {
            qrContainer.innerHTML = d.qr_svg;
            qrContainer.classList.add('is-active');
            const svgEl = qrContainer.querySelector('svg');
            if (svgEl) {
              svgEl.id = 'mobileDynamicQrSvg';
              svgEl.setAttribute('width', '184');
              svgEl.setAttribute('height', '184');
              svgEl.style.width = '184px';
              svgEl.style.height = '184px';
              svgEl.style.display = 'block';
            }
          }
          startMobileQrCountdown(d.expires_at);
          const resolvedGuestName = String(d.guest_name || guestName || '').trim();
          const guestBadge = document.getElementById('mobileQrGuestNameBadge');
          if (guestBadge) {
            guestBadge.textContent = resolvedGuestName ? ('Khách mời: ' + resolvedGuestName) : '';
            guestBadge.hidden = !resolvedGuestName;
          }
          const guestLabel = resolvedGuestName ? (' · Khách: ' + resolvedGuestName) : '';
          setMobileQrStatusTone(
            durStr
              ? (`Đã tạo lời mời QR dùng một lần (${durStr}${expStr ? ', hết hạn ' + expStr : ''}${guestLabel}).`)
              : (`Đã tạo lời mời QR dùng một lần thành công${guestLabel}.`),
            'success'
          );
        }
      } catch (_) {
        setMobileQrStatusTone('Lỗi kết nối khi tạo lời mời QR.', 'error');
      }
      if (btn) { btn.disabled = false; btn.textContent = 'Tạo lời mời QR'; }
    }

    async function pollMobileSecurityAndTimers(force = false) {
      if (!mobileLoggedIn) {
        updateMobileAuthUiState(false);
        return;
      }
      if (mobilePollInFlight && !force) return;
      mobilePollInFlight = true;
      try {
        const r2 = await fetch('/api/state', { credentials: 'same-origin' });
        if (r2.status === 401) {
          handleMobileUnauthorized('Phiên đăng nhập đã hết hạn.');
          return;
        }
        const d2 = await r2.json().catch(() => ({}));
        if (r2.ok && d2 && d2.devices) {
          renderState(d2);
        }
        const schedInline = document.getElementById('upcomingScheduleInline');
        if (schedInline && d2.timers) {
          if (d2.timers.length > 0) {
            const t = d2.timers[0];
            schedInline.textContent = `${t.device_name} · ${t.action_vi || t.action} (${t.remaining_seconds}s)`;
          } else {
            schedInline.textContent = 'Chưa có lịch';
          }
        }
        const nowMs = Date.now();
        if (mobileLoggedIn && Number(mobileTier) === 1 && (force || (nowMs - _lastMobileOverviewPollMs) >= 10000)) {
          _lastMobileOverviewPollMs = nowMs;
          try {
            const r1 = await fetch('/api/auth3/overview', { credentials: 'same-origin' });
            if (r1.ok) {
              const d1 = await r1.json();
              const stBadge = document.getElementById('mobileStrikeBadge');
              if (stBadge && d1.security_status) {
                const st = d1.security_status;
                const fails = st.failed_voice_attempts ?? st.failed_attempts ?? 0;
                const maxAtt = st.max_attempts ?? 3;
                stBadge.textContent = `${fails}/${maxAtt}`;
              }
            }
          } catch (_) {}
        }
      } catch (e) {
        updateMobileAuthUiState(false);
      } finally {
        mobilePollInFlight = false;
      }
    }

    function onMobileQrInviteTierChange() {
      const statusEl = document.getElementById('mobileQrInviteStatus');
      if (statusEl) statusEl.textContent = '';
    }

    let _lastMobileOverviewPollMs = 0;
    let _mobilePollTick = 0;
    let _mobileAppInited = false;
    function initMobileApp() {
      if (_mobileAppInited) return;
      _mobileAppInited = true;
      if (isMobileVercel || (typeof window !== 'undefined' && window._disableWebSocket)) {
        connectMobileWebSocket();
      } else {
        connectMobileWebSocketWithTicket();
      }
      connectMobileSse();
      fetchInitial().catch(() => {});
      renderMobileHistory();
      const mobAutoModeEl = document.getElementById('pwaAutoMode');
      if (mobAutoModeEl) {
        mobAutoModeEl.addEventListener('change', syncMobileAutoModeFields);
      }
      const mobSecSched = document.getElementById('secSchedule');
      if (mobSecSched) {
        mobSecSched.addEventListener('click', (ev) => {
          const btn = ev.target && ev.target.closest ? ev.target.closest('[data-mob-auto]') : null;
          if (!btn) return;
          const act = btn.getAttribute('data-mob-auto') || '';
          const itemId = btn.getAttribute('data-mob-id') || '';
          handleMobileAutoAction(act, itemId, btn).catch(() => {});
        });
      }
      if (!mobilePollIntervalId) {
        mobilePollIntervalId = setInterval(() => {
          _mobilePollTick += 1;
          if (typeof document !== 'undefined' && document.hidden && (_mobilePollTick % 2) !== 0) return;
          const wsReady = typeof WebSocket !== 'undefined' && ws && ws.readyState === WebSocket.OPEN;
          if ((wsReady || _mobileSseConnected) && (_mobilePollTick % 25) !== 0) return;
          pollMobileSecurityAndTimers(false);
        }, 1000);
      }
      if (typeof document !== 'undefined' && document.addEventListener) {
        document.addEventListener('visibilitychange', () => {
          if (!document.hidden && mobileLoggedIn) pollMobileSecurityAndTimers(true);
        });
      }
    }

    /* Kiểm tra session khi load trang */
    if (typeof window !== 'undefined' && typeof window.addEventListener === 'function') {
      window.addEventListener('hashchange', () => {
        if (!mobileLoggedIn) {
          guardMobileUnauthHash();
          openMobileLoginGate(false);
        }
      });
    }
    checkMobileSession();


// Window exports for inline event handlers
window.scrollToSection = scrollToSection;
window.toggleShowAllDevices = toggleShowAllDevices;
window.filterDevicesByRoom = filterDevicesByRoom;
window.addLog = addLog;
window.filterMobileHistory = filterMobileHistory;
window.renderMobileHistory = renderMobileHistory;
window.renderState = renderState;
window.fetchInitial = fetchInitial;
window.showPwaVoiceResults = showPwaVoiceResults;
window.toggleMobileVoiceListen = toggleMobileVoiceListen;
window.executeMobileCommand = executeMobileCommand;
window.submitPwaSchedule = submitPwaSchedule;
window.onMobileActorChange = onMobileActorChange;
window.submitMobileAddEmail = submitMobileAddEmail;
window.submitMobileVoiceSample = submitMobileVoiceSample;
window.copyMobileGuestLink = copyMobileGuestLink;
window.shareMobileGuestLink = shareMobileGuestLink;
window.revokeMobileGuestInvite = revokeMobileGuestInvite;
window.refreshMobileQr10s = refreshMobileQr10s;
window.createMobileGuestInvite = createMobileGuestInvite;
window.pollMobileSecurityAndTimers = pollMobileSecurityAndTimers;
window.renderMobileAutomation = renderMobileAutomation;
window.handleMobileAutoAction = handleMobileAutoAction;
window.submitMobileLogin = submitMobileLogin;
window.sendMobileLayer2Otp = sendMobileLayer2Otp;
window.verifyMobileLayer2Otp = verifyMobileLayer2Otp;
window.cancelMobileOtpPanel = cancelMobileOtpPanel;
window.openMobileLoginGate = openMobileLoginGate;
window.onMobileQrInviteTierChange = onMobileQrInviteTierChange;
window.switchMobileLoginTab = switchMobileLoginTab;
window.onMobileRegTierChange = onMobileRegTierChange;
window.submitMobileRegister = submitMobileRegister;
window.submitMobileChangePassword = submitMobileChangePassword;
window.togglePasswordVisibility = togglePasswordVisibility;
window.switchMobileTab = switchMobileTab;
window.updateAccountProfile = updateAccountProfile;
window.toggleDetailsSection = toggleDetailsSection;
window.submitMobileLogout = submitMobileLogout;
window.openForgotPassword = openForgotPassword;
window.closeForgotPassword = closeForgotPassword;
window.forgotBackToEmail = forgotBackToEmail;
window.submitForgotSendOtp = submitForgotSendOtp;
window.submitForgotVerifyOtp = submitForgotVerifyOtp;
window.submitForgotResetPassword = submitForgotResetPassword;
window.openVoiceBottomSheet = openVoiceBottomSheet;
window.closeVoiceBottomSheet = closeVoiceBottomSheet;
window.startVoiceSheetRecording = startVoiceSheetRecording;
window.stopVoiceRecording = stopVoiceRecording;
window.retryVoiceRecording = retryVoiceRecording;
window.openMobileMicPermissionModal = openMobileMicPermissionModal;
window.closeMobileMicPermissionModal = closeMobileMicPermissionModal;
window.openQrScanner = openQrScanner;
window.closeQrScanner = closeQrScanner;
window.startCameraScan = startCameraScan;
window.manualQrCodeInput = manualQrCodeInput;
window.processQrHandshake = processQrHandshake;
window.initMobileApp = initMobileApp;
window.connectMobileWebSocket = connectMobileWebSocket;
window.openMobileAwayPolicyModal = openMobileAwayPolicyModal;
window.closeMobileAwayPolicyModal = closeMobileAwayPolicyModal;
window.saveMobileAwayPolicy = saveMobileAwayPolicy;
