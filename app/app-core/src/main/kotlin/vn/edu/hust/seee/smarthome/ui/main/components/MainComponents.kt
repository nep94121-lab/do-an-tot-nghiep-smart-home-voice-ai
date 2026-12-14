package vn.edu.hust.seee.smarthome.ui.main.components

import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Switch
import androidx.compose.material3.SwitchDefaults
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import vn.edu.hust.seee.smarthome.ui.main.LineIcon
import vn.edu.hust.seee.smarthome.ui.main.models.CompoundAction
import vn.edu.hust.seee.smarthome.ui.main.models.CompoundCondition
import vn.edu.hust.seee.smarthome.ui.main.models.DEFAULT_DEVICE_CATALOG
import vn.edu.hust.seee.smarthome.ui.main.models.HardwareDevice
import vn.edu.hust.seee.smarthome.ui.main.models.formatDeviceActionLabel

@Composable
fun AccountMenuRow(
  title: String,
  subtitle: String,
  textPrimary: Color,
  textSecondary: Color,
  cardBorder: Color,
  onClick: () -> Unit,
) {
  Row(
    modifier = Modifier
      .fillMaxWidth()
      .clip(RoundedCornerShape(12.dp))
      .background(Color(0xFFF5F7F7))
      .border(1.dp, cardBorder, RoundedCornerShape(12.dp))
      .clickable { onClick() }
      .padding(horizontal = 14.dp, vertical = 12.dp),
    horizontalArrangement = Arrangement.SpaceBetween,
    verticalAlignment = Alignment.CenterVertically,
  ) {
    Column(modifier = Modifier.weight(1f)) {
      Text(
        text = title,
        color = textPrimary,
        fontSize = 14.sp,
        fontWeight = FontWeight.Medium,
      )
      Text(
        text = subtitle,
        color = textSecondary,
        fontSize = 12.sp,
        fontWeight = FontWeight.Normal,
      )
    }
    LineIcon("chevron_right", textSecondary, 16)
  }
}

@Composable
fun DeviceRowCard(
  dev: HardwareDevice,
  isOn: Boolean,
  accentCyan: Color,
  cardBorder: Color,
  textPrimary: Color,
  textSecondary: Color,
  onToggle: (Boolean) -> Unit,
  boardOnline: Boolean = true,
  lastSeenVi: String = "",
  onOfflineTap: () -> Unit = {},
) {
  val offlineRed = Color(0xFFC83E3B)
  val offlineBg = Color(0xFFFEF5F5)
  val offlineBorder = Color(0xFFEBC8C7)
  val rowBg = when {
    !boardOnline -> offlineBg
    isOn -> Color(0xFFF8FCFC)
    else -> Color(0xFFF5F7F7)
  }
  val rowBorder = when {
    !boardOnline -> offlineBorder
    isOn -> Color(0xFFB9DEDB)
    else -> cardBorder
  }
  Row(
    modifier = Modifier
      .fillMaxWidth()
      .clip(RoundedCornerShape(12.dp))
      .background(rowBg)
      .border(1.dp, rowBorder, RoundedCornerShape(12.dp))
      .then(if (!boardOnline) Modifier.clickable { onOfflineTap() } else Modifier)
      .padding(horizontal = 10.dp, vertical = 5.dp),
    horizontalArrangement = Arrangement.SpaceBetween,
    verticalAlignment = Alignment.CenterVertically,
  ) {
    Row(verticalAlignment = Alignment.CenterVertically, modifier = Modifier.weight(1f)) {
      Box(
        modifier = Modifier
          .size(32.dp)
          .clip(RoundedCornerShape(8.dp))
          .background(Color.White)
          .border(1.dp, rowBorder, RoundedCornerShape(8.dp)),
        contentAlignment = Alignment.Center,
      ) {
        LineIcon(dev.icon, if (boardOnline) accentCyan else offlineRed, 16)
      }
      Spacer(modifier = Modifier.width(8.dp))
      Column(modifier = Modifier.weight(1f)) {
        Row(
          verticalAlignment = Alignment.CenterVertically,
          horizontalArrangement = Arrangement.spacedBy(6.dp),
        ) {
          Text(
            text = dev.name,
            color = textPrimary,
            fontSize = 13.sp,
            fontWeight = FontWeight.Medium,
            maxLines = 1,
            overflow = TextOverflow.Ellipsis,
            modifier = Modifier.weight(1f, fill = false),
          )
          if (!boardOnline) {
            Text(
              text = "Mất kết nối",
              color = offlineRed,
              fontSize = 10.sp,
              fontWeight = FontWeight.SemiBold,
              maxLines = 1,
              modifier = Modifier
                .clip(RoundedCornerShape(999.dp))
                .background(Color(0xFFFDECEC))
                .border(1.dp, offlineBorder, RoundedCornerShape(999.dp))
                .padding(horizontal = 6.dp, vertical = 1.dp),
            )
          }
        }
        val pinMeta = dev.gpio.ifBlank {
          DEFAULT_DEVICE_CATALOG.firstOrNull { it.id == dev.serverId }?.gpio.orEmpty()
        }
        val roomMeta = if (dev.serverId == "alarm_siren") "Toàn nhà" else dev.pinInfo
        val statusText = if (isOn) dev.onLabel else dev.offLabel
        Text(
          text = buildString {
            append(roomMeta)
            if (pinMeta.isNotBlank()) {
              append(" · ")
              append(pinMeta)
            }
            append(" · ")
            append(statusText)
          },
          color = textSecondary,
          fontSize = 11.sp,
          fontWeight = FontWeight.Normal,
          maxLines = 2,
          overflow = TextOverflow.Ellipsis,
        )
        val hintMeta = dev.hint.ifBlank {
          DEFAULT_DEVICE_CATALOG.firstOrNull { it.id == dev.serverId }?.hint.orEmpty()
        }
        if (hintMeta.isNotBlank()) {
          Text(
            text = hintMeta,
            color = accentCyan,
            fontSize = 10.sp,
            fontWeight = FontWeight.Medium,
            maxLines = 1,
            overflow = TextOverflow.Ellipsis,
          )
        }
        if (!boardOnline) {
          Text(
            text = "Lần cuối: ${lastSeenVi.ifBlank { "--" }}",
            color = offlineRed,
            fontSize = 10.sp,
            fontWeight = FontWeight.Normal,
            maxLines = 1,
            overflow = TextOverflow.Ellipsis,
          )
        }
      }
    }

    Switch(
      checked = isOn,
      onCheckedChange = { newVal ->
        if (boardOnline) onToggle(newVal) else onOfflineTap()
      },
      enabled = boardOnline,
      modifier = Modifier.height(34.dp),
      colors = SwitchDefaults.colors(
        checkedThumbColor = Color.White,
        checkedTrackColor = accentCyan,
        uncheckedThumbColor = textSecondary,
        uncheckedTrackColor = cardBorder,
        disabledCheckedThumbColor = Color.White.copy(alpha = 0.7f),
        disabledCheckedTrackColor = accentCyan.copy(alpha = 0.35f),
        disabledUncheckedThumbColor = textSecondary.copy(alpha = 0.55f),
        disabledUncheckedTrackColor = cardBorder.copy(alpha = 0.6f),
      ),
    )
  }
}

@Composable
fun BottomTabItem(
  label: String,
  iconKind: String,
  selected: Boolean,
  activeColor: Color,
  onClick: () -> Unit,
  modifier: Modifier = Modifier,
) {
  Column(
    modifier = modifier
      .clip(RoundedCornerShape(12.dp))
      .background(if (selected) Color(0xFFE6F3F2) else Color.Transparent)
      .clickable { onClick() }
      .padding(vertical = 6.dp, horizontal = 4.dp),
    horizontalAlignment = Alignment.CenterHorizontally,
    verticalArrangement = Arrangement.spacedBy(3.dp),
  ) {
    LineIcon(
      kind = iconKind,
      tint = if (selected) activeColor else Color(0xFF687A80),
      sizeDp = 20,
    )
    Text(
      text = label,
      color = if (selected) activeColor else Color(0xFF687A80),
      fontSize = 11.sp,
      fontWeight = FontWeight.Medium,
      maxLines = 1,
    )
  }
}

@Composable
fun TierChip(
  label: String,
  selected: Boolean,
  activeColor: Color,
  onClick: () -> Unit,
  modifier: Modifier = Modifier,
) {
  Box(
    modifier = modifier
      .height(34.dp)
      .clip(RoundedCornerShape(10.dp))
      .background(if (selected) Color(0xFFE6F3F2) else Color(0xFFF5F7F7))
      .border(1.dp, if (selected) activeColor else Color(0xFFE5EBEC), RoundedCornerShape(10.dp))
      .clickable { onClick() }
      .padding(horizontal = 10.dp),
    contentAlignment = Alignment.Center,
  ) {
    Text(
      text = label,
      color = if (selected) activeColor else Color(0xFF687A80),
      fontSize = 12.sp,
      fontWeight = FontWeight.Medium,
      maxLines = 1,
    )
  }
}

@Composable
fun CompactActionChip(
  label: String,
  textColor: Color,
  borderColor: Color,
  bgColor: Color,
  onClick: () -> Unit,
  modifier: Modifier = Modifier,
  enabled: Boolean = true,
) {
  Box(
    modifier = modifier
      .height(30.dp)
      .clip(RoundedCornerShape(8.dp))
      .background(if (enabled) bgColor else Color(0xFFF0F2F2))
      .border(1.dp, if (enabled) borderColor else Color(0xFFDDE3E4), RoundedCornerShape(8.dp))
      .then(if (enabled) Modifier.clickable { onClick() } else Modifier)
      .padding(horizontal = 10.dp),
    contentAlignment = Alignment.Center,
  ) {
    Text(
      text = label,
      color = if (enabled) textColor else Color(0xFF9AA8AC),
      fontSize = 12.sp,
      fontWeight = FontWeight.Medium,
      maxLines = 1,
      overflow = TextOverflow.Ellipsis,
    )
  }
}

@Composable
fun StatusPillBadge(
  label: String,
  textColor: Color,
  bgColor: Color,
  borderColor: Color = Color.Transparent,
  modifier: Modifier = Modifier,
) {
  Text(
    text = label,
    color = textColor,
    fontSize = 10.sp,
    fontWeight = FontWeight.SemiBold,
    maxLines = 1,
    overflow = TextOverflow.Ellipsis,
    modifier = modifier
      .clip(RoundedCornerShape(999.dp))
      .background(bgColor)
      .then(
        if (borderColor != Color.Transparent) {
          Modifier.border(1.dp, borderColor, RoundedCornerShape(999.dp))
        } else {
          Modifier
        }
      )
      .padding(horizontal = 8.dp, vertical = 2.dp),
  )
}

private val WEEKDAY_SHORT_LABELS = mapOf(
  0 to "T2",
  1 to "T3",
  2 to "T4",
  3 to "T5",
  4 to "T6",
  5 to "T7",
  6 to "CN",
)

fun formatWeekdaysShort(weekdays: List<Int>): String {
  val clean = weekdays.filter { it in 0..6 }.distinct().sorted()
  if (clean.isEmpty()) return ""
  return when (clean) {
    listOf(0, 1, 2, 3, 4, 5, 6) -> "Hằng ngày"
    listOf(0, 1, 2, 3, 4) -> "T2–T6"
    listOf(5, 6) -> "Cuối tuần (T7, CN)"
    else -> clean.mapNotNull { WEEKDAY_SHORT_LABELS[it] }.joinToString(", ")
  }
}

fun formatConditionSummaryVi(cond: CompoundCondition): String {
  val src = cond.source.trim().lowercase()
  return when (src) {
    "temp_sensor" -> {
      if (cond.operator.isNotBlank() && cond.value != null) {
        val hyst = cond.hysteresis?.let { " (trễ ${trimNum(it)}°C)" }.orEmpty()
        "Nhiệt độ ${cond.operator} ${trimNum(cond.value)}°C$hyst"
      } else {
        "Nhiệt độ ${cond.state}"
      }
    }
    "humidity_sensor" -> {
      if (cond.operator.isNotBlank() && cond.value != null) {
        val hyst = cond.hysteresis?.let { " (trễ ${trimNum(it)}%)" }.orEmpty()
        "Độ ẩm KK ${cond.operator} ${trimNum(cond.value)}%$hyst"
      } else {
        "Độ ẩm KK ${cond.state}"
      }
    }
    "soil_sensor" -> {
      if (cond.operator.isNotBlank() && cond.value != null) {
        val hyst = cond.hysteresis?.let { " (trễ ${trimNum(it)}%)" }.orEmpty()
        "Độ ẩm đất ${cond.operator} ${trimNum(cond.value)}%$hyst"
      } else {
        "Độ ẩm đất ${cond.state}"
      }
    }
    "sound_sensor" -> {
      val st = cond.state.uppercase()
      "Âm thanh: ${if (st == "LOUD") "Có tiếng động" else "Yên tĩnh"}"
    }
    "house_mode" -> {
      val st = cond.state.uppercase()
      "Chế độ nhà: ${if (st == "AWAY") "Vắng nhà" else "Ở nhà"}"
    }
    "time_window" -> {
      val days = formatWeekdaysShort(cond.weekdays)
      val dayPart = if (days.isNotBlank()) " ($days)" else ""
      "Khung giờ ${cond.startHhmm}–${cond.endHhmm}$dayPart"
    }
    else -> {
      val devName = DEFAULT_DEVICE_CATALOG.firstOrNull { it.id == src }?.name ?: src
      val stLabel = when (cond.state.uppercase()) {
        "OPEN" -> "Mở"
        "CLOSED" -> "Khóa"
        "ON" -> "Bật"
        "OFF" -> "Tắt"
        else -> cond.state
      }
      "$devName = $stLabel"
    }
  }
}

fun formatCompoundActionVi(act: CompoundAction): String {
  val id = act.deviceId.trim().lowercase()
  val normAct = act.action.trim().lowercase()
  return when (id) {
    "all_lights" -> if (normAct == "turn_on" || normAct == "open") "Bật tất cả đèn" else "Tắt tất cả đèn"
    "all_devices" -> if (normAct == "turn_on" || normAct == "open") "Bật tất cả thiết bị" else "Tắt/khóa tất cả thiết bị"
    else -> {
      val devName = DEFAULT_DEVICE_CATALOG.firstOrNull { it.id == id }?.name ?: id
      formatDeviceActionLabel(id, devName, normAct)
    }
  }
}

private fun trimNum(v: Double): String {
  val i = v.toInt()
  return if (v == i.toDouble()) i.toString() else v.toString()
}
