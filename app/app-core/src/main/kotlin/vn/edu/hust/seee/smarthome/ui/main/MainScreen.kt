package vn.edu.hust.seee.smarthome.ui.main

import android.Manifest
import android.app.NotificationChannel
import android.app.NotificationManager
import android.content.Context
import android.content.pm.PackageManager
import android.media.AudioAttributes
import android.media.MediaPlayer
import android.os.Build
import android.speech.tts.TextToSpeech
import android.speech.tts.UtteranceProgressListener
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.SnackbarHost
import androidx.compose.material3.SnackbarHostState
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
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
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.core.app.NotificationCompat
import androidx.core.content.ContextCompat
import androidx.lifecycle.viewmodel.compose.viewModel
import androidx.navigation3.runtime.NavKey
import java.util.Locale
import java.util.concurrent.atomic.AtomicReference
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import vn.edu.hust.seee.smarthome.audio.VoiceAudioEngine
import vn.edu.hust.seee.smarthome.theme.V1Accent
import vn.edu.hust.seee.smarthome.theme.V1Amber
import vn.edu.hust.seee.smarthome.theme.V1Card
import vn.edu.hust.seee.smarthome.theme.V1Ink
import vn.edu.hust.seee.smarthome.theme.V1Line
import vn.edu.hust.seee.smarthome.theme.V1Muted
import vn.edu.hust.seee.smarthome.theme.V1Page
import vn.edu.hust.seee.smarthome.theme.V1Red
import vn.edu.hust.seee.smarthome.ui.main.components.BottomTabItem
import vn.edu.hust.seee.smarthome.ui.main.models.PendingConfirmationState
import vn.edu.hust.seee.smarthome.ui.main.tabs.AccountScreenTab
import vn.edu.hust.seee.smarthome.ui.main.tabs.DevicesScreenTab
import vn.edu.hust.seee.smarthome.ui.main.tabs.HomeScreenTab
import vn.edu.hust.seee.smarthome.ui.main.tabs.VoiceScreenTab

internal const val SMARTHOME_ALERT_CHANNEL_ID = "smarthome_high_alerts"

internal fun ensureSmartHomeNotificationChannel(context: Context) {
  if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
    val manager = context.getSystemService(Context.NOTIFICATION_SERVICE) as? NotificationManager ?: return
    val channel = NotificationChannel(
      SMARTHOME_ALERT_CHANNEL_ID,
      "Cảnh báo & Hẹn giờ Nhà Thông Minh",
      NotificationManager.IMPORTANCE_HIGH,
    ).apply {
      description = "Thông báo trạng thái thiết bị, cảnh báo an ninh và nhắc hẹn giờ"
      enableVibration(true)
    }
    manager.createNotificationChannel(channel)
  }
}

private fun pushPhoneNotification(
  context: Context,
  title: String,
  body: String,
  notificationId: Int = (System.currentTimeMillis() % 10000).toInt(),
) {
  try {
    ensureSmartHomeNotificationChannel(context)
    if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
      val granted = ContextCompat.checkSelfPermission(
        context,
        Manifest.permission.POST_NOTIFICATIONS,
      ) == PackageManager.PERMISSION_GRANTED
      if (!granted) return
    }
    val manager = context.getSystemService(Context.NOTIFICATION_SERVICE) as? NotificationManager ?: return
    val builder = NotificationCompat.Builder(context, SMARTHOME_ALERT_CHANNEL_ID)
      .setSmallIcon(android.R.drawable.ic_lock_idle_alarm)
      .setContentTitle(title)
      .setContentText(body)
      .setStyle(NotificationCompat.BigTextStyle().bigText(body))
      .setPriority(NotificationCompat.PRIORITY_HIGH)
      .setDefaults(NotificationCompat.DEFAULT_ALL)
      .setAutoCancel(true)
    manager.notify(notificationId, builder.build())
  } catch (_: Exception) {}
}

@Composable
fun MainScreen(
  onItemClick: (NavKey) -> Unit = {},
  modifier: Modifier = Modifier,
  viewModel: MainScreenViewModel? = null,
) {
  val context = LocalContext.current
  val vm: MainScreenViewModel = viewModel ?: viewModel(
    factory = MainScreenViewModelFactory(context.applicationContext),
  )
  val appState by vm.appState.collectAsState()
  val scope = rememberCoroutineScope()
  val snackbarHostState = remember { SnackbarHostState() }

  val bgDark = V1Page
  val cardBg = V1Card
  val cardBorder = V1Line
  val accentCyan = V1Accent
  val accentAmber = V1Amber
  val accentRed = V1Red
  val textPrimary = V1Ink
  val textSecondary = V1Muted

  var currentTab by remember { mutableIntStateOf(0) }
  var showVoiceSheet by remember { mutableStateOf(false) }
  var selectedRoomFilter by remember { mutableStateOf("Tất cả") }
  var accountSubScreen by remember { mutableStateOf("menu") }
  var loginSubScreen by remember { mutableStateOf("auth") }
  var showTechLogs by remember { mutableStateOf(false) }

  var authEmailInput by remember { mutableStateOf("") }
  var authPasswordInput by remember { mutableStateOf("") }
  var authOtpInput by remember { mutableStateOf("") }
  var allowlistTargetEmail by remember { mutableStateOf("") }
  var newMemberName by remember { mutableStateOf("Khách mời") }
  var guestQrDuration by remember { mutableStateOf("1d") }
  var guestPinInput by remember { mutableStateOf("") }
  var guestPinConfirmInput by remember { mutableStateOf("") }

  var voiceInput by remember { mutableStateOf("") }
  var textToSpeech by remember { mutableStateOf<TextToSpeech?>(null) }
  val activeMediaPlayer = remember { AtomicReference<MediaPlayer?>(null) }

  val notificationPermissionLauncher = rememberLauncherForActivityResult(
    ActivityResultContracts.RequestPermission()
  ) { _ -> }

  LaunchedEffect(Unit) {
    ensureSmartHomeNotificationChannel(context)
    vm.bootstrapSession()
    lateinit var tts: TextToSpeech
    tts = TextToSpeech(context) { status ->
      if (status == TextToSpeech.SUCCESS) {
        tts.language = Locale.forLanguageTag("vi-VN")
      }
    }
    tts.setOnUtteranceProgressListener(object : UtteranceProgressListener() {
      override fun onStart(utteranceId: String?) {
        VoiceAudioEngine.markGlobalAiSpeakingWindow(15000L)
      }

      override fun onDone(utteranceId: String?) {
        VoiceAudioEngine.markGlobalAiSpeakingWindow(0L, clampToCurrent = true)
      }

      @Deprecated("Deprecated in Java")
      override fun onError(utteranceId: String?) {
        VoiceAudioEngine.markGlobalAiSpeakingWindow(0L, clampToCurrent = true)
      }

      override fun onError(utteranceId: String?, errorCode: Int) {
        VoiceAudioEngine.markGlobalAiSpeakingWindow(0L, clampToCurrent = true)
      }
    })
    textToSpeech = tts
  }

  DisposableEffect(Unit) {
    onDispose {
      vm.stopRealtime()
      VoiceAudioEngine.stopGlobalPlayback()
      activeMediaPlayer.getAndSet(null)?.let { mp ->
        runCatching { mp.stop() }
        runCatching { mp.release() }
      }
      runCatching {
        textToSpeech?.stop()
        textToSpeech?.shutdown()
      }
    }
  }

  // Ticker 1s duy nhất cho countdown OTP, Rate-limit 429, Pending Confirmation 20s & Timers
  val needsTick = appState.isAuthenticated ||
    appState.pendingConfirmation != null ||
    appState.otpCooldownSeconds > 0 ||
    appState.rateLimitRemainingSeconds > 0 ||
    appState.activeTimers.isNotEmpty()
  LaunchedEffect(needsTick) {
    while (needsTick) {
      delay(1000L)
      vm.tickOneSecond()
    }
  }

  // Khi vừa xác thực thành công, reset loginSubScreen về auth, đóng subscreen auth/qr và xin quyền thông báo (Android 13+)
  LaunchedEffect(appState.isAuthenticated) {
    if (appState.isAuthenticated) {
      loginSubScreen = "auth"
      if (accountSubScreen == "auth" || accountSubScreen == "qr_scanner" || accountSubScreen == "forgot_otp") {
        accountSubScreen = "menu"
      }
      if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
        val notifGranted = ContextCompat.checkSelfPermission(
          context,
          Manifest.permission.POST_NOTIFICATIONS,
        ) == PackageManager.PERMISSION_GRANTED
        if (!notifGranted) {
          notificationPermissionLauncher.launch(Manifest.permission.POST_NOTIFICATIONS)
        }
      }
    }
  }

  fun playBundledViTtsAsset(text: String) {
    val t = text.lowercase(Locale.getDefault())
    val assetName = when {
      t.contains("lần nữa") || t.contains("không trả lời bạn") -> "stranger_blocked_2.mp3"
      t.contains("không có quyền điều khiển ngôi nhà") -> "rest_stranger_blocked.mp3"
      t.contains("người lạ") || t.contains("chưa có quyền") -> "stranger_blocked.mp3"
      t.contains("trùng giọng") -> "duplicate_voice.mp3"
      t.contains("hết hạn") -> "voice_expired.mp3"
      t.contains("quá nhanh") -> "rate_limited.mp3"
      t.contains("chỉ chủ nhà") -> "tier2_permission_denied.mp3"
      t.contains("tiếng ồn") -> "vad_noise_blocked.mp3"
      t.contains("khẩu lệnh tiếng việt") -> "vad_blocked.mp3"
      t.contains("cửa") && (t.contains("mở") || t.contains("bật")) -> "open_main_door.mp3"
      t.contains("cửa") && (t.contains("đóng") || t.contains("tắt") || t.contains("khóa")) -> "close_main_door.mp3"
      t.contains("đèn phòng khách") && t.contains("tắt") -> "turn_off_living_room_light.mp3"
      t.contains("đèn phòng khách") -> "turn_on_living_room_light.mp3"
      t.contains("đèn phòng ngủ") && t.contains("tắt") -> "turn_off_bedroom_light.mp3"
      t.contains("đèn phòng ngủ") -> "turn_on_bedroom_light.mp3"
      else -> "stranger_blocked.mp3"
    }
    scope.launch(Dispatchers.IO) {
      activeMediaPlayer.getAndSet(null)?.let { oldPlayer ->
        runCatching { oldPlayer.stop() }
        runCatching { oldPlayer.release() }
      }
      var mp: MediaPlayer? = null
      try {
        context.assets.openFd("tts_vi/$assetName").use { afd ->
          val player = MediaPlayer()
          mp = player
          player.setAudioAttributes(
            AudioAttributes.Builder()
              .setUsage(AudioAttributes.USAGE_MEDIA)
              .setContentType(AudioAttributes.CONTENT_TYPE_SPEECH)
              .build()
          )
          player.setDataSource(afd.fileDescriptor, afd.startOffset, afd.length)
          player.setOnCompletionListener { p ->
            activeMediaPlayer.compareAndSet(p, null)
            runCatching { p.release() }
          }
          player.setOnErrorListener { p, _, _ ->
            activeMediaPlayer.compareAndSet(p, null)
            runCatching { p.release() }
            true
          }
          player.prepare()
          val durMs = runCatching { player.duration.toLong() }.getOrDefault(3000L).coerceIn(800L, 10000L)
          VoiceAudioEngine.markGlobalAiSpeakingWindow(durMs)
          activeMediaPlayer.set(player)
          player.start()
          mp = null
        }
      } catch (_: Exception) {
        mp?.let { failed ->
          activeMediaPlayer.compareAndSet(failed, null)
          runCatching { failed.release() }
        }
      }
    }
  }

  fun speakWithLocalFallback(text: String) {
    if (text.isBlank()) return
    val ttsRes = textToSpeech?.speak(
      text,
      TextToSpeech.QUEUE_FLUSH,
      null,
      "smarthome_tts_${System.currentTimeMillis()}",
    ) ?: TextToSpeech.ERROR
    if (ttsRes != TextToSpeech.SUCCESS) {
      playBundledViTtsAsset(text)
    }
  }

  LaunchedEffect(vm) {
    launch {
      vm.qrRedeemSuccessEvents.collect {
        loginSubScreen = "auth"
        accountSubScreen = "menu"
        currentTab = 0
      }
    }
    launch {
      vm.sirenAlertEvents.collect { ev ->
        pushPhoneNotification(context, ev.title, ev.message)
      }
    }
    launch {
      vm.snackbarEvents.collect { ev ->
        runCatching {
          snackbarHostState.currentSnackbarData?.dismiss()
          snackbarHostState.showSnackbar(ev.message)
        }
      }
    }
    launch {
      vm.voicePlaybackEvents.collect { ev ->
        if (!appState.isSpeakingReplyEnabled) return@collect
        runCatching { textToSpeech?.stop() }
        activeMediaPlayer.getAndSet(null)?.let { oldPlayer ->
          runCatching { oldPlayer.stop() }
          runCatching { oldPlayer.release() }
        }
        if (ev.pcm24kB64.isNotBlank()) {
          val played = VoiceAudioEngine.playPcm24kBase64WithEchoGuard(ev.pcm24kB64)
          if (!played && (ev.isOfflineFallback || appState.isOfflineLanMode) && ev.text.isNotBlank()) {
            speakWithLocalFallback(ev.text)
          }
        } else if (ev.text.isNotBlank() && (ev.isOfflineFallback || appState.isOfflineLanMode)) {
          speakWithLocalFallback(ev.text)
        }
      }
    }
  }

  val micPermissionLauncher = rememberLauncherForActivityResult(
    ActivityResultContracts.RequestPermission()
  ) { _ -> }

  LaunchedEffect(currentTab, showVoiceSheet, appState.isAuthenticated) {
    if (appState.isAuthenticated && (currentTab == 2 || showVoiceSheet)) {
      val granted = ContextCompat.checkSelfPermission(
        context,
        Manifest.permission.RECORD_AUDIO,
      ) == PackageManager.PERMISSION_GRANTED
      if (!granted) {
        micPermissionLauncher.launch(Manifest.permission.RECORD_AUDIO)
      }
    }
  }

  val visibleHardwareDevices = remember(
    appState.isAuthenticated,
    appState.selectedTier,
    appState.allowedDeviceIds,
    appState.devices,
  ) {
    appState.visibleDevices().map { it.toHardwareDevice() }
  }

  val topBarTitle = if (!appState.isAuthenticated) {
    when (loginSubScreen) {
      "qr_scanner" -> "Quét mã QR"
      "forgot_otp" -> "Quên mật khẩu"
      else -> "Smart Home Voice AI"
    }
  } else {
    when (currentTab) {
      0 -> "Nhà của tôi"
      1 -> "Thiết bị"
      2 -> "Giọng nói"
      else -> when (accountSubScreen) {
        "auth" -> "Xác thực & Tài khoản"
        "guest" -> "Mời khách"
        "qr_scanner" -> "Quét mã QR"
        "forgot_otp" -> "Quên / Đổi mật khẩu"
        "logs" -> "Nhật ký"
        "settings" -> "Cài đặt"
        else -> "Tài khoản"
      }
    }
  }

  val topBarSubtitle = if (!appState.isAuthenticated) {
    when (loginSubScreen) {
      "qr_scanner" -> "Quét lời mời từ Chủ nhà để truy cập"
      "forgot_otp" -> "Khôi phục mật khẩu bằng mã OTP 6 số qua Gmail"
      else -> "Đăng nhập hoặc quét mã QR mời khách để tiếp tục"
    }
  } else {
    when (currentTab) {
      0 -> "Theo dõi trạng thái trong nhà · ${appState.roleLabel}"
      1 -> "Điều khiển các thiết bị trong nhà"
      2 -> if (appState.isOfflineLanMode) {
        "Điều khiển cục bộ ngoại tuyến qua mạng LAN."
      } else {
        "Nói trực tiếp để điều khiển thiết bị trong nhà."
      }
      else -> when (accountSubScreen) {
        "auth" -> "Email, mật khẩu và OTP bảo mật"
        "guest" -> "Chọn thời hạn và quyền truy cập"
        "qr_scanner" -> "Quét lời mời từ Chủ nhà"
        "forgot_otp" -> "Nhập mã 6 số đã gửi tới Gmail"
        "logs" -> "Nhật ký hoạt động hệ thống"
        "settings" -> "Cài đặt kết nối và hệ thống"
        else -> "Hồ sơ và quyền truy cập"
      }
    }
  }

  val showBackInTopBar = if (!appState.isAuthenticated) {
    loginSubScreen != "auth"
  } else {
    currentTab == 3 && accountSubScreen != "menu"
  }

  CompositionLocalProvider(LocalSmartHomeViewModel provides vm) {
    Box(modifier = modifier.fillMaxSize()) {
      Column(
        modifier = Modifier
          .fillMaxSize()
          .background(bgDark),
      ) {
        // TOP APP BAR
        Column(
          modifier = Modifier
            .fillMaxWidth()
            .background(cardBg)
            .padding(horizontal = 16.dp, vertical = 14.dp),
        ) {
          Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.SpaceBetween,
            verticalAlignment = Alignment.CenterVertically,
          ) {
            Row(
              modifier = Modifier.weight(1f),
              verticalAlignment = Alignment.CenterVertically,
              horizontalArrangement = Arrangement.spacedBy(8.dp),
            ) {
              if (showBackInTopBar) {
                Box(
                  modifier = Modifier
                    .size(44.dp)
                    .clip(RoundedCornerShape(10.dp))
                    .clickable {
                      if (!appState.isAuthenticated) {
                        loginSubScreen = "auth"
                      } else {
                        accountSubScreen = "menu"
                      }
                    },
                  contentAlignment = Alignment.Center,
                ) {
                  LineIcon("chevron_left", textPrimary, 20)
                }
              }
              Text(
                text = topBarTitle,
                color = textPrimary,
                fontSize = if (showBackInTopBar) 18.sp else 21.sp,
                fontWeight = FontWeight.SemiBold,
                maxLines = 1,
                overflow = TextOverflow.Ellipsis,
                modifier = Modifier.weight(1f, fill = false),
              )
            }

            if (!appState.isAuthenticated || currentTab != 2) {
              val canToggleServer = appState.canToggleServerMode
              Row(
                modifier = Modifier
                  .clip(RoundedCornerShape(999.dp))
                  .background(cardBg)
                  .border(1.dp, cardBorder, RoundedCornerShape(999.dp))
                  .then(
                    if (canToggleServer) {
                      Modifier.clickable { vm.toggleServerMode() }
                    } else {
                      Modifier
                    }
                  )
                  .padding(horizontal = 10.dp, vertical = 6.dp),
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(6.dp),
              ) {
                Box(
                  modifier = Modifier
                    .size(7.dp)
                    .clip(CircleShape)
                    .background(
                      when {
                        !appState.isAuthenticated -> accentAmber
                        appState.serverSynced && appState.isOnlineMode && appState.boardOnline -> Color(0xFF15803D)
                        else -> accentRed
                      }
                    ),
                )
                Text(
                  text = when {
                    !appState.isAuthenticated -> "Chưa đăng nhập"
                    appState.serverSynced && appState.isOnlineMode && appState.boardOnline -> "Đã kết nối"
                    else -> "Mất kết nối"
                  },
                  color = textPrimary,
                  fontSize = 12.sp,
                  fontWeight = FontWeight.Medium,
                  maxLines = 1,
                )
                if (appState.isAuthenticated && !canToggleServer) {
                  LineIcon("lock", textSecondary, 12)
                }
              }
            }
          }

          Text(
            text = topBarSubtitle,
            color = textSecondary,
            fontSize = 12.sp,
            modifier = Modifier.padding(top = 2.dp),
          )
        }

        Box(modifier = Modifier.fillMaxWidth().height(1.dp).background(cardBorder))

        // NỘI DUNG CHÍNH: LOGIN GATE KHI CHƯA XÁC THỰC | SHELL 4 TAB KHI ĐÃ XÁC THỰC
        Column(
          modifier = Modifier
            .weight(1f)
            .fillMaxWidth()
            .verticalScroll(rememberScrollState())
            .padding(horizontal = 16.dp, vertical = 12.dp),
          verticalArrangement = Arrangement.spacedBy(12.dp),
        ) {
          if (!appState.isAuthenticated) {
            // LOGIN GATE BANNER
            Column(
              modifier = Modifier
                .fillMaxWidth()
                .clip(RoundedCornerShape(14.dp))
                .background(cardBg)
                .border(1.dp, cardBorder, RoundedCornerShape(14.dp))
                .padding(12.dp),
              verticalArrangement = Arrangement.spacedBy(6.dp),
            ) {
              Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically,
              ) {
                Text(
                  text = if (appState.isBootstrapping) "Đang kiểm tra phiên đăng nhập..." else "Yêu cầu xác thực để điều khiển nhà",
                  color = textPrimary,
                  fontSize = 13.sp,
                  fontWeight = FontWeight.SemiBold,
                )
                LineIcon("shield", accentCyan, 16)
              }
              Text(
                text = "Máy chủ: ${appState.activeBaseUrl}",
                color = textSecondary,
                fontSize = 11.sp,
                maxLines = 1,
                overflow = TextOverflow.Ellipsis,
              )
              if (appState.rateLimitRemainingSeconds > 0) {
                Text(
                  text = "Giới hạn thao tác: vui lòng đợi ${appState.rateLimitRemainingSeconds}s",
                  color = accentRed,
                  fontSize = 11.sp,
                  fontWeight = FontWeight.Medium,
                )
              }
              if (appState.otpCooldownSeconds > 0) {
                Text(
                  text = "Có thể gửi lại mã OTP sau ${appState.otpCooldownSeconds}s",
                  color = accentAmber,
                  fontSize = 11.sp,
                  fontWeight = FontWeight.Medium,
                )
              }
            }

            if (!appState.isBootstrapping) {
              AccountScreenTab(
                accountSubScreen = loginSubScreen,
                onNavigateSubScreen = { target ->
                  loginSubScreen = if (target == "menu") "auth" else target
                },
                isAuthenticated = false,
                selectedTier = 0,
                onSelectTier = { _, _ -> },
                authEmail = authEmailInput,
                onAuthEmailChange = { authEmailInput = it },
                authPassword = authPasswordInput,
                onAuthPasswordChange = { authPasswordInput = it },
                authOtpInput = authOtpInput,
                onAuthOtpInputChange = { authOtpInput = it },
                authStepDone = appState.authStepDone,
                authStatusMessage = appState.authErrorMessage.ifBlank { appState.authStatusMessage },
                authStatusColor = if (appState.authErrorMessage.isNotBlank()) accentRed else accentCyan,
                allowlistTargetEmail = allowlistTargetEmail,
                onAllowlistTargetEmailChange = { allowlistTargetEmail = it },
                allowlistStatusMessage = appState.allowlistStatusMessage,
                allowlistStatusColor = if (appState.allowlistStatusIsError) accentRed else accentCyan,
                newMemberName = newMemberName,
                onNewMemberNameChange = { newMemberName = it },
                guestQrDuration = guestQrDuration,
                onGuestQrDurationChange = { guestQrDuration = it },
                guestPinInput = guestPinInput,
                onGuestPinInputChange = { guestPinInput = it },
                guestPinConfirmInput = guestPinConfirmInput,
                onGuestPinConfirmInputChange = { guestPinConfirmInput = it },
                guestNeedsPinSetup = appState.needsPinSetup,
                guestInviteToken = appState.latestCreatedInvite?.token.orEmpty(),
                guestInviteUrl = appState.latestCreatedInvite?.url.orEmpty(),
                guestInviteStatus = appState.guestInviteStatus,
                guestInviteIsError = appState.guestInviteIsError,
                onCreateGuestInvite = {
                  vm.createGuestInvite(
                    tier = 3,
                    durationCode = guestQrDuration,
                    pin = guestPinInput,
                    guestName = newMemberName,
                    pinConfirm = guestPinConfirmInput.takeIf { appState.needsPinSetup },
                  )
                },
                onSendResetOtp = { email -> vm.forgotPasswordSendOtp(email) },
                onVerifyResetOtp = { email, otp -> vm.verifyForgotOtp(email, otp) },
                onConfirmResetPassword = { email, otp, newPwd, confPwd ->
                  vm.resetForgotPassword(email, otp, newPwd, confPwd)
                },
                historyLogs = appState.historyLogs,
                showTechLogs = showTechLogs,
                onToggleTechLogs = { showTechLogs = !showTechLogs },
                lastDetectedF0 = 0.0,
                lastCosineScore = 0.0,
                lastSyncTime = appState.lastSyncTime,
                onPerformRegister = {
                  vm.registerAccount(
                    email = authEmailInput,
                    displayName = authEmailInput.substringBefore('@'),
                    password = authPasswordInput,
                    confirmPassword = authPasswordInput,
                  )
                },
                onPerformLayer1Login = { vm.layer1Login(authEmailInput, authPasswordInput) },
                onPerformLayer2OtpVerify = {
                  vm.verifyLayer2Otp(
                    email = authEmailInput.ifBlank { appState.pendingOtpEmail },
                    otpCode = authOtpInput,
                  )
                },
                onSubmitAddFamilyEmail = {
                  vm.addFamilyEmail(allowlistTargetEmail, targetTier = 2) {
                    allowlistTargetEmail = ""
                  }
                },
                onLogout = {},
                onQrCodeScanned = { code -> vm.redeemGuestInvite(code) },
                accentCyan = accentCyan,
                accentRed = accentRed,
                cardBg = cardBg,
                cardBorder = cardBorder,
                bgDark = bgDark,
                textPrimary = textPrimary,
                textSecondary = textSecondary,
              )

              if (loginSubScreen == "auth") {
                Button(
                  onClick = { loginSubScreen = "forgot_otp" },
                  colors = ButtonDefaults.buttonColors(containerColor = cardBg, contentColor = textPrimary),
                  shape = RoundedCornerShape(10.dp),
                  modifier = Modifier
                    .fillMaxWidth()
                    .height(42.dp)
                    .border(1.dp, cardBorder, RoundedCornerShape(10.dp)),
                ) {
                  Text("Quên mật khẩu", fontSize = 13.sp, fontWeight = FontWeight.Medium)
                }
              }
            }
          } else {
            when (currentTab) {
              0 -> HomeScreenTab(
                temperature = appState.sensors.temperatureC,
                humidity = appState.sensors.humidityPct.toInt(),
                soilMoisture = appState.sensors.soilMoisturePct.toInt(),
                soundDetected = appState.sensors.soundDetected,
                soundEventCount = appState.sensors.soundEventCount,
                isAuthenticated = appState.isAuthenticated,
                selectedTier = appState.selectedTier,
                visibleDevicesCount = visibleHardwareDevices.size,
                visibleDeviceIds = visibleHardwareDevices.map { it.serverId }.toSet(),
                deviceStates = appState.deviceStates,
                activeTimers = appState.activeTimers,
                accentCyan = accentCyan,
                cardBg = cardBg,
                cardBorder = cardBorder,
                bgDark = bgDark,
                textPrimary = textPrimary,
                textSecondary = textSecondary,
                onOpenVoiceSheet = { showVoiceSheet = true },
                onNavigateToDevices = { currentTab = 1 },
                onNavigateToAuth = { currentTab = 3; accountSubScreen = "auth" },
                onNavigateToQr = { currentTab = 3; accountSubScreen = "qr_scanner" },
                clockSchedules = appState.clockSchedules,
                automationRules = appState.automationRules,
                customScenes = appState.customScenes,
                onRunScene = { scene -> vm.runScene(scene.commandId) },
                boardOnline = appState.boardOnline && appState.serverSynced && appState.isOnlineMode,
                boardLastSeenVi = appState.boardLastSeenVi,
              )
              1 -> DevicesScreenTab(
                devices = visibleHardwareDevices,
                deviceStates = appState.deviceStates,
                selectedRoomFilter = selectedRoomFilter,
                onSelectRoomFilter = { selectedRoomFilter = it },
                onToggleDevice = { dev, newValue -> vm.toggleDevice(dev.serverId, newValue) },
                activeTimers = appState.activeTimers,
                onCreateTimerShortcut = { vm.createMobileSchedule("living_room_light", "turn_on", 10) },
                accentCyan = accentCyan,
                cardBg = cardBg,
                cardBorder = cardBorder,
                bgDark = bgDark,
                textPrimary = textPrimary,
                textSecondary = textSecondary,
                clockSchedules = appState.clockSchedules,
                automationRules = appState.automationRules,
                customScenes = appState.customScenes,
                automationStatusMessage = appState.automationStatusMessage,
                automationStatusIsError = appState.automationStatusIsError,
                onClearAutomationStatus = { vm.clearAutomationStatus() },
                onCreateTimer = { d, a, s, r ->
                  vm.createTimer(deviceId = d, action = a, seconds = s.toDouble(), repeat = r)
                },
                onDeleteTimer = { vm.deleteTimer(it) },
                onCreateSchedule = { d, a, t, ty, l ->
                  vm.createSchedule(deviceId = d, action = a, timeHhmm = t, scheduleType = ty, label = l)
                },
                onDeleteSchedule = { vm.deleteSchedule(it) },
                onCreateRule = { wd, ws, td, ta, l ->
                  vm.createSimpleRule(whenDeviceId = wd, whenState = ws, thenDeviceId = td, thenAction = ta, label = l)
                },
                onDeleteRule = { vm.deleteRule(it) },
                onCreateScene = { p, _, steps -> vm.createScene(p, steps) },
                onDeleteScene = { vm.deleteScene(it) },
                onRunScene = { vm.runScene(it.commandId) },
                accentRed = accentRed,
                isAuthenticated = appState.isAuthenticated,
                selectedTier = appState.selectedTier,
                onNavigateToAuth = { currentTab = 3; accountSubScreen = "auth" },
                onNavigateToQr = { currentTab = 3; accountSubScreen = "qr_scanner" },
                boardOnline = appState.boardOnline && appState.serverSynced && appState.isOnlineMode,
                boardLastSeenVi = appState.boardLastSeenVi,
                deviceBoardOnline = appState.deviceBoardOnline,
                deviceLastSeenVi = appState.deviceLastSeenVi,
                onDeviceOfflineTap = { dev ->
                  val ls = appState.deviceLastSeenVi[dev.serverId].orEmpty().ifBlank { appState.boardLastSeenVi }
                  val msg = if (ls.isNotBlank()) {
                    "${dev.name} hiện đang mất kết nối (lần cuối: $ls), chưa thể điều khiển qua máy chủ."
                  } else {
                    "${dev.name} hiện đang mất kết nối, chưa thể điều khiển qua máy chủ."
                  }
                  scope.launch {
                    runCatching {
                      snackbarHostState.currentSnackbarData?.dismiss()
                      snackbarHostState.showSnackbar(msg)
                    }
                  }
                },
              )
              2 -> VoiceScreenTab(
                selectedTier = appState.selectedTier,
                hasVoiceCommandResult = appState.lastVoiceTranscript.isNotBlank() || appState.voiceConversation.isNotEmpty(),
                lastSpokenText = appState.lastVoiceTranscript,
                speakerReply = appState.lastVoiceReply,
                voiceConversation = appState.voiceConversation,
                isListeningMic = false,
                micErrorState = false,
                voiceInput = voiceInput,
                onVoiceInputChange = { voiceInput = it },
                ttsEnabled = appState.isSpeakingReplyEnabled,
                onTtsToggle = { vm.setSpeakingReplyEnabled(it) },
                onMicButtonClick = {},
                onSendVoiceCommand = { cmd ->
                  voiceInput = ""
                  vm.sendTextCommand(cmd)
                },
                onNavigateToAuth = { currentTab = 3; accountSubScreen = "auth" },
                accentCyan = accentCyan,
                cardBg = cardBg,
                cardBorder = cardBorder,
                bgDark = bgDark,
                textPrimary = textPrimary,
                textSecondary = textSecondary,
                isOfflineLanMode = appState.isOfflineLanMode,
                boardLanHost = appState.offlineLanHost,
                onBoardLanHostChange = { vm.saveOfflineLanHost(it) },
              )
              else -> AccountScreenTab(
                accountSubScreen = accountSubScreen,
                onNavigateSubScreen = { accountSubScreen = it },
                isAuthenticated = appState.isAuthenticated,
                selectedTier = appState.selectedTier,
                onSelectTier = { _, _ -> },
                authEmail = authEmailInput,
                onAuthEmailChange = { authEmailInput = it },
                authPassword = authPasswordInput,
                onAuthPasswordChange = { authPasswordInput = it },
                authOtpInput = authOtpInput,
                onAuthOtpInputChange = { authOtpInput = it },
                authStepDone = appState.authStepDone,
                authStatusMessage = appState.authErrorMessage.ifBlank { appState.authStatusMessage },
                authStatusColor = if (appState.authErrorMessage.isNotBlank()) accentRed else accentCyan,
                allowlistTargetEmail = allowlistTargetEmail,
                onAllowlistTargetEmailChange = { allowlistTargetEmail = it },
                allowlistStatusMessage = appState.allowlistStatusMessage,
                allowlistStatusColor = if (appState.allowlistStatusIsError) accentRed else accentCyan,
                newMemberName = newMemberName,
                onNewMemberNameChange = { newMemberName = it },
                guestQrDuration = guestQrDuration,
                onGuestQrDurationChange = { guestQrDuration = it },
                guestPinInput = guestPinInput,
                onGuestPinInputChange = { guestPinInput = it },
                guestPinConfirmInput = guestPinConfirmInput,
                onGuestPinConfirmInputChange = { guestPinConfirmInput = it },
                guestNeedsPinSetup = appState.needsPinSetup,
                guestInviteToken = appState.latestCreatedInvite?.token.orEmpty(),
                guestInviteUrl = appState.latestCreatedInvite?.url.orEmpty(),
                guestInviteStatus = appState.guestInviteStatus,
                guestInviteIsError = appState.guestInviteIsError,
                onCreateGuestInvite = {
                  vm.createGuestInvite(
                    tier = 3,
                    durationCode = guestQrDuration,
                    pin = guestPinInput,
                    guestName = newMemberName,
                    pinConfirm = guestPinConfirmInput.takeIf { appState.needsPinSetup },
                  )
                },
                onSendResetOtp = { email -> vm.forgotPasswordSendOtp(email) },
                onVerifyResetOtp = { email, otp -> vm.verifyForgotOtp(email, otp) },
                onConfirmResetPassword = { email, otp, newPwd, confPwd ->
                  vm.resetForgotPassword(email, otp, newPwd, confPwd)
                },
                historyLogs = appState.historyLogs,
                showTechLogs = showTechLogs,
                onToggleTechLogs = { showTechLogs = !showTechLogs },
                lastDetectedF0 = 0.0,
                lastCosineScore = 0.0,
                lastSyncTime = appState.lastSyncTime,
                onPerformRegister = {
                  vm.registerAccount(
                    email = authEmailInput,
                    displayName = authEmailInput.substringBefore('@'),
                    password = authPasswordInput,
                    confirmPassword = authPasswordInput,
                  )
                },
                onPerformLayer1Login = { vm.layer1Login(authEmailInput, authPasswordInput) },
                onPerformLayer2OtpVerify = {
                  vm.verifyLayer2Otp(
                    email = authEmailInput.ifBlank { appState.pendingOtpEmail },
                    otpCode = authOtpInput,
                  )
                },
                onSubmitAddFamilyEmail = {
                  vm.addFamilyEmail(allowlistTargetEmail, targetTier = 2) {
                    allowlistTargetEmail = ""
                  }
                },
                onLogout = {
                  vm.logout()
                  authPasswordInput = ""
                  authOtpInput = ""
                  guestPinInput = ""
                  guestPinConfirmInput = ""
                  accountSubScreen = "menu"
                  loginSubScreen = "auth"
                  currentTab = 0
                },
                onQrCodeScanned = { code -> vm.redeemGuestInvite(code) },
                accentCyan = accentCyan,
                accentRed = accentRed,
                cardBg = cardBg,
                cardBorder = cardBorder,
                bgDark = bgDark,
                textPrimary = textPrimary,
                textSecondary = textSecondary,
              )
            }
          }
        }

        // BOTTOM NAVIGATION: chỉ hiển thị khi đã đăng nhập (ẩn hoàn toàn ở Login Gate)
        if (appState.isAuthenticated) {
          Box(modifier = Modifier.fillMaxWidth().height(1.dp).background(cardBorder))
          Row(
            modifier = Modifier
              .fillMaxWidth()
              .background(cardBg)
              .padding(horizontal = 8.dp, vertical = 6.dp),
            horizontalArrangement = Arrangement.spacedBy(4.dp),
          ) {
            BottomTabItem("Nhà", "home", currentTab == 0, accentCyan, { currentTab = 0 }, Modifier.weight(1f))
            BottomTabItem("Thiết bị", "grid", currentTab == 1, accentCyan, { currentTab = 1 }, Modifier.weight(1f))
            BottomTabItem("Giọng nói", "mic", currentTab == 2, accentCyan, { currentTab = 2 }, Modifier.weight(1f))
            BottomTabItem(
              label = "Tài khoản",
              iconKind = "user",
              selected = currentTab == 3,
              activeColor = accentCyan,
              onClick = { currentTab = 3; accountSubScreen = "menu" },
              modifier = Modifier.weight(1f),
            )
          }
        }
      }

      SnackbarHost(
        hostState = snackbarHostState,
        modifier = Modifier
          .align(Alignment.BottomCenter)
          .padding(horizontal = 16.dp, vertical = if (appState.isAuthenticated) 72.dp else 16.dp),
      )

      if (appState.isAuthenticated && showVoiceSheet) {
        VoiceBottomSheet(
          samplePhrase = "",
          roleLabel = appState.roleLabel,
          onStopRecording = { phrase ->
            showVoiceSheet = false
            if (phrase.isNotBlank()) {
              vm.sendTextCommand(phrase)
            }
          },
          onDismiss = { showVoiceSheet = false },
        )
      }

      val pending = appState.pendingConfirmation
      if (pending != null) {
        PendingConfirmationDialog(
          pending = pending,
          remainingSeconds = appState.pendingConfirmationRemainingSeconds,
          onCancel = { vm.confirmPendingAction(false) },
          onConfirm = { vm.confirmPendingAction(true) },
        )
      }
    }
  }
}

@Composable
private fun PendingConfirmationDialog(
  pending: PendingConfirmationState,
  remainingSeconds: Int,
  onCancel: () -> Unit,
  onConfirm: () -> Unit,
) {
  AlertDialog(
    onDismissRequest = onCancel,
    containerColor = V1Card,
    title = {
      Row(
        modifier = Modifier.fillMaxWidth(),
        horizontalArrangement = Arrangement.SpaceBetween,
        verticalAlignment = Alignment.CenterVertically,
      ) {
        Text(
          text = "Xác nhận thao tác",
          color = V1Ink,
          fontSize = 17.sp,
          fontWeight = FontWeight.SemiBold,
        )
        Text(
          text = "${remainingSeconds}s",
          color = V1Amber,
          fontSize = 13.sp,
          fontWeight = FontWeight.Bold,
        )
      }
    },
    text = {
      Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
        Text(
          text = pending.summary,
          color = V1Ink,
          fontSize = 14.sp,
        )
        Text(
          text = "Thao tác yêu cầu xác nhận bảo mật. Tự động hủy sau ${remainingSeconds} giây nếu không xác nhận.",
          color = V1Muted,
          fontSize = 12.sp,
        )
      }
    },
    dismissButton = {
      TextButton(onClick = onCancel) {
        Text("Hủy", color = V1Red, fontWeight = FontWeight.Medium)
      }
    },
    confirmButton = {
      Button(
        onClick = onConfirm,
        colors = ButtonDefaults.buttonColors(containerColor = V1Accent, contentColor = Color.White),
        shape = RoundedCornerShape(10.dp),
      ) {
        Text("Xác nhận", fontWeight = FontWeight.SemiBold)
      }
    },
  )
}
