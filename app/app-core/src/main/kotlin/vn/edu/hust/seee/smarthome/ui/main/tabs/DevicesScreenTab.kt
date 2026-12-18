package vn.edu.hust.seee.smarthome.ui.main.tabs

import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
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
import vn.edu.hust.seee.smarthome.ui.main.components.DeviceRowCard
import vn.edu.hust.seee.smarthome.ui.main.components.HouseModeCard
import vn.edu.hust.seee.smarthome.ui.main.components.PendingConfirmationBanner
import vn.edu.hust.seee.smarthome.ui.main.components.TierChip
import vn.edu.hust.seee.smarthome.ui.main.models.AutomationRuleItem
import vn.edu.hust.seee.smarthome.ui.main.models.ClockScheduleItem
import vn.edu.hust.seee.smarthome.ui.main.models.CompoundActionItem
import vn.edu.hust.seee.smarthome.ui.main.models.CompoundConditionItem
import vn.edu.hust.seee.smarthome.ui.main.models.CompoundRuleItem
import vn.edu.hust.seee.smarthome.ui.main.models.CountdownTimerItem
import vn.edu.hust.seee.smarthome.ui.main.models.CustomSceneItem
import vn.edu.hust.seee.smarthome.ui.main.models.CustomSceneStep
import vn.edu.hust.seee.smarthome.ui.main.models.HardwareDevice
import vn.edu.hust.seee.smarthome.ui.main.models.PendingAutomationConfirmation
import vn.edu.hust.seee.smarthome.ui.main.models.canonicalDeviceAction
import vn.edu.hust.seee.smarthome.ui.main.models.canonicalWhenState
import vn.edu.hust.seee.smarthome.ui.main.models.formatDeviceActionLabel
import vn.edu.hust.seee.smarthome.ui.main.models.formatWeekdaysVi

@Composable
fun DevicesScreenTab(
  devices: List<HardwareDevice>,
  deviceStates: Map<String, Boolean>,
  selectedRoomFilter: String,
  onSelectRoomFilter: (String) -> Unit,
  onToggleDevice: (HardwareDevice, Boolean) -> Unit,
  activeTimers: List<CountdownTimerItem>,
  onCreateTimerShortcut: () -> Unit = {},
  accentCyan: Color,
  cardBg: Color,
  cardBorder: Color,
  bgDark: Color,
  textPrimary: Color,
  textSecondary: Color,
  modifier: Modifier = Modifier,
  clockSchedules: List<ClockScheduleItem> = emptyList(),
  automationRules: List<AutomationRuleItem> = emptyList(),
  customScenes: List<CustomSceneItem> = emptyList(),
  automationStatusMessage: String = "",
  automationStatusIsError: Boolean = false,
  onClearAutomationStatus: () -> Unit = {},
  onCreateTimer: (deviceId: String, action: String, seconds: Int, repeat: String) -> Unit = { _, _, _, _ -> },
  onDeleteTimer: (timerId: String) -> Unit = {},
  onCreateSchedule: (deviceId: String, action: String, timeHhmm: String, scheduleType: String, weekdays: List<Int>, label: String) -> Unit = { _, _, _, _, _, _ -> },
  onDeleteSchedule: (scheduleId: String) -> Unit = {},
  onCreateRule: (whenDeviceId: String, whenState: String, thenDeviceId: String, thenAction: String, label: String) -> Unit = { _, _, _, _, _ -> },
  onDeleteRule: (ruleId: String) -> Unit = {},
  onCreateScene: (phrase: String, stepsText: String, steps: List<CustomSceneStep>) -> Unit = { _, _, _ -> },
  onDeleteScene: (commandId: String) -> Unit = {},
  onRunScene: (CustomSceneItem) -> Unit = {},
  accentRed: Color = Color(0xFFC83E3B),
  isAuthenticated: Boolean = true,
  selectedTier: Int = 1,
  onNavigateToAuth: () -> Unit = {},
  onNavigateToQr: () -> Unit = {},
  boardOnline: Boolean = true,
  boardLastSeenVi: String = "",
  deviceBoardOnline: Map<String, Boolean> = emptyMap(),
  deviceLastSeenVi: Map<String, String> = emptyMap(),
  onDeviceOfflineTap: (HardwareDevice) -> Unit = {},
  houseMode: String = "HOME",
  onSetHouseMode: (String) -> Unit = {},
  onUpdateTimer: (timerId: String, deviceId: String, action: String, seconds: Int, repeat: String) -> Unit = { _, _, _, _, _ -> },
  onUpdateSchedule: (scheduleId: String, deviceId: String?, action: String?, timeHhmm: String?, scheduleType: String?, weekdays: List<Int>?, enabled: Boolean?, label: String?) -> Unit = { _, _, _, _, _, _, _, _ -> },
  onToggleScheduleEnabled: (scheduleId: String, enabled: Boolean) -> Unit = { _, _ -> },
  onToggleRuleEnabled: (ruleId: String, enabled: Boolean) -> Unit = { _, _ -> },
  compoundRules: List<CompoundRuleItem> = emptyList(),
  onCreateCompoundRule: (name: String, logic: String, conditions: List<CompoundConditionItem>, actions: List<CompoundActionItem>, elseActions: List<CompoundActionItem>, cooldownSeconds: Double, label: String) -> Unit = { _, _, _, _, _, _, _ -> },
  onUpdateCompoundRule: (ruleId: String, name: String, logic: String, conditions: List<CompoundConditionItem>, actions: List<CompoundActionItem>, elseActions: List<CompoundActionItem>, cooldownSeconds: Double, enabled: Boolean, label: String) -> Unit = { _, _, _, _, _, _, _, _, _ -> },
  onToggleCompoundRuleEnabled: (ruleId: String, enabled: Boolean) -> Unit = { _, _ -> },
  onDeleteCompoundRule: (ruleId: String) -> Unit = {},
  onUpdateScene: (commandId: String, phrase: String, stepsText: String, steps: List<CustomSceneStep>, enabled: Boolean) -> Unit = { _, _, _, _, _ -> },
  onToggleSceneEnabled: (commandId: String, enabled: Boolean) -> Unit = { _, _ -> },
  onResetAutomation: (scope: String) -> Unit = {},
  pendingConfirmation: PendingAutomationConfirmation? = null,
  onConfirmPendingAutomation: (pendingId: String, confirmed: Boolean) -> Unit = { _, _ -> },
  offlineLockedDevices: List<String> = listOf("main_door", "alarm_siren"),
) {
  var showTimerDialog by remember { mutableStateOf(false) }
  var editingTimer by remember { mutableStateOf<CountdownTimerItem?>(null) }

  var showScheduleDialog by remember { mutableStateOf(false) }
  var editingSchedule by remember { mutableStateOf<ClockScheduleItem?>(null) }

  var showCreateRuleDialog by remember { mutableStateOf(false) }

  var showCompoundDialog by remember { mutableStateOf(false) }
  var editingCompound by remember { mutableStateOf<CompoundRuleItem?>(null) }

  var showSceneDialog by remember { mutableStateOf(false) }
  var editingScene by remember { mutableStateOf<CustomSceneItem?>(null) }

  var showResetDialog by remember { mutableStateOf(false) }

  Column(
    modifier = modifier.fillMaxWidth().padding(bottom = 16.dp),
    verticalArrangement = Arrangement.spacedBy(10.dp),
  ) {
    if (!isAuthenticated) {
      Column(
        modifier = Modifier
          .fillMaxWidth()
          .clip(RoundedCornerShape(16.dp))
          .background(cardBg)
          .border(1.dp, cardBorder, RoundedCornerShape(16.dp))
          .padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(10.dp),
      ) {
        Text(
          text = "Yêu cầu đăng nhập",
          color = textPrimary,
          fontSize = 16.sp,
          fontWeight = FontWeight.SemiBold,
        )
        Text(
          text = "Đăng nhập hoặc quét mã QR mời khách để xem danh sách thiết bị thuộc quyền của bạn.",
          color = textSecondary,
          fontSize = 13.sp,
        )
        Row(
          modifier = Modifier.fillMaxWidth(),
          horizontalArrangement = Arrangement.spacedBy(10.dp),
        ) {
          Button(
            onClick = onNavigateToAuth,
            colors = ButtonDefaults.buttonColors(containerColor = accentCyan),
            shape = RoundedCornerShape(10.dp),
            modifier = Modifier.weight(1f).heightIn(min = 46.dp),
          ) {
            Text("Đăng nhập", color = Color.White, fontSize = 13.sp, fontWeight = FontWeight.Medium)
          }
          Button(
            onClick = onNavigateToQr,
            colors = ButtonDefaults.buttonColors(containerColor = cardBg, contentColor = textPrimary),
            shape = RoundedCornerShape(10.dp),
            modifier = Modifier
              .weight(1f)
              .heightIn(min = 46.dp)
              .border(1.dp, cardBorder, RoundedCornerShape(10.dp)),
          ) {
            Text("Quét mã QR", fontSize = 13.sp, fontWeight = FontWeight.Medium)
          }
        }
      }
      return@Column
    }

    // Hộp thoại / Banner xác nhận 2 bước (KHÔNG tự confirm ngầm)
    if (pendingConfirmation != null) {
      PendingConfirmationBanner(
        pending = pendingConfirmation,
        accentCyan = accentCyan,
        accentRed = accentRed,
        textPrimary = textPrimary,
        textSecondary = textSecondary,
        onConfirm = onConfirmPendingAutomation,
      )
    }

    // Chế độ nhà HOME / AWAY
    HouseModeCard(
      houseMode = houseMode,
      canEdit = selectedTier in 1..2,
      accentCyan = accentCyan,
      cardBg = cardBg,
      cardBorder = cardBorder,
      textPrimary = textPrimary,
      textSecondary = textSecondary,
      onSetHouseMode = onSetHouseMode,
    )

    // 1. Danh sách thiết bị theo phòng & GPIO
    val availableRooms = remember(devices) {
      listOf("Tất cả") + devices.map { it.pinInfo }.distinct()
    }
    Column(
      modifier = Modifier
        .fillMaxWidth()
        .clip(RoundedCornerShape(16.dp))
        .background(cardBg)
        .border(1.dp, cardBorder, RoundedCornerShape(16.dp))
        .padding(10.dp),
      verticalArrangement = Arrangement.spacedBy(6.dp),
    ) {
      Row(
        modifier = Modifier
          .fillMaxWidth()
          .horizontalScroll(rememberScrollState()),
        horizontalArrangement = Arrangement.spacedBy(8.dp),
      ) {
        availableRooms.forEach { room ->
          TierChip(
            label = room,
            selected = selectedRoomFilter == room,
            activeColor = accentCyan,
            onClick = { onSelectRoomFilter(room) },
          )
        }
      }

      if (!boardOnline) {
        Box(
          modifier = Modifier
            .fillMaxWidth()
            .clip(RoundedCornerShape(10.dp))
            .background(Color(0xFFFEF5F5))
            .border(1.dp, Color(0xFFEBC8C7), RoundedCornerShape(10.dp))
            .padding(horizontal = 10.dp, vertical = 8.dp),
        ) {
          Text(
            text = buildString {
              append("Mạch ESP8266 đang mất kết nối")
              if (boardLastSeenVi.isNotBlank()) append(" · Lần cuối: $boardLastSeenVi")
              append(". Các thiết bị bảo mật được khóa an toàn.")
            },
            color = accentRed,
            fontSize = 11.sp,
            fontWeight = FontWeight.Medium,
          )
        }
      }

      val filteredDevices = if (selectedRoomFilter == "Tất cả") {
        devices
      } else {
        devices.filter { it.pinInfo == selectedRoomFilter }
      }

      filteredDevices.forEach { dev ->
        val isOn = deviceStates[dev.serverId] == true
        val lockedOffline = !boardOnline && (dev.serverId in offlineLockedDevices)
        val devOnline = boardOnline && (deviceBoardOnline[dev.serverId] != false) && !lockedOffline
        val devLastSeen = deviceLastSeenVi[dev.serverId].orEmpty().ifBlank { boardLastSeenVi }
        DeviceRowCard(
          dev = dev,
          isOn = isOn,
          accentCyan = accentCyan,
          cardBorder = cardBorder,
          textPrimary = textPrimary,
          textSecondary = textSecondary,
          onToggle = { newValue -> onToggleDevice(dev, newValue) },
          boardOnline = devOnline,
          lastSeenVi = devLastSeen,
          onOfflineTap = { onDeviceOfflineTap(dev) },
        )
      }
    }

    if (automationStatusMessage.isNotBlank()) {
      Row(
        modifier = Modifier
          .fillMaxWidth()
          .clip(RoundedCornerShape(12.dp))
          .background(if (automationStatusIsError) Color(0xFFFDF2F2) else Color(0xFFE6F3F2))
          .border(
            1.dp,
            if (automationStatusIsError) accentRed else accentCyan,
            RoundedCornerShape(12.dp),
          )
          .padding(horizontal = 12.dp, vertical = 10.dp),
        horizontalArrangement = Arrangement.SpaceBetween,
        verticalAlignment = Alignment.CenterVertically,
      ) {
        Text(
          text = automationStatusMessage,
          color = if (automationStatusIsError) accentRed else textPrimary,
          fontSize = 12.sp,
          fontWeight = FontWeight.Medium,
          modifier = Modifier.weight(1f).padding(end = 8.dp),
        )
        Text(
          text = "Đóng",
          color = if (automationStatusIsError) accentRed else accentCyan,
          fontSize = 12.sp,
          fontWeight = FontWeight.SemiBold,
          modifier = Modifier
            .clip(RoundedCornerShape(6.dp))
            .clickable { onClearAutomationStatus() }
            .padding(horizontal = 8.dp, vertical = 6.dp),
        )
      }
    }

    if (selectedTier in 1..2) {
      // 2. Hẹn giờ đếm ngược & Lịch giờ (VN) - hỗ trợ weekly + Edit + Toggle
      Column(
        modifier = Modifier
          .fillMaxWidth()
          .clip(RoundedCornerShape(16.dp))
          .background(cardBg)
          .border(1.dp, cardBorder, RoundedCornerShape(16.dp))
          .padding(12.dp),
        verticalArrangement = Arrangement.spacedBy(8.dp),
      ) {
        Row(
          modifier = Modifier.fillMaxWidth(),
          horizontalArrangement = Arrangement.SpaceBetween,
          verticalAlignment = Alignment.CenterVertically,
        ) {
          Text(
            text = "Hẹn giờ & Lịch giờ (VN)",
            color = textPrimary,
            fontSize = 15.sp,
            fontWeight = FontWeight.SemiBold,
            modifier = Modifier.weight(1f),
          )
        }
        Row(
          modifier = Modifier.fillMaxWidth(),
          horizontalArrangement = Arrangement.spacedBy(8.dp),
        ) {
          CompactActionChip(
            label = "+ Đếm ngược",
            textColor = accentCyan,
            borderColor = accentCyan,
            bgColor = Color(0xFFE6F3F2),
            modifier = Modifier.weight(1f),
            onClick = {
              editingTimer = null
              showTimerDialog = true
            },
          )
          CompactActionChip(
            label = "+ Đặt lịch",
            textColor = accentCyan,
            borderColor = accentCyan,
            bgColor = Color(0xFFE6F3F2),
            modifier = Modifier.weight(1f),
            onClick = {
              editingSchedule = null
              showScheduleDialog = true
            },
          )
        }

        if (activeTimers.isEmpty() && clockSchedules.isEmpty()) {
          Text(
            text = "Chưa có hẹn giờ đếm ngược hoặc lịch theo giờ.",
            color = textSecondary,
            fontSize = 12.sp,
          )
        } else {
          activeTimers.forEach { t ->
            Column(
              modifier = Modifier
                .fillMaxWidth()
                .clip(RoundedCornerShape(12.dp))
                .background(bgDark)
                .border(1.dp, cardBorder, RoundedCornerShape(12.dp))
                .padding(10.dp),
              verticalArrangement = Arrangement.spacedBy(6.dp),
            ) {
              Text(
                text = formatDeviceActionLabel(t.deviceId, t.deviceName, t.action),
                color = textPrimary,
                fontSize = 13.sp,
                fontWeight = FontWeight.Medium,
              )
              val sub = buildString {
                append("Còn ${t.remainingLabel.ifBlank { "${t.remainingSeconds} giây" }}")
                if (t.targetVnTime.isNotBlank()) append(" · Lúc ${t.targetVnTime}")
                if (t.repeat == "daily") append(" · Hằng ngày")
              }
              Text(text = sub, color = textSecondary, fontSize = 11.sp)
              Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.spacedBy(8.dp),
              ) {
                CompactActionChip(
                  label = "Sửa",
                  textColor = accentCyan,
                  borderColor = accentCyan,
                  bgColor = Color(0xFFE6F3F2),
                  modifier = Modifier.weight(1f),
                  onClick = {
                    editingTimer = t
                    showTimerDialog = true
                  },
                )
                CompactActionChip(
                  label = "Xóa",
                  textColor = accentRed,
                  borderColor = Color(0xFFF1C6C5),
                  bgColor = Color(0xFFFDF2F2),
                  modifier = Modifier.weight(1f),
                  onClick = { onDeleteTimer(t.id) },
                )
              }
            }
          }

          clockSchedules.forEach { sc ->
            val modeText = when (sc.scheduleType) {
              "daily" -> "Hằng ngày"
              "weekly" -> sc.weekdaysLabel.ifBlank { formatWeekdaysVi(sc.weekdays).ifBlank { "Hằng tuần" } }
              else -> "Một lần"
            }
            val ownerSuffix = if (sc.ownerName.isNotBlank()) " · ${sc.ownerName}" else ""
            Column(
              modifier = Modifier
                .fillMaxWidth()
                .clip(RoundedCornerShape(12.dp))
                .background(bgDark)
                .border(1.dp, cardBorder, RoundedCornerShape(12.dp))
                .padding(10.dp),
              verticalArrangement = Arrangement.spacedBy(6.dp),
            ) {
              Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically,
              ) {
                Column(modifier = Modifier.weight(1f).padding(end = 8.dp)) {
                  Text(
                    text = "${sc.timeHhmm} · ${sc.label.ifBlank { formatDeviceActionLabel(sc.deviceId, sc.deviceName, sc.action) }}",
                    color = if (sc.enabled) textPrimary else textSecondary,
                    fontSize = 13.sp,
                    fontWeight = FontWeight.Medium,
                    maxLines = 2,
                    overflow = TextOverflow.Ellipsis,
                  )
                  Text(
                    text = "$modeText (${sc.timezone})$ownerSuffix",
                    color = textSecondary,
                    fontSize = 11.sp,
                  )
                }
                Switch(
                  checked = sc.enabled,
                  onCheckedChange = { onToggleScheduleEnabled(sc.scheduleId, it) },
                  colors = SwitchDefaults.colors(
                    checkedThumbColor = Color.White,
                    checkedTrackColor = accentCyan,
                  ),
                )
              }
              Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.spacedBy(8.dp),
              ) {
                CompactActionChip(
                  label = "Sửa",
                  textColor = accentCyan,
                  borderColor = accentCyan,
                  bgColor = Color(0xFFE6F3F2),
                  modifier = Modifier.weight(1f),
                  onClick = {
                    editingSchedule = sc
                    showScheduleDialog = true
                  },
                )
                CompactActionChip(
                  label = "Xóa",
                  textColor = accentRed,
                  borderColor = Color(0xFFF1C6C5),
                  bgColor = Color(0xFFFDF2F2),
                  modifier = Modifier.weight(1f),
                  onClick = { onDeleteSchedule(sc.scheduleId) },
                )
              }
            }
          }
        }
      }

      // 3. Lệnh liên kết phức hợp (Compound Rules - /api/compound_rules)
      Column(
        modifier = Modifier
          .fillMaxWidth()
          .clip(RoundedCornerShape(16.dp))
          .background(cardBg)
          .border(1.dp, cardBorder, RoundedCornerShape(16.dp))
          .padding(12.dp),
        verticalArrangement = Arrangement.spacedBy(8.dp),
      ) {
        Row(
          modifier = Modifier.fillMaxWidth(),
          horizontalArrangement = Arrangement.SpaceBetween,
          verticalAlignment = Alignment.CenterVertically,
        ) {
          Text(
            text = "Lệnh liên kết phức hợp",
            color = textPrimary,
            fontSize = 15.sp,
            fontWeight = FontWeight.SemiBold,
            modifier = Modifier.weight(1f),
          )
          CompactActionChip(
            label = "+ Tạo mới",
            textColor = accentCyan,
            borderColor = accentCyan,
            bgColor = Color(0xFFE6F3F2),
            onClick = {
              editingCompound = null
              showCompoundDialog = true
            },
          )
        }

        if (compoundRules.isEmpty()) {
          Text(
            text = "Chưa có lệnh liên kết điều kiện cảm biến, khung giờ hoặc chế độ nhà.",
            color = textSecondary,
            fontSize = 12.sp,
          )
        } else {
          compoundRules.forEach { cr ->
            val condDesc = cr.conditions.joinToString(" ${cr.logic} ") { c ->
              formatCompoundConditionShort(c, devices)
            }
            val actDesc = cr.actions.joinToString(", ") { a ->
              val dName = devices.firstOrNull { it.serverId == a.deviceId }?.name ?: a.deviceId
              formatDeviceActionLabel(a.deviceId, dName, a.action)
            }
            Column(
              modifier = Modifier
                .fillMaxWidth()
                .clip(RoundedCornerShape(12.dp))
                .background(bgDark)
                .border(1.dp, cardBorder, RoundedCornerShape(12.dp))
                .padding(10.dp),
              verticalArrangement = Arrangement.spacedBy(6.dp),
            ) {
              Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically,
              ) {
                Column(modifier = Modifier.weight(1f).padding(end = 8.dp)) {
                  Text(
                    text = cr.name.ifBlank { cr.label.ifBlank { "Luật ${cr.logic}" } },
                    color = if (cr.enabled) textPrimary else textSecondary,
                    fontSize = 13.sp,
                    fontWeight = FontWeight.SemiBold,
                    maxLines = 2,
                    overflow = TextOverflow.Ellipsis,
                  )
                  Text(
                    text = "Nếu ($condDesc) -> $actDesc",
                    color = textSecondary,
                    fontSize = 11.sp,
                    maxLines = 3,
                    overflow = TextOverflow.Ellipsis,
                  )
                  Text(
                    text = "Cooldown: ${cr.cooldownSeconds.toInt()}s · Logic: ${cr.logic}",
                    color = textSecondary,
                    fontSize = 11.sp,
                  )
                }
                Switch(
                  checked = cr.enabled,
                  onCheckedChange = { onToggleCompoundRuleEnabled(cr.ruleId, it) },
                  colors = SwitchDefaults.colors(
                    checkedThumbColor = Color.White,
                    checkedTrackColor = accentCyan,
                  ),
                )
              }
              Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.spacedBy(8.dp),
              ) {
                CompactActionChip(
                  label = "Sửa",
                  textColor = accentCyan,
                  borderColor = accentCyan,
                  bgColor = Color(0xFFE6F3F2),
                  modifier = Modifier.weight(1f),
                  onClick = {
                    editingCompound = cr
                    showCompoundDialog = true
                  },
                )
                CompactActionChip(
                  label = "Xóa",
                  textColor = accentRed,
                  borderColor = Color(0xFFF1C6C5),
                  bgColor = Color(0xFFFDF2F2),
                  modifier = Modifier.weight(1f),
                  onClick = { onDeleteCompoundRule(cr.ruleId) },
                )
              }
            }
          }
        }
      }

      // 4. Luật liên kết thiết bị cơ bản (Simple Rules)
      Column(
        modifier = Modifier
          .fillMaxWidth()
          .clip(RoundedCornerShape(16.dp))
          .background(cardBg)
          .border(1.dp, cardBorder, RoundedCornerShape(16.dp))
          .padding(12.dp),
        verticalArrangement = Arrangement.spacedBy(8.dp),
      ) {
        Row(
          modifier = Modifier.fillMaxWidth(),
          horizontalArrangement = Arrangement.SpaceBetween,
          verticalAlignment = Alignment.CenterVertically,
        ) {
          Text(
            text = "Luật liên kết thiết bị",
            color = textPrimary,
            fontSize = 15.sp,
            fontWeight = FontWeight.SemiBold,
            modifier = Modifier.weight(1f),
          )
          CompactActionChip(
            label = "+ Tạo luật",
            textColor = accentCyan,
            borderColor = accentCyan,
            bgColor = Color(0xFFE6F3F2),
            onClick = { showCreateRuleDialog = true },
          )
        }

        if (automationRules.isEmpty()) {
          Text(
            text = "Chưa có luật liên kết (Khi thiết bị A bật/tắt thì điều khiển thiết bị B).",
            color = textSecondary,
            fontSize = 12.sp,
          )
        } else {
          automationRules.forEach { rule ->
            val fallbackTitle =
              "Khi ${rule.whenDeviceName} = ${rule.whenState} -> ${formatDeviceActionLabel(rule.thenDeviceId, rule.thenDeviceName, rule.thenAction)}"
            Column(
              modifier = Modifier
                .fillMaxWidth()
                .clip(RoundedCornerShape(12.dp))
                .background(bgDark)
                .border(1.dp, cardBorder, RoundedCornerShape(12.dp))
                .padding(10.dp),
              verticalArrangement = Arrangement.spacedBy(6.dp),
            ) {
              Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically,
              ) {
                Column(modifier = Modifier.weight(1f).padding(end = 8.dp)) {
                  Text(
                    text = rule.label.ifBlank { fallbackTitle },
                    color = if (rule.enabled) textPrimary else textSecondary,
                    fontSize = 13.sp,
                    fontWeight = FontWeight.Medium,
                    maxLines = 2,
                    overflow = TextOverflow.Ellipsis,
                  )
                  if (rule.ownerName.isNotBlank()) {
                    Text(
                      text = "Tạo bởi ${rule.ownerName} (Tầng ${rule.ownerTier})",
                      color = textSecondary,
                      fontSize = 11.sp,
                    )
                  }
                }
                Switch(
                  checked = rule.enabled,
                  onCheckedChange = { onToggleRuleEnabled(rule.ruleId, it) },
                  colors = SwitchDefaults.colors(
                    checkedThumbColor = Color.White,
                    checkedTrackColor = accentCyan,
                  ),
                )
              }
              CompactActionChip(
                label = "Xóa luật",
                textColor = accentRed,
                borderColor = Color(0xFFF1C6C5),
                bgColor = Color(0xFFFDF2F2),
                modifier = Modifier.fillMaxWidth(),
                onClick = { onDeleteRule(rule.ruleId) },
              )
            }
          }
        }
      }

      // 5. Ngữ cảnh nhiều bước (Scenes - hỗ trợ Chạy / Bật-Tắt / Sửa / Xóa)
      Column(
        modifier = Modifier
          .fillMaxWidth()
          .clip(RoundedCornerShape(16.dp))
          .background(cardBg)
          .border(1.dp, cardBorder, RoundedCornerShape(16.dp))
          .padding(12.dp),
        verticalArrangement = Arrangement.spacedBy(8.dp),
      ) {
        Row(
          modifier = Modifier.fillMaxWidth(),
          horizontalArrangement = Arrangement.SpaceBetween,
          verticalAlignment = Alignment.CenterVertically,
        ) {
          Text(
            text = "Ngữ cảnh nhiều bước",
            color = textPrimary,
            fontSize = 15.sp,
            fontWeight = FontWeight.SemiBold,
            modifier = Modifier.weight(1f),
          )
          CompactActionChip(
            label = "+ Tạo ngữ cảnh",
            textColor = accentCyan,
            borderColor = accentCyan,
            bgColor = Color(0xFFE6F3F2),
            onClick = {
              editingScene = null
              showSceneDialog = true
            },
          )
        }

        if (customScenes.isEmpty()) {
          Text(
            text = "Chưa có ngữ cảnh tùy chỉnh (Ví dụ: Đi ngủ -> Tắt đèn, khóa cửa).",
            color = textSecondary,
            fontSize = 12.sp,
          )
        } else {
          customScenes.forEach { scene ->
            Column(
              modifier = Modifier
                .fillMaxWidth()
                .clip(RoundedCornerShape(12.dp))
                .background(bgDark)
                .border(1.dp, cardBorder, RoundedCornerShape(12.dp))
                .padding(10.dp),
              verticalArrangement = Arrangement.spacedBy(6.dp),
            ) {
              Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically,
              ) {
                Column(modifier = Modifier.weight(1f).padding(end = 8.dp)) {
                  Text(
                    text = scene.phrase,
                    color = if (scene.enabled) textPrimary else textSecondary,
                    fontSize = 13.sp,
                    fontWeight = FontWeight.Medium,
                    maxLines = 1,
                    overflow = TextOverflow.Ellipsis,
                  )
                  Text(
                    text = scene.stepsSummary.ifBlank { "${scene.steps.size} bước thiết bị" },
                    color = textSecondary,
                    fontSize = 11.sp,
                    maxLines = 2,
                    overflow = TextOverflow.Ellipsis,
                  )
                }
                Switch(
                  checked = scene.enabled,
                  onCheckedChange = { onToggleSceneEnabled(scene.commandId, it) },
                  colors = SwitchDefaults.colors(
                    checkedThumbColor = Color.White,
                    checkedTrackColor = accentCyan,
                  ),
                )
              }
              Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.spacedBy(6.dp),
              ) {
                Button(
                  onClick = { onRunScene(scene) },
                  enabled = scene.enabled,
                  colors = ButtonDefaults.buttonColors(containerColor = accentCyan),
                  shape = RoundedCornerShape(8.dp),
                  contentPadding = PaddingValues(horizontal = 10.dp, vertical = 6.dp),
                  modifier = Modifier.weight(1f).heightIn(min = 44.dp),
                ) {
                  Text("Chạy", color = Color.White, fontSize = 12.sp, fontWeight = FontWeight.Medium)
                }
                CompactActionChip(
                  label = "Sửa",
                  textColor = accentCyan,
                  borderColor = accentCyan,
                  bgColor = Color(0xFFE6F3F2),
                  modifier = Modifier.weight(1f),
                  onClick = {
                    editingScene = scene
                    showSceneDialog = true
                  },
                )
                CompactActionChip(
                  label = "Xóa",
                  textColor = accentRed,
                  borderColor = Color(0xFFF1C6C5),
                  bgColor = Color(0xFFFDF2F2),
                  modifier = Modifier.weight(1f),
                  onClick = { onDeleteScene(scene.commandId) },
                )
              }
            }
          }
        }
      }

      // 6. Reset tự động hóa có chọn phạm vi (Chỉ Chủ nhà Tier 1)
      if (selectedTier == 1) {
        Column(
          modifier = Modifier
            .fillMaxWidth()
            .clip(RoundedCornerShape(16.dp))
            .background(cardBg)
            .border(1.dp, cardBorder, RoundedCornerShape(16.dp))
            .padding(12.dp),
          verticalArrangement = Arrangement.spacedBy(8.dp),
        ) {
          Text(
            text = "Khôi phục / Reset tự động hóa",
            color = textPrimary,
            fontSize = 14.sp,
            fontWeight = FontWeight.SemiBold,
          )
          Text(
            text = "Chọn phạm vi cần xóa sạch hẹn giờ, lịch, luật liên kết hoặc đặt lại toàn bộ cấu hình.",
            color = textSecondary,
            fontSize = 12.sp,
          )
          Button(
            onClick = { showResetDialog = true },
            colors = ButtonDefaults.buttonColors(containerColor = Color(0xFFFDF2F2), contentColor = accentRed),
            shape = RoundedCornerShape(10.dp),
            modifier = Modifier
              .fillMaxWidth()
              .heightIn(min = 46.dp)
              .border(1.dp, Color(0xFFF1C6C5), RoundedCornerShape(10.dp)),
          ) {
            Text("Reset tự động hóa có chọn phạm vi", fontSize = 13.sp, fontWeight = FontWeight.Medium)
          }
        }
      }
    }
  }

  if (showTimerDialog) {
    CreateOrEditTimerDialog(
      devices = devices,
      initialTimer = editingTimer,
      accentCyan = accentCyan,
      cardBg = cardBg,
      cardBorder = cardBorder,
      textPrimary = textPrimary,
      textSecondary = textSecondary,
      onDismiss = { showTimerDialog = false },
      onConfirm = { devId, act, secs, rep ->
        showTimerDialog = false
        val target = editingTimer
        if (target == null) {
          onCreateTimer(devId, act, secs, rep)
        } else {
          onUpdateTimer(target.id, devId, act, secs, rep)
        }
      },
    )
  }

  if (showScheduleDialog) {
    CreateOrEditClockScheduleDialog(
      devices = devices,
      initialSchedule = editingSchedule,
      accentCyan = accentCyan,
      accentRed = accentRed,
      cardBg = cardBg,
      cardBorder = cardBorder,
      textPrimary = textPrimary,
      textSecondary = textSecondary,
      onDismiss = { showScheduleDialog = false },
      onConfirm = { devId, act, hhmm, type, weekdays, lbl ->
        showScheduleDialog = false
        val target = editingSchedule
        if (target == null) {
          onCreateSchedule(devId, act, hhmm, type, weekdays, lbl)
        } else {
          onUpdateSchedule(target.scheduleId, devId, act, hhmm, type, weekdays, target.enabled, lbl)
        }
      },
    )
  }

  if (showCreateRuleDialog) {
    CreateAutomationRuleDialog(
      devices = devices,
      accentCyan = accentCyan,
      accentRed = accentRed,
      cardBg = cardBg,
      cardBorder = cardBorder,
      textPrimary = textPrimary,
      textSecondary = textSecondary,
      onDismiss = { showCreateRuleDialog = false },
      onConfirm = { wDev, wState, tDev, tAct, lbl ->
        showCreateRuleDialog = false
        onCreateRule(wDev, wState, tDev, tAct, lbl)
      },
    )
  }

  if (showCompoundDialog) {
    CreateOrEditCompoundRuleDialog(
      devices = devices,
      initialRule = editingCompound,
      accentCyan = accentCyan,
      accentRed = accentRed,
      cardBg = cardBg,
      cardBorder = cardBorder,
      textPrimary = textPrimary,
      textSecondary = textSecondary,
      onDismiss = { showCompoundDialog = false },
      onConfirm = { name, logic, conds, acts, elseActs, cooldown ->
        showCompoundDialog = false
        val target = editingCompound
        if (target == null) {
          onCreateCompoundRule(name, logic, conds, acts, elseActs, cooldown, name)
        } else {
          onUpdateCompoundRule(target.ruleId, name, logic, conds, acts, elseActs, cooldown, target.enabled, name)
        }
      },
    )
  }

  if (showSceneDialog) {
    CreateOrEditSceneDialog(
      devices = devices,
      initialScene = editingScene,
      accentCyan = accentCyan,
      accentRed = accentRed,
      cardBg = cardBg,
      cardBorder = cardBorder,
      textPrimary = textPrimary,
      textSecondary = textSecondary,
      onDismiss = { showSceneDialog = false },
      onConfirm = { phrase, stepsText, steps ->
        showSceneDialog = false
        val target = editingScene
        if (target == null) {
          onCreateScene(phrase, stepsText, steps)
        } else {
          onUpdateScene(target.commandId, phrase, stepsText, steps, target.enabled)
        }
      },
    )
  }

  if (showResetDialog) {
    ResetAutomationScopeDialog(
      accentCyan = accentCyan,
      accentRed = accentRed,
      cardBg = cardBg,
      textPrimary = textPrimary,
      textSecondary = textSecondary,
      onDismiss = { showResetDialog = false },
      onConfirmScope = { scopeKey ->
        showResetDialog = false
        onResetAutomation(scopeKey)
      },
    )
  }
}

private fun formatCompoundConditionShort(
  c: CompoundConditionItem,
  devices: List<HardwareDevice>,
): String {
  return when (c.source) {
    "temp_sensor" -> "Nhiệt độ ${c.operator} ${c.value}°C"
    "humidity_sensor" -> "Độ ẩm ${c.operator} ${c.value}%"
    "soil_sensor" -> "Độ ẩm đất ${c.operator} ${c.value}%"
    "sound_sensor" -> "Âm thanh = ${c.value}"
    "house_mode" -> "Chế độ = ${c.value}"
    "time_window" -> "${c.startHhmm}-${c.endHhmm}"
    else -> {
      val name = devices.firstOrNull { it.serverId == c.source }?.name ?: c.source
      "$name = ${c.value}"
    }
  }
}

@Composable
private fun CompactActionChip(
  label: String,
  textColor: Color,
  borderColor: Color,
  bgColor: Color,
  onClick: () -> Unit,
  modifier: Modifier = Modifier,
) {
  Box(
    modifier = modifier
      .heightIn(min = 44.dp)
      .clip(RoundedCornerShape(8.dp))
      .background(bgColor)
      .border(1.dp, borderColor, RoundedCornerShape(8.dp))
      .clickable { onClick() }
      .padding(horizontal = 10.dp, vertical = 6.dp),
    contentAlignment = Alignment.Center,
  ) {
    Text(
      text = label,
      color = textColor,
      fontSize = 12.sp,
      fontWeight = FontWeight.Medium,
      maxLines = 1,
      overflow = TextOverflow.Ellipsis,
    )
  }
}

@Composable
private fun DeviceSelectorRow(
  devices: List<HardwareDevice>,
  selectedDeviceId: String,
  onSelectDevice: (String) -> Unit,
  accentCyan: Color,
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
  }
}

@Composable
private fun CreateOrEditTimerDialog(
  devices: List<HardwareDevice>,
  initialTimer: CountdownTimerItem?,
  accentCyan: Color,
  cardBg: Color,
  cardBorder: Color,
  textPrimary: Color,
  textSecondary: Color,
  onDismiss: () -> Unit,
  onConfirm: (deviceId: String, action: String, seconds: Int, repeat: String) -> Unit,
) {
  val defaultDev = initialTimer?.deviceId ?: devices.firstOrNull()?.serverId ?: "living_room_light"
  var selectedDeviceId by remember { mutableStateOf(defaultDev) }
  var turnOn by remember {
    mutableStateOf(
      initialTimer?.let { it.action == "turn_on" || it.action == "open" || it.targetStateOn } ?: true
    )
  }
  var secondsInput by remember { mutableStateOf((initialTimer?.remainingSeconds ?: 10).coerceAtLeast(1).toString()) }
  var repeatType by remember { mutableStateOf(initialTimer?.repeat?.ifBlank { "once" } ?: "once") }

  AlertDialog(
    onDismissRequest = onDismiss,
    containerColor = cardBg,
    title = {
      Text(
        text = if (initialTimer == null) "Tạo hẹn giờ đếm ngược" else "Sửa hẹn giờ đếm ngược",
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
          listOf("10" to "10s", "30" to "30s", "60" to "1 phút", "300" to "5 phút").forEach { (sec, lbl) ->
            TierChip(lbl, secondsInput == sec, accentCyan, { secondsInput = sec })
          }
        }
        OutlinedTextField(
          value = secondsInput,
          onValueChange = { raw -> secondsInput = raw.filter { it.isDigit() }.take(5) },
          label = { Text("Số giây", fontSize = 12.sp) },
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
        modifier = Modifier.heightIn(min = 44.dp),
      ) {
        Text(if (initialTimer == null) "Tạo hẹn giờ" else "Lưu thay đổi", color = Color.White)
      }
    },
    dismissButton = {
      TextButton(onClick = onDismiss, modifier = Modifier.heightIn(min = 44.dp)) {
        Text("Hủy", color = textSecondary)
      }
    },
  )
}

@Composable
private fun CreateOrEditClockScheduleDialog(
  devices: List<HardwareDevice>,
  initialSchedule: ClockScheduleItem?,
  accentCyan: Color,
  accentRed: Color,
  cardBg: Color,
  cardBorder: Color,
  textPrimary: Color,
  textSecondary: Color,
  onDismiss: () -> Unit,
  onConfirm: (deviceId: String, action: String, timeHhmm: String, scheduleType: String, weekdays: List<Int>, label: String) -> Unit,
) {
  val defaultDev = initialSchedule?.deviceId ?: devices.firstOrNull()?.serverId ?: "living_room_light"
  var selectedDeviceId by remember { mutableStateOf(defaultDev) }
  var turnOn by remember {
    mutableStateOf(
      initialSchedule?.let { it.action == "turn_on" || it.action == "open" } ?: false
    )
  }
  var timeHhmm by remember { mutableStateOf(initialSchedule?.timeHhmm?.ifBlank { "22:00" } ?: "22:00") }
  var scheduleType by remember { mutableStateOf(initialSchedule?.scheduleType?.ifBlank { "daily" } ?: "daily") }
  val selectedWeekdays = remember {
    mutableStateListOf<Int>().apply {
      val initDays = initialSchedule?.weekdays.orEmpty()
      if (initDays.isNotEmpty()) addAll(initDays) else addAll(listOf(0, 1, 2, 3, 4))
    }
  }
  var labelInput by remember { mutableStateOf(initialSchedule?.label ?: "") }
  var validationError by remember { mutableStateOf("") }

  AlertDialog(
    onDismissRequest = onDismiss,
    containerColor = cardBg,
    title = {
      Text(
        text = if (initialSchedule == null) "Đặt lịch theo giờ (VN)" else "Sửa lịch theo giờ",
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
          listOf("06:30", "18:00", "22:00", "23:00").forEach { preset ->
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

        Text("Tần suất lặp", color = textSecondary, fontSize = 12.sp)
        Row(
          modifier = Modifier.fillMaxWidth(),
          horizontalArrangement = Arrangement.spacedBy(6.dp),
        ) {
          TierChip("Một lần", scheduleType == "once", accentCyan, { scheduleType = "once" }, Modifier.weight(1f))
          TierChip("Hằng ngày", scheduleType == "daily", accentCyan, { scheduleType = "daily" }, Modifier.weight(1f))
          TierChip("Hằng tuần", scheduleType == "weekly", accentCyan, { scheduleType = "weekly" }, Modifier.weight(1f))
        }

        if (scheduleType == "weekly") {
          Text("Chọn các thứ trong tuần:", color = textSecondary, fontSize = 12.sp)
          val days = listOf(0 to "T2", 1 to "T3", 2 to "T4", 3 to "T5", 4 to "T6", 5 to "T7", 6 to "CN")
          days.chunked(4).forEach { rowDays ->
            Row(
              modifier = Modifier.fillMaxWidth(),
              horizontalArrangement = Arrangement.spacedBy(6.dp),
            ) {
              rowDays.forEach { (idx, lbl) ->
                val isSel = idx in selectedWeekdays
                TierChip(
                  label = lbl,
                  selected = isSel,
                  activeColor = accentCyan,
                  onClick = {
                    if (isSel) selectedWeekdays.remove(idx) else selectedWeekdays.add(idx)
                    validationError = ""
                  },
                  modifier = Modifier.weight(1f),
                )
              }
              if (rowDays.size < 4) {
                Spacer(modifier = Modifier.weight((4 - rowDays.size).toFloat()))
              }
            }
          }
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
          val hhmmRegex = Regex("^([01]?\\d|2[0-3]):([0-5]\\d)$")
          val m = hhmmRegex.matchEntire(normalized)
          if (m == null) {
            validationError = "Vui lòng nhập giờ hợp lệ dạng HH:mm (ví dụ 22:00)."
          } else if (scheduleType == "weekly" && selectedWeekdays.isEmpty()) {
            validationError = "Vui lòng chọn ít nhất một thứ trong tuần."
          } else {
            val formatted = "${m.groupValues[1].padStart(2, '0')}:${m.groupValues[2]}"
            val daysOut = if (scheduleType == "weekly") selectedWeekdays.distinct().sorted() else emptyList()
            onConfirm(
              selectedDeviceId,
              canonicalDeviceAction(selectedDeviceId, turnOn),
              formatted,
              scheduleType,
              daysOut,
              labelInput.trim(),
            )
          }
        },
        colors = ButtonDefaults.buttonColors(containerColor = accentCyan),
        modifier = Modifier.heightIn(min = 44.dp),
      ) {
        Text("Lưu lịch", color = Color.White)
      }
    },
    dismissButton = {
      TextButton(onClick = onDismiss, modifier = Modifier.heightIn(min = 44.dp)) {
        Text("Hủy", color = textSecondary)
      }
    },
  )
}

@Composable
private fun CreateAutomationRuleDialog(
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
          val onTxt = if (whenDeviceId == "main_door") "Mở (OPEN)" else "Bật (ON)"
          val offTxt = if (whenDeviceId == "main_door") "Khóa (CLOSED)" else "Tắt (OFF)"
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
        modifier = Modifier.heightIn(min = 44.dp),
      ) {
        Text("Tạo luật", color = Color.White)
      }
    },
    dismissButton = {
      TextButton(onClick = onDismiss, modifier = Modifier.heightIn(min = 44.dp)) {
        Text("Hủy", color = textSecondary)
      }
    },
  )
}

@Composable
private fun CreateOrEditCompoundRuleDialog(
  devices: List<HardwareDevice>,
  initialRule: CompoundRuleItem?,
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
    conditions: List<CompoundConditionItem>,
    actions: List<CompoundActionItem>,
    elseActions: List<CompoundActionItem>,
    cooldownSeconds: Double,
  ) -> Unit,
) {
  var nameInput by remember { mutableStateOf(initialRule?.name?.ifBlank { initialRule.label } ?: "") }
  var logic by remember { mutableStateOf(initialRule?.logic?.ifBlank { "AND" } ?: "AND") }
  var cooldownInput by remember { mutableStateOf((initialRule?.cooldownSeconds ?: 10.0).toInt().toString()) }

  val conditions = remember {
    mutableStateListOf<CompoundConditionItem>().apply {
      if (initialRule != null && initialRule.conditions.isNotEmpty()) {
        addAll(initialRule.conditions)
      } else {
        add(CompoundConditionItem(source = "temp_sensor", operator = ">=", value = "32"))
      }
    }
  }
  val actions = remember {
    mutableStateListOf<CompoundActionItem>().apply {
      if (initialRule != null && initialRule.actions.isNotEmpty()) {
        addAll(initialRule.actions)
      } else {
        val d = devices.firstOrNull()?.serverId ?: "living_room_light"
        add(CompoundActionItem(deviceId = d, action = canonicalDeviceAction(d, true)))
      }
    }
  }
  val elseActions = remember {
    mutableStateListOf<CompoundActionItem>().apply {
      if (initialRule != null) addAll(initialRule.elseActions)
    }
  }

  // Condition builder state
  var condSource by remember { mutableStateOf("temp_sensor") }
  var condOp by remember { mutableStateOf(">=") }
  var condValue by remember { mutableStateOf("32") }
  var condStart by remember { mutableStateOf("18:00") }
  var condEnd by remember { mutableStateOf("22:00") }

  // Action builder state
  var actDeviceId by remember { mutableStateOf(devices.firstOrNull()?.serverId ?: "living_room_light") }
  var actTurnOn by remember { mutableStateOf(true) }
  var validationError by remember { mutableStateOf("") }

  val sources = listOf(
    "temp_sensor" to "Nhiệt độ",
    "humidity_sensor" to "Độ ẩm",
    "soil_sensor" to "Độ ẩm đất",
    "sound_sensor" to "Âm thanh",
    "house_mode" to "Chế độ nhà",
    "time_window" to "Khung giờ",
  ) + devices.map { it.serverId to it.name }

  AlertDialog(
    onDismissRequest = onDismiss,
    containerColor = cardBg,
    title = {
      Text(
        text = if (initialRule == null) "Tạo lệnh liên kết phức hợp" else "Sửa lệnh liên kết phức hợp",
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
          label = { Text("Tên lệnh liên kết", fontSize = 12.sp) },
          placeholder = { Text("VD: Nóng quá tự bật đèn", fontSize = 12.sp) },
          singleLine = true,
          modifier = Modifier.fillMaxWidth(),
        )

        Text("Logic kết hợp điều kiện", color = textSecondary, fontSize = 12.sp)
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
          TierChip("AND (Tất cả)", logic == "AND", accentCyan, { logic = "AND" }, Modifier.weight(1f))
          TierChip("OR (Bất kỳ)", logic == "OR", accentCyan, { logic = "OR" }, Modifier.weight(1f))
        }

        Text("Thêm điều kiện:", color = textSecondary, fontSize = 12.sp)
        Row(
          modifier = Modifier.fillMaxWidth().horizontalScroll(rememberScrollState()),
          horizontalArrangement = Arrangement.spacedBy(6.dp),
        ) {
          sources.forEach { (srcKey, srcLabel) ->
            TierChip(
              label = srcLabel,
              selected = condSource == srcKey,
              activeColor = accentCyan,
              onClick = {
                condSource = srcKey
                condValue = when (srcKey) {
                  "temp_sensor" -> "32"
                  "humidity_sensor" -> "80"
                  "soil_sensor" -> "30"
                  "sound_sensor" -> "DETECTED"
                  "house_mode" -> "AWAY"
                  "main_door" -> "OPEN"
                  else -> "ON"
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
              listOf(">", ">=", "<", "<=", "==").forEach { op ->
                TierChip(op, condOp == op, accentCyan, { condOp = op })
              }
            }
            OutlinedTextField(
              value = condValue,
              onValueChange = { condValue = it },
              label = { Text("Ngưỡng giá trị", fontSize = 12.sp) },
              singleLine = true,
              keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Number),
              modifier = Modifier.fillMaxWidth(),
            )
          }
          "time_window" -> {
            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
              OutlinedTextField(
                value = condStart,
                onValueChange = { condStart = it.take(5) },
                label = { Text("Từ (HH:mm)", fontSize = 11.sp) },
                singleLine = true,
                modifier = Modifier.weight(1f),
              )
              OutlinedTextField(
                value = condEnd,
                onValueChange = { condEnd = it.take(5) },
                label = { Text("Đến (HH:mm)", fontSize = 11.sp) },
                singleLine = true,
                modifier = Modifier.weight(1f),
              )
            }
          }
          "house_mode" -> {
            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
              TierChip("HOME", condValue == "HOME", accentCyan, { condValue = "HOME" }, Modifier.weight(1f))
              TierChip("AWAY", condValue == "AWAY", accentCyan, { condValue = "AWAY" }, Modifier.weight(1f))
            }
          }
          "sound_sensor" -> {
            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
              TierChip("Có tiếng động", condValue == "DETECTED", accentCyan, { condValue = "DETECTED" }, Modifier.weight(1f))
              TierChip("Yên tĩnh", condValue == "QUIET", accentCyan, { condValue = "QUIET" }, Modifier.weight(1f))
            }
          }
          else -> {
            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
              val onLbl = if (condSource == "main_door") "OPEN" else "ON"
              val offLbl = if (condSource == "main_door") "CLOSED" else "OFF"
              TierChip(onLbl, condValue == onLbl, accentCyan, { condValue = onLbl }, Modifier.weight(1f))
              TierChip(offLbl, condValue == offLbl, accentCyan, { condValue = offLbl }, Modifier.weight(1f))
            }
          }
        }

        CompactActionChip(
          label = "+ Thêm điều kiện",
          textColor = accentCyan,
          borderColor = accentCyan,
          bgColor = Color(0xFFE6F3F2),
          modifier = Modifier.fillMaxWidth(),
          onClick = {
            val item = if (condSource == "time_window") {
              CompoundConditionItem(source = "time_window", operator = "between", value = "", startHhmm = condStart.trim(), endHhmm = condEnd.trim())
            } else {
              val op = if (condSource in listOf("temp_sensor", "humidity_sensor", "soil_sensor")) condOp else "=="
              CompoundConditionItem(source = condSource, operator = op, value = condValue.trim())
            }
            conditions.add(item)
            validationError = ""
          },
        )

        if (conditions.isNotEmpty()) {
          Text("Danh sách điều kiện (${conditions.size}):", color = textSecondary, fontSize = 11.sp)
          conditions.forEachIndexed { idx, c ->
            CompactActionChip(
              label = "${formatCompoundConditionShort(c, devices)} (Xóa)",
              textColor = textPrimary,
              borderColor = cardBorder,
              bgColor = Color(0xFFF5F7F7),
              modifier = Modifier.fillMaxWidth(),
              onClick = { conditions.removeAt(idx) },
            )
          }
        }

        Text("Thêm hành động thực thi:", color = textSecondary, fontSize = 12.sp)
        DeviceSelectorRow(devices, actDeviceId, { actDeviceId = it }, accentCyan)
        Row(
          modifier = Modifier.fillMaxWidth(),
          horizontalArrangement = Arrangement.spacedBy(6.dp),
          verticalAlignment = Alignment.CenterVertically,
        ) {
          val onTxt = if (actDeviceId == "main_door") "Mở" else "Bật"
          val offTxt = if (actDeviceId == "main_door") "Khóa" else "Tắt"
          TierChip(onTxt, actTurnOn, accentCyan, { actTurnOn = true })
          TierChip(offTxt, !actTurnOn, accentCyan, { actTurnOn = false })
          CompactActionChip(
            label = "+ Hành động",
            textColor = accentCyan,
            borderColor = accentCyan,
            bgColor = Color(0xFFE6F3F2),
            modifier = Modifier.weight(1f),
            onClick = {
              actions.add(CompoundActionItem(actDeviceId, canonicalDeviceAction(actDeviceId, actTurnOn)))
              validationError = ""
            },
          )
        }

        if (actions.isNotEmpty()) {
          actions.forEachIndexed { idx, act ->
            val dName = devices.firstOrNull { it.serverId == act.deviceId }?.name ?: act.deviceId
            CompactActionChip(
              label = "${formatDeviceActionLabel(act.deviceId, dName, act.action)} (Xóa)",
              textColor = textPrimary,
              borderColor = cardBorder,
              bgColor = Color(0xFFF5F7F7),
              modifier = Modifier.fillMaxWidth(),
              onClick = { actions.removeAt(idx) },
            )
          }
        }

        OutlinedTextField(
          value = cooldownInput,
          onValueChange = { raw -> cooldownInput = raw.filter { it.isDigit() }.take(4) },
          label = { Text("Thời gian nghỉ (cooldown giây)", fontSize = 12.sp) },
          singleLine = true,
          keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Number),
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
          if (conditions.isEmpty()) {
            validationError = "Vui lòng giữ ít nhất 1 điều kiện."
          } else if (actions.isEmpty()) {
            validationError = "Vui lòng giữ ít nhất 1 hành động."
          } else {
            val cd = cooldownInput.toDoubleOrNull()?.coerceAtLeast(0.0) ?: 10.0
            onConfirm(
              nameInput.trim(),
              logic,
              conditions.toList(),
              actions.toList(),
              elseActions.toList(),
              cd,
            )
          }
        },
        colors = ButtonDefaults.buttonColors(containerColor = accentCyan),
        modifier = Modifier.heightIn(min = 44.dp),
      ) {
        Text(if (initialRule == null) "Tạo lệnh" else "Lưu thay đổi", color = Color.White)
      }
    },
    dismissButton = {
      TextButton(onClick = onDismiss, modifier = Modifier.heightIn(min = 44.dp)) {
        Text("Hủy", color = textSecondary)
      }
    },
  )
}

@Composable
private fun CreateOrEditSceneDialog(
  devices: List<HardwareDevice>,
  initialScene: CustomSceneItem?,
  accentCyan: Color,
  accentRed: Color,
  cardBg: Color,
  cardBorder: Color,
  textPrimary: Color,
  textSecondary: Color,
  onDismiss: () -> Unit,
  onConfirm: (phrase: String, stepsText: String, steps: List<CustomSceneStep>) -> Unit,
) {
  var phraseInput by remember { mutableStateOf(initialScene?.phrase ?: "") }
  var stepsTextInput by remember { mutableStateOf(initialScene?.stepsSummary ?: "") }
  var pickerDeviceId by remember { mutableStateOf(devices.firstOrNull()?.serverId ?: "living_room_light") }
  var pickerTurnOn by remember { mutableStateOf(false) }
  val selectedSteps = remember {
    mutableStateListOf<CustomSceneStep>().apply {
      if (initialScene != null) addAll(initialScene.steps)
    }
  }
  var validationError by remember { mutableStateOf("") }

  AlertDialog(
    onDismissRequest = onDismiss,
    containerColor = cardBg,
    title = {
      Text(
        text = if (initialScene == null) "Tạo ngữ cảnh nhiều bước" else "Sửa ngữ cảnh nhiều bước",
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

        Text("Thêm bước nhanh", color = textSecondary, fontSize = 12.sp)
        DeviceSelectorRow(devices, pickerDeviceId, { pickerDeviceId = it }, accentCyan)
        Row(
          modifier = Modifier.fillMaxWidth(),
          horizontalArrangement = Arrangement.spacedBy(6.dp),
          verticalAlignment = Alignment.CenterVertically,
        ) {
          val onTxt = if (pickerDeviceId == "main_door") "Mở" else "Bật"
          val offTxt = if (pickerDeviceId == "main_door") "Khóa" else "Tắt"
          TierChip(onTxt, pickerTurnOn, accentCyan, { pickerTurnOn = true })
          TierChip(offTxt, !pickerTurnOn, accentCyan, { pickerTurnOn = false })
          CompactActionChip(
            label = "+ Thêm",
            textColor = accentCyan,
            borderColor = accentCyan,
            bgColor = Color(0xFFE6F3F2),
            modifier = Modifier.weight(1f),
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
          if (phrase.isBlank()) {
            validationError = "Vui lòng nhập tên ngữ cảnh."
          } else if (selectedSteps.isEmpty() && text.isBlank()) {
            validationError = "Hãy thêm ít nhất 1 bước thiết bị hoặc nhập chuỗi hành động."
          } else {
            onConfirm(phrase, text, selectedSteps.toList())
          }
        },
        colors = ButtonDefaults.buttonColors(containerColor = accentCyan),
        modifier = Modifier.heightIn(min = 44.dp),
      ) {
        Text("Lưu ngữ cảnh", color = Color.White)
      }
    },
    dismissButton = {
      TextButton(onClick = onDismiss, modifier = Modifier.heightIn(min = 44.dp)) {
        Text("Hủy", color = textSecondary)
      }
    },
  )
}

@Composable
private fun ResetAutomationScopeDialog(
  accentCyan: Color,
  accentRed: Color,
  cardBg: Color,
  textPrimary: Color,
  textSecondary: Color,
  onDismiss: () -> Unit,
  onConfirmScope: (String) -> Unit,
) {
  var selectedScope by remember { mutableStateOf("timers") }
  val scopes = listOf(
    "timers" to "Hẹn giờ đếm ngược",
    "schedules" to "Lịch theo giờ",
    "rules" to "Luật liên kết & phức hợp",
    "custom_commands" to "Ngữ cảnh nhiều bước",
    "devices" to "Tắt/Khóa toàn bộ thiết bị",
    "all" to "Tất cả tự động hóa",
  )

  AlertDialog(
    onDismissRequest = onDismiss,
    containerColor = cardBg,
    title = {
      Text("Chọn phạm vi Reset", color = textPrimary, fontSize = 16.sp, fontWeight = FontWeight.SemiBold)
    },
    text = {
      Column(verticalArrangement = Arrangement.spacedBy(6.dp)) {
        Text(
          text = "Chọn mục bạn muốn đặt lại về trạng thái mặc định:",
          color = textSecondary,
          fontSize = 12.sp,
        )
        scopes.forEach { (key, label) ->
          TierChip(
            label = label,
            selected = selectedScope == key,
            activeColor = if (key == "all" || key == "devices") accentRed else accentCyan,
            onClick = { selectedScope = key },
            modifier = Modifier.fillMaxWidth(),
          )
        }
      }
    },
    confirmButton = {
      Button(
        onClick = { onConfirmScope(selectedScope) },
        colors = ButtonDefaults.buttonColors(containerColor = accentRed),
        modifier = Modifier.heightIn(min = 44.dp),
      ) {
        Text("Thực hiện Reset", color = Color.White)
      }
    },
    dismissButton = {
      TextButton(onClick = onDismiss, modifier = Modifier.heightIn(min = 44.dp)) {
        Text("Hủy", color = textSecondary)
      }
    },
  )
}
