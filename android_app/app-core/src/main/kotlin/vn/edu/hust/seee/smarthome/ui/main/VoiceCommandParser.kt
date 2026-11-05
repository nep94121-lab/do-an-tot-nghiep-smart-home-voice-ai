package vn.edu.hust.seee.smarthome.ui.main

import java.util.Locale

data class ParsedVoiceCommand(
  val rawText: String,
  val shouldExecute: Boolean,
  val targetDeviceId: String?,
  val targetState: Boolean?,
  val serverAction: String?,
  val actionVerbVi: String?,
  val isTimerCommand: Boolean,
  val timerDelaySeconds: Int,
  val shouldToggleImmediately: Boolean,
)

object VoiceCommandParser {

  private val TURN_ON_REGEX = Regex("""(?iu)(?:^|[\s,.;:!?])(bật|mở|khởi\s+động)(?:$|[\s,.;:!?])""")
  private val TURN_OFF_REGEX = Regex("""(?iu)(?:^|[\s,.;:!?])(tắt|đóng|khóa|ngắt|dừng)(?:$|[\s,.;:!?])""")
  private val SCHEDULE_KEYWORDS_REGEX = Regex("""(?iu)(hẹn\s+lịch|hẹn\s+giờ|đặt\s+lịch|lên\s+lịch|sau\s+\d+\s*(giây|phút|giờ)|\d+\s*(giây|phút|giờ)\s*nữa)""")
  private val DELAY_SECONDS_REGEX = Regex("""(?iu)(\d+)\s*(giây|s|phút|p|giờ|h)\s*(?:nữa)?""")
  private val AFTER_DELAY_REGEX = Regex("""(?iu)sau\s+(\d+)\s*(giây|s|phút|p|giờ|h)""")

  fun isTurnOn(text: String): Boolean {
    val lower = text.lowercase(Locale.getDefault()).trim()
    if (lower.isEmpty()) return false
    return TURN_ON_REGEX.containsMatchIn(lower)
  }

  fun isTurnOff(text: String): Boolean {
    val lower = text.lowercase(Locale.getDefault()).trim()
    if (lower.isEmpty()) return false
    return TURN_OFF_REGEX.containsMatchIn(lower)
  }

  fun isScheduleOrTimerCommand(text: String): Boolean {
    val lower = text.lowercase(Locale.getDefault()).trim()
    if (lower.isEmpty()) return false
    return SCHEDULE_KEYWORDS_REGEX.containsMatchIn(lower)
  }

  fun parseScheduleDelaySeconds(text: String): Int {
    val lower = text.lowercase(Locale.getDefault()).trim()
    val match = DELAY_SECONDS_REGEX.find(lower) ?: AFTER_DELAY_REGEX.find(lower)
    if (match != null) {
      val amount = match.groupValues[1].toIntOrNull() ?: 10
      val unit = match.groupValues[2]
      return when {
        unit.startsWith("phút") || unit == "p" -> amount * 60
        unit.startsWith("giờ") || unit == "h" -> amount * 3600
        else -> amount
      }.coerceAtLeast(1)
    }
    return if (isScheduleOrTimerCommand(lower)) 15 else 0
  }

  fun detectTargetDeviceId(text: String): String? {
    val lower = text.lowercase(Locale.getDefault())
    return when {
      lower.contains("phòng khách") || lower.contains("đèn khách") -> "living_room_light"
      lower.contains("phòng ngủ") || lower.contains("đèn ngủ") -> "bedroom_light"
      lower.contains("điều hòa") || lower.contains("máy lạnh") -> "ac"
      lower.contains("quạt") -> "fan"
      lower.contains("cửa") -> "main_door"
      lower.contains("còi") || lower.contains("báo động") -> "alarm_siren"
      lower.contains("bơm") || lower.contains("sân vườn") || lower.contains("tưới cây") -> "garden_pump"
      else -> null
    }
  }

  fun parseCommand(
    rawText: String,
    currentStates: Map<String, Boolean> = emptyMap(),
  ): ParsedVoiceCommand {
    val clean = rawText.trim()
    if (clean.isEmpty()) {
      return ParsedVoiceCommand(
        rawText = "",
        shouldExecute = false,
        targetDeviceId = null,
        targetState = null,
        serverAction = null,
        actionVerbVi = null,
        isTimerCommand = false,
        timerDelaySeconds = 0,
        shouldToggleImmediately = false,
      )
    }
    val devId = detectTargetDeviceId(clean)
    val turnOff = isTurnOff(clean)
    val turnOn = isTurnOn(clean)
    // Khi câu có cả hai hoặc ưu tiên từ khóa rõ ràng: nếu có 'khóa'/'đóng'/'tắt' mà không có 'mở'/'bật' thì false
    val newState = when {
      turnOff && !turnOn -> false
      turnOn && !turnOff -> true
      turnOff -> false
      else -> !(currentStates[devId] ?: false)
    }
    val isDoor = devId == "main_door"
    val action = if (isDoor) {
      if (newState) "open" else "close"
    } else {
      if (newState) "turn_on" else "turn_off"
    }
    val verb = if (isDoor) {
      if (newState) "mở" else "khóa"
    } else {
      if (newState) "bật" else "tắt"
    }
    val isTimer = isScheduleOrTimerCommand(clean)
    val delaySec = if (isTimer) parseScheduleDelaySeconds(clean) else 0
    return ParsedVoiceCommand(
      rawText = clean,
      shouldExecute = true,
      targetDeviceId = devId,
      targetState = if (devId != null) newState else null,
      serverAction = if (devId != null) action else null,
      actionVerbVi = if (devId != null) verb else null,
      isTimerCommand = isTimer,
      timerDelaySeconds = delaySec,
      shouldToggleImmediately = (devId != null) && !isTimer,
    )
  }

  fun resolveVoiceSheetCommandToExecute(
    recognizedSpeech: String?,
    samplePhrase: String,
  ): String? {
    val clean = recognizedSpeech?.trim().orEmpty()
    return if (clean.isNotEmpty()) clean else null
  }
}
