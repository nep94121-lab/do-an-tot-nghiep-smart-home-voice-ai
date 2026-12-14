package vn.edu.hust.seee.smarthome.ui.main.components

import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.Checkbox
import androidx.compose.material3.CheckboxDefaults
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.OutlinedTextFieldDefaults
import androidx.compose.material3.Switch
import androidx.compose.material3.SwitchDefaults
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateListOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import java.util.Locale
import vn.edu.hust.seee.smarthome.ui.main.models.ClockScheduleItem
import vn.edu.hust.seee.smarthome.ui.main.models.CompoundAction
import vn.edu.hust.seee.smarthome.ui.main.models.CompoundCondition
import vn.edu.hust.seee.smarthome.ui.main.models.CompoundRuleItem
import vn.edu.hust.seee.smarthome.ui.main.models.CountdownTimerItem
import vn.edu.hust.seee.smarthome.ui.main.models.CustomSceneItem
import vn.edu.hust.seee.smarthome.ui.main.models.CustomSceneStep
import vn.edu.hust.seee.smarthome.ui.main.models.HardwareDevice
import vn.edu.hust.seee.smarthome.ui.main.models.canonicalDeviceAction
import vn.edu.hust.seee.smarthome.ui.main.models.canonicalWhenState
import vn.edu.hust.seee.smarthome.ui.main.models.formatDeviceActionLabel

private val HHMM_REGEX = Regex("^([01]?\\d|2[0-3]):([0-5]\\d)$")

private val WEEKDAY_OPTIONS: List<Pair<Int, String>> = listOf(
  0 to "T2",
  1 to "T3",
  2 to "T4",
  3 to "T5",
  4 to "T6",
  5 to "T7",
  6 to "CN",
)

@Composable
fun DeviceSelectorRow(
  devices: List<HardwareDevice>,
  selectedDeviceId: String,
  onSelectDevice: (String) -> Unit,
  accentCyan: Color,
  extraOptions: List<Pair<String, String>> = emptyList(),
) {
  Row(
    modifier = Modifier
      .fillMaxWidth()
      .horizontalScroll(rememberScrollState()),
    horizontalArrangement = Arrangement.spacedBy(6.dp),
  ) {
    devices.forEach { dev ->
      TierChip(
        label = dev.name,
        selected = selectedDeviceId == dev.serverId,
        activeColor = accentCyan,
        onClick = { onSelectDevice(dev.serverId) },
      )
    }
    extraOptions.forEach { (id, label) ->
      TierChip(
        label = label,
        selected = selectedDeviceId == id,
        activeColor = accentCyan,
        onClick = { onSelectDevice(id) },
      )
    }
  }
}

@Composable
fun WeekdaySelectorRow(
  selectedDays: List<Int>,
  onToggleDay: (Int) -> Unit,
  accentCyan: Color,
) {
  Row(
    modifier = Modifier
      .fillMaxWidth()
      .horizontalScroll(rememberScrollState()),
    horizontalArrangement = Arrangement.spacedBy(6.dp),
  ) {
    WEEKDAY_OPTIONS.forEach { (dayIdx, label) ->
      TierChip(
        label = label,
        selected = dayIdx in selectedDays,
        activeColor = accentCyan,
        onClick = { onToggleDay(dayIdx) },
      )
    }
  }
}

@Composable
fun TimerEditorDialog(
  devices: List<HardwareDevice>,
  existing: CountdownTimerItem? = null,
  accentCyan: Color,
  cardBg: Color,
  cardBorder: Color,
  textPrimary: Color,
  textSecondary: Color,
  onDismiss: () -> Unit,
  onConfirm: (deviceId: String, action: String, seconds: Int, repeat: String) -> Unit,
) {
  val defaultDev = existing?.deviceId?.takeIf { id -> devices.any { it.serverId == id } }
    ?: devices.firstOrNull()?.serverId
    ?: "living_room_light"
  var selectedDeviceId by remember(existing) { mutableStateOf(defaultDev) }
  var turnOn by remember(existing) {
    mutableStateOf(
      existing?.let { it.action == "turn_on" || it.action == "open" || it.targetStateOn } ?: true
    )
  }
  val initSeconds = existing?.let {
    if (it.remainingSeconds > 0) it.remainingSeconds else it.delaySeconds.coerceAtLeast(10)
  } ?: 10
  var secondsInput by remember(existing) { mutableStateOf(initSeconds.toString()) }
  var repeatType by remember(existing) { mutableStateOf(existing?.repeat?.takeIf { it == "daily" } ?: "once") }

  AlertDialog(
    onDismissRequest = onDismiss,
    containerColor = cardBg,
    title = {
      Text(
        text = if (existing == null) "Tạo hẹn giờ đếm ngược" else "Sửa hẹn giờ đếm ngược",
        color = textPrimary,
        fontSize = 16.sp,
        fontWeight = FontWeight.SemiBold,
      )
    },
    text = {
      Column(
        modifier = Modifier.verticalScroll(rememberScrollState()),
        verticalArrangement = Arrangement.spacedBy(8.dp),
      ) {
        Text("Chọn thiết bị", color = textSecondary, fontSize = 12.sp)
        DeviceSelectorRow(devices, selectedDeviceId, { selectedDeviceId = it }, accentCyan)

        Text("Hành động", color = textSecondary, fontSize = 12.sp)
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
          val onTxt = if (selectedDeviceId == "main_door") "Mở" else "Bật"
          val offTxt = if (selectedDeviceId == "main_door") "Khóa" else "Tắt"
          TierChip(onTxt, turnOn, accentCyan, { turnOn = true })
          TierChip(offTxt, !turnOn, accentCyan, { turnOn = false })
        }

        Text("Thời gian (giây)", color = textSecondary, fontSize = 12.sp)
        Row(
          modifier = Modifier.horizontalScroll(rememberScrollState()),
          horizontalArrangement = Arrangement.spacedBy(6.dp),
        ) {
          listOf(
            "10" to "10s",
            "30" to "30s",
            "60" to "1 phút",
            "300" to "5 phút",
            "900" to "15 phút",
            "3600" to "1 giờ",
          ).forEach { (sec, lbl) ->
            TierChip(lbl, secondsInput == sec, accentCyan, { secondsInput = sec })
          }
        }
        OutlinedTextField(
          value = secondsInput,
          onValueChange = { raw -> secondsInput = raw.filter { it.isDigit() }.take(5) },
          label = { Text("Số giây (1–86400)", fontSize = 12.sp) },
          singleLine = true,
          keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Number),
          colors = OutlinedTextFieldDefaults.colors(
            focusedTextColor = textPrimary,
            unfocusedTextColor = textPrimary,
            focusedBorderColor = accentCyan,
            unfocusedBorderColor = cardBorder,
          ),
          modifier = Modifier.fillMaxWidth(),
        )

        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
          TierChip("Một lần", repeatType == "once", accentCyan, { repeatType = "once" })
          TierChip("Hằng ngày", repeatType == "daily", accentCyan, { repeatType = "daily" })
        }
      }
    },
    confirmButton = {
      Button(
        onClick = {
          val secs = secondsInput.toIntOrNull()?.coerceIn(1, 86400) ?: 10
          onConfirm(selectedDeviceId, canonicalDeviceAction(selectedDeviceId, turnOn), secs, repeatType)
        },
        colors = ButtonDefaults.buttonColors(containerColor = accentCyan),
      ) {
        Text(if (existing == null) "Tạo hẹn giờ" else "Lưu thay đổi", color = Color.White)
      }
    },
    dismissButton = {
      TextButton(onClick = onDismiss) {
        Text("Hủy", color = textSecondary)
      }
    },
  )
}

@Composable
fun ScheduleEditorDialog(
  devices: List<HardwareDevice>,
  existing: ClockScheduleItem? = null,
  accentCyan: Color,
  accentRed: Color,
  cardBg: Color,
  cardBorder: Color,
  textPrimary: Color,
  textSecondary: Color,
  onDismiss: () -> Unit,
  onConfirm: (
    deviceId: String,
    action: String,
    timeHhmm: String,
    scheduleType: String,
    weekdays: List<Int>,
    label: String,
  ) -> Unit,
) {
  val defaultDev = existing?.deviceId?.takeIf { id -> devices.any { it.serverId == id } }
    ?: devices.firstOrNull()?.serverId
    ?: "living_room_light"
  var selectedDeviceId by remember(existing) { mutableStateOf(defaultDev) }
  var turnOn by remember(existing) {
    mutableStateOf(existing?.let { it.action == "turn_on" || it.action == "open" } ?: false)
  }
  var timeHhmm by remember(existing) { mutableStateOf(existing?.timeHhmm?.ifBlank { "22:00" } ?: "22:00") }
  val initialType = when {
    existing == null -> "daily"
    existing.weekdays.isNotEmpty() || existing.scheduleType == "weekly" -> "weekly"
    existing.scheduleType == "daily" -> "daily"
    else -> "once"
  }
  var scheduleType by remember(existing) { mutableStateOf(initialType) }
  val selectedWeekdays = remember(existing) {
    mutableStateListOf<Int>().apply {
      val initDays = existing?.weekdays.orEmpty()
      if (initDays.isNotEmpty()) {
        addAll(initDays)
      } else if (initialType == "weekly") {
        addAll(listOf(0, 1, 2, 3, 4))
      }
    }
  }
  var labelInput by remember(existing) { mutableStateOf(existing?.label.orEmpty()) }
  var validationError by remember { mutableStateOf("") }

  AlertDialog(
    onDismissRequest = onDismiss,
    containerColor = cardBg,
    title = {
      Text(
        text = if (existing == null) "Đặt lịch theo giờ (Asia/Saigon)" else "Sửa lịch trình (Asia/Saigon)",
        color = textPrimary,
        fontSize = 16.sp,
        fontWeight = FontWeight.SemiBold,
      )
    },
    text = {
      Column(
        modifier = Modifier.verticalScroll(rememberScrollState()),
        verticalArrangement = Arrangement.spacedBy(8.dp),
      ) {
        Text("Thiết bị", color = textSecondary, fontSize = 12.sp)
        DeviceSelectorRow(devices, selectedDeviceId, { selectedDeviceId = it }, accentCyan)

        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
          val onTxt = if (selectedDeviceId == "main_door") "Mở" else "Bật"
          val offTxt = if (selectedDeviceId == "main_door") "Khóa" else "Tắt"
          TierChip(onTxt, turnOn, accentCyan, { turnOn = true })
          TierChip(offTxt, !turnOn, accentCyan, { turnOn = false })
        }

        Row(
          modifier = Modifier.horizontalScroll(rememberScrollState()),
          horizontalArrangement = Arrangement.spacedBy(6.dp),
        ) {
          listOf("06:30", "12:00", "18:00", "22:00", "23:00").forEach { preset ->
            TierChip(preset, timeHhmm == preset, accentCyan, {
              timeHhmm = preset
              validationError = ""
            })
          }
        }

        OutlinedTextField(
          value = timeHhmm,
          onValueChange = {
            timeHhmm = it.take(5)
            validationError = ""
          },
          label = { Text("Giờ chạy (HH:mm)", fontSize = 12.sp) },
          placeholder = { Text("22:30", fontSize = 12.sp) },
          singleLine = true,
          colors = OutlinedTextFieldDefaults.colors(
            focusedTextColor = textPrimary,
            unfocusedTextColor = textPrimary,
            focusedBorderColor = accentCyan,
            unfocusedBorderColor = cardBorder,
          ),
          modifier = Modifier.fillMaxWidth(),
        )

        Text("Chế độ lặp", color = textSecondary, fontSize = 12.sp)
        Row(
          modifier = Modifier.horizontalScroll(rememberScrollState()),
          horizontalArrangement = Arrangement.spacedBy(8.dp),
        ) {
          TierChip("Một lần", scheduleType == "once", accentCyan, {
            scheduleType = "once"
            validationError = ""
          })
          TierChip("Hằng ngày", scheduleType == "daily", accentCyan, {
            scheduleType = "daily"
            validationError = ""
          })
          TierChip("Theo thứ", scheduleType == "weekly", accentCyan, {
            scheduleType = "weekly"
            if (selectedWeekdays.isEmpty()) selectedWeekdays.addAll(listOf(0, 2, 4))
            validationError = ""
          })
        }

        if (scheduleType == "weekly") {
          Text("Chọn các thứ trong tuần", color = textSecondary, fontSize = 12.sp)
          WeekdaySelectorRow(
            selectedDays = selectedWeekdays,
            onToggleDay = { day ->
              if (day in selectedWeekdays) selectedWeekdays.remove(day) else selectedWeekdays.add(day)
              validationError = ""
            },
            accentCyan = accentCyan,
          )
        }

        OutlinedTextField(
          value = labelInput,
          onValueChange = { labelInput = it },
          label = { Text("Nhãn (tùy chọn)", fontSize = 12.sp) },
          singleLine = true,
          colors = OutlinedTextFieldDefaults.colors(
            focusedTextColor = textPrimary,
            unfocusedTextColor = textPrimary,
            focusedBorderColor = accentCyan,
            unfocusedBorderColor = cardBorder,
          ),
          modifier = Modifier.fillMaxWidth(),
        )

        if (validationError.isNotBlank()) {
          Text(validationError, color = accentRed, fontSize = 12.sp)
        }
      }
    },
    confirmButton = {
      Button(
        onClick = {
          val normalized = timeHhmm.trim()
          val m = HHMM_REGEX.matchEntire(normalized)
          if (m == null) {
            validationError = "Vui lòng nhập giờ hợp lệ dạng HH:mm (ví dụ 22:00)."
          } else if (scheduleType == "weekly" && selectedWeekdays.isEmpty()) {
            validationError = "Vui lòng chọn ít nhất 1 thứ trong tuần (T2..CN)."
          } else {
            val formatted = "${m.groupValues[1].padStart(2, '0')}:${m.groupValues[2]}"
            val days = if (scheduleType == "weekly") selectedWeekdays.distinct().sorted() else emptyList()
            onConfirm(
              selectedDeviceId,
              canonicalDeviceAction(selectedDeviceId, turnOn),
              formatted,
              scheduleType,
              days,
              labelInput.trim(),
            )
          }
        },
        colors = ButtonDefaults.buttonColors(containerColor = accentCyan),
      ) {
        Text(if (existing == null) "Lưu lịch" else "Cập nhật lịch", color = Color.White)
      }
    },
    dismissButton = {
      TextButton(onClick = onDismiss) {
        Text("Hủy", color = textSecondary)
      }
    },
  )
}

@Composable
fun SimpleRuleEditorDialog(
  devices: List<HardwareDevice>,
  accentCyan: Color,
  accentRed: Color,
  cardBg: Color,
  cardBorder: Color,
  textPrimary: Color,
  textSecondary: Color,
  onDismiss: () -> Unit,
  onConfirm: (whenDeviceId: String, whenState: String, thenDeviceId: String, thenAction: String, label: String) -> Unit,
) {
  val defaultWhen = devices.firstOrNull()?.serverId ?: "main_door"
  val defaultThen = devices.firstOrNull { it.serverId != defaultWhen }?.serverId ?: "living_room_light"
  var whenDeviceId by remember { mutableStateOf(defaultWhen) }
  var whenActive by remember { mutableStateOf(true) }
  var thenDeviceId by remember { mutableStateOf(defaultThen) }
  var thenActive by remember { mutableStateOf(true) }
  var labelInput by remember { mutableStateOf("") }
  var validationError by remember { mutableStateOf("") }

  AlertDialog(
    onDismissRequest = onDismiss,
    containerColor = cardBg,
    title = {
      Text("Tạo luật liên kết thiết bị", color = textPrimary, fontSize = 16.sp, fontWeight = FontWeight.SemiBold)
    },
    text = {
      Column(
        modifier = Modifier.verticalScroll(rememberScrollState()),
        verticalArrangement = Arrangement.spacedBy(8.dp),
      ) {
        Text("KHI thiết bị", color = textSecondary, fontSize = 12.sp)
        DeviceSelectorRow(devices, whenDeviceId, {
          whenDeviceId = it
          validationError = ""
        }, accentCyan)

        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
          val onTxt = if (whenDeviceId == "main_door") "Đang mở (OPEN)" else "Đang bật (ON)"
          val offTxt = if (whenDeviceId == "main_door") "Đang khóa (CLOSED)" else "Đang tắt (OFF)"
          TierChip(onTxt, whenActive, accentCyan, { whenActive = true })
          TierChip(offTxt, !whenActive, accentCyan, { whenActive = false })
        }

        Text("THÌ điều khiển thiết bị", color = textSecondary, fontSize = 12.sp)
        DeviceSelectorRow(devices, thenDeviceId, {
          thenDeviceId = it
          validationError = ""
        }, accentCyan)

        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
          val onTxt = if (thenDeviceId == "main_door") "Mở" else "Bật"
          val offTxt = if (thenDeviceId == "main_door") "Khóa" else "Tắt"
          TierChip(onTxt, thenActive, accentCyan, { thenActive = true })
          TierChip(offTxt, !thenActive, accentCyan, { thenActive = false })
        }

        OutlinedTextField(
          value = labelInput,
          onValueChange = { labelInput = it },
          label = { Text("Mô tả luật (tùy chọn)", fontSize = 12.sp) },
          singleLine = true,
          colors = OutlinedTextFieldDefaults.colors(
            focusedTextColor = textPrimary,
            unfocusedTextColor = textPrimary,
            focusedBorderColor = accentCyan,
            unfocusedBorderColor = cardBorder,
          ),
          modifier = Modifier.fillMaxWidth(),
        )

        if (validationError.isNotBlank()) {
          Text(validationError, color = accentRed, fontSize = 12.sp)
        }
      }
    },
    confirmButton = {
      Button(
        onClick = {
          if (whenDeviceId == thenDeviceId) {
            validationError = "Thiết bị điều kiện và thiết bị đích phải khác nhau."
          } else {
            onConfirm(
              whenDeviceId,
              canonicalWhenState(whenDeviceId, whenActive),
              thenDeviceId,
              canonicalDeviceAction(thenDeviceId, thenActive),
              labelInput.trim(),
            )
          }
        },
        colors = ButtonDefaults.buttonColors(containerColor = accentCyan),
      ) {
        Text("Tạo luật", color = Color.White)
      }
    },
    dismissButton = {
      TextButton(onClick = onDismiss) {
        Text("Hủy", color = textSecondary)
      }
    },
  )
}

@Composable
fun CompoundRuleComposerDialog(
  devices: List<HardwareDevice>,
  selectedTier: Int,
  existing: CompoundRuleItem? = null,
  accentCyan: Color,
  accentRed: Color,
  cardBg: Color,
  cardBorder: Color,
  textPrimary: Color,
  textSecondary: Color,
  onDismiss: () -> Unit,
  onConfirm: (
    name: String,
    logic: String,
    conditions: List<CompoundCondition>,
    actions: List<CompoundAction>,
    elseActions: List<CompoundAction>,
    cooldownSeconds: Double,
    enabled: Boolean,
    label: String,
  ) -> Unit,
) {
  var nameInput by remember(existing) {
    mutableStateOf(existing?.name?.ifBlank { existing.label }.orEmpty())
  }
  var logic by remember(existing) { mutableStateOf(existing?.logic?.takeIf { it == "OR" } ?: "AND") }
  var enabled by remember(existing) { mutableStateOf(existing?.enabled ?: true) }
  var cooldownInput by remember(existing) {
    val c = existing?.cooldownSeconds ?: 10.0
    mutableStateOf(if (c == c.toInt().toDouble()) c.toInt().toString() else c.toString())
  }

  val conditions = remember(existing) {
    mutableStateListOf<CompoundCondition>().apply {
      existing?.conditions?.let { addAll(it) }
    }
  }
  val actions = remember(existing) {
    mutableStateListOf<CompoundAction>().apply {
      existing?.actions?.let { addAll(it) }
    }
  }
  val elseActions = remember(existing) {
    mutableStateListOf<CompoundAction>().apply {
      existing?.elseActions?.let { addAll(it) }
    }
  }

  // Condition builder state
  val conditionSources = remember(devices) {
    buildList {
      add("temp_sensor" to "Nhiệt độ")
      add("humidity_sensor" to "Độ ẩm KK")
      add("soil_sensor" to "Độ ẩm đất")
      add("sound_sensor" to "Âm thanh")
      add("time_window" to "Khung giờ")
      add("house_mode" to "Chế độ nhà")
      devices.forEach { add(it.serverId to it.name) }
    }
  }
  var condSource by remember { mutableStateOf("temp_sensor") }
  var condOp by remember { mutableStateOf(">=") }
  var condValInput by remember { mutableStateOf("32") }
  var condHystInput by remember { mutableStateOf("2") }
  var condStateInput by remember { mutableStateOf("LOUD") }
  var twStart by remember { mutableStateOf("18:00") }
  var twEnd by remember { mutableStateOf("23:00") }
  val twWeekdays = remember { mutableStateListOf<Int>() }

  // Action builder state
  val actionExtraOptions = remember(selectedTier) {
    buildList {
      add("all_lights" to "Tất cả đèn")
      if (selectedTier <= 1) add("all_devices" to "Tất cả thiết bị")
    }
  }
  var actDeviceId by remember { mutableStateOf(devices.firstOrNull()?.serverId ?: "living_room_light") }
  var actTurnOn by remember { mutableStateOf(true) }
  var addToElse by remember { mutableStateOf(false) }

  var validationError by remember { mutableStateOf("") }

  AlertDialog(
    onDismissRequest = onDismiss,
    containerColor = cardBg,
    title = {
      Text(
        text = if (existing == null) "Tạo luật điều kiện phức hợp" else "Sửa luật điều kiện phức hợp",
        color = textPrimary,
        fontSize = 16.sp,
        fontWeight = FontWeight.SemiBold,
      )
    },
    text = {
      Column(
        modifier = Modifier.verticalScroll(rememberScrollState()),
        verticalArrangement = Arrangement.spacedBy(8.dp),
      ) {
        OutlinedTextField(
          value = nameInput,
          onValueChange = { nameInput = it },
          label = { Text("Tên luật (tùy chọn)", fontSize = 12.sp) },
          placeholder = { Text("Ví dụ: Tưới cây tự động khi đất khô", fontSize = 12.sp) },
          singleLine = true,
          colors = OutlinedTextFieldDefaults.colors(
            focusedTextColor = textPrimary,
            unfocusedTextColor = textPrimary,
            focusedBorderColor = accentCyan,
            unfocusedBorderColor = cardBorder,
          ),
          modifier = Modifier.fillMaxWidth(),
        )

        Text("Logic kết hợp điều kiện", color = textSecondary, fontSize = 12.sp)
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
          TierChip("AND (Tất cả đúng)", logic == "AND", accentCyan, { logic = "AND" })
          TierChip("OR (Ít nhất 1)", logic == "OR", accentCyan, { logic = "OR" })
        }

        if (existing != null) {
          Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.SpaceBetween,
            verticalAlignment = Alignment.CenterVertically,
          ) {
            Text("Trạng thái kích hoạt luật", color = textPrimary, fontSize = 13.sp)
            Switch(
              checked = enabled,
              onCheckedChange = { enabled = it },
              colors = SwitchDefaults.colors(
                checkedThumbColor = Color.White,
                checkedTrackColor = accentCyan,
              ),
            )
          }
        }

        // --- CONDITIONS SECTION ---
        Text(
          text = "1. Điều kiện (${conditions.size})",
          color = textPrimary,
          fontSize = 13.sp,
          fontWeight = FontWeight.SemiBold,
        )
        if (conditions.isNotEmpty()) {
          Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {
            conditions.forEachIndexed { idx, cond ->
              Row(
                modifier = Modifier
                  .fillMaxWidth()
                  .clip(RoundedCornerShape(8.dp))
                  .background(Color(0xFFF5F7F7))
                  .border(1.dp, cardBorder, RoundedCornerShape(8.dp))
                  .padding(horizontal = 8.dp, vertical = 6.dp),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically,
              ) {
                Text(
                  text = "${idx + 1}. ${formatConditionSummaryVi(cond)}",
                  color = textPrimary,
                  fontSize = 11.sp,
                  modifier = Modifier.weight(1f).padding(end = 6.dp),
                )
                CompactActionChip(
                  label = "Xóa",
                  textColor = accentRed,
                  borderColor = Color(0xFFF1C6C5),
                  bgColor = Color(0xFFFDF2F2),
                  onClick = { conditions.removeAt(idx) },
                )
              }
            }
          }
        }

        Column(
          modifier = Modifier
            .fillMaxWidth()
            .clip(RoundedCornerShape(10.dp))
            .background(Color(0xFFF8FAFA))
            .border(1.dp, cardBorder, RoundedCornerShape(10.dp))
            .padding(8.dp),
          verticalArrangement = Arrangement.spacedBy(6.dp),
        ) {
          Text("Nguồn điều kiện", color = textSecondary, fontSize = 11.sp)
          Row(
            modifier = Modifier.fillMaxWidth().horizontalScroll(rememberScrollState()),
            horizontalArrangement = Arrangement.spacedBy(6.dp),
          ) {
            conditionSources.forEach { (srcId, label) ->
              TierChip(
                label = label,
                selected = condSource == srcId,
                activeColor = accentCyan,
                onClick = {
                  condSource = srcId
                  validationError = ""
                  when (srcId) {
                    "temp_sensor" -> { condOp = ">="; condValInput = "32"; condHystInput = "2" }
                    "humidity_sensor" -> { condOp = ">="; condValInput = "80"; condHystInput = "5" }
                    "soil_sensor" -> { condOp = "<"; condValInput = "40"; condHystInput = "5" }
                    "sound_sensor" -> condStateInput = "LOUD"
                    "house_mode" -> condStateInput = "AWAY"
                    "main_door" -> condStateInput = "OPEN"
                    else -> condStateInput = "ON"
                  }
                },
              )
            }
          }

          when (condSource) {
            "temp_sensor", "humidity_sensor", "soil_sensor" -> {
              Row(
                modifier = Modifier.fillMaxWidth().horizontalScroll(rememberScrollState()),
                horizontalArrangement = Arrangement.spacedBy(6.dp),
              ) {
                listOf(">", ">=", "<", "<=", "==", "!=").forEach { op ->
                  TierChip(op, condOp == op, accentCyan, { condOp = op })
                }
              }
              Row(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                OutlinedTextField(
                  value = condValInput,
                  onValueChange = { condValInput = it },
                  label = { Text("Ngưỡng", fontSize = 11.sp) },
                  singleLine = true,
                  keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Decimal),
                  colors = OutlinedTextFieldDefaults.colors(
                    focusedTextColor = textPrimary,
                    unfocusedTextColor = textPrimary,
                    focusedBorderColor = accentCyan,
                    unfocusedBorderColor = cardBorder,
                  ),
                  modifier = Modifier.weight(1f),
                )
                OutlinedTextField(
                  value = condHystInput,
                  onValueChange = { condHystInput = it },
                  label = { Text("Trễ (hysteresis)", fontSize = 11.sp) },
                  singleLine = true,
                  keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Decimal),
                  colors = OutlinedTextFieldDefaults.colors(
                    focusedTextColor = textPrimary,
                    unfocusedTextColor = textPrimary,
                    focusedBorderColor = accentCyan,
                    unfocusedBorderColor = cardBorder,
                  ),
                  modifier = Modifier.weight(1f),
                )
              }
            }
            "sound_sensor" -> {
              Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                TierChip("Có tiếng động (LOUD)", condStateInput == "LOUD", accentCyan, { condStateInput = "LOUD" })
                TierChip("Yên tĩnh (QUIET)", condStateInput == "QUIET", accentCyan, { condStateInput = "QUIET" })
              }
            }
            "house_mode" -> {
              Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                TierChip("Ở nhà (HOME)", condStateInput == "HOME", accentCyan, { condStateInput = "HOME" })
                TierChip("Vắng nhà (AWAY)", condStateInput == "AWAY", accentCyan, { condStateInput = "AWAY" })
              }
            }
            "time_window" -> {
              Row(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                OutlinedTextField(
                  value = twStart,
                  onValueChange = { twStart = it.take(5) },
                  label = { Text("Từ (HH:mm)", fontSize = 11.sp) },
                  singleLine = true,
                  colors = OutlinedTextFieldDefaults.colors(
                    focusedTextColor = textPrimary,
                    unfocusedTextColor = textPrimary,
                    focusedBorderColor = accentCyan,
                    unfocusedBorderColor = cardBorder,
                  ),
                  modifier = Modifier.weight(1f),
                )
                OutlinedTextField(
                  value = twEnd,
                  onValueChange = { twEnd = it.take(5) },
                  label = { Text("Đến (HH:mm)", fontSize = 11.sp) },
                  singleLine = true,
                  colors = OutlinedTextFieldDefaults.colors(
                    focusedTextColor = textPrimary,
                    unfocusedTextColor = textPrimary,
                    focusedBorderColor = accentCyan,
                    unfocusedBorderColor = cardBorder,
                  ),
                  modifier = Modifier.weight(1f),
                )
              }
              Text("Thứ áp dụng (bỏ trống = mọi ngày)", color = textSecondary, fontSize = 11.sp)
              WeekdaySelectorRow(
                selectedDays = twWeekdays,
                onToggleDay = { d -> if (d in twWeekdays) twWeekdays.remove(d) else twWeekdays.add(d) },
                accentCyan = accentCyan,
              )
            }
            else -> {
              val isDoor = condSource == "main_door"
              val onCode = if (isDoor) "OPEN" else "ON"
              val offCode = if (isDoor) "CLOSED" else "OFF"
              Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                TierChip(if (isDoor) "Mở ($onCode)" else "Bật ($onCode)", condStateInput == onCode, accentCyan, { condStateInput = onCode })
                TierChip(if (isDoor) "Khóa ($offCode)" else "Tắt ($offCode)", condStateInput == offCode, accentCyan, { condStateInput = offCode })
              }
            }
          }

          CompactActionChip(
            label = "+ Thêm điều kiện",
            textColor = accentCyan,
            borderColor = accentCyan,
            bgColor = Color(0xFFE6F3F2),
            onClick = {
              validationError = ""
              when (condSource) {
                "temp_sensor", "humidity_sensor", "soil_sensor" -> {
                  val num = condValInput.trim().replace(',', '.').toDoubleOrNull()
                  val hyst = condHystInput.trim().replace(',', '.').toDoubleOrNull()?.coerceAtLeast(0.0)
                  if (num == null) {
                    validationError = "Ngưỡng số cho cảm biến không hợp lệ."
                  } else {
                    conditions.add(
                      CompoundCondition(
                        source = condSource,
                        operator = condOp,
                        value = num,
                        hysteresis = hyst,
                      )
                    )
                  }
                }
                "time_window" -> {
                  val m1 = HHMM_REGEX.matchEntire(twStart.trim())
                  val m2 = HHMM_REGEX.matchEntire(twEnd.trim())
                  if (m1 == null || m2 == null) {
                    validationError = "Khung giờ phải có dạng HH:mm (ví dụ 18:00 - 23:00)."
                  } else {
                    val sNorm = "${m1.groupValues[1].padStart(2, '0')}:${m1.groupValues[2]}"
                    val eNorm = "${m2.groupValues[1].padStart(2, '0')}:${m2.groupValues[2]}"
                    conditions.add(
                      CompoundCondition(
                        source = "time_window",
                        startHhmm = sNorm,
                        endHhmm = eNorm,
                        weekdays = twWeekdays.distinct().sorted(),
                      )
                    )
                  }
                }
                else -> {
                  conditions.add(CompoundCondition(source = condSource, state = condStateInput))
                }
              }
            },
          )
        }

        // --- ACTIONS & ELSE_ACTIONS SECTION ---
        Text(
          text = "2. Hành động khi thỏa (${actions.size}) & Ngược lại (${elseActions.size})",
          color = textPrimary,
          fontSize = 13.sp,
          fontWeight = FontWeight.SemiBold,
        )
        if (actions.isNotEmpty()) {
          Row(
            modifier = Modifier.fillMaxWidth().horizontalScroll(rememberScrollState()),
            horizontalArrangement = Arrangement.spacedBy(6.dp),
          ) {
            actions.forEachIndexed { idx, act ->
              CompactActionChip(
                label = "${formatCompoundActionVi(act)} x",
                textColor = textPrimary,
                borderColor = accentCyan,
                bgColor = Color(0xFFE6F3F2),
                onClick = { actions.removeAt(idx) },
              )
            }
          }
        }
        if (elseActions.isNotEmpty()) {
          Text("Ngược lại (else):", color = textSecondary, fontSize = 11.sp)
          Row(
            modifier = Modifier.fillMaxWidth().horizontalScroll(rememberScrollState()),
            horizontalArrangement = Arrangement.spacedBy(6.dp),
          ) {
            elseActions.forEachIndexed { idx, act ->
              CompactActionChip(
                label = "${formatCompoundActionVi(act)} x",
                textColor = textPrimary,
                borderColor = cardBorder,
                bgColor = Color(0xFFF5F7F7),
                onClick = { elseActions.removeAt(idx) },
              )
            }
          }
        }

        Column(
          modifier = Modifier
            .fillMaxWidth()
            .clip(RoundedCornerShape(10.dp))
            .background(Color(0xFFF8FAFA))
            .border(1.dp, cardBorder, RoundedCornerShape(10.dp))
            .padding(8.dp),
          verticalArrangement = Arrangement.spacedBy(6.dp),
        ) {
          DeviceSelectorRow(
            devices = devices,
            selectedDeviceId = actDeviceId,
            onSelectDevice = { actDeviceId = it },
            accentCyan = accentCyan,
            extraOptions = actionExtraOptions,
          )
          Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            val onTxt = if (actDeviceId == "main_door") "Mở" else "Bật"
            val offTxt = if (actDeviceId == "main_door") "Khóa" else "Tắt"
            TierChip(onTxt, actTurnOn, accentCyan, { actTurnOn = true })
            TierChip(offTxt, !actTurnOn, accentCyan, { actTurnOn = false })
          }
          Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            TierChip("Hành động chính", !addToElse, accentCyan, { addToElse = false })
            TierChip("Ngược lại (Else)", addToElse, accentCyan, { addToElse = true })
          }
          CompactActionChip(
            label = if (addToElse) "+ Thêm hành động ngược lại" else "+ Thêm hành động chính",
            textColor = accentCyan,
            borderColor = accentCyan,
            bgColor = Color(0xFFE6F3F2),
            onClick = {
              val actStr = canonicalDeviceAction(actDeviceId, actTurnOn)
              val item = CompoundAction(deviceId = actDeviceId, action = actStr)
              val targetList = if (addToElse) elseActions else actions
              if (targetList.none { it.deviceId == item.deviceId && it.action == item.action }) {
                targetList.add(item)
                validationError = ""
              }
            },
          )
        }

        // --- COOLDOWN ---
        Text("Thời gian chờ giữa các lần kích hoạt (giây)", color = textSecondary, fontSize = 11.sp)
        Row(
          modifier = Modifier.horizontalScroll(rememberScrollState()),
          horizontalArrangement = Arrangement.spacedBy(6.dp),
        ) {
          listOf("0", "5", "10", "30", "60").forEach { preset ->
            TierChip("${preset}s", cooldownInput == preset, accentCyan, { cooldownInput = preset })
          }
        }
        OutlinedTextField(
          value = cooldownInput,
          onValueChange = { raw -> cooldownInput = raw.filter { it.isDigit() || it == '.' }.take(6) },
          label = { Text("Cooldown (giây)", fontSize = 11.sp) },
          singleLine = true,
          keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Decimal),
          colors = OutlinedTextFieldDefaults.colors(
            focusedTextColor = textPrimary,
            unfocusedTextColor = textPrimary,
            focusedBorderColor = accentCyan,
            unfocusedBorderColor = cardBorder,
          ),
          modifier = Modifier.fillMaxWidth(),
        )

        if (validationError.isNotBlank()) {
          Text(validationError, color = accentRed, fontSize = 12.sp)
        }
      }
    },
    confirmButton = {
      Button(
        onClick = {
          val cooldown = cooldownInput.trim().toDoubleOrNull()?.coerceAtLeast(0.0) ?: 10.0
          if (conditions.isEmpty()) {
            validationError = "Hãy bấm '+ Thêm điều kiện' để thêm ít nhất 1 điều kiện."
          } else if (actions.isEmpty()) {
            validationError = "Hãy bấm '+ Thêm hành động chính' để thêm ít nhất 1 hành động."
          } else {
            val cleanName = nameInput.trim()
            onConfirm(
              cleanName,
              logic,
              conditions.toList(),
              actions.toList(),
              elseActions.toList(),
              cooldown,
              enabled,
              cleanName,
            )
          }
        },
        colors = ButtonDefaults.buttonColors(containerColor = accentCyan),
      ) {
        Text(if (existing == null) "Tạo luật" else "Lưu thay đổi", color = Color.White)
      }
    },
    dismissButton = {
      TextButton(onClick = onDismiss) {
        Text("Hủy", color = textSecondary)
      }
    },
  )
}

@Composable
fun SceneEditorDialog(
  devices: List<HardwareDevice>,
  existing: CustomSceneItem? = null,
  accentCyan: Color,
  accentRed: Color,
  cardBg: Color,
  cardBorder: Color,
  textPrimary: Color,
  textSecondary: Color,
  onDismiss: () -> Unit,
  onConfirm: (phrase: String, stepsText: String, steps: List<CustomSceneStep>, enabled: Boolean) -> Unit,
) {
  var phraseInput by remember(existing) { mutableStateOf(existing?.phrase.orEmpty()) }
  var stepsTextInput by remember(existing) { mutableStateOf("") }
  var enabled by remember(existing) { mutableStateOf(existing?.enabled ?: true) }
  var pickerDeviceId by remember { mutableStateOf(devices.firstOrNull()?.serverId ?: "living_room_light") }
  var pickerTurnOn by remember { mutableStateOf(false) }
  val selectedSteps = remember(existing) {
    mutableStateListOf<CustomSceneStep>().apply {
      existing?.steps?.let { addAll(it) }
    }
  }
  var validationError by remember { mutableStateOf("") }

  AlertDialog(
    onDismissRequest = onDismiss,
    containerColor = cardBg,
    title = {
      Text(
        text = if (existing == null) "Tạo ngữ cảnh nhiều bước" else "Sửa ngữ cảnh nhiều bước",
        color = textPrimary,
        fontSize = 16.sp,
        fontWeight = FontWeight.SemiBold,
      )
    },
    text = {
      Column(
        modifier = Modifier.verticalScroll(rememberScrollState()),
        verticalArrangement = Arrangement.spacedBy(8.dp),
      ) {
        OutlinedTextField(
          value = phraseInput,
          onValueChange = {
            phraseInput = it
            validationError = ""
          },
          label = { Text("Tên ngữ cảnh / câu lệnh", fontSize = 12.sp) },
          placeholder = { Text("Ví dụ: Đi ngủ", fontSize = 12.sp) },
          singleLine = true,
          colors = OutlinedTextFieldDefaults.colors(
            focusedTextColor = textPrimary,
            unfocusedTextColor = textPrimary,
            focusedBorderColor = accentCyan,
            unfocusedBorderColor = cardBorder,
          ),
          modifier = Modifier.fillMaxWidth(),
        )

        if (existing != null) {
          Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.SpaceBetween,
            verticalAlignment = Alignment.CenterVertically,
          ) {
            Text("Kích hoạt ngữ cảnh", color = textPrimary, fontSize = 13.sp)
            Switch(
              checked = enabled,
              onCheckedChange = { enabled = it },
              colors = SwitchDefaults.colors(
                checkedThumbColor = Color.White,
                checkedTrackColor = accentCyan,
              ),
            )
          }
        }

        Text("Thêm bước thiết bị", color = textSecondary, fontSize = 12.sp)
        DeviceSelectorRow(devices, pickerDeviceId, { pickerDeviceId = it }, accentCyan)
        Row(
          modifier = Modifier.fillMaxWidth(),
          horizontalArrangement = Arrangement.SpaceBetween,
          verticalAlignment = Alignment.CenterVertically,
        ) {
          Row(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
            val onTxt = if (pickerDeviceId == "main_door") "Mở" else "Bật"
            val offTxt = if (pickerDeviceId == "main_door") "Khóa" else "Tắt"
            TierChip(onTxt, pickerTurnOn, accentCyan, { pickerTurnOn = true })
            TierChip(offTxt, !pickerTurnOn, accentCyan, { pickerTurnOn = false })
          }
          CompactActionChip(
            label = "+ Thêm",
            textColor = accentCyan,
            borderColor = accentCyan,
            bgColor = Color(0xFFE6F3F2),
            onClick = {
              val step = CustomSceneStep(pickerDeviceId, canonicalDeviceAction(pickerDeviceId, pickerTurnOn))
              if (selectedSteps.none { it.deviceId == step.deviceId && it.action == step.action }) {
                selectedSteps.add(step)
                validationError = ""
              }
            },
          )
        }

        if (selectedSteps.isNotEmpty()) {
          Row(
            modifier = Modifier.fillMaxWidth().horizontalScroll(rememberScrollState()),
            horizontalArrangement = Arrangement.spacedBy(6.dp),
          ) {
            selectedSteps.forEach { st ->
              val devName = devices.firstOrNull { it.serverId == st.deviceId }?.name ?: st.deviceId
              CompactActionChip(
                label = "${formatDeviceActionLabel(st.deviceId, devName, st.action)} x",
                textColor = textPrimary,
                borderColor = cardBorder,
                bgColor = Color(0xFFF5F7F7),
                onClick = { selectedSteps.remove(st) },
              )
            }
          }
        }

        OutlinedTextField(
          value = stepsTextInput,
          onValueChange = {
            stepsTextInput = it
            validationError = ""
          },
          label = { Text("Hoặc nhập chuỗi hành động", fontSize = 12.sp) },
          placeholder = { Text("Tắt đèn phòng khách, khóa cửa chính", fontSize = 12.sp) },
          singleLine = false,
          maxLines = 2,
          colors = OutlinedTextFieldDefaults.colors(
            focusedTextColor = textPrimary,
            unfocusedTextColor = textPrimary,
            focusedBorderColor = accentCyan,
            unfocusedBorderColor = cardBorder,
          ),
          modifier = Modifier.fillMaxWidth(),
        )

        if (validationError.isNotBlank()) {
          Text(validationError, color = accentRed, fontSize = 12.sp)
        }
      }
    },
    confirmButton = {
      Button(
        onClick = {
          val phrase = phraseInput.trim()
          val text = stepsTextInput.trim()
          val resolvedSteps = if (selectedSteps.isNotEmpty()) {
            selectedSteps.toList()
          } else {
            parseFallbackSceneSteps(text, devices)
          }
          if (phrase.isBlank()) {
            validationError = "Vui lòng nhập tên ngữ cảnh."
          } else if (resolvedSteps.isEmpty()) {
            validationError = "Hãy bấm '+ Thêm' để thêm ít nhất 1 bước thiết bị."
          } else {
            onConfirm(phrase, text, resolvedSteps, enabled)
          }
        },
        colors = ButtonDefaults.buttonColors(containerColor = accentCyan),
      ) {
        Text(if (existing == null) "Lưu ngữ cảnh" else "Cập nhật", color = Color.White)
      }
    },
    dismissButton = {
      TextButton(onClick = onDismiss) {
        Text("Hủy", color = textSecondary)
      }
    },
  )
}

@Composable
fun ResetAutomationDialog(
  selectedTier: Int,
  accentCyan: Color,
  accentRed: Color,
  cardBg: Color,
  cardBorder: Color,
  textPrimary: Color,
  textSecondary: Color,
  onDismiss: () -> Unit,
  onConfirm: (scope: String, clearAllUsers: Boolean) -> Unit,
) {
  val scopes = remember(selectedTier) {
    buildList {
      add("timers" to "Tất cả hẹn giờ đếm ngược")
      add("schedules" to "Tất cả lịch trình theo giờ")
      add("custom_commands" to "Tất cả ngữ cảnh nhiều bước")
      add("rules" to "Tất cả luật tự động (đơn & phức hợp)")
      add("all" to "Toàn bộ tự động hóa")
      if (selectedTier == 1) {
        add("devices" to "Trạng thái thiết bị về mặc định")
        add("factory" to "Khôi phục cài đặt gốc (Factory)")
      }
    }
  }
  var selectedScope by remember { mutableStateOf("all") }
  var clearAllUsers by remember { mutableStateOf(false) }

  AlertDialog(
    onDismissRequest = onDismiss,
    containerColor = cardBg,
    title = {
      Text(
        text = "Đặt lại Tự động hóa",
        color = textPrimary,
        fontSize = 16.sp,
        fontWeight = FontWeight.SemiBold,
      )
    },
    text = {
      Column(
        modifier = Modifier.verticalScroll(rememberScrollState()),
        verticalArrangement = Arrangement.spacedBy(8.dp),
      ) {
        Text(
          text = "Chọn phạm vi đặt lại. Thao tác này sẽ qua bước xác nhận bảo mật trước khi thực thi.",
          color = textSecondary,
          fontSize = 12.sp,
        )
        scopes.forEach { (scopeKey, label) ->
          val isSelected = selectedScope == scopeKey
          val isDanger = scopeKey == "factory" || scopeKey == "devices"
          Row(
            modifier = Modifier
              .fillMaxWidth()
              .clip(RoundedCornerShape(10.dp))
              .background(
                when {
                  isSelected && isDanger -> Color(0xFFFDF2F2)
                  isSelected -> Color(0xFFE6F3F2)
                  else -> Color(0xFFF5F7F7)
                }
              )
              .border(
                1.dp,
                when {
                  isSelected && isDanger -> accentRed
                  isSelected -> accentCyan
                  else -> cardBorder
                },
                RoundedCornerShape(10.dp),
              )
              .clickable { selectedScope = scopeKey }
              .padding(horizontal = 12.dp, vertical = 10.dp),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.SpaceBetween,
          ) {
            Text(
              text = label,
              color = if (isDanger) accentRed else textPrimary,
              fontSize = 13.sp,
              fontWeight = if (isSelected) FontWeight.SemiBold else FontWeight.Normal,
              maxLines = 2,
              overflow = TextOverflow.Ellipsis,
              modifier = Modifier.weight(1f),
            )
            if (isSelected) {
              Text(
                text = "Chọn",
                color = if (isDanger) accentRed else accentCyan,
                fontSize = 11.sp,
                fontWeight = FontWeight.Bold,
              )
            }
          }
        }
        if (selectedTier == 1) {
          Row(
            modifier = Modifier
              .fillMaxWidth()
              .clickable { clearAllUsers = !clearAllUsers },
            verticalAlignment = Alignment.CenterVertically,
          ) {
            Checkbox(
              checked = clearAllUsers,
              onCheckedChange = { clearAllUsers = it },
              colors = CheckboxDefaults.colors(checkedColor = accentRed),
            )
            Text(
              text = "Đặt lại dữ liệu của tất cả thành viên (Chủ nhà)",
              color = textPrimary,
              fontSize = 12.sp,
            )
          }
        }
      }
    },
    confirmButton = {
      Button(
        onClick = { onConfirm(selectedScope, clearAllUsers && selectedTier == 1) },
        colors = ButtonDefaults.buttonColors(containerColor = accentRed),
      ) {
        Text("Tiếp tục đặt lại", color = Color.White)
      }
    },
    dismissButton = {
      TextButton(onClick = onDismiss) {
        Text("Hủy", color = textSecondary)
      }
    },
  )
}

private fun parseFallbackSceneSteps(rawText: String, devices: List<HardwareDevice>): List<CustomSceneStep> {
  if (rawText.isBlank()) return emptyList()
  val allowedIds = devices.map { it.serverId }.toSet()
  val parts = rawText.split(',', ';', '\n').map { it.trim() }.filter { it.isNotEmpty() }
  val out = mutableListOf<CustomSceneStep>()
  for (part in parts) {
    val low = part.lowercase(Locale.getDefault())
    val turnOn = low.contains("bật") || low.contains("bat") || low.contains("mở") || low.contains("mo")
    val turnOff = low.contains("tắt") || low.contains("tat") || low.contains("đóng") || low.contains("dong") || low.contains("khóa") || low.contains("khoa")
    if (!turnOn && !turnOff) continue
    val isOn = turnOn && !turnOff
    val matchedId = when {
      low.contains("phòng khách") || low.contains("phong khach") -> "living_room_light"
      low.contains("phòng ngủ") || low.contains("phong ngu") -> "bedroom_light"
      low.contains("cửa") || low.contains("cua") -> "main_door"
      low.contains("bơm") || low.contains("bom") || low.contains("tưới") || low.contains("tuoi") -> "garden_pump"
      low.contains("còi") || low.contains("coi") || low.contains("báo động") -> "alarm_siren"
      low.contains("loa") || low.contains("pam8403") -> "speaker_amp"
      else -> null
    }
    if (matchedId != null && (allowedIds.isEmpty() || matchedId in allowedIds)) {
      val step = CustomSceneStep(matchedId, canonicalDeviceAction(matchedId, isOn))
      if (out.none { it.deviceId == step.deviceId && it.action == step.action }) {
        out.add(step)
      }
    }
  }
  return out
}
