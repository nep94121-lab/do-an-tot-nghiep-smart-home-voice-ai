package vn.edu.hust.seee.smarthome.ui.main.models

import java.util.Locale
import kotlin.math.max
import kotlin.math.roundToInt

// =============================================================================
// LEGACY-COMPATIBLE MODELS (Preserved for existing Tabs & MainScreenViewModelTest)
// =============================================================================

data class HardwareDevice(
  val serverId: String,
  val name: String,
  val pinInfo: String,
  val icon: String,
  val onLabel: String,
  val offLabel: String,
  val tier1Only: Boolean = (serverId == "main_door" || serverId == "alarm_siren"),
  val gpio: String = "",
  val minTier: Int = if (serverId == "main_door" || serverId == "alarm_siren") 1 else 3,
  val hint: String = "",
)

data class EnrolledVoiceProfile(
  val name: String,
  val email: String,
  val rolePasswordSeed: String,
  val tier: Int,
  val roleLabel: String,
  val targetF0Hz: Double,
)

data class CountdownTimerItem(
  val id: String,
  val deviceId: String,
  val deviceName: String,
  val targetStateOn: Boolean,
  val remainingSeconds: Int,
  val action: String = if (targetStateOn) "turn_on" else "turn_off",
  val actionVi: String = if (targetStateOn) "Bật" else "Tắt",
  val remainingLabel: String = "",
  val repeat: String = "once",
  val targetVnTime: String = "",
  val reason: String = "",
  val label: String = "",
  val ownerId: String = "",
  val ownerName: String = "",
  val ownerTier: Int = 1,
  val delaySeconds: Int = remainingSeconds,
  val fireAtEpoch: Double = 0.0,
)

typealias TimerItem = CountdownTimerItem

data class ClockScheduleItem(
  val id: String,
  val scheduleId: String = id,
  val deviceId: String,
  val deviceName: String,
  val action: String,
  val actionVi: String = "",
  val timeHhmm: String,
  val scheduleType: String = "once",
  val runDateVn: String = "",
  val timezone: String = "Asia/Saigon",
  val enabled: Boolean = true,
  val lastFiredDateVn: String = "",
  val label: String = "",
  val ownerUserId: String = "",
  val ownerName: String = "",
  val ownerTier: Int = 1,
  val weekdays: List<Int> = emptyList(),
  val repeat: String = scheduleType,
  val weekdaysCsv: String = "",
)

data class AutomationRuleItem(
  val id: String,
  val ruleId: String = id,
  val whenDeviceId: String,
  val whenDeviceName: String,
  val whenState: String,
  val thenDeviceId: String,
  val thenDeviceName: String,
  val thenAction: String,
  val elseDeviceId: String = "",
  val elseDeviceName: String = "",
  val elseAction: String = "",
  val delaySeconds: Double = 0.0,
  val enabled: Boolean = true,
  val label: String = "",
  val ownerUserId: String = "",
  val ownerName: String = "",
  val ownerTier: Int = 1,
)

data class CustomSceneStep(
  val deviceId: String,
  val action: String,
)

data class CustomSceneItem(
  val id: String,
  val commandId: String = id,
  val phrase: String,
  val phraseNorm: String = "",
  val steps: List<CustomSceneStep> = emptyList(),
  val stepsSummary: String = "",
  val enabled: Boolean = true,
  val ownerUserId: String = "",
  val ownerName: String = "",
  val ownerTier: Int = 1,
)

typealias SceneItem = CustomSceneItem

data class AutomationSnapshotState(
  val activeTimers: List<CountdownTimerItem> = emptyList(),
  val clockSchedules: List<ClockScheduleItem> = emptyList(),
  val automationRules: List<AutomationRuleItem> = emptyList(),
  val customScenes: List<CustomSceneItem> = emptyList(),
  val compoundRules: List<CompoundRuleItem> = emptyList(),
)

fun canonicalDeviceAction(deviceId: String, turnOn: Boolean): String {
  return if (deviceId == "main_door") {
    if (turnOn) "open" else "close"
  } else {
    if (turnOn) "turn_on" else "turn_off"
  }
}

fun canonicalWhenState(deviceId: String, active: Boolean): String {
  return if (deviceId == "main_door") {
    if (active) "OPEN" else "CLOSED"
  } else {
    if (active) "ON" else "OFF"
  }
}

fun formatDeviceActionLabel(deviceId: String, deviceName: String, action: String): String {
  val normAction = action.trim().lowercase(Locale.ROOT)
  val verb = when {
    deviceId == "main_door" && (normAction == "open" || normAction == "turn_on") -> "Mở"
    deviceId == "main_door" -> "Khóa"
    normAction == "open" || normAction == "turn_on" -> "Bật"
    else -> "Tắt"
  }
  return "$verb ${deviceName.ifBlank { deviceId }}"
}

data class AuthTestCaseItem(
  val testId: String,
  val title: String,
  val description: String,
  val resultText: String,
  val passed: Boolean,
)

data class CapturedVoiceSample(
  val f0Hz: Double,
  val pcm16kBase64: String,
)

data class BoardHealthState(
  val nodeId: String = "esp8266_node_01",
  val online: Boolean = true,
  val statusVi: String = "Đang kết nối",
  val lastSeenVi: String = "",
  val offlineResyncCount: Int = 0,
  val status: String = if (online) "ONLINE" else "OFFLINE",
  val lastSeenAgeSec: Double = 0.0,
  val heartbeatTimeoutSec: Double = 30.0,
  val wifiRssiDbm: Int = -52,
)

typealias BoardHealth = BoardHealthState

// =============================================================================
// EXPANDED DOMAIN MODELS (SPEC v3.9.0 - Sections 4.2 to 4.6)
// =============================================================================

data class DeviceItem(
  val id: String,
  val name: String,
  val room: String,
  val gpio: String,
  val icon: String,
  val onLabel: String,
  val offLabel: String,
  val minTier: Int,
  val state: String = if (id == "main_door") "CLOSED" else "OFF",
  val isOn: Boolean = false,
  val version: Long = 0L,
  val lastClientId: String = "",
  val lastClientSeq: Long = 0L,
  val boardOnline: Boolean = true,
  val connectivityStatus: String = "ONLINE",
  val connectivityLabelVi: String = "Đang kết nối",
  val lastSeenVi: String = "",
  val hint: String = "",
) {
  fun toHardwareDevice(): HardwareDevice = HardwareDevice(
    serverId = id,
    name = name,
    pinInfo = room,
    icon = icon,
    onLabel = onLabel,
    offLabel = offLabel,
    tier1Only = minTier <= 1,
    gpio = gpio,
    minTier = minTier,
    hint = hint,
  )
}

val DEFAULT_DEVICE_CATALOG: List<DeviceItem> = listOf(
  DeviceItem(
    id = "living_room_light",
    name = "Đèn phòng khách",
    room = "Phòng khách",
    gpio = "D0 / GPIO16",
    icon = "lamp",
    onLabel = "Đang bật",
    offLabel = "Đang tắt",
    minTier = 3,
  ),
  DeviceItem(
    id = "bedroom_light",
    name = "Đèn phòng ngủ",
    room = "Phòng ngủ",
    gpio = "D4 / GPIO2",
    icon = "lamp",
    onLabel = "Đang bật",
    offLabel = "Đang tắt",
    minTier = 3,
  ),
  DeviceItem(
    id = "main_door",
    name = "Cửa chính",
    room = "Lối vào",
    gpio = "D1 / GPIO5",
    icon = "door",
    onLabel = "Đang mở",
    offLabel = "Đang khóa",
    minTier = 1,
  ),
  DeviceItem(
    id = "garden_pump",
    name = "Máy bơm tưới cây",
    room = "Sân vườn",
    gpio = "D6 / GPIO12",
    icon = "drop",
    onLabel = "Đang bật",
    offLabel = "Đang tắt",
    minTier = 2,
    hint = "Độ ẩm đất <40% tự bơm, >=70% tự tắt",
  ),
  DeviceItem(
    id = "alarm_siren",
    name = "Còi báo động",
    room = "Toàn nhà",
    gpio = "D8 / GPIO15",
    icon = "bell",
    onLabel = "Đang bật",
    offLabel = "Đang tắt",
    minTier = 1,
  ),
  DeviceItem(
    id = "speaker_amp",
    name = "Nguồn mạch loa PAM8403",
    room = "Phòng khách",
    gpio = "D7 / GPIO13 + PWM D3/GPIO0",
    icon = "speaker",
    onLabel = "Đang bật",
    offLabel = "Đang tắt",
    minTier = 2,
  ),
)

data class DeviceControlState(
  val seq: Long = 0L,
  val lastConfirmedSeq: Long = 0L,
  val lastVersion: Long = 0L,
  val confirmedState: Boolean = false,
  val desiredState: Boolean = false,
  val serverKnownState: Boolean = false,
  val serverKnownVersion: Long = 0L,
  val pendingCount: Int = 0,
  val lastPendingAtMs: Long = 0L,
) {
  fun hasActivePending(nowMs: Long, holdWindowMs: Long = 2500L): Boolean {
    return pendingCount > 0 || (lastPendingAtMs > 0L && (nowMs - lastPendingAtMs) < holdWindowMs)
  }
}

enum class HouseMode(val apiValue: String, val labelVi: String) {
  HOME("HOME", "Ở nhà"),
  AWAY("AWAY", "Vắng nhà");

  companion object {
    fun fromString(raw: String?): HouseMode {
      return when (raw?.trim()?.uppercase(Locale.ROOT)) {
        "AWAY", "VANG_NHA", "VANG", "ABSENT", "OUT" -> AWAY
        else -> HOME
      }
    }
  }
}

data class SystemPolicies(
  val tier2CanOverrideTier1: Boolean = false,
  val tier3CanCustomRules: Boolean = false,
  val requireRuleConfirmation: Boolean = true,
)

data class SensorSnapshot(
  val temperatureC: Double = 28.5,
  val humidityPct: Double = 65.0,
  val heatIndexC: Double = 28.5,
  val soilMoisturePct: Double = 62.0,
  val soilStatus: String = "Đủ ẩm",
  val soundDetected: Boolean = false,
  val soundStatus: String = "Yên tĩnh",
  val soundEventCount: Int = 0,
  val soundLastEventAt: Double = 0.0,
  val soundPin: String = "D5 (GPIO 14)",
)

data class CompoundCondition(
  val source: String,
  val operator: String = "",
  val value: Double? = null,
  val hysteresis: Double? = null,
  val state: String = "",
  val startHhmm: String = "",
  val endHhmm: String = "",
  val weekdays: List<Int> = emptyList(),
)

data class CompoundAction(
  val deviceId: String,
  val action: String,
)

data class CompoundRuleItem(
  val id: String,
  val ruleId: String = id,
  val name: String = "",
  val logic: String = "AND",
  val conditions: List<CompoundCondition> = emptyList(),
  val actions: List<CompoundAction> = emptyList(),
  val elseActions: List<CompoundAction> = emptyList(),
  val cooldownSeconds: Double = 10.0,
  val hysteresis: Double? = null,
  val enabled: Boolean = true,
  val label: String = "",
  val ownerUserId: String = "",
  val ownerName: String = "",
  val ownerTier: Int = 1,
  val lastFiredAt: Double = 0.0,
  val lastMatched: Boolean = false,
)

data class PendingConfirmationState(
  val token: String,
  val summary: String,
  val expiresAtMs: Long,
  val source: String = "",
  val actionKind: String = "",
)

val INVITE_DURATION_PRESETS: List<Pair<String, String>> = listOf(
  "10m" to "10 phút",
  "1h" to "1 giờ",
  "1d" to "1 ngày",
  "2d" to "2 ngày",
  "1w" to "1 tuần",
  "1m" to "1 tháng",
  "1y" to "1 năm",
)

val VALID_INVITE_DURATION_CODES: Set<String> = INVITE_DURATION_PRESETS.map { it.first }.toSet()

data class GuestInviteItem(
  val inviteId: String,
  val token: String = "",
  val url: String = "",
  val qrSvg: String = "",
  val expiresAt: Double = 0.0,
  val durationCode: String = "1d",
  val durationLabel: String = "1 ngày",
  val durationSeconds: Long = 86400L,
  val tier: Int = 3,
  val role: String = if (tier == 2) "MEMBER" else "CHILD_GUEST",
  val status: String = "ACTIVE",
  val revoked: Boolean = false,
  val guestName: String = "",
  val redeemCount: Int = 0,
  val createdAt: Double = 0.0,
  val ttlRemainingSec: Long = 0L,
)

data class FamilyAllowlistItem(
  val email: String,
  val tier: Int,
  val role: String = if (tier == 2) "MEMBER" else "CHILD_GUEST",
  val roleLabel: String = "",
  val addedBy: String = "",
  val addedAt: String = "",
  val status: String = "ACTIVE",
)

data class MemberOverviewItem(
  val accountId: String,
  val userId: String = accountId,
  val email: String,
  val displayName: String,
  val tier: Int,
  val role: String,
  val roleLabel: String = "",
  val permissionActive: Boolean = true,
  val permissionStatus: String = "ACTIVE",
  val canCreateLinks: Boolean = (tier <= 1),
  val googleLinked: Boolean = false,
  val voiceVerified: Boolean = false,
  val voiceEnrolled: Boolean = false,
  val layer2Verified: Boolean = false,
  val layer3Verified: Boolean = false,
)

data class AuditLogItem(
  val time: String,
  val event: String,
  val eventType: String = "event",
  val actor: String = "Hệ thống",
  val detail: String = "",
  val level: String = "INFO",
  val category: String = "SYSTEM",
  val tier: Int = 1,
)

data class SqliteWalInfo(
  val journalMode: String = "WAL",
  val sizeKb: Double = 0.0,
  val tables: Map<String, Int> = emptyMap(),
)

data class AutomationDatabaseStats(
  val activeTimersCount: Int = 0,
  val wordMappingsCount: Int = 0,
  val customAliasesCount: Int = 0,
  val ifElseRulesCount: Int = 0,
  val systemDirectivesCount: Int = 0,
)

data class KnowledgeBaseItem(
  val topic: String,
  val content: String,
  val keywords: String = "",
  val minTier: Int = 3,
)

data class ConnectionPoolItem(
  val poolName: String,
  val status: String,
  val latencyMs: Double = 0.0,
)

data class LogsDashboardState(
  val serverTimeVn: String = "",
  val totalLogs: Int = 0,
  val auditLogs: List<AuditLogItem> = emptyList(),
  val sqliteWal: SqliteWalInfo = SqliteWalInfo(),
  val automationDatabase: AutomationDatabaseStats = AutomationDatabaseStats(),
  val knowledgeBase: List<KnowledgeBaseItem> = emptyList(),
  val connectionPools: List<ConnectionPoolItem> = emptyList(),
)

data class ManualV7Page(
  val pageNumber: Int,
  val filename: String,
  val title: String = "Trang $pageNumber",
  val imagePath: String = "/manual-v7/pages/$filename",
  val caption: String = "",
)

data class ManualV7Manifest(
  val version: String = "v7",
  val totalPages: Int = 56,
  val assetsReady: Boolean = false,
  val pdfUrl: String = "/huong-dan-lap/download.pdf",
  val pages: List<ManualV7Page> = emptyList(),
)

data class ParsedSnapshot(
  val revisionSeq: Long = 0L,
  val revisionTsNs: Long = 0L,
  val vnTimeNow: String = "",
  val serverConnected: Boolean = true,
  val houseMode: HouseMode = HouseMode.HOME,
  val currentUserId: String = "",
  val currentUserName: String = "",
  val currentUserEmail: String = "",
  val currentTier: Int = 0,
  val role: String = "UNKNOWN",
  val authenticated: Boolean = false,
  val allowedDeviceIds: List<String> = emptyList(),
  val systemPolicies: SystemPolicies = SystemPolicies(),
  val boardHealth: BoardHealthState = BoardHealthState(),
  val sensors: SensorSnapshot = SensorSnapshot(),
  val devices: List<DeviceItem> = emptyList(),
  val timers: List<CountdownTimerItem> = emptyList(),
  val schedules: List<ClockScheduleItem> = emptyList(),
  val automationRules: List<AutomationRuleItem> = emptyList(),
  val compoundRules: List<CompoundRuleItem> = emptyList(),
  val scenes: List<CustomSceneItem> = emptyList(),
)

// =============================================================================
// PURE HELPER FUNCTIONS (JVM-safe, unit-testable without Android dependencies)
// =============================================================================

private val EMAIL_REGEX = Regex("^[A-Za-z0-9._%+\\-]+@[A-Za-z0-9.\\-]+\\.[A-Za-z]{2,}$")
private val PIN_4_REGEX = Regex("^\\d{4}$")
private val OTP_6_REGEX = Regex("^\\d{6}$")

fun isValidEmail(email: String): Boolean = EMAIL_REGEX.matches(email.trim())

fun isValidFourDigitPin(pin: String): Boolean = PIN_4_REGEX.matches(pin.trim())

fun isValidSixDigitOtp(otp: String): Boolean = OTP_6_REGEX.matches(otp.trim())

/**
 * Trích xuất invite token từ chuỗi thô, đường dẫn `/guest?token=...`, hoặc URL đầy đủ.
 */
fun extractInviteToken(raw: String): String {
  val cleaned = raw.trim().trim('"', '\'', ' ')
  if (cleaned.isEmpty()) return ""

  // Thử tách query parameter token= / invite= / t=
  val queryIdx = cleaned.indexOf('?')
  val candidateQuery = when {
    queryIdx >= 0 -> cleaned.substring(queryIdx + 1)
    cleaned.startsWith("token=", ignoreCase = true) ||
      cleaned.startsWith("invite=", ignoreCase = true) ||
      cleaned.startsWith("t=", ignoreCase = true) -> cleaned
    else -> ""
  }
  if (candidateQuery.isNotEmpty()) {
    val noFragment = candidateQuery.substringBefore('#')
    for (part in noFragment.split('&')) {
      val eq = part.indexOf('=')
      if (eq > 0) {
        val key = part.substring(0, eq).trim().lowercase(Locale.ROOT)
        if (key == "token" || key == "invite" || key == "t") {
          val valRaw = part.substring(eq + 1).trim()
          val decoded = urlDecodeQueryValue(valRaw)
          if (decoded.isNotEmpty()) return decoded
        }
      }
    }
  }

  // Nếu là URL có path nhưng không có query (hoặc token đứng ở path segment cuối)
  if (cleaned.startsWith("http://", ignoreCase = true) ||
    cleaned.startsWith("https://", ignoreCase = true) ||
    cleaned.startsWith("/")
  ) {
    val withoutQuery = cleaned.substringBefore('?').substringBefore('#').trimEnd('/')
    val lastSeg = withoutQuery.substringAfterLast('/')
    if (lastSeg.startsWith("inv_") && lastSeg.contains('.')) {
      return lastSeg
    }
    return ""
  }

  return cleaned
}

private fun urlDecodeQueryValue(raw: String): String {
  if ('%' !in raw && '+' !in raw) return raw
  val sb = StringBuilder(raw.length)
  var i = 0
  while (i < raw.length) {
    val c = raw[i]
    when {
      c == '+' -> {
        sb.append(' ')
        i++
      }
      c == '%' && i + 2 < raw.length -> {
        val hex = raw.substring(i + 1, i + 3)
        val byteVal = hex.toIntOrNull(16)
        if (byteVal != null) {
          sb.append(byteVal.toChar())
          i += 3
        } else {
          sb.append(c)
          i++
        }
      }
      else -> {
        sb.append(c)
        i++
      }
    }
  }
  return sb.toString()
}

/**
 * Định dạng số giây đếm ngược:
 * - >= 3600s -> HH:MM:SS
 * - >= 60s -> MM:SS
 * - < 60s -> ${s}s
 */
fun formatCountdownSeconds(sec: Int): String {
  val safe = max(0, sec)
  return when {
    safe >= 3600 -> {
      val h = safe / 3600
      val m = (safe % 3600) / 60
      val s = safe % 60
      String.format(Locale.ROOT, "%02d:%02d:%02d", h, m, s)
    }
    safe >= 60 -> {
      val m = safe / 60
      val s = safe % 60
      String.format(Locale.ROOT, "%02d:%02d", m, s)
    }
    else -> "${safe}s"
  }
}

/**
 * Che email hiển thị theo chuẩn `k***@domain.com`.
 */
fun maskEmail(email: String): String {
  val trimmed = email.trim()
  val atIdx = trimmed.indexOf('@')
  if (atIdx <= 0 || atIdx >= trimmed.length - 1) return trimmed
  val local = trimmed.substring(0, atIdx)
  val domain = trimmed.substring(atIdx + 1)
  val first = local.firstOrNull() ?: '*'
  return "$first***@$domain"
}

// =============================================================================
// PURE-KOTLIN JSON CODEC (JVM hostTest safe, zero dependency on org.json stub)
// =============================================================================

object SimpleJson {
  fun parseObject(raw: String): Map<String, Any?>? {
    val parsed = parseValue(raw)
    @Suppress("UNCHECKED_CAST")
    return parsed as? Map<String, Any?>
  }

  fun parseArray(raw: String): List<Any?>? {
    val parsed = parseValue(raw)
    @Suppress("UNCHECKED_CAST")
    return parsed as? List<Any?>
  }

  fun parseValue(raw: String): Any? {
    val trimmed = raw.trim()
    if (trimmed.isEmpty()) return null
    val parser = JsonParser(trimmed)
    val value = parser.readValue()
    parser.skipWhitespace()
    return value
  }

  fun stringify(value: Any?): String {
    val sb = StringBuilder()
    writeJsonValue(sb, value)
    return sb.toString()
  }

  private fun writeJsonValue(sb: StringBuilder, value: Any?) {
    when (value) {
      null -> sb.append("null")
      is Boolean -> sb.append(if (value) "true" else "false")
      is Int, is Long -> sb.append(value.toString())
      is Float -> {
        if (value.isNaN() || value.isInfinite()) sb.append("0") else sb.append(value.toString())
      }
      is Double -> {
        if (value.isNaN() || value.isInfinite()) sb.append("0") else sb.append(value.toString())
      }
      is Number -> sb.append(value.toString())
      is String -> writeJsonString(sb, value)
      is Map<*, *> -> {
        sb.append('{')
        var first = true
        for ((k, v) in value) {
          if (!first) sb.append(',')
          first = false
          writeJsonString(sb, k?.toString() ?: "")
          sb.append(':')
          writeJsonValue(sb, v)
        }
        sb.append('}')
      }
      is Iterable<*> -> {
        sb.append('[')
        var first = true
        for (item in value) {
          if (!first) sb.append(',')
          first = false
          writeJsonValue(sb, item)
        }
        sb.append(']')
      }
      is IntArray -> {
        sb.append('[')
        value.forEachIndexed { idx, v ->
          if (idx > 0) sb.append(',')
          sb.append(v)
        }
        sb.append(']')
      }
      is Array<*> -> {
        sb.append('[')
        value.forEachIndexed { idx, v ->
          if (idx > 0) sb.append(',')
          writeJsonValue(sb, v)
        }
        sb.append(']')
      }
      else -> writeJsonString(sb, value.toString())
    }
  }

  private fun writeJsonString(sb: StringBuilder, s: String) {
    sb.append('"')
    for (ch in s) {
      when (ch) {
        '"' -> sb.append("\\\"")
        '\\' -> sb.append("\\\\")
        '\b' -> sb.append("\\b")
        '\u000C' -> sb.append("\\f")
        '\n' -> sb.append("\\n")
        '\r' -> sb.append("\\r")
        '\t' -> sb.append("\\t")
        else -> {
          if (ch.code < 0x20) {
            sb.append(String.format(Locale.ROOT, "\\u%04x", ch.code))
          } else {
            sb.append(ch)
          }
        }
      }
    }
    sb.append('"')
  }

  private class JsonParser(private val src: String) {
    private var pos = 0

    fun skipWhitespace() {
      while (pos < src.length && src[pos].isWhitespace()) {
        pos++
      }
    }

    fun readValue(): Any? {
      skipWhitespace()
      if (pos >= src.length) throw IllegalArgumentException("Unexpected end of JSON")
      return when (val ch = src[pos]) {
        '{' -> readObject()
        '[' -> readArray()
        '"' -> readString()
        't', 'f' -> readBoolean()
        'n' -> readNull()
        '-', in '0'..'9' -> readNumber()
        else -> throw IllegalArgumentException("Unexpected JSON char '$ch' at $pos")
      }
    }

    private fun readObject(): Map<String, Any?> {
      pos++ // '{'
      val map = LinkedHashMap<String, Any?>()
      skipWhitespace()
      if (pos < src.length && src[pos] == '}') {
        pos++
        return map
      }
      while (pos < src.length) {
        skipWhitespace()
        if (pos >= src.length || src[pos] != '"') {
          throw IllegalArgumentException("Expected object key string at $pos")
        }
        val key = readString()
        skipWhitespace()
        if (pos >= src.length || src[pos] != ':') {
          throw IllegalArgumentException("Expected ':' at $pos")
        }
        pos++
        val value = readValue()
        map[key] = value
        skipWhitespace()
        if (pos >= src.length) break
        when (src[pos]) {
          ',' -> pos++
          '}' -> {
            pos++
            return map
          }
          else -> throw IllegalArgumentException("Expected ',' or '}' at $pos")
        }
      }
      throw IllegalArgumentException("Unterminated JSON object")
    }

    private fun readArray(): List<Any?> {
      pos++ // '['
      val list = ArrayList<Any?>()
      skipWhitespace()
      if (pos < src.length && src[pos] == ']') {
        pos++
        return list
      }
      while (pos < src.length) {
        list.add(readValue())
        skipWhitespace()
        if (pos >= src.length) break
        when (src[pos]) {
          ',' -> pos++
          ']' -> {
            pos++
            return list
          }
          else -> throw IllegalArgumentException("Expected ',' or ']' at $pos")
        }
      }
      throw IllegalArgumentException("Unterminated JSON array")
    }

    private fun readString(): String {
      pos++ // '"'
      val sb = StringBuilder()
      while (pos < src.length) {
        val ch = src[pos++]
        when (ch) {
          '"' -> return sb.toString()
          '\\' -> {
            if (pos >= src.length) throw IllegalArgumentException("Unterminated escape")
            val esc = src[pos++]
            when (esc) {
              '"' -> sb.append('"')
              '\\' -> sb.append('\\')
              '/' -> sb.append('/')
              'b' -> sb.append('\b')
              'f' -> sb.append('\u000C')
              'n' -> sb.append('\n')
              'r' -> sb.append('\r')
              't' -> sb.append('\t')
              'u' -> {
                if (pos + 4 > src.length) throw IllegalArgumentException("Invalid unicode escape")
                val code = src.substring(pos, pos + 4).toInt(16)
                sb.append(code.toChar())
                pos += 4
              }
              else -> sb.append(esc)
            }
          }
          else -> sb.append(ch)
        }
      }
      throw IllegalArgumentException("Unterminated JSON string")
    }

    private fun readBoolean(): Boolean {
      return if (src.startsWith("true", pos)) {
        pos += 4
        true
      } else if (src.startsWith("false", pos)) {
        pos += 5
        false
      } else {
        throw IllegalArgumentException("Invalid boolean at $pos")
      }
    }

    private fun readNull(): Any? {
      if (src.startsWith("null", pos)) {
        pos += 4
        return null
      }
      throw IllegalArgumentException("Invalid null at $pos")
    }

    private fun readNumber(): Number {
      val start = pos
      if (src[pos] == '-') pos++
      while (pos < src.length && src[pos].isDigit()) pos++
      var isFloat = false
      if (pos < src.length && src[pos] == '.') {
        isFloat = true
        pos++
        while (pos < src.length && src[pos].isDigit()) pos++
      }
      if (pos < src.length && (src[pos] == 'e' || src[pos] == 'E')) {
        isFloat = true
        pos++
        if (pos < src.length && (src[pos] == '+' || src[pos] == '-')) pos++
        while (pos < src.length && src[pos].isDigit()) pos++
      }
      val token = src.substring(start, pos)
      return if (isFloat) {
        token.toDouble()
      } else {
        token.toLongOrNull() ?: token.toDouble()
      }
    }
  }
}

// =============================================================================
// JSON PARSING & SERIALIZATION HELPERS
// =============================================================================

internal fun Map<String, Any?>.str(key: String, default: String = ""): String {
  val v = this[key] ?: return default
  return v.toString()
}

internal fun Map<String, Any?>.bool(key: String, default: Boolean = false): Boolean {
  val v = this[key] ?: return default
  return when (v) {
    is Boolean -> v
    is Number -> v.toInt() != 0
    is String -> when (v.trim().lowercase(Locale.ROOT)) {
      "true", "1", "yes", "on" -> true
      "false", "0", "no", "off", "" -> false
      else -> default
    }
    else -> default
  }
}

internal fun Map<String, Any?>.intVal(key: String, default: Int = 0): Int {
  val v = this[key] ?: return default
  return when (v) {
    is Number -> v.toInt()
    is String -> v.trim().toDoubleOrNull()?.toInt() ?: default
    else -> default
  }
}

internal fun Map<String, Any?>.longVal(key: String, default: Long = 0L): Long {
  val v = this[key] ?: return default
  return when (v) {
    is Number -> v.toLong()
    is String -> v.trim().toDoubleOrNull()?.toLong() ?: default
    else -> default
  }
}

internal fun Map<String, Any?>.doubleVal(key: String, default: Double = 0.0): Double {
  val v = this[key] ?: return default
  return when (v) {
    is Number -> v.toDouble()
    is String -> v.trim().toDoubleOrNull() ?: default
    else -> default
  }
}

@Suppress("UNCHECKED_CAST")
internal fun Map<String, Any?>.obj(key: String): Map<String, Any?>? = this[key] as? Map<String, Any?>

@Suppress("UNCHECKED_CAST")
internal fun Map<String, Any?>.arr(key: String): List<Any?> = (this[key] as? List<Any?>).orEmpty()

private fun deviceMetaById(id: String): DeviceItem? = DEFAULT_DEVICE_CATALOG.firstOrNull { it.id == id }

fun parseSnapshotJson(jsonStr: String): ParsedSnapshot? {
  val root = try {
    SimpleJson.parseObject(jsonStr)
  } catch (_: Exception) {
    null
  } ?: return null

  val snapMap = root.obj("snapshot") ?: root
  return parseSnapshotMap(snapMap)
}

fun parseSnapshotMap(snap: Map<String, Any?>): ParsedSnapshot {
  val bhObj = snap.obj("board_health")
  val boardHealth = if (bhObj != null) {
    BoardHealthState(
      nodeId = bhObj.str("node_id", "esp8266_node_01"),
      online = bhObj.bool("online", true),
      statusVi = bhObj.str("status_vi", if (bhObj.bool("online", true)) "Đang kết nối" else "Mất kết nối"),
      lastSeenVi = bhObj.str("last_seen_vi", ""),
      offlineResyncCount = bhObj.intVal("offline_resync_count", 0),
      status = bhObj.str("status", if (bhObj.bool("online", true)) "ONLINE" else "OFFLINE"),
      lastSeenAgeSec = bhObj.doubleVal("last_seen_age_sec", 0.0),
      heartbeatTimeoutSec = bhObj.doubleVal("heartbeat_timeout_sec", 30.0),
      wifiRssiDbm = bhObj.intVal("wifi_rssi_dbm", -52),
    )
  } else {
    BoardHealthState()
  }

  val sensorsObj = snap.obj("sensors")
  val dhtObj = sensorsObj?.obj("dht11")
  val soilObj = sensorsObj?.obj("soil")
  val soundObj = sensorsObj?.obj("sound") ?: sensorsObj?.obj("ky037")
  val sensors = if (sensorsObj != null) {
    val temp = sensorsObj.doubleVal("temperature_c", dhtObj?.doubleVal("temp_c", 28.5) ?: 28.5)
    val hum = sensorsObj.doubleVal("humidity_pct", dhtObj?.doubleVal("humidity_pct", 65.0) ?: 65.0)
    val heatIdx = sensorsObj.doubleVal("heat_index_c", dhtObj?.doubleVal("heat_index_c", temp) ?: temp)
    val soilPct = sensorsObj.doubleVal("soil_moisture_pct", soilObj?.doubleVal("soil_moisture_pct", 62.0) ?: 62.0)
    val soundDet = sensorsObj.bool("sound_detected", soundObj?.bool("sound_detected", false) ?: false)
    SensorSnapshot(
      temperatureC = temp,
      humidityPct = hum,
      heatIndexC = heatIdx,
      soilMoisturePct = soilPct,
      soilStatus = sensorsObj.str("soil_status", if (soilPct < 40.0) "Đất khô" else "Đủ ẩm"),
      soundDetected = soundDet,
      soundStatus = sensorsObj.str("sound_status", if (soundDet) "Phát hiện tiếng động lớn" else "Yên tĩnh"),
      soundEventCount = sensorsObj.intVal("sound_event_count", soundObj?.intVal("event_count", 0) ?: 0),
      soundLastEventAt = sensorsObj.doubleVal("sound_last_event_at", soundObj?.doubleVal("last_event_at", 0.0) ?: 0.0),
      soundPin = sensorsObj.str("sound_pin", "D5 (GPIO 14)"),
    )
  } else {
    SensorSnapshot()
  }

  val polObj = snap.obj("system_policies")
  val policies = if (polObj != null) {
    SystemPolicies(
      tier2CanOverrideTier1 = polObj.bool("tier2_can_override_tier1", false),
      tier3CanCustomRules = polObj.bool("tier3_can_custom_rules", false),
      requireRuleConfirmation = polObj.bool("require_rule_confirmation", true),
    )
  } else {
    SystemPolicies()
  }

  val devices = parseDevicesList(snap["devices"])
  val allowedIds = snap.arr("allowed_device_ids")
    .mapNotNull { it?.toString()?.trim()?.takeIf { s -> s.isNotEmpty() } }
    .ifEmpty { devices.map { it.id } }

  val timers = snap.arr("timers").mapNotNull { item ->
    @Suppress("UNCHECKED_CAST")
    (item as? Map<String, Any?>)?.let { parseTimerMap(it) }
  }

  val schedules = snap.arr("schedules").mapNotNull { item ->
    @Suppress("UNCHECKED_CAST")
    (item as? Map<String, Any?>)?.let { parseScheduleMap(it) }
  }

  val simpleRules = snap.arr("automation_rules").mapNotNull { item ->
    @Suppress("UNCHECKED_CAST")
    (item as? Map<String, Any?>)?.let { parseAutomationRuleMap(it) }
  }

  val compoundRules = snap.arr("compound_rules").mapNotNull { item ->
    @Suppress("UNCHECKED_CAST")
    (item as? Map<String, Any?>)?.let { parseCompoundRuleMap(it) }
  }

  val rawScenes = snap.arr("scenes").ifEmpty { snap.arr("custom_commands") }
  val scenes = rawScenes.mapNotNull { item ->
    @Suppress("UNCHECKED_CAST")
    (item as? Map<String, Any?>)?.let { parseSceneMap(it) }
  }

  return ParsedSnapshot(
    revisionSeq = snap.longVal("revision_seq", snap.longVal("state_revision", 0L)),
    revisionTsNs = snap.longVal("revision_ts_ns", 0L),
    vnTimeNow = snap.str("vn_time_now", ""),
    serverConnected = snap.bool("server_connected", true),
    houseMode = HouseMode.fromString(snap.str("house_mode", "HOME")),
    currentUserId = snap.str("current_user_id", ""),
    currentUserName = snap.str("current_user_name", ""),
    currentUserEmail = snap.str("current_user_email", ""),
    currentTier = snap.intVal("current_tier", snap.intVal("tier", 0)),
    role = snap.str("role", "UNKNOWN"),
    authenticated = snap.bool("authenticated", false),
    allowedDeviceIds = allowedIds,
    systemPolicies = policies,
    boardHealth = boardHealth,
    sensors = sensors,
    devices = devices,
    timers = timers,
    schedules = schedules,
    automationRules = simpleRules,
    compoundRules = compoundRules,
    scenes = scenes,
  )
}

@Suppress("UNCHECKED_CAST")
private fun parseDevicesList(rawDevices: Any?): List<DeviceItem> {
  val list = when (rawDevices) {
    is List<*> -> rawDevices.mapNotNull { it as? Map<String, Any?> }
    is Map<*, *> -> rawDevices.values.mapNotNull { it as? Map<String, Any?> }
    else -> emptyList()
  }
  return list.mapNotNull { m ->
    val id = m.str("id").ifBlank { m.str("device_id") }.trim()
    if (id.isEmpty()) return@mapNotNull null
    val meta = deviceMetaById(id)
    val stateStr = m.str("state", if (id == "main_door") "CLOSED" else "OFF").uppercase(Locale.ROOT)
    val isOn = stateStr == "ON" || stateStr == "OPEN" || stateStr == "TRUE" || m.bool("is_on", false)
    DeviceItem(
      id = id,
      name = m.str("name", meta?.name ?: id),
      room = meta?.room ?: m.str("room", "Khác"),
      gpio = meta?.gpio ?: m.str("gpio", ""),
      icon = meta?.icon ?: "lamp",
      onLabel = meta?.onLabel ?: "Đang bật",
      offLabel = meta?.offLabel ?: "Đang tắt",
      minTier = meta?.minTier ?: 1,
      state = stateStr,
      isOn = isOn,
      version = m.longVal("version", 0L),
      lastClientId = m.str("last_client_id", ""),
      lastClientSeq = m.longVal("last_client_seq", 0L),
      boardOnline = m.bool("board_online", true),
      connectivityStatus = m.str("connectivity_status", "ONLINE"),
      connectivityLabelVi = m.str("connectivity_label_vi", "Đang kết nối"),
      lastSeenVi = m.str("last_seen_vi", ""),
      hint = meta?.hint ?: "",
    )
  }
}

fun parseTimerMap(m: Map<String, Any?>): CountdownTimerItem {
  val id = m.str("id").ifBlank { m.str("timer_id") }
  val devId = m.str("device_id")
  val meta = deviceMetaById(devId)
  val action = m.str("action", "turn_on").lowercase(Locale.ROOT)
  val targetOn = action == "turn_on" || action == "open"
  val rem = m.doubleVal("remaining_seconds", 0.0).roundToInt().coerceAtLeast(0)
  return CountdownTimerItem(
    id = id,
    deviceId = devId,
    deviceName = m.str("device_name", meta?.name ?: devId),
    targetStateOn = targetOn,
    remainingSeconds = rem,
    action = action,
    actionVi = m.str("action_vi", if (targetOn) "Bật" else "Tắt"),
    remainingLabel = m.str("remaining_label", formatCountdownSeconds(rem)),
    repeat = m.str("repeat", "once"),
    targetVnTime = m.str("target_vn_time", ""),
    reason = m.str("reason", ""),
    label = m.str("label", m.str("reason", "")),
    ownerId = m.str("owner_user_id", m.str("owner_id", "")),
    ownerName = m.str("owner_name", ""),
    ownerTier = m.intVal("owner_tier", 1),
    delaySeconds = m.doubleVal("delay_seconds", rem.toDouble()).roundToInt(),
    fireAtEpoch = m.doubleVal("fire_at", 0.0),
  )
}

fun parseScheduleMap(m: Map<String, Any?>): ClockScheduleItem {
  val id = m.str("schedule_id").ifBlank { m.str("id") }
  val devId = m.str("device_id")
  val meta = deviceMetaById(devId)
  val weekdays = m.arr("weekdays").mapNotNull {
    when (it) {
      is Number -> it.toInt()
      is String -> it.trim().toIntOrNull()
      else -> null
    }
  }.filter { it in 0..6 }
  val schedType = m.str("schedule_type", "once")
  return ClockScheduleItem(
    id = id,
    scheduleId = id,
    deviceId = devId,
    deviceName = m.str("device_name", meta?.name ?: devId),
    action = m.str("action", "turn_on"),
    actionVi = m.str("action_vi", ""),
    timeHhmm = m.str("time_hhmm", "00:00"),
    scheduleType = schedType,
    runDateVn = m.str("run_date_vn", ""),
    timezone = m.str("timezone", "Asia/Saigon"),
    enabled = m.bool("enabled", true),
    lastFiredDateVn = m.str("last_fired_date_vn", ""),
    label = m.str("label", ""),
    ownerUserId = m.str("owner_user_id", ""),
    ownerName = m.str("owner_name", ""),
    ownerTier = m.intVal("owner_tier", 1),
    weekdays = weekdays,
    repeat = m.str("repeat", if (weekdays.isNotEmpty()) "weekly" else schedType),
    weekdaysCsv = m.str("weekdays_csv", weekdays.joinToString(",")),
  )
}

fun parseAutomationRuleMap(m: Map<String, Any?>): AutomationRuleItem {
  val id = m.str("rule_id").ifBlank { m.str("id") }
  val wDev = m.str("when_device_id")
  val tDev = m.str("then_device_id")
  val eDev = m.str("else_device_id")
  return AutomationRuleItem(
    id = id,
    ruleId = id,
    whenDeviceId = wDev,
    whenDeviceName = m.str("when_device_name", deviceMetaById(wDev)?.name ?: wDev),
    whenState = m.str("when_state", "ON"),
    thenDeviceId = tDev,
    thenDeviceName = m.str("then_device_name", deviceMetaById(tDev)?.name ?: tDev),
    thenAction = m.str("then_action", "turn_on"),
    elseDeviceId = eDev,
    elseDeviceName = m.str("else_device_name", if (eDev.isNotEmpty()) deviceMetaById(eDev)?.name ?: eDev else ""),
    elseAction = m.str("else_action", ""),
    delaySeconds = m.doubleVal("delay_seconds", 0.0),
    enabled = m.bool("enabled", true),
    label = m.str("label", ""),
    ownerUserId = m.str("owner_user_id", m.str("owner_id", "")),
    ownerName = m.str("owner_name", ""),
    ownerTier = m.intVal("owner_tier", 1),
  )
}

@Suppress("UNCHECKED_CAST")
fun parseCompoundConditionMap(m: Map<String, Any?>): CompoundCondition {
  val weekdays = m.arr("weekdays").mapNotNull {
    when (it) {
      is Number -> it.toInt()
      is String -> it.trim().toIntOrNull()
      else -> null
    }
  }.filter { it in 0..6 }
  val rawVal = m["value"]
  val numVal = when (rawVal) {
    is Number -> rawVal.toDouble()
    is String -> rawVal.trim().toDoubleOrNull()
    else -> null
  }
  val rawHyst = m["hysteresis"]
  val hystVal = when (rawHyst) {
    is Number -> rawHyst.toDouble()
    is String -> rawHyst.trim().toDoubleOrNull()
    else -> null
  }
  return CompoundCondition(
    source = m.str("source", ""),
    operator = m.str("operator", m.str("op", "")),
    value = numVal,
    hysteresis = hystVal,
    state = m.str("state", ""),
    startHhmm = m.str("start_hhmm", m.str("start", "")),
    endHhmm = m.str("end_hhmm", m.str("end", "")),
    weekdays = weekdays,
  )
}

@Suppress("UNCHECKED_CAST")
fun parseCompoundRuleMap(m: Map<String, Any?>): CompoundRuleItem {
  val id = m.str("rule_id").ifBlank { m.str("id") }
  val conds = m.arr("conditions").mapNotNull { (it as? Map<String, Any?>)?.let(::parseCompoundConditionMap) }
  val acts = m.arr("actions").mapNotNull { item ->
    (item as? Map<String, Any?>)?.let {
      CompoundAction(deviceId = it.str("device_id"), action = it.str("action"))
    }
  }
  val elseActs = m.arr("else_actions").mapNotNull { item ->
    (item as? Map<String, Any?>)?.let {
      CompoundAction(deviceId = it.str("device_id"), action = it.str("action"))
    }
  }
  val rawHyst = m["hysteresis"]
  val hyst = when (rawHyst) {
    is Number -> rawHyst.toDouble()
    is String -> rawHyst.trim().toDoubleOrNull()
    else -> null
  }
  return CompoundRuleItem(
    id = id,
    ruleId = id,
    name = m.str("name", ""),
    logic = m.str("logic", "AND").uppercase(Locale.ROOT),
    conditions = conds,
    actions = acts,
    elseActions = elseActs,
    cooldownSeconds = m.doubleVal("cooldown_seconds", 10.0),
    hysteresis = hyst,
    enabled = m.bool("enabled", true),
    label = m.str("label", ""),
    ownerUserId = m.str("owner_user_id", m.str("owner_id", "")),
    ownerName = m.str("owner_name", ""),
    ownerTier = m.intVal("owner_tier", 1),
    lastFiredAt = m.doubleVal("last_fired_at", 0.0),
    lastMatched = m.bool("last_matched", false),
  )
}

@Suppress("UNCHECKED_CAST")
fun parseSceneMap(m: Map<String, Any?>): CustomSceneItem {
  val id = m.str("command_id").ifBlank { m.str("id") }
  val steps = m.arr("steps").mapNotNull { item ->
    (item as? Map<String, Any?>)?.let {
      CustomSceneStep(deviceId = it.str("device_id"), action = it.str("action"))
    }
  }
  return CustomSceneItem(
    id = id,
    commandId = id,
    phrase = m.str("phrase", ""),
    phraseNorm = m.str("phrase_norm", ""),
    steps = steps,
    stepsSummary = m.str("steps_summary", ""),
    enabled = m.bool("enabled", true),
    ownerUserId = m.str("owner_user_id", ""),
    ownerName = m.str("owner_name", ""),
    ownerTier = m.intVal("owner_tier", 1),
  )
}

fun serializeCompoundCondition(cond: CompoundCondition): Map<String, Any?> {
  val out = LinkedHashMap<String, Any?>()
  val src = cond.source.trim().lowercase(Locale.ROOT)
  out["source"] = src
  when (src) {
    "temp_sensor", "humidity_sensor", "soil_sensor" -> {
      if (cond.operator.isNotBlank() && cond.value != null) {
        out["operator"] = cond.operator.trim()
        out["value"] = cond.value
      } else if (cond.state.isNotBlank()) {
        out["state"] = cond.state.trim().uppercase(Locale.ROOT)
      }
      if (cond.hysteresis != null) {
        out["hysteresis"] = cond.hysteresis
      }
    }
    "time_window" -> {
      out["start_hhmm"] = cond.startHhmm.trim()
      out["end_hhmm"] = cond.endHhmm.trim()
      if (cond.weekdays.isNotEmpty()) {
        out["weekdays"] = cond.weekdays.distinct().filter { it in 0..6 }
      }
    }
    else -> {
      out["state"] = cond.state.trim().uppercase(Locale.ROOT)
    }
  }
  return out
}

fun serializeCompoundAction(act: CompoundAction): Map<String, Any?> = linkedMapOf(
  "device_id" to act.deviceId.trim().lowercase(Locale.ROOT),
  "action" to act.action.trim().lowercase(Locale.ROOT),
)

fun serializeCompoundRule(
  rule: CompoundRuleItem,
  confirmToken: String? = null,
): String {
  val payload = LinkedHashMap<String, Any?>()
  if (rule.name.isNotBlank()) payload["name"] = rule.name.trim()
  if (rule.label.isNotBlank()) payload["label"] = rule.label.trim()
  payload["logic"] = if (rule.logic.trim().uppercase(Locale.ROOT) == "OR") "OR" else "AND"
  payload["conditions"] = rule.conditions.map(::serializeCompoundCondition)
  payload["actions"] = rule.actions.map(::serializeCompoundAction)
  payload["else_actions"] = rule.elseActions.map(::serializeCompoundAction)
  payload["cooldown_seconds"] = rule.cooldownSeconds
  if (rule.hysteresis != null) payload["hysteresis"] = rule.hysteresis
  payload["enabled"] = rule.enabled
  if (!confirmToken.isNullOrBlank()) payload["confirm_token"] = confirmToken.trim()
  return SimpleJson.stringify(payload)
}

fun parseGuestInviteMap(m: Map<String, Any?>): GuestInviteItem {
  val revoked = m.bool("revoked", false)
  val expiresAt = m.doubleVal("expires_at", 0.0)
  val status = when {
    revoked -> "REVOKED"
    m.str("status", "").isNotBlank() -> m.str("status", "ACTIVE")
    else -> "ACTIVE"
  }
  val tier = m.intVal("tier", 3)
  return GuestInviteItem(
    inviteId = m.str("invite_id").ifBlank { m.str("jti") },
    token = m.str("token", ""),
    url = m.str("url", m.str("path", "")),
    qrSvg = m.str("qr_svg", ""),
    expiresAt = expiresAt,
    durationCode = m.str("duration_code", "1d"),
    durationLabel = m.str("duration_label", "1 ngày"),
    durationSeconds = m.longVal("duration_seconds", m.longVal("ttl_sec", 86400L)),
    tier = tier,
    role = m.str("role", if (tier == 2) "MEMBER" else "CHILD_GUEST"),
    status = status,
    revoked = revoked,
    guestName = m.str("guest_name", ""),
    redeemCount = m.intVal("redeem_count", 0),
    createdAt = m.doubleVal("created_at", 0.0),
    ttlRemainingSec = m.longVal("ttl_remaining_sec", 0L),
  )
}

@Suppress("UNCHECKED_CAST")
fun parseLogsDashboardJson(jsonStr: String): LogsDashboardState? {
  val root = try {
    SimpleJson.parseObject(jsonStr)
  } catch (_: Exception) {
    null
  } ?: return null

  val logs = root.arr("audit_logs").mapNotNull { item ->
    (item as? Map<String, Any?>)?.let { m ->
      AuditLogItem(
        time = m.str("time", m.str("time_vn", "")),
        event = m.str("event", "Sự kiện"),
        eventType = m.str("event_type", "event"),
        actor = m.str("actor", m.str("user", "Hệ thống")),
        detail = m.str("detail", m.str("summary", "")),
        level = m.str("level", "INFO"),
        category = m.str("category", "SYSTEM"),
        tier = m.intVal("tier", 1),
      )
    }
  }

  val walObj = root.obj("sqlite_Wal")
  val walTables = LinkedHashMap<String, Int>()
  walObj?.obj("tables")?.forEach { (k, v) ->
    val count = when (v) {
      is Number -> v.toInt()
      is String -> v.toIntOrNull() ?: 0
      else -> 0
    }
    walTables[k] = count
  }
  val wal = SqliteWalInfo(
    journalMode = walObj?.str("journal_mode", "WAL") ?: "WAL",
    sizeKb = walObj?.doubleVal("size_kb", 0.0) ?: 0.0,
    tables = walTables,
  )

  val autoObj = root.obj("automation_database")
  val autoStats = AutomationDatabaseStats(
    activeTimersCount = autoObj?.intVal("active_timers_count", 0) ?: 0,
    wordMappingsCount = autoObj?.intVal("word_mappings_count", 0) ?: 0,
    customAliasesCount = autoObj?.intVal("custom_aliases_count", 0) ?: 0,
    ifElseRulesCount = autoObj?.intVal("if_else_rules_count", 0) ?: 0,
    systemDirectivesCount = autoObj?.intVal("system_directives_count", 0) ?: 0,
  )

  val kbItems = root.arr("knowledge_base").mapNotNull { item ->
    (item as? Map<String, Any?>)?.let { m ->
      KnowledgeBaseItem(
        topic = m.str("topic", ""),
        content = m.str("content", ""),
        keywords = m.str("keywords", ""),
        minTier = m.intVal("min_tier", 3),
      )
    }
  }

  val pools = root.arr("connection_pools").mapNotNull { item ->
    (item as? Map<String, Any?>)?.let { m ->
      ConnectionPoolItem(
        poolName = m.str("pool_name", ""),
        status = m.str("status", ""),
        latencyMs = m.doubleVal("latency_ms", 0.0),
      )
    }
  }

  return LogsDashboardState(
    serverTimeVn = root.str("server_time_vn", ""),
    totalLogs = root.intVal("total_logs", logs.size),
    auditLogs = logs,
    sqliteWal = wal,
    automationDatabase = autoStats,
    knowledgeBase = kbItems,
    connectionPools = pools,
  )
}

@Suppress("UNCHECKED_CAST")
fun parseManualV7ManifestJson(jsonStr: String): ManualV7Manifest? {
  val root = try {
    SimpleJson.parseObject(jsonStr)
  } catch (_: Exception) {
    null
  } ?: return null

  val totalPages = root.intVal("total_pages", 56).coerceAtLeast(1)
  val parsedPages = root.arr("pages").mapIndexedNotNull { idx, item ->
    when (item) {
      is Map<*, *> -> {
        val m = item as Map<String, Any?>
        val pageNo = m.intVal("page_number", m.intVal("page", idx + 1))
        val fname = m.str("filename", String.format(Locale.ROOT, "page_%02d.webp", pageNo))
        ManualV7Page(
          pageNumber = pageNo,
          filename = fname,
          title = m.str("title", "Trang $pageNo"),
          imagePath = m.str("image_path", m.str("url", "/manual-v7/pages/$fname")),
          caption = m.str("caption", ""),
        )
      }
      is String -> {
        val pageNo = idx + 1
        ManualV7Page(
          pageNumber = pageNo,
          filename = item.substringAfterLast('/'),
          imagePath = if (item.startsWith("/")) item else "/manual-v7/pages/$item",
        )
      }
      else -> null
    }
  }
  val pages = if (parsedPages.isNotEmpty()) {
    parsedPages
  } else {
    (1..totalPages).map { p ->
      val fname = String.format(Locale.ROOT, "page_%02d.webp", p)
      ManualV7Page(pageNumber = p, filename = fname)
    }
  }

  return ManualV7Manifest(
    version = root.str("version", "v7"),
    totalPages = totalPages,
    assetsReady = root.bool("assets_ready", parsedPages.isNotEmpty()),
    pdfUrl = root.str("pdf_url", "/huong-dan-lap/download.pdf"),
    pages = pages,
  )
}
