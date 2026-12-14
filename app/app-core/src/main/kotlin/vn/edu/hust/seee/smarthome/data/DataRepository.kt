package vn.edu.hust.seee.smarthome.data

import android.content.Context
import kotlin.math.ceil
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.flow
import vn.edu.hust.seee.smarthome.data.network.ApiResult
import vn.edu.hust.seee.smarthome.data.network.SmartHomeApiClient
import vn.edu.hust.seee.smarthome.data.storage.InMemorySessionStorage
import vn.edu.hust.seee.smarthome.data.storage.SessionPreferences
import vn.edu.hust.seee.smarthome.data.storage.SessionStorage
import vn.edu.hust.seee.smarthome.ui.main.models.AutomationSnapshotState
import vn.edu.hust.seee.smarthome.ui.main.models.CompoundRuleItem
import vn.edu.hust.seee.smarthome.ui.main.models.CustomSceneStep
import vn.edu.hust.seee.smarthome.ui.main.models.FamilyAllowlistItem
import vn.edu.hust.seee.smarthome.ui.main.models.GuestInviteItem
import vn.edu.hust.seee.smarthome.ui.main.models.HouseMode
import vn.edu.hust.seee.smarthome.ui.main.models.LogsDashboardState
import vn.edu.hust.seee.smarthome.ui.main.models.ManualV7Manifest
import vn.edu.hust.seee.smarthome.ui.main.models.MemberOverviewItem
import vn.edu.hust.seee.smarthome.ui.main.models.ParsedSnapshot
import vn.edu.hust.seee.smarthome.ui.main.models.PendingConfirmationState
import vn.edu.hust.seee.smarthome.ui.main.models.SimpleJson
import vn.edu.hust.seee.smarthome.ui.main.models.arr
import vn.edu.hust.seee.smarthome.ui.main.models.bool
import vn.edu.hust.seee.smarthome.ui.main.models.doubleVal
import vn.edu.hust.seee.smarthome.ui.main.models.intVal
import vn.edu.hust.seee.smarthome.ui.main.models.longVal
import vn.edu.hust.seee.smarthome.ui.main.models.obj
import vn.edu.hust.seee.smarthome.ui.main.models.parseGuestInviteMap
import vn.edu.hust.seee.smarthome.ui.main.models.parseLogsDashboardJson
import vn.edu.hust.seee.smarthome.ui.main.models.parseManualV7ManifestJson
import vn.edu.hust.seee.smarthome.ui.main.models.parseSnapshotMap
import vn.edu.hust.seee.smarthome.ui.main.models.serializeCompoundRule
import vn.edu.hust.seee.smarthome.ui.main.models.str

// =============================================================================
// REPOSITORY OUTCOME CONTRACTS
// =============================================================================

data class SessionRoleOutcome(
  val ok: Boolean,
  val authenticated: Boolean = false,
  val userId: String = "",
  val email: String = "",
  val displayName: String = "",
  val role: String = "UNKNOWN",
  val tier: Int = 0,
  val serverConnected: Boolean = true,
  val isUnauthorized: Boolean = false,
  val isNetworkError: Boolean = false,
  val error: String = "",
)

data class Layer1LoginOutcome(
  val ok: Boolean,
  val otpRequired: Boolean = false,
  val otpSent: Boolean = false,
  val cooldownSeconds: Int = 0,
  val sessionToken: String = "",
  val tier: Int = 0,
  val role: String = "UNKNOWN",
  val displayName: String = "",
  val email: String = "",
  val message: String = "",
  val error: String = "",
  val retryAfterSeconds: Int = 0,
  val isNetworkError: Boolean = false,
)

data class OtpSendOutcome(
  val ok: Boolean,
  val cooldownSeconds: Int = 60,
  val message: String = "",
  val error: String = "",
  val retryAfterSeconds: Int = 0,
  val isNetworkError: Boolean = false,
)

data class OtpVerifyOutcome(
  val ok: Boolean,
  val verifiedPurpose: String = "",
  val sessionToken: String = "",
  val tier: Int = 0,
  val role: String = "UNKNOWN",
  val displayName: String = "",
  val email: String = "",
  val message: String = "",
  val error: String = "",
  val retryAfterSeconds: Int = 0,
  val isNetworkError: Boolean = false,
)

data class RegisterOutcome(
  val ok: Boolean,
  val permissionActive: Boolean = false,
  val permissionStatus: String = "",
  val sessionToken: String = "",
  val message: String = "",
  val error: String = "",
  val isNetworkError: Boolean = false,
)

data class SimpleActionOutcome(
  val ok: Boolean,
  val message: String = "",
  val error: String = "",
  val retryAfterSeconds: Int = 0,
  val cooldownSeconds: Int = 0,
  val rbacBlocked: Boolean = false,
  val isNetworkError: Boolean = false,
)

data class OwnerPinStatusOutcome(
  val ok: Boolean,
  val pinSet: Boolean = false,
  val needsPinSetup: Boolean = false,
  val error: String = "",
  val isNetworkError: Boolean = false,
)

data class AuthOverviewOutcome(
  val ok: Boolean,
  val accounts: List<MemberOverviewItem> = emptyList(),
  val allowlist: List<FamilyAllowlistItem> = emptyList(),
  val error: String = "",
  val isNetworkError: Boolean = false,
)

data class GuestInviteCreateOutcome(
  val ok: Boolean,
  val invite: GuestInviteItem? = null,
  val needsPinSetup: Boolean = false,
  val error: String = "",
  val isNetworkError: Boolean = false,
)

data class GuestInviteListOutcome(
  val ok: Boolean,
  val invites: List<GuestInviteItem> = emptyList(),
  val error: String = "",
  val isNetworkError: Boolean = false,
)

data class GuestValidateOutcome(
  val ok: Boolean,
  val valid: Boolean = false,
  val reason: String = "",
  val invite: GuestInviteItem? = null,
  val error: String = "",
  val isNetworkError: Boolean = false,
)

data class GuestRedeemOutcome(
  val ok: Boolean,
  val sessionToken: String = "",
  val tier: Int = 3,
  val role: String = "CHILD_GUEST",
  val displayName: String = "",
  val guestName: String = "",
  val durationCode: String = "",
  val durationLabel: String = "",
  val expiresAt: Double = 0.0,
  val ttlRemainingSec: Long = 0L,
  val error: String = "",
  val isNetworkError: Boolean = false,
)

data class SnapshotOutcome(
  val ok: Boolean,
  val snapshot: ParsedSnapshot? = null,
  val isUnauthorized: Boolean = false,
  val isNetworkError: Boolean = false,
  val error: String = "",
)

data class DeviceControlOutcome(
  val ok: Boolean,
  val rbacBlocked: Boolean = false,
  val boardOffline: Boolean = false,
  val snapshot: ParsedSnapshot? = null,
  val reply: String = "",
  val error: String = "",
  val isNetworkError: Boolean = false,
)

data class MutationOutcome(
  val ok: Boolean,
  val requiresConfirmation: Boolean = false,
  val pendingConfirmation: PendingConfirmationState? = null,
  val rbacBlocked: Boolean = false,
  val conflictTier1: Boolean = false,
  val snapshot: ParsedSnapshot? = null,
  val message: String = "",
  val error: String = "",
  val isNetworkError: Boolean = false,
)

data class VoiceCommandOutcome(
  val ok: Boolean,
  val executed: Boolean = false,
  val requiresConfirmation: Boolean = false,
  val pendingConfirmation: PendingConfirmationState? = null,
  val rbacBlocked: Boolean = false,
  val reply: String = "",
  val transcript: String = "",
  val pcm24kB64: String = "",
  val sampleRate: Int = 24000,
  val snapshot: ParsedSnapshot? = null,
  val error: String = "",
  val isNetworkError: Boolean = false,
)

data class AoedePhraseOutcome(
  val ok: Boolean,
  val pcm24kB64: String = "",
  val sampleRate: Int = 24000,
  val error: String = "",
  val retryAfterSeconds: Int = 0,
  val isNetworkError: Boolean = false,
)

// =============================================================================
// REPOSITORY INTERFACE & IMPLEMENTATION
// =============================================================================

interface DataRepository {
  val data: Flow<List<String>>
  val automationSnapshot: Flow<AutomationSnapshotState>
    get() = flow { emit(AutomationSnapshotState()) }

  fun updateAutomationSnapshot(snapshot: AutomationSnapshotState) {}

  // Session & Server Configuration
  fun getSessionStorage(): SessionStorage? = null
  fun getApiClient(): SmartHomeApiClient? = null
  fun activeBaseUrl(): String = "http://127.0.0.1:8088"
  fun clientId(): String = "android_client"
  fun hasActiveSessionToken(): Boolean = getSessionStorage()?.getSessionToken()?.isNotBlank() == true
  fun clearLocalSession() {
    getSessionStorage()?.clearSession()
  }

  // Auth3
  suspend fun getSessionRole(): SessionRoleOutcome = SessionRoleOutcome(ok = false)
  suspend fun layer1Login(email: String, password: String): Layer1LoginOutcome = Layer1LoginOutcome(ok = false)
  suspend fun layer2SendOtp(email: String, purpose: String = "layer2_login"): OtpSendOutcome = OtpSendOutcome(ok = false)
  suspend fun layer2VerifyOtp(email: String, otpCode: String, purpose: String = "layer2_login"): OtpVerifyOutcome =
    OtpVerifyOutcome(ok = false)
  suspend fun registerOrSetPassword(
    email: String,
    displayName: String,
    password: String,
    confirmPassword: String,
    inviteToken: String = "",
  ): RegisterOutcome = RegisterOutcome(ok = false)
  suspend fun forgotPasswordSendOtp(email: String): OtpSendOutcome = OtpSendOutcome(ok = false)
  suspend fun forgotPasswordReset(
    email: String,
    otpCode: String,
    newPassword: String,
    confirmPassword: String,
  ): SimpleActionOutcome = SimpleActionOutcome(ok = false)
  suspend fun logout(): SimpleActionOutcome = SimpleActionOutcome(ok = true)
  suspend fun logoutRemote(
    sessionToken: String = "",
    cookies: Map<String, String> = emptyMap(),
  ): SimpleActionOutcome = logout()
  suspend fun getAuthOverview(): AuthOverviewOutcome = AuthOverviewOutcome(ok = false)
  suspend fun getFamilyEmails(): List<FamilyAllowlistItem> = emptyList()
  suspend fun addFamilyEmail(targetEmail: String, targetTier: Int): SimpleActionOutcome = SimpleActionOutcome(ok = false)
  suspend fun setMemberLinkPermission(
    userId: String,
    allowed: Boolean,
    confirmToken: String? = null,
  ): MutationOutcome = MutationOutcome(ok = false)
  suspend fun voicePermissionCommand(
    spokenText: String,
    targetIdentifier: String? = null,
    enablePermission: Boolean? = null,
  ): SimpleActionOutcome = SimpleActionOutcome(ok = false)
  suspend fun getOwnerPinStatus(): OwnerPinStatusOutcome = OwnerPinStatusOutcome(ok = false)
  suspend fun forgotOwnerPin(email: String = ""): OtpSendOutcome = OtpSendOutcome(ok = false)
  suspend fun resetOwnerPin(otpCode: String, pin: String, pinConfirm: String): SimpleActionOutcome =
    SimpleActionOutcome(ok = false)

  // Guest Invites
  suspend fun createGuestInvite(
    tier: Int,
    durationCode: String,
    pin: String,
    guestName: String = "",
    pinConfirm: String? = null,
  ): GuestInviteCreateOutcome = GuestInviteCreateOutcome(ok = false)
  suspend fun listGuestInvites(): GuestInviteListOutcome = GuestInviteListOutcome(ok = false)
  suspend fun revokeGuestInvite(inviteId: String): SimpleActionOutcome = SimpleActionOutcome(ok = false)
  suspend fun validateGuestInvite(token: String): GuestValidateOutcome = GuestValidateOutcome(ok = false)
  suspend fun redeemGuestInvite(token: String): GuestRedeemOutcome = GuestRedeemOutcome(ok = false)

  // State & Devices
  suspend fun fetchState(): SnapshotOutcome = SnapshotOutcome(ok = false)
  suspend fun controlDevice(
    deviceId: String,
    action: String,
    targetState: String,
    clientSeq: Long,
    clientTsMs: Long,
    requestId: String,
  ): DeviceControlOutcome = DeviceControlOutcome(ok = false)
  suspend fun getHouseMode(): HouseMode? = null
  suspend fun setHouseMode(mode: HouseMode): SnapshotOutcome = SnapshotOutcome(ok = false)
  suspend fun setServerMode(serverConnected: Boolean): SimpleActionOutcome = SimpleActionOutcome(ok = false)
  suspend fun updateSensorDht11(tempC: Double, humidityPct: Double): SnapshotOutcome = SnapshotOutcome(ok = false)
  suspend fun updateSensorSoil(soilMoisturePct: Double): SnapshotOutcome = SnapshotOutcome(ok = false)
  suspend fun updateSensorSound(soundDetected: Boolean): SnapshotOutcome = SnapshotOutcome(ok = false)

  // Automation & Confirmation
  suspend fun confirmAutomation(confirmToken: String, confirmed: Boolean): MutationOutcome = MutationOutcome(ok = false)
  suspend fun createTimer(
    deviceId: String,
    action: String,
    hours: Double = 0.0,
    minutes: Double = 0.0,
    seconds: Double = 0.0,
    repeat: String = "once",
    confirmToken: String? = null,
  ): MutationOutcome = MutationOutcome(ok = false)
  suspend fun updateTimer(timerId: String, patchBody: Map<String, Any?>): MutationOutcome = MutationOutcome(ok = false)
  suspend fun deleteTimer(timerId: String, confirmToken: String? = null): MutationOutcome = MutationOutcome(ok = false)
  suspend fun createMobileSchedule(deviceId: String, action: String, seconds: Int): MutationOutcome =
    MutationOutcome(ok = false)
  suspend fun createSchedule(
    deviceId: String,
    action: String,
    timeHhmm: String,
    scheduleType: String = "once",
    weekdays: List<Int> = emptyList(),
    runDateVn: String = "",
    label: String = "",
    confirmToken: String? = null,
  ): MutationOutcome = MutationOutcome(ok = false)
  suspend fun updateSchedule(scheduleId: String, patchBody: Map<String, Any?>): MutationOutcome =
    MutationOutcome(ok = false)
  suspend fun deleteSchedule(scheduleId: String, confirmToken: String? = null): MutationOutcome =
    MutationOutcome(ok = false)
  suspend fun createSimpleRule(
    whenDeviceId: String,
    whenState: String,
    thenDeviceId: String,
    thenAction: String,
    elseDeviceId: String = "",
    elseAction: String = "",
    delaySeconds: Double = 0.0,
    label: String = "",
    confirmToken: String? = null,
  ): MutationOutcome = MutationOutcome(ok = false)
  suspend fun createCompoundRule(rule: CompoundRuleItem, confirmToken: String? = null): MutationOutcome =
    MutationOutcome(ok = false)
  suspend fun updateRule(ruleId: String, patchBody: Map<String, Any?>, isCompound: Boolean = false): MutationOutcome =
    MutationOutcome(ok = false)
  suspend fun deleteRule(ruleId: String, isCompound: Boolean = false, confirmToken: String? = null): MutationOutcome =
    MutationOutcome(ok = false)
  suspend fun createScene(phrase: String, steps: List<CustomSceneStep>, confirmToken: String? = null): MutationOutcome =
    MutationOutcome(ok = false)
  suspend fun updateScene(
    sceneId: String,
    phrase: String,
    steps: List<CustomSceneStep>,
    enabled: Boolean = true,
    confirmToken: String? = null,
  ): MutationOutcome = MutationOutcome(ok = false)
  suspend fun deleteScene(sceneId: String, confirmToken: String? = null): MutationOutcome = MutationOutcome(ok = false)
  suspend fun runScene(sceneId: String): VoiceCommandOutcome = VoiceCommandOutcome(ok = false)
  suspend fun resetAutomation(
    scope: String,
    clearAllUsers: Boolean = false,
    confirmToken: String? = null,
  ): MutationOutcome = MutationOutcome(ok = false)

  // Voice & Aoede
  suspend fun sendTextCommand(text: String, confirmToken: String? = null): VoiceCommandOutcome =
    VoiceCommandOutcome(ok = false)
  suspend fun sendVoiceCommand(
    pcm16kB64: String,
    text: String = "",
    sampleRate: Int = 16000,
    confirmToken: String? = null,
  ): VoiceCommandOutcome = VoiceCommandOutcome(ok = false)
  suspend fun fetchAoedePhrase(phrase: String): AoedePhraseOutcome = AoedePhraseOutcome(ok = false)

  // Logs, Manuals & WS Ticket
  suspend fun fetchLogsDashboard(category: String = "", query: String = ""): LogsDashboardState? = null
  suspend fun addKnowledgeItem(topic: String, content: String, keywords: String = "", minTier: Int = 3): SimpleActionOutcome =
    SimpleActionOutcome(ok = false)
  suspend fun fetchManualV7Manifest(): ManualV7Manifest? = null
  suspend fun issueWsTicket(): String? = null
}

class DefaultDataRepository(
  private val sessionStorage: SessionStorage = InMemorySessionStorage(),
  private val apiClient: SmartHomeApiClient = SmartHomeApiClient(sessionStorage),
) : DataRepository {
  override val data: Flow<List<String>> = flow { emit(listOf("Android")) }

  private val _automationSnapshot = MutableStateFlow(AutomationSnapshotState())
  override val automationSnapshot: Flow<AutomationSnapshotState> = _automationSnapshot.asStateFlow()

  override fun updateAutomationSnapshot(snapshot: AutomationSnapshotState) {
    _automationSnapshot.value = snapshot
  }

  override fun getSessionStorage(): SessionStorage = sessionStorage

  override fun getApiClient(): SmartHomeApiClient = apiClient

  override fun activeBaseUrl(): String = apiClient.activeOrPrimaryBaseUrl()

  override fun clientId(): String = sessionStorage.getOrCreateClientId()

  override fun hasActiveSessionToken(): Boolean = sessionStorage.getSessionToken().isNotBlank()

  override fun clearLocalSession() {
    sessionStorage.clearSession()
  }

  // ---------------------------------------------------------------------------
  // Auth3
  // ---------------------------------------------------------------------------

  override suspend fun getSessionRole(): SessionRoleOutcome {
    val res = apiClient.getSessionRole()
    if (res.isNetworkError) {
      return SessionRoleOutcome(ok = false, isNetworkError = true, error = "Không kết nối được tới máy chủ")
    }
    if (res.isUnauthorized) {
      return SessionRoleOutcome(ok = false, isUnauthorized = true, error = res.errorMessage("Phiên đăng nhập hết hạn"))
    }
    val json = res.jsonObject() ?: return SessionRoleOutcome(ok = false, error = "Phản hồi không hợp lệ")
    val auth = json.bool("authenticated", false)
    return SessionRoleOutcome(
      ok = res.isOk && auth,
      authenticated = auth,
      userId = json.str("active_user_id"),
      email = json.str("email"),
      displayName = json.str("display_name"),
      role = json.str("role", "UNKNOWN"),
      tier = json.intVal("tier", 0),
      serverConnected = json.bool("server_connected", true),
      error = if (res.isOk) "" else res.errorMessage(),
    )
  }

  override suspend fun layer1Login(email: String, password: String): Layer1LoginOutcome {
    val res = apiClient.layer1Login(email, password)
    if (res.isNetworkError) {
      return Layer1LoginOutcome(ok = false, isNetworkError = true, error = "Không kết nối được tới máy chủ")
    }
    val json = res.jsonObject() ?: emptyMap()
    val ok = res.isOk && json.bool("ok", false)
    val otpRequired = json.bool("otp_required", false)
    val token = json.str("session_token")
    if (ok && !otpRequired && token.isNotBlank()) {
      sessionStorage.setSessionToken(token)
    }
    val accObj = json.obj("account")
    val sessObj = json.obj("session")
    return Layer1LoginOutcome(
      ok = ok,
      otpRequired = otpRequired,
      otpSent = json.bool("otp_sent", false),
      cooldownSeconds = json.intVal("cooldown_remaining_seconds", 60),
      sessionToken = token,
      tier = sessObj?.intVal("tier", 0) ?: accObj?.intVal("tier", 0) ?: json.intVal("tier", 0),
      role = sessObj?.str("role").orEmpty().ifBlank { accObj?.str("role").orEmpty().ifBlank { "UNKNOWN" } },
      displayName = sessObj?.str("display_name").orEmpty().ifBlank { accObj?.str("display_name").orEmpty() },
      email = accObj?.str("email").orEmpty().ifBlank { json.str("email", email.trim()) },
      message = json.str("message"),
      error = if (ok) "" else res.errorMessage("Đăng nhập thất bại"),
      retryAfterSeconds = res.retryAfterSeconds(),
    )
  }

  override suspend fun layer2SendOtp(email: String, purpose: String): OtpSendOutcome {
    val res = apiClient.layer2SendOtp(email, purpose)
    if (res.isNetworkError) {
      return OtpSendOutcome(ok = false, isNetworkError = true, error = "Không kết nối được tới máy chủ")
    }
    val json = res.jsonObject() ?: emptyMap()
    val ok = res.isOk && json.bool("ok", false)
    val retry = res.retryAfterSeconds()
    val cooldown = json.intVal("cooldown_remaining_seconds", if (retry > 0) retry else 60)
    return OtpSendOutcome(
      ok = ok,
      cooldownSeconds = cooldown,
      message = json.str("message"),
      error = if (ok) "" else res.errorMessage("Không gửi được mã OTP"),
      retryAfterSeconds = retry,
    )
  }

  override suspend fun layer2VerifyOtp(email: String, otpCode: String, purpose: String): OtpVerifyOutcome {
    val res = apiClient.layer2VerifyOtp(email, otpCode, purpose)
    if (res.isNetworkError) {
      return OtpVerifyOutcome(ok = false, isNetworkError = true, error = "Không kết nối được tới máy chủ")
    }
    val json = res.jsonObject() ?: emptyMap()
    val ok = res.isOk && json.bool("ok", false)
    val token = json.str("session_token")
    if (ok && token.isNotBlank()) {
      sessionStorage.setSessionToken(token)
    }
    val sessObj = json.obj("session")
    return OtpVerifyOutcome(
      ok = ok,
      verifiedPurpose = json.str("verified_purpose", purpose),
      sessionToken = token,
      tier = sessObj?.intVal("tier", 0) ?: json.intVal("tier", 0),
      role = sessObj?.str("role").orEmpty().ifBlank { json.str("role", "UNKNOWN") },
      displayName = sessObj?.str("display_name").orEmpty().ifBlank { json.str("display_name") },
      email = json.str("email", email.trim()),
      message = json.str("message"),
      error = if (ok) "" else res.errorMessage("Mã OTP không hợp lệ"),
      retryAfterSeconds = res.retryAfterSeconds(),
    )
  }

  override suspend fun registerOrSetPassword(
    email: String,
    displayName: String,
    password: String,
    confirmPassword: String,
    inviteToken: String,
  ): RegisterOutcome {
    val res = apiClient.registerOrSetPassword(email, displayName, password, confirmPassword, inviteToken)
    if (res.isNetworkError) {
      return RegisterOutcome(ok = false, isNetworkError = true, error = "Không kết nối được tới máy chủ")
    }
    val json = res.jsonObject() ?: emptyMap()
    val ok = res.isOk && json.bool("ok", false)
    val token = json.str("session_token")
    if (ok && token.isNotBlank()) {
      sessionStorage.setSessionToken(token)
    }
    return RegisterOutcome(
      ok = ok,
      permissionActive = json.bool("permission_active", false),
      permissionStatus = json.str("permission_status", ""),
      sessionToken = token,
      message = json.str("message"),
      error = if (ok) "" else res.errorMessage("Đăng ký thất bại"),
    )
  }

  override suspend fun forgotPasswordSendOtp(email: String): OtpSendOutcome {
    val res = apiClient.forgotPasswordSendOtp(email)
    if (res.isNetworkError) {
      return OtpSendOutcome(ok = false, isNetworkError = true, error = "Không kết nối được tới máy chủ")
    }
    val json = res.jsonObject() ?: emptyMap()
    val ok = res.isOk && json.bool("ok", false)
    val retry = res.retryAfterSeconds()
    return OtpSendOutcome(
      ok = ok,
      cooldownSeconds = json.intVal("cooldown_remaining_seconds", if (retry > 0) retry else 60),
      message = json.str("message"),
      error = if (ok) "" else res.errorMessage("Không gửi được OTP đặt lại mật khẩu"),
      retryAfterSeconds = retry,
    )
  }

  override suspend fun forgotPasswordReset(
    email: String,
    otpCode: String,
    newPassword: String,
    confirmPassword: String,
  ): SimpleActionOutcome {
    val res = apiClient.forgotPasswordReset(email, otpCode, newPassword, confirmPassword)
    return toSimpleOutcome(res, "Không đặt lại được mật khẩu")
  }

  override suspend fun logout(): SimpleActionOutcome {
    val tok = sessionStorage.getSessionToken()
    val cookies = sessionStorage.getCookiesMap()
    sessionStorage.clearSession()
    return logoutRemote(tok, cookies)
  }

  override suspend fun logoutRemote(
    sessionToken: String,
    cookies: Map<String, String>,
  ): SimpleActionOutcome {
    val headers = LinkedHashMap<String, String>()
    val cleanToken = sessionToken.trim()
    if (cleanToken.isNotEmpty()) {
      headers["X-Session-Token"] = cleanToken
    }
    if (cookies.isNotEmpty()) {
      headers["Cookie"] = cookies.entries.joinToString("; ") { "${it.key}=${it.value}" }
    }
    val res = runCatching { apiClient.logout(headers) }.getOrNull()
    return if (res == null || res.isNetworkError) {
      SimpleActionOutcome(ok = true, message = "Đã đăng xuất cục bộ")
    } else {
      toSimpleOutcome(res, "Đã đăng xuất")
    }
  }

  @Suppress("UNCHECKED_CAST")
  override suspend fun getAuthOverview(): AuthOverviewOutcome {
    val res = apiClient.getAuthOverview()
    if (res.isNetworkError) {
      return AuthOverviewOutcome(ok = false, isNetworkError = true, error = "Không kết nối được tới máy chủ")
    }
    val json = res.jsonObject() ?: return AuthOverviewOutcome(ok = false, error = res.errorMessage())
    val ok = res.isOk && json.bool("ok", true)
    if (!ok) {
      return AuthOverviewOutcome(ok = false, error = res.errorMessage())
    }
    val accounts = json.arr("accounts").mapNotNull { (it as? Map<String, Any?>)?.let(::parseMemberOverviewMap) }
    val rawAllowlist = json.arr("family_email_allowlist").ifEmpty { json.arr("family_allowlist") }
    val allowlist = rawAllowlist.mapNotNull { (it as? Map<String, Any?>)?.let(::parseFamilyAllowlistMap) }
    return AuthOverviewOutcome(ok = true, accounts = accounts, allowlist = allowlist)
  }

  @Suppress("UNCHECKED_CAST")
  override suspend fun getFamilyEmails(): List<FamilyAllowlistItem> {
    val res = apiClient.getFamilyEmails()
    if (!res.isOk) return emptyList()
    val json = res.jsonObject() ?: return emptyList()
    return json.arr("allowlist").mapNotNull { (it as? Map<String, Any?>)?.let(::parseFamilyAllowlistMap) }
  }

  override suspend fun addFamilyEmail(targetEmail: String, targetTier: Int): SimpleActionOutcome {
    val res = apiClient.addFamilyEmail(targetEmail, targetTier)
    return toSimpleOutcome(res, "Không thêm được email gia đình")
  }

  override suspend fun setMemberLinkPermission(
    userId: String,
    allowed: Boolean,
    confirmToken: String?,
  ): MutationOutcome {
    val res = apiClient.setMemberLinkPermission(userId, allowed, confirmToken)
    return toMutationOutcome(res, "Android App")
  }

  override suspend fun voicePermissionCommand(
    spokenText: String,
    targetIdentifier: String?,
    enablePermission: Boolean?,
  ): SimpleActionOutcome {
    val res = apiClient.voicePermissionCommand(spokenText, targetIdentifier, enablePermission)
    return toSimpleOutcome(res, "Không thực hiện được lệnh phân quyền")
  }

  override suspend fun getOwnerPinStatus(): OwnerPinStatusOutcome {
    val res = apiClient.getOwnerPinStatus()
    if (res.isNetworkError) {
      return OwnerPinStatusOutcome(ok = false, isNetworkError = true, error = "Không kết nối được tới máy chủ")
    }
    val json = res.jsonObject() ?: emptyMap()
    val pinSet = json.bool("pin_set", false)
    return OwnerPinStatusOutcome(
      ok = res.isOk,
      pinSet = pinSet,
      needsPinSetup = !pinSet,
      error = if (res.isOk) "" else res.errorMessage(),
    )
  }

  override suspend fun forgotOwnerPin(email: String): OtpSendOutcome {
    val res = apiClient.forgotOwnerPin(email)
    if (res.isNetworkError) {
      return OtpSendOutcome(ok = false, isNetworkError = true, error = "Không kết nối được tới máy chủ")
    }
    val json = res.jsonObject() ?: emptyMap()
    val ok = res.isOk && json.bool("ok", false)
    val retry = res.retryAfterSeconds()
    return OtpSendOutcome(
      ok = ok,
      cooldownSeconds = json.intVal("cooldown_remaining_seconds", if (retry > 0) retry else 60),
      message = json.str("message"),
      error = if (ok) "" else res.errorMessage("Không gửi được OTP đặt lại PIN"),
      retryAfterSeconds = retry,
    )
  }

  override suspend fun resetOwnerPin(otpCode: String, pin: String, pinConfirm: String): SimpleActionOutcome {
    val res = apiClient.resetOwnerPin(otpCode, pin, pinConfirm)
    return toSimpleOutcome(res, "Không đặt lại được PIN")
  }

  // ---------------------------------------------------------------------------
  // Guest Invites
  // ---------------------------------------------------------------------------

  override suspend fun createGuestInvite(
    tier: Int,
    durationCode: String,
    pin: String,
    guestName: String,
    pinConfirm: String?,
  ): GuestInviteCreateOutcome {
    val res = apiClient.createGuestInvite(tier, durationCode, pin, guestName, pinConfirm)
    if (res.isNetworkError) {
      return GuestInviteCreateOutcome(ok = false, isNetworkError = true, error = "Không kết nối được tới máy chủ")
    }
    val json = res.jsonObject() ?: emptyMap()
    val ok = res.isOk && json.bool("ok", false)
    val needsPinSetup = json.bool("needs_pin_setup", false)
    return GuestInviteCreateOutcome(
      ok = ok,
      invite = if (ok) parseGuestInviteMap(json) else null,
      needsPinSetup = needsPinSetup,
      error = if (ok) "" else res.errorMessage("Không tạo được mã mời QR"),
    )
  }

  @Suppress("UNCHECKED_CAST")
  override suspend fun listGuestInvites(): GuestInviteListOutcome {
    val res = apiClient.listGuestInvites()
    if (res.isNetworkError) {
      return GuestInviteListOutcome(ok = false, isNetworkError = true, error = "Không kết nối được tới máy chủ")
    }
    val json = res.jsonObject() ?: return GuestInviteListOutcome(ok = false, error = res.errorMessage())
    val ok = res.isOk && json.bool("ok", true)
    val list = if (ok) {
      json.arr("invites").mapNotNull { (it as? Map<String, Any?>)?.let(::parseGuestInviteMap) }
    } else {
      emptyList()
    }
    return GuestInviteListOutcome(
      ok = ok,
      invites = list,
      error = if (ok) "" else res.errorMessage(),
    )
  }

  override suspend fun revokeGuestInvite(inviteId: String): SimpleActionOutcome {
    val res = apiClient.revokeGuestInvite(inviteId)
    return toSimpleOutcome(res, "Không thu hồi được mã mời")
  }

  override suspend fun validateGuestInvite(token: String): GuestValidateOutcome {
    val res = apiClient.validateGuestInvite(token)
    if (res.isNetworkError) {
      return GuestValidateOutcome(ok = false, isNetworkError = true, error = "Không kết nối được tới máy chủ")
    }
    val json = res.jsonObject() ?: emptyMap()
    val valid = res.isOk && json.bool("valid", false)
    return GuestValidateOutcome(
      ok = valid,
      valid = valid,
      reason = json.str("reason"),
      invite = if (valid) parseGuestInviteMap(json) else null,
      error = if (valid) "" else res.errorMessage("Mã mời không hợp lệ hoặc đã hết hạn"),
    )
  }

  override suspend fun redeemGuestInvite(token: String): GuestRedeemOutcome {
    val res = apiClient.redeemGuestInvite(token)
    if (res.isNetworkError) {
      return GuestRedeemOutcome(ok = false, isNetworkError = true, error = "Không kết nối được tới máy chủ")
    }
    val json = res.jsonObject() ?: emptyMap()
    val ok = res.isOk && json.bool("ok", false)
    val sessToken = json.str("session_token")
    if (ok && sessToken.isNotBlank()) {
      sessionStorage.setSessionToken(sessToken)
    }
    val expiresAt = json.doubleVal("expires_at", 0.0)
    val durationSec = json.longVal("duration_seconds", json.longVal("ttl_sec", 0L)).coerceAtLeast(0L)
    val rawTtl = json.longVal("ttl_remaining_sec", 0L)
    val computedFromExpires = if (expiresAt > 0.0) {
      val nowSec = System.currentTimeMillis() / 1000.0
      ceil(expiresAt - nowSec).toLong().coerceAtLeast(0L)
    } else {
      0L
    }
    val resolvedTtl = when {
      rawTtl > 0L -> rawTtl
      computedFromExpires > 0L -> computedFromExpires
      else -> durationSec
    }
    return GuestRedeemOutcome(
      ok = ok,
      sessionToken = sessToken,
      tier = json.intVal("tier", 0),
      role = json.str("role", "CHILD_GUEST"),
      displayName = json.str("display_name"),
      guestName = json.str("guest_name"),
      durationCode = json.str("duration_code"),
      durationLabel = json.str("duration_label"),
      expiresAt = expiresAt,
      ttlRemainingSec = resolvedTtl,
      error = if (ok) "" else res.errorMessage("Không đổi được mã mời"),
    )
  }

  // ---------------------------------------------------------------------------
  // State & Devices
  // ---------------------------------------------------------------------------

  override suspend fun fetchState(): SnapshotOutcome {
    val res = apiClient.getState()
    return toSnapshotOutcome(res)
  }

  override suspend fun controlDevice(
    deviceId: String,
    action: String,
    targetState: String,
    clientSeq: Long,
    clientTsMs: Long,
    requestId: String,
  ): DeviceControlOutcome {
    val res = apiClient.controlDevice(
      deviceId = deviceId,
      action = action,
      targetState = targetState,
      clientId = clientId(),
      clientSeq = clientSeq,
      clientTsMs = clientTsMs,
      requestId = requestId,
    )
    if (res.isNetworkError) {
      return DeviceControlOutcome(ok = false, isNetworkError = true, error = "Mất kết nối tới máy chủ")
    }
    val json = res.jsonObject() ?: emptyMap()
    val ok = res.isOk && json.bool("ok", false)
    val snap = extractSnapshot(json)
    return DeviceControlOutcome(
      ok = ok,
      rbacBlocked = json.bool("rbac_blocked", false),
      boardOffline = json.bool("board_offline", false),
      snapshot = snap,
      reply = json.str("exact_spoken_reply", json.str("reply")),
      error = if (ok) "" else res.errorMessage("Không điều khiển được thiết bị"),
    )
  }

  override suspend fun getHouseMode(): HouseMode? {
    val res = apiClient.getHouseMode()
    if (!res.isOk) return null
    val json = res.jsonObject() ?: return null
    return HouseMode.fromString(json.str("house_mode", "HOME"))
  }

  override suspend fun setHouseMode(mode: HouseMode): SnapshotOutcome {
    val res = apiClient.setHouseMode(mode.apiValue)
    return toSnapshotOutcome(res)
  }

  override suspend fun setServerMode(serverConnected: Boolean): SimpleActionOutcome {
    val res = apiClient.setServerMode(serverConnected)
    return toSimpleOutcome(res, "Không đổi được chế độ máy chủ")
  }

  override suspend fun updateSensorDht11(tempC: Double, humidityPct: Double): SnapshotOutcome {
    val res = apiClient.updateDht11(tempC, humidityPct)
    return toSnapshotOutcome(res)
  }

  override suspend fun updateSensorSoil(soilMoisturePct: Double): SnapshotOutcome {
    val res = apiClient.updateSoilMoisture(soilMoisturePct)
    return toSnapshotOutcome(res)
  }

  override suspend fun updateSensorSound(soundDetected: Boolean): SnapshotOutcome {
    val res = apiClient.updateSoundSensor(soundDetected)
    return toSnapshotOutcome(res)
  }

  // ---------------------------------------------------------------------------
  // Automation & Confirmation
  // ---------------------------------------------------------------------------

  override suspend fun confirmAutomation(confirmToken: String, confirmed: Boolean): MutationOutcome {
    val res = apiClient.confirmAutomation(confirmToken, confirmed)
    return toMutationOutcome(res, "Xác nhận")
  }

  override suspend fun createTimer(
    deviceId: String,
    action: String,
    hours: Double,
    minutes: Double,
    seconds: Double,
    repeat: String,
    confirmToken: String?,
  ): MutationOutcome {
    val res = apiClient.createTimer(deviceId, action, hours, minutes, seconds, repeat, confirmToken)
    return toMutationOutcome(res, "Hẹn giờ")
  }

  override suspend fun updateTimer(timerId: String, patchBody: Map<String, Any?>): MutationOutcome {
    val res = apiClient.updateTimer(timerId, SimpleJson.stringify(patchBody))
    return toMutationOutcome(res, "Cập nhật hẹn giờ")
  }

  override suspend fun deleteTimer(timerId: String, confirmToken: String?): MutationOutcome {
    val res = apiClient.deleteTimer(timerId, confirmToken)
    return toMutationOutcome(res, "Xóa hẹn giờ")
  }

  override suspend fun createMobileSchedule(deviceId: String, action: String, seconds: Int): MutationOutcome {
    val res = apiClient.createMobileSchedule(deviceId, action, seconds)
    return toMutationOutcome(res, "Hẹn giờ nhanh")
  }

  override suspend fun createSchedule(
    deviceId: String,
    action: String,
    timeHhmm: String,
    scheduleType: String,
    weekdays: List<Int>,
    runDateVn: String,
    label: String,
    confirmToken: String?,
  ): MutationOutcome {
    val res = apiClient.createSchedule(
      deviceId = deviceId,
      action = action,
      timeHhmm = timeHhmm,
      scheduleType = scheduleType,
      weekdays = weekdays,
      runDateVn = runDateVn,
      label = label,
      confirmToken = confirmToken,
    )
    return toMutationOutcome(res, "Lịch trình")
  }

  override suspend fun updateSchedule(scheduleId: String, patchBody: Map<String, Any?>): MutationOutcome {
    val res = apiClient.updateSchedule(scheduleId, SimpleJson.stringify(patchBody))
    return toMutationOutcome(res, "Cập nhật lịch trình")
  }

  override suspend fun deleteSchedule(scheduleId: String, confirmToken: String?): MutationOutcome {
    val res = apiClient.deleteSchedule(scheduleId, confirmToken)
    return toMutationOutcome(res, "Xóa lịch trình")
  }

  override suspend fun createSimpleRule(
    whenDeviceId: String,
    whenState: String,
    thenDeviceId: String,
    thenAction: String,
    elseDeviceId: String,
    elseAction: String,
    delaySeconds: Double,
    label: String,
    confirmToken: String?,
  ): MutationOutcome {
    val payload = LinkedHashMap<String, Any?>(
      mapOf(
        "when_device_id" to whenDeviceId,
        "when_state" to whenState,
        "then_device_id" to thenDeviceId,
        "then_action" to thenAction,
        "delay_seconds" to delaySeconds,
      )
    )
    if (elseDeviceId.isNotBlank()) payload["else_device_id"] = elseDeviceId
    if (elseAction.isNotBlank()) payload["else_action"] = elseAction
    if (label.isNotBlank()) payload["label"] = label
    if (!confirmToken.isNullOrBlank()) payload["confirm_token"] = confirmToken.trim()
    val res = apiClient.createRuleJson(SimpleJson.stringify(payload), isCompound = false)
    return toMutationOutcome(res, "Luật liên kết")
  }

  override suspend fun createCompoundRule(rule: CompoundRuleItem, confirmToken: String?): MutationOutcome {
    val body = serializeCompoundRule(rule, confirmToken)
    val res = apiClient.createRuleJson(body, isCompound = true)
    return toMutationOutcome(res, "Luật điều kiện")
  }

  override suspend fun updateRule(
    ruleId: String,
    patchBody: Map<String, Any?>,
    isCompound: Boolean,
  ): MutationOutcome {
    val res = apiClient.updateRuleJson(ruleId, SimpleJson.stringify(patchBody), isCompound = isCompound)
    return toMutationOutcome(res, "Cập nhật luật")
  }

  override suspend fun deleteRule(ruleId: String, isCompound: Boolean, confirmToken: String?): MutationOutcome {
    val res = apiClient.deleteRule(ruleId, isCompound = isCompound, confirmToken = confirmToken)
    return toMutationOutcome(res, "Xóa luật")
  }

  override suspend fun createScene(
    phrase: String,
    steps: List<CustomSceneStep>,
    confirmToken: String?,
  ): MutationOutcome {
    val payload = LinkedHashMap<String, Any?>(
      mapOf(
        "phrase" to phrase.trim(),
        "steps" to steps.map { mapOf("device_id" to it.deviceId, "action" to it.action) },
      )
    )
    if (!confirmToken.isNullOrBlank()) payload["confirm_token"] = confirmToken.trim()
    val res = apiClient.createScene(SimpleJson.stringify(payload))
    return toMutationOutcome(res, "Ngữ cảnh")
  }

  override suspend fun updateScene(
    sceneId: String,
    phrase: String,
    steps: List<CustomSceneStep>,
    enabled: Boolean,
    confirmToken: String?,
  ): MutationOutcome {
    val payload = LinkedHashMap<String, Any?>(
      mapOf(
        "phrase" to phrase.trim(),
        "steps" to steps.map { mapOf("device_id" to it.deviceId, "action" to it.action) },
        "enabled" to enabled,
      )
    )
    if (!confirmToken.isNullOrBlank()) payload["confirm_token"] = confirmToken.trim()
    val res = apiClient.updateScene(sceneId, SimpleJson.stringify(payload))
    return toMutationOutcome(res, "Cập nhật ngữ cảnh")
  }

  override suspend fun deleteScene(sceneId: String, confirmToken: String?): MutationOutcome {
    val res = apiClient.deleteScene(sceneId, confirmToken)
    return toMutationOutcome(res, "Xóa ngữ cảnh")
  }

  override suspend fun runScene(sceneId: String): VoiceCommandOutcome {
    val res = apiClient.runScene(sceneId)
    return toVoiceOutcome(res, "Ngữ cảnh")
  }

  override suspend fun resetAutomation(
    scope: String,
    clearAllUsers: Boolean,
    confirmToken: String?,
  ): MutationOutcome {
    val res = apiClient.resetAutomation(scope, clearAllUsers, confirmToken)
    return toMutationOutcome(res, "Đặt lại tự động hóa")
  }

  // ---------------------------------------------------------------------------
  // Voice & Aoede
  // ---------------------------------------------------------------------------

  override suspend fun sendTextCommand(text: String, confirmToken: String?): VoiceCommandOutcome {
    val res = apiClient.sendTextCommand(text, confirmToken)
    return toVoiceOutcome(res, "Lệnh văn bản")
  }

  override suspend fun sendVoiceCommand(
    pcm16kB64: String,
    text: String,
    sampleRate: Int,
    confirmToken: String?,
  ): VoiceCommandOutcome {
    val res = apiClient.sendVoiceCommand(pcm16kB64, text, sampleRate, confirmToken)
    return toVoiceOutcome(res, "Giọng nói")
  }

  override suspend fun fetchAoedePhrase(phrase: String): AoedePhraseOutcome {
    val res = apiClient.fetchAoedePhrase(phrase)
    if (res.isNetworkError) {
      return AoedePhraseOutcome(ok = false, isNetworkError = true, error = "Không kết nối được tới máy chủ")
    }
    val json = res.jsonObject() ?: emptyMap()
    val ok = res.isOk && json.bool("ok", false)
    return AoedePhraseOutcome(
      ok = ok,
      pcm24kB64 = json.str("pcm24k_b64"),
      sampleRate = json.intVal("sample_rate", 24000),
      error = if (ok) "" else res.errorMessage("Không tổng hợp được giọng Aoede"),
      retryAfterSeconds = res.retryAfterSeconds(),
    )
  }

  // ---------------------------------------------------------------------------
  // Logs, Manuals & WS Ticket
  // ---------------------------------------------------------------------------

  override suspend fun fetchLogsDashboard(category: String, query: String): LogsDashboardState? {
    val res = apiClient.getLogsDashboard(category, query)
    if (!res.isOk) return null
    return parseLogsDashboardJson(res.body)
  }

  override suspend fun addKnowledgeItem(
    topic: String,
    content: String,
    keywords: String,
    minTier: Int,
  ): SimpleActionOutcome {
    val res = apiClient.addKnowledgeItem(topic, content, keywords, minTier)
    return toSimpleOutcome(res, "Không thêm được tri thức")
  }

  override suspend fun fetchManualV7Manifest(): ManualV7Manifest? {
    val res = apiClient.getManualV7Manifest()
    if (!res.isOk) return null
    return parseManualV7ManifestJson(res.body)
  }

  override suspend fun issueWsTicket(): String? {
    val res = apiClient.issueWsTicket()
    if (!res.isOk) return null
    val json = res.jsonObject() ?: return null
    return json.str("ticket").takeIf { it.isNotBlank() }
  }

  // ---------------------------------------------------------------------------
  // Private Mapping Helpers
  // ---------------------------------------------------------------------------

  private fun extractSnapshot(json: Map<String, Any?>): ParsedSnapshot? {
    val snapMap = json.obj("snapshot")
      ?: if (json.containsKey("devices") || json.containsKey("sensors")) json else null
    val parsed = snapMap?.let(::parseSnapshotMap) ?: return null
    syncAutomationFlow(parsed)
    return parsed
  }

  private fun syncAutomationFlow(parsed: ParsedSnapshot) {
    _automationSnapshot.value = AutomationSnapshotState(
      activeTimers = parsed.timers,
      clockSchedules = parsed.schedules,
      automationRules = parsed.automationRules,
      customScenes = parsed.scenes,
      compoundRules = parsed.compoundRules,
    )
  }

  private fun toSnapshotOutcome(res: ApiResult): SnapshotOutcome {
    if (res.isNetworkError) {
      return SnapshotOutcome(ok = false, isNetworkError = true, error = "Không kết nối được tới máy chủ")
    }
    if (res.isUnauthorized) {
      return SnapshotOutcome(ok = false, isUnauthorized = true, error = res.errorMessage("Phiên đăng nhập hết hạn"))
    }
    val json = res.jsonObject() ?: return SnapshotOutcome(ok = false, error = "Dữ liệu snapshot không hợp lệ")
    val ok = res.isOk && json.bool("ok", true)
    val snap = extractSnapshot(json)
    return SnapshotOutcome(
      ok = ok && snap != null,
      snapshot = snap,
      error = if (ok) "" else res.errorMessage(),
    )
  }

  private fun toSimpleOutcome(res: ApiResult, fallbackError: String): SimpleActionOutcome {
    if (res.isNetworkError) {
      return SimpleActionOutcome(ok = false, isNetworkError = true, error = "Không kết nối được tới máy chủ")
    }
    val json = res.jsonObject() ?: emptyMap()
    val ok = res.isOk && json.bool("ok", true)
    return SimpleActionOutcome(
      ok = ok,
      message = json.str("message", json.str("reply")),
      error = if (ok) "" else res.errorMessage(fallbackError),
      retryAfterSeconds = res.retryAfterSeconds(),
      cooldownSeconds = json.intVal("cooldown_remaining_seconds", 0),
      rbacBlocked = json.bool("rbac_blocked", false),
    )
  }

  private fun toMutationOutcome(res: ApiResult, sourceLabel: String): MutationOutcome {
    if (res.isNetworkError) {
      return MutationOutcome(ok = false, isNetworkError = true, error = "Không kết nối được tới máy chủ")
    }
    val json = res.jsonObject() ?: emptyMap()
    val requiresConf = json.bool("requires_confirmation", false)
    val token = json.str("confirm_token").ifBlank { json.str("pending_id") }
    val pending = if (requiresConf && token.isNotBlank()) {
      val summary = json.str("prompt_summary")
        .ifBlank { json.str("exact_spoken_reply") }
        .ifBlank { json.str("message") }
      PendingConfirmationState(
        token = token,
        summary = summary.ifBlank { "Xác nhận thao tác $sourceLabel" },
        expiresAtMs = System.currentTimeMillis() + 20_000L,
        source = sourceLabel,
        actionKind = json.str("action_kind"),
      )
    } else {
      null
    }
    val snap = extractSnapshot(json)
    val cancelled = json.bool("cancelled", false)
    val ok = if (cancelled) false else (res.isOk && json.bool("ok", true))
    return MutationOutcome(
      ok = ok,
      requiresConfirmation = requiresConf,
      pendingConfirmation = pending,
      rbacBlocked = json.bool("rbac_blocked", false),
      conflictTier1 = json.bool("conflict_tier1", false),
      snapshot = snap,
      message = json.str("message", json.str("reply", json.str("exact_spoken_reply"))),
      error = if (ok || requiresConf) "" else res.errorMessage(),
    )
  }

  private fun toVoiceOutcome(res: ApiResult, sourceLabel: String): VoiceCommandOutcome {
    if (res.isNetworkError) {
      return VoiceCommandOutcome(ok = false, isNetworkError = true, error = "Không kết nối được tới máy chủ")
    }
    val json = res.jsonObject() ?: emptyMap()
    val requiresConf = json.bool("requires_confirmation", false)
    val token = json.str("confirm_token").ifBlank { json.str("pending_id") }
    val pending = if (requiresConf && token.isNotBlank()) {
      val summary = json.str("prompt_summary")
        .ifBlank { json.str("exact_spoken_reply") }
        .ifBlank { json.str("reply") }
      PendingConfirmationState(
        token = token,
        summary = summary.ifBlank { "Xác nhận lệnh $sourceLabel" },
        expiresAtMs = System.currentTimeMillis() + 20_000L,
        source = sourceLabel,
        actionKind = json.str("action_kind"),
      )
    } else {
      null
    }
    val snap = extractSnapshot(json)
    val ok = res.isOk && json.bool("ok", true)
    val reply = json.str("exact_spoken_reply").ifBlank { json.str("reply") }
    return VoiceCommandOutcome(
      ok = ok,
      executed = json.bool("executed", ok && !requiresConf),
      requiresConfirmation = requiresConf,
      pendingConfirmation = pending,
      rbacBlocked = json.bool("rbac_blocked", false),
      reply = reply,
      transcript = json.str("transcript", json.str("text")),
      pcm24kB64 = json.str("pcm24k_b64"),
      sampleRate = json.intVal("sample_rate", 24000),
      snapshot = snap,
      error = if (ok || requiresConf) "" else res.errorMessage(),
    )
  }

  private fun parseFamilyAllowlistMap(m: Map<String, Any?>): FamilyAllowlistItem {
    val tier = m.intVal("tier", m.intVal("target_tier", 2))
    return FamilyAllowlistItem(
      email = m.str("email", m.str("target_email")),
      tier = tier,
      role = m.str("role", if (tier == 2) "MEMBER" else "CHILD_GUEST"),
      roleLabel = m.str("role_label"),
      addedBy = m.str("added_by"),
      addedAt = m.str("added_at"),
      status = m.str("status", "ACTIVE"),
    )
  }

  private fun parseMemberOverviewMap(m: Map<String, Any?>): MemberOverviewItem {
    val tier = m.intVal("tier", 3)
    val accId = m.str("account_id").ifBlank { m.str("user_id") }
    return MemberOverviewItem(
      accountId = accId,
      userId = m.str("user_id", accId),
      email = m.str("email"),
      displayName = m.str("display_name", m.str("name")),
      tier = tier,
      role = m.str("role", if (tier == 1) "ADMIN" else if (tier == 2) "MEMBER" else "CHILD_GUEST"),
      roleLabel = m.str("role_label"),
      permissionActive = m.bool("permission_active", true),
      permissionStatus = m.str("permission_status", "ACTIVE"),
      canCreateLinks = m.bool("can_create_links", tier <= 1),
      googleLinked = m.bool("google_linked", false),
      voiceVerified = m.bool("voice_verified", false),
      voiceEnrolled = m.bool("voice_enrolled", false),
      layer2Verified = m.bool("layer2_verified", false),
      layer3Verified = m.bool("layer3_verified", false),
    )
  }

  companion object {
    fun create(context: Context): DefaultDataRepository {
      val storage = SessionPreferences(context)
      return DefaultDataRepository(
        sessionStorage = storage,
        apiClient = SmartHomeApiClient(storage),
      )
    }
  }
}
