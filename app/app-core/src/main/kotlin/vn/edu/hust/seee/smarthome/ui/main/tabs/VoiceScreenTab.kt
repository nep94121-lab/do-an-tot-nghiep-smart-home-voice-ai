package vn.edu.hust.seee.smarthome.ui.main.tabs

import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.OutlinedTextFieldDefaults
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
import kotlin.math.roundToInt
import vn.edu.hust.seee.smarthome.ui.main.LineIcon
import vn.edu.hust.seee.smarthome.ui.main.components.PendingConfirmationBanner
import vn.edu.hust.seee.smarthome.ui.main.models.PendingAutomationConfirmation
import vn.edu.hust.seee.smarthome.ui.main.models.VoiceLatencyTelemetry

@Composable
fun VoiceScreenTab(
  selectedTier: Int,
  hasVoiceCommandResult: Boolean,
  lastSpokenText: String,
  speakerReply: String,
  voiceConversation: List<Pair<String, String>> = emptyList(),
  isListeningMic: Boolean,
  micErrorState: Boolean,
  voiceInput: String,
  onVoiceInputChange: (String) -> Unit,
  ttsEnabled: Boolean,
  onTtsToggle: (Boolean) -> Unit,
  onMicButtonClick: () -> Unit,
  onSendVoiceCommand: (String) -> Unit,
  onNavigateToAuth: () -> Unit,
  accentCyan: Color,
  cardBg: Color,
  cardBorder: Color,
  bgDark: Color,
  textPrimary: Color,
  textSecondary: Color,
  modifier: Modifier = Modifier,
  isOfflineLanMode: Boolean = false,
  boardLanHost: String = "smarthome-esp8266.local",
  onBoardLanHostChange: (String) -> Unit = {},
  micRmsLevel: Float = 0f,
  echoGuardActive: Boolean = false,
  voiceTelemetry: VoiceLatencyTelemetry = VoiceLatencyTelemetry(),
  pendingConfirmation: PendingAutomationConfirmation? = null,
  onConfirmPendingAutomation: (pendingId: String, confirmed: Boolean) -> Unit = { _, _ -> },
) {
  val accentRed = Color(0xFFC83E3B)

  Column(
    modifier = modifier.fillMaxWidth().padding(bottom = 16.dp),
    verticalArrangement = Arrangement.spacedBy(14.dp),
  ) {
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

    Column(
      modifier = Modifier
        .fillMaxWidth()
        .clip(RoundedCornerShape(16.dp))
        .background(cardBg)
        .border(1.dp, cardBorder, RoundedCornerShape(16.dp))
        .padding(14.dp),
      verticalArrangement = Arrangement.spacedBy(12.dp),
    ) {
      Text(
        text = if (isOfflineLanMode) {
          "Chế độ điều khiển cục bộ ngoại tuyến qua mạng LAN (chỉ lệnh cơ bản, không mở cửa chính)."
        } else {
          "Thu âm trực tiếp 16kHz PCM hoặc gửi nhanh lệnh chữ."
        },
        color = if (isOfflineLanMode) Color(0xFF9D6825) else textSecondary,
        fontSize = 13.sp,
        fontWeight = if (isOfflineLanMode) FontWeight.Medium else FontWeight.Normal,
      )

      if (!isOfflineLanMode) {
        val normalizedRms = micRmsLevel.coerceIn(0f, 1f)
        Column(
          modifier = Modifier
            .fillMaxWidth()
            .clip(RoundedCornerShape(12.dp))
            .background(bgDark)
            .border(
              1.dp,
              if (isListeningMic) Color(0xFF15803D) else cardBorder,
              RoundedCornerShape(12.dp),
            )
            .padding(horizontal = 12.dp, vertical = 10.dp),
          verticalArrangement = Arrangement.spacedBy(8.dp),
        ) {
          Row(
            modifier = Modifier.fillMaxWidth(),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.SpaceBetween,
          ) {
            Row(
              verticalAlignment = Alignment.CenterVertically,
              horizontalArrangement = Arrangement.spacedBy(8.dp),
              modifier = Modifier.weight(1f),
            ) {
              Box(
                modifier = Modifier
                  .size(8.dp)
                  .clip(CircleShape)
                  .background(if (isListeningMic) Color(0xFF15803D) else accentCyan),
              )
              Text(
                text = if (isListeningMic) "Đang thu 16kHz PCM..." else "Sẵn sàng thu âm 16kHz",
                color = if (isListeningMic) Color(0xFF15803D) else accentCyan,
                fontSize = 13.sp,
                fontWeight = FontWeight.SemiBold,
                maxLines = 1,
                overflow = TextOverflow.Ellipsis,
              )
            }
            Text(
              text = if (echoGuardActive) "Echo Guard: Bảo vệ" else "Aoede ${if (ttsEnabled) "Bật" else "Tắt"}",
              color = if (echoGuardActive) Color(0xFF9D6825) else textSecondary,
              fontSize = 11.sp,
              fontWeight = FontWeight.Medium,
              maxLines = 1,
              modifier = Modifier
                .clip(RoundedCornerShape(999.dp))
                .background(if (echoGuardActive) Color(0xFFF6EFE4) else cardBg)
                .border(1.dp, cardBorder, RoundedCornerShape(999.dp))
                .padding(horizontal = 8.dp, vertical = 3.dp),
            )
          }

          // Thanh mức âm lượng RMS sống
          Column(verticalArrangement = Arrangement.spacedBy(3.dp)) {
            Row(
              modifier = Modifier.fillMaxWidth(),
              horizontalArrangement = Arrangement.SpaceBetween,
            ) {
              Text(
                text = "Mức tín hiệu micro (RMS)",
                color = textSecondary,
                fontSize = 11.sp,
              )
              Text(
                text = "${(normalizedRms * 100f).roundToInt()}%",
                color = textPrimary,
                fontSize = 11.sp,
                fontWeight = FontWeight.Medium,
              )
            }
            Box(
              modifier = Modifier
                .fillMaxWidth()
                .height(8.dp)
                .clip(RoundedCornerShape(999.dp))
                .background(cardBorder),
            ) {
              Box(
                modifier = Modifier
                  .fillMaxWidth(if (isListeningMic) normalizedRms.coerceAtLeast(0.04f) else 0f)
                  .fillMaxHeight()
                  .clip(RoundedCornerShape(999.dp))
                  .background(if (echoGuardActive) Color(0xFF9D6825) else accentCyan),
              )
            }
          }

          if (voiceTelemetry.sttOrTurnMs != null || voiceTelemetry.ttfaMs != null || voiceTelemetry.audioSource.isNotBlank()) {
            val metricsParts = buildList {
              add("Kênh: ${voiceTelemetry.transport.ifBlank { "REST" }}")
              voiceTelemetry.sttOrTurnMs?.let { add("Xử lý: ${it} ms") }
              voiceTelemetry.ttfaMs?.let { add("TTFA Aoede: ${it} ms") }
              if (voiceTelemetry.bargeInCount > 0) add("Ngắt lời: ${voiceTelemetry.bargeInCount}")
            }
            Text(
              text = metricsParts.joinToString(" · "),
              color = textSecondary,
              fontSize = 11.sp,
            )
          } else {
            Text(
              text = "VD: \"Bật đèn phòng khách\", \"Mở cửa chính\"",
              color = textSecondary,
              fontSize = 11.sp,
            )
          }
        }
      }

      if (isOfflineLanMode) {
        OutlinedTextField(
          value = boardLanHost,
          onValueChange = onBoardLanHostChange,
          label = { Text("Địa chỉ LAN mạch ESP8266", fontSize = 11.sp) },
          placeholder = { Text("smarthome-esp8266.local hoặc IP LAN", fontSize = 12.sp, maxLines = 1) },
          singleLine = true,
          colors = OutlinedTextFieldDefaults.colors(
            focusedTextColor = textPrimary,
            unfocusedTextColor = textPrimary,
            focusedBorderColor = accentCyan,
            unfocusedBorderColor = cardBorder,
          ),
          modifier = Modifier.fillMaxWidth(),
        )
      }

      if (!isOfflineLanMode && (selectedTier <= 0 || selectedTier >= 99)) {
        Box(
          modifier = Modifier
            .fillMaxWidth()
            .clip(RoundedCornerShape(12.dp))
            .background(bgDark)
            .border(1.dp, cardBorder, RoundedCornerShape(12.dp))
            .padding(12.dp),
        ) {
          Text(
            text = "Vui lòng đăng nhập tài khoản hoặc quét mã QR mời khách để điều khiển bằng giọng nói.",
            color = textSecondary,
            fontSize = 13.sp,
          )
        }
        Button(
          onClick = onNavigateToAuth,
          colors = ButtonDefaults.buttonColors(containerColor = accentCyan),
          shape = RoundedCornerShape(10.dp),
          modifier = Modifier.fillMaxWidth().heightIn(min = 46.dp),
        ) {
          Text(
            text = "Đăng nhập tài khoản",
            color = Color.White,
            fontSize = 13.sp,
            fontWeight = FontWeight.Medium,
          )
        }
      } else {
        if (!hasVoiceCommandResult) {
          Box(
            modifier = Modifier
              .fillMaxWidth()
              .clip(RoundedCornerShape(12.dp))
              .background(bgDark)
              .border(1.dp, cardBorder, RoundedCornerShape(12.dp))
              .padding(12.dp),
          ) {
            Text(
              text = "Chưa có lệnh",
              color = textSecondary,
              fontSize = 13.sp,
            )
          }
        } else {
          Column(
            modifier = Modifier
              .fillMaxWidth()
              .clip(RoundedCornerShape(12.dp))
              .background(bgDark)
              .border(1.dp, cardBorder, RoundedCornerShape(12.dp))
              .padding(12.dp),
            verticalArrangement = Arrangement.spacedBy(4.dp),
          ) {
            Text(
              text = "Bạn nói",
              color = textSecondary,
              fontSize = 11.sp,
              fontWeight = FontWeight.Medium,
            )
            Text(
              text = lastSpokenText,
              color = textPrimary,
              fontSize = 13.sp,
            )
          }

          Column(
            modifier = Modifier
              .fillMaxWidth()
              .clip(RoundedCornerShape(12.dp))
              .background(bgDark)
              .border(1.dp, cardBorder, RoundedCornerShape(12.dp))
              .padding(12.dp),
            verticalArrangement = Arrangement.spacedBy(4.dp),
          ) {
            Text(
              text = "Phản hồi",
              color = textSecondary,
              fontSize = 11.sp,
              fontWeight = FontWeight.Medium,
            )
            Text(
              text = speakerReply,
              color = textPrimary,
              fontSize = 13.sp,
            )
          }
        }

        Button(
          onClick = onMicButtonClick,
          colors = ButtonDefaults.buttonColors(
            containerColor = if (isListeningMic) Color(0xFF15803D) else accentCyan,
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
              fontWeight = FontWeight.Medium,
            )
          }
        }
      }

      // Form nhập lệnh nhanh + nút "Gửi"
      Row(
        modifier = Modifier.fillMaxWidth(),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(8.dp),
      ) {
        OutlinedTextField(
          value = voiceInput,
          onValueChange = onVoiceInputChange,
          placeholder = { Text("Nhập lệnh nhanh...", fontSize = 13.sp, maxLines = 1) },
          singleLine = true,
          colors = OutlinedTextFieldDefaults.colors(
            focusedTextColor = textPrimary,
            unfocusedTextColor = textPrimary,
            focusedBorderColor = accentCyan,
            unfocusedBorderColor = cardBorder,
          ),
          modifier = Modifier.weight(1f),
        )
        Button(
          onClick = { onSendVoiceCommand(voiceInput) },
          colors = ButtonDefaults.buttonColors(containerColor = cardBg),
          shape = RoundedCornerShape(10.dp),
          contentPadding = PaddingValues(horizontal = 16.dp, vertical = 12.dp),
          modifier = Modifier
            .heightIn(min = 48.dp)
            .border(1.dp, cardBorder, RoundedCornerShape(10.dp)),
        ) {
          Text(
            text = "Gửi",
            color = textPrimary,
            fontWeight = FontWeight.Medium,
            fontSize = 13.sp,
          )
        }
      }

      // Switch "Đọc phản hồi (Aoede)"
      Row(
        modifier = Modifier.fillMaxWidth(),
        horizontalArrangement = Arrangement.SpaceBetween,
        verticalAlignment = Alignment.CenterVertically,
      ) {
        Column(modifier = Modifier.weight(1f).padding(end = 8.dp)) {
          Text(
            text = "Đọc phản hồi giọng nói (Aoede)",
            color = textPrimary,
            fontSize = 13.sp,
            fontWeight = FontWeight.Medium,
          )
          Text(
            text = if (echoGuardActive) "Echo Guard đang bật chống vọng loa" else "Stream phản hồi âm thanh 24kHz",
            color = textSecondary,
            fontSize = 11.sp,
          )
        }
        Switch(
          checked = ttsEnabled,
          onCheckedChange = onTtsToggle,
          colors = SwitchDefaults.colors(
            checkedThumbColor = Color.White,
            checkedTrackColor = accentCyan,
            uncheckedThumbColor = textSecondary,
            uncheckedTrackColor = cardBorder,
          ),
        )
      }

      if (voiceConversation.size > 1) {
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
            text = "Lịch sử hội thoại (${voiceConversation.size} lượt)",
            color = textSecondary,
            fontSize = 11.sp,
            fontWeight = FontWeight.Medium,
          )
          voiceConversation.take(6).forEach { (uMsg, aiMsg) ->
            Column(verticalArrangement = Arrangement.spacedBy(2.dp)) {
              Text(
                text = "Bạn: $uMsg",
                color = textPrimary,
                fontSize = 12.sp,
                fontWeight = FontWeight.Medium,
              )
              Text(
                text = "Trợ lý: $aiMsg",
                color = textSecondary,
                fontSize = 12.sp,
              )
            }
          }
        }
      }
    }
  }
}
