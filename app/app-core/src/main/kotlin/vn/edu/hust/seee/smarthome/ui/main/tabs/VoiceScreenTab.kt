package vn.edu.hust.seee.smarthome.ui.main.tabs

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
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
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
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.core.content.ContextCompat
import java.util.Locale
import kotlin.math.sqrt
import kotlinx.coroutines.delay
import vn.edu.hust.seee.smarthome.audio.VoiceAudioEngine
import vn.edu.hust.seee.smarthome.audio.estimatePcm24kDurationMs
import vn.edu.hust.seee.smarthome.theme.V1Amber
import vn.edu.hust.seee.smarthome.theme.V1AmberSoft
import vn.edu.hust.seee.smarthome.theme.V1Red
import vn.edu.hust.seee.smarthome.theme.V1RedSoft
import vn.edu.hust.seee.smarthome.ui.main.LineIcon
import vn.edu.hust.seee.smarthome.ui.main.LocalSmartHomeViewModel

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
) {
  val context = LocalContext.current
  val scope = rememberCoroutineScope()
  val vm = LocalSmartHomeViewModel.current
  val appState = vm?.appState?.collectAsState()?.value

  val audioEngine = remember(context, scope) { VoiceAudioEngine(context, scope) }
  val engineIsRecording by audioEngine.isRecording.collectAsState()
  val rmsLevel by audioEngine.amplitudeFlow.collectAsState()
  val elapsedSeconds by audioEngine.elapsedSecondsFlow.collectAsState()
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
  var localMicError by remember { mutableStateOf(false) }
  var localMicNote by remember { mutableStateOf("") }
  var liveTranscript by remember { mutableStateOf("") }
  var activeSpeechRecognizer by remember { mutableStateOf<SpeechRecognizer?>(null) }

  val waveBars = remember {
    mutableStateListOf(0.12f, 0.12f, 0.12f, 0.12f, 0.12f, 0.12f, 0.12f, 0.12f, 0.12f, 0.12f, 0.12f, 0.12f)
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
        override fun onReadyForSpeech(params: Bundle?) {}
        override fun onBeginningOfSpeech() {}
        override fun onRmsChanged(rmsdB: Float) {}
        override fun onBufferReceived(buffer: ByteArray?) {}
        override fun onEndOfSpeech() {}

        override fun onError(error: Int) {
          // Fallback sạch: giữ AudioRecord thu PCM 16kHz ngay cả khi thiết bị thiếu dịch vụ Google STT
          runCatching { recognizer.destroy() }
          if (activeSpeechRecognizer === recognizer) {
            activeSpeechRecognizer = null
          }
        }

        override fun onPartialResults(partialResults: Bundle?) {
          val partial = partialResults?.getStringArrayList(SpeechRecognizer.RESULTS_RECOGNITION)?.firstOrNull()
          if (!partial.isNullOrBlank()) {
            liveTranscript = partial
          }
        }

        override fun onResults(results: Bundle?) {
          val match = results?.getStringArrayList(SpeechRecognizer.RESULTS_RECOGNITION)?.firstOrNull()
          if (!match.isNullOrBlank()) {
            liveTranscript = match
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
      stopAuxiliarySpeechRecognizer()
    }
  }

  fun startRealVoiceCapture() {
    if (!audioEngine.hasRecordPermission()) {
      localMicError = true
      localMicNote = "Ứng dụng chưa được cấp quyền micro (RECORD_AUDIO)."
      return
    }
    localMicError = false
    localMicNote = ""
    liveTranscript = ""
    val started = audioEngine.startRecording(enableVadAutoStop = false)
    if (started) {
      startAuxiliarySpeechRecognizer()
    } else {
      localMicError = true
      localMicNote = engineError.ifBlank { "Không thể khởi động thu âm 16kHz." }
    }
  }

  val permissionLauncher = rememberLauncherForActivityResult(
    ActivityResultContracts.RequestPermission()
  ) { granted ->
    hasMicPermission = granted
    if (granted) {
      localMicError = false
      localMicNote = ""
      if (vm != null && !engineIsRecording) {
        startRealVoiceCapture()
      }
    } else {
      localMicError = true
      localMicNote = "Cần cấp quyền RECORD_AUDIO để thu âm giọng nói."
    }
  }

  // Tự động cập nhật trạng thái quyền nếu MainScreen cấp quyền RECORD_AUDIO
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
          localMicError = false
          localMicNote = ""
        }
      }
    }
  }

  // Đồng bộ Echo Guard khi nhận sự kiện phát âm thanh Aoede / TTS từ ViewModel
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

  // Cập nhật sóng âm 12 thanh theo RMS thực tế
  LaunchedEffect(engineIsRecording, echoGuardActive) {
    if (!engineIsRecording) {
      for (i in waveBars.indices) {
        waveBars[i] = 0.12f
      }
      return@LaunchedEffect
    }
    while (engineIsRecording) {
      val visualLevel = if (echoGuardActive) {
        0.10f
      } else {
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

  val effectiveTier = appState?.selectedTier ?: selectedTier
  val effectiveOffline = appState?.isOfflineLanMode ?: isOfflineLanMode
  val effectiveBoardHost = appState?.offlineLanHost ?: boardLanHost
  val effectiveConversation = appState?.voiceConversation ?: voiceConversation
  val effectiveLastSpoken = appState?.lastVoiceTranscript ?: lastSpokenText
  val effectiveReply = appState?.lastVoiceReply ?: speakerReply
  val effectiveHasResult = appState?.let {
    it.lastVoiceTranscript.isNotBlank() || it.voiceConversation.isNotEmpty() || it.lastVoiceReply != "Chưa có lệnh"
  } ?: hasVoiceCommandResult
  val effectiveTtsEnabled = appState?.isSpeakingReplyEnabled ?: ttsEnabled
  val effectiveListening = if (vm != null) engineIsRecording else isListeningMic
  val effectiveMicError = if (vm != null) (localMicError || micErrorState || engineError.isNotBlank()) else micErrorState
  val geminiConnected = appState?.geminiLiveConnected ?: false
  val geminiModel = appState?.geminiLiveModel.orEmpty()
  val lastAudioWasAoede = appState?.lastAudioWasAoede ?: false
  val isVoiceBusy = appState?.isVoiceBusy ?: false
  val pendingConf = appState?.pendingConfirmation
  val pendingRemSec = appState?.pendingConfirmationRemainingSeconds ?: 0

  val formattedTimer = String.format(
    Locale.ROOT,
    "%02d:%02d",
    elapsedSeconds.coerceAtLeast(0) / 60,
    elapsedSeconds.coerceAtLeast(0) % 60,
  )

  fun handleMainMicClick() {
    if (vm == null) {
      onMicButtonClick()
      return
    }
    if (engineIsRecording) {
      stopAuxiliarySpeechRecognizer()
      val pcmB64 = audioEngine.stopRecordingAndGetBase64()
      val transcript = liveTranscript.ifBlank { voiceInput }.trim()
      liveTranscript = ""
      if (effectiveOffline && transcript.isBlank()) {
        localMicError = true
        localMicNote = "Chế độ ngoại tuyến LAN cần lệnh dạng chữ. Vui lòng nhập lệnh ở ô bên dưới."
        return
      }
      if (pcmB64.isBlank() && transcript.isBlank()) {
        localMicError = true
        localMicNote = "Chưa thu được âm thanh từ micro."
        return
      }
      localMicError = false
      localMicNote = ""
      if (voiceInput.isNotBlank()) {
        onVoiceInputChange("")
      }
      vm.sendVoiceCommand(pcm16kB64 = pcmB64, text = transcript)
    } else {
      val granted = ContextCompat.checkSelfPermission(
        context,
        Manifest.permission.RECORD_AUDIO,
      ) == PackageManager.PERMISSION_GRANTED
      hasMicPermission = granted
      if (!granted) {
        permissionLauncher.launch(Manifest.permission.RECORD_AUDIO)
      } else {
        startRealVoiceCapture()
      }
    }
  }

  Column(
    modifier = modifier.fillMaxWidth(),
    verticalArrangement = Arrangement.spacedBy(16.dp),
  ) {
    Column(
      modifier = Modifier
        .fillMaxWidth()
        .clip(RoundedCornerShape(16.dp))
        .background(cardBg)
        .border(1.dp, cardBorder, RoundedCornerShape(16.dp))
        .padding(16.dp),
      verticalArrangement = Arrangement.spacedBy(12.dp),
    ) {
      // Mô tả chế độ & an toàn Offline LAN
      Text(
        text = if (effectiveOffline) {
          "Chế độ điều khiển cục bộ ngoại tuyến qua mạng LAN: chỉ hỗ trợ lệnh cơ bản, dùng TTS cục bộ khi phát phản hồi, chặn mở cửa chính an toàn."
        } else {
          "Nói trực tiếp để điều khiển thiết bị trong nhà (PCM 16kHz · Aoede 24kHz)."
        },
        color = if (effectiveOffline) V1Amber else textSecondary,
        fontSize = 13.sp,
        fontWeight = if (effectiveOffline) FontWeight.Medium else FontWeight.Normal,
      )

      // Thanh trạng thái Gemini Live + Aoede 24kHz + Offline LAN
      Column(
        modifier = Modifier
          .fillMaxWidth()
          .clip(RoundedCornerShape(12.dp))
          .background(bgDark)
          .border(1.dp, cardBorder, RoundedCornerShape(12.dp))
          .padding(horizontal = 12.dp, vertical = 10.dp),
        verticalArrangement = Arrangement.spacedBy(6.dp),
      ) {
        Row(
          modifier = Modifier.fillMaxWidth(),
          horizontalArrangement = Arrangement.SpaceBetween,
          verticalAlignment = Alignment.CenterVertically,
        ) {
          Row(
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(6.dp),
          ) {
            Box(
              modifier = Modifier
                .size(8.dp)
                .clip(CircleShape)
                .background(
                  when {
                    effectiveOffline -> V1Amber
                    geminiConnected -> Color(0xFF15803D)
                    else -> textSecondary
                  }
                ),
            )
            Text(
              text = when {
                effectiveOffline -> "Gemini Live: Ngoại tuyến LAN"
                geminiConnected -> if (geminiModel.isNotBlank()) {
                  "Gemini Live: $geminiModel"
                } else {
                  "Gemini Live: Sẵn sàng"
                }
                else -> "Gemini Live: Dự phòng HTTP"
              },
              color = textPrimary,
              fontSize = 12.sp,
              fontWeight = FontWeight.SemiBold,
            )
          }

          Text(
            text = when {
              effectiveOffline -> "TTS cục bộ"
              lastAudioWasAoede -> "Aoede 24kHz"
              effectiveTtsEnabled -> "Aoede 24kHz"
              else -> "Tắt loa"
            },
            color = if (effectiveOffline) V1Amber else accentCyan,
            fontSize = 11.sp,
            fontWeight = FontWeight.SemiBold,
          )
        }

        if (effectiveOffline) {
          Text(
            text = "Bảo mật ngoại tuyến: luôn chặn lệnh mở cửa chính và dùng TTS cục bộ khi không có máy chủ.",
            color = V1Amber,
            fontSize = 11.sp,
          )
        }
      }

      // Banner xác nhận thao tác từ giọng nói (2 bước)
      if (pendingConf != null && vm != null) {
        Column(
          modifier = Modifier
            .fillMaxWidth()
            .clip(RoundedCornerShape(12.dp))
            .background(V1AmberSoft)
            .border(1.dp, Color(0xFFE5C496), RoundedCornerShape(12.dp))
            .padding(12.dp),
          verticalArrangement = Arrangement.spacedBy(8.dp),
        ) {
          Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.SpaceBetween,
            verticalAlignment = Alignment.CenterVertically,
          ) {
            Text(
              text = "Xác nhận thao tác từ giọng nói",
              color = V1Amber,
              fontSize = 13.sp,
              fontWeight = FontWeight.SemiBold,
            )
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
            fontSize = 13.sp,
          )
          Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.spacedBy(8.dp),
          ) {
            Button(
              onClick = { vm.confirmPendingAction(true) },
              colors = ButtonDefaults.buttonColors(containerColor = accentCyan),
              shape = RoundedCornerShape(8.dp),
              modifier = Modifier.weight(1f).height(40.dp),
            ) {
              Text("Đồng ý", color = Color.White, fontSize = 13.sp, fontWeight = FontWeight.SemiBold)
            }
            Button(
              onClick = { vm.confirmPendingAction(false) },
              colors = ButtonDefaults.buttonColors(containerColor = cardBg, contentColor = V1Red),
              shape = RoundedCornerShape(8.dp),
              modifier = Modifier
                .weight(1f)
                .height(40.dp)
                .border(1.dp, Color(0xFFF3B4B2), RoundedCornerShape(8.dp)),
            ) {
              Text("Hủy", fontSize = 13.sp, fontWeight = FontWeight.Medium)
            }
          }
        }
      }

      // Khung trạng thái lắng nghe + RMS sóng âm + Echo Guard
      if (!effectiveOffline) {
        Column(
          modifier = Modifier
            .fillMaxWidth()
            .clip(RoundedCornerShape(12.dp))
            .background(if (echoGuardActive) V1AmberSoft else bgDark)
            .border(
              1.dp,
              when {
                echoGuardActive -> Color(0xFFE5C496)
                effectiveListening -> Color(0xFF15803D)
                else -> cardBorder
              },
              RoundedCornerShape(12.dp),
            )
            .padding(horizontal = 12.dp, vertical = 10.dp),
          verticalArrangement = Arrangement.spacedBy(6.dp),
        ) {
          Row(
            modifier = Modifier.fillMaxWidth(),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.SpaceBetween,
          ) {
            Row(
              verticalAlignment = Alignment.CenterVertically,
              horizontalArrangement = Arrangement.spacedBy(8.dp),
            ) {
              Box(
                modifier = Modifier
                  .size(8.dp)
                  .clip(CircleShape)
                  .background(
                    when {
                      echoGuardActive -> V1Amber
                      effectiveListening -> Color(0xFF15803D)
                      else -> accentCyan
                    }
                  ),
              )
              Text(
                text = when {
                  echoGuardActive -> "Echo Guard: đang chặn mic khi Aoede phát"
                  effectiveListening -> "Đang thu âm 16kHz PCM"
                  isVoiceBusy -> "Đang xử lý lệnh..."
                  else -> "Nói trực tiếp để điều khiển"
                },
                color = when {
                  echoGuardActive -> V1Amber
                  effectiveListening -> Color(0xFF15803D)
                  else -> accentCyan
                },
                fontSize = 13.sp,
                fontWeight = FontWeight.SemiBold,
              )
            }

            if (effectiveListening) {
              Text(
                text = formattedTimer,
                color = textPrimary,
                fontSize = 12.sp,
                fontWeight = FontWeight.SemiBold,
              )
            }
          }

          if (effectiveListening) {
            Row(
              modifier = Modifier
                .fillMaxWidth()
                .height(34.dp),
              horizontalArrangement = Arrangement.Center,
              verticalAlignment = Alignment.CenterVertically,
            ) {
              waveBars.forEach { level ->
                val barH = (6f + level * 26f).coerceIn(5f, 32f)
                Box(
                  modifier = Modifier
                    .padding(horizontal = 2.dp)
                    .width(4.dp)
                    .height(barH.dp)
                    .clip(RoundedCornerShape(3.dp))
                    .background(if (echoGuardActive) V1Amber else accentCyan),
                )
              }
            }
            if (liveTranscript.isNotBlank()) {
              Text(
                text = "Đang nghe: \"$liveTranscript\"",
                color = textPrimary,
                fontSize = 12.sp,
              )
            } else if (engineStatus.isNotBlank()) {
              Text(
                text = engineStatus,
                color = textSecondary,
                fontSize = 11.sp,
              )
            }
          } else {
            Text(
              text = "VD: \"Bật đèn phòng khách\", \"Mở cửa chính\"",
              color = textSecondary,
              fontSize = 11.sp,
            )
          }
        }
      }

      if (effectiveOffline) {
        OutlinedTextField(
          value = effectiveBoardHost,
          onValueChange = {
            if (vm != null) vm.saveOfflineLanHost(it) else onBoardLanHostChange(it)
          },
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

      if (!effectiveOffline && (effectiveTier <= 0 || effectiveTier >= 99)) {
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
            fontWeight = FontWeight.Normal,
          )
        }
        Button(
          onClick = onNavigateToAuth,
          colors = ButtonDefaults.buttonColors(containerColor = accentCyan),
          shape = RoundedCornerShape(10.dp),
          modifier = Modifier.fillMaxWidth().height(44.dp),
        ) {
          Text(
            text = "Đăng nhập tài khoản",
            color = Color.White,
            fontSize = 13.sp,
            fontWeight = FontWeight.Medium,
          )
        }
      } else {
        // Cảnh báo quyền RECORD_AUDIO hoặc lỗi mic nếu có
        if (!hasMicPermission && vm != null) {
          Row(
            modifier = Modifier
              .fillMaxWidth()
              .clip(RoundedCornerShape(10.dp))
              .background(V1RedSoft)
              .border(1.dp, Color(0xFFF3B4B2), RoundedCornerShape(10.dp))
              .padding(horizontal = 12.dp, vertical = 8.dp),
            horizontalArrangement = Arrangement.SpaceBetween,
            verticalAlignment = Alignment.CenterVertically,
          ) {
            Text(
              text = "Chưa cấp quyền micro (RECORD_AUDIO)",
              color = V1Red,
              fontSize = 12.sp,
              modifier = Modifier.weight(1f),
            )
            Button(
              onClick = { permissionLauncher.launch(Manifest.permission.RECORD_AUDIO) },
              colors = ButtonDefaults.buttonColors(containerColor = accentCyan),
              shape = RoundedCornerShape(8.dp),
              contentPadding = PaddingValues(horizontal = 10.dp, vertical = 6.dp),
            ) {
              Text("Cấp quyền", color = Color.White, fontSize = 11.sp)
            }
          }
        } else if (localMicNote.isNotBlank() || engineError.isNotBlank()) {
          Text(
            text = localMicNote.ifBlank { engineError },
            color = V1Red,
            fontSize = 12.sp,
          )
        }

        // Vùng kết quả: khi trống hiện "Chưa có lệnh"; khi có nội dung hiện "Bạn nói" / "Phản hồi"
        if (!effectiveHasResult) {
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
              fontWeight = FontWeight.Normal,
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
              text = effectiveLastSpoken.ifBlank { "(Âm thanh 16kHz PCM)" },
              color = textPrimary,
              fontSize = 13.sp,
              fontWeight = FontWeight.Normal,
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
            Row(
              modifier = Modifier.fillMaxWidth(),
              horizontalArrangement = Arrangement.SpaceBetween,
              verticalAlignment = Alignment.CenterVertically,
            ) {
              Text(
                text = "Phản hồi",
                color = textSecondary,
                fontSize = 11.sp,
                fontWeight = FontWeight.Medium,
              )
              if (lastAudioWasAoede && !effectiveOffline) {
                Text(
                  text = "Aoede 24kHz",
                  color = accentCyan,
                  fontSize = 10.sp,
                  fontWeight = FontWeight.SemiBold,
                )
              }
            }
            Text(
              text = effectiveReply,
              color = textPrimary,
              fontSize = 13.sp,
              fontWeight = FontWeight.Normal,
            )
          }
        }

        // Nút mic chính: "Bắt đầu nói" -> "Dừng và gửi" khi đang thu -> "Thử lại" khi lỗi
        Row(
          modifier = Modifier.fillMaxWidth(),
          horizontalArrangement = Arrangement.spacedBy(8.dp),
        ) {
          Button(
            onClick = { handleMainMicClick() },
            colors = ButtonDefaults.buttonColors(
              containerColor = if (effectiveListening) Color(0xFF15803D) else accentCyan,
            ),
            shape = RoundedCornerShape(12.dp),
            contentPadding = PaddingValues(horizontal = 16.dp, vertical = 12.dp),
            modifier = Modifier.weight(1f).height(48.dp),
          ) {
            Row(
              verticalAlignment = Alignment.CenterVertically,
              horizontalArrangement = Arrangement.spacedBy(8.dp),
            ) {
              LineIcon("mic", Color.White, 18)
              Text(
                text = when {
                  effectiveListening -> "Dừng và gửi"
                  effectiveMicError -> "Thử lại"
                  else -> "Bắt đầu nói"
                },
                color = Color.White,
                fontSize = 13.sp,
                fontWeight = FontWeight.Medium,
              )
            }
          }

          if (vm != null && engineIsRecording) {
            Button(
              onClick = {
                stopAuxiliarySpeechRecognizer()
                audioEngine.cancelRecording()
                liveTranscript = ""
              },
              colors = ButtonDefaults.buttonColors(containerColor = cardBg, contentColor = textPrimary),
              shape = RoundedCornerShape(12.dp),
              contentPadding = PaddingValues(horizontal = 14.dp, vertical = 12.dp),
              modifier = Modifier
                .height(48.dp)
                .border(1.dp, cardBorder, RoundedCornerShape(12.dp)),
            ) {
              Text("Hủy", fontSize = 13.sp, fontWeight = FontWeight.Medium)
            }
          }
        }
      }

      // Form nhập lệnh + nút phụ "Gửi"
      Row(
        modifier = Modifier.fillMaxWidth(),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(8.dp),
      ) {
        OutlinedTextField(
          value = voiceInput,
          onValueChange = onVoiceInputChange,
          placeholder = { Text("Nhập lệnh", fontSize = 13.sp, maxLines = 1) },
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
          onClick = {
            val clean = voiceInput.trim()
            if (clean.isNotEmpty()) {
              if (vm != null) {
                onVoiceInputChange("")
                vm.sendTextCommand(clean)
              } else {
                onSendVoiceCommand(clean)
              }
            }
          },
          colors = ButtonDefaults.buttonColors(containerColor = cardBg),
          shape = RoundedCornerShape(10.dp),
          contentPadding = PaddingValues(horizontal = 16.dp, vertical = 14.dp),
          modifier = Modifier.border(1.dp, cardBorder, RoundedCornerShape(10.dp)),
        ) {
          Text(
            text = "Gửi",
            color = textPrimary,
            fontWeight = FontWeight.Medium,
            fontSize = 13.sp,
          )
        }
      }

      // Switch "Đọc phản hồi" (Aoede 24kHz khi online / TTS cục bộ khi offline LAN)
      Row(
        modifier = Modifier.fillMaxWidth(),
        horizontalArrangement = Arrangement.SpaceBetween,
        verticalAlignment = Alignment.CenterVertically,
      ) {
        Column(modifier = Modifier.weight(1f)) {
          Text(
            text = "Đọc phản hồi",
            color = textPrimary,
            fontSize = 13.sp,
            fontWeight = FontWeight.Medium,
          )
          Text(
            text = if (effectiveOffline) {
              "Ngoại tuyến LAN: chỉ dùng TTS cục bộ"
            } else {
              "Ưu tiên giọng Aoede 24kHz từ máy chủ"
            },
            color = textSecondary,
            fontSize = 11.sp,
          )
        }
        Switch(
          checked = effectiveTtsEnabled,
          onCheckedChange = { enabled ->
            if (vm != null) vm.setSpeakingReplyEnabled(enabled) else onTtsToggle(enabled)
          },
          colors = SwitchDefaults.colors(
            checkedThumbColor = Color.White,
            checkedTrackColor = accentCyan,
            uncheckedThumbColor = textSecondary,
            uncheckedTrackColor = cardBorder,
          ),
        )
      }

      if (effectiveConversation.isNotEmpty()) {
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
            text = "Lịch sử hội thoại (${effectiveConversation.size} lượt)",
            color = textSecondary,
            fontSize = 11.sp,
            fontWeight = FontWeight.Medium,
          )
          effectiveConversation.take(12).forEach { (uMsg, aiMsg) ->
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
