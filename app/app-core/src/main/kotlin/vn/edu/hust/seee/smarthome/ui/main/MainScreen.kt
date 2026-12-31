package vn.edu.hust.seee.smarthome.ui.main

import android.Manifest
import android.content.Context
import android.content.pm.PackageManager
import android.net.Uri
import android.util.Base64
import android.util.Log
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.Snackbar
import androidx.compose.material3.SnackbarHost
import androidx.compose.material3.SnackbarHostState
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableFloatStateOf
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableLongStateOf
import androidx.compose.runtime.mutableStateListOf
import androidx.compose.runtime.mutableStateMapOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.core.content.ContextCompat
import androidx.navigation3.runtime.NavKey
import java.io.BufferedReader
import java.io.InputStreamReader
import java.io.OutputStreamWriter
import java.net.HttpURLConnection
import java.net.URL
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.delay
import kotlinx.coroutines.isActive
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import okhttp3.Response
import okhttp3.WebSocket
import okhttp3.WebSocketListener
import org.json.JSONArray
import org.json.JSONObject
import vn.edu.hust.seee.smarthome.data.AppUpdater
import vn.edu.hust.seee.smarthome.data.DeviceSyncReconciler
import vn.edu.hust.seee.smarthome.data.HttpApiResult
import vn.edu.hust.seee.smarthome.data.ReconciledDeviceInput
import vn.edu.hust.seee.smarthome.data.ServerHttpClient
import vn.edu.hust.seee.smarthome.data.SnapshotParser
import vn.edu.hust.seee.smarthome.data.VoiceAudioEngine
import vn.edu.hust.seee.smarthome.ui.main.components.AppUpdateHost
import vn.edu.hust.seee.smarthome.ui.main.components.BottomTabItem
import vn.edu.hust.seee.smarthome.ui.main.components.House3dViewerDialog
import vn.edu.hust.seee.smarthome.ui.main.models.AuditLogEntry
import vn.edu.hust.seee.smarthome.ui.main.models.AutomationRuleItem
import vn.edu.hust.seee.smarthome.ui.main.models.AwayPolicyConfig
import vn.edu.hust.seee.smarthome.ui.main.models.BoardHealthState
import vn.edu.hust.seee.smarthome.ui.main.models.ClockScheduleItem
import vn.edu.hust.seee.smarthome.ui.main.models.CompoundActionItem
import vn.edu.hust.seee.smarthome.ui.main.models.CompoundConditionItem
import vn.edu.hust.seee.smarthome.ui.main.models.CompoundRuleItem
import vn.edu.hust.seee.smarthome.ui.main.models.CountdownTimerItem
import vn.edu.hust.seee.smarthome.ui.main.models.CustomSceneItem
import vn.edu.hust.seee.smarthome.ui.main.models.CustomSceneStep
import vn.edu.hust.seee.smarthome.ui.main.models.FamilyMemberEntry
import vn.edu.hust.seee.smarthome.ui.main.models.GuestInviteItem
import vn.edu.hust.seee.smarthome.ui.main.models.HardwareDevice
import vn.edu.hust.seee.smarthome.ui.main.models.KnowledgeBaseEntry
import vn.edu.hust.seee.smarthome.ui.main.models.OtpRequestResult
import vn.edu.hust.seee.smarthome.ui.main.models.PendingAutomationConfirmation
import vn.edu.hust.seee.smarthome.ui.main.models.VoiceLatencyTelemetry
import vn.edu.hust.seee.smarthome.ui.main.tabs.AccountScreenTab
import vn.edu.hust.seee.smarthome.ui.main.tabs.DevicesScreenTab
import vn.edu.hust.seee.smarthome.ui.main.tabs.HomeScreenTab

@Composable
fun MainScreen(
  onItemClick: (NavKey) -> Unit,
  modifier: Modifier = Modifier,
) {
  val context = LocalContext.current
  val scope = rememberCoroutineScope()

  val bgDark = Color(0xFFF5F7F7)
  val cardBg = Color(0xFFFFFFFF)
  val cardBorder = Color(0xFFE5EBEC)
  val accentCyan = Color(0xFF087D85)
  val accentGreen = Color(0xFF087D85)
  val accentAmber = Color(0xFF9D6825)
  val accentRed = Color(0xFFC83E3B)
  val textPrimary = Color(0xFF172B31)
  val textSecondary = Color(0xFF687A80)

  val offlinePrefs = remember { context.getSharedPreferences("smarthome_prefs", Context.MODE_PRIVATE) }

  var serverBaseUrl by remember {
    mutableStateOf(
      ServerHttpClient.normalizeServerBaseUrl(
        offlinePrefs.getString("server_base_url", ServerHttpClient.DEFAULT_PRIMARY_BASE).orEmpty()
      ).ifBlank { ServerHttpClient.DEFAULT_PRIMARY_BASE }
    )
  }
  var serverUrlInput by remember { mutableStateOf(serverBaseUrl) }
  var activeWorkingBaseState by remember { mutableStateOf("") }

  var activeSessionToken by remember {
    mutableStateOf(offlinePrefs.getString("active_session_token", "").orEmpty())
  }
  var selectedTier by remember {
    mutableIntStateOf(offlinePrefs.getInt("selected_tier", 0))
  }
  var activeSpeakerName by remember {
    mutableStateOf(offlinePrefs.getString("active_speaker_name", "Chưa đăng nhập").orEmpty().ifBlank { "Chưa đăng nhập" })
  }
  var authEmail by remember {
    mutableStateOf(offlinePrefs.getString("auth_email", "").orEmpty())
  }
  var guestSessionExpiresAtEpochSec by remember {
    val raw = offlinePrefs.getFloat("guest_expires_at", -1f)
    mutableStateOf(if (raw > 0f) raw.toDouble() else null)
  }
  var guestSessionDurationLabel by remember {
    mutableStateOf(offlinePrefs.getString("guest_duration_label", "").orEmpty())
  }
  var guestSessionName by remember {
    mutableStateOf(offlinePrefs.getString("guest_name", "").orEmpty())
  }

  val isAuthenticated = activeSessionToken.isNotBlank()
  var currentTab by remember { mutableIntStateOf(if (isAuthenticated) 0 else 2) }
  var accountSubScreen by remember { mutableStateOf(if (isAuthenticated) "menu" else "auth") }
  var showVoiceSheet by remember { mutableStateOf(false) }

  var isOnlineMode by remember { mutableStateOf(true) }
  var serverSynced by remember { mutableStateOf(false) }
  var lastSyncTime by remember { mutableStateOf("--:--:--") }
  var boardHealth by remember { mutableStateOf(BoardHealthState()) }
  var houseMode by remember { mutableStateOf("HOME") }
  var awayPolicy by remember { mutableStateOf(AwayPolicyConfig()) }
  val offlineLockedDevices = remember { mutableStateListOf("main_door", "alarm_siren") }
  val deviceBoardOnline = remember { mutableStateMapOf<String, Boolean>() }
  val deviceLastSeenVi = remember { mutableStateMapOf<String, String>() }
  var boardLanHost by remember {
    mutableStateOf(
      offlinePrefs.getString("board_lan_host", "smarthome-esp8266.local")
        ?.trim()
        ?.ifBlank { "smarthome-esp8266.local" }
        ?: "smarthome-esp8266.local"
    )
  }

  var micPermissionGranted by remember {
    mutableStateOf(
      ContextCompat.checkSelfPermission(context, Manifest.permission.RECORD_AUDIO) ==
        PackageManager.PERMISSION_GRANTED
    )
  }
  var isListeningMic by remember { mutableStateOf(false) }
  var micErrorState by remember { mutableStateOf(false) }
  var micRmsLevel by remember { mutableFloatStateOf(0f) }
  var echoGuardActive by remember { mutableStateOf(false) }
  var ttsEnabled by remember { mutableStateOf(true) }
  var voiceTelemetry by remember { mutableStateOf(VoiceLatencyTelemetry()) }

  var authPassword by remember { mutableStateOf("") }
  var authConfirmPassword by remember { mutableStateOf("") }
  var authOtpInput by remember { mutableStateOf("") }
  var authOtpRequired by remember { mutableStateOf(false) }
  var authOtpResendCountdownSec by remember { mutableIntStateOf(0) }
  var authStepDone by remember { mutableIntStateOf(0) }
  var authStatusMessage by remember {
    mutableStateOf("Nhập email và mật khẩu để đăng nhập hoặc quét mã QR mời khách.")
  }
  var authStatusColor by remember { mutableStateOf(accentCyan) }

  var lastSpokenText by remember { mutableStateOf("") }
  var hasVoiceCommandResult by remember { mutableStateOf(false) }
  var selectedRoomFilter by remember { mutableStateOf("Tất cả") }
  var showTechLogs by remember { mutableStateOf(false) }
  var newMemberName by remember { mutableStateOf("Khách mời") }

  var allowlistTargetEmail by remember { mutableStateOf("") }
  var allowlistTargetTier by remember { mutableIntStateOf(2) }
  var allowlistStatusMessage by remember { mutableStateOf("") }
  var allowlistStatusColor by remember { mutableStateOf(accentCyan) }
  val familyMembers = remember { mutableStateListOf<FamilyMemberEntry>() }

  var ownerPinIsSet by remember { mutableStateOf<Boolean?>(null) }
  var ownerPinStatusMessage by remember { mutableStateOf("") }
  var ownerPinIsError by remember { mutableStateOf(false) }

  var guestQrDuration by remember { mutableStateOf("1d") }
  var guestInviteTier by remember { mutableIntStateOf(3) }
  var guestPinInput by remember { mutableStateOf("") }
  var guestPinConfirmInput by remember { mutableStateOf("") }
  var guestNeedsPinSetup by remember { mutableStateOf(false) }
  var guestInviteToken by remember { mutableStateOf("") }
  var guestInviteUrl by remember { mutableStateOf("") }
  var guestInviteExpiresAtEpochSec by remember { mutableStateOf<Double?>(null) }
  var guestInviteStatus by remember { mutableStateOf("") }
  var guestInviteIsError by remember { mutableStateOf(false) }
  val guestInvitesList = remember { mutableStateListOf<GuestInviteItem>() }

  var speakerReply by remember { mutableStateOf("Chưa có lệnh") }
  val voiceConversation = remember { mutableStateListOf<Pair<String, String>>() }

  // Sensors start null until real server telemetry arrives (no fake hardcoded defaults)
  var temperature by remember { mutableStateOf<Double?>(null) }
  var humidity by remember { mutableStateOf<Int?>(null) }
  var soilMoisture by remember { mutableStateOf<Int?>(null) }
  var soundDetected by remember { mutableStateOf(false) }
  var soundEventCount by remember { mutableIntStateOf(0) }

  val activeTimers = remember { mutableStateListOf<CountdownTimerItem>() }
  val clockSchedules = remember { mutableStateListOf<ClockScheduleItem>() }
  val automationRules = remember { mutableStateListOf<AutomationRuleItem>() }
  val compoundRules = remember { mutableStateListOf<CompoundRuleItem>() }
  val customScenes = remember { mutableStateListOf<CustomSceneItem>() }
  var pendingConfirmation by remember { mutableStateOf<PendingAutomationConfirmation?>(null) }

  val auditLogs = remember { mutableStateListOf<AuditLogEntry>() }
  val knowledgeBaseItems = remember { mutableStateListOf<KnowledgeBaseEntry>() }
  var logsLoading by remember { mutableStateOf(false) }
  var logsErrorMessage by remember { mutableStateOf("") }
  var logsCategoryFilter by remember { mutableStateOf("") }
  var logsSearchQuery by remember { mutableStateOf("") }

  val snackbarHostState = remember { SnackbarHostState() }
  var automationStatusMessage by remember { mutableStateOf("") }
  var automationStatusIsError by remember { mutableStateOf(false) }

  val installedVersion = remember { AppUpdater.getInstalledVersion(context) }
  var manualUpdateCheckTick by remember { mutableIntStateOf(0) }
  var show3dViewer by remember { mutableStateOf(false) }

  val deviceStates = remember {
    mutableStateMapOf(
      "main_door" to false,
      "living_room_light" to false,
      "bedroom_light" to false,
      "garden_pump" to false,
      "alarm_siren" to false,
      "speaker_amp" to false,
    )
  }
  val allowedDeviceIds = remember { mutableStateListOf<String>() }
  val devices = remember { SnapshotParser.canonicalHardwareDevices() }

  val reconciler = remember {
    DeviceSyncReconciler()
  }
  val initialServerBaseUrl = serverBaseUrl
  val initialSessionToken = activeSessionToken
  val httpClient = remember {
    ServerHttpClient(allowLocalDebugFallback = true).apply {
      customServerBase = initialServerBaseUrl
      activeSessionToken = initialSessionToken
    }
  }
  val voiceAudioEngine = remember { VoiceAudioEngine() }

  var activeWebSocket by remember { mutableStateOf<WebSocket?>(null) }
  var wsConnected by remember { mutableStateOf(false) }
  var wsGeminiConnected by remember { mutableStateOf(false) }
  var sentAnyWsMicChunk by remember { mutableStateOf(false) }
  val wsEndSentForTurn = remember { java.util.concurrent.atomic.AtomicBoolean(false) }
  var activeVoiceTurnStartMs by remember { mutableLongStateOf(0L) }
  var activeVoiceFirstAudioRecorded by remember { mutableStateOf(false) }

  DisposableEffect(Unit) {
    onDispose {
      try { activeWebSocket?.close(1000, "dispose") } catch (_: Exception) {}
      voiceAudioEngine.release()
    }
  }

  fun persistSessionPrefs(
    token: String,
    tier: Int,
    speakerName: String,
    email: String,
    guestExp: Double? = guestSessionExpiresAtEpochSec,
    guestDur: String = guestSessionDurationLabel,
    guestNm: String = guestSessionName,
  ) {
    offlinePrefs.edit().apply {
      putString("active_session_token", token)
      putInt("selected_tier", tier)
      putString("active_speaker_name", speakerName)
      putString("auth_email", email)
      if (guestExp != null && guestExp > 0.0) {
        putFloat("guest_expires_at", guestExp.toFloat())
      } else {
        remove("guest_expires_at")
      }
      putString("guest_duration_label", guestDur)
      putString("guest_name", guestNm)
    }.apply()
  }

  fun performCleanLogout(statusMsg: String, isError: Boolean = false) {
    try { activeWebSocket?.close(1000, "logout") } catch (_: Exception) {}
    activeWebSocket = null
    wsConnected = false
    wsGeminiConnected = false
    voiceAudioEngine.stopMicCapture()
    voiceAudioEngine.stopPlaybackImmediately()
    isListeningMic = false
    echoGuardActive = false
    micErrorState = false
    micRmsLevel = 0f
    httpClient.clearSession()
    reconciler.reset()

    activeSessionToken = ""
    authEmail = ""
    selectedTier = 0
    activeSpeakerName = "Chưa đăng nhập"
    serverSynced = false
    houseMode = "HOME"
    awayPolicy = AwayPolicyConfig()
    allowedDeviceIds.clear()
    for (k in deviceStates.keys.toList()) {
      deviceStates[k] = false
    }
    temperature = null
    humidity = null
    soilMoisture = null
    soundDetected = false
    soundEventCount = 0
    activeTimers.clear()
    clockSchedules.clear()
    automationRules.clear()
    compoundRules.clear()
    customScenes.clear()
    pendingConfirmation = null
    familyMembers.clear()
    guestInvitesList.clear()
    auditLogs.clear()
    knowledgeBaseItems.clear()
    automationStatusMessage = ""
    automationStatusIsError = false
    authPassword = ""
    authConfirmPassword = ""
    authOtpInput = ""
    authOtpRequired = false
    authOtpResendCountdownSec = 0
    authStepDone = 0
    guestPinInput = ""
    guestPinConfirmInput = ""
    guestNeedsPinSetup = false
    guestInviteToken = ""
    guestInviteUrl = ""
    guestInviteExpiresAtEpochSec = null
    guestInviteStatus = ""
    guestInviteIsError = false
    guestSessionExpiresAtEpochSec = null
    guestSessionDurationLabel = ""
    guestSessionName = ""
    voiceConversation.clear()
    hasVoiceCommandResult = false
    lastSpokenText = ""
    speakerReply = "Chưa có lệnh"
    authStatusColor = if (isError) accentRed else accentCyan
    authStatusMessage = statusMsg
    currentTab = 2
    accountSubScreen = "auth"
    persistSessionPrefs("", 0, "Chưa đăng nhập", "", null, "", "")
  }

  LaunchedEffect(httpClient) {
    httpClient.onSyncSuccess = { nowStr ->
      scope.launch(Dispatchers.Main) {
        serverSynced = true
        lastSyncTime = nowStr
        activeWorkingBaseState = httpClient.activeWorkingBase
      }
    }
    httpClient.onUnauthorized = {
      scope.launch(Dispatchers.Main) {
        if (activeSessionToken.isNotBlank()) {
          performCleanLogout("Phiên đăng nhập đã hết hạn hoặc bị thu hồi (HTTP 401). Vui lòng đăng nhập lại.", isError = true)
        }
      }
    }
  }

  LaunchedEffect(authOtpResendCountdownSec) {
    if (authOtpResendCountdownSec > 0) {
      delay(1000L)
      authOtpResendCountdownSec -= 1
    }
  }

  fun extractServerSpokenReply(res: JSONObject?): String {
    if (res == null) return ""
    val rej = res.optString("rejection_speech", "").trim()
    if (rej.isNotEmpty()) return rej
    val exact = res.optString("exact_spoken_reply", "").trim()
    if (exact.isNotEmpty()) return exact
    val rep = res.optString("reply", "").trim()
    if (rep.isNotEmpty()) return rep
    val repText = res.optString("reply_text", "").trim()
    if (repText.isNotEmpty()) return repText
    return ""
  }

  fun resolveBundledAoedeWavAsset(text: String): String? {
    val norm = text.trim().lowercase(Locale.getDefault())
    return when {
      norm.contains("âm thanh chưa rõ") || norm.contains("nói lại") -> "aoede/aoede_repeat_24k.wav"
      norm.contains("không có quyền") || norm.contains("người lạ") || norm.contains("chỉ chủ nhà") -> "aoede/aoede_rejection_24k.wav"
      else -> null
    }
  }

  fun playBundledAoedeWavAsset(text: String) {
    val assetPath = resolveBundledAoedeWavAsset(text) ?: return
    scope.launch(Dispatchers.IO) {
      try {
        context.assets.open(assetPath).use { input ->
          val wavBytes = input.readBytes()
          val pcmBytes = VoiceAudioEngine.stripWavHeaderToPcm24k(wavBytes)
          if (pcmBytes.isNotEmpty()) {
            voiceAudioEngine.writeStreamPcm24kChunk(pcmBytes, assetPath)
          }
        }
      } catch (e: Exception) {
        Log.w("SmartHomeTTS", "Bundled Aoede WAV playback failed ($assetPath): ${e.message}")
      }
    }
  }

  fun speakOutLoud(text: String, pcm24kB64: String = "", audioVoice: String = "Aoede") {
    if (!ttsEnabled || (text.isBlank() && pcm24kB64.isBlank())) return
    if (audioVoice.isNotBlank() && !audioVoice.equals("Aoede", ignoreCase = true)) {
      Log.w("SmartHomeTTS", "Blocked non-Aoede voice: $audioVoice")
      return
    }
    if (pcm24kB64.isNotBlank()) {
      scope.launch(Dispatchers.IO) {
        voiceAudioEngine.writeStreamPcm24kBase64(pcm24kB64, "inline_pcm24k")
      }
      return
    }
    val cleanPhrase = text.trim()
    if (cleanPhrase.isBlank()) return
    scope.launch(Dispatchers.IO) {
      val reqStart = System.currentTimeMillis()
      var firstChunkAt: Long? = null
      var streamedChunks = 0
      var lastSource = ""
      try {
        val reqBody = JSONObject().apply {
          put("phrase", cleanPhrase)
          if (activeSessionToken.isNotBlank()) put("session_token", activeSessionToken)
        }.toString()
        val streamRes = httpClient.streamNdjsonPost("/api/voice/aoede_stream", reqBody) { line ->
          val ev = try { JSONObject(line) } catch (_: Exception) { null } ?: return@streamNdjsonPost
          if (ev.optString("type") == "audio_chunk") {
            val b64 = ev.optString("pcm24k_b64", "")
            val av = ev.optString("audio_voice", ev.optString("voice_name", "Aoede"))
            if (b64.isNotBlank() && (av.isBlank() || av.equals("Aoede", ignoreCase = true))) {
              if (firstChunkAt == null) firstChunkAt = System.currentTimeMillis()
              streamedChunks += 1
              lastSource = ev.optString("audio_source", "aoede_stream")
              voiceAudioEngine.writeStreamPcm24kBase64(b64, lastSource)
            }
          }
        }
        if (streamRes != null && streamRes.isSuccess && streamedChunks > 0) {
          val ttfa = firstChunkAt?.minus(reqStart)
          withContext(Dispatchers.Main) {
            voiceTelemetry = voiceTelemetry.copy(
              transport = "AOEDE_STREAM",
              ttfaMs = ttfa,
              audioSource = lastSource,
            )
          }
          return@launch
        }
      } catch (e: Exception) {
        Log.w("SmartHomeTTS", "Server Aoede stream failed: ${e.message}")
      }
      playBundledAoedeWavAsset(cleanPhrase)
    }
  }

  suspend fun applyServerSnapshotJson(resStr: String, forceBoardResync: Boolean = false) {
    val parsed = SnapshotParser.parseServerSnapshot(resStr) ?: return
    withContext(Dispatchers.Main) {
      if (parsed.authenticated == false) {
        return@withContext
      }
      if (parsed.currentTier != null && activeSessionToken.isNotBlank()) {
        selectedTier = parsed.currentTier
        if (!parsed.currentUserName.isNullOrBlank()) {
          activeSpeakerName = parsed.currentUserName
        }
        if (!parsed.currentUserEmail.isNullOrBlank()) {
          authEmail = parsed.currentUserEmail
        }
        persistSessionPrefs(activeSessionToken, selectedTier, activeSpeakerName, authEmail)
      }
      if (!parsed.houseMode.isNullOrBlank()) {
        houseMode = parsed.houseMode
      }
      parsed.awayPolicy?.let { nextPolicy ->
        awayPolicy = nextPolicy
      }
      var resyncTriggered = forceBoardResync
      parsed.boardHealth?.let { nextBh ->
        val prevOnline = boardHealth.online
        if ((!prevOnline && nextBh.online) || nextBh.offlineResyncCount > boardHealth.offlineResyncCount) {
          resyncTriggered = true
          if (automationStatusIsError && automationStatusMessage.contains("mất kết nối", ignoreCase = true)) {
            automationStatusMessage = ""
            automationStatusIsError = false
          }
        }
        boardHealth = nextBh
      }
      if (parsed.offlineLockedDevices.isNotEmpty()) {
        offlineLockedDevices.clear()
        offlineLockedDevices.addAll(parsed.offlineLockedDevices)
      }
      if (parsed.devices.isNotEmpty() && activeSessionToken.isNotBlank()) {
        val reconciled = reconciler.reconcileSnapshot(
          revisionSeq = parsed.revisionSeq,
          devices = parsed.devices,
          forceBoardResync = resyncTriggered,
          serverTimestampMs = parsed.serverTimestampMs,
        )
        for ((id, isOn) in reconciled) {
          if (deviceStates.containsKey(id)) {
            deviceStates[id] = isOn
          }
        }
        for (d in parsed.devices) {
          deviceBoardOnline[d.id] = parsed.deviceBoardOnline[d.id] ?: boardHealth.online
        }
        for ((id, ls) in parsed.deviceLastSeenVi) {
          deviceLastSeenVi[id] = ls
        }
        val seenIds = parsed.allowedDeviceIds.ifEmpty { parsed.devices.map { it.id } }.toSet()
        if (seenIds.isNotEmpty()) {
          allowedDeviceIds.clear()
          allowedDeviceIds.addAll(seenIds)
        }
      }
      if (parsed.temperature != null) temperature = parsed.temperature
      if (parsed.humidity != null) humidity = parsed.humidity
      if (parsed.soilMoisture != null) soilMoisture = parsed.soilMoisture
      if (parsed.soundDetected != null) soundDetected = parsed.soundDetected
      if (parsed.soundEventCount != null) soundEventCount = parsed.soundEventCount

      parsed.timers?.let { list ->
        activeTimers.clear()
        activeTimers.addAll(list)
      }
      parsed.schedules?.let { list ->
        clockSchedules.clear()
        clockSchedules.addAll(list)
      }
      parsed.automationRules?.let { list ->
        automationRules.clear()
        automationRules.addAll(list)
      }
      parsed.compoundRules?.let { list ->
        compoundRules.clear()
        compoundRules.addAll(list)
      }
      parsed.customScenes?.let { list ->
        customScenes.clear()
        customScenes.addAll(list)
      }
      serverSynced = true
      lastSyncTime = SimpleDateFormat("HH:mm:ss", Locale.getDefault()).format(Date())
    }
  }

  suspend fun syncServerState() {
    val res = httpClient.request("/api/state", "GET") ?: return
    if (res.isSuccess) {
      applyServerSnapshotJson(res.body)
    }
  }

  fun showAutomationFeedback(
    message: String,
    isError: Boolean,
    speakMessage: String = "",
    pcm24kB64: String = "",
    audioVoice: String = "Aoede",
  ) {
    automationStatusMessage = message
    automationStatusIsError = isError
    if (speakMessage.isNotBlank() || isError) {
      speakerReply = speakMessage.ifBlank { message }
    }
    if (speakMessage.isNotBlank()) {
      speakOutLoud(speakMessage, pcm24kB64, audioVoice)
    }
    scope.launch {
      try {
        snackbarHostState.currentSnackbarData?.dismiss()
        snackbarHostState.showSnackbar(message)
      } catch (_: Exception) {}
    }
  }

  fun handleResponseWithConfirmation(
    res: HttpApiResult?,
    defaultSuccessMessage: String,
    defaultErrorMessage: String,
    speakOnResult: Boolean = false,
  ) {
    if (res == null) {
      showAutomationFeedback("Không thể kết nối máy chủ.", isError = true)
      return
    }
    val json = res.jsonOrNull()
    if (json == null) {
      showAutomationFeedback(defaultErrorMessage, isError = true)
      return
    }
    val ok = json.optBoolean("ok", false)
    val rbacBlocked = json.optBoolean("rbac_blocked", false)
    val needsConfirm = json.optBoolean("requires_confirmation", false)
    val pendingId = json.optString("pending_id").ifBlank { json.optString("confirm_token") }

    if (needsConfirm && pendingId.isNotBlank()) {
      val promptQ = json.optString("prompt_question")
        .ifBlank { extractServerSpokenReply(json) }
        .ifBlank { json.optString("summary") }
        .ifBlank { "Bạn có chắc chắn muốn thực hiện thao tác này?" }
      val summary = json.optString("summary").ifBlank { promptQ }
      val expiresSec = json.optInt("expires_in", 20).coerceIn(5, 120)
      pendingConfirmation = PendingAutomationConfirmation(
        pendingId = pendingId,
        summary = summary,
        promptQuestion = promptQ,
        actionKind = json.optString("action_kind", ""),
        expiresAtMs = System.currentTimeMillis() + expiresSec * 1000L,
      )
      showAutomationFeedback(
        promptQ,
        isError = false,
        speakMessage = if (speakOnResult) promptQ else "",
        pcm24kB64 = json.optString("pcm24k_b64", ""),
        audioVoice = json.optString("audio_voice", "Aoede"),
      )
      return
    }

    if (!ok || rbacBlocked) {
      val errMsg = json.optString("error")
        .ifBlank { json.optString("message") }
        .ifBlank { extractServerSpokenReply(json) }
        .ifBlank { defaultErrorMessage }
      val speech = if (speakOnResult) extractServerSpokenReply(json) else ""
      showAutomationFeedback(
        errMsg,
        isError = true,
        speakMessage = speech,
        pcm24kB64 = json.optString("pcm24k_b64", ""),
        audioVoice = json.optString("audio_voice", json.optString("voice_name", "Aoede")),
      )
      return
    }

    scope.launch {
      if (
        json.has("snapshot") ||
        json.has("timers") ||
        json.has("schedules") ||
        json.has("automation_rules") ||
        json.has("compound_rules") ||
        json.has("scenes") ||
        json.has("custom_commands")
      ) {
        applyServerSnapshotJson(res.body)
      } else {
        syncServerState()
      }
      val replyMsg = extractServerSpokenReply(json)
        .ifBlank { json.optString("message") }
        .ifBlank { defaultSuccessMessage }
      withContext(Dispatchers.Main) {
        showAutomationFeedback(
          replyMsg,
          isError = false,
          speakMessage = if (speakOnResult) replyMsg else "",
          pcm24kB64 = json.optString("pcm24k_b64", ""),
          audioVoice = json.optString("audio_voice", json.optString("voice_name", "Aoede")),
        )
      }
    }
  }

  fun executeAutomationRequest(
    endpoint: String,
    method: String,
    payload: JSONObject? = null,
    defaultSuccessMessage: String,
    defaultErrorMessage: String,
    speakOnResult: Boolean = false,
  ) {
    scope.launch(Dispatchers.IO) {
      val res = httpClient.request(endpoint, method, payload?.toString())
      withContext(Dispatchers.Main) {
        handleResponseWithConfirmation(res, defaultSuccessMessage, defaultErrorMessage, speakOnResult)
      }
    }
  }

  fun confirmPendingAutomation(pendingId: String, confirmed: Boolean) {
    pendingConfirmation = null
    val payload = JSONObject().apply {
      put("pending_id", pendingId)
      put("confirm_token", pendingId)
      put("confirmed", confirmed)
      put("decision", if (confirmed) "confirm" else "cancel")
      if (activeSessionToken.isNotBlank()) put("session_token", activeSessionToken)
    }
    scope.launch(Dispatchers.IO) {
      val res = httpClient.request("/api/automation/confirm", "POST", payload.toString())
      withContext(Dispatchers.Main) {
        if (res == null) {
          showAutomationFeedback("Không thể kết nối máy chủ để xác nhận.", isError = true)
          return@withContext
        }
        val json = res.jsonOrNull()
        if (!confirmed) {
          val cancelMsg = extractServerSpokenReply(json).ifBlank { "Đã hủy thao tác." }
          showAutomationFeedback(cancelMsg, isError = false, speakMessage = cancelMsg)
          if (json?.has("snapshot") == true) {
            scope.launch { applyServerSnapshotJson(res.body) }
          }
          return@withContext
        }
        handleResponseWithConfirmation(
          res = res,
          defaultSuccessMessage = "Đã xác nhận và thực thi thao tác.",
          defaultErrorMessage = "Không thể xác nhận thao tác.",
          speakOnResult = true,
        )
      }
    }
  }

  fun formatTimerScheduledFallback(deviceId: String, action: String, seconds: Int): String {
    val deviceName = devices.firstOrNull { it.serverId == deviceId }?.name
      ?.replaceFirstChar { it.lowercase() } ?: "thiết bị"
    val turnOn = when (action.lowercase(Locale.ROOT)) {
      "turn_on", "on", "open", "open_door" -> true
      "turn_off", "off", "close", "close_door" -> false
      else -> return "Đã đặt hẹn giờ."
    }
    val verb = if (deviceId == "main_door") {
      if (turnOn) "mở" else "đóng"
    } else {
      if (turnOn) "bật" else "tắt"
    }
    val delayTxt = when {
      seconds % 3600 == 0 -> "${seconds / 3600} giờ"
      seconds % 60 == 0 -> "${seconds / 60} phút"
      else -> "$seconds giây"
    }
    return "$delayTxt nữa sẽ $verb $deviceName."
  }

  fun createCountdownTimer(deviceId: String, action: String, seconds: Int, repeat: String = "once") {
    val payload = JSONObject().apply {
      put("device_id", deviceId)
      put("action", action)
      put("seconds", seconds)
      put("minutes", 0)
      put("hours", 0)
      put("repeat", repeat)
    }
    executeAutomationRequest(
      endpoint = "/api/timers",
      method = "POST",
      payload = payload,
      defaultSuccessMessage = formatTimerScheduledFallback(deviceId, action, seconds),
      defaultErrorMessage = "Không thể tạo hẹn giờ đếm ngược.",
    )
  }

  fun updateCountdownTimer(timerId: String, deviceId: String, action: String, seconds: Int, repeat: String) {
    val payload = JSONObject().apply {
      put("device_id", deviceId)
      put("action", action)
      put("seconds", seconds)
      put("minutes", 0)
      put("hours", 0)
      put("repeat", repeat)
    }
    executeAutomationRequest(
      endpoint = "/api/timers/${Uri.encode(timerId)}",
      method = "PATCH",
      payload = payload,
      defaultSuccessMessage = "Đã cập nhật hẹn giờ đếm ngược.",
      defaultErrorMessage = "Không thể cập nhật hẹn giờ.",
    )
  }

  fun createMobileScheduleTimer(deviceId: String, action: String, seconds: Int) {
    val payload = JSONObject().apply {
      put("device_id", deviceId)
      put("action", action)
      put("seconds", seconds)
    }
    executeAutomationRequest(
      endpoint = "/api/mobile/schedule",
      method = "POST",
      payload = payload,
      defaultSuccessMessage = formatTimerScheduledFallback(deviceId, action, seconds),
      defaultErrorMessage = "Không thể tạo lịch hẹn giờ.",
    )
  }

  fun deleteCountdownTimer(timerId: String) {
    executeAutomationRequest(
      endpoint = "/api/timers/${Uri.encode(timerId)}",
      method = "DELETE",
      defaultSuccessMessage = "Đã hủy hẹn giờ đếm ngược.",
      defaultErrorMessage = "Không thể hủy hẹn giờ.",
    )
  }

  fun createClockSchedule(
    deviceId: String,
    action: String,
    timeHhmm: String,
    scheduleType: String = "once",
    weekdays: List<Int> = emptyList(),
    label: String = "",
  ) {
    val payload = JSONObject().apply {
      put("device_id", deviceId)
      put("action", action)
      put("time_hhmm", timeHhmm)
      put("schedule_type", scheduleType)
      if (weekdays.isNotEmpty()) {
        put("weekdays", JSONArray(weekdays.distinct().sorted()))
      }
      if (label.isNotBlank()) put("label", label)
    }
    executeAutomationRequest(
      endpoint = "/api/schedules",
      method = "POST",
      payload = payload,
      defaultSuccessMessage = "Đã lưu lịch lúc $timeHhmm.",
      defaultErrorMessage = "Không thể tạo lịch theo giờ.",
    )
  }

  fun updateClockSchedule(
    scheduleId: String,
    deviceId: String? = null,
    action: String? = null,
    timeHhmm: String? = null,
    scheduleType: String? = null,
    weekdays: List<Int>? = null,
    enabled: Boolean? = null,
    label: String? = null,
  ) {
    val payload = JSONObject().apply {
      if (deviceId != null) put("device_id", deviceId)
      if (action != null) put("action", action)
      if (timeHhmm != null) put("time_hhmm", timeHhmm)
      if (scheduleType != null) put("schedule_type", scheduleType)
      if (weekdays != null) put("weekdays", JSONArray(weekdays.distinct().sorted()))
      if (enabled != null) put("enabled", enabled)
      if (label != null) put("label", label)
    }
    executeAutomationRequest(
      endpoint = "/api/schedules/${Uri.encode(scheduleId)}",
      method = "PATCH",
      payload = payload,
      defaultSuccessMessage = "Đã cập nhật lịch hẹn giờ.",
      defaultErrorMessage = "Không thể cập nhật lịch hẹn giờ.",
    )
  }

  fun deleteClockSchedule(scheduleId: String) {
    executeAutomationRequest(
      endpoint = "/api/schedules/${Uri.encode(scheduleId)}",
      method = "DELETE",
      defaultSuccessMessage = "Đã xóa lịch theo giờ.",
      defaultErrorMessage = "Không thể xóa lịch theo giờ.",
    )
  }

  fun createAutomationRule(
    whenDeviceId: String,
    whenState: String,
    thenDeviceId: String,
    thenAction: String,
    label: String = "",
  ) {
    val payload = JSONObject().apply {
      put("when_device_id", whenDeviceId)
      put("when_state", whenState)
      put("then_device_id", thenDeviceId)
      put("then_action", thenAction)
      if (label.isNotBlank()) put("label", label)
    }
    executeAutomationRequest(
      endpoint = "/api/rules",
      method = "POST",
      payload = payload,
      defaultSuccessMessage = "Đã tạo luật liên kết thiết bị.",
      defaultErrorMessage = "Không thể tạo luật liên kết.",
    )
  }

  fun toggleAutomationRuleEnabled(ruleId: String, enabled: Boolean) {
    val payload = JSONObject().apply { put("enabled", enabled) }
    executeAutomationRequest(
      endpoint = "/api/rules/${Uri.encode(ruleId)}",
      method = "PATCH",
      payload = payload,
      defaultSuccessMessage = if (enabled) "Đã bật luật liên kết." else "Đã tắt luật liên kết.",
      defaultErrorMessage = "Không thể cập nhật trạng thái luật.",
    )
  }

  fun deleteAutomationRule(ruleId: String) {
    executeAutomationRequest(
      endpoint = "/api/rules/${Uri.encode(ruleId)}",
      method = "DELETE",
      defaultSuccessMessage = "Đã xóa luật liên kết.",
      defaultErrorMessage = "Không thể xóa luật liên kết.",
    )
  }

  fun createCompoundRule(
    name: String,
    logic: String,
    conditions: List<CompoundConditionItem>,
    actions: List<CompoundActionItem>,
    elseActions: List<CompoundActionItem>,
    cooldownSeconds: Double,
    label: String,
  ) {
    val condArr = JSONArray().apply {
      conditions.forEach { c ->
        put(JSONObject().apply {
          put("source", c.source)
          if (c.source == "time_window") {
            put("start", c.startHhmm)
            put("end", c.endHhmm)
          } else {
            put("op", c.operator)
            val num = c.value.toDoubleOrNull()
            if (num != null) put("value", num) else put("value", c.value)
          }
        })
      }
    }
    val actArr = JSONArray().apply {
      actions.forEach { a ->
        put(JSONObject().apply {
          put("device_id", a.deviceId)
          put("action", a.action)
        })
      }
    }
    val elseArr = JSONArray().apply {
      elseActions.forEach { a ->
        put(JSONObject().apply {
          put("device_id", a.deviceId)
          put("action", a.action)
        })
      }
    }
    val payload = JSONObject().apply {
      if (name.isNotBlank()) put("name", name)
      put("logic", logic)
      put("conditions", condArr)
      put("actions", actArr)
      put("else_actions", elseArr)
      put("cooldown_seconds", cooldownSeconds)
      if (label.isNotBlank()) put("label", label)
    }
    executeAutomationRequest(
      endpoint = "/api/compound_rules",
      method = "POST",
      payload = payload,
      defaultSuccessMessage = "Đã tạo luật điều kiện phức hợp.",
      defaultErrorMessage = "Không thể tạo luật điều kiện phức hợp.",
    )
  }

  fun updateCompoundRule(
    ruleId: String,
    name: String,
    logic: String,
    conditions: List<CompoundConditionItem>,
    actions: List<CompoundActionItem>,
    elseActions: List<CompoundActionItem>,
    cooldownSeconds: Double,
    enabled: Boolean,
    label: String,
  ) {
    val condArr = JSONArray().apply {
      conditions.forEach { c ->
        put(JSONObject().apply {
          put("source", c.source)
          if (c.source == "time_window") {
            put("start", c.startHhmm)
            put("end", c.endHhmm)
          } else {
            put("op", c.operator)
            val num = c.value.toDoubleOrNull()
            if (num != null) put("value", num) else put("value", c.value)
          }
        })
      }
    }
    val actArr = JSONArray().apply {
      actions.forEach { a ->
        put(JSONObject().apply {
          put("device_id", a.deviceId)
          put("action", a.action)
        })
      }
    }
    val elseArr = JSONArray().apply {
      elseActions.forEach { a ->
        put(JSONObject().apply {
          put("device_id", a.deviceId)
          put("action", a.action)
        })
      }
    }
    val payload = JSONObject().apply {
      if (name.isNotBlank()) put("name", name)
      put("logic", logic)
      put("conditions", condArr)
      put("actions", actArr)
      put("else_actions", elseArr)
      put("cooldown_seconds", cooldownSeconds)
      put("enabled", enabled)
      if (label.isNotBlank()) put("label", label)
    }
    executeAutomationRequest(
      endpoint = "/api/compound_rules/${Uri.encode(ruleId)}",
      method = "PATCH",
      payload = payload,
      defaultSuccessMessage = "Đã cập nhật luật điều kiện phức hợp.",
      defaultErrorMessage = "Không thể cập nhật luật điều kiện phức hợp.",
    )
  }

  fun toggleCompoundRuleEnabled(ruleId: String, enabled: Boolean) {
    val payload = JSONObject().apply { put("enabled", enabled) }
    executeAutomationRequest(
      endpoint = "/api/compound_rules/${Uri.encode(ruleId)}",
      method = "PATCH",
      payload = payload,
      defaultSuccessMessage = if (enabled) "Đã bật luật tự động." else "Đã tạm tắt luật tự động.",
      defaultErrorMessage = "Không thể đổi trạng thái luật.",
    )
  }

  fun deleteCompoundRule(ruleId: String) {
    executeAutomationRequest(
      endpoint = "/api/compound_rules/${Uri.encode(ruleId)}",
      method = "DELETE",
      defaultSuccessMessage = "Đã xóa luật tự động.",
      defaultErrorMessage = "Không thể xóa luật tự động.",
    )
  }

  fun createCustomScene(phrase: String, stepsText: String, steps: List<CustomSceneStep> = emptyList()) {
    val payload = JSONObject().apply {
      put("phrase", phrase)
      if (steps.isNotEmpty()) {
        val arr = JSONArray()
        steps.forEach { st ->
          arr.put(JSONObject().apply {
            put("device_id", st.deviceId)
            put("action", st.action)
          })
        }
        put("steps", arr)
      }
      if (stepsText.isNotBlank()) {
        put("steps_text", stepsText)
      }
    }
    executeAutomationRequest(
      endpoint = "/api/scenes",
      method = "POST",
      payload = payload,
      defaultSuccessMessage = "Đã lưu ngữ cảnh '$phrase'.",
      defaultErrorMessage = "Không thể tạo ngữ cảnh.",
    )
  }

  fun updateCustomScene(
    commandId: String,
    phrase: String,
    stepsText: String,
    steps: List<CustomSceneStep>,
    enabled: Boolean,
  ) {
    val payload = JSONObject().apply {
      put("phrase", phrase)
      if (steps.isNotEmpty()) {
        val arr = JSONArray()
        steps.forEach { st ->
          arr.put(JSONObject().apply {
            put("device_id", st.deviceId)
            put("action", st.action)
          })
        }
        put("steps", arr)
      }
      if (stepsText.isNotBlank()) put("steps_text", stepsText)
      put("enabled", enabled)
    }
    executeAutomationRequest(
      endpoint = "/api/scenes/${Uri.encode(commandId)}",
      method = "PUT",
      payload = payload,
      defaultSuccessMessage = "Đã cập nhật ngữ cảnh '$phrase'.",
      defaultErrorMessage = "Không thể cập nhật ngữ cảnh.",
    )
  }

  fun toggleCustomSceneEnabled(commandId: String, enabled: Boolean) {
    val payload = JSONObject().apply { put("enabled", enabled) }
    executeAutomationRequest(
      endpoint = "/api/scenes/${Uri.encode(commandId)}",
      method = "PATCH",
      payload = payload,
      defaultSuccessMessage = if (enabled) "Đã bật ngữ cảnh." else "Đã tạm tắt ngữ cảnh.",
      defaultErrorMessage = "Không thể cập nhật ngữ cảnh.",
    )
  }

  fun deleteCustomScene(commandId: String) {
    executeAutomationRequest(
      endpoint = "/api/scenes/${Uri.encode(commandId)}",
      method = "DELETE",
      defaultSuccessMessage = "Đã xóa ngữ cảnh.",
      defaultErrorMessage = "Không thể xóa ngữ cảnh.",
    )
  }

  fun runCustomScene(scene: CustomSceneItem) {
    executeAutomationRequest(
      endpoint = "/api/scenes/${Uri.encode(scene.commandId)}/run",
      method = "POST",
      payload = JSONObject(),
      defaultSuccessMessage = "Đã chạy ngữ cảnh '${scene.phrase}'.",
      defaultErrorMessage = "Không thể chạy ngữ cảnh '${scene.phrase}'.",
      speakOnResult = true,
    )
  }

  fun setHouseMode(targetMode: String) {
    val norm = targetMode.trim().uppercase(Locale.ROOT)
    val prevMode = houseMode
    houseMode = norm
    scope.launch(Dispatchers.IO) {
      val res = httpClient.request(
        "/api/house_mode",
        "POST",
        JSONObject().apply { put("mode", norm) }.toString(),
      )
      withContext(Dispatchers.Main) {
        if (res != null && res.isSuccess) {
          val json = res.jsonOrNull()
          val m = json?.optString("house_mode", norm)?.uppercase(Locale.ROOT) ?: norm
          houseMode = m
          val label = if (m == "AWAY") "Vắng nhà (AWAY)" else "Ở nhà (HOME)"
          showAutomationFeedback("Đã chuyển chế độ nhà: $label", isError = false)
          if (json?.has("snapshot") == true) {
            scope.launch { applyServerSnapshotJson(res.body) }
          }
        } else {
          houseMode = prevMode
          val err = res?.jsonOrNull()?.optString("error").orEmpty()
            .ifBlank { "Không thể đổi chế độ nhà." }
          showAutomationFeedback(err, isError = true)
        }
      }
    }
  }

  fun saveAwayPolicy(next: AwayPolicyConfig) {
    val prevPolicy = awayPolicy
    awayPolicy = next
    val payload = JSONObject().apply {
      put("lock_guest_tier3", next.lockGuestTier3)
      put("auto_close_devices", JSONArray(next.autoCloseDevices))
    }.toString()
    scope.launch(Dispatchers.IO) {
      val res = httpClient.request("/api/house_mode/policy", "POST", payload)
      withContext(Dispatchers.Main) {
        val json = res?.jsonOrNull()
        if (res != null && res.isSuccess && (json?.optBoolean("ok", true) == true)) {
          val polObj = json?.optJSONObject("away_policy") ?: json?.takeIf { it.has("lock_guest_tier3") }
          SnapshotParser.parseAwayPolicy(polObj)?.let { serverPolicy ->
            awayPolicy = serverPolicy
          }
          showAutomationFeedback("Đã lưu cấu hình chế độ Vắng nhà.", isError = false)
          if (json?.has("snapshot") == true) {
            scope.launch { applyServerSnapshotJson(res.body) }
          }
        } else {
          awayPolicy = prevPolicy
          val err = json?.optString("error").orEmpty()
            .ifBlank { "Không thể lưu cấu hình chế độ Vắng nhà." }
          showAutomationFeedback(err, isError = true)
        }
      }
    }
  }

  fun resetAutomation(scopeName: String) {
    val payload = JSONObject().apply { put("scope", scopeName) }
    executeAutomationRequest(
      endpoint = "/api/automation/reset",
      method = "POST",
      payload = payload,
      defaultSuccessMessage = "Đã đặt lại dữ liệu tự động hóa ($scopeName).",
      defaultErrorMessage = "Không thể đặt lại tự động hóa.",
      speakOnResult = true,
    )
  }

  fun refreshAuthOverview() {
    if (!isAuthenticated || selectedTier != 1) return
    scope.launch(Dispatchers.IO) {
      val res = httpClient.request("/api/auth3/overview", "GET") ?: return@launch
      if (res.isSuccess) {
        val parsed = SnapshotParser.parseAuthOverviewMembers(res.body)
        withContext(Dispatchers.Main) {
          familyMembers.clear()
          familyMembers.addAll(parsed)
        }
      }
    }
  }

  fun refreshOwnerPinStatus() {
    if (!isAuthenticated || selectedTier != 1) return
    scope.launch(Dispatchers.IO) {
      val res = httpClient.request("/api/auth3/owner_pin/status", "GET") ?: return@launch
      val json = res.jsonOrNull() ?: return@launch
      withContext(Dispatchers.Main) {
        val pinSet = json.optBoolean("pin_set", false)
        ownerPinIsSet = pinSet
        guestNeedsPinSetup = !pinSet
      }
    }
  }

  suspend fun sendOwnerPinResetOtp(): OtpRequestResult {
    val res = httpClient.request("/api/auth3/owner_pin/forgot", "POST", "{}")
      ?: return OtpRequestResult(false, "Không thể kết nối máy chủ để gửi OTP đặt lại PIN.")
    val json = res.jsonOrNull() ?: JSONObject()
    val ok = json.optBoolean("ok", false)
    val msg = if (ok) {
      json.optString("message").ifBlank { "Đã gửi mã OTP đặt lại PIN về Gmail Chủ nhà." }
    } else {
      json.optString("error").ifBlank { json.optString("message", "Không thể gửi OTP đặt lại PIN.") }
    }
    return OtpRequestResult(ok, msg, res.retryAfterSeconds)
  }

  suspend fun confirmOwnerPinReset(otp: String, newPin: String, confirmPin: String): Pair<Boolean, String> {
    val payload = JSONObject().apply {
      put("otp_code", otp.trim())
      put("pin", newPin.trim())
      put("pin_confirm", confirmPin.trim())
    }.toString()
    val res = httpClient.request("/api/auth3/owner_pin/reset", "POST", payload)
      ?: return false to "Không thể kết nối máy chủ để đặt lại PIN."
    val json = res.jsonOrNull() ?: JSONObject()
    val ok = json.optBoolean("ok", false)
    val msg = if (ok) {
      json.optString("message").ifBlank { "Đã đặt lại mã PIN Chủ nhà thành công." }
    } else {
      json.optString("error").ifBlank { json.optString("message", "Không thể đặt lại mã PIN.") }
    }
    withContext(Dispatchers.Main) {
      ownerPinIsError = !ok
      ownerPinStatusMessage = msg
      if (ok) {
        ownerPinIsSet = true
        guestNeedsPinSetup = false
      }
    }
    return ok to msg
  }

  fun refreshGuestInvites() {
    if (!isAuthenticated || selectedTier != 1) return
    scope.launch(Dispatchers.IO) {
      val res = httpClient.request("/api/auth3/guest_invites", "GET") ?: return@launch
      if (res.isSuccess) {
        val parsed = SnapshotParser.parseGuestInvitesList(res.body)
        withContext(Dispatchers.Main) {
          guestInvitesList.clear()
          guestInvitesList.addAll(parsed)
        }
      }
    }
  }

  fun revokeGuestInvite(inviteId: String) {
    if (!isAuthenticated || selectedTier != 1) return
    scope.launch(Dispatchers.IO) {
      val res = httpClient.request("/api/auth3/guest_invites/${Uri.encode(inviteId)}/revoke", "POST", "{}")
      withContext(Dispatchers.Main) {
        val json = res?.jsonOrNull()
        if (res != null && res.isSuccess && (json?.optBoolean("ok", true) == true)) {
          guestInviteIsError = false
          guestInviteStatus = "Đã thu hồi mã mời thành công."
          refreshGuestInvites()
        } else {
          guestInviteIsError = true
          guestInviteStatus = json?.optString("error").orEmpty().ifBlank { "Không thể thu hồi mã mời." }
        }
      }
    }
  }

  fun refreshLogsDashboard() {
    if (!isAuthenticated || selectedTier != 1) return
    logsLoading = true
    logsErrorMessage = ""
    scope.launch(Dispatchers.IO) {
      val catEnc = Uri.encode(logsCategoryFilter)
      val qEnc = Uri.encode(logsSearchQuery.trim())
      val res = httpClient.request("/api/logs/dashboard?category=$catEnc&q=$qEnc", "GET")
      withContext(Dispatchers.Main) {
        logsLoading = false
        if (res == null) {
          logsErrorMessage = "Không thể kết nối máy chủ để tải nhật ký."
          return@withContext
        }
        val parsed = SnapshotParser.parseLogsDashboard(res.body)
        if (parsed == null || !res.isSuccess) {
          logsErrorMessage = res.jsonOrNull()?.optString("error").orEmpty()
            .ifBlank { "Không thể tải nhật ký (HTTP ${res.statusCode})." }
          return@withContext
        }
        auditLogs.clear()
        auditLogs.addAll(parsed.auditLogs)
        knowledgeBaseItems.clear()
        knowledgeBaseItems.addAll(parsed.knowledgeBase)
      }
    }
  }

  fun addKnowledgeEntry(topic: String, keywords: String, content: String, minTier: Int) {
    if (topic.isBlank() || content.isBlank()) {
      logsErrorMessage = "Vui lòng nhập đầy đủ chủ đề và nội dung hướng dẫn."
      return
    }
    scope.launch(Dispatchers.IO) {
      val payload = JSONObject().apply {
        put("topic", topic.trim())
        put("keywords", keywords.trim())
        put("content", content.trim())
        put("min_tier", minTier)
      }.toString()
      val res = httpClient.request("/api/logs/knowledge/add", "POST", payload)
      withContext(Dispatchers.Main) {
        val json = res?.jsonOrNull()
        if (res != null && res.isSuccess && (json?.optBoolean("ok", false) == true)) {
          logsErrorMessage = ""
          showAutomationFeedback("Đã lưu mục cấu hình trợ lý.", isError = false)
          refreshLogsDashboard()
        } else {
          logsErrorMessage = json?.optString("error").orEmpty().ifBlank { "Không thể lưu cấu hình trợ lý." }
        }
      }
    }
  }

  val micPermissionLauncher = rememberLauncherForActivityResult(
    ActivityResultContracts.RequestPermission()
  ) { granted ->
    micPermissionGranted = granted
    if (granted) micErrorState = false
  }

  LaunchedEffect(showVoiceSheet) {
    if (showVoiceSheet) {
      val granted = ContextCompat.checkSelfPermission(
        context,
        Manifest.permission.RECORD_AUDIO,
      ) == PackageManager.PERMISSION_GRANTED
      micPermissionGranted = granted
      if (!granted) {
        micPermissionLauncher.launch(Manifest.permission.RECORD_AUDIO)
      }
    }
  }

  // Startup session verification via GET /api/session/role
  LaunchedEffect(Unit) {
    val savedToken = activeSessionToken
    if (savedToken.isNotBlank()) {
      httpClient.activeSessionToken = savedToken
      val roleRes = httpClient.request("/api/session/role", "GET")
      if (roleRes == null) {
        // Offline / server temporarily unreachable: keep token for retry or LAN mode
        serverSynced = false
      } else if (roleRes.isUnauthorized) {
        performCleanLogout("Phiên trước đã hết hạn. Vui lòng đăng nhập lại.", isError = true)
      } else if (roleRes.isSuccess) {
        val obj = roleRes.jsonOrNull()
        if (obj != null && obj.optBoolean("authenticated", false)) {
          val t = obj.optInt("tier", selectedTier).takeIf { it in 1..3 } ?: selectedTier
          val nm = obj.optString("display_name").ifBlank { activeSpeakerName }
          val em = obj.optString("email").ifBlank { authEmail }
          selectedTier = t
          activeSpeakerName = nm
          authEmail = em
          persistSessionPrefs(savedToken, t, nm, em)
          syncServerState()
          if (t == 1) {
            refreshOwnerPinStatus()
            refreshAuthOverview()
            refreshGuestInvites()
          }
        } else {
          performCleanLogout("Phiên không còn hợp lệ. Vui lòng đăng nhập lại.", isError = true)
        }
      }
    }
  }

  // Countdown tick for local timers
  LaunchedEffect(activeTimers.isNotEmpty(), isOnlineMode) {
    while (activeTimers.isNotEmpty()) {
      delay(1000L)
      var hitZero = false
      for (i in activeTimers.indices) {
        val t = activeTimers[i]
        val next = (t.remainingSeconds - 1).coerceAtLeast(0)
        if (next == 0) hitZero = true
        if (next != t.remainingSeconds) {
          activeTimers[i] = t.copy(
            remainingSeconds = next,
            remainingLabel = if (next > 0) "$next giây" else "Sắp thực thi",
          )
        }
      }
      if (hitZero && isOnlineMode) {
        delay(800L)
        syncServerState()
      }
    }
  }

  // Realtime WebSocket /ws?ticket=... with SSE /api/events fallback
  LaunchedEffect(isOnlineMode, activeSessionToken, serverBaseUrl) {
    httpClient.activeSessionToken = activeSessionToken
    if (!isOnlineMode || activeSessionToken.isBlank()) {
      try { activeWebSocket?.close(1000, "inactive") } catch (_: Exception) {}
      activeWebSocket = null
      wsConnected = false
      wsGeminiConnected = false
      if (activeSessionToken.isBlank()) serverSynced = false
      return@LaunchedEffect
    }

    syncServerState()

    while (isActive && isOnlineMode && activeSessionToken.isNotBlank()) {
      val ticketRes = httpClient.request("/api/auth/ws_ticket", "POST", "{}")
      if (ticketRes?.isUnauthorized == true) {
        break
      }
      val ticket = ticketRes?.jsonOrNull()?.optString("ticket", "").orEmpty()
      val baseForWs = ticketRes?.baseUrl?.takeIf { it.isNotBlank() }
        ?: httpClient.activeWorkingBase.takeIf { it.isNotBlank() }
        ?: serverBaseUrl

      var wsEnded = false
      if (ticket.isNotBlank() && !baseForWs.contains("vercel.app", ignoreCase = true)) {
        val wsClosedSignal = kotlinx.coroutines.CompletableDeferred<Boolean>()
        val ws = httpClient.openWebSocket(
          baseHttpUrl = baseForWs,
          ticket = ticket,
          listener = object : WebSocketListener() {
            override fun onOpen(webSocket: WebSocket, response: Response) {
              scope.launch(Dispatchers.Main) {
                wsConnected = true
                serverSynced = true
              }
            }

            override fun onMessage(webSocket: WebSocket, text: String) {
              val msg = try { JSONObject(text) } catch (_: Exception) { null } ?: return
              when (msg.optString("type")) {
                "gemini_status" -> {
                  val connOk = msg.optBoolean("connected", false) && msg.optString("model").isNotBlank()
                  scope.launch(Dispatchers.Main) { wsGeminiConnected = connOk }
                }
                "state_snapshot" -> {
                  scope.launch { applyServerSnapshotJson(text) }
                }
                "device_updated" -> {
                  val devId = msg.optString("device_id", "").trim()
                  val newState = msg.optString("new_state", "").trim()
                  val revSeq = msg.optLong("revision_seq", 0L)
                  val devVer = msg.optLong("version", 0L)
                  val cSeq = msg.optLong("last_client_seq", 0L)
                  val cId = msg.optString("last_client_id", "").trim()
                  val revTsNs = msg.optLong("revision_ts_ns", 0L)
                  val cTsMs = msg.optLong("last_client_ts_ms", 0L)
                  if (devId.isNotEmpty() && newState.isNotEmpty()) {
                    scope.launch(Dispatchers.Main) {
                      val rec = reconciler.reconcileSnapshot(
                        revisionSeq = revSeq,
                        devices = listOf(ReconciledDeviceInput(devId, newState, devVer, cSeq, cId, cTsMs)),
                        serverTimestampMs = if (revTsNs > 0L) revTsNs / 1_000_000L else 0L,
                      )
                      rec[devId]?.let { if (deviceStates.containsKey(devId)) deviceStates[devId] = it }
                    }
                  }
                }
                "house_mode_changed" -> {
                  val nextMode = msg.optString("house_mode", "").uppercase(Locale.ROOT)
                  if (nextMode == "HOME" || nextMode == "AWAY") {
                    scope.launch(Dispatchers.Main) { houseMode = nextMode }
                  }
                }
                "away_policy_updated" -> {
                  val polObj = msg.optJSONObject("away_policy") ?: msg
                  SnapshotParser.parseAwayPolicy(polObj)?.let { nextPol ->
                    scope.launch(Dispatchers.Main) { awayPolicy = nextPol }
                  }
                }
                "input_transcription" -> {
                  val full = msg.optString("full_text").ifBlank { msg.optString("text") }.trim()
                  if (full.isNotEmpty()) {
                    scope.launch(Dispatchers.Main) {
                      lastSpokenText = full
                      hasVoiceCommandResult = true
                    }
                  }
                }
                "output_transcription" -> {
                  val full = msg.optString("full_text").ifBlank { msg.optString("text") }.trim()
                  if (full.isNotEmpty()) {
                    scope.launch(Dispatchers.Main) {
                      speakerReply = full
                    }
                  }
                }
                "audio_chunk" -> {
                  val b64 = msg.optString("pcm24k_b64", "")
                  val av = msg.optString("audio_voice", msg.optString("voice", "Aoede"))
                  if (ttsEnabled && b64.isNotBlank() && (av.isBlank() || av.equals("Aoede", ignoreCase = true))) {
                    if (!activeVoiceFirstAudioRecorded && activeVoiceTurnStartMs > 0L) {
                      activeVoiceFirstAudioRecorded = true
                      val ttfa = System.currentTimeMillis() - activeVoiceTurnStartMs
                      val src = msg.optString("audio_source", "gemini_live_aoede")
                      scope.launch(Dispatchers.Main) {
                        voiceTelemetry = voiceTelemetry.copy(
                          transport = "WS_LIVE",
                          ttfaMs = ttfa,
                          audioSource = src,
                        )
                      }
                    }
                    voiceAudioEngine.writeStreamPcm24kBase64(b64, "ws_audio_chunk")
                  }
                }
                "first_audio_metrics" -> {
                  val audioMs = if (msg.has("audio_ms") && !msg.isNull("audio_ms")) msg.optLong("audio_ms") else null
                  val toolMs = if (msg.has("tool_ms") && !msg.isNull("tool_ms")) msg.optLong("tool_ms") else null
                  scope.launch(Dispatchers.Main) {
                    voiceTelemetry = voiceTelemetry.copy(
                      transport = "WS_LIVE",
                      sttOrTurnMs = toolMs ?: voiceTelemetry.sttOrTurnMs,
                      ttfaMs = audioMs ?: voiceTelemetry.ttfaMs,
                    )
                  }
                }
                "turn_complete" -> {
                  val heard = msg.optString("heard").trim()
                  val said = msg.optString("said").trim()
                  val toolMs = if (msg.has("tool_ms") && !msg.isNull("tool_ms")) msg.optLong("tool_ms") else null
                  val audioMs = if (msg.has("audio_ms") && !msg.isNull("audio_ms")) msg.optLong("audio_ms") else null
                  scope.launch(Dispatchers.Main) {
                    if (heard.isNotEmpty()) {
                      lastSpokenText = heard
                      hasVoiceCommandResult = true
                    }
                    if (said.isNotEmpty()) {
                      speakerReply = said
                    }
                    if (heard.isNotEmpty() && said.isNotEmpty()) {
                      voiceConversation.add(0, heard to said)
                      if (voiceConversation.size > 12) voiceConversation.removeAt(voiceConversation.lastIndex)
                    }
                    voiceTelemetry = voiceTelemetry.copy(
                      transport = "WS_LIVE",
                      sttOrTurnMs = toolMs ?: voiceTelemetry.sttOrTurnMs,
                      ttfaMs = audioMs ?: voiceTelemetry.ttfaMs,
                    )
                  }
                }
                "interrupted" -> {
                  voiceAudioEngine.stopPlaybackImmediately()
                }
                "rbac_blocked" -> {
                  val reason = msg.optString("reason").ifBlank { msg.optString("message") }.trim()
                  if (reason.isNotEmpty()) {
                    scope.launch(Dispatchers.Main) {
                      showAutomationFeedback(reason, isError = true)
                    }
                  }
                }
                "session_revoked" -> {
                  scope.launch(Dispatchers.Main) {
                    performCleanLogout("Phiên đăng nhập đã bị thu hồi.", isError = true)
                  }
                }
              }
            }

            override fun onClosing(webSocket: WebSocket, code: Int, reason: String) {
              webSocket.close(1000, null)
              scope.launch(Dispatchers.Main) {
                wsConnected = false
                wsGeminiConnected = false
                if (code == 4401) {
                  performCleanLogout("Phiên đã hết hạn (WS 4401). Vui lòng đăng nhập lại.", isError = true)
                }
              }
              wsClosedSignal.complete(true)
            }

            override fun onFailure(webSocket: WebSocket, t: Throwable, response: Response?) {
              scope.launch(Dispatchers.Main) {
                wsConnected = false
                wsGeminiConnected = false
                if (response?.code == 401) {
                  performCleanLogout("Phiên đã hết hạn (HTTP 401). Vui lòng đăng nhập lại.", isError = true)
                }
              }
              wsClosedSignal.complete(false)
            }
          },
        )
        activeWebSocket = ws
        wsEnded = wsClosedSignal.await()
        activeWebSocket = null
        wsConnected = false
        wsGeminiConnected = false
      }

      if (!isActive || !isOnlineMode || activeSessionToken.isBlank()) break

      // Fallback SSE /api/events across all candidate bases (including 10.0.2.2)
      var sseHandled = false
      for (base in httpClient.candidateBases()) {
        val sseTicketRes = httpClient.request("/api/auth/ws_ticket", "POST", "{}")
        if (sseTicketRes?.isUnauthorized == true) {
          sseHandled = true
          break
        }
        val sseTicket = sseTicketRes?.jsonOrNull()?.optString("ticket", "").orEmpty()
        val code = httpClient.runSseOnce(
          base = base,
          ticket = sseTicket,
          isStillActive = { isActive && isOnlineMode && activeSessionToken.isNotBlank() },
          onJsonEvent = { payloadJson -> applyServerSnapshotJson(payloadJson) },
        )
        if (code == 401) {
          sseHandled = true
          break
        }
        if (code == 200) {
          sseHandled = true
          break
        }
      }
      if (!isActive || !isOnlineMode || activeSessionToken.isBlank()) break
      syncServerState()
      delay(if (wsEnded || sseHandled) 500L else 2500L)
    }
  }

  fun performRegisterAccount() {
    if (authEmail.isBlank() || authPassword.isBlank() || authConfirmPassword.isBlank()) {
      authStatusColor = accentRed
      authStatusMessage = "Vui lòng nhập đầy đủ email, mật khẩu và xác nhận mật khẩu."
      return
    }
    if (authPassword != authConfirmPassword) {
      authStatusColor = accentRed
      authStatusMessage = "Mật khẩu xác nhận không khớp."
      return
    }
    val cleanEmail = authEmail.trim()
    val displayName = cleanEmail.substringBefore("@").ifBlank { "Người dùng" }
    authStatusMessage = "Đang đăng ký tài khoản..."
    authStatusColor = accentCyan
    scope.launch(Dispatchers.IO) {
      val payload = JSONObject().apply {
        put("email", cleanEmail)
        put("password", authPassword)
        put("confirm_password", authConfirmPassword)
        put("display_name", displayName)
        put("source", "Android_Compose_3Layer")
      }.toString()
      val res = httpClient.request("/api/auth3/register_or_set_password", "POST", payload, triggerUnauthorizedLogout = false)
      withContext(Dispatchers.Main) {
        if (res != null) {
          val json = res.jsonOrNull() ?: JSONObject()
          if (json.optBoolean("ok")) {
            authStepDone = maxOf(authStepDone, 1)
            val permActive = json.optBoolean("permission_active", false)
            if (permActive) {
              activeSpeakerName = displayName
            }
            authStatusColor = accentGreen
            authStatusMessage = json.optString("message").ifBlank {
              "Đã đăng ký tài khoản: $cleanEmail. Chờ Chủ nhà duyệt quyền trước khi đăng nhập."
            }
          } else {
            authStatusColor = accentRed
            authStatusMessage = json.optString("error", json.optString("message", "Đăng ký tài khoản thất bại!"))
          }
        } else {
          authStatusColor = accentRed
          authStatusMessage = "Không thể kết nối máy chủ để đăng ký."
        }
      }
    }
  }

  fun performLayer1Login(method: String) {
    if (authEmail.isBlank() || (method == "password" && authPassword.isBlank())) {
      authStatusColor = accentRed
      authStatusMessage = "Vui lòng nhập email và mật khẩu."
      return
    }
    val cleanEmail = authEmail.trim()
    val displayName = cleanEmail.substringBefore("@").ifBlank { "Người dùng" }
    authStatusMessage = "Đang kết nối Lớp 1..."
    authStatusColor = accentCyan
    scope.launch(Dispatchers.IO) {
      val payload = JSONObject().apply {
        put("email", cleanEmail)
        put("password", authPassword)
        put("login_method", method)
        put("source", "Android_Compose_3Layer")
        put("send_gmail", !cleanEmail.endsWith("@example.com"))
      }.toString()
      val res = httpClient.request("/api/auth3/layer1_login", "POST", payload, triggerUnauthorizedLogout = false)
      withContext(Dispatchers.Main) {
        if (res != null) {
          val json = res.jsonOrNull() ?: JSONObject()
          if (res.isRateLimited) {
            val waitSec = maxOf(1, res.retryAfterSeconds)
            authOtpResendCountdownSec = maxOf(authOtpResendCountdownSec, waitSec)
            authStatusColor = accentRed
            authStatusMessage = json.optString("error")
              .ifBlank { "Quá nhiều lần thử. Vui lòng chờ $waitSec giây." }
            return@withContext
          }
          if (json.optBoolean("ok")) {
            authStepDone = maxOf(authStepDone, 1)
            val accName = json.optJSONObject("account")?.optString("display_name")
              ?.ifBlank { displayName } ?: displayName
            val returnedToken = json.optString("session_token", "")
              .ifBlank { httpClient.sessionCookies["sh_session_token"] ?: httpClient.sessionCookies["session_token"] ?: "" }
            val otpRequired = json.optBoolean("otp_required", false)
            if (returnedToken.isNotBlank() && !otpRequired) {
              httpClient.activeSessionToken = returnedToken
              activeSessionToken = returnedToken
              activeSpeakerName = accName
              authOtpRequired = false
              val serverTier = json.optInt("tier", 0).let {
                if (it in 1..3) it else json.optJSONObject("account")?.optInt("tier", 0) ?: 0
              }
              if (serverTier in 1..3) selectedTier = serverTier
              persistSessionPrefs(returnedToken, selectedTier, accName, cleanEmail, null, "", "")
              authStatusColor = accentGreen
              authStatusMessage = "Đăng nhập thành công: $cleanEmail"
              currentTab = 0
              accountSubScreen = "menu"
              scope.launch {
                syncServerState()
                if (selectedTier == 1) {
                  refreshOwnerPinStatus()
                  refreshAuthOverview()
                  refreshGuestInvites()
                }
              }
            } else if (otpRequired) {
              authOtpRequired = true
              authOtpResendCountdownSec = maxOf(60, res.retryAfterSeconds)
              authOtpInput = ""
              authStatusColor = accentAmber
              authStatusMessage = json.optString("message").ifBlank {
                "Đã xác thực mật khẩu. Vui lòng nhập mã OTP 6 số gửi qua Gmail."
              }
            } else {
              authStatusColor = accentRed
              authStatusMessage = json.optString("error", "Chưa nhận được phiên đăng nhập từ máy chủ.")
            }
          } else {
            authStatusColor = accentRed
            authStatusMessage = json.optString("error", json.optString("message", "Đăng nhập Lớp 1 thất bại!"))
          }
        } else {
          authStatusColor = accentRed
          authStatusMessage = "Không thể kết nối máy chủ."
        }
      }
    }
  }

  fun resendLayer2Otp() {
    val cleanEmail = authEmail.trim()
    if (cleanEmail.isBlank()) {
      authStatusColor = accentRed
      authStatusMessage = "Vui lòng nhập email trước khi gửi lại OTP."
      return
    }
    if (authOtpResendCountdownSec > 0) return
    authStatusColor = accentCyan
    authStatusMessage = "Đang gửi lại mã OTP Lớp 2..."
    scope.launch(Dispatchers.IO) {
      val payload = JSONObject().apply {
        put("email", cleanEmail)
        put("source", "Android_Compose_3Layer")
      }.toString()
      val res = httpClient.request("/api/auth3/layer2_send_otp", "POST", payload, triggerUnauthorizedLogout = false)
      withContext(Dispatchers.Main) {
        if (res == null) {
          authStatusColor = accentRed
          authStatusMessage = "Không thể kết nối máy chủ để gửi lại OTP."
          return@withContext
        }
        val json = res.jsonOrNull() ?: JSONObject()
        if (res.isRateLimited) {
          val waitSec = maxOf(1, res.retryAfterSeconds)
          authOtpResendCountdownSec = waitSec
          authStatusColor = accentRed
          authStatusMessage = json.optString("error").ifBlank { "Vui lòng chờ $waitSec giây trước khi gửi lại OTP." }
        } else if (json.optBoolean("ok")) {
          authOtpResendCountdownSec = maxOf(60, res.retryAfterSeconds)
          authStatusColor = accentGreen
          authStatusMessage = json.optString("message").ifBlank { "Đã gửi lại mã OTP 6 số tới Gmail." }
        } else {
          authStatusColor = accentRed
          authStatusMessage = json.optString("error", "Không thể gửi lại mã OTP.")
        }
      }
    }
  }

  fun performLayer2OtpVerify(overrideOtp: String? = null) {
    val code = (overrideOtp ?: authOtpInput).trim()
    if (code.length < 4) {
      authStatusColor = accentRed
      authStatusMessage = "Vui lòng nhập mã OTP hợp lệ."
      return
    }
    authStatusMessage = "Đang kiểm tra mã OTP..."
    authStatusColor = accentCyan
    scope.launch(Dispatchers.IO) {
      val payload = JSONObject().apply {
        put("email", authEmail.trim())
        put("otp_code", code)
        put("otp", code)
        put("purpose", "layer2_login")
        put("source", "Android_Compose_3Layer")
      }.toString()
      val res = httpClient.request("/api/auth3/layer2_verify_otp", "POST", payload, triggerUnauthorizedLogout = false)
      withContext(Dispatchers.Main) {
        if (res != null) {
          val json = res.jsonOrNull() ?: JSONObject()
          if (res.isRateLimited) {
            val waitSec = maxOf(1, res.retryAfterSeconds)
            authOtpResendCountdownSec = maxOf(authOtpResendCountdownSec, waitSec)
            authStatusColor = accentRed
            authStatusMessage = json.optString("error").ifBlank { "Quá nhiều lần thử OTP. Chờ $waitSec giây." }
            return@withContext
          }
          if (json.optBoolean("ok")) {
            authStepDone = maxOf(authStepDone, 2)
            authOtpRequired = false
            authOtpResendCountdownSec = 0
            authStatusColor = accentGreen
            val returnedToken = json.optString("session_token", "")
              .ifBlank { httpClient.sessionCookies["sh_session_token"] ?: httpClient.sessionCookies["session_token"] ?: "" }
            val serverTier = json.optInt("tier", 0)
            if (serverTier in 1..3) selectedTier = serverTier
            val accName = json.optJSONObject("session")?.optString("display_name")
              ?.ifBlank { authEmail.substringBefore("@") }
              ?: authEmail.substringBefore("@").ifBlank { "Chủ nhà" }
            activeSpeakerName = accName
            if (returnedToken.isNotBlank()) {
              httpClient.activeSessionToken = returnedToken
              activeSessionToken = returnedToken
              persistSessionPrefs(returnedToken, selectedTier, accName, authEmail.trim(), null, "", "")
            }
            authStatusMessage = "Xác thực OTP thành công! Đã đăng nhập."
            currentTab = 0
            accountSubScreen = "menu"
            scope.launch {
              syncServerState()
              if (selectedTier == 1) {
                refreshOwnerPinStatus()
                refreshAuthOverview()
                refreshGuestInvites()
              }
            }
          } else {
            authStatusColor = accentRed
            authStatusMessage = json.optString("error", json.optString("message", "Mã OTP không đúng hoặc hết hạn!"))
          }
        } else {
          authStatusColor = accentRed
          authStatusMessage = "Không thể kết nối máy chủ để xác thực OTP."
        }
      }
    }
  }

  fun extractInviteToken(rawCode: String): String {
    val trimmed = rawCode.trim()
    if (trimmed.isBlank()) return ""
    if (trimmed.startsWith("http://", ignoreCase = true) || trimmed.startsWith("https://", ignoreCase = true)) {
      try {
        val uri = Uri.parse(trimmed)
        val qToken = uri.getQueryParameter("token") ?: uri.getQueryParameter("invite")
        if (!qToken.isNullOrBlank()) return qToken.trim()
        val lastSeg = uri.lastPathSegment
        if (!lastSeg.isNullOrBlank() && lastSeg != "guest" && lastSeg != "guest_enroll") {
          return lastSeg.trim()
        }
      } catch (_: Exception) {}
    }
    return trimmed
  }

  fun redeemGuestQrCode(rawCode: String) {
    val token = extractInviteToken(rawCode)
    if (token.isBlank()) {
      authStatusColor = accentRed
      authStatusMessage = "Mã QR mời khách không hợp lệ."
      showAutomationFeedback(authStatusMessage, isError = true)
      return
    }
    authStatusColor = accentCyan
    authStatusMessage = "Đang xác thực mã mời QR với máy chủ..."
    scope.launch(Dispatchers.IO) {
      val payload = JSONObject().apply { put("token", token) }.toString()
      val res = httpClient.request("/api/guest/redeem", "POST", payload, triggerUnauthorizedLogout = false)
      withContext(Dispatchers.Main) {
        if (res == null) {
          authStatusColor = accentRed
          authStatusMessage = "Không thể kết nối máy chủ để đổi mã QR mời."
          showAutomationFeedback(authStatusMessage, isError = true)
          return@withContext
        }
        val json = res.jsonOrNull() ?: JSONObject()
        if (json.optBoolean("ok")) {
          val returnedToken = json.optString("session_token", "")
            .ifBlank { httpClient.sessionCookies["sh_session_token"] ?: httpClient.sessionCookies["session_token"] ?: "" }
          val tierVal = json.optInt("tier", 3).coerceIn(1, 3)
          val gName = json.optString("guest_name", "").trim()
          val durLabel = json.optString("duration_label", "").trim()
          val expAt = if (json.has("expires_at") && !json.isNull("expires_at")) {
            json.optDouble("expires_at", 0.0).takeIf { it > 0.0 }
          } else null
          val dispName = json.optString("display_name").ifBlank {
            gName.ifBlank { if (tierVal == 2) "Gia đình (QR)" else "Khách mời (QR)" }
          }
          selectedTier = tierVal
          authEmail = ""
          activeSpeakerName = dispName
          guestSessionExpiresAtEpochSec = expAt
          guestSessionDurationLabel = durLabel
          guestSessionName = gName
          if (returnedToken.isNotBlank()) {
            httpClient.activeSessionToken = returnedToken
            activeSessionToken = returnedToken
            persistSessionPrefs(returnedToken, tierVal, dispName, "", expAt, durLabel, gName)
          }
          authStepDone = 2
          authStatusColor = accentGreen
          val durSuffix = if (durLabel.isNotBlank()) " · Thời hạn $durLabel" else ""
          authStatusMessage = "Đã kích hoạt phiên truy cập bằng mã QR (Cấp $tierVal$durSuffix)."
          currentTab = 0
          accountSubScreen = "menu"
          showAutomationFeedback(authStatusMessage, isError = false)
          scope.launch { syncServerState() }
        } else {
          val errMsg = json.optString("error", json.optString("message", "Mã mời không hợp lệ hoặc đã hết hạn."))
          authStatusColor = accentRed
          authStatusMessage = errMsg
          showAutomationFeedback(errMsg, isError = true)
        }
      }
    }
  }

  suspend fun sendForgotPasswordOtpDetailed(email: String): OtpRequestResult {
    val cleanEmail = email.trim()
    val payload = JSONObject().apply {
      put("email", cleanEmail)
      put("send_gmail", !cleanEmail.endsWith("@example.com"))
      put("source", "Android_ForgotPassword")
    }.toString()
    val res = httpClient.request("/api/auth3/forgot_password_send_otp", "POST", payload, triggerUnauthorizedLogout = false)
      ?: return OtpRequestResult(false, "Không thể kết nối máy chủ để gửi mã OTP.", 0)
    val json = res.jsonOrNull() ?: JSONObject()
    val ok = json.optBoolean("ok", false)
    val msg = if (ok) {
      json.optString("message").ifBlank { "Đã gửi mã OTP 6 số về Gmail." }
    } else {
      json.optString("error").ifBlank { json.optString("message", "Không thể gửi mã OTP.") }
    }
    val retry = if (res.isRateLimited) maxOf(1, res.retryAfterSeconds) else if (ok) 60 else 0
    return OtpRequestResult(ok, msg, retry)
  }

  suspend fun verifyForgotPasswordOtp(email: String, otp: String): Pair<Boolean, String> {
    val payload = JSONObject().apply {
      put("email", email.trim())
      put("otp_code", otp.trim())
      put("otp", otp.trim())
      put("purpose", "forgot_password")
      put("source", "Android_ForgotPassword")
    }.toString()
    val res = httpClient.request("/api/auth3/layer2_verify_otp", "POST", payload, triggerUnauthorizedLogout = false)
      ?: return false to "Không thể kết nối máy chủ để xác thực mã OTP."
    val json = res.jsonOrNull() ?: JSONObject()
    val ok = json.optBoolean("ok", false)
    val msg = if (ok) {
      json.optString("message").ifBlank { "Xác thực mã OTP thành công." }
    } else {
      json.optString("error").ifBlank { json.optString("message", "Mã OTP không đúng hoặc đã hết hạn.") }
    }
    return ok to msg
  }

  suspend fun confirmForgotPasswordReset(
    email: String,
    otp: String,
    newPassword: String,
    confirmPassword: String,
  ): Pair<Boolean, String> {
    val payload = JSONObject().apply {
      put("email", email.trim())
      put("otp_code", otp.trim())
      put("new_password", newPassword)
      put("confirm_password", confirmPassword)
      put("source", "Android_ForgotPassword")
    }.toString()
    val res = httpClient.request("/api/auth3/forgot_password_reset", "POST", payload, triggerUnauthorizedLogout = false)
      ?: return false to "Không thể kết nối máy chủ để đặt lại mật khẩu."
    val json = res.jsonOrNull() ?: JSONObject()
    val ok = json.optBoolean("ok", false)
    val msg = if (ok) {
      json.optString("message").ifBlank { "Đặt lại mật khẩu thành công!" }
    } else {
      json.optString("error").ifBlank { json.optString("message", "Không thể đặt lại mật khẩu.") }
    }
    return ok to msg
  }

  fun createGuestInviteFromUi() {
    if (!isAuthenticated || selectedTier != 1) {
      guestInviteIsError = true
      guestInviteStatus = "Chỉ Chủ nhà Cấp 1 mới có quyền tạo lời mời khách."
      return
    }
    if (guestPinInput.length !in 4..6) {
      guestInviteIsError = true
      guestInviteStatus = "Vui lòng nhập mã PIN Chủ nhà (4-6 chữ số)."
      return
    }
    if (guestNeedsPinSetup && guestPinConfirmInput != guestPinInput) {
      guestInviteIsError = true
      guestInviteStatus = "Mã PIN xác nhận lần đầu không khớp."
      return
    }
    guestInviteIsError = false
    guestInviteStatus = "Đang tạo lời mời QR..."
    scope.launch(Dispatchers.IO) {
      val targetTier = if (guestInviteTier == 2) 2 else 3
      val payload = JSONObject().apply {
        put("tier", targetTier)
        put("duration_code", guestQrDuration)
        put("guest_name", newMemberName.trim().ifBlank { if (targetTier == 2) "Thành viên gia đình" else "Khách mời" })
        put("pin", guestPinInput)
        if (guestNeedsPinSetup && guestPinConfirmInput.isNotBlank()) {
          put("pin_confirm", guestPinConfirmInput)
        }
      }.toString()
      val res = httpClient.request("/api/auth3/guest_invites", "POST", payload)
      withContext(Dispatchers.Main) {
        if (res == null) {
          guestInviteIsError = true
          guestInviteStatus = "Không thể kết nối máy chủ để tạo lời mời."
          return@withContext
        }
        val json = res.jsonOrNull() ?: JSONObject()
        if (json.optBoolean("ok", false)) {
          val tok = json.optString("token", "")
          val url = json.optString("url", "")
          val expAt = if (json.has("expires_at") && !json.isNull("expires_at")) {
            json.optDouble("expires_at", 0.0).takeIf { it > 0.0 }
          } else null
          guestNeedsPinSetup = false
          ownerPinIsSet = true
          guestPinConfirmInput = ""
          guestInviteToken = tok
          guestInviteUrl = url
          guestInviteExpiresAtEpochSec = expAt
          guestInviteIsError = false
          guestInviteStatus = "Đã tạo mã mời Cấp $targetTier (${json.optString("duration_label", guestQrDuration)})."
          refreshGuestInvites()
        } else {
          if (json.optBoolean("needs_pin_setup", false)) {
            guestNeedsPinSetup = true
          } else if (res.statusCode == 409) {
            guestNeedsPinSetup = false
            ownerPinIsSet = true
            refreshOwnerPinStatus()
          }
          guestInviteIsError = true
          guestInviteStatus = json.optString("error", json.optString("message", "Không thể tạo lời mời khách."))
        }
      }
    }
  }

  fun submitAddFamilyEmail() {
    val cleanTarget = allowlistTargetEmail.trim()
    if (cleanTarget.isBlank()) return
    if (!isAuthenticated || selectedTier != 1) {
      allowlistStatusColor = accentRed
      allowlistStatusMessage = "Vui lòng đăng nhập tài khoản Chủ nhà trước."
      return
    }
    scope.launch(Dispatchers.IO) {
      val targetTier = if (allowlistTargetTier == 3) 3 else 2
      val payload = JSONObject().apply {
        put("target_email", cleanTarget)
        put("target_tier", targetTier)
        if (authEmail.isNotBlank()) put("actor_email", authEmail.trim())
      }.toString()
      val res = httpClient.request("/api/auth3/family_allowlist/add", "POST", payload)
      withContext(Dispatchers.Main) {
        val json = res?.jsonOrNull()
        if (res != null && json != null && json.optBoolean("ok")) {
          allowlistStatusColor = accentGreen
          allowlistStatusMessage = json.optString("message").ifBlank {
            "Đã cấp quyền Cấp $targetTier cho: $cleanTarget"
          }
          allowlistTargetEmail = ""
          refreshAuthOverview()
        } else {
          allowlistStatusColor = accentRed
          allowlistStatusMessage = json?.optString("error", json.optString("message", "Không thể cấp quyền email!"))
            ?: "Không thể kết nối máy chủ."
        }
      }
    }
  }

  fun revokeMemberPermission(targetIdentifier: String) {
    val cleanTarget = targetIdentifier.trim()
    if (cleanTarget.isBlank() || !isAuthenticated || selectedTier != 1) return
    scope.launch(Dispatchers.IO) {
      val payload = JSONObject().apply {
        put("target_name", cleanTarget)
        put("email", cleanTarget)
      }.toString()
      val res = httpClient.request("/api/users/revoke", "POST", payload)
      withContext(Dispatchers.Main) {
        val json = res?.jsonOrNull()
        if (res != null && res.isSuccess && (json?.optBoolean("ok", true) == true)) {
          allowlistStatusColor = accentGreen
          allowlistStatusMessage = json?.optString("message").orEmpty().ifBlank { "Đã thu hồi quyền của $cleanTarget." }
          refreshAuthOverview()
        } else {
          allowlistStatusColor = accentRed
          allowlistStatusMessage = json?.optString("error").orEmpty().ifBlank { "Không thể thu hồi quyền." }
        }
      }
    }
  }

  fun sendVoicePermissionCommand(commandText: String) {
    val cleanCmd = commandText.trim()
    if (cleanCmd.isBlank() || !isAuthenticated || selectedTier != 1) return
    scope.launch(Dispatchers.IO) {
      val payload = JSONObject().apply {
        put("spoken_text", cleanCmd)
        put("source_device", "Android App")
      }.toString()
      val res = httpClient.request("/api/auth3/voice_permission_command", "POST", payload)
      withContext(Dispatchers.Main) {
        val json = res?.jsonOrNull()
        if (res != null && json != null && json.optBoolean("ok")) {
          allowlistStatusColor = accentGreen
          allowlistStatusMessage = json.optString("message").ifBlank { "Đã thực thi khẩu lệnh phân quyền." }
          refreshAuthOverview()
        } else {
          allowlistStatusColor = accentRed
          allowlistStatusMessage = json?.optString("error", json.optString("message", "Không nhận diện được khẩu lệnh phân quyền."))
            ?: "Không thể kết nối máy chủ."
        }
      }
    }
  }

  fun isOfflineDoorOpenAttempt(cmdLower: String): Boolean {
    val mentionsDoor = cmdLower.contains("cửa") || cmdLower.contains("cua") || cmdLower.contains("main_door")
    if (!mentionsDoor) return false
    val wantsClose = cmdLower.contains("đóng") ||
      cmdLower.contains("dong") ||
      cmdLower.contains("khóa") ||
      cmdLower.contains("khoa") ||
      cmdLower.contains("tắt") ||
      cmdLower.contains("tat") ||
      cmdLower.contains("close")
    val wantsOpen = cmdLower.contains("mở") ||
      cmdLower.contains("mo ") ||
      cmdLower == "mo" ||
      cmdLower.contains("bật") ||
      cmdLower.contains("bat") ||
      cmdLower.contains("open")
    return wantsOpen && !wantsClose
  }

  fun sendDirectBoardOfflineCommand(cleanCmd: String) {
    val lower = cleanCmd.lowercase(Locale.getDefault())
    val doorOpenAttempt = isOfflineDoorOpenAttempt(lower)
    val doorRefusal = "Đang mất kết nối máy chủ, tuyệt đối không được phép mở cửa chính."
    val cleanHost = boardLanHost
      .trim()
      .removePrefix("http://")
      .removePrefix("https://")
      .trimEnd('/')
      .ifBlank { "smarthome-esp8266.local" }
    val lanUrls = buildList {
      add("http://$cleanHost/offline/cmd")
      if (cleanHost != "192.168.4.1") {
        add("http://192.168.4.1/offline/cmd")
      }
    }
    speakerReply = "Đang gửi lệnh ngoại tuyến tới mạch ($cleanHost)..."
    scope.launch(Dispatchers.IO) {
      val payload = JSONObject().apply { put("text", cleanCmd) }.toString()
      var responseBody: String? = null
      for (targetUrl in lanUrls) {
        var conn: HttpURLConnection? = null
        try {
          conn = (URL(targetUrl).openConnection() as HttpURLConnection).apply {
            requestMethod = "POST"
            connectTimeout = 2500
            readTimeout = 2500
            doOutput = true
            setRequestProperty("Accept", "application/json")
            setRequestProperty("Content-Type", "application/json; charset=utf-8")
          }
          OutputStreamWriter(conn.outputStream, Charsets.UTF_8).use {
            it.write(payload)
            it.flush()
          }
          val code = conn.responseCode
          val stream = if (code in 200..299) conn.inputStream else conn.errorStream
          if (stream != null) {
            responseBody = BufferedReader(InputStreamReader(stream, Charsets.UTF_8)).use { it.readText() }
          }
          if (code in 200..299 || code == 400 || code == 403) break
        } catch (_: Exception) {
        } finally {
          try { conn?.disconnect() } catch (_: Exception) {}
        }
      }
      withContext(Dispatchers.Main) {
        if (responseBody.isNullOrBlank()) {
          val errMsg = if (doorOpenAttempt) {
            deviceStates["main_door"] = false
            doorRefusal
          } else {
            "Không thể kết nối máy chủ hoặc mạch ESP8266 qua mạng LAN ($cleanHost)."
          }
          speakerReply = errMsg
          speakOutLoud(errMsg)
          showAutomationFeedback(errMsg, isError = true)
          return@withContext
        }
        try {
          val res = JSONObject(responseBody)
          val devicesObj = res.optJSONObject("devices")
          if (devicesObj != null) {
            val keys = devicesObj.keys()
            while (keys.hasNext()) {
              val devKey = keys.next()
              if (deviceStates.containsKey(devKey)) {
                val st = devicesObj.optString(devKey, "OFF").uppercase(Locale.ROOT)
                val isOnState = st == "ON" || st == "OPEN"
                deviceStates[devKey] = if (devKey == "main_door") false else isOnState
              }
            }
          }
          val ok = res.optBoolean("ok", false)
          val refused = res.optBoolean("refused", !ok)
          val replyVi = res.optString("reply_vi")
            .ifBlank { extractServerSpokenReply(res) }
            .ifBlank {
              if (doorOpenAttempt) doorRefusal
              else if (ok && !refused) "Đã thực hiện lệnh ở chế độ ngoại tuyến."
              else "Lệnh không được hỗ trợ ở chế độ ngoại tuyến."
            }
          speakerReply = replyVi
          voiceTelemetry = voiceTelemetry.copy(transport = "OFFLINE_LAN")
          speakOutLoud(replyVi)
          if (!ok || refused) showAutomationFeedback(replyVi, isError = true)
        } catch (_: Exception) {
          val fallbackErr = if (doorOpenAttempt) doorRefusal else "Phản hồi ngoại tuyến từ mạch không hợp lệ."
          speakerReply = fallbackErr
          speakOutLoud(fallbackErr)
          showAutomationFeedback(fallbackErr, isError = true)
        }
      }
    }
  }

  fun handleVoiceStreamPayload(
    cmdDisplay: String,
    reqBodyJson: String,
    isLiveMic: Boolean,
  ) {
    val startMs = System.currentTimeMillis()
    var metaAtMs: Long? = null
    var firstAudioAtMs: Long? = null
    var latestMeta: JSONObject? = null
    var streamedAnyAudio = false
    var lastAudioSrc = ""

    scope.launch(Dispatchers.IO) {
      val streamRes = httpClient.streamNdjsonPost("/api/voice_command_stream", reqBodyJson) { line ->
        val ev = try { JSONObject(line) } catch (_: Exception) { null } ?: return@streamNdjsonPost
        when (ev.optString("type")) {
          "meta" -> {
            metaAtMs = System.currentTimeMillis()
            latestMeta = ev
            if (ev.has("snapshot")) {
              applyServerSnapshotJson(ev.toString())
            }
            val heard = ev.optString("recognized_text").trim().ifBlank { cmdDisplay }
            val reply = extractServerSpokenReply(ev)
              .ifBlank { ev.optString("prompt_question") }
              .ifBlank { ev.optString("error") }
              .ifBlank { if (ev.optBoolean("ok", true)) "Đã thực hiện." else "Không thể thực hiện lệnh." }
            val needsConfirm = ev.optBoolean("requires_confirmation", false)
            val pId = ev.optString("pending_id").ifBlank { ev.optString("confirm_token") }
            withContext(Dispatchers.Main) {
              lastSpokenText = heard
              hasVoiceCommandResult = true
              speakerReply = reply
              voiceConversation.add(0, heard to reply)
              if (voiceConversation.size > 12) voiceConversation.removeAt(voiceConversation.lastIndex)
              if (needsConfirm && pId.isNotBlank()) {
                pendingConfirmation = PendingAutomationConfirmation(
                  pendingId = pId,
                  summary = ev.optString("summary").ifBlank { reply },
                  promptQuestion = reply,
                  actionKind = ev.optString("action_kind", ""),
                  expiresAtMs = System.currentTimeMillis() + 20000L,
                )
              }
              voiceTelemetry = voiceTelemetry.copy(
                transport = "STREAM_HTTP",
                sttOrTurnMs = metaAtMs?.minus(startMs),
              )
            }
          }
          "audio_chunk" -> {
            val b64 = ev.optString("pcm24k_b64", "")
            val av = ev.optString("audio_voice", ev.optString("voice_name", "Aoede"))
            if (ttsEnabled && b64.isNotBlank() && (av.isBlank() || av.equals("Aoede", ignoreCase = true))) {
              if (firstAudioAtMs == null) firstAudioAtMs = System.currentTimeMillis()
              streamedAnyAudio = true
              lastAudioSrc = ev.optString("audio_source", "aoede_stream")
              voiceAudioEngine.writeStreamPcm24kBase64(b64, lastAudioSrc)
            }
          }
          "done" -> {
            val src = ev.optString("audio_source", lastAudioSrc)
            withContext(Dispatchers.Main) {
              voiceTelemetry = voiceTelemetry.copy(
                transport = "STREAM_HTTP",
                sttOrTurnMs = metaAtMs?.minus(startMs),
                ttfaMs = firstAudioAtMs?.minus(startMs),
                audioSource = src,
              )
            }
          }
        }
      }

      withContext(Dispatchers.Main) {
        if (streamRes == null) {
          if (!isLiveMic && cmdDisplay.isNotBlank()) {
            serverSynced = false
            sendDirectBoardOfflineCommand(cmdDisplay)
          } else {
            micErrorState = true
            speakerReply = "Không thể kết nối máy chủ giọng nói."
          }
          return@withContext
        }
        val parsed = latestMeta ?: streamRes.jsonOrNull()
        if (parsed != null) {
          if (parsed.optBoolean("board_offline", false)) {
            boardHealth = boardHealth.copy(
              online = false,
              lastSeenVi = parsed.optString("last_seen_vi", boardHealth.lastSeenVi),
            )
          }
          val speech = extractServerSpokenReply(parsed)
          val failed = !parsed.optBoolean("ok", true) || parsed.optBoolean("rbac_blocked", false) || parsed.optBoolean("board_offline", false)
          if (failed && speech.isNotBlank()) {
            showAutomationFeedback(speech, isError = true)
          }
          if (!streamedAnyAudio && ttsEnabled && !parsed.optBoolean("silent", false) && parsed.optBoolean("should_reply", true)) {
            val fallbackB64 = parsed.optString("pcm24k_b64", "")
            val av = parsed.optString("audio_voice", "Aoede")
            if (speech.isNotBlank() || fallbackB64.isNotBlank()) {
              speakOutLoud(speech, fallbackB64, av)
            }
          }
        }
      }
    }
  }

  fun executeVoiceCommand(rawText: String, fromLiveMic: Boolean = false) {
    val cleanCmd = rawText.trim()
    if (cleanCmd.isEmpty()) return

    val useDirectLanOffline = !isOnlineMode || !boardHealth.online || (isAuthenticated && !serverSynced)
    if (useDirectLanOffline) {
      lastSpokenText = cleanCmd
      hasVoiceCommandResult = true
      sendDirectBoardOfflineCommand(cleanCmd)
      return
    }

    if (!isAuthenticated || selectedTier <= 0 || selectedTier >= 99) {
      val rejReply = "Vui lòng đăng nhập trước khi điều khiển thiết bị."
      lastSpokenText = cleanCmd
      hasVoiceCommandResult = true
      speakerReply = rejReply
      speakOutLoud(rejReply)
      return
    }

    if (!fromLiveMic) {
      lastSpokenText = cleanCmd
      hasVoiceCommandResult = true
      speakerReply = "Đang xử lý..."
    }

    val payload = JSONObject().apply {
      put("text", cleanCmd)
      put("transcript", cleanCmd)
      put("from_voice", fromLiveMic)
      put("play_audio", ttsEnabled)
      put("defer_tts", ttsEnabled)
      put("source", "android_voice_text")
    }.toString()
    handleVoiceStreamPayload(cleanCmd, payload, isLiveMic = fromLiveMic)
  }

  fun stopLiveMicRecognition() {
    if (!isListeningMic && !voiceAudioEngine.isRecording()) return
    isListeningMic = false
    echoGuardActive = false
    micRmsLevel = 0f
    voiceAudioEngine.stopMicCapture()
    if (wsConnected && wsGeminiConnected && sentAnyWsMicChunk && wsEndSentForTurn.compareAndSet(false, true)) {
      activeVoiceTurnStartMs = System.currentTimeMillis()
      activeVoiceFirstAudioRecorded = false
      activeWebSocket?.send(JSONObject().apply {
        put("type", "mic_speech_ended")
        put("stream_end", true)
      }.toString())
    }
  }

  fun startLiveMicRecognition() {
    val hasPerm = ContextCompat.checkSelfPermission(
      context,
      Manifest.permission.RECORD_AUDIO,
    ) == PackageManager.PERMISSION_GRANTED
    micPermissionGranted = hasPerm
    if (!hasPerm) {
      micPermissionLauncher.launch(Manifest.permission.RECORD_AUDIO)
      return
    }
    if (!isAuthenticated) {
      val msg = "Vui lòng đăng nhập trước khi dùng giọng nói."
      speakerReply = msg
      speakOutLoud(msg)
      return
    }

    micErrorState = false
    isListeningMic = true
    sentAnyWsMicChunk = false
    wsEndSentForTurn.set(false)
    activeVoiceFirstAudioRecorded = false

    voiceAudioEngine.startMicCapture(
      scope = scope,
      onRmsLevel = { rms, echoSuppressed ->
        scope.launch(Dispatchers.Main) {
          micRmsLevel = rms
          echoGuardActive = echoSuppressed
        }
      },
      onMicChunk = { pcmBytes, isSpeech, bargeIn ->
        if (bargeIn) {
          scope.launch(Dispatchers.Main) {
            voiceTelemetry = voiceTelemetry.copy(bargeInCount = voiceTelemetry.bargeInCount + 1)
          }
        }
        val ws = activeWebSocket
        if (ws != null && wsConnected && wsGeminiConnected) {
          val b64 = Base64.encodeToString(pcmBytes, Base64.NO_WRAP)
          ws.send(JSONObject().apply {
            put("type", "mic_chunk")
            put("pcm16k_b64", b64)
            put("is_speech", isSpeech)
            put("barge_in", bargeIn)
          }.toString())
          sentAnyWsMicChunk = true
          wsEndSentForTurn.set(false)
        }
      },
      onUtteranceEnded = { capturedPcm ->
        scope.launch(Dispatchers.Main) {
          echoGuardActive = false
          micRmsLevel = 0f
          micErrorState = false
          hasVoiceCommandResult = true
          lastSpokenText = "Đang nhận dạng giọng nói..."
          speakerReply = "Đang xử lý..."
        }
        val ws = activeWebSocket
        if (ws != null && wsConnected && wsGeminiConnected && sentAnyWsMicChunk) {
          if (wsEndSentForTurn.compareAndSet(false, true)) {
            activeVoiceTurnStartMs = System.currentTimeMillis()
            activeVoiceFirstAudioRecorded = false
            ws.send(JSONObject().apply {
              put("type", "mic_speech_ended")
            }.toString())
          }
        } else if (!wsEndSentForTurn.get() && capturedPcm.isNotEmpty()) {
          val b64 = Base64.encodeToString(capturedPcm, Base64.NO_WRAP)
          val payload = JSONObject().apply {
            put("pcm16k_b64", b64)
            put("is_live_mic", true)
            put("from_voice", true)
            put("play_audio", ttsEnabled)
            put("source", "android_mic_stream")
          }.toString()
          handleVoiceStreamPayload("Khẩu lệnh giọng nói", payload, isLiveMic = true)
        } else if (!wsEndSentForTurn.get()) {
          scope.launch(Dispatchers.Main) {
            speakerReply = "Chưa nghe rõ lệnh, hãy nói lại gần micro."
          }
        }
      },
      onError = { errMsg ->
        scope.launch(Dispatchers.Main) {
          isListeningMic = false
          echoGuardActive = false
          micRmsLevel = 0f
          hasVoiceCommandResult = true
          micErrorState = true
          speakerReply = errMsg
          showAutomationFeedback(errMsg, isError = true)
        }
      },
    )
  }

  fun handleDeviceOfflineTap(dev: HardwareDevice) {
    val isGuestLockedByAway = selectedTier == 3 && houseMode.equals("AWAY", true) && awayPolicy.lockGuestTier3
    val devOnlineNow = boardHealth.online && (deviceBoardOnline[dev.serverId] != false)
    if (isGuestLockedByAway && devOnlineNow) {
      showAutomationFeedback("Nhà đang ở chế độ Vắng nhà, quyền Khách (Cấp 3) tạm khóa.", isError = true)
      return
    }
    val ls = deviceLastSeenVi[dev.serverId].orEmpty().ifBlank { boardHealth.lastSeenVi }
    val msg = if (ls.isNotBlank()) {
      "${dev.name} hiện đang mất kết nối (lần cuối: $ls), chưa thể điều khiển qua máy chủ."
    } else {
      "${dev.name} hiện đang mất kết nối, chưa thể điều khiển qua máy chủ."
    }
    showAutomationFeedback(msg, isError = true)
  }

  fun handleToggleDevice(dev: HardwareDevice, newValue: Boolean) {
    val isLockedOffline = !boardHealth.online && (dev.serverId in offlineLockedDevices)
    val devOnlineNow = boardHealth.online && (deviceBoardOnline[dev.serverId] != false) && serverSynced && isOnlineMode
    val isGuestLockedByAway = selectedTier == 3 && houseMode.equals("AWAY", true) && awayPolicy.lockGuestTier3
    if (!isAuthenticated) {
      showAutomationFeedback("Vui lòng đăng nhập để điều khiển thiết bị.", isError = true)
    } else if (isGuestLockedByAway) {
      showAutomationFeedback("Nhà đang ở chế độ Vắng nhà, quyền Khách (Cấp 3) tạm khóa.", isError = true)
    } else if (!devOnlineNow || isLockedOffline) {
      handleDeviceOfflineTap(dev)
    } else if (dev.tier1Only && selectedTier != 1) {
      val denyMsg = "Chỉ chủ nhà mới được điều khiển ${dev.name}."
      speakerReply = denyMsg
      speakOutLoud(denyMsg)
      showAutomationFeedback(denyMsg, isError = true)
    } else {
      val intent = reconciler.beginToggleIntent(dev.serverId, newValue)
      deviceStates[dev.serverId] = newValue
      scope.launch(Dispatchers.IO) {
        val payload = JSONObject().apply {
          put("device_id", dev.serverId)
          put("action", intent.action)
          put("target_state", intent.targetState)
          put("client_id", intent.clientId)
          put("client_seq", intent.clientSeq)
          put("request_id", intent.requestId)
          put("client_ts_ms", intent.clientTsMs)
          put("source", "android_app")
        }.toString()
        val res = httpClient.request("/api/device", "POST", payload)
        withContext(Dispatchers.Main) {
          if (res == null) {
            val rollback = reconciler.onRestToggleResult(dev.serverId, intent.clientSeq, ok = false)
            if (rollback != null) deviceStates[dev.serverId] = rollback
            serverSynced = false
            showAutomationFeedback("Không thể kết nối máy chủ.", isError = true)
            return@withContext
          }
          val json = res.jsonOrNull()
          if (json == null) {
            val rollback = reconciler.onRestToggleResult(dev.serverId, intent.clientSeq, ok = false)
            if (rollback != null) deviceStates[dev.serverId] = rollback
            showAutomationFeedback("Phản hồi máy chủ không hợp lệ.", isError = true)
            return@withContext
          }
          val serverSpeech = extractServerSpokenReply(json)
          val serverPcmB64 = json.optString("pcm24k_b64", "")
          val serverAudioVoice = json.optString("audio_voice", json.optString("voice_name", "Aoede"))
          val isBoardOfflineResp = json.optBoolean("board_offline", false)
          if (isBoardOfflineResp) {
            boardHealth = boardHealth.copy(
              online = false,
              lastSeenVi = json.optString("last_seen_vi", boardHealth.lastSeenVi),
            )
          }
          val ok = res.isSuccess && json.optBoolean("ok", true) && !json.optBoolean("rbac_blocked", false) && !isBoardOfflineResp
          val revTsNs = json.optLong("revision_ts_ns", 0L)
          val rollback = reconciler.onRestToggleResult(
            deviceId = dev.serverId,
            sentSeq = intent.clientSeq,
            ok = ok,
            serverState = json.optString("state", "").ifBlank { null },
            deviceVersion = json.optLong("device_version", 0L),
            revisionSeq = json.optLong("revision_seq", 0L),
            serverTimestampMs = if (revTsNs > 0L) revTsNs / 1_000_000L else 0L,
          )
          if (!ok) {
            if (rollback != null) deviceStates[dev.serverId] = rollback
            val rejSpeech = serverSpeech.ifBlank {
              json.optString("error", "Không thể điều khiển thiết bị lúc này.")
            }
            speakerReply = rejSpeech
            speakOutLoud(rejSpeech, serverPcmB64, serverAudioVoice)
            showAutomationFeedback(rejSpeech, isError = true)
          } else {
            if (serverSpeech.isNotBlank()) speakerReply = serverSpeech
            if (json.has("snapshot")) {
              scope.launch { applyServerSnapshotJson(res.body) }
            }
          }
        }
      }
    }
  }

  val visibleDevices = remember(isAuthenticated, selectedTier, allowedDeviceIds.toList()) {
    if (!isAuthenticated) {
      emptyList()
    } else {
      val tierAllowed = when (selectedTier) {
        1 -> setOf("living_room_light", "bedroom_light", "speaker_amp", "main_door", "alarm_siren", "garden_pump")
        2 -> setOf("living_room_light", "bedroom_light", "garden_pump", "speaker_amp")
        3 -> setOf("living_room_light", "bedroom_light")
        else -> emptySet()
      }
      if (allowedDeviceIds.isNotEmpty()) {
        devices.filter { it.serverId in allowedDeviceIds && it.serverId in tierAllowed }
      } else {
        devices.filter { it.serverId in tierAllowed }
      }
    }
  }

  val topBarTitle = when {
    !isAuthenticated && accountSubScreen == "qr_scanner" -> "Quét mã QR"
    !isAuthenticated && accountSubScreen == "forgot_otp" -> "Quên mật khẩu"
    !isAuthenticated && accountSubScreen == "settings" -> "Cài đặt máy chủ"
    !isAuthenticated -> "Đăng nhập"
    currentTab == 0 -> "Nhà của tôi"
    currentTab == 1 -> "Tự động hóa"
    else -> when (accountSubScreen) {
      "auth" -> "Đăng nhập"
      "guest" -> "Mời khách"
      "qr_scanner" -> "Quét mã QR"
      "forgot_otp" -> "Quên mật khẩu"
      "logs" -> "Nhật ký"
      "settings" -> "Cài đặt"
      else -> "Tài khoản"
    }
  }

  val topBarSubtitle = when {
    !isAuthenticated -> when (accountSubScreen) {
      "qr_scanner" -> "Quét lời mời từ Chủ nhà"
      "forgot_otp" -> "Đặt lại mật khẩu qua OTP Gmail"
      "settings" -> "Cấu hình URL máy chủ"
      else -> "Email, mật khẩu, OTP hoặc quét mã QR"
    }
    currentTab == 0 -> "Điều khiển nhanh thiết bị và giọng nói"
    currentTab == 1 -> "Hẹn giờ, liên kết, ngữ cảnh và khôi phục"
    else -> when (accountSubScreen) {
      "auth" -> "Email, mật khẩu và OTP bảo mật"
      "guest" -> "Chọn thời hạn và quyền truy cập"
      "qr_scanner" -> "Quét lời mời từ Chủ nhà"
      "forgot_otp" -> "Đặt lại mật khẩu qua OTP Gmail"
      "logs" -> "Nhật ký hoạt động & Tri thức trợ lý"
      "settings" -> "Cấu hình máy chủ và hệ thống"
      else -> "Hồ sơ và quyền truy cập"
    }
  }

  val showBackInTopBar = (!isAuthenticated && accountSubScreen != "auth") ||
    (isAuthenticated && currentTab == 2 && accountSubScreen != "menu")

  Box(modifier = modifier.fillMaxSize()) {
    Column(
      modifier = Modifier
        .fillMaxSize()
        .background(bgDark),
    ) {
      // TOP APP BAR
      Column(
        modifier = Modifier
          .fillMaxWidth()
          .background(cardBg)
          .padding(horizontal = 16.dp, vertical = 14.dp),
      ) {
        Row(
          modifier = Modifier.fillMaxWidth(),
          horizontalArrangement = Arrangement.SpaceBetween,
          verticalAlignment = Alignment.CenterVertically,
        ) {
          Row(
            modifier = Modifier.weight(1f),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(8.dp),
          ) {
            if (showBackInTopBar) {
              Box(
                modifier = Modifier
                  .size(44.dp)
                  .clip(RoundedCornerShape(10.dp))
                  .clickable {
                    accountSubScreen = if (isAuthenticated) "menu" else "auth"
                  },
                contentAlignment = Alignment.Center,
              ) {
                LineIcon("chevron_left", textPrimary, 20)
              }
            }
            Text(
              text = topBarTitle,
              color = textPrimary,
              fontSize = if (showBackInTopBar) 18.sp else 21.sp,
              fontWeight = FontWeight.SemiBold,
              maxLines = 1,
              overflow = TextOverflow.Ellipsis,
              modifier = Modifier.weight(1f, fill = false),
            )
          }

          if (!isAuthenticated) {
            Row(
              modifier = Modifier
                .clip(RoundedCornerShape(999.dp))
                .background(cardBg)
                .border(1.dp, cardBorder, RoundedCornerShape(999.dp))
                .clickable {
                  accountSubScreen = if (accountSubScreen == "settings") "auth" else "settings"
                }
                .padding(horizontal = 10.dp, vertical = 6.dp),
              verticalAlignment = Alignment.CenterVertically,
              horizontalArrangement = Arrangement.spacedBy(6.dp),
            ) {
              Box(
                modifier = Modifier
                  .size(7.dp)
                  .clip(CircleShape)
                  .background(accentAmber),
              )
              Text(
                text = if (accountSubScreen == "settings") "Đăng nhập" else "Máy chủ",
                color = textPrimary,
                fontSize = 12.sp,
                fontWeight = FontWeight.Medium,
                maxLines = 1,
              )
            }
          } else {
            Row(
              modifier = Modifier
                .clip(RoundedCornerShape(999.dp))
                .background(cardBg)
                .border(1.dp, cardBorder, RoundedCornerShape(999.dp))
                .clickable {
                  scope.launch { syncServerState() }
                }
                .padding(horizontal = 10.dp, vertical = 6.dp),
              verticalAlignment = Alignment.CenterVertically,
              horizontalArrangement = Arrangement.spacedBy(6.dp),
            ) {
              val isOnlineNow = serverSynced && isOnlineMode && boardHealth.online
              Box(
                modifier = Modifier
                  .size(7.dp)
                  .clip(CircleShape)
                  .background(if (isOnlineNow) Color(0xFF15803D) else accentRed),
              )
              Text(
                text = if (isOnlineNow) "Trực tuyến" else "Mất kết nối",
                color = textPrimary,
                fontSize = 12.sp,
                fontWeight = FontWeight.Medium,
                maxLines = 1,
              )
            }
          }
        }

        Text(
          text = topBarSubtitle,
          color = textSecondary,
          fontSize = 12.sp,
          modifier = Modifier.padding(top = 2.dp),
        )
      }

      Box(modifier = Modifier.fillMaxWidth().height(1.dp).background(cardBorder))

      // NỘI DUNG CHÍNH THEO TAB
      Column(
        modifier = Modifier
          .weight(1f)
          .fillMaxWidth()
          .verticalScroll(rememberScrollState())
          .padding(horizontal = 16.dp, vertical = 12.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp),
      ) {
        val effectiveTab = if (!isAuthenticated) 2 else currentTab
        when (effectiveTab) {
          0 -> HomeScreenTab(
            temperature = temperature,
            humidity = humidity,
            soilMoisture = soilMoisture,
            soundDetected = soundDetected,
            soundEventCount = soundEventCount,
            isAuthenticated = isAuthenticated,
            selectedTier = selectedTier,
            devices = visibleDevices,
            deviceStates = deviceStates,
            selectedRoomFilter = selectedRoomFilter,
            onSelectRoomFilter = { selectedRoomFilter = it },
            onToggleDevice = { dev, v -> handleToggleDevice(dev, v) },
            accentCyan = accentCyan,
            cardBg = cardBg,
            cardBorder = cardBorder,
            bgDark = bgDark,
            textPrimary = textPrimary,
            textSecondary = textSecondary,
            onOpenVoiceSheet = { showVoiceSheet = true },
            onNavigateToAuth = { currentTab = 2; accountSubScreen = "auth" },
            onNavigateToQr = { currentTab = 2; accountSubScreen = "qr_scanner" },
            boardOnline = boardHealth.online && serverSynced && isOnlineMode,
            boardLastSeenVi = boardHealth.lastSeenVi,
            deviceBoardOnline = deviceBoardOnline,
            deviceLastSeenVi = deviceLastSeenVi,
            offlineLockedDevices = offlineLockedDevices.toList(),
            onDeviceOfflineTap = { handleDeviceOfflineTap(it) },
            accentRed = accentRed,
            houseMode = houseMode,
            onSetHouseMode = { setHouseMode(it) },
            isListeningMic = isListeningMic,
            micRmsLevel = micRmsLevel,
            micErrorState = micErrorState,
            echoGuardActive = echoGuardActive,
            hasVoiceCommandResult = hasVoiceCommandResult,
            lastSpokenText = lastSpokenText,
            speakerReply = speakerReply,
            ttsEnabled = ttsEnabled,
            onTtsToggle = {
              ttsEnabled = it
              if (!it) voiceAudioEngine.stopPlaybackImmediately()
            },
            onMicButtonClick = {
              if (isListeningMic) {
                stopLiveMicRecognition()
              } else {
                startLiveMicRecognition()
              }
            },
            onSendVoiceCommand = { executeVoiceCommand(it, fromLiveMic = false) },
            pendingConfirmation = pendingConfirmation,
            onConfirmPendingAutomation = { pId, conf -> confirmPendingAutomation(pId, conf) },
            guestExpiresAtEpochSec = guestSessionExpiresAtEpochSec,
            guestDurationLabel = guestSessionDurationLabel,
            guestName = guestSessionName,
            awayPolicy = awayPolicy,
            onSaveAwayPolicy = { saveAwayPolicy(it) },
            onOpen3dViewer = { show3dViewer = true },
          )
          1 -> DevicesScreenTab(
            devices = visibleDevices,
            deviceStates = deviceStates,
            selectedRoomFilter = selectedRoomFilter,
            onSelectRoomFilter = { selectedRoomFilter = it },
            onToggleDevice = { dev, newValue -> handleToggleDevice(dev, newValue) },
            activeTimers = activeTimers,
            onCreateTimerShortcut = { createMobileScheduleTimer("living_room_light", "turn_on", 10) },
            accentCyan = accentCyan,
            cardBg = cardBg,
            cardBorder = cardBorder,
            bgDark = bgDark,
            textPrimary = textPrimary,
            textSecondary = textSecondary,
            clockSchedules = clockSchedules,
            automationRules = automationRules,
            customScenes = customScenes,
            automationStatusMessage = automationStatusMessage,
            automationStatusIsError = automationStatusIsError,
            onClearAutomationStatus = { automationStatusMessage = "" },
            onCreateTimer = { d, a, s, r -> createCountdownTimer(d, a, s, r) },
            onUpdateTimer = { id, d, a, s, r -> updateCountdownTimer(id, d, a, s, r) },
            onDeleteTimer = { deleteCountdownTimer(it) },
            onCreateSchedule = { d, a, t, ty, wd, l -> createClockSchedule(d, a, t, ty, wd, l) },
            onUpdateSchedule = { id, d, a, t, ty, wd, en, l -> updateClockSchedule(id, d, a, t, ty, wd, en, l) },
            onToggleScheduleEnabled = { id, en -> updateClockSchedule(id, enabled = en) },
            onDeleteSchedule = { deleteClockSchedule(it) },
            onCreateRule = { wd, ws, td, ta, l -> createAutomationRule(wd, ws, td, ta, l) },
            onToggleRuleEnabled = { id, en -> toggleAutomationRuleEnabled(id, en) },
            onDeleteRule = { deleteAutomationRule(it) },
            compoundRules = compoundRules,
            onCreateCompoundRule = { nm, lg, conds, acts, elseActs, cd, lbl ->
              createCompoundRule(nm, lg, conds, acts, elseActs, cd, lbl)
            },
            onUpdateCompoundRule = { id, nm, lg, conds, acts, elseActs, cd, en, lbl ->
              updateCompoundRule(id, nm, lg, conds, acts, elseActs, cd, en, lbl)
            },
            onToggleCompoundRuleEnabled = { id, en -> toggleCompoundRuleEnabled(id, en) },
            onDeleteCompoundRule = { deleteCompoundRule(it) },
            onCreateScene = { p, st, steps -> createCustomScene(p, st, steps) },
            onUpdateScene = { id, p, st, steps, en -> updateCustomScene(id, p, st, steps, en) },
            onToggleSceneEnabled = { id, en -> toggleCustomSceneEnabled(id, en) },
            onDeleteScene = { deleteCustomScene(it) },
            onRunScene = { runCustomScene(it) },
            houseMode = houseMode,
            onSetHouseMode = { setHouseMode(it) },
            onResetAutomation = { resetAutomation(it) },
            pendingConfirmation = pendingConfirmation,
            onConfirmPendingAutomation = { pId, conf -> confirmPendingAutomation(pId, conf) },
            offlineLockedDevices = offlineLockedDevices.toList(),
            accentRed = accentRed,
            isAuthenticated = isAuthenticated,
            selectedTier = selectedTier,
            onNavigateToAuth = { currentTab = 2; accountSubScreen = "auth" },
            onNavigateToQr = { currentTab = 2; accountSubScreen = "qr_scanner" },
            boardOnline = boardHealth.online && serverSynced && isOnlineMode,
            boardLastSeenVi = boardHealth.lastSeenVi,
            deviceBoardOnline = deviceBoardOnline,
            deviceLastSeenVi = deviceLastSeenVi,
            onDeviceOfflineTap = { handleDeviceOfflineTap(it) },
          )
          else -> AccountScreenTab(
            accountSubScreen = accountSubScreen,
            onNavigateSubScreen = { target ->
              accountSubScreen = target
              if (target == "logs") refreshLogsDashboard()
              if (target == "guest") {
                refreshOwnerPinStatus()
                refreshGuestInvites()
              }
              if (target == "auth") {
                refreshAuthOverview()
              }
            },
            isAuthenticated = isAuthenticated,
            selectedTier = selectedTier,
            authEmail = authEmail,
            onAuthEmailChange = { authEmail = it },
            authPassword = authPassword,
            onAuthPasswordChange = { authPassword = it },
            authConfirmPassword = authConfirmPassword,
            onAuthConfirmPasswordChange = { authConfirmPassword = it },
            authOtpInput = authOtpInput,
            onAuthOtpInputChange = { authOtpInput = it },
            authOtpRequired = authOtpRequired,
            authOtpResendCountdownSec = authOtpResendCountdownSec,
            onResendLayer2Otp = { resendLayer2Otp() },
            onCancelLayer2Otp = {
              authOtpRequired = false
              authOtpInput = ""
              authOtpResendCountdownSec = 0
            },
            authStepDone = authStepDone,
            authStatusMessage = authStatusMessage,
            authStatusColor = authStatusColor,
            allowlistTargetEmail = allowlistTargetEmail,
            onAllowlistTargetEmailChange = { allowlistTargetEmail = it },
            allowlistTargetTier = allowlistTargetTier,
            onAllowlistTargetTierChange = { allowlistTargetTier = it },
            allowlistStatusMessage = allowlistStatusMessage,
            allowlistStatusColor = allowlistStatusColor,
            familyMembers = familyMembers,
            onRefreshAuthOverview = { refreshAuthOverview() },
            onRevokeMemberPermission = { revokeMemberPermission(it) },
            onSendVoicePermissionCommand = { sendVoicePermissionCommand(it) },
            newMemberName = newMemberName,
            onNewMemberNameChange = { newMemberName = it },
            guestQrDuration = guestQrDuration,
            onGuestQrDurationChange = { guestQrDuration = it },
            guestInviteTier = guestInviteTier,
            onGuestInviteTierChange = { guestInviteTier = it },
            guestPinInput = guestPinInput,
            onGuestPinInputChange = { guestPinInput = it },
            guestPinConfirmInput = guestPinConfirmInput,
            onGuestPinConfirmInputChange = { guestPinConfirmInput = it },
            guestNeedsPinSetup = guestNeedsPinSetup,
            guestInviteToken = guestInviteToken,
            guestInviteUrl = guestInviteUrl,
            guestInviteExpiresAtEpochSec = guestInviteExpiresAtEpochSec,
            guestInviteStatus = guestInviteStatus,
            guestInviteIsError = guestInviteIsError,
            guestInvitesList = guestInvitesList,
            onRefreshGuestInvites = { refreshGuestInvites() },
            onRevokeGuestInvite = { revokeGuestInvite(it) },
            guestSessionExpiresAtEpochSec = guestSessionExpiresAtEpochSec,
            guestSessionDurationLabel = guestSessionDurationLabel,
            guestSessionName = guestSessionName,
            onCreateGuestInvite = { createGuestInviteFromUi() },
            ownerPinIsSet = ownerPinIsSet,
            ownerPinStatusMessage = ownerPinStatusMessage,
            ownerPinIsError = ownerPinIsError,
            onRefreshOwnerPinStatus = { refreshOwnerPinStatus() },
            onSendOwnerPinResetOtp = { sendOwnerPinResetOtp() },
            onConfirmOwnerPinReset = { otp, np, cp -> confirmOwnerPinReset(otp, np, cp) },
            onSendResetOtp = { email ->
              val r = sendForgotPasswordOtpDetailed(email)
              r.ok to r.message
            },
            onSendResetOtpDetailed = { email -> sendForgotPasswordOtpDetailed(email) },
            onVerifyResetOtp = { email, otp -> verifyForgotPasswordOtp(email, otp) },
            onConfirmResetPassword = { email, otp, newPwd, confPwd ->
              confirmForgotPasswordReset(email, otp, newPwd, confPwd)
            },
            auditLogs = auditLogs,
            knowledgeBaseItems = knowledgeBaseItems,
            logsLoading = logsLoading,
            logsErrorMessage = logsErrorMessage,
            logsCategoryFilter = logsCategoryFilter,
            onLogsCategoryFilterChange = {
              logsCategoryFilter = it
              refreshLogsDashboard()
            },
            logsSearchQuery = logsSearchQuery,
            onLogsSearchQueryChange = { logsSearchQuery = it },
            onRefreshLogsDashboard = { refreshLogsDashboard() },
            onAddKnowledgeEntry = { topic, kw, content, tier ->
              addKnowledgeEntry(topic, kw, content, tier)
            },
            showTechLogs = showTechLogs,
            onToggleTechLogs = { showTechLogs = !showTechLogs },
            lastSyncTime = lastSyncTime,
            voiceTelemetry = voiceTelemetry,
            serverBaseUrl = serverBaseUrl,
            activeWorkingBase = activeWorkingBaseState,
            serverUrlInput = serverUrlInput,
            onServerUrlInputChange = { serverUrlInput = it },
            onSaveServerUrl = { raw ->
              val normalized = ServerHttpClient.normalizeServerBaseUrl(raw)
                .ifBlank { ServerHttpClient.DEFAULT_PRIMARY_BASE }
              serverBaseUrl = normalized
              serverUrlInput = normalized
              offlinePrefs.edit().putString("server_base_url", normalized).apply()
              httpClient.updateCustomServerBase(normalized)
              activeWorkingBaseState = ""
              showAutomationFeedback("Đã lưu địa chỉ máy chủ: $normalized", isError = false)
              scope.launch { syncServerState() }
            },
            onResetServerUrl = {
              val def = ServerHttpClient.DEFAULT_PRIMARY_BASE
              serverBaseUrl = def
              serverUrlInput = def
              offlinePrefs.edit().putString("server_base_url", def).apply()
              httpClient.updateCustomServerBase(def)
              activeWorkingBaseState = ""
              showAutomationFeedback("Đã khôi phục máy chủ mặc định.", isError = false)
              scope.launch { syncServerState() }
            },
            onPerformRegister = { performRegisterAccount() },
            onPerformLayer1Login = { performLayer1Login(it) },
            onPerformLayer2OtpVerify = { performLayer2OtpVerify() },
            onSubmitAddFamilyEmail = { submitAddFamilyEmail() },
            onLogout = {
              scope.launch(Dispatchers.IO) {
                if (activeSessionToken.isNotBlank()) {
                  httpClient.request("/api/auth/logout", "POST", "{}", triggerUnauthorizedLogout = false)
                }
                withContext(Dispatchers.Main) {
                  performCleanLogout("Đã đăng xuất tài khoản.")
                }
              }
            },
            onQrCodeScanned = { code -> redeemGuestQrCode(code) },
            appVersionLabel = "v${installedVersion.versionName}",
            onCheckAppUpdate = { manualUpdateCheckTick += 1 },
            accentCyan = accentCyan,
            accentRed = accentRed,
            cardBg = cardBg,
            cardBorder = cardBorder,
            bgDark = bgDark,
            textPrimary = textPrimary,
            textSecondary = textSecondary,
          )
        }
      }

      if (isAuthenticated) {
        Box(modifier = Modifier.fillMaxWidth().height(1.dp).background(cardBorder))
        Row(
          modifier = Modifier
            .fillMaxWidth()
            .background(cardBg)
            .navigationBarsPadding()
            .padding(horizontal = 8.dp, vertical = 6.dp),
          horizontalArrangement = Arrangement.spacedBy(4.dp),
        ) {
          BottomTabItem("Nhà", "home", currentTab == 0, accentCyan, { currentTab = 0 }, Modifier.weight(1f))
          BottomTabItem("Tự động", "grid", currentTab == 1, accentCyan, { currentTab = 1 }, Modifier.weight(1f))
          BottomTabItem("Tài khoản", "user", currentTab == 2, accentCyan, { currentTab = 2; accountSubScreen = "menu" }, Modifier.weight(1f))
        }
      }
    }

    SnackbarHost(
      hostState = snackbarHostState,
      modifier = Modifier
        .align(Alignment.BottomCenter)
        .padding(horizontal = 16.dp, vertical = 72.dp),
      snackbar = { data ->
        Snackbar(
          snackbarData = data,
          containerColor = Color(0xFF0F172A),
          contentColor = Color.White,
          actionColor = accentCyan,
        )
      },
    )

    if (showVoiceSheet) {
      val sheetRole = when (selectedTier) {
        1 -> "Chủ nhà"
        2 -> "Gia đình"
        3 -> "Khách"
        else -> "Chưa đăng nhập"
      }
      VoiceBottomSheet(
        samplePhrase = "",
        roleLabel = sheetRole,
        isListeningMic = isListeningMic,
        micRmsLevel = micRmsLevel,
        liveTranscript = lastSpokenText,
        liveReply = speakerReply,
        echoGuardActive = echoGuardActive,
        onStartLiveMic = { startLiveMicRecognition() },
        onStopLiveMic = { stopLiveMicRecognition() },
        onSendTextFallback = { phrase ->
          showVoiceSheet = false
          stopLiveMicRecognition()
          executeVoiceCommand(phrase, fromLiveMic = false)
        },
        onStopRecording = { phrase ->
          showVoiceSheet = false
          stopLiveMicRecognition()
          if (phrase.isNotBlank()) {
            executeVoiceCommand(phrase, fromLiveMic = false)
          }
        },
        onDismiss = {
          showVoiceSheet = false
          stopLiveMicRecognition()
        },
        voiceConversation = voiceConversation,
        ttsEnabled = ttsEnabled,
        onTtsToggle = {
          ttsEnabled = it
          if (!it) voiceAudioEngine.stopPlaybackImmediately()
        },
      )
    }

    if (show3dViewer) {
      House3dViewerDialog(
        serverBaseUrl = activeWorkingBaseState.ifBlank { serverBaseUrl.ifBlank { ServerHttpClient.DEFAULT_PRIMARY_BASE } },
        sessionToken = activeSessionToken,
        accentCyan = accentCyan,
        cardBg = cardBg,
        cardBorder = cardBorder,
        textPrimary = textPrimary,
        textSecondary = textSecondary,
        onDismiss = {
          show3dViewer = false
          scope.launch { syncServerState() }
        },
      )
    }

    AppUpdateHost(
      serverBaseUrl = activeWorkingBaseState.ifBlank { serverBaseUrl.ifBlank { ServerHttpClient.DEFAULT_PRIMARY_BASE } },
      isOnlineMode = isOnlineMode,
      manualCheckTrigger = manualUpdateCheckTick,
      cardBg = cardBg,
      textPrimary = textPrimary,
      textSecondary = textSecondary,
      accentCyan = accentCyan,
      accentRed = accentRed,
      onFeedback = { msg, isErr -> showAutomationFeedback(msg, isError = isErr) },
    )

    pendingConfirmation?.let { pending ->
      AlertDialog(
        onDismissRequest = { confirmPendingAutomation(pending.pendingId, false) },
        containerColor = cardBg,
        title = {
          Text(
            text = "Xác nhận thao tác",
            color = textPrimary,
            fontSize = 16.sp,
            fontWeight = FontWeight.SemiBold,
          )
        },
        text = {
          Column(verticalArrangement = Arrangement.spacedBy(6.dp)) {
            Text(
              text = pending.promptQuestion.ifBlank { pending.summary },
              color = textPrimary,
              fontSize = 13.sp,
            )
            Text(
              text = "Yêu cầu xác nhận 2 bước để đảm bảo an toàn hệ thống.",
              color = textSecondary,
              fontSize = 11.sp,
            )
          }
        },
        confirmButton = {
          Button(
            onClick = { confirmPendingAutomation(pending.pendingId, true) },
            colors = ButtonDefaults.buttonColors(containerColor = accentCyan),
          ) {
            Text("Xác nhận", color = Color.White)
          }
        },
        dismissButton = {
          TextButton(onClick = { confirmPendingAutomation(pending.pendingId, false) }) {
            Text("Hủy", color = accentRed)
          }
        },
      )
    }
  }
}
