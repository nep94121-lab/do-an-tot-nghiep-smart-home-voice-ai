package vn.edu.hust.seee.smarthome.ui.main.tabs

import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.OutlinedTextFieldDefaults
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
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import java.util.Locale
import vn.edu.hust.seee.smarthome.theme.V1Amber
import vn.edu.hust.seee.smarthome.theme.V1AmberSoft
import vn.edu.hust.seee.smarthome.theme.V1Red
import vn.edu.hust.seee.smarthome.theme.V1RedSoft
import vn.edu.hust.seee.smarthome.ui.main.LineIcon
import vn.edu.hust.seee.smarthome.ui.main.LocalSmartHomeViewModel
import vn.edu.hust.seee.smarthome.ui.main.components.CompactActionChip
import vn.edu.hust.seee.smarthome.ui.main.components.StatusPillBadge
import vn.edu.hust.seee.smarthome.ui.main.components.TierChip
import vn.edu.hust.seee.smarthome.ui.main.components.formatWeekdaysShort
import vn.edu.hust.seee.smarthome.ui.main.models.AutomationRuleItem
import vn.edu.hust.seee.smarthome.ui.main.models.ClockScheduleItem
import vn.edu.hust.seee.smarthome.ui.main.models.CountdownTimerItem
import vn.edu.hust.seee.smarthome.ui.main.models.CustomSceneItem
import vn.edu.hust.seee.smarthome.ui.main.models.HouseMode
import vn.edu.hust.seee.smarthome.ui.main.models.formatCountdownSeconds
import vn.edu.hust.seee.smarthome.ui.main.models.formatDeviceActionLabel

@Composable
fun HomeScreenTab(
  temperature: Double,
  humidity: Int,
  soilMoisture: Int,
  soundDetected: Boolean,
  soundEventCount: Int,
  isAuthenticated: Boolean,
  selectedTier: Int,
  visibleDevicesCount: Int,
  visibleDeviceIds: Set<String> = emptySet(),
  deviceStates: Map<String, Boolean>,
  activeTimers: List<CountdownTimerItem>,
  accentCyan: Color,
  cardBg: Color,
  cardBorder: Color,
  bgDark: Color,
  textPrimary: Color,
  textSecondary: Color,
  onOpenVoiceSheet: () -> Unit,
  onNavigateToDevices: () -> Unit,
  onNavigateToAuth: () -> Unit = {},
  onNavigateToQr: () -> Unit = {},
  modifier: Modifier = Modifier,
  clockSchedules: List<ClockScheduleItem> = emptyList(),
  automationRules: List<AutomationRuleItem> = emptyList(),
  customScenes: List<CustomSceneItem> = emptyList(),
  onRunScene: (CustomSceneItem) -> Unit = {},
  boardOnline: Boolean = true,
  boardLastSeenVi: String = "",
) {
  val vm = LocalSmartHomeViewModel.current
  val vmState = if (vm != null) vm.appState.collectAsState().value else null

  val effAuth = vmState?.isAuthenticated ?: isAuthenticated
  val effTier = vmState?.selectedTier?.takeIf { it > 0 } ?: selectedTier
  val canAccessAutomation = vmState?.canAccessAutomation ?: (effAuth && effTier in 1..2)
  val houseMode = vmState?.houseMode ?: HouseMode.HOME
  val geminiConnected = vmState?.geminiLiveConnected ?: false
  val geminiModel = vmState?.geminiLiveModel.orEmpty()
  val pendingConf = vmState?.pendingConfirmation
  val pendingRemSec = vmState?.pendingConfirmationRemainingSeconds ?: 0

  val effTemp = vmState?.sensors?.temperatureC ?: temperature
  val effHumidity = vmState?.sensors?.humidityPct?.toInt() ?: humidity
  val effSoil = vmState?.sensors?.soilMoisturePct?.toInt() ?: soilMoisture
  val effSoundDetected = vmState?.sensors?.soundDetected ?: soundDetected
  val effSoundEventCount = vmState?.sensors?.soundEventCount ?: soundEventCount

  val effDeviceStates = vmState?.deviceStates ?: deviceStates
  val effTimers = vmState?.activeTimers ?: activeTimers
  val effSchedules = vmState?.clockSchedules ?: clockSchedules
  val effRules = vmState?.automationRules ?: automationRules
  val effCompoundRules = vmState?.compoundRules ?: emptyList()
  val effScenes = vmState?.customScenes ?: customScenes
  val effBoardOnline = if (vmState != null) {
    vmState.boardOnline && vmState.serverSynced && vmState.isOnlineMode
  } else {
    boardOnline
  }
  val effBoardLastSeen = vmState?.boardLastSeenVi?.ifBlank { boardLastSeenVi } ?: boardLastSeenVi

  var showSensorSim by remember { mutableStateOf(false) }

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
          text = "Chưa đăng nhập",
          color = textPrimary,
          fontSize = 16.sp,
          fontWeight = FontWeight.SemiBold,
        )
        Text(
          text = "Vui lòng đăng nhập bằng tài khoản được cấp quyền hoặc quét mã QR mời khách để xem trạng thái và điều khiển ngôi nhà.",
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

    // 0a. Banner cảnh báo nổi bật khi Còi báo động đang BẬT
    if (effDeviceStates["alarm_siren"] == true) {
      Row(
        modifier = Modifier
          .fillMaxWidth()
          .clip(RoundedCornerShape(14.dp))
          .background(V1RedSoft)
          .border(1.5.dp, V1Red, RoundedCornerShape(14.dp))
          .padding(horizontal = 12.dp, vertical = 10.dp),
        horizontalArrangement = Arrangement.SpaceBetween,
        verticalAlignment = Alignment.CenterVertically,
      ) {
        Row(
          modifier = Modifier.weight(1f).padding(end = 8.dp),
          horizontalArrangement = Arrangement.spacedBy(10.dp),
          verticalAlignment = Alignment.CenterVertically,
        ) {
          LineIcon("alert", V1Red, 20)
          Column(verticalArrangement = Arrangement.spacedBy(2.dp)) {
            Text(
              text = "CẢNH BÁO: Còi báo động đang BẬT",
              color = V1Red,
              fontSize = 13.sp,
              fontWeight = FontWeight.Bold,
            )
            Text(
              text = "Toàn nhà · D8 / GPIO15 đang kích hoạt.",
              color = textPrimary,
              fontSize = 11.sp,
            )
          }
        }
        if (effTier == 1 && vm != null) {
          Button(
            onClick = { vm.toggleDevice("alarm_siren", false) },
            colors = ButtonDefaults.buttonColors(containerColor = V1Red, contentColor = Color.White),
            shape = RoundedCornerShape(8.dp),
            contentPadding = PaddingValues(horizontal = 10.dp, vertical = 4.dp),
            modifier = Modifier.height(32.dp),
          ) {
            Text("Tắt còi", fontSize = 12.sp, fontWeight = FontWeight.SemiBold)
          }
        }
      }
    }

    // 0b. Banner chờ xác nhận thao tác 2 bước (nếu có)
    if (pendingConf != null && vm != null) {
      Column(
        modifier = Modifier
          .fillMaxWidth()
          .clip(RoundedCornerShape(14.dp))
          .background(V1AmberSoft)
          .border(1.5.dp, V1Amber, RoundedCornerShape(14.dp))
          .padding(horizontal = 12.dp, vertical = 10.dp),
        verticalArrangement = Arrangement.spacedBy(6.dp),
      ) {
        Row(
          modifier = Modifier.fillMaxWidth(),
          horizontalArrangement = Arrangement.SpaceBetween,
          verticalAlignment = Alignment.CenterVertically,
        ) {
          Row(
            horizontalArrangement = Arrangement.spacedBy(6.dp),
            verticalAlignment = Alignment.CenterVertically,
          ) {
            LineIcon("shield", V1Amber, 16)
            Text(
              text = "Chờ xác nhận thao tác",
              color = V1Amber,
              fontSize = 13.sp,
              fontWeight = FontWeight.Bold,
            )
          }
          Text(
            text = "${pendingRemSec}s",
            color = V1Amber,
            fontSize = 12.sp,
            fontWeight = FontWeight.Bold,
          )
        }
        Text(
          text = pendingConf.summary,
          color = textPrimary,
          fontSize = 12.sp,
          maxLines = 2,
          overflow = TextOverflow.Ellipsis,
        )
        Row(
          modifier = Modifier.fillMaxWidth(),
          horizontalArrangement = Arrangement.End,
          verticalAlignment = Alignment.CenterVertically,
        ) {
          CompactActionChip(
            label = "Hủy",
            textColor = V1Red,
            borderColor = Color(0xFFF1C6C5),
            bgColor = Color.White,
            onClick = { vm.confirmPendingAction(false) },
            modifier = Modifier.padding(end = 8.dp),
          )
          CompactActionChip(
            label = "Xác nhận",
            textColor = Color.White,
            borderColor = accentCyan,
            bgColor = accentCyan,
            onClick = { vm.confirmPendingAction(true) },
          )
        }
      }
    }

    // 1. Card "Ngôi nhà" (Tổng quan, Chế độ nhà HOME/AWAY, Gemini Live, Khu vực)
    val activeDevicesCount = if (visibleDeviceIds.isNotEmpty()) {
      effDeviceStates.count { (id, on) -> on && id in visibleDeviceIds }
    } else {
      effDeviceStates.values.count { it }
    }
    val totalDevs = if (visibleDevicesCount > 0) visibleDevicesCount else effDeviceStates.size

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
          text = "Ngôi nhà",
          color = textPrimary,
          fontSize = 15.sp,
          fontWeight = FontWeight.SemiBold,
        )
        Row(
          horizontalArrangement = Arrangement.spacedBy(6.dp),
          verticalAlignment = Alignment.CenterVertically,
        ) {
          StatusPillBadge(
            label = if (geminiConnected) "Gemini Live: Sẵn sàng" else "Gemini Live: Chờ",
            textColor = if (geminiConnected) Color(0xFF15803D) else textSecondary,
            bgColor = if (geminiConnected) Color(0xFFEAF7EE) else Color(0xFFF1F4F5),
          )
          StatusPillBadge(
            label = if (effBoardOnline) "$activeDevicesCount/$totalDevs đang bật" else "Mất kết nối",
            textColor = if (effBoardOnline) accentCyan else V1Red,
            bgColor = if (effBoardOnline) Color(0xFFE6F3F2) else Color(0xFFFDECEC),
          )
        }
      }

      if (geminiModel.isNotBlank() && geminiConnected) {
        Text(
          text = "Voice AI Live: $geminiModel",
          color = textSecondary,
          fontSize = 11.sp,
          maxLines = 1,
          overflow = TextOverflow.Ellipsis,
        )
      }

      if (!effBoardOnline) {
        Box(
          modifier = Modifier
            .fillMaxWidth()
            .clip(RoundedCornerShape(10.dp))
            .background(V1RedSoft)
            .border(1.dp, Color(0xFFEBC8C7), RoundedCornerShape(10.dp))
            .padding(horizontal = 10.dp, vertical = 7.dp),
        ) {
          Text(
            text = "Mạch ESP8266 đang mất kết nối · Lần cuối: ${effBoardLastSeen.ifBlank { "--" }}",
            color = V1Red,
            fontSize = 11.sp,
            fontWeight = FontWeight.Medium,
          )
        }
      }

      // Chế độ nhà (HOME / AWAY)
      Row(
        modifier = Modifier
          .fillMaxWidth()
          .clip(RoundedCornerShape(12.dp))
          .background(bgDark)
          .border(1.dp, cardBorder, RoundedCornerShape(12.dp))
          .padding(horizontal = 10.dp, vertical = 8.dp),
        horizontalArrangement = Arrangement.SpaceBetween,
        verticalAlignment = Alignment.CenterVertically,
      ) {
        Column(
          modifier = Modifier.weight(1f).padding(end = 8.dp),
          verticalArrangement = Arrangement.spacedBy(2.dp),
        ) {
          Text(
            text = "Chế độ nhà",
            color = textPrimary,
            fontSize = 13.sp,
            fontWeight = FontWeight.SemiBold,
          )
          Text(
            text = if (houseMode == HouseMode.AWAY) "Vắng nhà (AWAY)" else "Ở nhà (HOME)",
            color = if (houseMode == HouseMode.AWAY) V1Amber else accentCyan,
            fontSize = 11.sp,
            fontWeight = FontWeight.Medium,
          )
        }
        if (canAccessAutomation) {
          Row(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
            TierChip(
              label = "Ở nhà",
              selected = houseMode == HouseMode.HOME,
              activeColor = accentCyan,
              onClick = { vm?.setHouseMode(HouseMode.HOME) },
            )
            TierChip(
              label = "Vắng nhà",
              selected = houseMode == HouseMode.AWAY,
              activeColor = V1Amber,
              onClick = { vm?.setHouseMode(HouseMode.AWAY) },
            )
          }
        } else {
          Row(
            modifier = Modifier
              .clip(RoundedCornerShape(999.dp))
              .background(cardBg)
              .border(1.dp, cardBorder, RoundedCornerShape(999.dp))
              .padding(horizontal = 8.dp, vertical = 4.dp),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(4.dp),
          ) {
            LineIcon("lock", textSecondary, 12)
            Text(
              text = houseMode.labelVi,
              color = textSecondary,
              fontSize = 11.sp,
              fontWeight = FontWeight.Medium,
            )
          }
        }
      }

      Column(
        modifier = Modifier
          .fillMaxWidth()
          .clip(RoundedCornerShape(12.dp))
          .background(Color(0xFFF4F9F9))
          .border(1.dp, Color(0xFFD4E5E6), RoundedCornerShape(12.dp))
          .clickable { onNavigateToDevices() }
          .padding(12.dp),
        verticalArrangement = Arrangement.spacedBy(6.dp),
      ) {
        Text(
          text = "Tổng quan khu vực hoạt động",
          color = textPrimary,
          fontSize = 13.sp,
          fontWeight = FontWeight.SemiBold,
        )
        val roomChips = buildList {
          add("Phòng khách" to (effDeviceStates["living_room_light"] == true || effDeviceStates["speaker_amp"] == true))
          add("Phòng ngủ" to (effDeviceStates["bedroom_light"] == true))
          if (effTier == 1) {
            add("Lối vào" to (effDeviceStates["main_door"] == true))
            add("Toàn nhà" to (effDeviceStates["alarm_siren"] == true))
          }
          if (effTier <= 2) {
            add("Sân vườn" to (effDeviceStates["garden_pump"] == true))
          }
        }
        val rows = roomChips.chunked(3)
        rows.forEach { rowItems ->
          Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.spacedBy(6.dp),
          ) {
            rowItems.forEach { (roomName, isActive) ->
              Column(
                modifier = Modifier
                  .weight(1f)
                  .clip(RoundedCornerShape(10.dp))
                  .background(if (isActive) Color(0xFFE6F3F2) else cardBg)
                  .border(1.dp, if (isActive) accentCyan else cardBorder, RoundedCornerShape(10.dp))
                  .padding(horizontal = 6.dp, vertical = 8.dp),
                horizontalAlignment = Alignment.CenterHorizontally,
                verticalArrangement = Arrangement.spacedBy(2.dp),
              ) {
                Text(
                  text = roomName,
                  color = textPrimary,
                  fontSize = 11.sp,
                  fontWeight = FontWeight.Medium,
                  maxLines = 1,
                  overflow = TextOverflow.Ellipsis,
                )
                Text(
                  text = if (isActive) "Đang bật" else "Đang nghỉ",
                  color = if (isActive) accentCyan else textSecondary,
                  fontSize = 10.sp,
                  fontWeight = FontWeight.SemiBold,
                )
              }
            }
          }
        }
      }
    }

    // 2. Card "Cảm biến môi trường" 2x2 grid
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
        text = "Cảm biến môi trường",
        color = textPrimary,
        fontSize = 15.sp,
        fontWeight = FontWeight.SemiBold,
      )

      Row(
        modifier = Modifier.fillMaxWidth(),
        horizontalArrangement = Arrangement.spacedBy(10.dp),
      ) {
        Column(
          modifier = Modifier
            .weight(1f)
            .clip(RoundedCornerShape(12.dp))
            .background(cardBg)
            .border(1.dp, cardBorder, RoundedCornerShape(12.dp))
            .padding(10.dp),
          verticalArrangement = Arrangement.spacedBy(2.dp),
        ) {
          Text(text = "Nhiệt độ · DHT11", color = textSecondary, fontSize = 12.sp)
          Text(
            text = "${String.format(Locale.US, "%.1f", effTemp)}°C",
            color = textPrimary,
            fontSize = 18.sp,
            fontWeight = FontWeight.SemiBold,
          )
          Text(text = "Trong nhà · D2", color = textSecondary, fontSize = 11.sp)
        }

        Column(
          modifier = Modifier
            .weight(1f)
            .clip(RoundedCornerShape(12.dp))
            .background(cardBg)
            .border(1.dp, cardBorder, RoundedCornerShape(12.dp))
            .padding(10.dp),
          verticalArrangement = Arrangement.spacedBy(2.dp),
        ) {
          Text(text = "Độ ẩm · DHT11", color = textSecondary, fontSize = 12.sp)
          Text(
            text = "$effHumidity%",
            color = textPrimary,
            fontSize = 18.sp,
            fontWeight = FontWeight.SemiBold,
          )
          Text(text = "Không khí · D2", color = textSecondary, fontSize = 11.sp)
        }
      }

      Row(
        modifier = Modifier.fillMaxWidth(),
        horizontalArrangement = Arrangement.spacedBy(10.dp),
      ) {
        Column(
          modifier = Modifier
            .weight(1f)
            .clip(RoundedCornerShape(12.dp))
            .background(cardBg)
            .border(1.dp, cardBorder, RoundedCornerShape(12.dp))
            .padding(10.dp),
          verticalArrangement = Arrangement.spacedBy(2.dp),
        ) {
          Text(text = "Độ ẩm đất · A0", color = textSecondary, fontSize = 12.sp)
          Text(
            text = "$effSoil%",
            color = textPrimary,
            fontSize = 18.sp,
            fontWeight = FontWeight.SemiBold,
          )
          Text(text = "Sân vườn · A0", color = textSecondary, fontSize = 11.sp)
        }

        Column(
          modifier = Modifier
            .weight(1f)
            .clip(RoundedCornerShape(12.dp))
            .background(cardBg)
            .border(1.dp, cardBorder, RoundedCornerShape(12.dp))
            .padding(10.dp),
          verticalArrangement = Arrangement.spacedBy(2.dp),
        ) {
          Text(text = "Âm thanh · KY-037", color = textSecondary, fontSize = 12.sp)
          Text(
            text = if (effSoundDetected) "Có tiếng động" else "Yên tĩnh",
            color = if (effSoundDetected) accentCyan else textPrimary,
            fontSize = 16.sp,
            fontWeight = FontWeight.SemiBold,
            maxLines = 1,
            overflow = TextOverflow.Ellipsis,
          )
          Text(text = "D5 · $effSoundEventCount sự kiện", color = textSecondary, fontSize = 11.sp)
        }
      }
    }

    // 3. Card "Trạng thái an toàn": chỉ hiển thị cho Chủ nhà (Cấp 1)
    if (effTier == 1) {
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
          text = "Trạng thái an toàn",
          color = textPrimary,
          fontSize = 15.sp,
          fontWeight = FontWeight.SemiBold,
        )

        Row(
          modifier = Modifier.fillMaxWidth(),
          horizontalArrangement = Arrangement.SpaceBetween,
          verticalAlignment = Alignment.CenterVertically,
        ) {
          Text(text = "Cửa chính", color = textPrimary, fontSize = 14.sp)
          Text(
            text = if (effDeviceStates["main_door"] == true) "Đang mở" else "Đang khóa",
            color = textPrimary,
            fontSize = 14.sp,
            fontWeight = FontWeight.SemiBold,
          )
        }

        Box(modifier = Modifier.fillMaxWidth().height(1.dp).background(cardBorder))

        Row(
          modifier = Modifier.fillMaxWidth(),
          horizontalArrangement = Arrangement.SpaceBetween,
          verticalAlignment = Alignment.CenterVertically,
        ) {
          Text(text = "Còi báo động", color = textPrimary, fontSize = 14.sp)
          Text(
            text = if (effDeviceStates["alarm_siren"] == true) "Đang bật" else "Đang tắt",
            color = if (effDeviceStates["alarm_siren"] == true) V1Red else textPrimary,
            fontSize = 14.sp,
            fontWeight = FontWeight.SemiBold,
          )
        }
      }
    }

    // 3b & 3c. Ngữ cảnh nhanh & Lịch & Tự động hóa: CHỈ hiển thị cho Cấp 1-2 (Ẩn hoàn toàn với Khách Cấp 3)
    if (canAccessAutomation) {
      val enabledScenes = effScenes.filter { it.enabled }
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
            text = "Ngữ cảnh nhanh",
            color = textPrimary,
            fontSize = 15.sp,
            fontWeight = FontWeight.SemiBold,
          )
          Text(
            text = "Quản lý",
            color = accentCyan,
            fontSize = 12.sp,
            fontWeight = FontWeight.Medium,
            modifier = Modifier
              .clip(RoundedCornerShape(8.dp))
              .clickable { onNavigateToDevices() }
              .padding(horizontal = 6.dp, vertical = 2.dp),
          )
        }

        if (enabledScenes.isEmpty()) {
          Text(
            text = "Chưa có ngữ cảnh. Mở tab Thiết bị để tạo lệnh nhiều bước.",
            color = textSecondary,
            fontSize = 12.sp,
          )
        } else {
          enabledScenes.take(4).forEach { scene ->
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
                  text = scene.phrase,
                  color = textPrimary,
                  fontSize = 13.sp,
                  fontWeight = FontWeight.Medium,
                  maxLines = 1,
                  overflow = TextOverflow.Ellipsis,
                )
                if (scene.stepsSummary.isNotBlank()) {
                  Text(
                    text = scene.stepsSummary,
                    color = textSecondary,
                    fontSize = 11.sp,
                    maxLines = 1,
                    overflow = TextOverflow.Ellipsis,
                  )
                }
              }
              Button(
                onClick = {
                  if (vm != null) vm.runScene(scene.commandId) else onRunScene(scene)
                },
                colors = ButtonDefaults.buttonColors(containerColor = accentCyan),
                shape = RoundedCornerShape(8.dp),
                contentPadding = PaddingValues(horizontal = 12.dp, vertical = 4.dp),
                modifier = Modifier.height(32.dp),
              ) {
                Text(
                  text = "Chạy",
                  color = Color.White,
                  fontSize = 12.sp,
                  fontWeight = FontWeight.Medium,
                )
              }
            }
          }
        }
      }

      val activeSchedules = effSchedules.filter { it.enabled }
      val activeSimpleRules = effRules.filter { it.enabled }
      val activeCompoundRules = effCompoundRules.filter { it.enabled }
      val totalActiveRules = activeSimpleRules.size + activeCompoundRules.size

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
            text = "Lịch & Tự động hóa",
            color = textPrimary,
            fontSize = 15.sp,
            fontWeight = FontWeight.SemiBold,
          )
          Text(
            text = "Chi tiết",
            color = accentCyan,
            fontSize = 12.sp,
            fontWeight = FontWeight.Medium,
            modifier = Modifier
              .clip(RoundedCornerShape(8.dp))
              .clickable { onNavigateToDevices() }
              .padding(horizontal = 6.dp, vertical = 2.dp),
          )
        }

        // Tóm tắt số lượng lịch/luật đang bật
        Text(
          text = "Đang bật: ${effTimers.size} hẹn giờ · ${activeSchedules.size} lịch · $totalActiveRules luật tự động",
          color = textSecondary,
          fontSize = 11.sp,
          fontWeight = FontWeight.Medium,
        )

        effTimers.take(3).forEach { t ->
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
            Text(
              text = formatDeviceActionLabel(t.deviceId, t.deviceName, t.action),
              color = textPrimary,
              fontSize = 13.sp,
              fontWeight = FontWeight.Normal,
              modifier = Modifier.weight(1f).padding(end = 8.dp),
              maxLines = 1,
              overflow = TextOverflow.Ellipsis,
            )
            Text(
              text = if (t.remainingSeconds > 0) {
                "Còn ${formatCountdownSeconds(t.remainingSeconds)}"
              } else {
                "Sắp thực thi"
              },
              color = accentCyan,
              fontSize = 12.sp,
              fontWeight = FontWeight.Medium,
            )
          }
        }

        activeSchedules.take(3).forEach { sc ->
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
            Text(
              text = "${sc.timeHhmm} - ${sc.label.ifBlank { formatDeviceActionLabel(sc.deviceId, sc.deviceName, sc.action) }}",
              color = textPrimary,
              fontSize = 13.sp,
              fontWeight = FontWeight.Normal,
              modifier = Modifier.weight(1f).padding(end = 8.dp),
              maxLines = 1,
              overflow = TextOverflow.Ellipsis,
            )
            val repLabel = when {
              sc.weekdays.isNotEmpty() -> formatWeekdaysShort(sc.weekdays)
              sc.scheduleType == "daily" || sc.repeat == "daily" -> "Hằng ngày"
              else -> "Một lần"
            }
            Text(
              text = repLabel,
              color = textSecondary,
              fontSize = 12.sp,
              fontWeight = FontWeight.Medium,
            )
          }
        }
      }
    }

    // 3d. Khu vực "Mô phỏng cảm biến (Test)" chỉ dành cho Chủ nhà Cấp 1 (thu gọn mặc định)
    if (effTier == 1 && vm != null) {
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
          modifier = Modifier
            .fillMaxWidth()
            .clickable { showSensorSim = !showSensorSim },
          horizontalArrangement = Arrangement.SpaceBetween,
          verticalAlignment = Alignment.CenterVertically,
        ) {
          Column(verticalArrangement = Arrangement.spacedBy(1.dp)) {
            Text(
              text = "Mô phỏng cảm biến (Test)",
              color = textPrimary,
              fontSize = 14.sp,
              fontWeight = FontWeight.SemiBold,
            )
            Text(
              text = "Chủ nhà · Kiểm thử DHT11, Độ ẩm đất & Âm thanh",
              color = textSecondary,
              fontSize = 11.sp,
            )
          }
          LineIcon(if (showSensorSim) "chevron_down" else "chevron_right", textSecondary, 16)
        }

        if (showSensorSim) {
          var tempInput by remember(showSensorSim) { mutableStateOf(String.format(Locale.US, "%.1f", effTemp)) }
          var humInput by remember(showSensorSim) { mutableStateOf(effHumidity.toString()) }
          var soilInput by remember(showSensorSim) { mutableStateOf(effSoil.toString()) }

          Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            OutlinedTextField(
              value = tempInput,
              onValueChange = { tempInput = it },
              label = { Text("Nhiệt độ (°C)", fontSize = 11.sp) },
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
              value = humInput,
              onValueChange = { humInput = it },
              label = { Text("Độ ẩm KK (%)", fontSize = 11.sp) },
              singleLine = true,
              keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Number),
              colors = OutlinedTextFieldDefaults.colors(
                focusedTextColor = textPrimary,
                unfocusedTextColor = textPrimary,
                focusedBorderColor = accentCyan,
                unfocusedBorderColor = cardBorder,
              ),
              modifier = Modifier.weight(1f),
            )
          }
          Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.SpaceBetween,
            verticalAlignment = Alignment.CenterVertically,
          ) {
            Row(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
              CompactActionChip(
                label = "35°C / 85%",
                textColor = textPrimary,
                borderColor = cardBorder,
                bgColor = bgDark,
                onClick = {
                  tempInput = "35.0"
                  humInput = "85"
                  vm.updateSimulatedSensors(tempC = 35.0, humidityPct = 85.0)
                },
              )
              CompactActionChip(
                label = "26°C / 60%",
                textColor = textPrimary,
                borderColor = cardBorder,
                bgColor = bgDark,
                onClick = {
                  tempInput = "26.0"
                  humInput = "60"
                  vm.updateSimulatedSensors(tempC = 26.0, humidityPct = 60.0)
                },
              )
            }
            CompactActionChip(
              label = "Gửi DHT11",
              textColor = Color.White,
              borderColor = accentCyan,
              bgColor = accentCyan,
              onClick = {
                val t = tempInput.trim().replace(',', '.').toDoubleOrNull()
                val h = humInput.trim().replace(',', '.').toDoubleOrNull()
                if (t != null && h != null) {
                  vm.updateSimulatedSensors(tempC = t, humidityPct = h.coerceIn(0.0, 100.0))
                }
              },
            )
          }

          Box(modifier = Modifier.fillMaxWidth().height(1.dp).background(cardBorder))

          Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.spacedBy(8.dp),
            verticalAlignment = Alignment.CenterVertically,
          ) {
            OutlinedTextField(
              value = soilInput,
              onValueChange = { soilInput = it },
              label = { Text("Độ ẩm đất (%)", fontSize = 11.sp) },
              singleLine = true,
              keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Number),
              colors = OutlinedTextFieldDefaults.colors(
                focusedTextColor = textPrimary,
                unfocusedTextColor = textPrimary,
                focusedBorderColor = accentCyan,
                unfocusedBorderColor = cardBorder,
              ),
              modifier = Modifier.weight(1f),
            )
            CompactActionChip(
              label = "Khô 25%",
              textColor = V1Amber,
              borderColor = V1Amber,
              bgColor = V1AmberSoft,
              onClick = {
                soilInput = "25"
                vm.updateSimulatedSensors(soilPct = 25.0)
              },
            )
            CompactActionChip(
              label = "Đủ 75%",
              textColor = accentCyan,
              borderColor = accentCyan,
              bgColor = Color(0xFFE6F3F2),
              onClick = {
                soilInput = "75"
                vm.updateSimulatedSensors(soilPct = 75.0)
              },
            )
            CompactActionChip(
              label = "Gửi Đất",
              textColor = Color.White,
              borderColor = accentCyan,
              bgColor = accentCyan,
              onClick = {
                val s = soilInput.trim().replace(',', '.').toDoubleOrNull()
                if (s != null) vm.updateSimulatedSensors(soilPct = s.coerceIn(0.0, 100.0))
              },
            )
          }

          Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.SpaceBetween,
            verticalAlignment = Alignment.CenterVertically,
          ) {
            Text(text = "Âm thanh KY-037 (D5)", color = textPrimary, fontSize = 12.sp)
            Row(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
              TierChip(
                label = "Yên tĩnh",
                selected = !effSoundDetected,
                activeColor = accentCyan,
                onClick = { vm.updateSimulatedSensors(soundDetected = false) },
              )
              TierChip(
                label = "Có tiếng động",
                selected = effSoundDetected,
                activeColor = V1Amber,
                onClick = { vm.updateSimulatedSensors(soundDetected = true) },
              )
            }
          }
        }
      }
    }

    // 4. Bottom CTA: "Nói lệnh" (primary) & "Xem thiết bị" (secondary)
    Row(
      modifier = Modifier
        .fillMaxWidth()
        .padding(top = 2.dp),
      horizontalArrangement = Arrangement.spacedBy(10.dp),
    ) {
      Button(
        onClick = onOpenVoiceSheet,
        colors = ButtonDefaults.buttonColors(containerColor = accentCyan),
        shape = RoundedCornerShape(10.dp),
        modifier = Modifier.weight(1f).height(44.dp),
      ) {
        Row(
          verticalAlignment = Alignment.CenterVertically,
          horizontalArrangement = Arrangement.spacedBy(8.dp),
        ) {
          LineIcon("mic", Color.White, 18)
          Text(
            text = "Nói lệnh",
            color = Color.White,
            fontSize = 14.sp,
            fontWeight = FontWeight.Medium,
          )
        }
      }

      Button(
        onClick = onNavigateToDevices,
        colors = ButtonDefaults.buttonColors(containerColor = cardBg, contentColor = textPrimary),
        shape = RoundedCornerShape(10.dp),
        modifier = Modifier
          .weight(1f)
          .height(44.dp)
          .border(1.dp, cardBorder, RoundedCornerShape(10.dp)),
      ) {
        Text(
          text = "Xem thiết bị",
          fontSize = 14.sp,
          fontWeight = FontWeight.Medium,
        )
      }
    }
  }
}
