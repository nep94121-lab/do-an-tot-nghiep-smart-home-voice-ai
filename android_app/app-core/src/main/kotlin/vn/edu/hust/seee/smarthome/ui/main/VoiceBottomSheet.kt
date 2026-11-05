package vn.edu.hust.seee.smarthome.ui.main

import android.content.Intent
import android.os.Bundle
import android.speech.RecognitionListener
import android.speech.RecognizerIntent
import android.speech.SpeechRecognizer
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
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import kotlin.math.sin
import kotlinx.coroutines.delay
import vn.edu.hust.seee.smarthome.theme.V1Accent
import vn.edu.hust.seee.smarthome.theme.V1AccentSoft
import vn.edu.hust.seee.smarthome.theme.V1Card
import vn.edu.hust.seee.smarthome.theme.V1Ink
import vn.edu.hust.seee.smarthome.theme.V1Line
import vn.edu.hust.seee.smarthome.theme.V1Muted
import vn.edu.hust.seee.smarthome.theme.V1Page
import vn.edu.hust.seee.smarthome.theme.V1Red

/**
 * M4: Voice Bottom Sheet (np_m4_voice_sheet.html)
 * Uses real SpeechRecognizer; never auto-executes samplePhrase (`P0-02`), and never shows both pass and fail badges simultaneously (`P2-07`).
 */
@Composable
fun VoiceBottomSheet(
  samplePhrase: String = "Mở cửa chính cho tôi.",
  onStopRecording: (String) -> Unit = {},
  onDismiss: () -> Unit = {},
  modifier: Modifier = Modifier,
) {
  val context = LocalContext.current
  var recordingSeconds by remember { mutableIntStateOf(0) }
  var isRecording by remember { mutableStateOf(true) }
  var recognizedSpeech by remember { mutableStateOf("") }
  var voicePassed by remember { mutableStateOf<Boolean?>(null) }

  // Real Android SpeechRecognizer lifecycle (`P0-02`)
  DisposableEffect(isRecording) {
    var recognizer: SpeechRecognizer? = null
    if (isRecording) {
      try {
        if (SpeechRecognizer.isRecognitionAvailable(context)) {
          recognizer = SpeechRecognizer.createSpeechRecognizer(context)
          recognizer.setRecognitionListener(
            object : RecognitionListener {
              override fun onReadyForSpeech(params: Bundle?) {}
              override fun onBeginningOfSpeech() {}
              override fun onRmsChanged(rmsdB: Float) {}
              override fun onBufferReceived(buffer: ByteArray?) {}
              override fun onEndOfSpeech() {}
              override fun onError(error: Int) {}
              override fun onResults(results: Bundle?) {
                val matches = results?.getStringArrayList(SpeechRecognizer.RESULTS_RECOGNITION)
                val first = matches?.firstOrNull()?.trim().orEmpty()
                if (first.isNotEmpty()) {
                  recognizedSpeech = first
                }
              }
              override fun onPartialResults(partialResults: Bundle?) {
                val matches = partialResults?.getStringArrayList(SpeechRecognizer.RESULTS_RECOGNITION)
                val first = matches?.firstOrNull()?.trim().orEmpty()
                if (first.isNotEmpty()) {
                  recognizedSpeech = first
                }
              }
              override fun onEvent(eventType: Int, params: Bundle?) {}
            },
          )
          val intent = Intent(RecognizerIntent.ACTION_RECOGNIZE_SPEECH).apply {
            putExtra(RecognizerIntent.EXTRA_LANGUAGE_MODEL, RecognizerIntent.LANGUAGE_MODEL_FREE_FORM)
            putExtra(RecognizerIntent.EXTRA_LANGUAGE, "vi-VN")
            putExtra(RecognizerIntent.EXTRA_PARTIAL_RESULTS, true)
          }
          recognizer.startListening(intent)
        }
      } catch (_: Exception) {
        // Ignore if SpeechRecognizer service is unavailable on device
      }
    }
    onDispose {
      try {
        recognizer?.stopListening()
        recognizer?.destroy()
      } catch (_: Exception) {}
    }
  }

  // 5-second recording timer
  LaunchedEffect(isRecording) {
    if (isRecording) {
      while (recordingSeconds < 5 && isRecording) {
        delay(1000)
        recordingSeconds += 1
      }
      if (recordingSeconds >= 5 && isRecording) {
        isRecording = false
        val resolved = VoiceCommandParser.resolveVoiceSheetCommandToExecute(
          recognizedSpeech = recognizedSpeech,
          samplePhrase = samplePhrase,
        )
        voicePassed = resolved != null
        if (resolved != null) {
          onStopRecording(resolved)
        }
      }
    }
  }

  val infiniteTransition = rememberInfiniteTransition(label = "waveformTransition")
  val pulseAnim by infiniteTransition.animateFloat(
    initialValue = 0.4f,
    targetValue = 1.0f,
    animationSpec = infiniteRepeatable(
      animation = tween(durationMillis = 650, easing = FastOutSlowInEasing),
      repeatMode = RepeatMode.Reverse,
    ),
    label = "pulseAnim",
  )

  val baseBarHeights = remember {
    listOf(16f, 28f, 42f, 24f, 52f, 36f, 58f, 30f, 45f, 20f, 34f, 16f)
  }

  // Scrim Overlay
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
    // Sheet Card
    Column(
      modifier = Modifier
        .fillMaxWidth()
        .clip(RoundedCornerShape(topStart = 20.dp, topEnd = 20.dp))
        .background(V1Card)
        .clickable(
          interactionSource = remember { MutableInteractionSource() },
          indication = null,
          onClick = { /* consume click */ },
        )
        .padding(horizontal = 20.dp, vertical = 14.dp),
      horizontalAlignment = Alignment.CenterHorizontally,
    ) {
      // Drag Handle
      Box(
        modifier = Modifier
          .width(36.dp)
          .height(4.dp)
          .clip(RoundedCornerShape(5.dp))
          .background(Color(0xFFC8D4D6)),
      )

      Spacer(modifier = Modifier.height(14.dp))

      // Header Row: Title & Close 'x' button (`P2-05`)
      Row(
        modifier = Modifier.fillMaxWidth(),
        horizontalArrangement = Arrangement.SpaceBetween,
        verticalAlignment = Alignment.CenterVertically,
      ) {
        Text(
          text = if (isRecording) "Đang thu âm" else "Hoàn tất thu âm",
          color = V1Ink,
          fontSize = 18.sp,
          fontWeight = FontWeight.SemiBold,
        )

        Box(
          modifier = Modifier
            .size(40.dp)
            .clip(RoundedCornerShape(8.dp))
            .semantics { contentDescription = "Đóng bảng giọng nói" }
            .clickable { onDismiss() },
          contentAlignment = Alignment.Center,
        ) {
          LineIcon("x", V1Muted, 20)
        }
      }

      Spacer(modifier = Modifier.height(16.dp))

      // Wavecircle (68x68dp, border #9ED4D6, bg #E6F3F2, mic icon)
      Box(
        modifier = Modifier
          .size(68.dp)
          .clip(CircleShape)
          .background(V1AccentSoft)
          .border(2.dp, Color(0xFF9ED4D6), CircleShape),
        contentAlignment = Alignment.Center,
      ) {
        LineIcon("mic", V1Accent, 28)
      }

      Spacer(modifier = Modifier.height(18.dp))

      // 12-bar Animated Waveform
      Row(
        modifier = Modifier
          .height(64.dp)
          .fillMaxWidth(),
        horizontalArrangement = Arrangement.Center,
        verticalAlignment = Alignment.CenterVertically,
      ) {
        baseBarHeights.forEachIndexed { idx, baseH ->
          val phaseOffset = sin(idx.toDouble() * 0.7).toFloat() * 0.3f
          val factor = if (isRecording) (pulseAnim + phaseOffset).coerceIn(0.3f, 1.2f) else 0.35f
          val barH = (baseH * factor).coerceIn(8f, 60f)

          Box(
            modifier = Modifier
              .padding(horizontal = 2.5.dp)
              .width(5.dp)
              .height(barH.dp)
              .clip(RoundedCornerShape(4.dp))
              .background(V1Accent),
          )
        }
      }

      Spacer(modifier = Modifier.height(12.dp))

      // Timer Display
      Row(
        verticalAlignment = Alignment.Bottom,
        horizontalArrangement = Arrangement.Center,
      ) {
        Text(
          text = "00:0${recordingSeconds.coerceIn(0, 5)}",
          color = V1Ink,
          fontSize = 22.sp,
          fontWeight = FontWeight.SemiBold,
        )
        Text(
          text = " / 00:05",
          color = V1Muted,
          fontSize = 14.sp,
          fontWeight = FontWeight.Normal,
          modifier = Modifier.padding(bottom = 2.dp),
        )
      }

      Spacer(modifier = Modifier.height(8.dp))

      Text(
        text = if (recognizedSpeech.isNotBlank()) "Đã nghe: “$recognizedSpeech”" else "Nói khẩu lệnh tiếng Việt vào micro",
        color = V1Muted,
        fontSize = 13.sp,
        textAlign = TextAlign.Center,
      )

      Spacer(modifier = Modifier.height(8.dp))

      // Sample phrase hint card (display-only hint, NEVER auto-executed when speech is empty)
      Box(
        modifier = Modifier
          .fillMaxWidth()
          .clip(RoundedCornerShape(10.dp))
          .background(V1Page)
          .padding(vertical = 12.dp, horizontal = 16.dp),
        contentAlignment = Alignment.Center,
      ) {
        Text(
          text = "Gợi ý: “$samplePhrase”",
          color = V1Ink,
          fontSize = 14.sp,
          fontWeight = FontWeight.Medium,
          textAlign = TextAlign.Center,
        )
      }

      Spacer(modifier = Modifier.height(16.dp))

      // Actions: Dừng thu & Hủy
      Column(
        modifier = Modifier.fillMaxWidth(),
        verticalArrangement = Arrangement.spacedBy(10.dp),
      ) {
        Button(
          onClick = {
            if (isRecording) {
              isRecording = false
              val resolved = VoiceCommandParser.resolveVoiceSheetCommandToExecute(
                recognizedSpeech = recognizedSpeech,
                samplePhrase = samplePhrase,
              )
              voicePassed = resolved != null
              if (resolved != null) {
                onStopRecording(resolved)
              } else {
                // Close sheet without executing samplePhrase when no real speech was recognized (`P0-02`)
                onDismiss()
              }
            } else {
              recordingSeconds = 0
              recognizedSpeech = ""
              voicePassed = null
              isRecording = true
            }
          },
          colors = ButtonDefaults.buttonColors(containerColor = V1Accent),
          shape = RoundedCornerShape(10.dp),
          modifier = Modifier.fillMaxWidth().height(44.dp),
        ) {
          Text(
            text = if (isRecording) "Dừng thu" else "Thu lại",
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
            .height(44.dp)
            .border(1.dp, V1Line, RoundedCornerShape(10.dp)),
        ) {
          Text(
            text = if (isRecording) "Hủy" else "Đóng",
            fontSize = 14.sp,
            fontWeight = FontWeight.Medium,
          )
        }
      }

      Spacer(modifier = Modifier.height(14.dp))

      // Result validation line (`P2-07`: NEVER show both pass and fail badges simultaneously!)
      Box(
        modifier = Modifier
          .fillMaxWidth()
          .height(1.dp)
          .background(V1Line),
      )

      Spacer(modifier = Modifier.height(10.dp))

      when (voicePassed) {
        true -> {
          Row(
            modifier = Modifier.fillMaxWidth(),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(6.dp),
          ) {
            Box(
              modifier = Modifier
                .size(6.dp)
                .clip(CircleShape)
                .background(Color(0xFF15803D)),
            )
            Text(
              text = "Đạt — đã nhận diện giọng nói · Chủ nhà",
              color = Color(0xFF15803D),
              fontSize = 12.sp,
              fontWeight = FontWeight.Medium,
            )
          }
        }
        false -> {
          Row(
            modifier = Modifier.fillMaxWidth(),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(6.dp),
          ) {
            Box(
              modifier = Modifier
                .size(6.dp)
                .clip(CircleShape)
                .background(V1Red),
            )
            Text(
              text = "Chưa đạt — chưa nhận diện được giọng nói · Vui lòng nói rõ lệnh",
              color = V1Red,
              fontSize = 12.sp,
              fontWeight = FontWeight.Medium,
            )
          }
        }
        null -> {
          Row(
            modifier = Modifier.fillMaxWidth(),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(6.dp),
          ) {
            Box(
              modifier = Modifier
                .size(6.dp)
                .clip(CircleShape)
                .background(V1Accent),
            )
            Text(
              text = "Đang lắng nghe giọng nói thực tế qua micro...",
              color = V1Muted,
              fontSize = 12.sp,
              fontWeight = FontWeight.Normal,
            )
          }
        }
      }

      Spacer(modifier = Modifier.height(8.dp))
    }
  }
}
