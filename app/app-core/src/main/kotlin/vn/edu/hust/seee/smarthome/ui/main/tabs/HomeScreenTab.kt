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
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableDoubleStateOf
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
import java.util.Locale
import kotlin.math.roundToInt
import kotlinx.coroutines.delay
import vn.edu.hust.seee.smarthome.ui.main.LineIcon
import vn.edu.hust.seee.smarthome.ui.main.components.AwayPolicyConfigDialog
import vn.edu.hust.seee.smarthome.ui.main.components.DeviceRowCard
import vn.edu.hust.seee.smarthome.ui.main.components.HouseModeCard
import vn.edu.hust.seee.smarthome.ui.main.components.IsolatedCommandInputRow
import vn.edu.hust.seee.smarthome.ui.main.components.PendingConfirmationBanner
import vn.edu.hust.seee.smarthome.ui.main.components.TierChip
import vn.edu.hust.seee.smarthome.ui.main.components.formatRemainingTtlVi
import vn.edu.hust.seee.smarthome.ui.main.models.AwayPolicyConfig
import vn.edu.hust.seee.smarthome.ui.main.models.HardwareDevice
import vn.edu.hust.seee.smarthome.ui.main.models.PendingAutomationConfirmation

@Composable
fun HomeScreenTab(
  temperature: Double?,
  humidity: Int?,
  soilMoisture: Int?,
  soundDetected: Boolean,
  soundEventCount: Int,
  isAuthenticated: Boolean,
  selectedTier: Int,
  devices: List<HardwareDevice>,
  deviceStates: Map<String, Boolean>,
  selectedRoomFilter: String,
  onSelectRoomFilter: (String) -> Unit,
  onToggleDevice: (HardwareDevice, Boolean) -> Unit,
  accentCyan: Color,
  cardBg: Color,
  cardBorder: Color,
  bgDark: Color,
  textPrimary: Color,
  textSecondary: Color,
  onOpenVoiceSheet: () -> Unit,
  onNavigateToAuth: () -> Unit = {},
  onNavigateToQr: () -> Unit = {},
  modifier: Modifier = Modifier,
  boardOnline: Boolean = true,
  boardLastSeenVi: String = "",
  deviceBoardOnline: Map<String, Boolean> = emptyMap(),
  deviceLastSeenVi: Map<String, String> = emptyMap(),
  offlineLockedDevices: List<String> = listOf("main_door", "alarm_siren"),
  onDeviceOfflineTap: (HardwareDevice) -> Unit = {},
  accentRed: Color = Color(0xFFC83E3B),
  houseMode: String = "HOME",
  onSetHouseMode: (String) -> Unit = {},
  isListeningMic: Boolean = false,
  micRmsLevel: Float = 0f,
  micErrorState: Boolean = false,
  echoGuardActive: Boolean = false,
  hasVoiceCommandResult: Boolean = false,
  lastSpokenText: String = "",
  speakerReply: String = "",
  ttsEnabled: Boolean = true,
  onTtsToggle: (Boolean) -> Unit = {},
  onMicButtonClick: () -> Unit = {},
  onSendVoiceCommand: (String) -> Unit = {},
  pendingConfirmation: PendingAutomationConfirmation? = null,
  onConfirmPendingAutomation: (pendingId: String, confirmed: Boolean) -> Unit = { _, _ -> },
  guestExpiresAtEpochSec: Double? = null,
  guestDurationLabel: String = "",
  guestName: String = "",
  awayPolicy: AwayPolicyConfig = AwayPolicyConfig(),
  onSaveAwayPolicy: (AwayPolicyConfig) -> Unit = {},
  onOpen3dViewer: () -> Unit = {},
) {
  var showAwayConfigDialog by remember { mutableStateOf(false) }
  val isGuestLockedByAway = selectedTier == 3 && houseMode.equals("AWAY", true) && awayPolicy.lockGuestTier3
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
            colors = ButtonDefaults.buttonColors(containerColor = accentCyan, contentColor = Color.White),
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
          .padding(horizontal = 12.dp, vertical = 9.dp),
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
          color = if (ttlText == "Đã hết hạn") accentRed else accentCyan,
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

    // Banner xác nhận 2 bước nếu có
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

    // Khối 1: Card "Trợ lý giọng nói" (ngay trên đầu)
    val listeningGreen = Color(0xFF15803D)
    val echoAmber = Color(0xFF9D6825)
    val normalizedRms = micRmsLevel.coerceIn(0f, 1f)
    Column(
      modifier = Modifier
        .fillMaxWidth()
        .clip(RoundedCornerShape(16.dp))
        .background(cardBg)
        .border(1.dp, cardBorder, RoundedCornerShape(16.dp))
        .padding(12.dp),
      verticalArrangement = Arrangement.spacedBy(10.dp),
    ) {
      Row(
        modifier = Modifier.fillMaxWidth(),
        horizontalArrangement = Arrangement.SpaceBetween,
        verticalAlignment = Alignment.CenterVertically,
      ) {
        Text(
          text = "Trợ lý giọng nói",
          color = textPrimary,
          fontSize = 15.sp,
          fontWeight = FontWeight.SemiBold,
          maxLines = 1,
          overflow = TextOverflow.Ellipsis,
          modifier = Modifier.weight(1f).padding(end = 8.dp),
        )
        Row(
          verticalAlignment = Alignment.CenterVertically,
          horizontalArrangement = Arrangement.spacedBy(6.dp),
        ) {
          Text(
            text = if (ttsEnabled) "Aoede bật" else "Aoede tắt",
            color = if (ttsEnabled) accentCyan else textSecondary,
            fontSize = 11.sp,
            fontWeight = FontWeight.SemiBold,
            maxLines = 1,
            modifier = Modifier
              .clip(RoundedCornerShape(999.dp))
              .background(if (ttsEnabled) Color(0xFFE6F3F2) else bgDark)
              .border(1.dp, if (ttsEnabled) accentCyan else cardBorder, RoundedCornerShape(999.dp))
              .clickable { onTtsToggle(!ttsEnabled) }
              .padding(horizontal = 9.dp, vertical = 4.dp),
          )
          Text(
            text = "Mở rộng",
            color = accentCyan,
            fontSize = 12.sp,
            fontWeight = FontWeight.Medium,
            maxLines = 1,
            modifier = Modifier
              .clip(RoundedCornerShape(8.dp))
              .clickable { onOpenVoiceSheet() }
              .padding(horizontal = 6.dp, vertical = 4.dp),
          )
        }
      }

      Button(
        onClick = onMicButtonClick,
        colors = ButtonDefaults.buttonColors(
          containerColor = if (isListeningMic) listeningGreen else accentCyan,
          contentColor = Color.White,
        ),
        shape = RoundedCornerShape(12.dp),
        contentPadding = PaddingValues(horizontal = 16.dp, vertical = 12.dp),
        modifier = Modifier.fillMaxWidth().heightIn(min = 48.dp),
      ) {
        Row(
          verticalAlignment = Alignment.CenterVertically,
          horizontalArrangement = Arrangement.spacedBy(8.dp),
        ) {
          LineIcon("mic", Color.White, 18)
          Text(
            text = when {
              isListeningMic -> "Dừng và gửi"
              micErrorState -> "Thử lại thu âm"
              else -> "Bắt đầu nói"
            },
            color = Color.White,
            fontSize = 14.sp,
            fontWeight = FontWeight.SemiBold,
          )
        }
      }

      if (isListeningMic || echoGuardActive) {
        Column(
          modifier = Modifier
            .fillMaxWidth()
            .clip(RoundedCornerShape(10.dp))
            .background(if (echoGuardActive) Color(0xFFF6EFE4) else bgDark)
            .border(
              1.dp,
              if (echoGuardActive) echoAmber.copy(alpha = 0.5f) else listeningGreen.copy(alpha = 0.45f),
              RoundedCornerShape(10.dp),
            )
            .padding(horizontal = 10.dp, vertical = 8.dp),
          verticalArrangement = Arrangement.spacedBy(6.dp),
        ) {
          Row(
            modifier = Modifier.fillMaxWidth(),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.SpaceBetween,
          ) {
            Row(
              verticalAlignment = Alignment.CenterVertically,
              horizontalArrangement = Arrangement.spacedBy(6.dp),
              modifier = Modifier.weight(1f).padding(end = 8.dp),
            ) {
              Box(
                modifier = Modifier
                  .size(8.dp)
                  .clip(CircleShape)
                  .background(if (echoGuardActive) echoAmber else listeningGreen),
              )
              Text(
                text = if (echoGuardActive) "Echo Guard đang chống vọng" else "Đang thu âm...",
                color = if (echoGuardActive) echoAmber else listeningGreen,
                fontSize = 12.sp,
                fontWeight = FontWeight.SemiBold,
                maxLines = 1,
                overflow = TextOverflow.Ellipsis,
              )
            }
            Text(
              text = "${(normalizedRms * 100f).roundToInt()}%",
              color = textPrimary,
              fontSize = 12.sp,
              fontWeight = FontWeight.Medium,
            )
          }
          Box(
            modifier = Modifier
              .fillMaxWidth()
              .height(6.dp)
              .clip(RoundedCornerShape(999.dp))
              .background(cardBorder),
          ) {
            Box(
              modifier = Modifier
                .fillMaxWidth(
                  if (isListeningMic) normalizedRms.coerceAtLeast(0.04f) else normalizedRms,
                )
                .fillMaxHeight()
                .clip(RoundedCornerShape(999.dp))
                .background(if (echoGuardActive) echoAmber else listeningGreen),
            )
          }
        }
      }

      IsolatedCommandInputRow(
        onSend = onSendVoiceCommand,
        accentCyan = accentCyan,
        cardBg = cardBg,
        cardBorder = cardBorder,
        textPrimary = textPrimary,
        textSecondary = textSecondary,
        placeholder = "Nhập lệnh nhanh...",
      )

      val showVoiceResult = hasVoiceCommandResult || (speakerReply.isNotBlank() && speakerReply != "Chưa có lệnh")
      if (showVoiceResult) {
        Column(
          modifier = Modifier
            .fillMaxWidth()
            .clip(RoundedCornerShape(10.dp))
            .background(bgDark)
            .border(1.dp, cardBorder, RoundedCornerShape(10.dp))
            .padding(horizontal = 10.dp, vertical = 8.dp),
          verticalArrangement = Arrangement.spacedBy(3.dp),
        ) {
          if (lastSpokenText.isNotBlank()) {
            Text(
              text = "Bạn nói: $lastSpokenText",
              color = textSecondary,
              fontSize = 12.sp,
              maxLines = 2,
              overflow = TextOverflow.Ellipsis,
            )
          }
          if (speakerReply.isNotBlank()) {
            Text(
              text = "Trợ lý: $speakerReply",
              color = textPrimary,
              fontSize = 12.sp,
              fontWeight = FontWeight.Medium,
              maxLines = 3,
              overflow = TextOverflow.Ellipsis,
            )
          }
        }
      }
    }

    // Khối 2: Chế độ nhà HOME / AWAY
    HouseModeCard(
      houseMode = houseMode,
      canEdit = selectedTier in 1..2,
      accentCyan = accentCyan,
      cardBg = cardBg,
      cardBorder = cardBorder,
      textPrimary = textPrimary,
      textSecondary = textSecondary,
      onSetHouseMode = onSetHouseMode,
      awayPolicy = awayPolicy,
      showConfigButton = (selectedTier == 1 && houseMode.equals("AWAY", ignoreCase = true)),
      onOpenAwayConfig = { showAwayConfigDialog = true },
      isGuestLockedByAway = isGuestLockedByAway,
    )

    // Khối 3: Card "Thiết bị"
    val activeDevicesCount = devices.count { deviceStates[it.serverId] == true }
    val totalDevs = devices.size
    val availableRooms = remember(devices) {
      listOf("Tất cả") + devices.map { it.pinInfo }.distinct()
    }
    val effectiveRoomFilter = if (selectedRoomFilter in availableRooms) selectedRoomFilter else "Tất cả"
    val filteredDevices = if (effectiveRoomFilter == "Tất cả") {
      devices
    } else {
      devices.filter { it.pinInfo == effectiveRoomFilter }
    }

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
          text = "Thiết bị",
          color = textPrimary,
          fontSize = 15.sp,
          fontWeight = FontWeight.SemiBold,
        )
        Row(
          verticalAlignment = Alignment.CenterVertically,
          horizontalArrangement = Arrangement.spacedBy(6.dp),
        ) {
          Box(
            modifier = Modifier
              .clip(RoundedCornerShape(999.dp))
              .background(Color(0xFFE6F3F2))
              .border(1.dp, accentCyan.copy(alpha = 0.4f), RoundedCornerShape(999.dp))
              .clickable { onOpen3dViewer() }
              .padding(horizontal = 10.dp, vertical = 3.dp),
          ) {
            Text(
              text = "Xem 3D",
              color = accentCyan,
              fontSize = 11.sp,
              fontWeight = FontWeight.SemiBold,
            )
          }
          Text(
            text = "$activeDevicesCount/$totalDevs đang bật",
            color = if (boardOnline) accentCyan else accentRed,
            fontSize = 12.sp,
            fontWeight = FontWeight.Medium,
            modifier = Modifier
              .clip(RoundedCornerShape(999.dp))
              .background(if (boardOnline) Color(0xFFE6F3F2) else Color(0xFFFDECEC))
              .padding(horizontal = 10.dp, vertical = 3.dp),
          )
        }
      }

      Row(
        modifier = Modifier
          .fillMaxWidth()
          .horizontalScroll(rememberScrollState()),
        horizontalArrangement = Arrangement.spacedBy(8.dp),
      ) {
        availableRooms.forEach { room ->
          TierChip(
            label = room,
            selected = effectiveRoomFilter == room,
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
          awayLocked = isGuestLockedByAway && devOnline,
          lastSeenVi = devLastSeen,
          onOfflineTap = { onDeviceOfflineTap(dev) },
        )
      }
    }

    // Khối 4: Card "Cảm biến môi trường" 2x2 grid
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

    LaunchedEffect(houseMode) {
      if (!houseMode.equals("AWAY", ignoreCase = true) && showAwayConfigDialog) {
        showAwayConfigDialog = false
      }
    }

    if (showAwayConfigDialog && houseMode.equals("AWAY", ignoreCase = true)) {
      AwayPolicyConfigDialog(
        currentPolicy = awayPolicy,
        devices = devices,
        accentCyan = accentCyan,
        cardBg = cardBg,
        cardBorder = cardBorder,
        textPrimary = textPrimary,
        textSecondary = textSecondary,
        onDismiss = { showAwayConfigDialog = false },
        onSave = { next ->
          showAwayConfigDialog = false
          onSaveAwayPolicy(next)
        },
      )
    }
  }
}
