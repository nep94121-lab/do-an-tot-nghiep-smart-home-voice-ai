package vn.edu.hust.seee.smarthome.ui.main.tabs

import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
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
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import vn.edu.hust.seee.smarthome.ui.main.components.DeviceRowCard
import vn.edu.hust.seee.smarthome.ui.main.components.TierChip
import vn.edu.hust.seee.smarthome.ui.main.models.CountdownTimerItem
import vn.edu.hust.seee.smarthome.ui.main.models.HardwareDevice

@Composable
fun DevicesScreenTab(
  devices: List<HardwareDevice>,
  deviceStates: Map<String, Boolean>,
  selectedRoomFilter: String,
  onSelectRoomFilter: (String) -> Unit,
  onToggleDevice: (HardwareDevice, Boolean) -> Unit,
  activeTimers: List<CountdownTimerItem>,
  onCreateTimerShortcut: () -> Unit,
  onCreateSchedule: (HardwareDevice, Boolean, Int) -> Unit = { _, _, _ -> },
  accentCyan: Color,
  cardBg: Color,
  cardBorder: Color,
  bgDark: Color,
  textPrimary: Color,
  textSecondary: Color,
  modifier: Modifier = Modifier,
) {
  var showScheduleForm by remember { mutableStateOf(false) }
  var scheduleDeviceIdx by remember { mutableStateOf(0) }
  var scheduleTargetOn by remember { mutableStateOf(true) }
  var scheduleDelaySec by remember { mutableStateOf(15) }

  Column(
    modifier = modifier.fillMaxWidth(),
    verticalArrangement = Arrangement.spacedBy(8.dp),
  ) {
    // 1. Device list card with room filters
    Column(
      modifier = Modifier
        .fillMaxWidth()
        .clip(RoundedCornerShape(16.dp))
        .background(cardBg)
        .border(1.dp, cardBorder, RoundedCornerShape(16.dp))
        .padding(10.dp),
      verticalArrangement = Arrangement.spacedBy(5.dp),
    ) {
      Row(
        modifier = Modifier
          .fillMaxWidth()
          .horizontalScroll(rememberScrollState()),
        horizontalArrangement = Arrangement.spacedBy(8.dp),
      ) {
        listOf("Tất cả", "Phòng khách", "Phòng ngủ", "Lối vào", "Sân vườn").forEach { room ->
          TierChip(
            label = room,
            selected = selectedRoomFilter == room,
            activeColor = accentCyan,
            onClick = { onSelectRoomFilter(room) },
            modifier = Modifier.padding(end = 2.dp),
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
        DeviceRowCard(
          dev = dev,
          isOn = isOn,
          accentCyan = accentCyan,
          cardBorder = cardBorder,
          textPrimary = textPrimary,
          textSecondary = textSecondary,
          onToggle = { newValue -> onToggleDevice(dev, newValue) },
        )
      }
    }

    // 2. Schedule Card (`P0-01` & Row 22: opens form instead of toggling living_room_light immediately)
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
          text = "Lịch",
          color = textPrimary,
          fontSize = 16.sp,
          fontWeight = FontWeight.Medium,
        )
        Text(
          text = "Tạo lịch",
          color = accentCyan,
          fontSize = 13.sp,
          fontWeight = FontWeight.Medium,
          modifier = Modifier
            .clip(RoundedCornerShape(8.dp))
            .semantics { contentDescription = "Tạo hẹn giờ" }
            .clickable {
              showScheduleForm = !showScheduleForm
              onCreateTimerShortcut()
            }
            .padding(horizontal = 6.dp, vertical = 4.dp),
        )
      }

      if (showScheduleForm && devices.isNotEmpty()) {
        val chosenDev = devices[scheduleDeviceIdx.coerceIn(0, devices.lastIndex)]
        Column(
          modifier = Modifier
            .fillMaxWidth()
            .clip(RoundedCornerShape(12.dp))
            .background(bgDark)
            .border(1.dp, cardBorder, RoundedCornerShape(12.dp))
            .padding(10.dp),
          verticalArrangement = Arrangement.spacedBy(8.dp),
        ) {
          Text(
            text = "Tạo hẹn giờ thiết bị",
            color = textPrimary,
            fontSize = 13.sp,
            fontWeight = FontWeight.SemiBold,
          )
          Row(
            modifier = Modifier
              .fillMaxWidth()
              .horizontalScroll(rememberScrollState()),
            horizontalArrangement = Arrangement.spacedBy(6.dp),
          ) {
            devices.forEachIndexed { idx, d ->
              TierChip(
                label = d.name,
                selected = scheduleDeviceIdx == idx,
                activeColor = accentCyan,
                onClick = { scheduleDeviceIdx = idx },
              )
            }
          }
          Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.spacedBy(6.dp),
          ) {
            TierChip(
              label = if (chosenDev.serverId == "main_door") "Mở cửa" else "Bật",
              selected = scheduleTargetOn,
              activeColor = accentCyan,
              onClick = { scheduleTargetOn = true },
            )
            TierChip(
              label = if (chosenDev.serverId == "main_door") "Khóa cửa" else "Tắt",
              selected = !scheduleTargetOn,
              activeColor = accentCyan,
              onClick = { scheduleTargetOn = false },
            )
            listOf(15 to "15 giây", 30 to "30 giây", 60 to "1 phút").forEach { (sec, lbl) ->
              TierChip(
                label = lbl,
                selected = scheduleDelaySec == sec,
                activeColor = accentCyan,
                onClick = { scheduleDelaySec = sec },
              )
            }
          }
          Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.spacedBy(8.dp),
          ) {
            Button(
              onClick = {
                onCreateSchedule(chosenDev, scheduleTargetOn, scheduleDelaySec)
                showScheduleForm = false
              },
              colors = ButtonDefaults.buttonColors(containerColor = accentCyan),
              shape = RoundedCornerShape(8.dp),
              modifier = Modifier.weight(1f).height(38.dp),
            ) {
              Text("Lưu lịch", color = Color.White, fontSize = 13.sp, fontWeight = FontWeight.Medium)
            }
            Button(
              onClick = { showScheduleForm = false },
              colors = ButtonDefaults.buttonColors(containerColor = cardBg, contentColor = textPrimary),
              shape = RoundedCornerShape(8.dp),
              modifier = Modifier
                .weight(1f)
                .height(38.dp)
                .border(1.dp, cardBorder, RoundedCornerShape(8.dp)),
            ) {
              Text("Hủy", color = textPrimary, fontSize = 13.sp, fontWeight = FontWeight.Medium)
            }
          }
        }
      }

      if (activeTimers.isEmpty()) {
        Text(
          text = "Chưa có lịch",
          color = textSecondary,
          fontSize = 13.sp,
          fontWeight = FontWeight.Normal,
        )
      } else {
        activeTimers.forEach { t ->
          Row(
            modifier = Modifier
              .fillMaxWidth()
              .clip(RoundedCornerShape(12.dp))
              .background(bgDark)
              .border(1.dp, cardBorder, RoundedCornerShape(12.dp))
              .padding(horizontal = 12.dp, vertical = 10.dp),
            horizontalArrangement = Arrangement.SpaceBetween,
            verticalAlignment = Alignment.CenterVertically,
          ) {
            Text(
              text = "${if (t.targetStateOn) "Bật" else "Tắt"} ${t.deviceName}",
              color = textPrimary,
              fontSize = 13.sp,
              fontWeight = FontWeight.Normal,
            )
            Text(
              text = "Còn ${t.remainingSeconds} giây",
              color = textSecondary,
              fontSize = 12.sp,
              fontWeight = FontWeight.Medium,
            )
          }
        }
      }
    }
  }
}
