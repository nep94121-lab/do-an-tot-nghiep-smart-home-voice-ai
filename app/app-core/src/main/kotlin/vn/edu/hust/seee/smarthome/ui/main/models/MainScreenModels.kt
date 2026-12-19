package vn.edu.hust.seee.smarthome.ui.main.models

data class HardwareDevice(
  val serverId: String,
  val name: String,
  val pinInfo: String,
  val icon: String,
  val onLabel: String,
  val offLabel: String,
  val gpioLabel: String = "",
  val tier1Only: Boolean = (serverId == "main_door" || serverId == "alarm_siren"),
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
)

data class ClockScheduleItem(
  val id: String,
  val scheduleId: String = id,
  val deviceId: String,
  val deviceName: String,
  val action: String,
  val actionVi: String = "",
  val timeHhmm: String,
  val scheduleType: String = "once",
  val weekdays: List<Int> = emptyList(),
  val weekdaysLabel: String = "",
  val runDateVn: String = "",
  val timezone: String = "Asia/Saigon",
  val enabled: Boolean = true,
  val lastFiredDateVn: String = "",
  val label: String = "",
  val ownerUserId: String = "",
  val ownerName: String = "",
  val ownerTier: Int = 1,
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

data class CompoundConditionItem(
  val source: String = "temp_sensor",
  val operator: String = ">=",
  val value: String = "32",
  val startHhmm: String = "",
  val endHhmm: String = "",
)

data class CompoundActionItem(
  val deviceId: String,
  val action: String,
)

data class CompoundRuleItem(
  val id: String,
  val ruleId: String = id,
  val name: String = "",
  val label: String = "",
  val logic: String = "AND",
  val conditions: List<CompoundConditionItem> = emptyList(),
  val actions: List<CompoundActionItem> = emptyList(),
  val elseActions: List<CompoundActionItem> = emptyList(),
  val cooldownSeconds: Double = 10.0,
  val hysteresis: Double? = null,
  val enabled: Boolean = true,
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

data class AutomationSnapshotState(
  val houseMode: String = "HOME",
  val activeTimers: List<CountdownTimerItem> = emptyList(),
  val clockSchedules: List<ClockScheduleItem> = emptyList(),
  val automationRules: List<AutomationRuleItem> = emptyList(),
  val compoundRules: List<CompoundRuleItem> = emptyList(),
  val customScenes: List<CustomSceneItem> = emptyList(),
)

data class PendingAutomationConfirmation(
  val pendingId: String,
  val summary: String,
  val promptQuestion: String = "",
  val actionKind: String = "",
  val expiresAtMs: Long = 0L,
)

data class FamilyMemberEntry(
  val id: String = "",
  val email: String = "",
  val displayName: String = "",
  val tier: Int = 2,
  val role: String = "MEMBER",
  val active: Boolean = true,
  val source: String = "",
)

data class GuestInviteItem(
  val inviteId: String,
  val tier: Int = 3,
  val guestName: String = "",
  val durationCode: String = "1d",
  val durationLabel: String = "",
  val createdAtEpochSec: Double = 0.0,
  val expiresAtEpochSec: Double = 0.0,
  val revoked: Boolean = false,
  val redeemCount: Int = 0,
  val url: String = "",
)

data class AuditLogEntry(
  val time: String,
  val event: String,
  val actor: String,
  val detail: String = "",
  val level: String = "INFO",
  val category: String = "SYSTEM",
  val resultLabel: String = "Thành công",
)

data class KnowledgeBaseEntry(
  val id: String,
  val topic: String,
  val content: String,
  val keywords: String = "",
  val minTier: Int = 3,
)

data class VoiceLatencyTelemetry(
  val transport: String = "REST",
  val sttOrTurnMs: Long? = null,
  val ttfaMs: Long? = null,
  val audioSource: String = "",
  val rmsLevel: Float = 0f,
  val echoGuardActive: Boolean = false,
  val bargeInCount: Int = 0,
)

data class OtpRequestResult(
  val ok: Boolean,
  val message: String,
  val retryAfterSeconds: Int = 0,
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
  val normAction = action.trim().lowercase()
  val verb = when {
    deviceId == "main_door" && (normAction == "open" || normAction == "turn_on") -> "Mở"
    deviceId == "main_door" -> "Khóa"
    normAction == "open" || normAction == "turn_on" -> "Bật"
    else -> "Tắt"
  }
  return "$verb ${deviceName.ifBlank { deviceId }}"
}

fun formatWeekdaysVi(weekdays: List<Int>): String {
  if (weekdays.isEmpty()) return ""
  val sorted = weekdays.distinct().filter { it in 0..6 }.sorted()
  if (sorted == listOf(0, 1, 2, 3, 4, 5, 6)) return "Hằng ngày"
  if (sorted == listOf(0, 1, 2, 3, 4)) return "Thứ 2 - Thứ 6"
  if (sorted == listOf(5, 6)) return "Cuối tuần"
  val labels = mapOf(
    0 to "T2",
    1 to "T3",
    2 to "T4",
    3 to "T5",
    4 to "T6",
    5 to "T7",
    6 to "CN",
  )
  return sorted.mapNotNull { labels[it] }.joinToString(", ")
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

data class AwayPolicyConfig(
  val lockGuestTier3: Boolean = true,
  val autoCloseDevices: List<String> = listOf(
    "main_door",
    "living_room_light",
    "bedroom_light",
    "speaker_amp",
  ),
)

data class BoardHealthState(
  val nodeId: String = "esp8266_node_01",
  val online: Boolean = true,
  val statusVi: String = "Đang kết nối",
  val lastSeenVi: String = "",
  val offlineResyncCount: Int = 0,
  val wifiRssiDbm: Int? = null,
  val offlineLockedDevices: List<String> = listOf("main_door", "alarm_siren"),
)
