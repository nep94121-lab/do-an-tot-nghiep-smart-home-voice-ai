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
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import vn.edu.hust.seee.smarthome.theme.V1Amber
import vn.edu.hust.seee.smarthome.theme.V1AmberSoft
import vn.edu.hust.seee.smarthome.ui.main.LocalSmartHomeViewModel
import vn.edu.hust.seee.smarthome.ui.main.components.CompactActionChip
import vn.edu.hust.seee.smarthome.ui.main.components.CompoundRuleComposerDialog
import vn.edu.hust.seee.smarthome.ui.main.components.DeviceRowCard
import vn.edu.hust.seee.smarthome.ui.main.components.ResetAutomationDialog
import vn.edu.hust.seee.smarthome.ui.main.components.ScheduleEditorDialog
import vn.edu.hust.seee.smarthome.ui.main.components.SceneEditorDialog
import vn.edu.hust.seee.smarthome.ui.main.components.SimpleRuleEditorDialog
import vn.edu.hust.seee.smarthome.ui.main.components.StatusPillBadge
import vn.edu.hust.seee.smarthome.ui.main.components.TierChip
import vn.edu.hust.seee.smarthome.ui.main.components.TimerEditorDialog
import vn.edu.hust.seee.smarthome.ui.main.components.formatCompoundActionVi
import vn.edu.hust.seee.smarthome.ui.main.components.formatConditionSummaryVi
import vn.edu.hust.seee.smarthome.ui.main.components.formatWeekdaysShort
import vn.edu.hust.seee.smarthome.ui.main.models.AutomationRuleItem
import vn.edu.hust.seee.smarthome.ui.main.models.ClockScheduleItem
import vn.edu.hust.seee.smarthome.ui.main.models.CompoundRuleItem
import vn.edu.hust.seee.smarthome.ui.main.models.CountdownTimerItem
import vn.edu.hust.seee.smarthome.ui.main.models.CustomSceneItem
import vn.edu.hust.seee.smarthome.ui.main.models.CustomSceneStep
import vn.edu.hust.seee.smarthome.ui.main.models.DEFAULT_DEVICE_CATALOG
import vn.edu.hust.seee.smarthome.ui.main.models.HardwareDevice
import vn.edu.hust.seee.smarthome.ui.main.models.HouseMode
import vn.edu.hust.seee.smarthome.ui.main.models.formatCountdownSeconds
import vn.edu.hust.seee.smarthome.ui.main.models.formatDeviceActionLabel
import vn.edu.hust.seee.smarthome.ui.main.models.serializeCompoundAction
import vn.edu.hust.seee.smarthome.ui.main.models.serializeCompoundCondition

private val CANONICAL_ROOM_FILTERS = listOf(
  "Tất cả",
  "Toàn nhà",
  "Phòng khách",
  "Phòng ngủ",
  "Lối vào",
  "Sân vườn",
)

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
  onCreateSchedule: (deviceId: String, action: String, timeHhmm: String, scheduleType: String, label: String) -> Unit = { _, _, _, _, _ -> },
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
) {
  val vm = LocalSmartHomeViewModel.current
  val vmState = if (vm != null) vm.appState.collectAsState().value else null

  val effAuth = vmState?.isAuthenticated ?: isAuthenticated
  val effTier = vmState?.selectedTier?.takeIf { it > 0 } ?: selectedTier
  val canAccessAutomation = vmState?.canAccessAutomation ?: (effAuth && effTier in 1..2)
  val canManageItem: (String) -> Boolean = { ownerUserId ->
    vmState?.canManageAutomationItem(ownerUserId) ?: (effTier == 1)
  }

  val houseMode = vmState?.houseMode ?: HouseMode.HOME
  val effDeviceStates = vmState?.deviceStates ?: deviceStates
  val effTimers = vmState?.activeTimers ?: activeTimers
  val effSchedules = vmState?.clockSchedules ?: clockSchedules
  val effSimpleRules = vmState?.automationRules ?: automationRules
  val effCompoundRules = vmState?.compoundRules ?: emptyList()
  val effScenes = vmState?.customScenes ?: customScenes
  val effAutoMsg = vmState?.automationStatusMessage?.takeIf { it.isNotBlank() } ?: automationStatusMessage
  val effAutoErr = if (vmState?.automationStatusMessage?.isNotBlank() == true) {
    vmState.automationStatusIsError
  } else {
    automationStatusIsError
  }
  val effBoardOnline = if (vmState != null) {
    vmState.boardOnline && vmState.serverSynced && vmState.isOnlineMode
  } else {
    boardOnline
  }
  val effBoardLastSeen = vmState?.boardLastSeenVi?.ifBlank { boardLastSeenVi } ?: boardLastSeenVi
  val effDevBoardOnline = vmState?.deviceBoardOnline ?: deviceBoardOnline
  val effDevLastSeen = vmState?.deviceLastSeenVi ?: deviceLastSeenVi

  val normalizedDevices = remember(devices) {
    devices.map { dev ->
      val meta = DEFAULT_DEVICE_CATALOG.firstOrNull { it.id == dev.serverId }
      dev.copy(
        pinInfo = if (dev.serverId == "alarm_siren") "Toàn nhà" else (meta?.room ?: dev.pinInfo),
        gpio = dev.gpio.ifBlank { meta?.gpio.orEmpty() },
        hint = dev.hint.ifBlank { meta?.hint.orEmpty() },
      )
    }
  }

  var showCreateTimerDialog by remember { mutableStateOf(false) }
  var editingTimer by remember { mutableStateOf<CountdownTimerItem?>(null) }

  var showCreateScheduleDialog by remember { mutableStateOf(false) }
  var editingSchedule by remember { mutableStateOf<ClockScheduleItem?>(null) }

  var showCreateSimpleRuleDialog by remember { mutableStateOf(false) }
  var showCreateCompoundRuleDialog by remember { mutableStateOf(false) }
  var editingCompoundRule by remember { mutableStateOf<CompoundRuleItem?>(null) }

  var showCreateSceneDialog by remember { mutableStateOf(false) }
  var editingScene by remember { mutableStateOf<CustomSceneItem?>(null) }

  var showResetDialog by remember { mutableStateOf(false) }

  Column(
    modifier = modifier.fillMaxWidth(),
    verticalArrangement = Arrangement.spacedBy(10.dp),
  ) {
    if (!effAuth) {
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
            modifier = Modifier.weight(1f).height(44.dp),
          ) {
            Text("Đăng nhập", color = Color.White, fontSize = 13.sp, fontWeight = FontWeight.Medium)
          }
          Button(
            onClick = onNavigateToQr,
            colors = ButtonDefaults.buttonColors(containerColor = cardBg, contentColor = textPrimary),
            shape = RoundedCornerShape(10.dp),
            modifier = Modifier
              .weight(1f)
              .height(44.dp)
              .border(1.dp, cardBorder, RoundedCornerShape(10.dp)),
          ) {
            Text("Quét mã QR", fontSize = 13.sp, fontWeight = FontWeight.Medium)
          }
        }
      }
      return@Column
    }

    // 1. Danh sách thiết bị theo bộ lọc phòng chuẩn 6 phòng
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
        horizontalArrangement = Arrangement.spacedBy(6.dp),
      ) {
        CANONICAL_ROOM_FILTERS.forEach { room ->
          TierChip(
            label = room,
            selected = selectedRoomFilter == room,
            activeColor = accentCyan,
            onClick = { onSelectRoomFilter(room) },
          )
        }
      }

      if (!effBoardOnline) {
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
              if (effBoardLastSeen.isNotBlank()) append(" · Lần cuối: $effBoardLastSeen")
              append(". Chuyển sang tab Giọng nói để điều khiển cơ bản ngoại tuyến qua mạng LAN.")
            },
            color = accentRed,
            fontSize = 11.sp,
            fontWeight = FontWeight.Medium,
          )
        }
      }

      val filteredDevices = if (selectedRoomFilter == "Tất cả") {
        normalizedDevices
      } else {
        normalizedDevices.filter { it.pinInfo == selectedRoomFilter }
      }

      if (filteredDevices.isEmpty()) {
        Text(
          text = "Không có thiết bị khả dụng trong khu vực \"$selectedRoomFilter\" (hoặc ngoài quyền Cấp $effTier).",
          color = textSecondary,
          fontSize = 12.sp,
          modifier = Modifier.padding(vertical = 8.dp, horizontal = 4.dp),
        )
      } else {
        filteredDevices.forEach { dev ->
          val isOn = effDeviceStates[dev.serverId] == true
          val devOnline = effBoardOnline && (effDevBoardOnline[dev.serverId] != false)
          val devLastSeen = effDevLastSeen[dev.serverId].orEmpty().ifBlank { effBoardLastSeen }
          DeviceRowCard(
            dev = dev,
            isOn = isOn,
            accentCyan = accentCyan,
            cardBorder = cardBorder,
            textPrimary = textPrimary,
            textSecondary = textSecondary,
            onToggle = { newValue ->
              if (vm != null) vm.toggleDevice(dev.serverId, newValue) else onToggleDevice(dev, newValue)
            },
            boardOnline = devOnline,
            lastSeenVi = devLastSeen,
            onOfflineTap = { onDeviceOfflineTap(dev) },
          )
        }
      }
    }

    // Inline feedback banner for automation & RBAC errors
    if (effAutoMsg.isNotBlank()) {
      Row(
        modifier = Modifier
          .fillMaxWidth()
          .clip(RoundedCornerShape(12.dp))
          .background(if (effAutoErr) Color(0xFFFDF2F2) else Color(0xFFE6F3F2))
          .border(
            1.dp,
            if (effAutoErr) accentRed else accentCyan,
            RoundedCornerShape(12.dp),
          )
          .padding(horizontal = 12.dp, vertical = 10.dp),
        horizontalArrangement = Arrangement.SpaceBetween,
        verticalAlignment = Alignment.CenterVertically,
      ) {
        Text(
          text = effAutoMsg,
          color = if (effAutoErr) accentRed else textPrimary,
          fontSize = 12.sp,
          fontWeight = FontWeight.Medium,
          modifier = Modifier.weight(1f).padding(end = 8.dp),
        )
        Text(
          text = "Đóng",
          color = if (effAutoErr) accentRed else accentCyan,
          fontSize = 12.sp,
          fontWeight = FontWeight.SemiBold,
          modifier = Modifier
            .clip(RoundedCornerShape(6.dp))
            .clickable {
              if (vm != null) vm.clearAutomationStatus() else onClearAutomationStatus()
            }
            .padding(horizontal = 6.dp, vertical = 2.dp),
        )
      }
    }

    // =========================================================================
    // KHU VỰC TỰ ĐỘNG HÓA — CHỈ HIỂN THỊ CHO CẤP 1 & CẤP 2 (Ẩn hoàn toàn với Cấp 3)
    // =========================================================================
    if (canAccessAutomation) {
      // 1b. Chế độ nhà (HOME / AWAY) & Đặt lại Tự động hóa
      Column(
        modifier = Modifier
          .fillMaxWidth()
          .clip(RoundedCornerShape(16.dp))
          .background(cardBg)
          .border(1.dp, cardBorder, RoundedCornerShape(16.dp))
          .padding(horizontal = 12.dp, vertical = 10.dp),
        verticalArrangement = Arrangement.spacedBy(8.dp),
      ) {
        Row(
          modifier = Modifier.fillMaxWidth(),
          horizontalArrangement = Arrangement.SpaceBetween,
          verticalAlignment = Alignment.CenterVertically,
        ) {
          Column(verticalArrangement = Arrangement.spacedBy(2.dp)) {
            Text(
              text = "Chế độ nhà & Tự động hóa",
              color = textPrimary,
              fontSize = 15.sp,
              fontWeight = FontWeight.SemiBold,
            )
            Text(
              text = "Hiện tại: ${houseMode.labelVi} (${houseMode.apiValue})",
              color = if (houseMode == HouseMode.AWAY) V1Amber else accentCyan,
              fontSize = 11.sp,
              fontWeight = FontWeight.Medium,
            )
          }
          CompactActionChip(
            label = "Đặt lại",
            textColor = accentRed,
            borderColor = Color(0xFFF1C6C5),
            bgColor = Color(0xFFFDF2F2),
            onClick = { showResetDialog = true },
          )
        }

        Row(
          modifier = Modifier.fillMaxWidth(),
          horizontalArrangement = Arrangement.spacedBy(8.dp),
        ) {
          TierChip(
            label = "Ở nhà (HOME)",
            selected = houseMode == HouseMode.HOME,
            activeColor = accentCyan,
            onClick = { vm?.setHouseMode(HouseMode.HOME) },
            modifier = Modifier.weight(1f),
          )
          TierChip(
            label = "Vắng nhà (AWAY)",
            selected = houseMode == HouseMode.AWAY,
            activeColor = V1Amber,
            onClick = { vm?.setHouseMode(HouseMode.AWAY) },
            modifier = Modifier.weight(1f),
          )
        }
      }

      // 2. Nhóm Hẹn giờ đếm ngược (Timers)
      Column(
        modifier = Modifier
          .fillMaxWidth()
          .clip(RoundedCornerShape(16.dp))
          .background(cardBg)
          .border(1.dp, cardBorder, RoundedCornerShape(16.dp))
          .padding(horizontal = 12.dp, vertical = 10.dp),
        verticalArrangement = Arrangement.spacedBy(8.dp),
      ) {
        Row(
          modifier = Modifier.fillMaxWidth(),
          horizontalArrangement = Arrangement.SpaceBetween,
          verticalAlignment = Alignment.CenterVertically,
        ) {
          Text(
            text = "Hẹn giờ đếm ngược",
            color = textPrimary,
            fontSize = 15.sp,
            fontWeight = FontWeight.SemiBold,
          )
          CompactActionChip(
            label = "+ Đếm ngược",
            textColor = accentCyan,
            borderColor = accentCyan,
            bgColor = Color(0xFFE6F3F2),
            onClick = { showCreateTimerDialog = true },
          )
        }

        if (effTimers.isEmpty()) {
          Text(
            text = "Chưa có hẹn giờ đếm ngược.",
            color = textSecondary,
            fontSize = 12.sp,
          )
        } else {
          effTimers.forEach { t ->
            val canManage = canManageItem(t.ownerId)
            Row(
              modifier = Modifier
                .fillMaxWidth()
                .clip(RoundedCornerShape(12.dp))
                .background(bgDark)
                .border(1.dp, cardBorder, RoundedCornerShape(12.dp))
                .padding(horizontal = 12.dp, vertical = 8.dp),
              horizontalArrangement = Arrangement.SpaceBetween,
              verticalAlignment = Alignment.CenterVertically,
            ) {
              Column(
                modifier = Modifier.weight(1f).padding(end = 8.dp),
                verticalArrangement = Arrangement.spacedBy(2.dp),
              ) {
                Text(
                  text = formatDeviceActionLabel(t.deviceId, t.deviceName, t.action),
                  color = textPrimary,
                  fontSize = 13.sp,
                  fontWeight = FontWeight.Medium,
                  maxLines = 1,
                  overflow = TextOverflow.Ellipsis,
                )
                val sub = buildString {
                  if (t.remainingSeconds > 0) {
                    append("Còn ")
                    append(formatCountdownSeconds(t.remainingSeconds))
                  } else {
                    append("Sắp thực thi")
                  }
                  if (t.targetVnTime.isNotBlank()) {
                    append(" · Lúc ")
                    append(t.targetVnTime)
                  }
                  if (t.repeat == "daily") {
                    append(" · Hằng ngày")
                  }
                  if (t.ownerName.isNotBlank()) {
                    append(" · ")
                    append(t.ownerName)
                  }
                }
                Text(
                  text = sub,
                  color = textSecondary,
                  fontSize = 11.sp,
                  maxLines = 2,
                  overflow = TextOverflow.Ellipsis,
                )
              }
              if (canManage) {
                Row(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                  CompactActionChip(
                    label = "Sửa",
                    textColor = accentCyan,
                    borderColor = accentCyan,
                    bgColor = Color(0xFFE6F3F2),
                    onClick = { editingTimer = t },
                  )
                  CompactActionChip(
                    label = "Xóa",
                    textColor = accentRed,
                    borderColor = Color(0xFFF1C6C5),
                    bgColor = Color(0xFFFDF2F2),
                    onClick = { if (vm != null) vm.deleteTimer(t.id) else onDeleteTimer(t.id) },
                  )
                }
              }
            }
          }
        }
      }

      // 3. Nhóm Lịch trình (Schedules: once / daily / weekly + weekdays)
      Column(
        modifier = Modifier
          .fillMaxWidth()
          .clip(RoundedCornerShape(16.dp))
          .background(cardBg)
          .border(1.dp, cardBorder, RoundedCornerShape(16.dp))
          .padding(horizontal = 12.dp, vertical = 10.dp),
        verticalArrangement = Arrangement.spacedBy(8.dp),
      ) {
        Row(
          modifier = Modifier.fillMaxWidth(),
          horizontalArrangement = Arrangement.SpaceBetween,
          verticalAlignment = Alignment.CenterVertically,
        ) {
          Text(
            text = "Lịch trình (Asia/Saigon)",
            color = textPrimary,
            fontSize = 15.sp,
            fontWeight = FontWeight.SemiBold,
          )
          CompactActionChip(
            label = "+ Đặt lịch",
            textColor = accentCyan,
            borderColor = accentCyan,
            bgColor = Color(0xFFE6F3F2),
            onClick = { showCreateScheduleDialog = true },
          )
        }

        if (effSchedules.isEmpty()) {
          Text(
            text = "Chưa có lịch trình theo giờ.",
            color = textSecondary,
            fontSize = 12.sp,
          )
        } else {
          effSchedules.forEach { sc ->
            val canManage = canManageItem(sc.ownerUserId)
            Column(
              modifier = Modifier
                .fillMaxWidth()
                .clip(RoundedCornerShape(12.dp))
                .background(bgDark)
                .border(1.dp, cardBorder, RoundedCornerShape(12.dp))
                .padding(horizontal = 12.dp, vertical = 8.dp),
              verticalArrangement = Arrangement.spacedBy(6.dp),
            ) {
              Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically,
              ) {
                Column(
                  modifier = Modifier.weight(1f).padding(end = 8.dp),
                  verticalArrangement = Arrangement.spacedBy(2.dp),
                ) {
                  Text(
                    text = "${sc.timeHhmm} · ${sc.label.ifBlank { formatDeviceActionLabel(sc.deviceId, sc.deviceName, sc.action) }}",
                    color = if (sc.enabled) textPrimary else textSecondary,
                    fontSize = 13.sp,
                    fontWeight = FontWeight.Medium,
                    maxLines = 2,
                    overflow = TextOverflow.Ellipsis,
                  )
                  val modeText = when {
                    sc.weekdays.isNotEmpty() -> formatWeekdaysShort(sc.weekdays)
                    sc.scheduleType == "daily" || sc.repeat == "daily" -> "Hằng ngày"
                    else -> "Một lần"
                  }
                  val ownerSuffix = if (sc.ownerName.isNotBlank()) " · ${sc.ownerName}" else ""
                  Text(
                    text = "$modeText (${sc.timezone})$ownerSuffix",
                    color = textSecondary,
                    fontSize = 11.sp,
                    maxLines = 2,
                    overflow = TextOverflow.Ellipsis,
                  )
                }
                StatusPillBadge(
                  label = if (sc.enabled) "Đang bật" else "Đang tắt",
                  textColor = if (sc.enabled) accentCyan else textSecondary,
                  bgColor = if (sc.enabled) Color(0xFFE6F3F2) else Color(0xFFECEFEF),
                )
              }

              if (canManage) {
                Row(
                  modifier = Modifier.fillMaxWidth(),
                  horizontalArrangement = Arrangement.End,
                  verticalAlignment = Alignment.CenterVertically,
                ) {
                  CompactActionChip(
                    label = if (sc.enabled) "Tắt" else "Bật",
                    textColor = if (sc.enabled) V1Amber else accentCyan,
                    borderColor = if (sc.enabled) V1Amber else accentCyan,
                    bgColor = if (sc.enabled) V1AmberSoft else Color(0xFFE6F3F2),
                    onClick = {
                      vm?.updateSchedule(sc.scheduleId, mapOf("enabled" to !sc.enabled))
                    },
                    modifier = Modifier.padding(end = 6.dp),
                  )
                  CompactActionChip(
                    label = "Sửa",
                    textColor = accentCyan,
                    borderColor = accentCyan,
                    bgColor = Color(0xFFE6F3F2),
                    onClick = { editingSchedule = sc },
                    modifier = Modifier.padding(end = 6.dp),
                  )
                  CompactActionChip(
                    label = "Xóa",
                    textColor = accentRed,
                    borderColor = Color(0xFFF1C6C5),
                    bgColor = Color(0xFFFDF2F2),
                    onClick = {
                      if (vm != null) vm.deleteSchedule(sc.scheduleId) else onDeleteSchedule(sc.scheduleId)
                    },
                  )
                }
              }
            }
          }
        }
      }

      // 4. Nhóm Luật tự động (Compound Rules + Simple Linked Rules)
      Column(
        modifier = Modifier
          .fillMaxWidth()
          .clip(RoundedCornerShape(16.dp))
          .background(cardBg)
          .border(1.dp, cardBorder, RoundedCornerShape(16.dp))
          .padding(horizontal = 12.dp, vertical = 10.dp),
        verticalArrangement = Arrangement.spacedBy(8.dp),
      ) {
        Row(
          modifier = Modifier.fillMaxWidth(),
          horizontalArrangement = Arrangement.SpaceBetween,
          verticalAlignment = Alignment.CenterVertically,
        ) {
          Text(
            text = "Luật tự động",
            color = textPrimary,
            fontSize = 15.sp,
            fontWeight = FontWeight.SemiBold,
          )
          Row(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
            CompactActionChip(
              label = "+ Luật đơn",
              textColor = textPrimary,
              borderColor = cardBorder,
              bgColor = bgDark,
              onClick = { showCreateSimpleRuleDialog = true },
            )
            CompactActionChip(
              label = "+ Luật ĐK",
              textColor = accentCyan,
              borderColor = accentCyan,
              bgColor = Color(0xFFE6F3F2),
              onClick = { showCreateCompoundRuleDialog = true },
            )
          }
        }

        if (effCompoundRules.isEmpty() && effSimpleRules.isEmpty()) {
          Text(
            text = "Chưa có luật tự động. Tạo luật điều kiện cảm biến/khung giờ/chế độ nhà hoặc luật liên kết thiết bị.",
            color = textSecondary,
            fontSize = 12.sp,
          )
        } else {
          // Compound Rules
          effCompoundRules.forEach { rule ->
            val canManage = canManageItem(rule.ownerUserId)
            Column(
              modifier = Modifier
                .fillMaxWidth()
                .clip(RoundedCornerShape(12.dp))
                .background(bgDark)
                .border(1.dp, cardBorder, RoundedCornerShape(12.dp))
                .padding(horizontal = 12.dp, vertical = 8.dp),
              verticalArrangement = Arrangement.spacedBy(6.dp),
            ) {
              Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically,
              ) {
                Text(
                  text = rule.name.ifBlank { rule.label.ifBlank { "Luật điều kiện (${rule.logic})" } },
                  color = if (rule.enabled) textPrimary else textSecondary,
                  fontSize = 13.sp,
                  fontWeight = FontWeight.SemiBold,
                  maxLines = 2,
                  overflow = TextOverflow.Ellipsis,
                  modifier = Modifier.weight(1f).padding(end = 6.dp),
                )
                Row(horizontalArrangement = Arrangement.spacedBy(4.dp)) {
                  StatusPillBadge(
                    label = rule.logic,
                    textColor = accentCyan,
                    bgColor = Color(0xFFE6F3F2),
                  )
                  StatusPillBadge(
                    label = if (rule.enabled) "Bật" else "Tắt",
                    textColor = if (rule.enabled) Color(0xFF15803D) else textSecondary,
                    bgColor = if (rule.enabled) Color(0xFFEAF7EE) else Color(0xFFECEFEF),
                  )
                }
              }

              val condConnector = if (rule.logic == "OR") " HOẶC " else " VÀ "
              if (rule.conditions.isNotEmpty()) {
                Text(
                  text = "NẾU: ${rule.conditions.joinToString(condConnector) { formatConditionSummaryVi(it) }}",
                  color = textPrimary,
                  fontSize = 11.sp,
                )
              }
              if (rule.actions.isNotEmpty()) {
                Text(
                  text = "THÌ: ${rule.actions.joinToString(", ") { formatCompoundActionVi(it) }}",
                  color = accentCyan,
                  fontSize = 11.sp,
                  fontWeight = FontWeight.Medium,
                )
              }
              if (rule.elseActions.isNotEmpty()) {
                Text(
                  text = "NGƯỢC LẠI: ${rule.elseActions.joinToString(", ") { formatCompoundActionVi(it) }}",
                  color = textSecondary,
                  fontSize = 11.sp,
                )
              }
              Text(
                text = buildString {
                  append("Cooldown: ${rule.cooldownSeconds.toInt()}s")
                  if (rule.ownerName.isNotBlank()) append(" · ${rule.ownerName} (Cấp ${rule.ownerTier})")
                },
                color = textSecondary,
                fontSize = 10.sp,
              )

              if (canManage) {
                Row(
                  modifier = Modifier.fillMaxWidth(),
                  horizontalArrangement = Arrangement.End,
                  verticalAlignment = Alignment.CenterVertically,
                ) {
                  CompactActionChip(
                    label = if (rule.enabled) "Tắt" else "Bật",
                    textColor = if (rule.enabled) V1Amber else accentCyan,
                    borderColor = if (rule.enabled) V1Amber else accentCyan,
                    bgColor = if (rule.enabled) V1AmberSoft else Color(0xFFE6F3F2),
                    onClick = {
                      vm?.updateRule(rule.ruleId, mapOf("enabled" to !rule.enabled), isCompound = true)
                    },
                    modifier = Modifier.padding(end = 6.dp),
                  )
                  CompactActionChip(
                    label = "Sửa",
                    textColor = accentCyan,
                    borderColor = accentCyan,
                    bgColor = Color(0xFFE6F3F2),
                    onClick = { editingCompoundRule = rule },
                    modifier = Modifier.padding(end = 6.dp),
                  )
                  CompactActionChip(
                    label = "Xóa",
                    textColor = accentRed,
                    borderColor = Color(0xFFF1C6C5),
                    bgColor = Color(0xFFFDF2F2),
                    onClick = { vm?.deleteRule(rule.ruleId, isCompound = true) },
                  )
                }
              }
            }
          }

          // Simple Linked Rules
          effSimpleRules.forEach { rule ->
            val canManage = canManageItem(rule.ownerUserId)
            Column(
              modifier = Modifier
                .fillMaxWidth()
                .clip(RoundedCornerShape(12.dp))
                .background(bgDark)
                .border(1.dp, cardBorder, RoundedCornerShape(12.dp))
                .padding(horizontal = 12.dp, vertical = 8.dp),
              verticalArrangement = Arrangement.spacedBy(6.dp),
            ) {
              Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically,
              ) {
                Column(
                  modifier = Modifier.weight(1f).padding(end = 8.dp),
                  verticalArrangement = Arrangement.spacedBy(2.dp),
                ) {
                  val fallbackTitle =
                    "Khi ${rule.whenDeviceName} = ${rule.whenState} -> ${formatDeviceActionLabel(rule.thenDeviceId, rule.thenDeviceName, rule.thenAction)}"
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
                      text = "Luật liên kết · ${rule.ownerName} (Cấp ${rule.ownerTier})",
                      color = textSecondary,
                      fontSize = 11.sp,
                      maxLines = 1,
                      overflow = TextOverflow.Ellipsis,
                    )
                  }
                }
                StatusPillBadge(
                  label = if (rule.enabled) "Bật" else "Tắt",
                  textColor = if (rule.enabled) accentCyan else textSecondary,
                  bgColor = if (rule.enabled) Color(0xFFE6F3F2) else Color(0xFFECEFEF),
                )
              }

              if (canManage) {
                Row(
                  modifier = Modifier.fillMaxWidth(),
                  horizontalArrangement = Arrangement.End,
                  verticalAlignment = Alignment.CenterVertically,
                ) {
                  CompactActionChip(
                    label = if (rule.enabled) "Tắt" else "Bật",
                    textColor = if (rule.enabled) V1Amber else accentCyan,
                    borderColor = if (rule.enabled) V1Amber else accentCyan,
                    bgColor = if (rule.enabled) V1AmberSoft else Color(0xFFE6F3F2),
                    onClick = {
                      vm?.updateRule(rule.ruleId, mapOf("enabled" to !rule.enabled), isCompound = false)
                    },
                    modifier = Modifier.padding(end = 6.dp),
                  )
                  CompactActionChip(
                    label = "Xóa",
                    textColor = accentRed,
                    borderColor = Color(0xFFF1C6C5),
                    bgColor = Color(0xFFFDF2F2),
                    onClick = {
                      if (vm != null) vm.deleteRule(rule.ruleId, isCompound = false) else onDeleteRule(rule.ruleId)
                    },
                  )
                }
              }
            }
          }
        }
      }

      // 5. Nhóm Ngữ cảnh nhiều bước (Scenes)
      Column(
        modifier = Modifier
          .fillMaxWidth()
          .clip(RoundedCornerShape(16.dp))
          .background(cardBg)
          .border(1.dp, cardBorder, RoundedCornerShape(16.dp))
          .padding(horizontal = 12.dp, vertical = 10.dp),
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
          )
          CompactActionChip(
            label = "+ Tạo ngữ cảnh",
            textColor = accentCyan,
            borderColor = accentCyan,
            bgColor = Color(0xFFE6F3F2),
            onClick = { showCreateSceneDialog = true },
          )
        }

        if (effScenes.isEmpty()) {
          Text(
            text = "Chưa có ngữ cảnh tùy chỉnh (Ví dụ: Đi ngủ -> Tắt đèn, khóa cửa).",
            color = textSecondary,
            fontSize = 12.sp,
          )
        } else {
          effScenes.forEach { scene ->
            val canManage = canManageItem(scene.ownerUserId)
            Column(
              modifier = Modifier
                .fillMaxWidth()
                .clip(RoundedCornerShape(12.dp))
                .background(bgDark)
                .border(1.dp, cardBorder, RoundedCornerShape(12.dp))
                .padding(horizontal = 12.dp, vertical = 8.dp),
              verticalArrangement = Arrangement.spacedBy(6.dp),
            ) {
              Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically,
              ) {
                Column(
                  modifier = Modifier.weight(1f).padding(end = 8.dp),
                  verticalArrangement = Arrangement.spacedBy(2.dp),
                ) {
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
                  if (scene.ownerName.isNotBlank()) {
                    Text(
                      text = "Tạo bởi ${scene.ownerName}",
                      color = textSecondary,
                      fontSize = 10.sp,
                    )
                  }
                }
                Button(
                  onClick = { if (vm != null) vm.runScene(scene.commandId) else onRunScene(scene) },
                  enabled = scene.enabled,
                  colors = ButtonDefaults.buttonColors(containerColor = accentCyan),
                  shape = RoundedCornerShape(8.dp),
                  contentPadding = PaddingValues(horizontal = 10.dp, vertical = 4.dp),
                  modifier = Modifier.height(30.dp),
                ) {
                  Text(
                    text = "Chạy",
                    color = Color.White,
                    fontSize = 12.sp,
                    fontWeight = FontWeight.Medium,
                  )
                }
              }

              if (canManage) {
                Row(
                  modifier = Modifier.fillMaxWidth(),
                  horizontalArrangement = Arrangement.End,
                  verticalAlignment = Alignment.CenterVertically,
                ) {
                  CompactActionChip(
                    label = "Sửa",
                    textColor = accentCyan,
                    borderColor = accentCyan,
                    bgColor = Color(0xFFE6F3F2),
                    onClick = { editingScene = scene },
                    modifier = Modifier.padding(end = 6.dp),
                  )
                  CompactActionChip(
                    label = "Xóa",
                    textColor = accentRed,
                    borderColor = Color(0xFFF1C6C5),
                    bgColor = Color(0xFFFDF2F2),
                    onClick = {
                      if (vm != null) vm.deleteScene(scene.commandId) else onDeleteScene(scene.commandId)
                    },
                  )
                }
              }
            }
          }
        }
      }
    }
  }

  // =========================================================================
  // DIALOGS (Tách sang AutomationDialogs.kt)
  // =========================================================================

  if (showCreateTimerDialog || editingTimer != null) {
    val targetTimer = editingTimer
    TimerEditorDialog(
      devices = normalizedDevices,
      existing = targetTimer,
      accentCyan = accentCyan,
      cardBg = cardBg,
      cardBorder = cardBorder,
      textPrimary = textPrimary,
      textSecondary = textSecondary,
      onDismiss = {
        showCreateTimerDialog = false
        editingTimer = null
      },
      onConfirm = { devId, act, secs, rep ->
        showCreateTimerDialog = false
        editingTimer = null
        if (targetTimer != null && vm != null) {
          vm.updateTimer(
            targetTimer.id,
            mapOf(
              "device_id" to devId,
              "new_action" to act,
              "hours" to 0.0,
              "minutes" to 0.0,
              "seconds" to secs.toDouble(),
              "repeat" to rep,
            ),
          )
        } else if (vm != null) {
          vm.createTimer(deviceId = devId, action = act, seconds = secs.toDouble(), repeat = rep)
        } else {
          onCreateTimer(devId, act, secs, rep)
        }
      },
    )
  }

  if (showCreateScheduleDialog || editingSchedule != null) {
    val targetSched = editingSchedule
    ScheduleEditorDialog(
      devices = normalizedDevices,
      existing = targetSched,
      accentCyan = accentCyan,
      accentRed = accentRed,
      cardBg = cardBg,
      cardBorder = cardBorder,
      textPrimary = textPrimary,
      textSecondary = textSecondary,
      onDismiss = {
        showCreateScheduleDialog = false
        editingSchedule = null
      },
      onConfirm = { devId, act, hhmm, type, weekdays, lbl ->
        showCreateScheduleDialog = false
        editingSchedule = null
        if (targetSched != null && vm != null) {
          vm.updateSchedule(
            targetSched.scheduleId,
            mapOf(
              "device_id" to devId,
              "action" to act,
              "time_hhmm" to hhmm,
              "schedule_type" to type,
              "weekdays" to weekdays,
              "label" to lbl,
            ),
          )
        } else if (vm != null) {
          vm.createSchedule(
            deviceId = devId,
            action = act,
            timeHhmm = hhmm,
            scheduleType = type,
            weekdays = weekdays,
            label = lbl,
          )
        } else {
          onCreateSchedule(devId, act, hhmm, type, lbl)
        }
      },
    )
  }

  if (showCreateSimpleRuleDialog) {
    SimpleRuleEditorDialog(
      devices = normalizedDevices,
      accentCyan = accentCyan,
      accentRed = accentRed,
      cardBg = cardBg,
      cardBorder = cardBorder,
      textPrimary = textPrimary,
      textSecondary = textSecondary,
      onDismiss = { showCreateSimpleRuleDialog = false },
      onConfirm = { wDev, wState, tDev, tAct, lbl ->
        showCreateSimpleRuleDialog = false
        if (vm != null) {
          vm.createSimpleRule(
            whenDeviceId = wDev,
            whenState = wState,
            thenDeviceId = tDev,
            thenAction = tAct,
            label = lbl,
          )
        } else {
          onCreateRule(wDev, wState, tDev, tAct, lbl)
        }
      },
    )
  }

  if (showCreateCompoundRuleDialog || editingCompoundRule != null) {
    val targetRule = editingCompoundRule
    CompoundRuleComposerDialog(
      devices = normalizedDevices,
      selectedTier = effTier,
      existing = targetRule,
      accentCyan = accentCyan,
      accentRed = accentRed,
      cardBg = cardBg,
      cardBorder = cardBorder,
      textPrimary = textPrimary,
      textSecondary = textSecondary,
      onDismiss = {
        showCreateCompoundRuleDialog = false
        editingCompoundRule = null
      },
      onConfirm = { name, logic, conditions, actions, elseActions, cooldown, enabled, label ->
        showCreateCompoundRuleDialog = false
        editingCompoundRule = null
        if (targetRule != null && vm != null) {
          vm.updateRule(
            targetRule.ruleId,
            linkedMapOf(
              "name" to name,
              "logic" to logic,
              "conditions" to conditions.map(::serializeCompoundCondition),
              "actions" to actions.map(::serializeCompoundAction),
              "else_actions" to elseActions.map(::serializeCompoundAction),
              "cooldown_seconds" to cooldown,
              "enabled" to enabled,
              "label" to label,
            ),
            isCompound = true,
          )
        } else {
          vm?.createCompoundRule(
            CompoundRuleItem(
              id = "",
              name = name,
              logic = logic,
              conditions = conditions,
              actions = actions,
              elseActions = elseActions,
              cooldownSeconds = cooldown,
              enabled = enabled,
              label = label,
            )
          )
        }
      },
    )
  }

  if (showCreateSceneDialog || editingScene != null) {
    val targetScene = editingScene
    SceneEditorDialog(
      devices = normalizedDevices,
      existing = targetScene,
      accentCyan = accentCyan,
      accentRed = accentRed,
      cardBg = cardBg,
      cardBorder = cardBorder,
      textPrimary = textPrimary,
      textSecondary = textSecondary,
      onDismiss = {
        showCreateSceneDialog = false
        editingScene = null
      },
      onConfirm = { phrase, stepsText, steps, enabled ->
        showCreateSceneDialog = false
        editingScene = null
        if (targetScene != null && vm != null) {
          vm.updateScene(
            sceneId = targetScene.commandId,
            phrase = phrase,
            steps = steps,
            enabled = enabled,
          )
        } else if (vm != null) {
          vm.createScene(phrase, steps)
        } else {
          onCreateScene(phrase, stepsText, steps)
        }
      },
    )
  }

  if (showResetDialog) {
    ResetAutomationDialog(
      selectedTier = effTier,
      accentCyan = accentCyan,
      accentRed = accentRed,
      cardBg = cardBg,
      cardBorder = cardBorder,
      textPrimary = textPrimary,
      textSecondary = textSecondary,
      onDismiss = { showResetDialog = false },
      onConfirm = { scope, clearAllUsers ->
        showResetDialog = false
        vm?.resetAutomation(scope = scope, clearAllUsers = clearAllUsers)
      },
    )
  }
}
