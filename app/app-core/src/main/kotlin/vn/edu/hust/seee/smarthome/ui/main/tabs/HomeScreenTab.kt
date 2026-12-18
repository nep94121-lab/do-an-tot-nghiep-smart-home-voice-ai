package vn.edu.hust.seee.smarthome.ui.main.tabs

import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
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
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableDoubleStateOf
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
import java.util.Locale
import kotlinx.coroutines.delay
import vn.edu.hust.seee.smarthome.ui.main.LineIcon
import vn.edu.hust.seee.smarthome.ui.main.components.HouseModeCard
import vn.edu.hust.seee.smarthome.ui.main.components.formatRemainingTtlVi
import vn.edu.hust.seee.smarthome.ui.main.models.AutomationRuleItem
import vn.edu.hust.seee.smarthome.ui.main.models.BoardHealthState
import vn.edu.hust.seee.smarthome.ui.main.models.ClockScheduleItem
import vn.edu.hust.seee.smarthome.ui.main.models.CompoundRuleItem
import vn.edu.hust.seee.smarthome.ui.main.models.CountdownTimerItem
import vn.edu.hust.seee.smarthome.ui.main.models.CustomSceneItem
import vn.edu.hust.seee.smarthome.ui.main.models.formatDeviceActionLabel
import vn.edu.hust.seee.smarthome.ui.main.models.formatWeekdaysVi

@Composable
fun HomeScreenTab(
  temperature: Double?,
  humidity: Int?,
  soilMoisture: Int?,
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
  boardHealth: BoardHealthState = BoardHealthState(),
  houseMode: String = "HOME",
  onSetHouseMode: (String) -> Unit = {},
  compoundRules: List<CompoundRuleItem> = emptyList(),
  guestExpiresAtEpochSec: Double? = null,
  guestDurationLabel: String = "",
  guestName: String = "",
) {
  var nowEpochSec by remember { mutableDoubleStateOf(System.currentTimeMillis() / 1000.0) }
  LaunchedEffect(isAuthenticated, selectedTier, guestExpiresAtEpochSec) {
    if (isAuthenticated && selectedTier == 3 && guestExpiresAtEpochSec != null && guestExpiresAtEpochSec > 0.0) {
      while (true) {
        nowEpochSec = System.currentTimeMillis() / 1000.0
        delay(1000)
      }
    }
  }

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

    // Badge TTL thực cho phiên Khách (Tier 3)
    if (selectedTier == 3) {
      val ttlText = formatRemainingTtlVi(guestExpiresAtEpochSec, nowEpochSec, guestDurationLabel)
      Row(
        modifier = Modifier
          .fillMaxWidth()
          .clip(RoundedCornerShape(14.dp))
          .background(Color(0xFFE6F3F2))
          .border(1.dp, accentCyan.copy(alpha = 0.45f), RoundedCornerShape(14.dp))
          .padding(horizontal = 12.dp, vertical = 10.dp),
        horizontalArrangement = Arrangement.SpaceBetween,
        verticalAlignment = Alignment.CenterVertically,
      ) {
        Column(modifier = Modifier.weight(1f).padding(end = 8.dp)) {
          Text(
            text = if (guestName.isNotBlank()) "Phiên Khách · $guestName" else "Phiên Khách QR",
            color = textPrimary,
            fontSize = 13.sp,
            fontWeight = FontWeight.SemiBold,
            maxLines = 1,
            overflow = TextOverflow.Ellipsis,
          )
          if (guestDurationLabel.isNotBlank()) {
            Text(
              text = "Gói thời hạn: $guestDurationLabel",
              color = textSecondary,
              fontSize = 11.sp,
            )
          }
        }
        Text(
          text = ttlText,
          color = if (ttlText == "Đã hết hạn") Color(0xFFC83E3B) else accentCyan,
          fontSize = 12.sp,
          fontWeight = FontWeight.SemiBold,
          modifier = Modifier
            .clip(RoundedCornerShape(999.dp))
            .background(cardBg)
            .border(1.dp, cardBorder, RoundedCornerShape(999.dp))
            .padding(horizontal = 10.dp, vertical = 4.dp),
        )
      }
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

    // Card Sức khỏe mạch ESP8266 (board_health)
    val effectiveBoardOnline = boardOnline && boardHealth.online
    val effectiveLastSeen = boardHealth.lastSeenVi.ifBlank { boardLastSeenVi }
    Column(
      modifier = Modifier
        .fillMaxWidth()
        .clip(RoundedCornerShape(16.dp))
        .background(if (effectiveBoardOnline) cardBg else Color(0xFFFEF5F5))
        .border(
          1.dp,
          if (effectiveBoardOnline) cardBorder else Color(0xFFEBC8C7),
          RoundedCornerShape(16.dp),
        )
        .padding(12.dp),
      verticalArrangement = Arrangement.spacedBy(6.dp),
    ) {
      Row(
        modifier = Modifier.fillMaxWidth(),
        horizontalArrangement = Arrangement.SpaceBetween,
        verticalAlignment = Alignment.CenterVertically,
      ) {
        Text(
          text = "Trạng thái mạch (${boardHealth.nodeId})",
          color = textPrimary,
          fontSize = 14.sp,
          fontWeight = FontWeight.SemiBold,
          maxLines = 1,
          overflow = TextOverflow.Ellipsis,
          modifier = Modifier.weight(1f).padding(end = 8.dp),
        )
        Text(
          text = boardHealth.statusVi.ifBlank { if (effectiveBoardOnline) "Đang kết nối" else "Mất kết nối" },
          color = if (effectiveBoardOnline) accentCyan else Color(0xFFC83E3B),
          fontSize = 11.sp,
          fontWeight = FontWeight.SemiBold,
          modifier = Modifier
            .clip(RoundedCornerShape(999.dp))
            .background(if (effectiveBoardOnline) Color(0xFFE6F3F2) else Color(0xFFFDECEC))
            .padding(horizontal = 8.dp, vertical = 3.dp),
        )
      }
      Row(
        modifier = Modifier.fillMaxWidth(),
        horizontalArrangement = Arrangement.SpaceBetween,
      ) {
        Text(
          text = "Wi-Fi: ${boardHealth.wifiRssiDbm?.let { "$it dBm" } ?: "--"}",
          color = textSecondary,
          fontSize = 11.sp,
        )
        Text(
          text = "Đồng bộ lại: ${boardHealth.offlineResyncCount} · Lần cuối: ${effectiveLastSeen.ifBlank { "--" }}",
          color = textSecondary,
          fontSize = 11.sp,
          maxLines = 1,
          overflow = TextOverflow.Ellipsis,
        )
      }
      if (!effectiveBoardOnline) {
        Text(
          text = "Thiết bị khóa an toàn khi mất kết nối: Cửa chính, Còi báo động.",
          color = Color(0xFFC83E3B),
          fontSize = 11.sp,
          fontWeight = FontWeight.Medium,
        )
      }
    }

    // 1. Card "Ngôi nhà" (tổng quan không gian và số thiết bị đang hoạt động)
    val activeDevicesCount = if (visibleDeviceIds.isNotEmpty()) {
      deviceStates.count { (id, on) -> on && id in visibleDeviceIds }
    } else {
      deviceStates.values.count { it }
    }
    val totalDevs = if (visibleDevicesCount > 0) visibleDevicesCount else deviceStates.size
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
        Text(
          text = if (effectiveBoardOnline) "$activeDevicesCount/$totalDevs đang bật" else "Mất kết nối",
          color = if (effectiveBoardOnline) accentCyan else Color(0xFFC83E3B),
          fontSize = 12.sp,
          fontWeight = FontWeight.Medium,
          modifier = Modifier
            .clip(RoundedCornerShape(999.dp))
            .background(if (effectiveBoardOnline) Color(0xFFE6F3F2) else Color(0xFFFDECEC))
            .padding(horizontal = 10.dp, vertical = 3.dp),
        )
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
          add("Phòng khách" to (deviceStates["living_room_light"] == true || deviceStates["speaker_amp"] == true))
          add("Phòng ngủ" to (deviceStates["bedroom_light"] == true))
          if (selectedTier == 1) {
            add("Lối vào" to (deviceStates["main_door"] == true))
            add("Toàn nhà" to (deviceStates["alarm_siren"] == true))
          }
          if (selectedTier <= 2) {
            add("Sân vườn" to (deviceStates["garden_pump"] == true))
          }
        }
        roomChips.chunked(2).forEach { pair ->
          Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.spacedBy(6.dp),
          ) {
            pair.forEach { (roomName, isActive) ->
              Column(
                modifier = Modifier
                  .weight(1f)
                  .clip(RoundedCornerShape(10.dp))
                  .background(if (isActive) Color(0xFFE6F3F2) else cardBg)
                  .border(1.dp, if (isActive) accentCyan else cardBorder, RoundedCornerShape(10.dp))
                  .padding(horizontal = 8.dp, vertical = 8.dp),
                horizontalAlignment = Alignment.CenterHorizontally,
                verticalArrangement = Arrangement.spacedBy(2.dp),
              ) {
                Text(
                  text = roomName,
                  color = textPrimary,
                  fontSize = 12.sp,
                  fontWeight = FontWeight.Medium,
                  maxLines = 1,
                  overflow = TextOverflow.Ellipsis,
                )
                Text(
                  text = if (isActive) "Đang bật" else "Đang nghỉ",
                  color = if (isActive) accentCyan else textSecondary,
                  fontSize = 11.sp,
                  fontWeight = FontWeight.SemiBold,
                )
              }
            }
            if (pair.size == 1) {
              Spacer(modifier = Modifier.weight(1f))
            }
          }
        }
      }
    }

    // 2. Card "Cảm biến" 2x2 grid (hiển thị "--" khi chưa có dữ liệu thật từ server)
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
            text = temperature?.let { "${String.format(Locale.US, "%.1f", it)}°C" } ?: "--",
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
            text = humidity?.let { "$it%" } ?: "--",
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
            text = soilMoisture?.let { "$it%" } ?: "--",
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
            text = if (soundDetected) "Có tiếng động" else "Yên tĩnh",
            color = if (soundDetected) accentCyan else textPrimary,
            fontSize = 16.sp,
            fontWeight = FontWeight.SemiBold,
            maxLines = 1,
            overflow = TextOverflow.Ellipsis,
          )
          Text(text = "D5 · $soundEventCount sự kiện", color = textSecondary, fontSize = 11.sp)
        }
      }
    }

    // 3. Card "Trạng thái an toàn": chỉ hiển thị cho Chủ nhà (Cấp 1)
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
          Text(text = "Cửa chính (Lối vào)", color = textPrimary, fontSize = 14.sp)
          Text(
            text = if (deviceStates["main_door"] == true) "Đang mở" else "Đang khóa",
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
          Text(text = "Còi báo động (Toàn nhà)", color = textPrimary, fontSize = 14.sp)
          Text(
            text = if (deviceStates["alarm_siren"] == true) "Đang bật" else "Đang tắt",
            color = textPrimary,
            fontSize = 14.sp,
            fontWeight = FontWeight.SemiBold,
          )
        }
      }
    }

    // 3b. Card ngữ cảnh nhanh (Multi-step scenes)
    val enabledScenes = customScenes.filter { it.enabled }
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
            .padding(horizontal = 8.dp, vertical = 4.dp),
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
              onClick = { onRunScene(scene) },
              colors = ButtonDefaults.buttonColors(containerColor = accentCyan),
              shape = RoundedCornerShape(8.dp),
              contentPadding = PaddingValues(horizontal = 14.dp, vertical = 6.dp),
              modifier = Modifier.heightIn(min = 38.dp),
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

    // Card lịch & tự động hóa sắp tới
    val activeSchedules = clockSchedules.filter { it.enabled }
    val activeRules = automationRules.filter { it.enabled }
    val activeCompound = compoundRules.filter { it.enabled }
    if (activeTimers.isNotEmpty() || activeSchedules.isNotEmpty() || activeRules.isNotEmpty() || activeCompound.isNotEmpty()) {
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
              .padding(horizontal = 8.dp, vertical = 4.dp),
          )
        }
        activeTimers.forEach { t ->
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
              modifier = Modifier.weight(1f).padding(end = 8.dp),
              maxLines = 1,
              overflow = TextOverflow.Ellipsis,
            )
            Text(
              text = "Còn ${t.remainingLabel.ifBlank { "${t.remainingSeconds} giây" }}",
              color = accentCyan,
              fontSize = 12.sp,
              fontWeight = FontWeight.Medium,
            )
          }
        }
        activeSchedules.take(3).forEach { sc ->
          val modeLabel = when (sc.scheduleType) {
            "daily" -> "Hằng ngày"
            "weekly" -> sc.weekdaysLabel.ifBlank { formatWeekdaysVi(sc.weekdays).ifBlank { "Hằng tuần" } }
            else -> "Một lần"
          }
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
              modifier = Modifier.weight(1f).padding(end = 8.dp),
              maxLines = 1,
              overflow = TextOverflow.Ellipsis,
            )
            Text(
              text = modeLabel,
              color = textSecondary,
              fontSize = 11.sp,
              fontWeight = FontWeight.Medium,
              maxLines = 1,
            )
          }
        }
        if (activeRules.isNotEmpty() || activeCompound.isNotEmpty()) {
          Text(
            text = "${activeRules.size} luật thiết bị · ${activeCompound.size} lệnh liên kết phức hợp đang bật",
            color = textSecondary,
            fontSize = 12.sp,
          )
        }
      }
    }

    // 4. Bottom CTA: "Nói lệnh" & "Xem thiết bị"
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
        modifier = Modifier.weight(1f).heightIn(min = 46.dp),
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
          .heightIn(min = 46.dp)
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
