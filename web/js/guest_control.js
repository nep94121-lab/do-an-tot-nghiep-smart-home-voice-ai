(function () {
  "use strict";

  var DEVICE_LABELS = {
    living_room_light: "Đèn phòng khách",
    bedroom_light: "Đèn phòng ngủ",
    garden_pump: "Máy bơm vườn",
    speaker_amp: "Nguồn mạch loa PAM8403",
    main_door: "Cửa chính",
    alarm_siren: "Còi báo động"
  };
  var DEVICE_MIN_TIERS = {
    main_door: 1,
    alarm_siren: 1,
    garden_pump: 2,
    speaker_amp: 2,
    living_room_light: 3,
    bedroom_light: 3
  };
  var TOGGLE_ON = { main_door: "open", alarm_siren: "on", garden_pump: "on", speaker_amp: "on", living_room_light: "on", bedroom_light: "on" };
  var TOGGLE_OFF = { main_door: "close", alarm_siren: "off", garden_pump: "off", speaker_amp: "off", living_room_light: "off", bedroom_light: "off" };

  var sessionToken = "";
  var sessionTier = 99;
  var snapshot = {};
  var recognizing = false;
  var recognition = null;

  function $(id) { return document.getElementById(id); }
  function tokenFromUrl() {
    var params = new URLSearchParams(window.location.search);
    return (params.get("token") || params.get("invite") || "").trim();
  }
  function showInvalid() {
    $("guestApp").hidden = true;
    $("guestInvalid").hidden = false;
  }
  function setMsg(text, kind) {
    var el = $("guestMsg");
    el.textContent = text || "";
    el.className = "guest-msg" + (kind ? " " + kind : "");
  }
  function allowedDevices(tier) {
    return Object.keys(DEVICE_MIN_TIERS).filter(function (id) {
      return Number(tier) <= Number(DEVICE_MIN_TIERS[id]);
    });
  }
  fetch("/api/auth3/permissions").then(function (res) { return res.json(); }).then(function (data) {
    if (data && data.device_min_tiers) {
      var nextTiers = {};
      Object.keys(data.device_min_tiers).forEach(function (id) {
        if (Object.prototype.hasOwnProperty.call(DEVICE_LABELS, id)) {
          nextTiers[id] = Number(data.device_min_tiers[id]);
        }
      });
      DEVICE_MIN_TIERS = nextTiers;
      renderDevices();
    }
  }).catch(function () {});
  function authHeaders() {
    var h = { "Content-Type": "application/json" };
    if (sessionToken) {
      h["Authorization"] = "Bearer " + sessionToken;
      h["x-session-token"] = sessionToken;
    }
    return h;
  }
  function deviceState(id) {
    var devices = (snapshot && snapshot.devices) || snapshot || {};
    var rec = Array.isArray(devices) ? devices.find(function (dev) { return dev.id === id || dev.device_id === id; }) || {} : devices[id] || {};
    return rec.state || rec.status || rec.power || rec.value || "";
  }
  function renderDevices() {
    var grid = $("guestDeviceGrid");
    grid.innerHTML = "";
    allowedDevices(sessionTier).forEach(function (id) {
      var card = document.createElement("article");
      card.className = "device-card";
      card.setAttribute("data-device-id", id);
      var state = String(deviceState(id) || "—");
      var title = document.createElement("h2");
      title.textContent = DEVICE_LABELS[id] || id;
      var stateText = document.createElement("div");
      stateText.className = "state";
      stateText.textContent = "Trạng thái: " + state;
      card.appendChild(title);
      card.appendChild(stateText);
      var btn = document.createElement("button");
      btn.type = "button";
      btn.style.minHeight = "44px";
      btn.style.minWidth = "44px";
      btn.textContent = "Bật / Tắt";
      btn.addEventListener("click", function () { toggleDevice(id, state); });
      card.appendChild(btn);
      grid.appendChild(card);
    });
  }
  async function toggleDevice(id, current) {
    var curState = String(deviceState(id) || current || "").toLowerCase();
    var nextIsOn = !(curState === "on" || curState === "open" || curState === "true");
    var action = nextIsOn ? (TOGGLE_ON[id] || "on") : (TOGGLE_OFF[id] || "off");
    var optimisticState = id === "main_door" ? (nextIsOn ? "OPEN" : "CLOSED") : (nextIsOn ? "ON" : "OFF");
    var prevSnapshot = snapshot ? JSON.parse(JSON.stringify(snapshot)) : {};
    if (snapshot && Array.isArray(snapshot.devices)) {
      snapshot.devices = snapshot.devices.map(function (dev) {
        if (dev && (dev.id === id || dev.device_id === id)) {
          return Object.assign({}, dev, { state: optimisticState });
        }
        return dev;
      });
    } else if (snapshot && snapshot.devices && typeof snapshot.devices === "object") {
      snapshot.devices[id] = Object.assign({}, snapshot.devices[id] || {}, { state: optimisticState });
    } else {
      snapshot = snapshot || {};
      snapshot.devices = [{ id: id, state: optimisticState }];
    }
    renderDevices();
    try {
      var res = await fetch("/api/device", {
        method: "POST",
        headers: authHeaders(),
        credentials: "include",
        body: JSON.stringify({ device_id: id, action: action, target_state: optimisticState, source: "guest_web" })
      });
      var data = await res.json().catch(function () { return {}; });
      if (data && data.snapshot) {
        snapshot = data.snapshot;
      } else if (!res.ok || data.ok === false) {
        snapshot = prevSnapshot;
      }
      if (!res.ok || data.ok === false) {
        setMsg(data.error || data.exact_spoken_reply || "Không thực hiện được lệnh này.", "error");
      } else {
        setMsg("Đã gửi lệnh " + (DEVICE_LABELS[id] || id) + ".", "ok");
      }
      renderDevices();
    } catch (err) {
      snapshot = prevSnapshot;
      renderDevices();
      setMsg("Không gửi được lệnh.", "error");
    }
  }
  var _guestAudioCtx = null;
  var _guestNextPlayTime = 0;
  var _guestEchoGuard = (typeof window !== "undefined" && window.SmartHomeEchoGuard)
    ? window.SmartHomeEchoGuard.createVoiceEchoGuard({ tailHoldMs: 400 })
    : null;

  function isAllowedGuestAoedeMeta(meta) {
    if (!meta || typeof meta !== "object") return true;
    var v = String(meta.audio_voice || meta.voice_name || meta.voice || "").trim();
    return !v || v.toLowerCase() === "aoede";
  }

  function playGuestPcm24k(base64Data, meta) {
    if (!base64Data) return;
    if (!isAllowedGuestAoedeMeta(meta)) return;
    try {
      var AudioCtx = window.AudioContext || window.webkitAudioContext;
      if (!AudioCtx) return;
      if (!_guestAudioCtx || _guestAudioCtx.state === "closed") {
        _guestAudioCtx = new AudioCtx({ sampleRate: 24000 });
        _guestNextPlayTime = 0;
      }
      if (_guestAudioCtx.state === "suspended" && typeof _guestAudioCtx.resume === "function") {
        _guestAudioCtx.resume().catch(function () {});
      }
      var bin = atob(base64Data);
      var bytes = new Uint8Array(bin.length);
      for (var i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
      var view = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength);
      var n = Math.floor(bytes.byteLength / 2);
      if (n <= 0) return;
      var buf = _guestAudioCtx.createBuffer(1, n, 24000);
      var ch = buf.getChannelData(0);
      for (var j = 0; j < n; j++) {
        ch[j] = view.getInt16(j * 2, true) / 32768.0;
      }
      var src = _guestAudioCtx.createBufferSource();
      src.buffer = buf;
      src.connect(_guestAudioCtx.destination);
      if (_guestEchoGuard) {
        src.onended = function () { _guestEchoGuard.noteSourceEnded(); };
      }
      var nowSec = _guestAudioCtx.currentTime;
      if (_guestNextPlayTime < nowSec) _guestNextPlayTime = nowSec + 0.02;
      var scheduledGuestStartSec = _guestNextPlayTime;
      src.start(scheduledGuestStartSec);
      _guestNextPlayTime += buf.duration;
      if (_guestEchoGuard) {
        _guestEchoGuard.notePlaybackQueued(buf.duration * 1000.0, undefined, {
          samples: ch,
          sampleRate: 24000,
          startOffsetMs: Math.max(0, (scheduledGuestStartSec - nowSec) * 1000.0),
        });
        _guestEchoGuard.syncAudioContextPlayback(_guestAudioCtx.currentTime, _guestNextPlayTime);
      }
      if (typeof window !== "undefined") {
        var rec = {
          sampleRate: 24000,
          frames: n,
          voice: "Aoede",
          model: (meta && meta.audio_model) ? String(meta.audio_model) : "gemini-3.8-live",
          source: (meta && meta.audio_source) ? String(meta.audio_source) : "gemini_live_aoede",
          ts: Date.now(),
        };
        window.__aoedePlayedChunksCount = (window.__aoedePlayedChunksCount || 0) + 1;
        window.__lastPlayedAoedeAudio = rec;
        if (!Array.isArray(window.__aoedePlaybackHistory)) window.__aoedePlaybackHistory = [];
        window.__aoedePlaybackHistory.push(rec);
        if (window.__aoedePlaybackHistory.length > 50) window.__aoedePlaybackHistory.shift();
      }
      if (recognizing && recognition) {
        try { recognition.stop(); } catch (_) {}
        recognizing = false;
      }
    } catch (_) {}
  }

  function requestGuestAoedePhrase(text) {
    var cleanPhrase = String(text || "").trim();
    if (!cleanPhrase || typeof fetch !== "function") return;
    fetch("/api/voice/aoede_phrase", {
      method: "POST",
      headers: authHeaders(),
      credentials: "include",
      body: JSON.stringify({ phrase: cleanPhrase })
    })
      .then(function (r) { return r && r.ok ? r.json() : null; })
      .then(function (d) {
        if (d && d.pcm24k_b64 && isAllowedGuestAoedeMeta(d)) {
          playGuestPcm24k(d.pcm24k_b64, d);
        }
      })
      .catch(function () {});
  }

  function isGuestAiPlaybackActive() {
    if (_guestEchoGuard) {
      if (_guestAudioCtx) {
        _guestEchoGuard.syncAudioContextPlayback(_guestAudioCtx.currentTime, _guestNextPlayTime);
      }
      return _guestEchoGuard.isPlaybackOrTailActive();
    }
    return Boolean(_guestAudioCtx && _guestNextPlayTime > 0 && _guestAudioCtx.currentTime < _guestNextPlayTime + 0.4);
  }

  async function sendVoiceCommand(transcript, pcm16kB64) {
    var text = String(transcript || "").trim();
    var pcm = String(pcm16kB64 || "").trim();
    if (!text && !pcm) {
      $("guestVoiceStatus").textContent = "Không nhận được lời nói — im lặng, không hỏi nói lại.";
      return;
    }
    try {
      var payload = { source: "guest_web_voice", from_voice: true };
      if (text) payload.transcript = text;
      if (pcm) payload.pcm16k_b64 = pcm;
      var res = await fetch("/api/voice_command", {
        method: "POST",
        headers: authHeaders(),
        credentials: "include",
        body: JSON.stringify(payload)
      });
      var data = await res.json().catch(function () { return {}; });
      if (data && data.silent === true && !data.reply_text && !data.exact_spoken_reply) {
        return;
      }
      if (data && data.snapshot) snapshot = data.snapshot;
      if (data && data.pcm24k_b64 && data.play_audio !== false && !data.silent && !data.ask_repeat) {
        playGuestPcm24k(data.pcm24k_b64, data);
      } else if (data && data.play_audio !== false && !data.silent && !data.ask_repeat && data.should_reply !== false) {
        var guestSpoken = String(data.exact_spoken_reply || data.reply_text || data.rejection_speech || "").trim();
        if (guestSpoken) requestGuestAoedePhrase(guestSpoken);
      }
      if (!res.ok || data.ok === false) {
        setMsg(data.error || data.reply_text || data.exact_spoken_reply || "Lệnh không được phép hoặc không hiểu.", "error");
      } else {
        setMsg(data.reply_text || data.exact_spoken_reply || "Đã thực hiện.", "ok");
      }
      renderDevices();
    } catch (err) {
      setMsg("Không gửi được lệnh giọng nói.", "error");
    }
  }

  var _guestMicStream = null;
  var _guestMicCtx = null;
  var _guestMicProc = null;
  var _guestPcmChunks = [];
  var _guestMicActive = false;
  var _guestWs = null;
  var _guestGeminiLiveReady = false;

  function _guestBytesToB64(bytes) {
    var bin = "";
    for (var i = 0; i < bytes.byteLength; i++) bin += String.fromCharCode(bytes[i]);
    return btoa(bin);
  }

  function _isGuestLiveReady() {
    return Boolean(_guestWs && _guestWs.readyState === WebSocket.OPEN && _guestGeminiLiveReady);
  }

  async function connectGuestWebSocket() {
    if (!sessionToken || typeof WebSocket === "undefined") return;
    var ticket = "";
    try {
      var rT = await fetch("/api/auth/ws_ticket", {
        method: "POST",
        headers: authHeaders(),
        credentials: "include"
      });
      if (rT && rT.ok) {
        var dT = await rT.json().catch(function () { return {}; });
        if (dT && dT.ticket) ticket = String(dT.ticket);
      }
    } catch (_) {}
    var proto = window.location.protocol === "https:" ? "wss" : "ws";
    var wsUrl = ticket
      ? (proto + "://" + window.location.host + "/ws?ticket=" + encodeURIComponent(ticket))
      : (proto + "://" + window.location.host + "/ws?token=" + encodeURIComponent(sessionToken));
    try {
      _guestWs = new WebSocket(wsUrl);
    } catch (_) {
      return;
    }
    _guestWs.onmessage = function (ev) {
      try {
        var msg = JSON.parse(ev.data || "{}");
        if (msg.type === "gemini_status") {
          _guestGeminiLiveReady = Boolean(msg.connected === true && msg.model);
        } else if (msg.type === "state_snapshot" && msg.snapshot) {
          snapshot = msg.snapshot;
          renderDevices();
        } else if (msg.type === "audio_chunk" && msg.pcm24k_b64) {
          playGuestPcm24k(msg.pcm24k_b64, msg);
        } else if (msg.type === "output_transcription" && (msg.full_text || msg.text)) {
          setMsg(msg.full_text || msg.text, "ok");
        } else if (msg.type === "rbac_blocked" && msg.reason) {
          setMsg(msg.reason, "error");
        } else if (msg.type === "turn_complete") {
          if (msg.said) setMsg(msg.said, "ok");
          if (_guestMicActive) $("guestVoiceStatus").textContent = "Đang nghe trực tiếp…";
        }
      } catch (_) {}
    };
    _guestWs.onclose = function () {
      _guestGeminiLiveReady = false;
    };
  }

  function _guestChunksToB64(chunks) {
    var total = 0;
    for (var i = 0; i < chunks.length; i++) total += chunks[i].byteLength;
    if (!total) return "";
    var merged = new Uint8Array(total);
    var off = 0;
    for (var j = 0; j < chunks.length; j++) {
      merged.set(chunks[j], off);
      off += chunks[j].byteLength;
    }
    return _guestBytesToB64(merged);
  }

  function stopGuestPcmCapture(flushNow) {
    var chunks = _guestPcmChunks.slice(0);
    _guestPcmChunks = [];
    _guestMicActive = false;
    if (_guestMicProc) { try { _guestMicProc.disconnect(); } catch (_) {} _guestMicProc = null; }
    if (_guestMicCtx) { try { _guestMicCtx.close(); } catch (_) {} _guestMicCtx = null; }
    if (_guestMicStream) {
      try { _guestMicStream.getTracks().forEach(function (t) { t.stop(); }); } catch (_) {}
      _guestMicStream = null;
    }
    if (_isGuestLiveReady()) {
      try { _guestWs.send(JSON.stringify({ type: "mic_speech_ended", stream_end: true })); } catch (_) {}
      $("guestVoiceStatus").textContent = "Đã dừng nghe.";
      return;
    }
    if (flushNow && chunks.length) {
      $("guestVoiceStatus").textContent = "Đang xử lý…";
      sendVoiceCommand("", _guestChunksToB64(chunks)).then(function () {
        if (!_guestMicActive) $("guestVoiceStatus").textContent = "Sẵn sàng nghe lệnh trực tiếp.";
      });
    } else {
      $("guestVoiceStatus").textContent = "Đã dừng nghe.";
    }
  }

  async function startGuestPcmCapture() {
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
      setMsg("Trình duyệt không hỗ trợ micro. Hãy dùng nút bấm.", "error");
      return;
    }
    try {
      var constraints = (window.SmartHomeEchoGuard)
        ? window.SmartHomeEchoGuard.getStandardMicConstraints({ channelCount: 1 })
        : { audio: { channelCount: 1, echoCancellation: true, noiseSuppression: true, autoGainControl: false } };
      _guestMicStream = await navigator.mediaDevices.getUserMedia(constraints);
      var AudioCtx = window.AudioContext || window.webkitAudioContext;
      _guestMicCtx = new AudioCtx();
      if (_guestMicCtx.state === "suspended") await _guestMicCtx.resume();
      var src = _guestMicCtx.createMediaStreamSource(_guestMicStream);
      _guestMicProc = _guestMicCtx.createScriptProcessor(2048, 1, 1);
      _guestPcmChunks = [];
      _guestMicActive = true;
      var wasSp = false;
      var silStart = 0;
      var noiseFloor = 0.003;
      var preRoll = [];
      function sendGuestLiveChunk(bytes, isSpFlag) {
        if (!_isGuestLiveReady()) return;
        try {
          _guestWs.send(JSON.stringify({
            type: "mic_chunk",
            pcm16k_b64: _guestBytesToB64(bytes),
            is_speech: Boolean(isSpFlag),
            barge_in: false
          }));
        } catch (_) {}
      }
      _guestMicProc.onaudioprocess = function (ev) {
        if (!_guestMicActive) return;
        if (isGuestAiPlaybackActive()) return;
        var raw = ev.inputBuffer.getChannelData(0);
        var sr = _guestMicCtx ? _guestMicCtx.sampleRate : 16000;
        var outLen = sr === 16000 ? raw.length : Math.max(1, Math.round((raw.length * 16000) / sr));
        var input = sr === 16000 ? raw : new Float32Array(outLen);
        if (sr !== 16000) {
          var ratio = raw.length / outLen;
          for (var i = 0; i < outLen; i++) input[i] = raw[Math.min(raw.length - 1, Math.floor(i * ratio))];
        }
        var sumSq = 0;
        var pcm16 = new Int16Array(input.length);
        for (var j = 0; j < input.length; j++) {
          var s = Math.max(-1, Math.min(1, input[j]));
          sumSq += s * s;
          pcm16[j] = s < 0 ? s * 0x8000 : s * 0x7fff;
        }
        var rms = input.length ? Math.sqrt(sumSq / input.length) : 0;
        var thr = Math.min(0.04, Math.max(0.0045, noiseFloor * 2.2));
        var isSp = rms > thr;
        if (!isSp) noiseFloor = Math.min(0.006, noiseFloor * 0.92 + rms * 0.08);
        var bytes = new Uint8Array(pcm16.buffer.slice(0));
        var nowMs = performance.now();
        if (!isSp && !wasSp) {
          preRoll.push(bytes);
          if (preRoll.length > 4) preRoll.shift();
          return;
        }
        if (isSp) {
          if (!wasSp) {
            while (preRoll.length) {
              var pre = preRoll.shift();
              _guestPcmChunks.push(pre);
              sendGuestLiveChunk(pre, true);
            }
          }
          wasSp = true;
          silStart = 0;
          _guestPcmChunks.push(bytes);
          sendGuestLiveChunk(bytes, true);
        } else if (wasSp) {
          _guestPcmChunks.push(bytes);
          sendGuestLiveChunk(bytes, false);
          if (silStart === 0) silStart = nowMs;
          if (nowMs - silStart >= 600) {
            var toSend = _guestPcmChunks.slice(0);
            _guestPcmChunks = [];
            wasSp = false;
            silStart = 0;
            $("guestVoiceStatus").textContent = "Đang xử lý…";
            if (_isGuestLiveReady()) {
              try { _guestWs.send(JSON.stringify({ type: "mic_speech_ended" })); } catch (_) {}
            } else {
              sendVoiceCommand("", _guestChunksToB64(toSend)).then(function () {
                if (_guestMicActive) $("guestVoiceStatus").textContent = "Đang nghe trực tiếp…";
              });
            }
          }
        }
      };
      src.connect(_guestMicProc);
      if (typeof _guestMicCtx.createGain === "function") {
        var zg = _guestMicCtx.createGain();
        zg.gain.value = 0;
        _guestMicProc.connect(zg);
        zg.connect(_guestMicCtx.destination);
      }
      $("guestVoiceStatus").textContent = "Đang nghe trực tiếp…";
    } catch (err) {
      _guestMicActive = false;
      setMsg("Không thể mở micro. Vui lòng kiểm tra quyền truy cập.", "error");
    }
  }

  function startVoice() {
    if (_guestMicActive) {
      stopGuestPcmCapture(true);
      return;
    }
    if (navigator.mediaDevices && navigator.mediaDevices.getUserMedia) {
      startGuestPcmCapture();
      return;
    }
    var SpeechRec = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!SpeechRec) {
      setMsg("Trình duyệt không hỗ trợ nhận giọng nói. Hãy dùng nút bấm.", "error");
      return;
    }
    if (recognizing) {
      try { recognition && recognition.stop(); } catch (e) {}
      recognizing = false;
      $("guestVoiceStatus").textContent = "Đã dừng nghe.";
      return;
    }
    recognition = new SpeechRec();
    recognition.lang = "vi-VN";
    recognition.continuous = false;
    recognition.interimResults = false;
    recognition.onresult = function (ev) {
      if (isGuestAiPlaybackActive()) return;
      var text = "";
      if (ev.results && ev.results[0] && ev.results[0][0]) text = ev.results[0][0].transcript || "";
      sendVoiceCommand(text);
    };
    recognition.onerror = function () {
      recognizing = false;
      $("guestVoiceStatus").textContent = "Không nhận được lời nói — không hỏi nói lại.";
    };
    recognition.onend = function () { recognizing = false; };
    recognizing = true;
    $("guestVoiceStatus").textContent = "Đang nghe…";
    recognition.start();
  }
  async function boot() {
    var micBtn = $("guestMicBtn");
    if (micBtn) {
      micBtn.style.minHeight = "44px";
      micBtn.style.minWidth = "44px";
    }
    var token = tokenFromUrl();
    if (!token) {
      showInvalid();
      return;
    }
    try {
      var res = await fetch("/api/guest/redeem", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        credentials: "include",
        body: JSON.stringify({ token: token })
      });
      var data = await res.json().catch(function () { return {}; });
      if (!res.ok || !data.ok) {
        if (data && data.reason === "used" && window.location && typeof window.location.replace === "function") {
          window.location.replace("/qr_expired?reason=used");
          return;
        }
        showInvalid();
        return;
      }
      sessionToken = data.session_token || "";
      sessionTier = Number(data.tier || 99);
      $("guestInvalid").hidden = true;
      $("guestApp").hidden = false;
      var badgeParts = ["Cấp " + sessionTier, (data.guest_name || data.display_name || "Khách")];
      if (data.duration_label) badgeParts.push("Hạn: " + data.duration_label);
      if (data.expires_at) {
        var expDt = new Date(Number(data.expires_at) * 1000);
        badgeParts.push("Hết hạn " + expDt.toLocaleString("vi-VN", { hour12: false }));
      }
      $("guestTierBadge").textContent = badgeParts.join(" · ");
      try {
        var st = await fetch("/api/state", { headers: authHeaders(), credentials: "include" });
        if (st.ok) snapshot = await st.json();
      } catch (e) {}
      renderDevices();
      if (typeof EventSource !== "undefined") {
        try {
          var sseUrl = sessionToken ? ("/api/events?token=" + encodeURIComponent(sessionToken)) : "/api/events";
          var es = new EventSource(sseUrl, { withCredentials: true });
          es.addEventListener("state_snapshot", function (ev) {
            try {
              var msg = JSON.parse(ev.data || "{}");
              if (msg && msg.snapshot) {
                snapshot = msg.snapshot;
                renderDevices();
              }
            } catch (_) {}
          });
        } catch (_) {}
      }
      $("guestMicBtn").addEventListener("click", startVoice);
      connectGuestWebSocket();
    } catch (err) {
      showInvalid();
    }
  }
  boot();
})();
