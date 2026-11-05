package vn.edu.hust.seee.smarthome.ui.main.tabs

import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.geometry.CornerRadius
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import java.util.Locale
import vn.edu.hust.seee.smarthome.ui.main.LineIcon
import vn.edu.hust.seee.smarthome.ui.main.models.CountdownTimerItem

@Composable
fun HomeScreenTab(
  temperature: Double,
  soilMoisture: Int,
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
  modifier: Modifier = Modifier,
) {
  Column(
    modifier = modifier.fillMaxWidth(),
    verticalArrangement = Arrangement.spacedBy(10.dp),
  ) {
    // 1. Card "Ngôi nhà" (badge "Toàn cảnh", placeholder 3D ~16:9)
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
          text = "Toàn cảnh",
          color = textSecondary,
          fontSize = 12.sp,
          fontWeight = FontWeight.Medium,
          modifier = Modifier
            .clip(RoundedCornerShape(999.dp))
            .border(1.dp, cardBorder, RoundedCornerShape(999.dp))
            .padding(horizontal = 8.dp, vertical = 3.dp),
        )
      }

      val livingOn = deviceStates["living_room_light"] == true
      val bedOn = deviceStates["bedroom_light"] == true
      val doorOpen = deviceStates["main_door"] == true
      val gardenOn = deviceStates["garden_pump"] == true
      val activeCount = deviceStates.values.count { it }

      Box(
        modifier = Modifier
          .fillMaxWidth()
          .height(104.dp)
          .clip(RoundedCornerShape(12.dp))
          .background(Color(0xFFF0F7F7))
          .border(1.dp, Color(0xFFB9CCCE), RoundedCornerShape(12.dp))
          .semantics { contentDescription = "Mô hình 3D Toàn cảnh Ngôi nhà ($activeCount/7 thiết bị đang bật)" },
      ) {
        Canvas(modifier = Modifier.fillMaxSize()) {
          val w = size.width
          val h = size.height
          // Isometric 3D house roof & rooms
          val roof = Path().apply {
            moveTo(w * 0.16f, h * 0.40f)
            lineTo(w * 0.50f, h * 0.12f)
            lineTo(w * 0.84f, h * 0.40f)
            close()
          }
          drawPath(roof, color = Color(0xFFD6E8E8))
          drawPath(roof, color = accentCyan, style = Stroke(width = 3f))

          // Living room (left wing)
          drawRoundRect(
            color = if (livingOn) Color(0xFFFFF3C4) else Color(0xFFE4EFEF),
            topLeft = Offset(w * 0.20f, h * 0.40f),
            size = Size(w * 0.28f, h * 0.44f),
            cornerRadius = CornerRadius(8f, 8f),
          )
          drawRoundRect(
            color = accentCyan,
            topLeft = Offset(w * 0.20f, h * 0.40f),
            size = Size(w * 0.28f, h * 0.44f),
            cornerRadius = CornerRadius(8f, 8f),
            style = Stroke(width = 2.5f),
          )

          // Bedroom (right wing)
          drawRoundRect(
            color = if (bedOn) Color(0xFFFFF3C4) else Color(0xFFE4EFEF),
            topLeft = Offset(w * 0.52f, h * 0.40f),
            size = Size(w * 0.28f, h * 0.44f),
            cornerRadius = CornerRadius(8f, 8f),
          )
          drawRoundRect(
            color = accentCyan,
            topLeft = Offset(w * 0.52f, h * 0.40f),
            size = Size(w * 0.28f, h * 0.44f),
            cornerRadius = CornerRadius(8f, 8f),
            style = Stroke(width = 2.5f),
          )

          // Main door
          drawRoundRect(
            color = if (doorOpen) Color(0xFF1F7A4C) else Color(0xFF163038),
            topLeft = Offset(w * 0.46f, h * 0.58f),
            size = Size(w * 0.08f, h * 0.26f),
            cornerRadius = CornerRadius(4f, 4f),
          )

          // Garden zone indicator
          drawCircle(
            color = if (gardenOn) Color(0xFF0A7D8C) else Color(0xFF9EB5B8),
            radius = 10f,
            center = Offset(w * 0.88f, h * 0.72f),
          )
        }
        Row(
          modifier = Modifier
            .align(Alignment.BottomCenter)
            .fillMaxWidth()
            .padding(horizontal = 10.dp, vertical = 4.dp),
          horizontalArrangement = Arrangement.SpaceBetween,
        ) {
          Text(
            text = "P.Khách: ${if (livingOn) "Sáng" else "Tắt"} · P.Ngủ: ${if (bedOn) "Sáng" else "Tắt"}",
            color = textPrimary,
            fontSize = 11.sp,
            fontWeight = FontWeight.Medium,
          )
          Text(
            text = "$activeCount/7 thiết bị bật",
            color = accentCyan,
            fontSize = 11.sp,
            fontWeight = FontWeight.SemiBold,
          )
        }
      }
    }

    // 2. Card "Cảm biến" 2-ô grid: Nhiệt độ & Độ ẩm đất (không có ô thứ 3)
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
        text = "Cảm biến",
        color = textPrimary,
        fontSize = 15.sp,
        fontWeight = FontWeight.SemiBold,
      )

      Row(
        modifier = Modifier.fillMaxWidth(),
        horizontalArrangement = Arrangement.spacedBy(10.dp),
      ) {
        // Ô 1: Nhiệt độ
        Column(
          modifier = Modifier
            .weight(1f)
            .clip(RoundedCornerShape(12.dp))
            .background(cardBg)
            .border(1.dp, cardBorder, RoundedCornerShape(12.dp))
            .padding(10.dp),
          verticalArrangement = Arrangement.spacedBy(2.dp),
        ) {
          Text(
            text = "Nhiệt độ",
            color = textSecondary,
            fontSize = 12.sp,
          )
          Text(
            text = "${String.format(Locale.US, "%.1f", temperature)}°C",
            color = textPrimary,
            fontSize = 18.sp,
            fontWeight = FontWeight.SemiBold,
          )
          Text(
            text = "Trong nhà",
            color = textSecondary,
            fontSize = 11.sp,
          )
        }

        // Ô 2: Độ ẩm đất
        Column(
          modifier = Modifier
            .weight(1f)
            .clip(RoundedCornerShape(12.dp))
            .background(cardBg)
            .border(1.dp, cardBorder, RoundedCornerShape(12.dp))
            .padding(10.dp),
          verticalArrangement = Arrangement.spacedBy(2.dp),
        ) {
          Text(
            text = "Độ ẩm đất",
            color = textSecondary,
            fontSize = 12.sp,
          )
          Text(
            text = "$soilMoisture%",
            color = textPrimary,
            fontSize = 18.sp,
            fontWeight = FontWeight.SemiBold,
          )
          Text(
            text = "Sân vườn",
            color = textSecondary,
            fontSize = 11.sp,
          )
        }
      }
    }

    // 3. Card "Trạng thái an toàn": Cửa chính & Còi báo động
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
        Text(
          text = "Cửa chính",
          color = textPrimary,
          fontSize = 14.sp,
        )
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
        Text(
          text = "Còi báo động",
          color = textPrimary,
          fontSize = 14.sp,
        )
        Text(
          text = if (deviceStates["alarm_siren"] == true) "Đang bật" else "Tắt",
          color = textPrimary,
          fontSize = 14.sp,
          fontWeight = FontWeight.SemiBold,
        )
      }
    }

    // Card lịch sắp tới (nếu có)
    if (activeTimers.isNotEmpty()) {
      Column(
        modifier = Modifier
          .fillMaxWidth()
          .clip(RoundedCornerShape(16.dp))
        .background(cardBg)
        .border(1.dp, cardBorder, RoundedCornerShape(16.dp))
        .padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(8.dp),
      ) {
        Text(
          text = "Lịch",
          color = textPrimary,
          fontSize = 16.sp,
          fontWeight = FontWeight.SemiBold,
        )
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
