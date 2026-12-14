package vn.edu.hust.seee.smarthome.data.network

import java.io.BufferedReader
import java.io.IOException
import java.io.InputStream
import java.io.InputStreamReader
import java.io.OutputStreamWriter
import java.net.HttpURLConnection
import java.net.ProtocolException
import java.net.URL
import java.net.URLEncoder
import java.nio.charset.StandardCharsets
import java.util.Locale
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import vn.edu.hust.seee.smarthome.data.storage.InMemorySessionStorage
import vn.edu.hust.seee.smarthome.data.storage.SessionStorage
import vn.edu.hust.seee.smarthome.ui.main.models.SimpleJson
import vn.edu.hust.seee.smarthome.ui.main.models.intVal

data class ApiResult(
  val statusCode: Int,
  val body: String,
  val headers: Map<String, List<String>> = emptyMap(),
  val isNetworkError: Boolean = false,
  val baseUrl: String = "",
) {
  val isOk: Boolean
    get() = !isNetworkError && statusCode in 200..299

  val isUnauthorized: Boolean
    get() = !isNetworkError && statusCode == 401

  val isForbidden: Boolean
    get() = !isNetworkError && statusCode == 403

  val isRateLimited: Boolean
    get() = !isNetworkError && statusCode == 429

  fun header(name: String): String? = headers.entries
    .firstOrNull { it.key.equals(name, ignoreCase = true) }
    ?.value
    ?.firstOrNull()

  fun headerValues(name: String): List<String> = headers.entries
    .firstOrNull { it.key.equals(name, ignoreCase = true) }
    ?.value
    .orEmpty()

  fun jsonObject(): Map<String, Any?>? {
    if (body.isBlank()) return null
    return try {
      SimpleJson.parseObject(body)
    } catch (_: Exception) {
      null
    }
  }

  fun retryAfterSeconds(): Int {
    val parsed = jsonObject()
    if (parsed != null) {
      val fromBody = parsed.intVal("retry_after_seconds", 0)
      if (fromBody > 0) return fromBody
      if (statusCode == 429) {
        val fromCooldown = parsed.intVal("cooldown_remaining_seconds", 0)
        if (fromCooldown > 0) return fromCooldown
      }
    }
    val headerVal = header("Retry-After")?.trim()?.toIntOrNull()
    if (headerVal != null && headerVal > 0) return headerVal
    return 0
  }

  fun errorMessage(fallback: String = "Yêu cầu thất bại"): String {
    val parsed = jsonObject()
    val err = parsed?.get("error")?.toString()?.trim().orEmpty()
    if (err.isNotEmpty()) return err
    val msg = parsed?.get("message")?.toString()?.trim().orEmpty()
    if (msg.isNotEmpty()) return msg
    return fallback
  }
}

interface HttpTransport {
  fun execute(
    url: String,
    method: String,
    headers: Map<String, String>,
    body: String?,
    connectTimeoutMs: Int,
    readTimeoutMs: Int,
  ): ApiResult
}

class HttpUrlConnectionTransport : HttpTransport {
  override fun execute(
    url: String,
    method: String,
    headers: Map<String, String>,
    body: String?,
    connectTimeoutMs: Int,
    readTimeoutMs: Int,
  ): ApiResult {
    var conn: HttpURLConnection? = null
    return try {
      conn = (URL(url).openConnection() as HttpURLConnection).apply {
        connectTimeout = connectTimeoutMs
        readTimeout = readTimeoutMs
        instanceFollowRedirects = true
        useCaches = false
        try {
          requestMethod = method
        } catch (_: ProtocolException) {
          requestMethod = "POST"
          setRequestProperty("X-HTTP-Method-Override", method)
        }
        for ((k, v) in headers) {
          setRequestProperty(k, v)
        }
        if (body != null && method in METHODS_WITH_BODY) {
          doOutput = true
          OutputStreamWriter(outputStream, StandardCharsets.UTF_8).use { writer ->
            writer.write(body)
            writer.flush()
          }
        }
      }
      val status = conn.responseCode
      val stream: InputStream? = if (status in 200..399) {
        conn.inputStream
      } else {
        conn.errorStream ?: runCatching { conn.inputStream }.getOrNull()
      }
      val respBody = stream?.use {
        BufferedReader(InputStreamReader(it, StandardCharsets.UTF_8)).readText()
      }.orEmpty()
      val respHeaders = LinkedHashMap<String, List<String>>()
      conn.headerFields?.forEach { (k, v) ->
        if (k != null && v != null) {
          respHeaders[k] = v
        }
      }
      ApiResult(
        statusCode = status,
        body = respBody,
        headers = respHeaders,
        isNetworkError = false,
      )
    } catch (e: IOException) {
      ApiResult(
        statusCode = 0,
        body = e.message.orEmpty(),
        headers = emptyMap(),
        isNetworkError = true,
      )
    } catch (e: Exception) {
      ApiResult(
        statusCode = 0,
        body = e.message.orEmpty(),
        headers = emptyMap(),
        isNetworkError = true,
      )
    } finally {
      try {
        conn?.disconnect()
      } catch (_: Exception) {}
    }
  }

  companion object {
    private val METHODS_WITH_BODY = setOf("POST", "PUT", "PATCH", "DELETE")
  }
}

enum class ApiTimeoutProfile(val connectMs: Int, val readMs: Int) {
  AUTH3(connectMs = 4500, readMs = 12000),
  GUEST(connectMs = 4000, readMs = 8000),
  DEVICE_CONTROL(connectMs = 2500, readMs = 5000),
  STATE(connectMs = 3000, readMs = 5500),
  AUTOMATION(connectMs = 3500, readMs = 8500),
  VOICE_AOEDE(connectMs = 4500, readMs = 22000),
  LOGS(connectMs = 4000, readMs = 10000),
  MANUAL(connectMs = 4000, readMs = 10000),
  WS_TICKET(connectMs = 3000, readMs = 4500),
}

class SmartHomeApiClient(
  private val sessionStorage: SessionStorage,
  private val transport: HttpTransport = HttpUrlConnectionTransport(),
) {
  @Volatile
  var onUnauthorized: ((path: String, result: ApiResult) -> Unit)? = null

  @Volatile
  var onRateLimited: ((path: String, retryAfterSec: Int, result: ApiResult) -> Unit)? = null

  @Volatile
  var lastReachableBaseUrl: String = ""
    private set

  /**
   * Trả về danh sách base URL theo quy tắc SPEC 4.1:
   * - Nếu configuredServerUrl được đặt tường minh (custom), CHỈ trả `[configuredServerUrl]`,
   *   tuyệt đối không fallback về 8088 hay Tailscale.
   * - Nếu ở chế độ mặc định, thử theo thứ tự `127.0.0.1:8088`, `10.0.2.2:8088`, Tailscale Funnel.
   */
  fun resolveBaseUrls(): List<String> {
    val configured = InMemorySessionStorage.normalizeServerUrl(sessionStorage.getConfiguredServerUrl())
    val isExplicitCustom = sessionStorage.isCustomServerUrl() ||
      (configured.isNotEmpty() && configured !in DEFAULT_BASE_URLS)
    return if (isExplicitCustom && configured.isNotEmpty()) {
      listOf(configured)
    } else {
      DEFAULT_BASE_URLS
    }
  }

  fun activeOrPrimaryBaseUrl(): String {
    val bases = resolveBaseUrls()
    if (bases.size == 1) return bases.first()
    val last = lastReachableBaseUrl
    return if (last.isNotEmpty() && last in bases) last else bases.first()
  }

  suspend fun get(
    path: String,
    profile: ApiTimeoutProfile = ApiTimeoutProfile.STATE,
    headers: Map<String, String> = emptyMap(),
  ): ApiResult = execute("GET", path, null, profile, headers)

  suspend fun post(
    path: String,
    jsonBody: String = "{}",
    profile: ApiTimeoutProfile = ApiTimeoutProfile.AUTOMATION,
    headers: Map<String, String> = emptyMap(),
  ): ApiResult = execute("POST", path, jsonBody, profile, headers)

  suspend fun put(
    path: String,
    jsonBody: String = "{}",
    profile: ApiTimeoutProfile = ApiTimeoutProfile.AUTOMATION,
    headers: Map<String, String> = emptyMap(),
  ): ApiResult = execute("PUT", path, jsonBody, profile, headers)

  suspend fun patch(
    path: String,
    jsonBody: String = "{}",
    profile: ApiTimeoutProfile = ApiTimeoutProfile.AUTOMATION,
    headers: Map<String, String> = emptyMap(),
  ): ApiResult = execute("PATCH", path, jsonBody, profile, headers)

  suspend fun delete(
    path: String,
    jsonBody: String? = null,
    profile: ApiTimeoutProfile = ApiTimeoutProfile.AUTOMATION,
    headers: Map<String, String> = emptyMap(),
  ): ApiResult = execute("DELETE", path, jsonBody, profile, headers)

  suspend fun execute(
    method: String,
    path: String,
    jsonBody: String? = null,
    profile: ApiTimeoutProfile = ApiTimeoutProfile.STATE,
    extraHeaders: Map<String, String> = emptyMap(),
  ): ApiResult = withContext(Dispatchers.IO) {
    executeBlocking(method, path, jsonBody, profile, extraHeaders)
  }

  fun executeBlocking(
    method: String,
    path: String,
    jsonBody: String? = null,
    profile: ApiTimeoutProfile = ApiTimeoutProfile.STATE,
    extraHeaders: Map<String, String> = emptyMap(),
  ): ApiResult {
    val normMethod = method.trim().uppercase(Locale.ROOT)
    val normPath = if (path.startsWith("/")) path else "/$path"
    val reqHeaders = buildRequestHeaders(normMethod, jsonBody, extraHeaders)
    val candidates = resolveBaseUrls()

    var lastResult = ApiResult(statusCode = 0, body = "Không có địa chỉ máy chủ hợp lệ", isNetworkError = true)
    for (base in candidates) {
      val cleanBase = base.trimEnd('/')
      val fullUrl = "$cleanBase$normPath"
      val res = transport.execute(
        url = fullUrl,
        method = normMethod,
        headers = reqHeaders,
        body = jsonBody,
        connectTimeoutMs = profile.connectMs,
        readTimeoutMs = profile.readMs,
      )
      if (!res.isNetworkError) {
        lastReachableBaseUrl = cleanBase
        val withBase = res.copy(baseUrl = cleanBase)
        if (normPath != "/api/auth3/logout") {
          persistSetCookies(withBase)
        }
        handleStatusSideEffects(normPath, withBase)
        return withBase
      }
      lastResult = res.copy(baseUrl = cleanBase)
    }
    return lastResult
  }

  // ---------------------------------------------------------------------------
  // Endpoint Helpers grouped by domain
  // ---------------------------------------------------------------------------

  // Auth3
  suspend fun getSessionRole(): ApiResult = get("/api/session/role", ApiTimeoutProfile.AUTH3)

  suspend fun layer1Login(email: String, password: String): ApiResult = post(
    "/api/auth3/layer1_login",
    SimpleJson.stringify(
      mapOf(
        "email" to email.trim(),
        "password" to password,
        "login_method" to "password",
        "source" to "Android App",
        "send_gmail" to true,
      )
    ),
    ApiTimeoutProfile.AUTH3,
  )

  suspend fun layer2SendOtp(email: String, purpose: String = "layer2_login"): ApiResult = post(
    "/api/auth3/layer2_send_otp",
    SimpleJson.stringify(
      mapOf(
        "email" to email.trim(),
        "purpose" to purpose,
        "source" to "Android App",
      )
    ),
    ApiTimeoutProfile.AUTH3,
  )

  suspend fun layer2VerifyOtp(
    email: String,
    otpCode: String,
    purpose: String = "layer2_login",
  ): ApiResult = post(
    "/api/auth3/layer2_verify_otp",
    SimpleJson.stringify(
      mapOf(
        "email" to email.trim(),
        "otp_code" to otpCode.trim(),
        "purpose" to purpose,
        "source" to "Android App",
      )
    ),
    ApiTimeoutProfile.AUTH3,
  )

  suspend fun registerOrSetPassword(
    email: String,
    displayName: String,
    password: String,
    confirmPassword: String,
    inviteToken: String = "",
  ): ApiResult {
    val payload = LinkedHashMap<String, Any?>(
      mapOf(
        "email" to email.trim(),
        "display_name" to displayName.trim(),
        "password" to password,
        "confirm_password" to confirmPassword,
        "source" to "Android App",
      )
    )
    if (inviteToken.isNotBlank()) {
      payload["invite_token"] = inviteToken.trim()
    }
    return post("/api/auth3/register_or_set_password", SimpleJson.stringify(payload), ApiTimeoutProfile.AUTH3)
  }

  suspend fun forgotPasswordSendOtp(email: String): ApiResult = post(
    "/api/auth3/forgot_password_send_otp",
    SimpleJson.stringify(
      mapOf(
        "email" to email.trim(),
        "send_gmail" to true,
        "source" to "Android App",
      )
    ),
    ApiTimeoutProfile.AUTH3,
  )

  suspend fun forgotPasswordReset(
    email: String,
    otpCode: String,
    newPassword: String,
    confirmPassword: String,
  ): ApiResult = post(
    "/api/auth3/forgot_password_reset",
    SimpleJson.stringify(
      mapOf(
        "email" to email.trim(),
        "otp_code" to otpCode.trim(),
        "new_password" to newPassword,
        "confirm_password" to confirmPassword,
        "source" to "Android App",
      )
    ),
    ApiTimeoutProfile.AUTH3,
  )

  suspend fun logout(extraHeaders: Map<String, String> = emptyMap()): ApiResult =
    post("/api/auth3/logout", "{}", ApiTimeoutProfile.AUTH3, extraHeaders)

  suspend fun getAuthOverview(): ApiResult = get("/api/auth3/overview", ApiTimeoutProfile.AUTH3)

  suspend fun getFamilyEmails(): ApiResult = get("/api/auth3/family_emails", ApiTimeoutProfile.AUTH3)

  suspend fun addFamilyEmail(targetEmail: String, targetTier: Int): ApiResult = post(
    "/api/auth3/add_family_email",
    SimpleJson.stringify(
      mapOf(
        "target_email" to targetEmail.trim(),
        "target_tier" to targetTier,
        "source" to "Android App",
      )
    ),
    ApiTimeoutProfile.AUTH3,
  )

  suspend fun setMemberLinkPermission(
    userId: String,
    allowed: Boolean,
    confirmToken: String? = null,
  ): ApiResult {
    val payload = LinkedHashMap<String, Any?>(mapOf("allowed" to allowed))
    if (!confirmToken.isNullOrBlank()) payload["confirm_token"] = confirmToken.trim()
    return post(
      "/api/members/${urlEncode(userId)}/link_permission",
      SimpleJson.stringify(payload),
      ApiTimeoutProfile.AUTH3,
    )
  }

  suspend fun voicePermissionCommand(
    spokenText: String,
    targetIdentifier: String? = null,
    enablePermission: Boolean? = null,
  ): ApiResult {
    val payload = LinkedHashMap<String, Any?>(
      mapOf(
        "spoken_text" to spokenText.trim(),
        "source_device" to "Android App",
      )
    )
    if (!targetIdentifier.isNullOrBlank()) payload["target_identifier"] = targetIdentifier.trim()
    if (enablePermission != null) payload["enable_permission"] = enablePermission
    return post("/api/auth3/voice_permission_command", SimpleJson.stringify(payload), ApiTimeoutProfile.AUTH3)
  }

  suspend fun getOwnerPinStatus(): ApiResult = get("/api/auth3/owner_pin/status", ApiTimeoutProfile.AUTH3)

  suspend fun forgotOwnerPin(email: String = ""): ApiResult {
    val payload = if (email.isNotBlank()) SimpleJson.stringify(mapOf("email" to email.trim())) else "{}"
    return post("/api/auth3/owner_pin/forgot", payload, ApiTimeoutProfile.AUTH3)
  }

  suspend fun resetOwnerPin(otpCode: String, pin: String, pinConfirm: String): ApiResult = post(
    "/api/auth3/owner_pin/reset",
    SimpleJson.stringify(
      mapOf(
        "otp_code" to otpCode.trim(),
        "pin" to pin.trim(),
        "pin_confirm" to pinConfirm.trim(),
      )
    ),
    ApiTimeoutProfile.AUTH3,
  )

  // Guest Invites & Redeem
  suspend fun createGuestInvite(
    tier: Int,
    durationCode: String,
    pin: String,
    guestName: String = "",
    pinConfirm: String? = null,
  ): ApiResult {
    // Quy tắc SPEC 4.2: KHÔNG gửi ttl_sec khi đã gửi duration_code
    val payload = LinkedHashMap<String, Any?>(
      mapOf(
        "tier" to tier,
        "duration_code" to durationCode.trim(),
        "pin" to pin.trim(),
      )
    )
    if (guestName.isNotBlank()) payload["guest_name"] = guestName.trim()
    if (!pinConfirm.isNullOrBlank()) payload["pin_confirm"] = pinConfirm.trim()
    return post("/api/auth3/guest_invites", SimpleJson.stringify(payload), ApiTimeoutProfile.GUEST)
  }

  suspend fun listGuestInvites(): ApiResult = get("/api/auth3/guest_invites", ApiTimeoutProfile.GUEST)

  suspend fun revokeGuestInvite(inviteId: String): ApiResult =
    post("/api/auth3/guest_invites/${urlEncode(inviteId)}/revoke", "{}", ApiTimeoutProfile.GUEST)

  suspend fun validateGuestInvite(token: String): ApiResult =
    get("/api/guest/invite/validate?token=${urlEncode(token.trim())}", ApiTimeoutProfile.GUEST)

  suspend fun redeemGuestInvite(token: String): ApiResult =
    post("/api/guest/redeem", SimpleJson.stringify(mapOf("token" to token.trim())), ApiTimeoutProfile.GUEST)

  // Devices / State / HouseMode / Sensors
  suspend fun getState(): ApiResult = get("/api/state", ApiTimeoutProfile.STATE)

  suspend fun controlDevice(
    deviceId: String,
    action: String,
    targetState: String,
    clientId: String,
    clientSeq: Long,
    clientTsMs: Long,
    requestId: String,
  ): ApiResult = post(
    "/api/device",
    SimpleJson.stringify(
      mapOf(
        "device_id" to deviceId,
        "action" to action,
        "target_state" to targetState,
        "state" to targetState,
        "client_id" to clientId,
        "client_seq" to clientSeq,
        "client_ts_ms" to clientTsMs,
        "request_id" to requestId,
        "source" to "ANDROID_APP",
      )
    ),
    ApiTimeoutProfile.DEVICE_CONTROL,
  )

  suspend fun getHouseMode(): ApiResult = get("/api/house_mode", ApiTimeoutProfile.STATE)

  suspend fun setHouseMode(mode: String): ApiResult =
    post("/api/house_mode", SimpleJson.stringify(mapOf("mode" to mode)), ApiTimeoutProfile.STATE)

  suspend fun setServerMode(serverConnected: Boolean): ApiResult = post(
    "/api/server_mode",
    SimpleJson.stringify(mapOf("server_connected" to serverConnected)),
    ApiTimeoutProfile.STATE,
  )

  suspend fun updateDht11(tempC: Double, humidityPct: Double): ApiResult = post(
    "/api/dht11",
    SimpleJson.stringify(mapOf("temp_c" to tempC, "humidity_pct" to humidityPct)),
    ApiTimeoutProfile.STATE,
  )

  suspend fun updateSoilMoisture(soilMoisturePct: Double): ApiResult = post(
    "/api/soil_moisture",
    SimpleJson.stringify(mapOf("soil_moisture_pct" to soilMoisturePct)),
    ApiTimeoutProfile.STATE,
  )

  suspend fun updateSoundSensor(soundDetected: Boolean): ApiResult = post(
    "/api/sound_sensor",
    SimpleJson.stringify(mapOf("sound_detected" to soundDetected)),
    ApiTimeoutProfile.STATE,
  )

  suspend fun sendTextCommand(text: String, confirmToken: String? = null): ApiResult {
    val payload = LinkedHashMap<String, Any?>(
      mapOf(
        "text" to text.trim(),
        "source" to "Android App",
      )
    )
    if (!confirmToken.isNullOrBlank()) payload["confirm_token"] = confirmToken.trim()
    return post("/api/text_command", SimpleJson.stringify(payload), ApiTimeoutProfile.VOICE_AOEDE)
  }

  // Automation & Confirmation
  suspend fun confirmAutomation(confirmToken: String, confirmed: Boolean): ApiResult {
    val payload = LinkedHashMap<String, Any?>(
      mapOf(
        "confirm_token" to confirmToken.trim(),
        "confirmed" to confirmed,
      )
    )
    if (!confirmed) payload["decision"] = "cancel"
    return post("/api/automation/confirm", SimpleJson.stringify(payload), ApiTimeoutProfile.AUTOMATION)
  }

  suspend fun createTimer(
    deviceId: String,
    action: String,
    hours: Double = 0.0,
    minutes: Double = 0.0,
    seconds: Double = 0.0,
    repeat: String = "once",
    confirmToken: String? = null,
  ): ApiResult {
    val payload = LinkedHashMap<String, Any?>(
      mapOf(
        "device_id" to deviceId,
        "action" to action,
        "hours" to hours,
        "minutes" to minutes,
        "seconds" to seconds,
        "repeat" to repeat,
      )
    )
    if (!confirmToken.isNullOrBlank()) payload["confirm_token"] = confirmToken.trim()
    return post("/api/timers", SimpleJson.stringify(payload), ApiTimeoutProfile.AUTOMATION)
  }

  suspend fun updateTimer(
    timerId: String,
    patchBodyJson: String,
  ): ApiResult = patch("/api/timers/${urlEncode(timerId)}", patchBodyJson, ApiTimeoutProfile.AUTOMATION)

  suspend fun deleteTimer(timerId: String, confirmToken: String? = null): ApiResult {
    val body = confirmToken?.takeIf { it.isNotBlank() }?.let { SimpleJson.stringify(mapOf("confirm_token" to it.trim())) }
    return delete("/api/timers/${urlEncode(timerId)}", body, ApiTimeoutProfile.AUTOMATION)
  }

  suspend fun createMobileSchedule(deviceId: String, action: String, seconds: Int): ApiResult = post(
    "/api/mobile/schedule",
    SimpleJson.stringify(mapOf("device_id" to deviceId, "action" to action, "seconds" to seconds)),
    ApiTimeoutProfile.AUTOMATION,
  )

  suspend fun createSchedule(
    deviceId: String,
    action: String,
    timeHhmm: String,
    scheduleType: String = "once",
    weekdays: List<Int> = emptyList(),
    runDateVn: String = "",
    label: String = "",
    confirmToken: String? = null,
  ): ApiResult {
    val payload = LinkedHashMap<String, Any?>(
      mapOf(
        "device_id" to deviceId,
        "action" to action,
        "time_hhmm" to timeHhmm.trim(),
        "schedule_type" to scheduleType.trim(),
      )
    )
    if (weekdays.isNotEmpty()) payload["weekdays"] = weekdays.distinct().filter { it in 0..6 }
    if (runDateVn.isNotBlank()) payload["run_date_vn"] = runDateVn.trim()
    if (label.isNotBlank()) payload["label"] = label.trim()
    if (!confirmToken.isNullOrBlank()) payload["confirm_token"] = confirmToken.trim()
    return post("/api/schedules", SimpleJson.stringify(payload), ApiTimeoutProfile.AUTOMATION)
  }

  suspend fun updateSchedule(scheduleId: String, patchBodyJson: String): ApiResult =
    patch("/api/schedules/${urlEncode(scheduleId)}", patchBodyJson, ApiTimeoutProfile.AUTOMATION)

  suspend fun deleteSchedule(scheduleId: String, confirmToken: String? = null): ApiResult {
    val body = confirmToken?.takeIf { it.isNotBlank() }?.let { SimpleJson.stringify(mapOf("confirm_token" to it.trim())) }
    return delete("/api/schedules/${urlEncode(scheduleId)}", body, ApiTimeoutProfile.AUTOMATION)
  }

  suspend fun createRuleJson(ruleBodyJson: String, isCompound: Boolean = false): ApiResult {
    val path = if (isCompound) "/api/compound_rules" else "/api/rules"
    return post(path, ruleBodyJson, ApiTimeoutProfile.AUTOMATION)
  }

  suspend fun updateRuleJson(ruleId: String, patchBodyJson: String, isCompound: Boolean = false): ApiResult {
    val path = if (isCompound) "/api/compound_rules/${urlEncode(ruleId)}" else "/api/rules/${urlEncode(ruleId)}"
    return patch(path, patchBodyJson, ApiTimeoutProfile.AUTOMATION)
  }

  suspend fun deleteRule(ruleId: String, isCompound: Boolean = false, confirmToken: String? = null): ApiResult {
    val path = if (isCompound) "/api/compound_rules/${urlEncode(ruleId)}" else "/api/rules/${urlEncode(ruleId)}"
    val body = confirmToken?.takeIf { it.isNotBlank() }?.let { SimpleJson.stringify(mapOf("confirm_token" to it.trim())) }
    return delete(path, body, ApiTimeoutProfile.AUTOMATION)
  }

  suspend fun createScene(sceneBodyJson: String): ApiResult =
    post("/api/scenes", sceneBodyJson, ApiTimeoutProfile.AUTOMATION)

  suspend fun updateScene(sceneId: String, sceneBodyJson: String): ApiResult =
    put("/api/scenes/${urlEncode(sceneId)}", sceneBodyJson, ApiTimeoutProfile.AUTOMATION)

  suspend fun deleteScene(sceneId: String, confirmToken: String? = null): ApiResult {
    val body = confirmToken?.takeIf { it.isNotBlank() }?.let { SimpleJson.stringify(mapOf("confirm_token" to it.trim())) }
    return delete("/api/scenes/${urlEncode(sceneId)}", body, ApiTimeoutProfile.AUTOMATION)
  }

  suspend fun runScene(sceneId: String): ApiResult =
    post("/api/scenes/${urlEncode(sceneId)}/run", "{}", ApiTimeoutProfile.AUTOMATION)

  suspend fun resetAutomation(
    scope: String,
    clearAllUsers: Boolean = false,
    confirmToken: String? = null,
  ): ApiResult {
    val payload = LinkedHashMap<String, Any?>(
      mapOf(
        "scope" to scope.trim(),
        "clear_all_users" to clearAllUsers,
      )
    )
    if (!confirmToken.isNullOrBlank()) payload["confirm_token"] = confirmToken.trim()
    return post("/api/automation/reset", SimpleJson.stringify(payload), ApiTimeoutProfile.AUTOMATION)
  }

  // Voice & Aoede
  suspend fun sendVoiceCommand(
    pcm16kB64: String,
    text: String = "",
    sampleRate: Int = 16000,
    confirmToken: String? = null,
  ): ApiResult {
    val payload = LinkedHashMap<String, Any?>(
      mapOf(
        "sample_rate" to sampleRate,
        "source" to "Android App",
      )
    )
    if (pcm16kB64.isNotBlank()) payload["pcm16k_b64"] = pcm16kB64
    if (text.isNotBlank()) payload["text"] = text.trim()
    if (!confirmToken.isNullOrBlank()) payload["confirm_token"] = confirmToken.trim()
    return post("/api/voice_command", SimpleJson.stringify(payload), ApiTimeoutProfile.VOICE_AOEDE)
  }

  suspend fun fetchAoedePhrase(phrase: String): ApiResult = post(
    "/api/voice/aoede_phrase",
    SimpleJson.stringify(mapOf("phrase" to phrase.trim())),
    ApiTimeoutProfile.VOICE_AOEDE,
  )

  // Logs & KB
  suspend fun getLogsDashboard(category: String = "", query: String = ""): ApiResult {
    val params = ArrayList<String>()
    if (category.isNotBlank() && !category.equals("ALL", ignoreCase = true)) {
      params.add("category=${urlEncode(category.trim())}")
    }
    if (query.isNotBlank()) {
      params.add("q=${urlEncode(query.trim())}")
    }
    val qs = if (params.isEmpty()) "" else "?${params.joinToString("&")}"
    return get("/api/logs/dashboard$qs", ApiTimeoutProfile.LOGS)
  }

  suspend fun addKnowledgeItem(
    topic: String,
    content: String,
    keywords: String = "",
    minTier: Int = 3,
  ): ApiResult = post(
    "/api/logs/knowledge/add",
    SimpleJson.stringify(
      mapOf(
        "topic" to topic.trim(),
        "content" to content.trim(),
        "keywords" to keywords.trim(),
        "min_tier" to minTier,
      )
    ),
    ApiTimeoutProfile.LOGS,
  )

  // Manuals & Realtime Ticket
  suspend fun getManualV7Manifest(): ApiResult =
    get("/api/manual-v7/manifest", ApiTimeoutProfile.MANUAL)

  suspend fun issueWsTicket(): ApiResult =
    post("/api/auth/ws_ticket", "{}", ApiTimeoutProfile.WS_TICKET)

  // ---------------------------------------------------------------------------
  // Internal helpers
  // ---------------------------------------------------------------------------

  private fun buildRequestHeaders(
    method: String,
    body: String?,
    extraHeaders: Map<String, String>,
  ): Map<String, String> {
    val out = LinkedHashMap<String, String>()
    out["Accept"] = "application/json"
    if (method in setOf("POST", "PUT", "PATCH") || body != null) {
      out["Content-Type"] = "application/json; charset=utf-8"
    }
    val token = sessionStorage.getSessionToken().trim()
    if (token.isNotEmpty()) {
      out["X-Session-Token"] = token
    }
    val cookies = sessionStorage.getCookiesMap()
    if (cookies.isNotEmpty()) {
      out["Cookie"] = cookies.entries.joinToString("; ") { "${it.key}=${it.value}" }
    }
    for ((k, v) in extraHeaders) {
      out[k] = v
    }
    return out
  }

  private fun persistSetCookies(result: ApiResult) {
    val setCookieHeaders = result.headerValues("Set-Cookie")
    if (setCookieHeaders.isEmpty()) return
    val parsed = LinkedHashMap<String, String>()
    for (raw in setCookieHeaders) {
      val nameValue = raw.substringBefore(';').trim()
      val eq = nameValue.indexOf('=')
      if (eq <= 0) continue
      val name = nameValue.substring(0, eq).trim()
      val value = nameValue.substring(eq + 1).trim()
      val lowerAttrs = raw.lowercase(Locale.ROOT)
      if (lowerAttrs.contains("max-age=0") || value.isEmpty() || value == "\"\"") {
        parsed[name] = ""
      } else {
        parsed[name] = value
      }
    }
    if (parsed.isNotEmpty()) {
      sessionStorage.mergeCookies(parsed)
    }
  }

  private fun handleStatusSideEffects(path: String, result: ApiResult) {
    if (result.statusCode == 401 && !isPublicUnauthExemptPath(path)) {
      onUnauthorized?.invoke(path, result)
    } else if (result.statusCode == 429) {
      onRateLimited?.invoke(path, result.retryAfterSeconds(), result)
    }
  }

  private fun isPublicUnauthExemptPath(path: String): Boolean {
    val cleanPath = path.substringBefore('?')
    return cleanPath in UNAUTH_EXEMPT_PATHS
  }

  companion object {
    val DEFAULT_BASE_URLS: List<String> = listOf(
      "http://127.0.0.1:8088",
      "http://10.0.2.2:8088",
      "https://laptop-6i654f8c.tail3020d6.ts.net",
    )

    private val UNAUTH_EXEMPT_PATHS = setOf(
      "/api/auth3/layer1_login",
      "/api/auth3/layer2_send_otp",
      "/api/auth3/layer2_verify_otp",
      "/api/auth3/register_or_set_password",
      "/api/auth3/forgot_password_send_otp",
      "/api/auth3/forgot_password_reset",
      "/api/auth3/logout",
      "/api/guest/invite/validate",
      "/api/guest/redeem",
      "/api/version",
      "/api/health",
      "/api/manual-v7/manifest",
    )

    internal fun urlEncode(raw: String): String =
      URLEncoder.encode(raw, "UTF-8").replace("+", "%20")
  }
}
