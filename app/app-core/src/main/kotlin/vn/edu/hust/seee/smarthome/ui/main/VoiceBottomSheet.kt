package vn.edu.hust.seee.smarthome.ui.main

import androidx.compose.animation.core.FastOutSlowInEasing
import androidx.compose.animation.core.RepeatMode
import androidx.compose.animation.core.animateFloat
import androidx.compose.animation.core.infiniteRepeatable
import androidx.compose.animation.core.rememberInfiniteTransition
import androidx.compose.animation.core.tween
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.interaction.MutableInteractionSource
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.Switch
import androidx.compose.material3.SwitchDefaults
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import kotlin.math.roundToInt
import kotlin.math.sin
import kotlinx.coroutines.delay
import vn.edu.hust.seee.smarthome.theme.V1Accent
import vn.edu.hust.seee.smarthome.theme.V1AccentSoft
import vn.edu.hust.seee.smarthome.theme.V1Card
import vn.edu.hust.seee.smarthome.theme.V1Ink
import vn.edu.hust.seee.smarthome.theme.V1Line
import vn.edu.hust.seee.smarthome.theme.V1Muted
import vn.edu.hust.seee.smarthome.theme.V1Page
import vn.edu.hust.seee.smarthome.ui.main.components.IsolatedCommandInputRow

/**
 * M4: Voice Bottom Sheet connected to real 16kHz live AudioRecord stream,
 * RMS waveform feedback, Echo Guard status, and quick text command fallback.
 */
@Composable
fun VoiceBottomSheet(
  samplePhrase: String = "Bật đèn phòng khách.",
  roleLabel: String = "Chủ nhà",
  onStopRecording: (String) -> Unit = {},
  onDismiss: () -> Unit = {},
  modifier: Modifier = Modifier,
  isListeningMic: Boolean = false,
  micRmsLevel: Float = 0f,
  liveTranscript: String = "",
  liveReply: String = "",
  echoGuardActive: Boolean = false,
  onStartLiveMic: () -> Unit = {},
  onStopLiveMic: () -> Unit = {},
  onSendTextFallback: (String) -> Unit = {},
  voiceConversation: List<Pair<String, String>> = emptyList(),
  ttsEnabled: Boolean = true,
  onTtsToggle: (Boolean) -> Unit = {},
) {
  var elapsedSeconds by remember { mutableIntStateOf(0) }

  LaunchedEffect(isListeningMic) {
    if (isListeningMic) {
      elapsedSeconds = 0
      while (true) {
        delay(1000)
        elapsedSeconds += 1
      }
    }
  }

  val infiniteTransition = rememberInfiniteTransition(label = "waveformTransition")
  val pulseAnim by infiniteTransition.animateFloat(
    initialValue = 0.55f,
    targetValue = 1.0f,
    animationSpec = infiniteRepeatable(
      animation = tween(durationMillis = 550, easing = FastOutSlowInEasing),
      repeatMode = RepeatMode.Reverse,
    ),
    label = "pulseAnim",
  )

  val baseBarHeights = remember {
    listOf(14f, 24f, 38f, 22f, 46f, 32f, 50f, 28f, 40f, 18f, 30f, 14f)
  }
  val rmsBoost = (micRmsLevel.coerceIn(0f, 1f) * 1.4f + 0.25f).coerceIn(0.25f, 1.35f)

  Box(
    modifier = modifier
      .fillMaxSize()
      .background(Color(0x7A0F2226))
      .clickable(
        interactionSource = remember { MutableInteractionSource() },
        indication = null,
        onClick = onDismiss,
      ),
    contentAlignment = Alignment.BottomCenter,
  ) {
    Column(
      modifier = Modifier
        .fillMaxWidth()
        .clip(RoundedCornerShape(topStart = 20.dp, topEnd = 20.dp))
        .background(V1Card)
        .navigationBarsPadding()
        .verticalScroll(rememberScrollState())
        .clickable(
          interactionSource = remember { MutableInteractionSource() },
          indication = null,
          onClick = {},
        )
        .padding(horizontal = 20.dp, vertical = 14.dp),
      horizontalAlignment = Alignment.CenterHorizontally,
    ) {
      Box(
        modifier = Modifier
          .width(36.dp)
          .height(4.dp)
          .clip(RoundedCornerShape(5.dp))
          .background(Color(0xFFC8D4D6)),
      )

      Spacer(modifier = Modifier.height(12.dp))

      Row(
        modifier = Modifier.fillMaxWidth(),
        horizontalArrangement = Arrangement.SpaceBetween,
        verticalAlignment = Alignment.CenterVertically,
      ) {
        Text(
          text = if (isListeningMic) "Đang thu 16kHz PCM" else "Trợ lý giọng nói",
          color = V1Ink,
          fontSize = 18.sp,
          fontWeight = FontWeight.SemiBold,
        )

        Box(
          modifier = Modifier
            .size(44.dp)
            .clip(RoundedCornerShape(10.dp))
            .clickable { onDismiss() },
          contentAlignment = Alignment.Center,
        ) {
          LineIcon("x", V1Muted, 20)
        }
      }

      Spacer(modifier = Modifier.height(6.dp))

      Row(
        modifier = Modifier
          .clip(RoundedCornerShape(999.dp))
          .background(if (echoGuardActive) Color(0xFFF6EFE4) else V1AccentSoft)
          .border(
            1.dp,
            if (echoGuardActive) Color(0xFF9D6825) else Color(0xFF9ED4D6),
            RoundedCornerShape(999.dp),
          )
          .padding(horizontal = 12.dp, vertical = 5.dp),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(6.dp),
      ) {
        Box(
          modifier = Modifier
            .size(7.dp)
            .clip(CircleShape)
            .background(
              when {
                echoGuardActive -> Color(0xFF9D6825)
                isListeningMic -> Color(0xFF15803D)
                else -> V1Accent
              }
            ),
        )
        Text(
          text = if (echoGuardActive) {
            "Echo Guard: Đang chống vọng"
          } else {
            "Echo Guard: Sẵn sàng · RMS ${(micRmsLevel.coerceIn(0f, 1f) * 100f).roundToInt()}%"
          },
          color = if (echoGuardActive) Color(0xFF9D6825) else V1Accent,
          fontSize = 12.sp,
          fontWeight = FontWeight.SemiBold,
        )
      }

      Spacer(modifier = Modifier.height(12.dp))

      Box(
        modifier = Modifier
          .size(56.dp)
          .clip(CircleShape)
          .background(V1AccentSoft)
          .border(2.dp, if (isListeningMic) Color(0xFF15803D) else Color(0xFF9ED4D6), CircleShape)
          .clickable {
            if (isListeningMic) onStopLiveMic() else onStartLiveMic()
          },
        contentAlignment = Alignment.Center,
      ) {
        LineIcon("mic", if (isListeningMic) Color(0xFF15803D) else V1Accent, 24)
      }

      Spacer(modifier = Modifier.height(10.dp))

      Row(
        modifier = Modifier
          .height(50.dp)
          .fillMaxWidth(),
        horizontalArrangement = Arrangement.Center,
        verticalAlignment = Alignment.CenterVertically,
      ) {
        baseBarHeights.forEachIndexed { idx, baseH ->
          val phaseOffset = sin(idx.toDouble() * 0.7).toFloat() * 0.25f
          val factor = if (isListeningMic) ((pulseAnim + phaseOffset) * rmsBoost).coerceIn(0.25f, 1.3f) else 0.25f
          val barH = (baseH * factor * 0.85f).coerceIn(6f, 48f)

          Box(
            modifier = Modifier
              .padding(horizontal = 2.5.dp)
              .width(5.dp)
              .height(barH.dp)
              .clip(RoundedCornerShape(4.dp))
              .background(if (echoGuardActive) Color(0xFF9D6825) else V1Accent),
          )
        }
      }

      Spacer(modifier = Modifier.height(8.dp))

      val mins = elapsedSeconds / 60
      val secs = elapsedSeconds % 60
      Text(
        text = String.format("%02d:%02d", mins, secs),
        color = V1Ink,
        fontSize = 18.sp,
        fontWeight = FontWeight.SemiBold,
      )

      if (liveTranscript.isNotBlank() || liveReply.isNotBlank()) {
        Spacer(modifier = Modifier.height(10.dp))
        Column(
          modifier = Modifier
            .fillMaxWidth()
            .clip(RoundedCornerShape(12.dp))
            .background(V1Page)
            .border(1.dp, V1Line, RoundedCornerShape(12.dp))
            .padding(10.dp),
          verticalArrangement = Arrangement.spacedBy(4.dp),
        ) {
          if (liveTranscript.isNotBlank()) {
            Text(
              text = "Bạn nói: $liveTranscript",
              color = V1Ink,
              fontSize = 12.sp,
              fontWeight = FontWeight.Medium,
            )
          }
          if (liveReply.isNotBlank()) {
            Text(
              text = "Phản hồi: $liveReply",
              color = V1Muted,
              fontSize = 12.sp,
            )
          }
        }
      }

      Spacer(modifier = Modifier.height(10.dp))

      Text(
        text = "Hoặc nhập nhanh lệnh văn bản bên dưới",
        color = V1Muted,
        fontSize = 12.sp,
        textAlign = TextAlign.Center,
      )

      Spacer(modifier = Modifier.height(8.dp))

      IsolatedCommandInputRow(
        onSend = { phrase -> onSendTextFallback(phrase) },
        accentCyan = V1Accent,
        cardBg = V1Page,
        cardBorder = V1Line,
        textPrimary = V1Ink,
        textSecondary = V1Muted,
        placeholder = samplePhrase.ifBlank { "VD: Bật đèn phòng khách." },
      )

      Spacer(modifier = Modifier.height(10.dp))

      Row(
        modifier = Modifier
          .fillMaxWidth()
          .clip(RoundedCornerShape(10.dp))
          .background(V1Page)
          .border(1.dp, V1Line, RoundedCornerShape(10.dp))
          .padding(horizontal = 12.dp, vertical = 6.dp),
        horizontalArrangement = Arrangement.SpaceBetween,
        verticalAlignment = Alignment.CenterVertically,
      ) {
        Text(
          text = "Đọc phản hồi (Aoede)",
          color = V1Ink,
          fontSize = 13.sp,
          fontWeight = FontWeight.Medium,
        )
        Switch(
          checked = ttsEnabled,
          onCheckedChange = onTtsToggle,
          colors = SwitchDefaults.colors(
            checkedThumbColor = Color.White,
            checkedTrackColor = V1Accent,
            uncheckedThumbColor = V1Muted,
            uncheckedTrackColor = V1Line,
          ),
        )
      }

      if (voiceConversation.isNotEmpty()) {
        Spacer(modifier = Modifier.height(10.dp))
        Column(
          modifier = Modifier
            .fillMaxWidth()
            .clip(RoundedCornerShape(12.dp))
            .background(V1Page)
            .border(1.dp, V1Line, RoundedCornerShape(12.dp))
            .padding(10.dp),
          verticalArrangement = Arrangement.spacedBy(8.dp),
        ) {
          Text(
            text = "Hội thoại gần đây",
            color = V1Ink,
            fontSize = 12.sp,
            fontWeight = FontWeight.SemiBold,
          )
          voiceConversation.take(6).forEach { (heard, reply) ->
            Column(
              modifier = Modifier
                .fillMaxWidth()
                .clip(RoundedCornerShape(8.dp))
                .background(V1Card)
                .border(1.dp, V1Line, RoundedCornerShape(8.dp))
                .padding(horizontal = 10.dp, vertical = 6.dp),
              verticalArrangement = Arrangement.spacedBy(2.dp),
            ) {
              Text(
                text = "Bạn: $heard",
                color = V1Ink,
                fontSize = 12.sp,
                fontWeight = FontWeight.Medium,
              )
              Text(
                text = "Trợ lý: $reply",
                color = V1Muted,
                fontSize = 12.sp,
              )
            }
          }
        }
      }

      Spacer(modifier = Modifier.height(12.dp))

      Column(
        modifier = Modifier.fillMaxWidth(),
        verticalArrangement = Arrangement.spacedBy(8.dp),
      ) {
        Button(
          onClick = {
            if (isListeningMic) {
              onStopLiveMic()
            } else {
              onStartLiveMic()
            }
          },
          colors = ButtonDefaults.buttonColors(
            containerColor = if (isListeningMic) Color(0xFF15803D) else V1Accent,
          ),
          shape = RoundedCornerShape(10.dp),
          modifier = Modifier.fillMaxWidth().heightIn(min = 46.dp),
        ) {
          Text(
            text = if (isListeningMic) "Dừng thu & gửi" else "Bắt đầu thu 16kHz",
            color = Color.White,
            fontSize = 14.sp,
            fontWeight = FontWeight.Medium,
          )
        }

        Button(
          onClick = onDismiss,
          colors = ButtonDefaults.buttonColors(containerColor = V1Card, contentColor = V1Ink),
          shape = RoundedCornerShape(10.dp),
          modifier = Modifier
            .fillMaxWidth()
            .heightIn(min = 44.dp)
            .border(1.dp, V1Line, RoundedCornerShape(10.dp)),
        ) {
          Text(
            text = "Đóng",
            fontSize = 14.sp,
            fontWeight = FontWeight.Medium,
          )
        }
      }

      Spacer(modifier = Modifier.height(10.dp))

      Text(
        text = "${if (isListeningMic) "Đang thu âm trực tiếp" else "Sẵn sàng"} · $roleLabel",
        color = if (isListeningMic) Color(0xFF15803D) else V1Muted,
        fontSize = 12.sp,
        fontWeight = FontWeight.Medium,
      )
    }
  }
}
