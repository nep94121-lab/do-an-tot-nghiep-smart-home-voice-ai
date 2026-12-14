package vn.edu.hust.seee.smarthome.ui.main

import android.Manifest
import android.content.Intent
import android.content.pm.PackageManager
import android.os.Bundle
import android.speech.RecognitionListener
import android.speech.RecognizerIntent
import android.speech.SpeechRecognizer
import android.util.Base64
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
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
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.OutlinedTextFieldDefaults
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateListOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.core.content.ContextCompat
import java.util.Locale
import kotlin.math.sqrt
import kotlinx.coroutines.delay
import vn.edu.hust.seee.smarthome.audio.VoiceAudioEngine
import vn.edu.hust.seee.smarthome.audio.estimatePcm24kDurationMs
import vn.edu.hust.seee.smarthome.theme.V1Accent
import vn.edu.hust.seee.smarthome.theme.V1AccentSoft
import vn.edu.hust.seee.smarthome.theme.V1Amber
import vn.edu.hust.seee.smarthome.theme.V1AmberSoft
import vn.edu.hust.seee.smarthome.theme.V1Card
import vn.edu.hust.seee.smarthome.theme.V1Ink
import vn.edu.hust.seee.smarthome.theme.V1Line
import vn.edu.hust.seee.smarthome.theme.V1Muted
import vn.edu.hust.seee.smarthome.theme.V1Page
import vn.edu.hust.seee.smarthome.theme.V1Red
import vn.edu.hust.seee.smarthome.theme.V1RedSoft

/**
 * M4: Voice Bottom Sheet thu âm 16kHz PCM thật qua [VoiceAudioEngine]
 * kết hợp Echo Guard và SpeechRecognizer phụ trợ (fallback sạch khi emulator không có dịch vụ STT).
 */
@Composable
fun VoiceBottomSheet(
  samplePhrase: String = "",
  roleLabel: String = "Chủ nhà",
  onStopRecording: (String) -> Unit = {},
  onDismiss: () -> Unit = {},
  modifier: Modifier = Modifier,
) {
  val context = LocalContext.current
  val scope = rememberCoroutineScope()
  val vm = LocalSmartHomeViewModel.current
  val appState = vm?.appState?.collectAsState()?.value

  val audioEngine = remember(context, scope) { VoiceAudioEngine(context, scope) }
  val isRecording by audioEngine.isRecording.collectAsState()
  val rmsLevel by audioEngine.amplitudeFlow.collectAsState()
  val recordingSeconds by audioEngine.elapsedSecondsFlow.collectAsState()
  val echoGuardActive by audioEngine.echoGuardActiveFlow.collectAsState()
  val engineStatus by audioEngine.statusMessageFlow.collectAsState()
  val engineError by audioEngine.lastErrorFlow.collectAsState()

  var hasMicPermission by remember {
    mutableStateOf(
      ContextCompat.checkSelfPermission(
        context,
        Manifest.permission.RECORD_AUDIO,
      ) == PackageManager.PERMISSION_GRANTED
    )
  }

  var editablePhrase by remember(samplePhrase) { mutableStateOf(samplePhrase) }
  var userEditedManually by remember { mutableStateOf(false) }
  var localValidationError by remember { mutableStateOf("") }
  var sttStatusNote by remember { mutableStateOf("") }
  var activeSpeechRecognizer by remember { mutableStateOf<SpeechRecognizer?>(null) }

  // 12 thanh sóng âm phản hồi theo mức RMS thực của micro
  val waveBars = remember {
    mutableStateListOf(0.12f, 0.12f, 0.12f, 0.12f, 0.12f, 0.12f, 0.12f, 0.12f, 0.12f, 0.12f, 0.12f, 0.12f)
  }

  val permissionLauncher = rememberLauncherForActivityResult(
    ActivityResultContracts.RequestPermission()
  ) { granted ->
    hasMicPermission = granted
    if (granted) {
      localValidationError = ""
    }
  }

  fun stopAuxiliarySpeechRecognizer() {
    val sr = activeSpeechRecognizer
    activeSpeechRecognizer = null
    if (sr != null) {
      runCatching { sr.stopListening() }
      runCatching { sr.cancel() }
      runCatching { sr.destroy() }
    }
  }

  fun startAuxiliarySpeechRecognizer() {
    stopAuxiliarySpeechRecognizer()
    if (!hasMicPermission || !SpeechRecognizer.isRecognitionAvailable(context)) {
      sttStatusNote = "Thu âm trực tiếp 16kHz PCM (gửi máy chủ xử lý)"
      return
    }
    try {
      val intent = Intent(RecognizerIntent.ACTION_RECOGNIZE_SPEECH).apply {
        putExtra(RecognizerIntent.EXTRA_LANGUAGE_MODEL, RecognizerIntent.LANGUAGE_MODEL_FREE_FORM)
        putExtra(RecognizerIntent.EXTRA_LANGUAGE, "vi-VN")
        putExtra(RecognizerIntent.EXTRA_LANGUAGE_PREFERENCE, "vi-VN")
        putExtra(RecognizerIntent.EXTRA_PARTIAL_RESULTS, true)
        putExtra(RecognizerIntent.EXTRA_MAX_RESULTS, 1)
      }
      val recognizer = SpeechRecognizer.createSpeechRecognizer(context)
      recognizer.setRecognitionListener(object : RecognitionListener {
        override fun onReadyForSpeech(params: Bundle?) {
          sttStatusNote = "Đang nghe và nhận dạng tiếng Việt..."
        }

        override fun onBeginningOfSpeech() {}
        override fun onRmsChanged(rmsdB: Float) {}
        override fun onBufferReceived(buffer: ByteArray?) {}
        override fun onEndOfSpeech() {}

        override fun onError(error: Int) {
          // Fallback sạch trên emulator/máy thiếu dịch vụ Google Speech: vẫn giữ AudioRecord thu PCM 16kHz
          sttStatusNote = "Đang thu âm 16kHz PCM (gửi máy chủ nhận dạng)"
          runCatching { recognizer.destroy() }
          if (activeSpeechRecognizer === recognizer) {
            activeSpeechRecognizer = null
          }
        }

        override fun onPartialResults(partialResults: Bundle?) {
          if (userEditedManually) return
          val partial = partialResults?.getStringArrayList(SpeechRecognizer.RESULTS_RECOGNITION)?.firstOrNull()
          if (!partial.isNullOrBlank()) {
            editablePhrase = partial
          }
        }

        override fun onResults(results: Bundle?) {
          if (!userEditedManually) {
            val match = results?.getStringArrayList(SpeechRecognizer.RESULTS_RECOGNITION)?.firstOrNull()
            if (!match.isNullOrBlank()) {
              editablePhrase = match
            }
          }
          runCatching { recognizer.destroy() }
          if (activeSpeechRecognizer === recognizer) {
            activeSpeechRecognizer = null
          }
        }

        override fun onEvent(eventType: Int, params: Bundle?) {}
      })
      activeSpeechRecognizer = recognizer
      recognizer.startListening(intent)
    } catch (_: Exception) {
      sttStatusNote = "Đang thu âm 16kHz PCM (gửi máy chủ xử lý)"
      stopAuxiliarySpeechRecognizer()
    }
  }

  // Đồng bộ cửa sổ Echo Guard khi MainScreen phát Aoede / TTS
  LaunchedEffect(vm) {
    if (vm == null) return@LaunchedEffect
    vm.voicePlaybackEvents.collect { ev ->
      val durationMs = if (ev.pcm24kB64.isNotBlank()) {
        val byteLen = runCatching { Base64.decode(ev.pcm24kB64, Base64.DEFAULT).size }.getOrDefault(0)
        estimatePcm24kDurationMs(byteLen).coerceIn(300L, 15000L)
      } else {
        (ev.text.length * 75L).coerceIn(800L, 8000L)
      }
      audioEngine.markAiSpeakingWindow(durationMs)
    }
  }

  // Tự động khởi động thu âm 16kHz PCM ngay khi có quyền micro (kể cả khi quyền được cấp từ MainScreen)
  LaunchedEffect(hasMicPermission) {
    if (!hasMicPermission) {
      while (!hasMicPermission) {
        delay(350L)
        val grantedNow = ContextCompat.checkSelfPermission(
          context,
          Manifest.permission.RECORD_AUDIO,
        ) == PackageManager.PERMISSION_GRANTED
        if (grantedNow) {
          hasMicPermission = true
        }
      }
      return@LaunchedEffect
    }
    val started = audioEngine.startRecording(enableVadAutoStop = false)
    if (started) {
      startAuxiliarySpeechRecognizer()
    }
  }

  // Cập nhật sóng âm 12 cột từ mức RMS thực tế
  LaunchedEffect(isRecording, echoGuardActive) {
    if (!isRecording) {
      for (i in waveBars.indices) {
        waveBars[i] = 0.12f
      }
      return@LaunchedEffect
    }
    while (isRecording) {
      val visualLevel = if (echoGuardActive) {
        0.10f
      } else {
        // Phóng đại nhẹ biên độ nhỏ của giọng nói bình thường để thanh sóng âm dễ quan sát
        sqrt(rmsLevel.coerceIn(0f, 1f).toDouble()).toFloat().coerceIn(0.10f, 1f)
      }
      for (i in 0 until waveBars.size - 1) {
        waveBars[i] = waveBars[i + 1]
      }
      waveBars[waveBars.lastIndex] = visualLevel
      delay(85L)
    }
  }

  DisposableEffect(Unit) {
    onDispose {
      stopAuxiliarySpeechRecognizer()
      audioEngine.release()
    }
  }

  fun cancelAndDismiss() {
    stopAuxiliarySpeechRecognizer()
    audioEngine.cancelRecording()
    onDismiss()
  }

  fun stopAndSend() {
    stopAuxiliarySpeechRecognizer()
    val pcmB64 = audioEngine.stopRecordingAndGetBase64()
    val transcript = editablePhrase.trim()
    val offlineLan = appState?.isOfflineLanMode == true

    if (vm != null) {
      if (offlineLan && transcript.isBlank()) {
        localValidationError = "Chế độ ngoại tuyến LAN cần lệnh dạng chữ. Vui lòng nhập câu lệnh."
        return
      }
      if (pcmB64.isBlank() && transcript.isBlank()) {
        localValidationError = "Chưa thu được âm thanh hoặc nội dung lệnh."
        return
      }
      vm.sendVoiceCommand(pcm16kB64 = pcmB64, text = transcript)
      onDismiss()
    } else {
      onStopRecording(transcript)
    }
  }

  val formattedTimer = String.format(
    Locale.ROOT,
    "%02d:%02d",
    recordingSeconds.coerceAtLeast(0) / 60,
    recordingSeconds.coerceAtLeast(0) % 60,
  )

  val effectiveRole = appState?.roleLabel?.takeIf { it.isNotBlank() } ?: roleLabel

  // Scrim Overlay
  Box(
    modifier = modifier
      .fillMaxSize()
      .background(Color(0x7A0F2226))
      .clickable(
        interactionSource = remember { MutableInteractionSource() },
        indication = null,
        onClick = { cancelAndDismiss() },
      ),
    contentAlignment = Alignment.BottomCenter,
  ) {
    Column(
      modifier = Modifier
        .fillMaxWidth()
        .clip(RoundedCornerShape(topStart = 20.dp, topEnd = 20.dp))
        .background(V1Card)
        .verticalScroll(rememberScrollState())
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

      Spacer(modifier = Modifier.height(12.dp))

      // Header Row
      Row(
        modifier = Modifier.fillMaxWidth(),
        horizontalArrangement = Arrangement.SpaceBetween,
        verticalAlignment = Alignment.CenterVertically,
      ) {
        Text(
          text = when {
            !hasMicPermission -> "Cần quyền micro"
            echoGuardActive -> "Đang đợi loa Aoede"
            isRecording -> "Đang thu âm 16kHz"
            else -> "Sẵn sàng gửi lệnh"
          },
          color = V1Ink,
          fontSize = 18.sp,
          fontWeight = FontWeight.SemiBold,
        )

        Box(
          modifier = Modifier
            .size(40.dp)
            .clip(RoundedCornerShape(8.dp))
            .clickable { cancelAndDismiss() },
          contentAlignment = Alignment.Center,
        ) {
          LineIcon("x", V1Muted, 20)
        }
      }

      Spacer(modifier = Modifier.height(8.dp))

      // Direct voice + Echo Guard / Gemini status pill
      Row(
        modifier = Modifier
          .clip(RoundedCornerShape(999.dp))
          .background(if (echoGuardActive) V1AmberSoft else V1AccentSoft)
          .border(
            1.dp,
            if (echoGuardActive) Color(0xFFE5C496) else Color(0xFF9ED4D6),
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
            .background(if (echoGuardActive) V1Amber else Color(0xFF15803D)),
        )
        Text(
          text = if (echoGuardActive) {
            "Echo Guard: tạm chặn mic khi Aoede phát"
          } else {
            "Nói trực tiếp, không cần từ gọi · PCM 16kHz"
          },
          color = if (echoGuardActive) V1Amber else V1Accent,
          fontSize = 12.sp,
          fontWeight = FontWeight.SemiBold,
        )
      }

      Spacer(modifier = Modifier.height(12.dp))

      if (!hasMicPermission) {
        Column(
          modifier = Modifier
            .fillMaxWidth()
            .clip(RoundedCornerShape(12.dp))
            .background(V1RedSoft)
            .border(1.dp, Color(0xFFF3B4B2), RoundedCornerShape(12.dp))
            .padding(12.dp),
          horizontalAlignment = Alignment.CenterHorizontally,
          verticalArrangement = Arrangement.spacedBy(8.dp),
        ) {
          Text(
            text = "Ứng dụng chưa được cấp quyền ghi âm (RECORD_AUDIO). Bạn có thể cấp quyền để nói hoặc nhập lệnh bên dưới.",
            color = V1Red,
            fontSize = 12.sp,
            textAlign = TextAlign.Center,
          )
          Button(
            onClick = { permissionLauncher.launch(Manifest.permission.RECORD_AUDIO) },
            colors = ButtonDefaults.buttonColors(containerColor = V1Accent),
            shape = RoundedCornerShape(8.dp),
          ) {
            Text("Cấp quyền micro", color = Color.White, fontSize = 12.sp, fontWeight = FontWeight.Medium)
          }
        }
      } else {
        // Wavecircle
        Box(
          modifier = Modifier
            .size(56.dp)
            .clip(CircleShape)
            .background(if (echoGuardActive) V1AmberSoft else V1AccentSoft)
            .border(
              2.dp,
              if (echoGuardActive) Color(0xFFE5C496) else Color(0xFF9ED4D6),
              CircleShape,
            ),
          contentAlignment = Alignment.Center,
        ) {
          LineIcon("mic", if (echoGuardActive) V1Amber else V1Accent, 24)
        }

        Spacer(modifier = Modifier.height(12.dp))

        // 12-bar Real RMS Waveform
        Row(
          modifier = Modifier
            .height(50.dp)
            .fillMaxWidth(),
          horizontalArrangement = Arrangement.Center,
          verticalAlignment = Alignment.CenterVertically,
        ) {
          waveBars.forEach { level ->
            val barH = (8f + level * 40f).coerceIn(6f, 48f)
            Box(
              modifier = Modifier
                .padding(horizontal = 2.5.dp)
                .width(5.dp)
                .height(barH.dp)
                .clip(RoundedCornerShape(4.dp))
                .background(if (echoGuardActive) V1Amber else V1Accent),
            )
          }
        }

        Spacer(modifier = Modifier.height(8.dp))

        // Real Timer Display (MM:SS)
        Text(
          text = formattedTimer,
          color = V1Ink,
          fontSize = 20.sp,
          fontWeight = FontWeight.SemiBold,
        )
      }

      Spacer(modifier = Modifier.height(6.dp))

      val helperText = when {
        localValidationError.isNotBlank() -> localValidationError
        engineError.isNotBlank() -> engineError
        engineStatus.isNotBlank() -> engineStatus
        sttStatusNote.isNotBlank() -> sttStatusNote
        else -> "Nói trực tiếp câu lệnh hoặc nhập / chỉnh sửa nội dung bên dưới"
      }
      Text(
        text = helperText,
        color = if (localValidationError.isNotBlank() || engineError.isNotBlank()) V1Red else V1Muted,
        fontSize = 12.sp,
        textAlign = TextAlign.Center,
      )

      Spacer(modifier = Modifier.height(8.dp))

      OutlinedTextField(
        value = editablePhrase,
        onValueChange = {
          userEditedManually = true
          localValidationError = ""
          editablePhrase = it
        },
        singleLine = true,
        placeholder = { Text("VD: Bật đèn phòng khách (hoặc nói trực tiếp)", fontSize = 13.sp) },
        colors = OutlinedTextFieldDefaults.colors(
          focusedTextColor = V1Ink,
          unfocusedTextColor = V1Ink,
          focusedContainerColor = V1Page,
          unfocusedContainerColor = V1Page,
          focusedBorderColor = V1Accent,
          unfocusedBorderColor = V1Line,
        ),
        shape = RoundedCornerShape(10.dp),
        modifier = Modifier.fillMaxWidth(),
      )

      Spacer(modifier = Modifier.height(12.dp))

      // Actions: Dừng và gửi & Hủy
      Column(
        modifier = Modifier.fillMaxWidth(),
        verticalArrangement = Arrangement.spacedBy(8.dp),
      ) {
        Button(
          onClick = { stopAndSend() },
          colors = ButtonDefaults.buttonColors(containerColor = V1Accent),
          shape = RoundedCornerShape(10.dp),
          modifier = Modifier.fillMaxWidth().height(44.dp),
        ) {
          Text(
            text = if (isRecording) "Dừng và gửi" else "Gửi lệnh",
            color = Color.White,
            fontSize = 14.sp,
            fontWeight = FontWeight.Medium,
          )
        }

        Button(
          onClick = { cancelAndDismiss() },
          colors = ButtonDefaults.buttonColors(containerColor = V1Card, contentColor = V1Ink),
          shape = RoundedCornerShape(10.dp),
          modifier = Modifier
            .fillMaxWidth()
            .height(44.dp)
            .border(1.dp, V1Line, RoundedCornerShape(10.dp)),
        ) {
          Text(
            text = "Hủy",
            fontSize = 14.sp,
            fontWeight = FontWeight.Medium,
          )
        }
      }

      Spacer(modifier = Modifier.height(14.dp))

      Box(
        modifier = Modifier
          .fillMaxWidth()
          .height(1.dp)
          .background(V1Line),
      )

      Spacer(modifier = Modifier.height(10.dp))

      Row(
        modifier = Modifier.fillMaxWidth(),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(6.dp),
      ) {
        Box(
          modifier = Modifier
            .size(6.dp)
            .clip(CircleShape)
            .background(if (isRecording) Color(0xFF15803D) else V1Accent),
        )
        Text(
          text = if (isRecording) {
            "Đang thu âm PCM 16kHz · $effectiveRole"
          } else {
            "Sẵn sàng gửi lệnh · $effectiveRole"
          },
          color = if (isRecording) Color(0xFF15803D) else V1Ink,
          fontSize = 12.sp,
          fontWeight = FontWeight.Medium,
        )
      }

      Spacer(modifier = Modifier.height(8.dp))
    }
  }
}
