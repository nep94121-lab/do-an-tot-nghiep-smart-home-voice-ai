package vn.edu.hust.seee.smarthome.ui.main

import android.content.Context
import androidx.compose.runtime.compositionLocalOf
import androidx.lifecycle.ViewModel
import androidx.lifecycle.ViewModelProvider
import androidx.lifecycle.viewModelScope
import java.io.BufferedReader
import java.io.InputStreamReader
import java.io.OutputStreamWriter
import java.net.HttpURLConnection
import java.net.URL
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale
import java.util.UUID
import java.util.concurrent.atomic.AtomicLong
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.flow.MutableSharedFlow
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.SharedFlow
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asSharedFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.catch
import kotlinx.coroutines.flow.combine
import kotlinx.coroutines.flow.stateIn
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import vn.edu.hust.seee.smarthome.data.AoedePhraseOutcome
import vn.edu.hust.seee.smarthome.data.DataRepository
import vn.edu.hust.seee.smarthome.data.DefaultDataRepository
import vn.edu.hust.seee.smarthome.data.GuestValidateOutcome
import vn.edu.hust.seee.smarthome.data.MutationOutcome
import vn.edu.hust.seee.smarthome.data.VoiceCommandOutcome
import vn.edu.hust.seee.smarthome.data.realtime.RealtimeSyncClient
import vn.edu.hust.seee.smarthome.data.storage.InMemorySessionStorage
import vn.edu.hust.seee.smarthome.ui.main.models.AutomationRuleItem
import vn.edu.hust.seee.smarthome.ui.main.models.AutomationSnapshotState
import vn.edu.hust.seee.smarthome.ui.main.models.BoardHealthState
import vn.edu.hust.seee.smarthome.ui.main.models.ClockScheduleItem
import vn.edu.hust.seee.smarthome.ui.main.models.CompoundRuleItem
import vn.edu.hust.seee.smarthome.ui.main.models.CountdownTimerItem
import vn.edu.hust.seee.smarthome.ui.main.models.CustomSceneItem
import vn.edu.hust.seee.smarthome.ui.main.models.CustomSceneStep
import vn.edu.hust.seee.smarthome.ui.main.models.DEFAULT_DEVICE_CATALOG
import vn.edu.hust.seee.smarthome.ui.main.models.DeviceControlState
import vn.edu.hust.seee.smarthome.ui.main.models.DeviceItem
import vn.edu.hust.seee.smarthome.ui.main.models.FamilyAllowlistItem
import vn.edu.hust.seee.smarthome.ui.main.models.GuestInviteItem
import vn.edu.hust.seee.smarthome.ui.main.models.HouseMode
import vn.edu.hust.seee.smarthome.ui.main.models.LogsDashboardState
import vn.edu.hust.seee.smarthome.ui.main.models.ManualV7Manifest
import vn.edu.hust.seee.smarthome.ui.main.models.MemberOverviewItem
import vn.edu.hust.seee.smarthome.ui.main.models.ParsedSnapshot
import vn.edu.hust.seee.smarthome.ui.main.models.PendingConfirmationState
import vn.edu.hust.seee.smarthome.ui.main.models.SensorSnapshot
import vn.edu.hust.seee.smarthome.ui.main.models.SimpleJson
import vn.edu.hust.seee.smarthome.ui.main.models.SystemPolicies
import vn.edu.hust.seee.smarthome.ui.main.models.VALID_INVITE_DURATION_CODES
import vn.edu.hust.seee.smarthome.ui.main.models.bool
import vn.edu.hust.seee.smarthome.ui.main.models.canonicalDeviceAction
import vn.edu.hust.seee.smarthome.ui.main.models.extractInviteToken
import vn.edu.hust.seee.smarthome.ui.main.models.formatCountdownSeconds
import vn.edu.hust.seee.smarthome.ui.main.models.isValidEmail
import vn.edu.hust.seee.smarthome.ui.main.models.isValidFourDigitPin
import vn.edu.hust.seee.smarthome.ui.main.models.isValidSixDigitOtp
import vn.edu.hust.seee.smarthome.ui.main.models.maskEmail
import vn.edu.hust.seee.smarthome.ui.main.models.obj
import vn.edu.hust.seee.smarthome.ui.main.models.str

// =============================================================================
// COMPOSITION LOCAL & ONE-SHOT EVENTS
// =============================================================================

val LocalSmartHomeViewModel = compositionLocalOf<MainScreenViewModel?> { null }

data class SirenAlertEvent(
  val title: String,
  val message: String,
  val timestampMs: Long,
)

data class VoicePlaybackEvent(
  val text: String,
  val pcm24kB64: String,
  val isOfflineFallback: Boolean = false,
)

data class SnackbarFeedbackEvent(
  val message: String,
  val isError: Boolean,
)

// =============================================================================
// SINGLE SOURCE OF TRUTH APP STATE
// =============================================================================

data class SmartHomeAppState(
  // Auth & Session (selectedTier chỉ được cập nhật từ server, mặc định 0)
  val isBootstrapping: Boolean = false,
  val isAuthenticated: Boolean = false,
  val currentUserId: String = "",
  val currentUserEmail: String = "",
  val maskedEmail: String = "",
  val activeSpeakerName: String = "Chưa đăng nhập",
  val selectedTier: Int = 0,
  val roleLabel: String = "Chưa đăng nhập",
  val allowedDeviceIds: List<String> = emptyList(),
  val pendingOtpEmail: String = "",
  val otpCooldownSeconds: Int = 0,
  val rateLimitRemainingSeconds: Int = 0,
  val authStepDone: Int = 0,
  val authStatusMessage: String = "Nhập email và mật khẩu để đăng nhập hoặc quét mã QR mời khách.",
  val authErrorMessage: String = "",
  val isAuthBusy: Boolean = false,
  val isCustomServerUrl: Boolean = false,
  val configuredServerUrl: String = "",
  val activeBaseUrl: String = "http://127.0.0.1:8088",
  val sessionExpiresAt: Double = 0.0,
  val sessionTtlRemainingSec: Long = 0L,

  // Server & Hardware
  val isOnlineMode: Boolean = true,
  val serverConnected: Boolean = false,
  val serverSynced: Boolean = false,
  val sseConnected: Boolean = false,
  val wsConnected: Boolean = false,
  val lastSyncTime: String = "--:--:--",
  val boardOnline: Boolean = true,
  val boardLastSeenVi: String = "",
  val boardConnectivityLabel: String = "Đang kết nối",
  val boardOfflineResyncCount: Int = 0,
  val houseMode: HouseMode = HouseMode.HOME,
  val systemPolicies: SystemPolicies = SystemPolicies(),
  val sensors: SensorSnapshot = SensorSnapshot(),
  val devices: List<DeviceItem> = DEFAULT_DEVICE_CATALOG,
  val deviceControls: Map<String, DeviceControlState> = DEFAULT_DEVICE_CATALOG.associate { it.id to DeviceControlState() },
  val deviceStates: Map<String, Boolean> = DEFAULT_DEVICE_CATALOG.associate { it.id to false },
  val deviceBoardOnline: Map<String, Boolean> = DEFAULT_DEVICE_CATALOG.associate { it.id to true },
  val deviceLastSeenVi: Map<String, String> = emptyMap(),
  val lastRevisionSeq: Long = 0L,
  val geminiLiveConnected: Boolean = false,
  val geminiLiveModel: String = "",
  val offlineLanHost: String = InMemorySessionStorage.DEFAULT_OFFLINE_LAN_HOST,

  // Automation & Confirmation
  val activeTimers: List<CountdownTimerItem> = emptyList(),
  val clockSchedules: List<ClockScheduleItem> = emptyList(),
  val automationRules: List<AutomationRuleItem> = emptyList(),
  val compoundRules: List<CompoundRuleItem> = emptyList(),
  val customScenes: List<CustomSceneItem> = emptyList(),
  val pendingConfirmation: PendingConfirmationState? = null,
  val pendingConfirmationRemainingSeconds: Int = 0,
  val automationStatusMessage: String = "",
  val automationStatusIsError: Boolean = false,

  // Guest Invites & Members & PIN
  val guestInvites: List<GuestInviteItem> = emptyList(),
  val latestCreatedInvite: GuestInviteItem? = null,
  val ownerPinSet: Boolean = false,
  val needsPinSetup: Boolean = false,
  val guestInviteStatus: String = "",
  val guestInviteIsError: Boolean = false,
  val memberOverviewList: List<MemberOverviewItem> = emptyList(),
  val familyAllowlist: List<FamilyAllowlistItem> = emptyList(),
  val allowlistStatusMessage: String = "",
  val allowlistStatusIsError: Boolean = false,

  // Voice & Logs & Manual
  val isVoiceBusy: Boolean = false,
  val lastVoiceTranscript: String = "",
  val lastVoiceReply: String = "Chưa có lệnh",
  val voiceConversation: List<Pair<String, String>> = emptyList(),
  val isSpeakingReplyEnabled: Boolean = true,
  val lastAudioWasAoede: Boolean = false,
  val logsDashboard: LogsDashboardState? = null,
  val isLogsLoading: Boolean = false,
  val manualV7Manifest: ManualV7Manifest? = null,
  val historyLogs: List<String> = listOf("Ứng dụng đã sẵn sàng."),
) {
  val isOfflineLanMode: Boolean
    get() = !isOnlineMode || !boardOnline || (isAuthenticated && !serverSynced)

  val canToggleServerMode: Boolean
    get() = isAuthenticated && selectedTier == 1

  val canAccessAutomation: Boolean
    get() = isAuthenticated && selectedTier in 1..2

  fun visibleDevices(): List<DeviceItem> {
    if (!isAuthenticated) return emptyList()
    val tierAllowed = MainScreenViewModel.allowedIdsForTier(selectedTier)
    val serverAllowed = allowedDeviceIds.toSet()
    return devices.filter { dev ->
      dev.id in tierAllowed && (serverAllowed.isEmpty() || dev.id in serverAllowed)
    }
  }

  fun canManageAutomationItem(ownerUserId: String): Boolean {
    if (!isAuthenticated) return false
    return when (selectedTier) {
      1 -> true
      2 -> ownerUserId.isNotBlank() && ownerUserId == currentUserId
      else -> false
    }
  }
}

// =============================================================================
// VIEW MODEL
// =============================================================================

class MainScreenViewModel(
  private val dataRepository: DataRepository,
  private val nowMsProvider: () -> Long = { System.currentTimeMillis() },
) : ViewModel() {

  // Giữ nguyên uiState cho MainScreenViewModelTest (4 tests)
  val uiState: StateFlow<MainScreenUiState> =
    combine<List<String>, AutomationSnapshotState, MainScreenUiState>(
      dataRepository.data,
      dataRepository.automationSnapshot,
    ) { items, auto ->
      MainScreenUiState.Success(
        data = items,
        activeTimers = auto.activeTimers,
        clockSchedules = auto.clockSchedules,
        automationRules = auto.automationRules,
        customScenes = auto.customScenes,
      )
    }
      .catch { emit(MainScreenUiState.Error(it)) }
      .stateIn(viewModelScope, SharingStarted.WhileSubscribed(5000), MainScreenUiState.Loading)

  private val _appState = MutableStateFlow(initialAppState())
  val appState: StateFlow<SmartHomeAppState> = _appState.asStateFlow()

  private val _sirenAlertEvents = MutableSharedFlow<SirenAlertEvent>(extraBufferCapacity = 4)
  val sirenAlertEvents: SharedFlow<SirenAlertEvent> = _sirenAlertEvents.asSharedFlow()

  private val _voicePlaybackEvents = MutableSharedFlow<VoicePlaybackEvent>(extraBufferCapacity = 8)
  val voicePlaybackEvents: SharedFlow<VoicePlaybackEvent> = _voicePlaybackEvents.asSharedFlow()

  private val _snackbarEvents = MutableSharedFlow<SnackbarFeedbackEvent>(extraBufferCapacity = 8)
  val snackbarEvents: SharedFlow<SnackbarFeedbackEvent> = _snackbarEvents.asSharedFlow()

  private val _qrRedeemSuccessEvents = MutableSharedFlow<Unit>(extraBufferCapacity = 4)
  val qrRedeemSuccessEvents: SharedFlow<Unit> = _qrRedeemSuccessEvents.asSharedFlow()

  private val realtimeClient: RealtimeSyncClient by lazy {
    RealtimeSyncClient(
      issueTicket = { dataRepository.issueWsTicket() },
      resolveBaseUrls = {
        dataRepository.getApiClient()?.resolveBaseUrls() ?: listOf(dataRepository.activeBaseUrl())
      },
      getSessionToken = {
        dataRepository.getSessionStorage()?.getSessionToken().orEmpty()
      },
      getCookiesHeader = {
        val cookies = dataRepository.getSessionStorage()?.getCookiesMap().orEmpty()
        cookies.entries.joinToString("; ") { "${it.key}=${it.value}" }
      },
      onSnapshot = { snap, source ->
        if (_appState.value.isAuthenticated && dataRepository.hasActiveSessionToken()) {
          applyParsedSnapshot(snap, sourceLabel = source)
        }
      },
      onDeviceUpdated = { deviceId, newState ->
        if (_appState.value.isAuthenticated && dataRepository.hasActiveSessionToken()) {
          applyDeviceUpdatedEvent(deviceId, newState)
        }
      },
      onGeminiStatus = { connected, model ->
        if (_appState.value.isAuthenticated) {
          _appState.update {
            it.copy(geminiLiveConnected = connected, geminiLiveModel = model)
          }
        }
      },
      onUnauthorized = {
        handleApiUnauthorized()
      },
      onStatusChanged = { sseOk, wsOk, baseUrl ->
        if (_appState.value.isAuthenticated) {
          _appState.update { st ->
            st.copy(
              sseConnected = sseOk,
              wsConnected = wsOk,
              activeBaseUrl = baseUrl.ifBlank { st.activeBaseUrl },
              serverConnected = sseOk || wsOk || st.serverSynced,
            )
          }
        }
      },
    )
  }

  private val authGeneration = AtomicLong(0L)

  @Volatile
  private var bootstrapped = false

  private val lastTapAtMs = LinkedHashMap<String, Long>()

  init {
    dataRepository.getApiClient()?.let { client ->
      client.onUnauthorized = { _, _ ->
        if (_appState.value.isAuthenticated || dataRepository.hasActiveSessionToken()) {
          handleApiUnauthorized()
        }
      }
      client.onRateLimited = { _, retrySec, _ ->
        if (retrySec > 0) {
          _appState.update {
            it.copy(
              rateLimitRemainingSeconds = maxOf(it.rateLimitRemainingSeconds, retrySec),
              authErrorMessage = "Thao tác quá nhanh. Vui lòng thử lại sau ${retrySec}s.",
            )
          }
        }
      }
    }
  }

  private fun initialAppState(): SmartHomeAppState {
    val storage = dataRepository.getSessionStorage()
    return SmartHomeAppState(
      isCustomServerUrl = storage?.isCustomServerUrl() ?: false,
      configuredServerUrl = storage?.getConfiguredServerUrl().orEmpty(),
      activeBaseUrl = dataRepository.activeBaseUrl(),
      offlineLanHost = storage?.getOfflineLanHost() ?: InMemorySessionStorage.DEFAULT_OFFLINE_LAN_HOST,
    )
  }

  fun updateAutomationSnapshot(snapshot: AutomationSnapshotState) {
    dataRepository.updateAutomationSnapshot(snapshot)
  }

  // ---------------------------------------------------------------------------
  // Lifecycle & Session Bootstrap
  // ---------------------------------------------------------------------------

  fun bootstrapSession(force: Boolean = false) {
    if (bootstrapped && !force) return
    bootstrapped = true
    val gen = authGeneration.incrementAndGet()
    val storage = dataRepository.getSessionStorage()
    val token = storage?.getSessionToken().orEmpty()
    _appState.update {
      it.copy(
        isCustomServerUrl = storage?.isCustomServerUrl() ?: false,
        configuredServerUrl = storage?.getConfiguredServerUrl().orEmpty(),
        activeBaseUrl = dataRepository.activeBaseUrl(),
        offlineLanHost = storage?.getOfflineLanHost() ?: InMemorySessionStorage.DEFAULT_OFFLINE_LAN_HOST,
        isBootstrapping = token.isNotBlank(),
      )
    }
    if (token.isBlank()) return

    viewModelScope.launch {
      val roleOut = dataRepository.getSessionRole()
      if (gen != authGeneration.get()) return@launch
      if (roleOut.isUnauthorized) {
        handleApiUnauthorized()
        return@launch
      }
      if (roleOut.ok && roleOut.authenticated && roleOut.tier in 1..3) {
        if (gen != authGeneration.get() || !dataRepository.hasActiveSessionToken()) return@launch
        val tier = roleOut.tier
        _appState.update { st ->
          st.copy(
            isBootstrapping = false,
            isAuthenticated = true,
            currentUserId = roleOut.userId,
            currentUserEmail = roleOut.email,
            maskedEmail = maskEmail(roleOut.email),
            activeSpeakerName = roleOut.displayName.ifBlank { roleLabelForTier(tier) },
            selectedTier = tier,
            roleLabel = roleLabelForTier(tier),
            serverConnected = roleOut.serverConnected,
            activeBaseUrl = dataRepository.activeBaseUrl(),
          )
        }
        syncStateAndStartRealtime(gen)
      } else if (roleOut.isNetworkError) {
        if (gen != authGeneration.get()) return@launch
        _appState.update {
          it.copy(
            isBootstrapping = false,
            isAuthenticated = false,
            authStatusMessage = "Không kết nối được tới máy chủ. Vui lòng kiểm tra kết nối và đăng nhập lại.",
          )
        }
      } else {
        handleApiUnauthorized()
      }
    }
  }

  fun startRealtime() {
    val token = dataRepository.getSessionStorage()?.getSessionToken().orEmpty()
    if (token.isNotBlank() && _appState.value.isAuthenticated) {
      realtimeClient.start(viewModelScope)
    }
  }

  fun stopRealtime() {
    realtimeClient.stop()
  }

  override fun onCleared() {
    realtimeClient.stop()
    super.onCleared()
  }

  private suspend fun syncStateAndStartRealtime(expectedGen: Long = authGeneration.get()) {
    val snapOut = dataRepository.fetchState()
    if (expectedGen != authGeneration.get() || !dataRepository.hasActiveSessionToken()) return
    if (snapOut.isUnauthorized) {
      handleApiUnauthorized()
      return
    }
    if (snapOut.ok && snapOut.snapshot != null) {
      applyParsedSnapshot(snapOut.snapshot, sourceLabel = "HTTP")
    }
    val hm = dataRepository.getHouseMode()
    if (expectedGen != authGeneration.get() || !dataRepository.hasActiveSessionToken()) return
    if (hm != null) {
      _appState.update { it.copy(houseMode = hm) }
    }
    if (_appState.value.selectedTier == 1) {
      refreshOwnerPinStatusInternal()
      if (expectedGen != authGeneration.get() || !dataRepository.hasActiveSessionToken()) return
      refreshGuestInvitesInternal()
    }
    if (expectedGen == authGeneration.get() && dataRepository.hasActiveSessionToken()) {
      startRealtime()
    }
  }

  // ---------------------------------------------------------------------------
  // Pure Snapshot & Anti-Flicker State Reducers (Unit-testable without UI)
  // ---------------------------------------------------------------------------

  fun applyParsedSnapshot(snapshot: ParsedSnapshot, sourceLabel: String = "HTTP") {
    val nowMs = nowMsProvider()
    val myClientId = dataRepository.clientId()
    var sirenTriggeredUnexpectedly = false
    var snapshotApplied = false

    _appState.update { current ->
      snapshotApplied = false
      sirenTriggeredUnexpectedly = false
      if (snapshot.revisionSeq > 0L &&
        current.lastRevisionSeq > 0L &&
        snapshot.revisionSeq < current.lastRevisionSeq
      ) {
        return@update current
      }

      val prevSirenServerOn = current.deviceControls["alarm_siren"]?.serverKnownState ?: false
      val wasSynced = current.serverSynced

      val mergedControls = LinkedHashMap(current.deviceControls)
      val mergedDeviceStates = LinkedHashMap(current.deviceStates)
      val mergedBoardOnline = LinkedHashMap(current.deviceBoardOnline)
      val mergedLastSeen = LinkedHashMap(current.deviceLastSeenVi)

      val resolvedDevices = if (snapshot.devices.isNotEmpty()) {
        val byId = snapshot.devices.associateBy { it.id }
        val orderedIds = buildList {
          DEFAULT_DEVICE_CATALOG.forEach { add(it.id) }
          snapshot.devices.forEach { if (it.id !in this) add(it.id) }
        }
        orderedIds.mapNotNull { id ->
          val incoming = byId[id]
          val existing = current.devices.firstOrNull { it.id == id }
            ?: DEFAULT_DEVICE_CATALOG.firstOrNull { it.id == id }
          if (incoming == null) {
            existing
          } else {
            val prevCtrl = mergedControls[id] ?: DeviceControlState()
            val serverOn = incoming.isOn
            val isAckFromSelf = incoming.lastClientId == myClientId && incoming.lastClientSeq > 0L
            val isStaleVersion = incoming.version > 0L &&
              prevCtrl.lastVersion > 0L &&
              incoming.version < prevCtrl.lastVersion
            val isStaleSelfSeq = isAckFromSelf && incoming.lastClientSeq < prevCtrl.seq
            val hasPendingHold = prevCtrl.hasActivePending(nowMs, PENDING_HOLD_MS)

            val resolvedCtrl: DeviceControlState
            val resolvedIsOn: Boolean

            when {
              isStaleVersion || isStaleSelfSeq -> {
                resolvedIsOn = if (hasPendingHold || prevCtrl.seq > prevCtrl.lastConfirmedSeq) {
                  prevCtrl.desiredState
                } else {
                  prevCtrl.confirmedState
                }
                resolvedCtrl = prevCtrl
              }
              isAckFromSelf && incoming.lastClientSeq >= prevCtrl.seq -> {
                resolvedIsOn = serverOn
                resolvedCtrl = prevCtrl.copy(
                  lastConfirmedSeq = maxOf(prevCtrl.lastConfirmedSeq, incoming.lastClientSeq),
                  lastVersion = maxOf(prevCtrl.lastVersion, incoming.version),
                  confirmedState = serverOn,
                  desiredState = serverOn,
                  serverKnownState = serverOn,
                  serverKnownVersion = maxOf(prevCtrl.serverKnownVersion, incoming.version),
                  pendingCount = 0,
                  lastPendingAtMs = 0L,
                )
              }
              hasPendingHold && serverOn != prevCtrl.desiredState -> {
                resolvedIsOn = prevCtrl.desiredState
                resolvedCtrl = prevCtrl.copy(
                  serverKnownState = serverOn,
                  serverKnownVersion = maxOf(prevCtrl.serverKnownVersion, incoming.version),
                )
              }
              else -> {
                resolvedIsOn = serverOn
                resolvedCtrl = prevCtrl.copy(
                  lastVersion = maxOf(prevCtrl.lastVersion, incoming.version),
                  confirmedState = serverOn,
                  desiredState = serverOn,
                  serverKnownState = serverOn,
                  serverKnownVersion = maxOf(prevCtrl.serverKnownVersion, incoming.version),
                  pendingCount = if (!hasPendingHold) 0 else prevCtrl.pendingCount,
                  lastPendingAtMs = if (!hasPendingHold) 0L else prevCtrl.lastPendingAtMs,
                )
              }
            }

            if (id == "alarm_siren" &&
              wasSynced &&
              !prevSirenServerOn &&
              serverOn &&
              !hasPendingHold
            ) {
              sirenTriggeredUnexpectedly = true
            }

            mergedControls[id] = resolvedCtrl
            mergedDeviceStates[id] = resolvedIsOn
            mergedBoardOnline[id] = incoming.boardOnline
            if (incoming.lastSeenVi.isNotBlank()) {
              mergedLastSeen[id] = incoming.lastSeenVi
            }

            val resolvedStateLabel = if (id == "main_door") {
              if (resolvedIsOn) "OPEN" else "CLOSED"
            } else {
              if (resolvedIsOn) "ON" else "OFF"
            }
            incoming.copy(isOn = resolvedIsOn, state = resolvedStateLabel)
          }
        }
      } else {
        current.devices
      }

      val serverTier = if (snapshot.currentTier in 1..3) snapshot.currentTier else current.selectedTier
      val resolvedEmail = snapshot.currentUserEmail.ifBlank { current.currentUserEmail }
      val resolvedName = snapshot.currentUserName.ifBlank { current.activeSpeakerName }
      val nextBoardOnline = snapshot.boardHealth.online
      val nextBoardSeen = snapshot.boardHealth.lastSeenVi.ifBlank { current.boardLastSeenVi }
      val nextAllowed = if (snapshot.allowedDeviceIds.isNotEmpty()) {
        snapshot.allowedDeviceIds
      } else {
        current.allowedDeviceIds
      }

      snapshotApplied = true
      current.copy(
        isAuthenticated = if (snapshot.authenticated) true else current.isAuthenticated,
        currentUserId = snapshot.currentUserId.ifBlank { current.currentUserId },
        currentUserEmail = resolvedEmail,
        maskedEmail = if (resolvedEmail.isNotBlank()) maskEmail(resolvedEmail) else current.maskedEmail,
        activeSpeakerName = resolvedName,
        selectedTier = serverTier,
        roleLabel = roleLabelForTier(serverTier),
        allowedDeviceIds = nextAllowed,
        isOnlineMode = snapshot.serverConnected,
        serverConnected = true,
        serverSynced = true,
        lastSyncTime = formatNowTime(),
        activeBaseUrl = dataRepository.activeBaseUrl(),
        boardOnline = nextBoardOnline,
        boardLastSeenVi = nextBoardSeen,
        boardConnectivityLabel = snapshot.boardHealth.statusVi.ifBlank {
          if (nextBoardOnline) "Đang kết nối" else "Mất kết nối"
        },
        boardOfflineResyncCount = maxOf(current.boardOfflineResyncCount, snapshot.boardHealth.offlineResyncCount),
        houseMode = snapshot.houseMode,
        systemPolicies = snapshot.systemPolicies,
        sensors = snapshot.sensors,
        devices = resolvedDevices,
        deviceControls = mergedControls,
        deviceStates = mergedDeviceStates,
        deviceBoardOnline = mergedBoardOnline,
        deviceLastSeenVi = mergedLastSeen,
        lastRevisionSeq = maxOf(current.lastRevisionSeq, snapshot.revisionSeq),
        activeTimers = snapshot.timers,
        clockSchedules = snapshot.schedules,
        automationRules = snapshot.automationRules,
        compoundRules = snapshot.compoundRules,
        customScenes = snapshot.scenes,
      )
    }

    if (!snapshotApplied) return

    dataRepository.updateAutomationSnapshot(
      AutomationSnapshotState(
        activeTimers = snapshot.timers,
        clockSchedules = snapshot.schedules,
        automationRules = snapshot.automationRules,
        customScenes = snapshot.scenes,
        compoundRules = snapshot.compoundRules,
      )
    )

    if (sirenTriggeredUnexpectedly) {
      _sirenAlertEvents.tryEmit(
        SirenAlertEvent(
          title = "Cảnh báo an ninh: Còi báo động BẬT",
          message = "Còi báo động vừa chuyển sang trạng thái BẬT ($sourceLabel). Vui lòng kiểm tra ngôi nhà.",
          timestampMs = nowMs,
        )
      )
    }
  }

  fun applyDeviceUpdatedEvent(deviceId: String, newState: String) {
    val cleanId = deviceId.trim()
    if (cleanId.isEmpty()) return
    val normState = newState.trim().uppercase(Locale.ROOT)
    val nextOn = normState == "ON" || normState == "OPEN" || normState == "TRUE"
    val nowMs = nowMsProvider()
    var sirenTriggered = false

    _appState.update { current ->
      val prevCtrl = current.deviceControls[cleanId] ?: DeviceControlState()
      // SPEC 4.3: backend device_updated không gửi version/last_client_id/last_client_seq,
      // bỏ qua nếu thiết bị đang trong cửa sổ pending của client_id hiện tại.
      if (prevCtrl.hasActivePending(nowMs, PENDING_HOLD_MS)) {
        return@update current
      }

      if (cleanId == "alarm_siren" && current.serverSynced && !prevCtrl.serverKnownState && nextOn) {
        sirenTriggered = true
      }

      val nextCtrl = prevCtrl.copy(
        confirmedState = nextOn,
        desiredState = nextOn,
        serverKnownState = nextOn,
      )
      val nextControls = LinkedHashMap(current.deviceControls).apply { put(cleanId, nextCtrl) }
      val nextStates = LinkedHashMap(current.deviceStates).apply { put(cleanId, nextOn) }
      val resolvedLabel = if (cleanId == "main_door") {
        if (nextOn) "OPEN" else "CLOSED"
      } else {
        if (nextOn) "ON" else "OFF"
      }
      val nextDevices = current.devices.map { dev ->
        if (dev.id == cleanId) dev.copy(isOn = nextOn, state = resolvedLabel) else dev
      }

      current.copy(
        devices = nextDevices,
        deviceControls = nextControls,
        deviceStates = nextStates,
        lastSyncTime = formatNowTime(),
      )
    }

    if (sirenTriggered) {
      _sirenAlertEvents.tryEmit(
        SirenAlertEvent(
          title = "Cảnh báo an ninh: Còi báo động BẬT",
          message = "Còi báo động vừa chuyển sang trạng thái BẬT. Vui lòng kiểm tra ngay.",
          timestampMs = nowMs,
        )
      )
    }
  }

  fun handleApiUnauthorized() {
    authGeneration.incrementAndGet()
    realtimeClient.stop()
    dataRepository.clearLocalSession()
    resetToLoginGate(
      statusMessage = "Phiên đăng nhập đã hết hạn. Vui lòng đăng nhập lại.",
      errorMessage = "Phiên đăng nhập đã hết hạn (401).",
    )
  }

  private fun resetToLoginGate(statusMessage: String, errorMessage: String = "") {
    dataRepository.updateAutomationSnapshot(AutomationSnapshotState())
    val storage = dataRepository.getSessionStorage()
    _appState.update {
      SmartHomeAppState(
        isBootstrapping = false,
        isAuthenticated = false,
        selectedTier = 0,
        activeSpeakerName = "Chưa đăng nhập",
        roleLabel = "Chưa đăng nhập",
        authStatusMessage = statusMessage,
        authErrorMessage = errorMessage,
        isCustomServerUrl = storage?.isCustomServerUrl() ?: it.isCustomServerUrl,
        configuredServerUrl = storage?.getConfiguredServerUrl() ?: it.configuredServerUrl,
        activeBaseUrl = dataRepository.activeBaseUrl(),
        offlineLanHost = storage?.getOfflineLanHost() ?: it.offlineLanHost,
        isSpeakingReplyEnabled = it.isSpeakingReplyEnabled,
        historyLogs = prependLog(it.historyLogs, statusMessage),
      )
    }
  }

  /**
   * Hàm tick 1 giây thuần khiết (được MainScreen gọi mỗi giây hoặc gọi trực tiếp trong test).
   * Cập nhật đếm ngược xác nhận 20s, cooldown OTP, rate limit 429 và timers cục bộ.
   */
  fun tickOneSecond(nowMs: Long = nowMsProvider()) {
    var timerHitZero = false
    _appState.update { st ->
      val nextOtp = (st.otpCooldownSeconds - 1).coerceAtLeast(0)
      val nextRate = (st.rateLimitRemainingSeconds - 1).coerceAtLeast(0)

      val pending = st.pendingConfirmation
      val nextPending: PendingConfirmationState?
      val nextPendingSec: Int
      if (pending != null) {
        val remSec = ((pending.expiresAtMs - nowMs + 999L) / 1000L).toInt().coerceAtLeast(0)
        if (remSec <= 0) {
          nextPending = null
          nextPendingSec = 0
        } else {
          nextPending = pending
          nextPendingSec = remSec
        }
      } else {
        nextPending = null
        nextPendingSec = 0
      }

      val nextTimers = if (st.activeTimers.isNotEmpty()) {
        st.activeTimers.map { t ->
          val rem = (t.remainingSeconds - 1).coerceAtLeast(0)
          if (rem == 0 && t.remainingSeconds > 0) timerHitZero = true
          t.copy(
            remainingSeconds = rem,
            remainingLabel = if (rem > 0) formatCountdownSeconds(rem) else "Sắp thực thi",
          )
        }
      } else {
        st.activeTimers
      }

      val nextTtl = if (st.sessionTtlRemainingSec > 0L) (st.sessionTtlRemainingSec - 1L).coerceAtLeast(0L) else 0L

      st.copy(
        otpCooldownSeconds = nextOtp,
        rateLimitRemainingSeconds = nextRate,
        pendingConfirmation = nextPending,
        pendingConfirmationRemainingSeconds = nextPendingSec,
        activeTimers = nextTimers,
        sessionTtlRemainingSec = nextTtl,
      )
    }
    if (timerHitZero && _appState.value.isAuthenticated && _appState.value.isOnlineMode) {
      viewModelScope.launch {
        val out = dataRepository.fetchState()
        if (out.ok && out.snapshot != null) {
          applyParsedSnapshot(out.snapshot, "TIMER_SYNC")
        }
      }
    }
  }

  // ---------------------------------------------------------------------------
  // Device Control (with client_id, client_seq, client_ts_ms, request_id & 250ms/2500ms guard)
  // ---------------------------------------------------------------------------

  fun toggleDevice(deviceId: String, turnOn: Boolean) {
    val st = _appState.value
    val dev = st.devices.firstOrNull { it.id == deviceId } ?: return
    val devOnline = st.boardOnline && (st.deviceBoardOnline[deviceId] != false) && st.serverSynced && st.isOnlineMode
    val devLastSeen = st.deviceLastSeenVi[deviceId].orEmpty().ifBlank { st.boardLastSeenVi }

    if (!st.isAuthenticated) {
      emitFeedback("Vui lòng đăng nhập để điều khiển thiết bị.", isError = true)
      return
    }
    if (!devOnline) {
      val offMsg = if (devLastSeen.isNotBlank()) {
        "${dev.name} hiện đang mất kết nối (lần cuối: $devLastSeen), chưa thể điều khiển qua máy chủ."
      } else {
        "${dev.name} hiện đang mất kết nối, chưa thể điều khiển qua máy chủ."
      }
      emitFeedback(offMsg, isError = true)
      return
    }
    if (dev.minTier == 1 && st.selectedTier != 1) {
      val deny = "Chỉ chủ nhà mới được điều khiển ${dev.name}."
      emitVoiceFeedback(deny, "")
      emitFeedback(deny, isError = true)
      return
    }

    val nowMs = nowMsProvider()
    val prevTap = lastTapAtMs[deviceId] ?: 0L
    val prevCtrl = st.deviceControls[deviceId] ?: DeviceControlState()
    if ((nowMs - prevTap) < DEBOUNCE_MS && prevCtrl.pendingCount > 0 && prevCtrl.desiredState == turnOn) {
      return
    }
    lastTapAtMs[deviceId] = nowMs

    val nextSeq = prevCtrl.seq + 1L
    val requestId = "req_${nextSeq}_${UUID.randomUUID().toString().take(8)}"
    val action = canonicalDeviceAction(deviceId, turnOn)
    val targetState = if (deviceId == "main_door") {
      if (turnOn) "OPEN" else "CLOSED"
    } else {
      if (turnOn) "ON" else "OFF"
    }

    _appState.update { cur ->
      val c = cur.deviceControls[deviceId] ?: DeviceControlState()
      val updatedCtrl = c.copy(
        seq = nextSeq,
        desiredState = turnOn,
        pendingCount = c.pendingCount + 1,
        lastPendingAtMs = nowMs,
      )
      val nextControls = LinkedHashMap(cur.deviceControls).apply { put(deviceId, updatedCtrl) }
      val nextStates = LinkedHashMap(cur.deviceStates).apply { put(deviceId, turnOn) }
      val nextDevices = cur.devices.map { d ->
        if (d.id == deviceId) d.copy(isOn = turnOn, state = targetState) else d
      }
      cur.copy(
        devices = nextDevices,
        deviceControls = nextControls,
        deviceStates = nextStates,
        historyLogs = prependLog(cur.historyLogs, "${if (turnOn) "Bật" else "Tắt"} ${dev.name}"),
      )
    }

    viewModelScope.launch {
      val outcome = dataRepository.controlDevice(
        deviceId = deviceId,
        action = action,
        targetState = targetState,
        clientSeq = nextSeq,
        clientTsMs = nowMs,
        requestId = requestId,
      )
      val failed = !outcome.ok || outcome.rbacBlocked || outcome.boardOffline
      if (failed) {
        _appState.update { cur ->
          val c = cur.deviceControls[deviceId] ?: DeviceControlState()
          val nextPending = (c.pendingCount - 1).coerceAtLeast(0)
          if (c.seq == nextSeq) {
            val revertedOn = c.confirmedState
            val revertedLabel = if (deviceId == "main_door") {
              if (revertedOn) "OPEN" else "CLOSED"
            } else {
              if (revertedOn) "ON" else "OFF"
            }
            val nextCtrl = c.copy(
              desiredState = revertedOn,
              pendingCount = nextPending,
              lastPendingAtMs = 0L,
            )
            cur.copy(
              boardOnline = if (outcome.boardOffline) false else cur.boardOnline,
              devices = cur.devices.map { d -> if (d.id == deviceId) d.copy(isOn = revertedOn, state = revertedLabel) else d },
              deviceControls = LinkedHashMap(cur.deviceControls).apply { put(deviceId, nextCtrl) },
              deviceStates = LinkedHashMap(cur.deviceStates).apply { put(deviceId, revertedOn) },
            )
          } else {
            val nextCtrl = c.copy(pendingCount = nextPending)
            cur.copy(deviceControls = LinkedHashMap(cur.deviceControls).apply { put(deviceId, nextCtrl) })
          }
        }
        val errMsg = outcome.reply.ifBlank { outcome.error.ifBlank { "Không thể điều khiển ${dev.name}." } }
        emitFeedback(errMsg, isError = true)
        if (outcome.rbacBlocked) emitVoiceFeedback(errMsg, "")
      } else {
        _appState.update { cur ->
          val c = cur.deviceControls[deviceId] ?: DeviceControlState()
          val nextPending = (c.pendingCount - 1).coerceAtLeast(0)
          val nextCtrl = if (c.seq == nextSeq) {
            c.copy(
              lastConfirmedSeq = maxOf(c.lastConfirmedSeq, nextSeq),
              confirmedState = turnOn,
              pendingCount = nextPending,
            )
          } else {
            c.copy(
              lastConfirmedSeq = maxOf(c.lastConfirmedSeq, nextSeq),
              pendingCount = nextPending,
            )
          }
          cur.copy(deviceControls = LinkedHashMap(cur.deviceControls).apply { put(deviceId, nextCtrl) })
        }
        if (outcome.snapshot != null) {
          applyParsedSnapshot(outcome.snapshot, "DEVICE_RESP")
        }
        if (outcome.reply.isNotBlank()) {
          _appState.update { it.copy(lastVoiceReply = outcome.reply) }
        }
      }
    }
  }

  // ---------------------------------------------------------------------------
  // Auth3 Actions
  // ---------------------------------------------------------------------------

  fun layer1Login(email: String, password: String) {
    val gen = authGeneration.incrementAndGet()
    val cleanEmail = email.trim()
    if (!isValidEmail(cleanEmail) || password.isEmpty()) {
      _appState.update {
        it.copy(
          authErrorMessage = "Vui lòng nhập đúng định dạng email và mật khẩu.",
          authStatusMessage = "Vui lòng nhập email và mật khẩu hợp lệ.",
        )
      }
      return
    }
    _appState.update {
      it.copy(
        isAuthBusy = true,
        authErrorMessage = "",
        authStatusMessage = "Đang xác thực Lớp 1...",
      )
    }
    viewModelScope.launch {
      val out = dataRepository.layer1Login(cleanEmail, password)
      if (gen != authGeneration.get()) return@launch
      if (!out.ok) {
        _appState.update {
          it.copy(
            isAuthBusy = false,
            rateLimitRemainingSeconds = if (out.retryAfterSeconds > 0) {
              maxOf(it.rateLimitRemainingSeconds, out.retryAfterSeconds)
            } else {
              it.rateLimitRemainingSeconds
            },
            authErrorMessage = out.error.ifBlank { "Đăng nhập thất bại." },
            authStatusMessage = out.error.ifBlank { "Đăng nhập thất bại." },
          )
        }
        return@launch
      }

      if (out.otpRequired) {
        var cooldown = out.cooldownSeconds.coerceAtLeast(1)
        var msg = out.message.ifBlank { "Đã gửi mã OTP 6 số tới Gmail của bạn." }
        var err = ""
        var sendRetryAfter = 0
        if (!out.otpSent) {
          val sendOut = dataRepository.layer2SendOtp(cleanEmail, "layer2_login")
          if (gen != authGeneration.get()) return@launch
          if (sendOut.ok) {
            cooldown = sendOut.cooldownSeconds.coerceAtLeast(1)
            if (sendOut.message.isNotBlank()) msg = sendOut.message
          } else {
            err = sendOut.error
            sendRetryAfter = sendOut.retryAfterSeconds
          }
        }
        _appState.update {
          it.copy(
            isAuthBusy = false,
            authStepDone = maxOf(it.authStepDone, 1),
            pendingOtpEmail = cleanEmail,
            otpCooldownSeconds = cooldown,
            rateLimitRemainingSeconds = if (sendRetryAfter > 0) {
              maxOf(it.rateLimitRemainingSeconds, sendRetryAfter)
            } else {
              it.rateLimitRemainingSeconds
            },
            authStatusMessage = msg,
            authErrorMessage = err,
            historyLogs = prependLog(it.historyLogs, "Yêu cầu OTP Lớp 2 cho ${maskEmail(cleanEmail)}"),
          )
        }
        return@launch
      }

      if (out.sessionToken.isNotBlank()) {
        val roleOut = dataRepository.getSessionRole()
        if (gen != authGeneration.get()) return@launch
        if (roleOut.isUnauthorized) {
          handleApiUnauthorized()
          return@launch
        }
        val finalTier = when {
          roleOut.ok && roleOut.tier in 1..3 -> roleOut.tier
          roleOut.isNetworkError && out.tier in 1..3 -> out.tier
          else -> 0
        }
        if (finalTier !in 1..3) {
          dataRepository.clearLocalSession()
          _appState.update {
            it.copy(
              isAuthBusy = false,
              isAuthenticated = false,
              selectedTier = 0,
              roleLabel = roleLabelForTier(0),
              authErrorMessage = roleOut.error.ifBlank { "Không xác minh được quyền tài khoản từ máy chủ." },
            )
          }
          return@launch
        }
        if (gen != authGeneration.get() || !dataRepository.hasActiveSessionToken()) return@launch
        val finalEmail = roleOut.email.ifBlank { out.email.ifBlank { cleanEmail } }
        val finalName = roleOut.displayName.ifBlank { out.displayName.ifBlank { roleLabelForTier(finalTier) } }
        _appState.update {
          it.copy(
            isAuthBusy = false,
            isAuthenticated = true,
            currentUserId = roleOut.userId,
            currentUserEmail = finalEmail,
            maskedEmail = maskEmail(finalEmail),
            activeSpeakerName = finalName,
            selectedTier = finalTier,
            roleLabel = roleLabelForTier(finalTier),
            pendingOtpEmail = "",
            otpCooldownSeconds = 0,
            rateLimitRemainingSeconds = 0,
            authStepDone = 2,
            authErrorMessage = "",
            authStatusMessage = "Đăng nhập thành công: ${maskEmail(finalEmail)}",
            historyLogs = prependLog(it.historyLogs, "Đăng nhập thành công: ${maskEmail(finalEmail)}"),
          )
        }
        syncStateAndStartRealtime(gen)
      } else {
        _appState.update {
          it.copy(
            isAuthBusy = false,
            authErrorMessage = "Chưa nhận được phiên đăng nhập từ máy chủ.",
          )
        }
      }
    }
  }

  fun resendLayer2Otp(email: String = _appState.value.pendingOtpEmail) {
    val cleanEmail = email.trim()
    if (!isValidEmail(cleanEmail)) {
      _appState.update { it.copy(authErrorMessage = "Email không hợp lệ để gửi lại OTP.") }
      return
    }
    _appState.update { it.copy(isAuthBusy = true, authErrorMessage = "") }
    viewModelScope.launch {
      val out = dataRepository.layer2SendOtp(cleanEmail, "layer2_login")
      _appState.update {
        it.copy(
          isAuthBusy = false,
          pendingOtpEmail = cleanEmail,
          otpCooldownSeconds = if (out.ok) out.cooldownSeconds.coerceAtLeast(1) else it.otpCooldownSeconds,
          rateLimitRemainingSeconds = if (!out.ok && out.retryAfterSeconds > 0) {
            maxOf(it.rateLimitRemainingSeconds, out.retryAfterSeconds)
          } else {
            it.rateLimitRemainingSeconds
          },
          authStatusMessage = if (out.ok) out.message.ifBlank { "Đã gửi lại mã OTP 6 số." } else it.authStatusMessage,
          authErrorMessage = if (out.ok) "" else out.error,
        )
      }
    }
  }

  fun verifyLayer2Otp(email: String, otpCode: String) {
    val gen = authGeneration.incrementAndGet()
    val cleanEmail = email.trim().ifBlank { _appState.value.pendingOtpEmail }
    val cleanOtp = otpCode.trim()
    if (!isValidEmail(cleanEmail)) {
      _appState.update { it.copy(authErrorMessage = "Email không hợp lệ.") }
      return
    }
    if (!isValidSixDigitOtp(cleanOtp)) {
      _appState.update { it.copy(authErrorMessage = "Mã OTP phải gồm đúng 6 chữ số.") }
      return
    }
    _appState.update { it.copy(isAuthBusy = true, authErrorMessage = "", authStatusMessage = "Đang xác minh mã OTP...") }
    viewModelScope.launch {
      val out = dataRepository.layer2VerifyOtp(cleanEmail, cleanOtp, "layer2_login")
      if (gen != authGeneration.get()) return@launch
      if (!out.ok) {
        _appState.update {
          it.copy(
            isAuthBusy = false,
            rateLimitRemainingSeconds = if (out.retryAfterSeconds > 0) {
              maxOf(it.rateLimitRemainingSeconds, out.retryAfterSeconds)
            } else {
              it.rateLimitRemainingSeconds
            },
            authErrorMessage = out.error.ifBlank { "Mã OTP không hợp lệ." },
          )
        }
        return@launch
      }
      val roleOut = dataRepository.getSessionRole()
      if (gen != authGeneration.get()) return@launch
      if (roleOut.isUnauthorized) {
        handleApiUnauthorized()
        return@launch
      }
      val finalTier = when {
        roleOut.ok && roleOut.tier in 1..3 -> roleOut.tier
        roleOut.isNetworkError && out.tier in 1..3 -> out.tier
        else -> 0
      }
      if (finalTier !in 1..3) {
        dataRepository.clearLocalSession()
        _appState.update {
          it.copy(
            isAuthBusy = false,
            isAuthenticated = false,
            selectedTier = 0,
            roleLabel = roleLabelForTier(0),
            authErrorMessage = roleOut.error.ifBlank { "Không xác minh được quyền tài khoản sau khi xác thực OTP." },
          )
        }
        return@launch
      }
      if (gen != authGeneration.get() || !dataRepository.hasActiveSessionToken()) return@launch
      val finalEmail = roleOut.email.ifBlank { out.email.ifBlank { cleanEmail } }
      val finalName = roleOut.displayName.ifBlank { out.displayName.ifBlank { roleLabelForTier(finalTier) } }
      _appState.update {
        it.copy(
          isAuthBusy = false,
          isAuthenticated = true,
          currentUserId = roleOut.userId,
          currentUserEmail = finalEmail,
          maskedEmail = maskEmail(finalEmail),
          activeSpeakerName = finalName,
          selectedTier = finalTier,
          roleLabel = roleLabelForTier(finalTier),
          pendingOtpEmail = "",
          otpCooldownSeconds = 0,
          rateLimitRemainingSeconds = 0,
          authStepDone = 2,
          authErrorMessage = "",
          authStatusMessage = "Xác thực OTP thành công! Đã đăng nhập.",
          historyLogs = prependLog(it.historyLogs, "Xác thực OTP thành công: ${maskEmail(finalEmail)}"),
        )
      }
      syncStateAndStartRealtime(gen)
    }
  }

  fun registerAccount(
    email: String,
    displayName: String,
    password: String,
    confirmPassword: String,
    inviteToken: String = "",
  ) {
    val gen = authGeneration.incrementAndGet()
    val cleanEmail = email.trim()
    val cleanName = displayName.trim().ifBlank { cleanEmail.substringBefore('@') }
    if (!isValidEmail(cleanEmail)) {
      _appState.update { it.copy(authErrorMessage = "Email không hợp lệ.") }
      return
    }
    if (password.length < 6) {
      _appState.update { it.copy(authErrorMessage = "Mật khẩu phải có ít nhất 6 ký tự.") }
      return
    }
    if (password != confirmPassword) {
      _appState.update { it.copy(authErrorMessage = "Mật khẩu xác nhận không khớp.") }
      return
    }
    _appState.update { it.copy(isAuthBusy = true, authErrorMessage = "", authStatusMessage = "Đang đăng ký tài khoản...") }
    viewModelScope.launch {
      val out = dataRepository.registerOrSetPassword(
        email = cleanEmail,
        displayName = cleanName,
        password = password,
        confirmPassword = confirmPassword,
        inviteToken = inviteToken,
      )
      if (gen != authGeneration.get()) return@launch
      if (!out.ok) {
        _appState.update {
          it.copy(
            isAuthBusy = false,
            authErrorMessage = out.error.ifBlank { "Đăng ký thất bại." },
          )
        }
        return@launch
      }
      if (out.sessionToken.isNotBlank()) {
        val roleOut = dataRepository.getSessionRole()
        if (gen != authGeneration.get()) return@launch
        if (roleOut.isUnauthorized) {
          handleApiUnauthorized()
          return@launch
        }
        if (!roleOut.ok || roleOut.tier !in 1..3) {
          dataRepository.clearLocalSession()
          _appState.update {
            it.copy(
              isAuthBusy = false,
              isAuthenticated = false,
              selectedTier = 0,
              roleLabel = roleLabelForTier(0),
              authErrorMessage = roleOut.error.ifBlank {
                "Đăng ký thành công nhưng chưa xác minh được phiên từ máy chủ."
              },
            )
          }
          return@launch
        }
        if (gen != authGeneration.get() || !dataRepository.hasActiveSessionToken()) return@launch
        val finalTier = roleOut.tier
        val finalEmail = roleOut.email.ifBlank { cleanEmail }
        _appState.update {
          it.copy(
            isAuthBusy = false,
            isAuthenticated = true,
            currentUserId = roleOut.userId,
            currentUserEmail = finalEmail,
            maskedEmail = maskEmail(finalEmail),
            activeSpeakerName = roleOut.displayName.ifBlank { cleanName },
            selectedTier = finalTier,
            roleLabel = roleLabelForTier(finalTier),
            authStepDone = 2,
            authErrorMessage = "",
            authStatusMessage = out.message.ifBlank { "Đăng ký và kích hoạt phiên thành công." },
          )
        }
        syncStateAndStartRealtime(gen)
      } else {
        val waitMsg = out.message.ifBlank {
          if (out.permissionActive) {
            "Đã đăng ký thành công. Vui lòng đăng nhập."
          } else {
            "Đã đăng ký tài khoản. Đang chờ Chủ nhà cấp quyền truy cập."
          }
        }
        _appState.update {
          it.copy(
            isAuthBusy = false,
            authStepDone = 1,
            authErrorMessage = "",
            authStatusMessage = waitMsg,
            historyLogs = prependLog(it.historyLogs, "Đăng ký tài khoản: ${maskEmail(cleanEmail)}"),
          )
        }
      }
    }
  }

  suspend fun forgotPasswordSendOtp(email: String): Pair<Boolean, String> {
    val cleanEmail = email.trim()
    if (!isValidEmail(cleanEmail)) return false to "Email không hợp lệ."
    val out = dataRepository.forgotPasswordSendOtp(cleanEmail)
    if (!out.ok && out.retryAfterSeconds > 0) {
      _appState.update { it.copy(rateLimitRemainingSeconds = maxOf(it.rateLimitRemainingSeconds, out.retryAfterSeconds)) }
    }
    return if (out.ok) {
      true to out.message.ifBlank { "Đã gửi mã OTP 6 số về Gmail." }
    } else {
      false to out.error.ifBlank { "Không thể gửi mã OTP." }
    }
  }

  suspend fun verifyForgotOtp(email: String, otp: String): Pair<Boolean, String> {
    val cleanEmail = email.trim()
    val cleanOtp = otp.trim()
    if (!isValidEmail(cleanEmail)) return false to "Email không hợp lệ."
    if (!isValidSixDigitOtp(cleanOtp)) return false to "Mã OTP phải gồm đúng 6 chữ số."
    val out = dataRepository.layer2VerifyOtp(cleanEmail, cleanOtp, "forgot_password")
    return if (out.ok) {
      true to out.message.ifBlank { "Xác thực mã OTP thành công." }
    } else {
      false to out.error.ifBlank { "Mã OTP không đúng hoặc đã hết hạn." }
    }
  }

  suspend fun resetForgotPassword(
    email: String,
    otp: String,
    newPassword: String,
    confirmPassword: String,
  ): Pair<Boolean, String> {
    val cleanEmail = email.trim()
    val cleanOtp = otp.trim()
    if (!isValidEmail(cleanEmail)) return false to "Email không hợp lệ."
    if (!isValidSixDigitOtp(cleanOtp)) return false to "Mã OTP phải gồm đúng 6 chữ số."
    if (newPassword.length < 6) return false to "Mật khẩu mới phải có ít nhất 6 ký tự."
    if (newPassword != confirmPassword) return false to "Mật khẩu xác nhận không khớp."
    val out = dataRepository.forgotPasswordReset(cleanEmail, cleanOtp, newPassword, confirmPassword)
    return if (out.ok) {
      true to out.message.ifBlank { "Đặt lại mật khẩu thành công!" }
    } else {
      false to out.error.ifBlank { "Không thể đặt lại mật khẩu." }
    }
  }

  fun logout() {
    authGeneration.incrementAndGet()
    val storage = dataRepository.getSessionStorage()
    val capturedToken = storage?.getSessionToken().orEmpty()
    val capturedCookies = storage?.getCookiesMap().orEmpty()
    realtimeClient.stop()
    dataRepository.clearLocalSession()
    resetToLoginGate(statusMessage = "Đã đăng xuất tài khoản.")
    viewModelScope.launch {
      runCatching { dataRepository.logoutRemote(capturedToken, capturedCookies) }
    }
  }

  // ---------------------------------------------------------------------------
  // Members, Allowlist & Owner PIN (Tier 1)
  // ---------------------------------------------------------------------------

  fun refreshAuthOverview() {
    viewModelScope.launch {
      val overview = dataRepository.getAuthOverview()
      val allowlist = if (overview.ok && overview.allowlist.isNotEmpty()) {
        overview.allowlist
      } else {
        dataRepository.getFamilyEmails()
      }
      _appState.update {
        it.copy(
          memberOverviewList = if (overview.ok) overview.accounts else it.memberOverviewList,
          familyAllowlist = allowlist.ifEmpty { it.familyAllowlist },
        )
      }
    }
  }

  fun addFamilyEmail(
    targetEmail: String,
    targetTier: Int = 2,
    onSuccess: () -> Unit = {},
  ) {
    val cleanEmail = targetEmail.trim()
    if (!isValidEmail(cleanEmail)) {
      _appState.update {
        it.copy(allowlistStatusMessage = "Email không hợp lệ.", allowlistStatusIsError = true)
      }
      return
    }
    val safeTier = if (targetTier == 3) 3 else 2
    viewModelScope.launch {
      val out = dataRepository.addFamilyEmail(cleanEmail, safeTier)
      if (out.ok) {
        _appState.update {
          it.copy(
            allowlistStatusMessage = out.message.ifBlank { "Đã thêm thành viên (Cấp $safeTier): $cleanEmail" },
            allowlistStatusIsError = false,
            historyLogs = prependLog(it.historyLogs, "Thêm email gia đình: $cleanEmail (Cấp $safeTier)"),
          )
        }
        withContext(Dispatchers.Main.immediate) {
          onSuccess()
        }
        refreshAuthOverview()
      } else {
        _appState.update {
          it.copy(
            allowlistStatusMessage = out.error.ifBlank { "Không thể thêm email thành viên." },
            allowlistStatusIsError = true,
          )
        }
      }
    }
  }

  fun toggleMemberLinkPermission(userId: String, allowed: Boolean) {
    viewModelScope.launch {
      val out = dataRepository.setMemberLinkPermission(userId, allowed)
      handleMutationOutcome(
        outcome = out,
        successFallback = if (allowed) "Đã cấp quyền quản trị liên kết." else "Đã thu hồi quyền liên kết.",
        errorFallback = "Không thể cập nhật quyền thành viên.",
        onDone = { refreshAuthOverview() },
      )
    }
  }

  fun voicePermissionCommand(
    spokenText: String,
    targetIdentifier: String? = null,
    enablePermission: Boolean? = null,
  ) {
    viewModelScope.launch {
      val out = dataRepository.voicePermissionCommand(spokenText, targetIdentifier, enablePermission)
      if (out.ok) {
        emitFeedback(out.message.ifBlank { "Đã cập nhật quyền thành viên." }, isError = false)
        refreshAuthOverview()
      } else {
        emitFeedback(out.error.ifBlank { "Không thực hiện được lệnh phân quyền." }, isError = true)
      }
    }
  }

  fun refreshOwnerPinStatus() {
    viewModelScope.launch { refreshOwnerPinStatusInternal() }
  }

  private suspend fun refreshOwnerPinStatusInternal() {
    val out = dataRepository.getOwnerPinStatus()
    if (out.ok) {
      _appState.update { it.copy(ownerPinSet = out.pinSet, needsPinSetup = out.needsPinSetup) }
    }
  }

  suspend fun forgotOwnerPin(email: String = ""): Pair<Boolean, String> {
    val out = dataRepository.forgotOwnerPin(email)
    if (!out.ok && out.retryAfterSeconds > 0) {
      _appState.update { it.copy(rateLimitRemainingSeconds = maxOf(it.rateLimitRemainingSeconds, out.retryAfterSeconds)) }
    }
    return if (out.ok) {
      true to out.message.ifBlank { "Đã gửi OTP đặt lại mã PIN tới Gmail Chủ nhà." }
    } else {
      false to out.error.ifBlank { "Không gửi được OTP đặt lại mã PIN." }
    }
  }

  suspend fun resetOwnerPin(otpCode: String, pin: String, pinConfirm: String): Pair<Boolean, String> {
    if (!isValidSixDigitOtp(otpCode)) return false to "Mã OTP phải gồm đúng 6 chữ số."
    if (!isValidFourDigitPin(pin)) return false to "Mã PIN phải gồm đúng 4 chữ số."
    if (pin != pinConfirm) return false to "Mã PIN xác nhận không khớp."
    val out = dataRepository.resetOwnerPin(otpCode, pin, pinConfirm)
    if (out.ok) {
      refreshOwnerPinStatusInternal()
      return true to out.message.ifBlank { "Đã đặt lại mã PIN Chủ nhà." }
    }
    return false to out.error.ifBlank { "Không đặt lại được mã PIN." }
  }

  // ---------------------------------------------------------------------------
  // Guest Invites & QR Redeem
  // ---------------------------------------------------------------------------

  fun createGuestInvite(
    tier: Int,
    durationCode: String,
    pin: String,
    guestName: String = "",
    pinConfirm: String? = null,
  ) {
    val st = _appState.value
    if (!st.isAuthenticated || st.selectedTier != 1) {
      _appState.update {
        it.copy(guestInviteStatus = "Chỉ Chủ nhà Cấp 1 mới có quyền tạo lời mời.", guestInviteIsError = true)
      }
      return
    }
    val safeTier = if (tier == 2) 2 else 3
    if (durationCode !in VALID_INVITE_DURATION_CODES) {
      _appState.update {
        it.copy(guestInviteStatus = "Thời hạn mã mời không hợp lệ.", guestInviteIsError = true)
      }
      return
    }
    if (!isValidFourDigitPin(pin)) {
      _appState.update {
        it.copy(guestInviteStatus = "Mã PIN Chủ nhà phải gồm đúng 4 chữ số.", guestInviteIsError = true)
      }
      return
    }
    if (st.needsPinSetup && (pinConfirm.isNullOrBlank() || pinConfirm.trim() != pin.trim())) {
      _appState.update {
        it.copy(guestInviteStatus = "Mã PIN xác nhận lần đầu không khớp.", guestInviteIsError = true)
      }
      return
    }
    _appState.update { it.copy(guestInviteStatus = "Đang tạo mã mời QR...", guestInviteIsError = false) }
    viewModelScope.launch {
      val out = dataRepository.createGuestInvite(
        tier = safeTier,
        durationCode = durationCode,
        pin = pin.trim(),
        guestName = guestName.trim(),
        pinConfirm = pinConfirm?.takeIf { it.isNotBlank() }?.trim(),
      )
      if (out.ok && out.invite != null) {
        _appState.update {
          it.copy(
            latestCreatedInvite = out.invite,
            ownerPinSet = true,
            needsPinSetup = false,
            guestInviteIsError = false,
            guestInviteStatus = "Đã tạo lời mời Cấp $safeTier (${out.invite.durationLabel}).",
            historyLogs = prependLog(it.historyLogs, "Tạo mã mời QR Cấp $safeTier (${out.invite.durationLabel})"),
          )
        }
        refreshGuestInvitesInternal()
      } else {
        _appState.update {
          it.copy(
            needsPinSetup = it.needsPinSetup || out.needsPinSetup,
            guestInviteIsError = true,
            guestInviteStatus = out.error.ifBlank { "Không tạo được mã mời QR." },
          )
        }
      }
    }
  }

  fun refreshGuestInvites() {
    viewModelScope.launch { refreshGuestInvitesInternal() }
  }

  private suspend fun refreshGuestInvitesInternal() {
    val out = dataRepository.listGuestInvites()
    if (out.ok) {
      _appState.update { it.copy(guestInvites = out.invites) }
    }
  }

  fun revokeGuestInvite(inviteId: String) {
    viewModelScope.launch {
      val out = dataRepository.revokeGuestInvite(inviteId)
      if (out.ok) {
        _appState.update {
          it.copy(
            guestInviteStatus = "Đã thu hồi mã mời.",
            guestInviteIsError = false,
            latestCreatedInvite = if (it.latestCreatedInvite?.inviteId == inviteId) null else it.latestCreatedInvite,
          )
        }
        refreshGuestInvitesInternal()
      } else {
        _appState.update {
          it.copy(
            guestInviteStatus = out.error.ifBlank { "Không thể thu hồi mã mời." },
            guestInviteIsError = true,
          )
        }
      }
    }
  }

  suspend fun validateGuestInvite(rawCode: String): GuestValidateOutcome {
    val token = extractInviteToken(rawCode)
    if (token.isBlank()) {
      return GuestValidateOutcome(ok = false, valid = false, error = "Mã QR không hợp lệ.")
    }
    return dataRepository.validateGuestInvite(token)
  }

  fun redeemGuestInvite(rawCode: String) {
    val gen = authGeneration.incrementAndGet()
    val token = extractInviteToken(rawCode)
    if (token.isBlank()) {
      _appState.update {
        it.copy(
          authErrorMessage = "Mã QR mời khách không hợp lệ.",
          authStatusMessage = "Mã QR mời khách không hợp lệ.",
        )
      }
      emitFeedback("Mã QR mời khách không hợp lệ.", isError = true)
      return
    }
    _appState.update {
      it.copy(
        isAuthBusy = true,
        authErrorMessage = "",
        authStatusMessage = "Đang xác thực mã mời QR...",
      )
    }
    viewModelScope.launch {
      val out = dataRepository.redeemGuestInvite(token)
      if (gen != authGeneration.get()) return@launch
      if (out.ok && out.sessionToken.isNotBlank()) {
        if (out.tier !in 1..3) {
          dataRepository.clearLocalSession()
          realtimeClient.stop()
          val err = "Quyền truy cập mã mời không hợp lệ."
          resetToLoginGate(statusMessage = err, errorMessage = err)
          emitFeedback(err, isError = true)
          return@launch
        }
        val roleOut = dataRepository.getSessionRole()
        if (gen != authGeneration.get()) return@launch
        if (roleOut.isUnauthorized) {
          handleApiUnauthorized()
          emitFeedback("Phiên mã mời không hợp lệ hoặc đã hết hạn.", isError = true)
          return@launch
        }
        val finalTier = when {
          roleOut.ok && roleOut.authenticated && roleOut.tier in 1..3 -> roleOut.tier
          roleOut.isNetworkError && out.tier in 1..3 -> out.tier
          else -> 0
        }
        if (finalTier !in 1..3 || !dataRepository.hasActiveSessionToken()) {
          dataRepository.clearLocalSession()
          realtimeClient.stop()
          val err = roleOut.error.ifBlank { "Không xác minh được quyền phiên QR từ máy chủ." }
          resetToLoginGate(statusMessage = err, errorMessage = err)
          emitFeedback(err, isError = true)
          return@launch
        }
        val displayName = out.displayName.ifBlank {
          roleOut.displayName.ifBlank {
            out.guestName.ifBlank { if (finalTier == 2) "Gia đình (QR)" else "Khách mời (QR)" }
          }
        }
        realtimeClient.stop()
        _appState.update {
          it.copy(
            isAuthBusy = false,
            isAuthenticated = true,
            currentUserId = "",
            currentUserEmail = "",
            maskedEmail = "",
            ownerPinSet = false,
            needsPinSetup = false,
            guestInvites = emptyList(),
            latestCreatedInvite = null,
            memberOverviewList = emptyList(),
            familyAllowlist = emptyList(),
            logsDashboard = null,
            allowedDeviceIds = emptyList(),
            pendingOtpEmail = "",
            otpCooldownSeconds = 0,
            rateLimitRemainingSeconds = 0,
            lastRevisionSeq = 0L,
            selectedTier = finalTier,
            roleLabel = roleLabelForTier(finalTier),
            activeSpeakerName = displayName,
            authStepDone = 2,
            sessionExpiresAt = out.expiresAt,
            sessionTtlRemainingSec = out.ttlRemainingSec,
            authErrorMessage = "",
            authStatusMessage = "Đã kích hoạt phiên QR (Cấp $finalTier).",
            historyLogs = prependLog(it.historyLogs, "Đổi mã QR mời thành công (Cấp $finalTier)"),
          )
        }
        _qrRedeemSuccessEvents.tryEmit(Unit)
        emitFeedback("Đã kích hoạt phiên truy cập (Cấp $finalTier).", isError = false)
        syncStateAndStartRealtime(gen)
      } else {
        val err = out.error.ifBlank { "Mã mời không hợp lệ hoặc đã hết hạn." }
        _appState.update {
          it.copy(
            isAuthBusy = false,
            authErrorMessage = err,
            authStatusMessage = err,
            historyLogs = prependLog(it.historyLogs, "Đổi mã QR thất bại: $err"),
          )
        }
        emitFeedback(err, isError = true)
      }
    }
  }

  // ---------------------------------------------------------------------------
  // House Mode, Server Mode (RBAC) & Simulated Sensors
  // ---------------------------------------------------------------------------

  fun setHouseMode(mode: HouseMode) {
    val st = _appState.value
    if (!st.isAuthenticated || st.selectedTier !in 1..2) {
      emitFeedback("Khách Cấp 3 không có quyền đổi chế độ nhà.", isError = true)
      return
    }
    viewModelScope.launch {
      val out = dataRepository.setHouseMode(mode)
      if (out.ok) {
        _appState.update { it.copy(houseMode = mode) }
        if (out.snapshot != null) {
          applyParsedSnapshot(out.snapshot, "HOUSE_MODE")
        }
        emitFeedback("Đã chuyển chế độ nhà: ${mode.labelVi}", isError = false)
      } else {
        emitFeedback(out.error.ifBlank { "Không đổi được chế độ nhà." }, isError = true)
      }
    }
  }

  fun toggleServerMode() {
    val st = _appState.value
    if (!st.isAuthenticated || st.selectedTier != 1) {
      emitFeedback("Chỉ Chủ nhà Cấp 1 mới được phép chuyển chế độ máy chủ.", isError = true)
      return
    }
    val nextOnline = !st.isOnlineMode
    viewModelScope.launch {
      val out = dataRepository.setServerMode(nextOnline)
      if (out.ok) {
        _appState.update { it.copy(isOnlineMode = nextOnline) }
        emitFeedback(
          if (nextOnline) "Đã bật chế độ máy chủ trực tuyến." else "Đã chuyển sang chế độ ngoại tuyến LAN.",
          isError = false,
        )
        if (nextOnline) startRealtime() else stopRealtime()
      } else {
        // Không bao giờ flip isOnlineMode khi server từ chối (401/403/lỗi)
        emitFeedback(out.error.ifBlank { "Máy chủ từ chối đổi chế độ kết nối." }, isError = true)
      }
    }
  }

  fun updateSimulatedSensors(
    tempC: Double? = null,
    humidityPct: Double? = null,
    soilPct: Double? = null,
    soundDetected: Boolean? = null,
  ) {
    viewModelScope.launch {
      if (tempC != null && humidityPct != null) {
        val out = dataRepository.updateSensorDht11(tempC, humidityPct)
        out.snapshot?.let { applyParsedSnapshot(it, "SENSOR") }
      }
      if (soilPct != null) {
        val out = dataRepository.updateSensorSoil(soilPct)
        out.snapshot?.let { applyParsedSnapshot(it, "SENSOR") }
      }
      if (soundDetected != null) {
        val out = dataRepository.updateSensorSound(soundDetected)
        out.snapshot?.let { applyParsedSnapshot(it, "SENSOR") }
      }
    }
  }

  // ---------------------------------------------------------------------------
  // Automation & 2-Step Confirmation (NEVER auto-confirm!)
  // ---------------------------------------------------------------------------

  fun confirmPendingAction(confirmed: Boolean) {
    val pending = _appState.value.pendingConfirmation ?: return
    _appState.update {
      it.copy(pendingConfirmation = null, pendingConfirmationRemainingSeconds = 0)
    }
    viewModelScope.launch {
      val out = dataRepository.confirmAutomation(pending.token, confirmed)
      if (out.snapshot != null) {
        applyParsedSnapshot(out.snapshot, "CONFIRM")
      } else if (confirmed && out.ok) {
        val stOut = dataRepository.fetchState()
        if (stOut.ok && stOut.snapshot != null) {
          applyParsedSnapshot(stOut.snapshot, "CONFIRM")
        }
      }
      if (confirmed) {
        val msg = out.message.ifBlank { if (out.ok) "Đã xác nhận thực hiện thao tác." else out.error.ifBlank { "Không thể xác nhận thao tác." } }
        emitFeedback(msg, isError = !out.ok)
        if (out.ok && _appState.value.selectedTier == 1) {
          refreshAuthOverview()
        }
      } else {
        emitFeedback(out.message.ifBlank { "Đã hủy thao tác chờ xác nhận." }, isError = false)
      }
    }
  }

  fun createTimer(
    deviceId: String,
    action: String,
    hours: Double = 0.0,
    minutes: Double = 0.0,
    seconds: Double = 0.0,
    repeat: String = "once",
  ) {
    viewModelScope.launch {
      val out = dataRepository.createTimer(deviceId, action, hours, minutes, seconds, repeat)
      handleMutationOutcome(out, "Đã tạo hẹn giờ đếm ngược.", "Không thể tạo hẹn giờ.")
    }
  }

  fun updateTimer(timerId: String, patchBody: Map<String, Any?>) {
    viewModelScope.launch {
      val out = dataRepository.updateTimer(timerId, patchBody)
      handleMutationOutcome(out, "Đã cập nhật hẹn giờ.", "Không thể cập nhật hẹn giờ.")
    }
  }

  fun deleteTimer(timerId: String) {
    viewModelScope.launch {
      val out = dataRepository.deleteTimer(timerId)
      handleMutationOutcome(out, "Đã xóa hẹn giờ.", "Không thể xóa hẹn giờ.")
    }
  }

  fun createMobileSchedule(deviceId: String, action: String, seconds: Int) {
    viewModelScope.launch {
      val out = dataRepository.createMobileSchedule(deviceId, action, seconds)
      handleMutationOutcome(out, "Đã tạo hẹn giờ nhanh (${seconds}s).", "Không thể tạo hẹn giờ nhanh.")
    }
  }

  fun createSchedule(
    deviceId: String,
    action: String,
    timeHhmm: String,
    scheduleType: String = "once",
    weekdays: List<Int> = emptyList(),
    runDateVn: String = "",
    label: String = "",
  ) {
    viewModelScope.launch {
      val out = dataRepository.createSchedule(
        deviceId = deviceId,
        action = action,
        timeHhmm = timeHhmm,
        scheduleType = scheduleType,
        weekdays = weekdays,
        runDateVn = runDateVn,
        label = label,
      )
      handleMutationOutcome(out, "Đã lưu lịch lúc $timeHhmm.", "Không thể tạo lịch theo giờ.")
    }
  }

  fun updateSchedule(scheduleId: String, patchBody: Map<String, Any?>) {
    viewModelScope.launch {
      val out = dataRepository.updateSchedule(scheduleId, patchBody)
      handleMutationOutcome(out, "Đã cập nhật lịch trình.", "Không thể cập nhật lịch trình.")
    }
  }

  fun deleteSchedule(scheduleId: String) {
    viewModelScope.launch {
      val out = dataRepository.deleteSchedule(scheduleId)
      handleMutationOutcome(out, "Đã xóa lịch trình.", "Không thể xóa lịch trình.")
    }
  }

  fun createSimpleRule(
    whenDeviceId: String,
    whenState: String,
    thenDeviceId: String,
    thenAction: String,
    elseDeviceId: String = "",
    elseAction: String = "",
    delaySeconds: Double = 0.0,
    label: String = "",
  ) {
    viewModelScope.launch {
      val out = dataRepository.createSimpleRule(
        whenDeviceId = whenDeviceId,
        whenState = whenState,
        thenDeviceId = thenDeviceId,
        thenAction = thenAction,
        elseDeviceId = elseDeviceId,
        elseAction = elseAction,
        delaySeconds = delaySeconds,
        label = label,
      )
      handleMutationOutcome(out, "Đã tạo luật liên kết thiết bị.", "Không thể tạo luật liên kết.")
    }
  }

  fun createCompoundRule(rule: CompoundRuleItem) {
    viewModelScope.launch {
      val out = dataRepository.createCompoundRule(rule)
      handleMutationOutcome(out, "Đã tạo luật điều kiện phức hợp.", "Không thể tạo luật điều kiện.")
    }
  }

  fun updateRule(ruleId: String, patchBody: Map<String, Any?>, isCompound: Boolean = false) {
    viewModelScope.launch {
      val out = dataRepository.updateRule(ruleId, patchBody, isCompound)
      handleMutationOutcome(out, "Đã cập nhật luật tự động.", "Không thể cập nhật luật.")
    }
  }

  fun deleteRule(ruleId: String, isCompound: Boolean = false) {
    viewModelScope.launch {
      val out = dataRepository.deleteRule(ruleId, isCompound)
      handleMutationOutcome(out, "Đã xóa luật tự động.", "Không thể xóa luật.")
    }
  }

  fun createScene(phrase: String, steps: List<CustomSceneStep>) {
    viewModelScope.launch {
      val out = dataRepository.createScene(phrase, steps)
      handleMutationOutcome(out, "Đã lưu ngữ cảnh '$phrase'.", "Không thể tạo ngữ cảnh.")
    }
  }

  fun updateScene(sceneId: String, phrase: String, steps: List<CustomSceneStep>, enabled: Boolean = true) {
    viewModelScope.launch {
      val out = dataRepository.updateScene(sceneId, phrase, steps, enabled)
      handleMutationOutcome(out, "Đã cập nhật ngữ cảnh.", "Không thể cập nhật ngữ cảnh.")
    }
  }

  fun deleteScene(sceneId: String) {
    viewModelScope.launch {
      val out = dataRepository.deleteScene(sceneId)
      handleMutationOutcome(out, "Đã xóa ngữ cảnh.", "Không thể xóa ngữ cảnh.")
    }
  }

  fun runScene(sceneId: String) {
    viewModelScope.launch {
      val out = dataRepository.runScene(sceneId)
      handleVoiceOutcome(out, spokenText = "", fallbackReply = "Đã chạy ngữ cảnh.")
    }
  }

  fun resetAutomation(scope: String, clearAllUsers: Boolean = false) {
    val st = _appState.value
    if ((scope == "devices" || scope == "factory" || clearAllUsers) && st.selectedTier != 1) {
      emitFeedback("Chỉ Chủ nhà Cấp 1 mới có quyền đặt lại toàn bộ thiết bị/hệ thống.", isError = true)
      return
    }
    viewModelScope.launch {
      val out = dataRepository.resetAutomation(scope, clearAllUsers)
      handleMutationOutcome(out, "Đã đặt lại tự động hóa ($scope).", "Không thể đặt lại tự động hóa.")
    }
  }

  private suspend fun handleMutationOutcome(
    outcome: MutationOutcome,
    successFallback: String,
    errorFallback: String,
    onDone: (() -> Unit)? = null,
  ) {
    if (outcome.requiresConfirmation && outcome.pendingConfirmation != null) {
      val pending = outcome.pendingConfirmation
      val remSec = ((pending.expiresAtMs - nowMsProvider() + 999L) / 1000L).toInt().coerceIn(1, 20)
      _appState.update {
        it.copy(
          pendingConfirmation = pending,
          pendingConfirmationRemainingSeconds = remSec,
          automationStatusMessage = pending.summary,
          automationStatusIsError = false,
        )
      }
      return
    }
    if (outcome.snapshot != null) {
      applyParsedSnapshot(outcome.snapshot, "MUTATION")
    } else if (outcome.ok) {
      val stOut = dataRepository.fetchState()
      if (stOut.ok && stOut.snapshot != null) {
        applyParsedSnapshot(stOut.snapshot, "MUTATION")
      }
    }
    if (outcome.ok && !outcome.rbacBlocked) {
      val msg = outcome.message.ifBlank { successFallback }
      emitFeedback(msg, isError = false)
      onDone?.invoke()
    } else {
      val err = outcome.error.ifBlank { outcome.message.ifBlank { errorFallback } }
      emitFeedback(err, isError = true)
    }
  }

  // ---------------------------------------------------------------------------
  // Voice & Text Commands + Aoede 24kHz
  // ---------------------------------------------------------------------------

  fun setSpeakingReplyEnabled(enabled: Boolean) {
    _appState.update { it.copy(isSpeakingReplyEnabled = enabled) }
  }

  fun clearAutomationStatus() {
    _appState.update { it.copy(automationStatusMessage = "", automationStatusIsError = false) }
  }

  fun sendTextCommand(text: String) {
    val clean = text.trim()
    if (clean.isEmpty()) return
    val st = _appState.value

    if (st.isOfflineLanMode) {
      sendDirectBoardOfflineCommand(clean)
      return
    }
    if (!st.isAuthenticated || st.selectedTier <= 0) {
      val rej = "Vui lòng đăng nhập trước khi điều khiển thiết bị."
      _appState.update { it.copy(lastVoiceTranscript = clean, lastVoiceReply = rej) }
      emitVoiceFeedback(rej, "", isOfflineFallback = true)
      return
    }

    _appState.update {
      it.copy(
        isVoiceBusy = true,
        lastVoiceTranscript = clean,
        lastVoiceReply = "Đang xử lý...",
        historyLogs = prependLog(it.historyLogs, "Lệnh văn bản: $clean"),
      )
    }
    viewModelScope.launch {
      val out = dataRepository.sendTextCommand(clean)
      if (out.isNetworkError) {
        _appState.update { it.copy(isVoiceBusy = false, serverSynced = false) }
        sendDirectBoardOfflineCommand(clean)
        return@launch
      }
      handleVoiceOutcome(out, spokenText = clean, fallbackReply = "Đã nhận lệnh: “$clean”.")
    }
  }

  fun sendVoiceCommand(pcm16kB64: String, text: String = "", sampleRate: Int = 16000) {
    val cleanText = text.trim()
    val st = _appState.value
    if (st.isOfflineLanMode && cleanText.isNotEmpty()) {
      sendDirectBoardOfflineCommand(cleanText)
      return
    }
    if (!st.isAuthenticated || st.selectedTier <= 0) {
      val rej = "Vui lòng đăng nhập trước khi ra lệnh giọng nói."
      _appState.update { it.copy(lastVoiceReply = rej) }
      emitVoiceFeedback(rej, "", isOfflineFallback = true)
      return
    }
    _appState.update {
      it.copy(
        isVoiceBusy = true,
        lastVoiceTranscript = cleanText.ifBlank { it.lastVoiceTranscript },
        lastVoiceReply = "Đang xử lý giọng nói...",
      )
    }
    viewModelScope.launch {
      val out = dataRepository.sendVoiceCommand(pcm16kB64 = pcm16kB64, text = cleanText, sampleRate = sampleRate)
      if (out.isNetworkError && cleanText.isNotEmpty()) {
        _appState.update { it.copy(isVoiceBusy = false, serverSynced = false) }
        sendDirectBoardOfflineCommand(cleanText)
        return@launch
      }
      handleVoiceOutcome(out, spokenText = cleanText, fallbackReply = "Đã nhận lệnh giọng nói.")
    }
  }

  suspend fun fetchAoedePhrase(phrase: String): AoedePhraseOutcome =
    dataRepository.fetchAoedePhrase(phrase)

  private suspend fun handleVoiceOutcome(
    outcome: VoiceCommandOutcome,
    spokenText: String,
    fallbackReply: String,
  ) {
    if (outcome.snapshot != null) {
      applyParsedSnapshot(outcome.snapshot, "VOICE")
    }
    val isEmptyTranscript = outcome.error.equals("empty_transcript", ignoreCase = true) ||
      outcome.reply.equals("empty_transcript", ignoreCase = true)
    val transcript = if (isEmptyTranscript) "" else outcome.transcript.ifBlank { spokenText }
    val reply = if (isEmptyTranscript) {
      "Chưa nghe rõ khẩu lệnh, vui lòng nói lại."
    } else {
      outcome.reply.ifBlank { outcome.error.ifBlank { fallbackReply } }
    }

    if (outcome.requiresConfirmation && outcome.pendingConfirmation != null) {
      val pending = outcome.pendingConfirmation
      val remSec = ((pending.expiresAtMs - nowMsProvider() + 999L) / 1000L).toInt().coerceIn(1, 20)
      _appState.update {
        it.copy(
          isVoiceBusy = false,
          lastVoiceTranscript = transcript,
          lastVoiceReply = reply,
          pendingConfirmation = pending,
          pendingConfirmationRemainingSeconds = remSec,
        )
      }
    } else {
      _appState.update {
        val conv = if (transcript.isNotBlank()) {
          (listOf(transcript to reply) + it.voiceConversation).take(12)
        } else {
          it.voiceConversation
        }
        it.copy(
          isVoiceBusy = false,
          lastVoiceTranscript = transcript,
          lastVoiceReply = reply,
          voiceConversation = conv,
        )
      }
    }

    if (!isEmptyTranscript &&
      _appState.value.isSpeakingReplyEnabled &&
      (outcome.pcm24kB64.isNotBlank() || reply.isNotBlank())
    ) {
      var pcm = outcome.pcm24kB64
      if (pcm.isBlank() && _appState.value.isOnlineMode && _appState.value.serverSynced) {
        val aoede = dataRepository.fetchAoedePhrase(reply)
        if (aoede.ok && aoede.pcm24kB64.isNotBlank()) {
          pcm = aoede.pcm24kB64
        }
      }
      emitVoiceFeedback(reply, pcm, isOfflineFallback = pcm.isBlank())
    }

    if (!outcome.ok && !outcome.requiresConfirmation) {
      emitFeedback(reply, isError = true)
    } else if (outcome.rbacBlocked) {
      emitFeedback(reply, isError = true)
    }
  }

  private fun sendDirectBoardOfflineCommand(cleanCmd: String) {
    val lower = cleanCmd.lowercase(Locale.getDefault())
    val doorOpenAttempt = isOfflineDoorOpenAttempt(lower)
    val doorRefusal = "Đang mất kết nối máy chủ, tuyệt đối không được phép mở cửa chính."
    val cleanHost = _appState.value.offlineLanHost
      .trim()
      .removePrefix("http://")
      .removePrefix("https://")
      .trimEnd('/')
      .ifBlank { InMemorySessionStorage.DEFAULT_OFFLINE_LAN_HOST }
    val lanUrls = buildList {
      add("http://$cleanHost/offline/cmd")
      if (cleanHost != "192.168.4.1") add("http://192.168.4.1/offline/cmd")
    }

    _appState.update {
      it.copy(
        isVoiceBusy = true,
        lastVoiceTranscript = cleanCmd,
        lastVoiceReply = "Đang gửi lệnh ngoại tuyến tới mạch ($cleanHost)...",
      )
    }

    viewModelScope.launch {
      val responseBody = withContext(Dispatchers.IO) {
        val payload = SimpleJson.stringify(mapOf("text" to cleanCmd))
        var body: String? = null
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
              body = BufferedReader(InputStreamReader(stream, Charsets.UTF_8)).use { it.readText() }
            }
            if (code in 200..299 || code == 400 || code == 403) break
          } catch (_: Exception) {
          } finally {
            runCatching { conn?.disconnect() }
          }
        }
        body
      }

      if (responseBody.isNullOrBlank()) {
        val msg = if (doorOpenAttempt) {
          doorRefusal
        } else {
          "Không thể kết nối máy chủ hoặc mạch ESP8266 qua mạng LAN ($cleanHost)."
        }
        _appState.update {
          val nextStates = LinkedHashMap(it.deviceStates).apply {
            if (doorOpenAttempt) put("main_door", false)
          }
          it.copy(
            isVoiceBusy = false,
            lastVoiceReply = msg,
            deviceStates = nextStates,
          )
        }
        emitVoiceFeedback(msg, "", isOfflineFallback = true)
        emitFeedback(msg, isError = true)
        return@launch
      }

      val parsed = runCatching { SimpleJson.parseObject(responseBody) }.getOrNull()
      if (parsed == null) {
        val err = if (doorOpenAttempt) doorRefusal else "Phản hồi ngoại tuyến từ mạch không hợp lệ."
        _appState.update { it.copy(isVoiceBusy = false, lastVoiceReply = err) }
        emitVoiceFeedback(err, "", isOfflineFallback = true)
        emitFeedback(err, isError = true)
        return@launch
      }

      val devicesObj = parsed.obj("devices")
      val ok = parsed.bool("ok", false)
      val refused = parsed.bool("refused", !ok)
      val replyVi = parsed.str("reply_vi")
        .ifBlank { parsed.str("exact_spoken_reply") }
        .ifBlank { parsed.str("reply") }
        .ifBlank {
          when {
            doorOpenAttempt -> doorRefusal
            ok && !refused -> "Đã thực hiện lệnh ở chế độ ngoại tuyến."
            else -> "Lệnh không được hỗ trợ ở chế độ ngoại tuyến."
          }
        }

      _appState.update { cur ->
        val nextStates = LinkedHashMap(cur.deviceStates)
        if (devicesObj != null) {
          for ((devKey, rawSt) in devicesObj) {
            if (nextStates.containsKey(devKey)) {
              val stUpper = rawSt?.toString()?.trim()?.uppercase(Locale.ROOT).orEmpty()
              val on = stUpper == "ON" || stUpper == "OPEN"
              // Addendum A3: Tuyệt đối không mở cửa chính ở chế độ ngoại tuyến
              nextStates[devKey] = if (devKey == "main_door") false else on
            }
          }
        }
        cur.copy(
          isVoiceBusy = false,
          deviceStates = nextStates,
          lastVoiceReply = replyVi,
          voiceConversation = (listOf(cleanCmd to replyVi) + cur.voiceConversation).take(12),
          historyLogs = prependLog(cur.historyLogs, "Ngoại tuyến LAN: $cleanCmd -> $replyVi"),
        )
      }
      emitVoiceFeedback(replyVi, "", isOfflineFallback = true)
      if (!ok || refused) emitFeedback(replyVi, isError = true)
    }
  }

  // ---------------------------------------------------------------------------
  // Logs, Knowledge Base, Manuals & Server Config
  // ---------------------------------------------------------------------------

  fun fetchLogsDashboard(category: String = "", query: String = "") {
    _appState.update { it.copy(isLogsLoading = true) }
    viewModelScope.launch {
      val dash = dataRepository.fetchLogsDashboard(category, query)
      _appState.update {
        it.copy(
          isLogsLoading = false,
          logsDashboard = dash ?: it.logsDashboard,
        )
      }
    }
  }

  fun addKnowledgeItem(topic: String, content: String, keywords: String = "", minTier: Int = 3) {
    viewModelScope.launch {
      val out = dataRepository.addKnowledgeItem(topic, content, keywords, minTier)
      if (out.ok) {
        emitFeedback(out.message.ifBlank { "Đã thêm tri thức mới." }, isError = false)
        fetchLogsDashboard()
      } else {
        emitFeedback(out.error.ifBlank { "Không thêm được tri thức." }, isError = true)
      }
    }
  }

  fun fetchManualV7Manifest() {
    viewModelScope.launch {
      val manifest = dataRepository.fetchManualV7Manifest()
      if (manifest != null) {
        _appState.update { it.copy(manualV7Manifest = manifest) }
      }
    }
  }

  fun saveServerUrlConfig(url: String, isCustom: Boolean) {
    val storage = dataRepository.getSessionStorage()
    if (isCustom && url.isNotBlank()) {
      storage?.setCustomServerUrl(url)
    } else {
      storage?.clearCustomServerUrl()
    }
    _appState.update { cur ->
      cur.copy(
        isCustomServerUrl = storage?.isCustomServerUrl() ?: false,
        configuredServerUrl = storage?.getConfiguredServerUrl().orEmpty(),
        activeBaseUrl = dataRepository.activeBaseUrl(),
        lastRevisionSeq = 0L,
        deviceControls = cur.deviceControls.mapValues { (_, c) ->
          c.copy(
            seq = 0L,
            lastConfirmedSeq = 0L,
            lastVersion = 0L,
            pendingCount = 0,
            lastPendingAtMs = 0L,
          )
        },
      )
    }
    if (_appState.value.isAuthenticated) {
      startRealtime()
      viewModelScope.launch {
        val snapOut = dataRepository.fetchState()
        if (snapOut.ok && snapOut.snapshot != null) {
          applyParsedSnapshot(snapOut.snapshot, "RECONFIG")
        }
      }
    }
  }

  fun saveOfflineLanHost(host: String) {
    val clean = host.trim().ifBlank { InMemorySessionStorage.DEFAULT_OFFLINE_LAN_HOST }
    dataRepository.getSessionStorage()?.setOfflineLanHost(clean)
    _appState.update { it.copy(offlineLanHost = clean) }
  }

  // ---------------------------------------------------------------------------
  // Internal Feedback Helpers
  // ---------------------------------------------------------------------------

  private fun emitFeedback(message: String, isError: Boolean) {
    _appState.update {
      it.copy(
        automationStatusMessage = message,
        automationStatusIsError = isError,
        historyLogs = prependLog(it.historyLogs, message),
      )
    }
    _snackbarEvents.tryEmit(SnackbarFeedbackEvent(message, isError))
  }

  private fun emitVoiceFeedback(text: String, pcm24kB64: String, isOfflineFallback: Boolean = false) {
    _appState.update {
      it.copy(
        lastVoiceReply = text.ifBlank { it.lastVoiceReply },
        lastAudioWasAoede = pcm24kB64.isNotBlank(),
      )
    }
    if (_appState.value.isSpeakingReplyEnabled && (text.isNotBlank() || pcm24kB64.isNotBlank())) {
      _voicePlaybackEvents.tryEmit(
        VoicePlaybackEvent(
          text = text,
          pcm24kB64 = pcm24kB64,
          isOfflineFallback = isOfflineFallback,
        )
      )
    }
  }

  private fun formatNowTime(): String =
    SimpleDateFormat("HH:mm:ss", Locale.getDefault()).format(Date(nowMsProvider()))

  private fun prependLog(existing: List<String>, entry: String): List<String> {
    val ts = formatNowTime()
    return (listOf("[$ts] $entry") + existing).take(30)
  }

  companion object {
    const val PENDING_HOLD_MS = 2500L
    const val DEBOUNCE_MS = 250L

    fun allowedIdsForTier(tier: Int): Set<String> = when (tier) {
      1 -> setOf("living_room_light", "bedroom_light", "speaker_amp", "main_door", "alarm_siren", "garden_pump")
      2 -> setOf("living_room_light", "bedroom_light", "garden_pump", "speaker_amp")
      3 -> setOf("living_room_light", "bedroom_light")
      else -> emptySet()
    }

    fun roleLabelForTier(tier: Int): String = when (tier) {
      1 -> "Chủ nhà"
      2 -> "Gia đình"
      3 -> "Khách"
      else -> "Chưa đăng nhập"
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
  }
}

class MainScreenViewModelFactory(
  private val appContext: Context,
) : ViewModelProvider.Factory {
  @Suppress("UNCHECKED_CAST")
  override fun <T : ViewModel> create(modelClass: Class<T>): T {
    if (modelClass.isAssignableFrom(MainScreenViewModel::class.java)) {
      return MainScreenViewModel(DefaultDataRepository.create(appContext)) as T
    }
    throw IllegalArgumentException("Unknown ViewModel class: ${modelClass.name}")
  }
}

sealed interface MainScreenUiState {
  object Loading : MainScreenUiState

  data class Error(val throwable: Throwable) : MainScreenUiState

  data class Success(
    val data: List<String>,
    val activeTimers: List<CountdownTimerItem> = emptyList(),
    val clockSchedules: List<ClockScheduleItem> = emptyList(),
    val automationRules: List<AutomationRuleItem> = emptyList(),
    val customScenes: List<CustomSceneItem> = emptyList(),
  ) : MainScreenUiState
}
