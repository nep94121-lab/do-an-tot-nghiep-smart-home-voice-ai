package vn.edu.hust.seee.smarthome.ui.main.tabs

import android.content.Intent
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
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.IconButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableLongStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalClipboardManager
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.AnnotatedString
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.input.PasswordVisualTransformation
import androidx.compose.ui.text.input.VisualTransformation
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import vn.edu.hust.seee.smarthome.ui.main.ForgotPasswordScreen
import vn.edu.hust.seee.smarthome.ui.main.LineIcon
import vn.edu.hust.seee.smarthome.ui.main.LocalSmartHomeViewModel
import vn.edu.hust.seee.smarthome.ui.main.QrScannerScreen
import vn.edu.hust.seee.smarthome.ui.main.SmartHomeAppState
import vn.edu.hust.seee.smarthome.ui.main.components.QrCodeView
import vn.edu.hust.seee.smarthome.ui.main.components.TierChip
import vn.edu.hust.seee.smarthome.ui.main.models.INVITE_DURATION_PRESETS
import vn.edu.hust.seee.smarthome.ui.main.models.formatCountdownSeconds
import vn.edu.hust.seee.smarthome.ui.main.models.isValidEmail
import vn.edu.hust.seee.smarthome.ui.main.models.isValidFourDigitPin
import vn.edu.hust.seee.smarthome.ui.main.models.isValidSixDigitOtp
import vn.edu.hust.seee.smarthome.ui.main.models.maskEmail
import vn.edu.hust.seee.smarthome.ui.main.screens.DocViewerKind
import vn.edu.hust.seee.smarthome.ui.main.screens.WebDocViewerDialog

@Composable
fun AccountScreenTab(
  accountSubScreen: String,
  onNavigateSubScreen: (String) -> Unit,
  isAuthenticated: Boolean,
  selectedTier: Int,
  onSelectTier: (Int, String) -> Unit,
  authEmail: String,
  onAuthEmailChange: (String) -> Unit,
  authPassword: String,
  onAuthPasswordChange: (String) -> Unit,
  authOtpInput: String,
  onAuthOtpInputChange: (String) -> Unit,
  authStepDone: Int,
  authStatusMessage: String = "",
  authStatusColor: Color,
  allowlistTargetEmail: String,
  onAllowlistTargetEmailChange: (String) -> Unit,
  allowlistStatusMessage: String,
  allowlistStatusColor: Color,
  newMemberName: String,
  onNewMemberNameChange: (String) -> Unit,
  guestQrDuration: String,
  onGuestQrDurationChange: (String) -> Unit,
  guestPinInput: String = "",
  onGuestPinInputChange: (String) -> Unit = {},
  guestPinConfirmInput: String = "",
  onGuestPinConfirmInputChange: (String) -> Unit = {},
  guestNeedsPinSetup: Boolean = false,
  guestInviteToken: String = "",
  guestInviteUrl: String = "",
  guestInviteStatus: String = "",
  guestInviteIsError: Boolean = false,
  onCreateGuestInvite: () -> Unit = {},
  onSendResetOtp: suspend (email: String) -> Pair<Boolean, String> = { true to "Đã gửi mã OTP." },
  onVerifyResetOtp: suspend (email: String, otp: String) -> Pair<Boolean, String> = { _, _ -> true to "Mã OTP hợp lệ." },
  onConfirmResetPassword: suspend (email: String, otp: String, newPassword: String, confirmPassword: String) -> Pair<Boolean, String> = { _, _, _, _ -> true to "Đặt lại mật khẩu thành công!" },
  historyLogs: List<String>,
  showTechLogs: Boolean,
  onToggleTechLogs: () -> Unit,
  lastDetectedF0: Double,
  lastCosineScore: Double,
  lastSyncTime: String,
  onPerformRegister: () -> Unit = {},
  onPerformLayer1Login: (String) -> Unit,
  onPerformLayer2OtpVerify: () -> Unit,
  onSubmitAddFamilyEmail: () -> Unit,
  onLogout: () -> Unit,
  onQrCodeScanned: (String) -> Unit,
  accentCyan: Color,
  accentRed: Color,
  cardBg: Color,
  cardBorder: Color,
  bgDark: Color,
  textPrimary: Color,
  textSecondary: Color,
  modifier: Modifier = Modifier,
) {
  val vm = LocalSmartHomeViewModel.current
  val appState by vm?.appState?.collectAsState() ?: remember { mutableStateOf(SmartHomeAppState()) }
  val context = LocalContext.current
  val scope = rememberCoroutineScope()

  var activeDocViewer by remember { mutableStateOf<DocViewerKind?>(null) }

  // Auth form local state
  var isRegisterMode by remember { mutableStateOf(false) }
  var regDisplayName by remember { mutableStateOf("") }
  var regConfirmPassword by remember { mutableStateOf("") }
  var showAuthPassword by remember { mutableStateOf(false) }
  var showRegConfirmPassword by remember { mutableStateOf(false) }
  var localAuthError by remember { mutableStateOf("") }
  var bypassOtpPanel by remember { mutableStateOf(false) }

  // Member management & Owner PIN local state
  var allowlistTier by remember { mutableIntStateOf(2) }
  var voicePermCommandInput by remember { mutableStateOf("") }
  var showPinResetBox by remember { mutableStateOf(false) }
  var pinResetOtp by remember { mutableStateOf("") }
  var pinResetNew by remember { mutableStateOf("") }
  var pinResetConfirm by remember { mutableStateOf("") }
  var showPinResetValues by remember { mutableStateOf(false) }
  var pinResetStatus by remember { mutableStateOf("") }
  var pinResetIsError by remember { mutableStateOf(false) }

  // Guest Invite local state
  var guestInviteTier by remember { mutableIntStateOf(3) }
  var showGuestPin by remember { mutableStateOf(false) }
  var localGuestError by remember { mutableStateOf("") }

  // Logs local state
  var logCategory by remember { mutableStateOf("ALL") }
  var logSearchQuery by remember { mutableStateOf("") }
  var kbTopic by remember { mutableStateOf("") }
  var kbContent by remember { mutableStateOf("") }
  var kbKeywords by remember { mutableStateOf("") }
  var kbMinTier by remember { mutableIntStateOf(3) }

  // Settings local state
  var serverUrlInput by remember(appState.configuredServerUrl, appState.activeBaseUrl) {
    mutableStateOf(appState.configuredServerUrl.ifBlank { appState.activeBaseUrl })
  }

  LaunchedEffect(appState.pendingOtpEmail) {
    if (appState.pendingOtpEmail.isNotBlank()) {
      bypassOtpPanel = false
    }
  }

  LaunchedEffect(accountSubScreen, isAuthenticated, selectedTier) {
    if (vm != null && isAuthenticated && selectedTier == 1) {
      when (accountSubScreen) {
        "auth" -> {
          vm.refreshAuthOverview()
          vm.refreshOwnerPinStatus()
        }
        "guest" -> {
          vm.refreshOwnerPinStatus()
          vm.refreshGuestInvites()
        }
        "logs" -> {
          vm.fetchLogsDashboard(logCategory, logSearchQuery)
        }
      }
    }
  }

  Column(
    modifier = modifier.fillMaxWidth(),
    verticalArrangement = Arrangement.spacedBy(10.dp),
  ) {
    when (accountSubScreen) {
      "menu" -> {
        val displayEmail = appState.maskedEmail.ifBlank {
          if (authEmail.contains("@")) maskEmail(authEmail) else authEmail
        }
        val ttlSec = appState.sessionTtlRemainingSec
        val durationText = when {
          !isAuthenticated -> "Chưa kích hoạt"
          ttlSec > 0L -> "Còn ${formatCountdownSeconds(ttlSec.toInt())}"
          selectedTier == 3 -> "Tạm thời"
          else -> "Không giới hạn"
        }

        // Card Hồ sơ
        Column(
          modifier = Modifier
            .fillMaxWidth()
            .clip(RoundedCornerShape(16.dp))
            .background(cardBg)
            .border(1.dp, cardBorder, RoundedCornerShape(16.dp))
            .padding(12.dp),
          verticalArrangement = Arrangement.spacedBy(7.dp),
        ) {
          Text(
            text = "Hồ sơ",
            color = textPrimary,
            fontSize = 16.sp,
            fontWeight = FontWeight.SemiBold,
          )
          ProfileInfoRow(
            label = "Vai trò",
            value = if (!isAuthenticated) {
              "Chưa đăng nhập"
            } else {
              appState.roleLabel.ifBlank {
                when (selectedTier) {
                  1 -> "Chủ nhà"
                  2 -> "Gia đình"
                  else -> "Khách"
                }
              }
            },
            textPrimary = textPrimary,
            textSecondary = textSecondary,
          )
          Box(modifier = Modifier.fillMaxWidth().height(1.dp).background(cardBorder))
          ProfileInfoRow(
            label = "Email",
            value = if (!isAuthenticated) "Chưa đăng nhập" else displayEmail.ifBlank { "Phiên QR khách" },
            textPrimary = textPrimary,
            textSecondary = textSecondary,
          )
          Box(modifier = Modifier.fillMaxWidth().height(1.dp).background(cardBorder))
          ProfileInfoRow(
            label = "Thời hạn",
            value = durationText,
            textPrimary = textPrimary,
            textSecondary = textSecondary,
          )
        }

        // Card Quản lý
        Column(
          modifier = Modifier
            .fillMaxWidth()
            .clip(RoundedCornerShape(16.dp))
            .background(cardBg)
            .border(1.dp, cardBorder, RoundedCornerShape(16.dp))
            .padding(12.dp),
          verticalArrangement = Arrangement.spacedBy(7.dp),
        ) {
          Text(
            text = "Quản lý",
            color = textPrimary,
            fontSize = 15.sp,
            fontWeight = FontWeight.SemiBold,
          )

          MenuActionRow(
            title = if (isAuthenticated && selectedTier == 1) "Xác thực & Quản trị thành viên" else "Đăng nhập / Xác thực",
            textPrimary = textPrimary,
            textSecondary = textSecondary,
            onClick = { onNavigateSubScreen("auth") },
          )

          Box(modifier = Modifier.fillMaxWidth().height(1.dp).background(cardBorder))
          MenuActionRow(
            title = "Quét mã QR mời khách",
            textPrimary = textPrimary,
            textSecondary = textSecondary,
            onClick = { onNavigateSubScreen("qr_scanner") },
          )

          if (!isAuthenticated || appState.currentUserEmail.isNotBlank()) {
            Box(modifier = Modifier.fillMaxWidth().height(1.dp).background(cardBorder))
            MenuActionRow(
              title = if (isAuthenticated) "Đổi mật khẩu (OTP Gmail)" else "Quên mật khẩu",
              textPrimary = textPrimary,
              textSecondary = textSecondary,
              onClick = { onNavigateSubScreen("forgot_otp") },
            )
          }

          if (isAuthenticated && selectedTier == 1) {
            Box(modifier = Modifier.fillMaxWidth().height(1.dp).background(cardBorder))
            MenuActionRow(
              title = "Lời mời (Mã QR Khách / Gia đình)",
              textPrimary = textPrimary,
              textSecondary = textSecondary,
              onClick = { onNavigateSubScreen("guest") },
            )

            Box(modifier = Modifier.fillMaxWidth().height(1.dp).background(cardBorder))
            MenuActionRow(
              title = "Nhật ký hệ thống & Tri thức",
              textPrimary = textPrimary,
              textSecondary = textSecondary,
              onClick = { onNavigateSubScreen("logs") },
            )
          }

          Box(modifier = Modifier.fillMaxWidth().height(1.dp).background(cardBorder))
          MenuActionRow(
            title = "Cài đặt máy chủ & Kết nối",
            textPrimary = textPrimary,
            textSecondary = textSecondary,
            onClick = { onNavigateSubScreen("settings") },
          )
        }

        // Card Tài liệu & Phần cứng
        Column(
          modifier = Modifier
            .fillMaxWidth()
            .clip(RoundedCornerShape(16.dp))
            .background(cardBg)
            .border(1.dp, cardBorder, RoundedCornerShape(16.dp))
            .padding(12.dp),
          verticalArrangement = Arrangement.spacedBy(7.dp),
        ) {
          Text(
            text = "Tài liệu & Phần cứng",
            color = textPrimary,
            fontSize = 15.sp,
            fontWeight = FontWeight.SemiBold,
          )
          MenuActionRow(
            title = "Hướng dẫn lắp 3D v7 (56 trang)",
            textPrimary = textPrimary,
            textSecondary = textSecondary,
            onClick = { activeDocViewer = DocViewerKind.MANUAL_V7 },
          )
          Box(modifier = Modifier.fillMaxWidth().height(1.dp).background(cardBorder))
          MenuActionRow(
            title = "Hướng dẫn Khách sử dụng",
            textPrimary = textPrimary,
            textSecondary = textSecondary,
            onClick = { activeDocViewer = DocViewerKind.GUEST_GUIDE },
          )
          if (isAuthenticated && selectedTier in 1..2) {
            Box(modifier = Modifier.fillMaxWidth().height(1.dp).background(cardBorder))
            MenuActionRow(
              title = "Mô phỏng Wokwi & Sơ đồ chân",
              textPrimary = textPrimary,
              textSecondary = textSecondary,
              onClick = { activeDocViewer = DocViewerKind.WOKWI },
            )
          }
        }

        if (isAuthenticated) {
          Button(
            onClick = onLogout,
            colors = ButtonDefaults.buttonColors(containerColor = cardBg, contentColor = textPrimary),
            shape = RoundedCornerShape(10.dp),
            modifier = Modifier
              .fillMaxWidth()
              .height(42.dp)
              .border(1.dp, cardBorder, RoundedCornerShape(10.dp)),
          ) {
            Text("Đăng xuất", fontSize = 14.sp, fontWeight = FontWeight.Medium)
          }
        } else {
          Button(
            onClick = { onNavigateSubScreen("auth") },
            colors = ButtonDefaults.buttonColors(containerColor = accentCyan, contentColor = Color.White),
            shape = RoundedCornerShape(10.dp),
            modifier = Modifier
              .fillMaxWidth()
              .height(42.dp),
          ) {
            Text("Đăng nhập tài khoản", fontSize = 14.sp, fontWeight = FontWeight.Medium)
          }
        }
      }

      "forgot_otp" -> {
        ForgotPasswordScreen(
          initialEmail = appState.currentUserEmail.ifBlank { authEmail },
          onBack = { onNavigateSubScreen("menu") },
          onComplete = { onNavigateSubScreen(if (isAuthenticated) "menu" else "auth") },
          onSendResetOtp = onSendResetOtp,
          onVerifyResetOtp = onVerifyResetOtp,
          onConfirmResetPassword = onConfirmResetPassword,
        )
      }

      "qr_scanner" -> {
        QrScannerScreen(
          onCodeScanned = onQrCodeScanned,
          onClose = { onNavigateSubScreen("menu") },
        )
      }

      "auth" -> {
        val showOtpPanel = !isRegisterMode && appState.pendingOtpEmail.isNotBlank() && !bypassOtpPanel

        Column(
          modifier = Modifier
            .fillMaxWidth()
            .clip(RoundedCornerShape(16.dp))
            .background(cardBg)
            .border(1.dp, cardBorder, RoundedCornerShape(16.dp))
            .padding(12.dp),
          verticalArrangement = Arrangement.spacedBy(10.dp),
        ) {
          if (showOtpPanel) {
            // Panel OTP Lớp 2 chuyên biệt
            Text(
              text = "Xác thực OTP Lớp 2 (Gmail)",
              color = textPrimary,
              fontSize = 16.sp,
              fontWeight = FontWeight.SemiBold,
            )
            Text(
              text = "Mã xác nhận 6 chữ số đã được gửi tới: ${maskEmail(appState.pendingOtpEmail)}",
              color = textSecondary,
              fontSize = 12.sp,
            )

            OutlinedTextField(
              value = authOtpInput,
              onValueChange = { raw ->
                localAuthError = ""
                onAuthOtpInputChange(raw.filter { it.isDigit() }.take(6))
              },
              placeholder = { Text("Nhập mã OTP 6 chữ số", fontSize = 13.sp) },
              singleLine = true,
              keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Number),
              modifier = Modifier.fillMaxWidth(),
            )

            if (appState.rateLimitRemainingSeconds > 0) {
              Text(
                text = "Giới hạn thao tác (429): Vui lòng đợi ${appState.rateLimitRemainingSeconds}s.",
                color = accentRed,
                fontSize = 12.sp,
                fontWeight = FontWeight.Medium,
              )
            }

            if (localAuthError.isNotBlank() || authStatusMessage.isNotBlank()) {
              Text(
                text = localAuthError.ifBlank { authStatusMessage },
                color = if (localAuthError.isNotBlank()) accentRed else authStatusColor,
                fontSize = 12.sp,
                fontWeight = FontWeight.Medium,
              )
            }

            Button(
              enabled = !appState.isAuthBusy && appState.rateLimitRemainingSeconds == 0,
              onClick = {
                if (!isValidSixDigitOtp(authOtpInput)) {
                  localAuthError = "Mã OTP phải gồm đúng 6 chữ số."
                } else {
                  localAuthError = ""
                  if (vm != null) {
                    vm.verifyLayer2Otp(appState.pendingOtpEmail, authOtpInput)
                  } else {
                    onPerformLayer2OtpVerify()
                  }
                }
              },
              colors = ButtonDefaults.buttonColors(containerColor = accentCyan, contentColor = Color.White),
              shape = RoundedCornerShape(10.dp),
              modifier = Modifier.fillMaxWidth().height(44.dp),
            ) {
              Text(
                if (appState.isAuthBusy) "Đang xác minh..." else "Xác nhận OTP",
                fontSize = 13.sp,
                fontWeight = FontWeight.SemiBold,
              )
            }

            Row(
              modifier = Modifier.fillMaxWidth(),
              horizontalArrangement = Arrangement.spacedBy(8.dp),
            ) {
              val cd = appState.otpCooldownSeconds
              Button(
                enabled = cd == 0 && !appState.isAuthBusy && appState.rateLimitRemainingSeconds == 0,
                onClick = {
                  localAuthError = ""
                  vm?.resendLayer2Otp(appState.pendingOtpEmail)
                },
                colors = ButtonDefaults.buttonColors(
                  containerColor = cardBg,
                  contentColor = if (cd == 0) accentCyan else textSecondary,
                ),
                shape = RoundedCornerShape(10.dp),
                modifier = Modifier
                  .weight(1f)
                  .height(42.dp)
                  .border(1.dp, if (cd == 0) accentCyan else cardBorder, RoundedCornerShape(10.dp)),
              ) {
                Text(
                  text = if (cd > 0) "Gửi lại OTP (${cd}s)" else "Gửi lại OTP",
                  fontSize = 12.sp,
                  fontWeight = FontWeight.Medium,
                )
              }

              Button(
                onClick = {
                  bypassOtpPanel = true
                  localAuthError = ""
                },
                colors = ButtonDefaults.buttonColors(containerColor = cardBg, contentColor = textPrimary),
                shape = RoundedCornerShape(10.dp),
                modifier = Modifier
                  .weight(1f)
                  .height(42.dp)
                  .border(1.dp, cardBorder, RoundedCornerShape(10.dp)),
              ) {
                Text("Đổi tài khoản", fontSize = 12.sp, fontWeight = FontWeight.Medium)
              }
            }
          } else {
            // Segmented Switch: Đăng nhập vs Đăng ký
            Row(
              modifier = Modifier.fillMaxWidth(),
              horizontalArrangement = Arrangement.spacedBy(8.dp),
            ) {
              TierChip(
                label = "Đăng nhập",
                selected = !isRegisterMode,
                activeColor = accentCyan,
                onClick = {
                  isRegisterMode = false
                  localAuthError = ""
                },
                modifier = Modifier.weight(1f),
              )
              TierChip(
                label = "Đăng ký",
                selected = isRegisterMode,
                activeColor = accentCyan,
                onClick = {
                  isRegisterMode = true
                  localAuthError = ""
                },
                modifier = Modifier.weight(1f),
              )
            }

            Text(
              text = if (isRegisterMode) "Đăng ký tài khoản mới" else "Đăng nhập bằng Email & Mật khẩu",
              color = textPrimary,
              fontSize = 15.sp,
              fontWeight = FontWeight.SemiBold,
            )
            Text(
              text = if (isRegisterMode) {
                "Tạo tài khoản bằng Gmail. Tài khoản mới cần được Chủ nhà duyệt quyền trước khi điều khiển."
              } else {
                "Nhập tài khoản đã đăng ký. Chủ nhà Cấp 1 xác nhận thêm mã OTP gửi qua Gmail khi được yêu cầu."
              },
              color = textSecondary,
              fontSize = 12.sp,
            )

            if (isRegisterMode) {
              OutlinedTextField(
                value = regDisplayName,
                onValueChange = {
                  regDisplayName = it
                  localAuthError = ""
                },
                placeholder = { Text("Họ và tên", fontSize = 13.sp) },
                singleLine = true,
                modifier = Modifier.fillMaxWidth(),
              )
            }

            OutlinedTextField(
              value = authEmail,
              onValueChange = {
                localAuthError = ""
                onAuthEmailChange(it)
              },
              placeholder = { Text("Email Gmail (vd: ten@gmail.com)", fontSize = 13.sp) },
              singleLine = true,
              keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Email),
              modifier = Modifier.fillMaxWidth(),
            )

            OutlinedTextField(
              value = authPassword,
              onValueChange = {
                localAuthError = ""
                onAuthPasswordChange(it)
              },
              placeholder = {
                Text(
                  if (isRegisterMode) "Mật khẩu (>= 6 ký tự)" else "Mật khẩu",
                  fontSize = 13.sp,
                )
              },
              singleLine = true,
              visualTransformation = if (showAuthPassword) VisualTransformation.None else PasswordVisualTransformation(),
              keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Password),
              trailingIcon = {
                IconButton(onClick = { showAuthPassword = !showAuthPassword }) {
                  LineIcon(if (showAuthPassword) "eye_off" else "eye", textSecondary, 18)
                }
              },
              modifier = Modifier.fillMaxWidth(),
            )

            if (isRegisterMode) {
              OutlinedTextField(
                value = regConfirmPassword,
                onValueChange = {
                  regConfirmPassword = it
                  localAuthError = ""
                },
                placeholder = { Text("Xác nhận mật khẩu", fontSize = 13.sp) },
                singleLine = true,
                visualTransformation = if (showRegConfirmPassword) VisualTransformation.None else PasswordVisualTransformation(),
                keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Password),
                trailingIcon = {
                  IconButton(onClick = { showRegConfirmPassword = !showRegConfirmPassword }) {
                    LineIcon(if (showRegConfirmPassword) "eye_off" else "eye", textSecondary, 18)
                  }
                },
                modifier = Modifier.fillMaxWidth(),
              )
            }

            if (appState.rateLimitRemainingSeconds > 0) {
              Text(
                text = "Giới hạn thao tác (429): Vui lòng đợi ${appState.rateLimitRemainingSeconds}s.",
                color = accentRed,
                fontSize = 12.sp,
                fontWeight = FontWeight.Medium,
              )
            }

            val displayMsg = localAuthError.ifBlank { authStatusMessage }
            if (displayMsg.isNotBlank()) {
              Text(
                text = displayMsg,
                color = if (localAuthError.isNotBlank()) accentRed else authStatusColor,
                fontSize = 12.sp,
                fontWeight = FontWeight.Medium,
              )
            }

            if (isRegisterMode) {
              Button(
                enabled = !appState.isAuthBusy && appState.rateLimitRemainingSeconds == 0,
                onClick = {
                  val cleanEmail = authEmail.trim()
                  when {
                    regDisplayName.trim().isEmpty() -> localAuthError = "Vui lòng nhập họ và tên."
                    !isValidEmail(cleanEmail) -> localAuthError = "Email Gmail không đúng định dạng."
                    authPassword.length < 6 -> localAuthError = "Mật khẩu phải có ít nhất 6 ký tự."
                    authPassword != regConfirmPassword -> localAuthError = "Mật khẩu xác nhận không khớp."
                    else -> {
                      localAuthError = ""
                      if (vm != null) {
                        vm.registerAccount(
                          email = cleanEmail,
                          displayName = regDisplayName.trim(),
                          password = authPassword,
                          confirmPassword = regConfirmPassword,
                        )
                      } else {
                        onPerformRegister()
                      }
                    }
                  }
                },
                colors = ButtonDefaults.buttonColors(containerColor = accentCyan, contentColor = Color.White),
                shape = RoundedCornerShape(10.dp),
                modifier = Modifier.fillMaxWidth().height(44.dp),
              ) {
                Text(
                  if (appState.isAuthBusy) "Đang đăng ký..." else "Đăng ký tài khoản",
                  fontSize = 13.sp,
                  fontWeight = FontWeight.SemiBold,
                )
              }
            } else {
              Button(
                enabled = !appState.isAuthBusy && appState.rateLimitRemainingSeconds == 0,
                onClick = {
                  localAuthError = ""
                  onPerformLayer1Login("password")
                },
                colors = ButtonDefaults.buttonColors(containerColor = accentCyan, contentColor = Color.White),
                shape = RoundedCornerShape(10.dp),
                modifier = Modifier.fillMaxWidth().height(44.dp),
              ) {
                Text(
                  if (appState.isAuthBusy) "Đang đăng nhập..." else "Đăng nhập",
                  fontSize = 13.sp,
                  fontWeight = FontWeight.SemiBold,
                )
              }
            }

            if (appState.pendingOtpEmail.isNotBlank()) {
              Button(
                onClick = { bypassOtpPanel = false },
                colors = ButtonDefaults.buttonColors(containerColor = cardBg, contentColor = accentCyan),
                shape = RoundedCornerShape(10.dp),
                modifier = Modifier
                  .fillMaxWidth()
                  .height(38.dp)
                  .border(1.dp, accentCyan, RoundedCornerShape(10.dp)),
              ) {
                Text("Nhập mã OTP cho ${maskEmail(appState.pendingOtpEmail)}", fontSize = 12.sp)
              }
            }
          }

          Box(modifier = Modifier.fillMaxWidth().height(1.dp).background(cardBorder))

          Button(
            onClick = { onNavigateSubScreen("qr_scanner") },
            colors = ButtonDefaults.buttonColors(containerColor = cardBg, contentColor = textPrimary),
            shape = RoundedCornerShape(10.dp),
            modifier = Modifier
              .fillMaxWidth()
              .height(42.dp)
              .border(1.dp, cardBorder, RoundedCornerShape(10.dp)),
          ) {
            Text("Quét mã QR mời khách", fontSize = 13.sp, fontWeight = FontWeight.Medium)
          }

          if (!isAuthenticated) {
            Row(
              modifier = Modifier.fillMaxWidth(),
              horizontalArrangement = Arrangement.spacedBy(8.dp),
            ) {
              Button(
                onClick = { activeDocViewer = DocViewerKind.GUEST_GUIDE },
                colors = ButtonDefaults.buttonColors(containerColor = cardBg, contentColor = textPrimary),
                shape = RoundedCornerShape(10.dp),
                modifier = Modifier
                  .weight(1f)
                  .height(38.dp)
                  .border(1.dp, cardBorder, RoundedCornerShape(10.dp)),
              ) {
                Text("Hướng dẫn Khách", fontSize = 12.sp, maxLines = 1, overflow = TextOverflow.Ellipsis)
              }
              Button(
                onClick = { activeDocViewer = DocViewerKind.MANUAL_V7 },
                colors = ButtonDefaults.buttonColors(containerColor = cardBg, contentColor = textPrimary),
                shape = RoundedCornerShape(10.dp),
                modifier = Modifier
                  .weight(1f)
                  .height(38.dp)
                  .border(1.dp, cardBorder, RoundedCornerShape(10.dp)),
              ) {
                Text("Lắp 3D v7", fontSize = 12.sp, maxLines = 1, overflow = TextOverflow.Ellipsis)
              }
            }
            Button(
              onClick = { onNavigateSubScreen("settings") },
              colors = ButtonDefaults.buttonColors(containerColor = bgDark, contentColor = textSecondary),
              shape = RoundedCornerShape(10.dp),
              modifier = Modifier
                .fillMaxWidth()
                .height(36.dp)
                .border(1.dp, cardBorder, RoundedCornerShape(10.dp)),
            ) {
              Text("Cài đặt URL Máy chủ (${appState.activeBaseUrl})", fontSize = 11.sp, maxLines = 1, overflow = TextOverflow.Ellipsis)
            }
          }
        }

        // Quản trị Thành viên, Allowlist & PIN Chủ nhà (chỉ Cấp 1)
        if (isAuthenticated && selectedTier == 1) {
          // 1. Allowlist Card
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
                text = "Quản trị Allowlist & Thành viên",
                color = textPrimary,
                fontSize = 14.sp,
                fontWeight = FontWeight.SemiBold,
              )
              Box(
                modifier = Modifier
                  .clip(RoundedCornerShape(8.dp))
                  .clickable { vm?.refreshAuthOverview() }
                  .padding(horizontal = 8.dp, vertical = 4.dp),
              ) {
                Text("Làm mới", color = accentCyan, fontSize = 12.sp, fontWeight = FontWeight.Medium)
              }
            }

            Row(
              modifier = Modifier.fillMaxWidth(),
              horizontalArrangement = Arrangement.spacedBy(8.dp),
            ) {
              TierChip(
                label = "Cấp 2 (Gia đình)",
                selected = allowlistTier == 2,
                activeColor = accentCyan,
                onClick = { allowlistTier = 2 },
                modifier = Modifier.weight(1f),
              )
              TierChip(
                label = "Cấp 3 (Khách)",
                selected = allowlistTier == 3,
                activeColor = accentCyan,
                onClick = { allowlistTier = 3 },
                modifier = Modifier.weight(1f),
              )
            }

            OutlinedTextField(
              value = allowlistTargetEmail,
              onValueChange = onAllowlistTargetEmailChange,
              placeholder = { Text("Email Gmail thành viên", fontSize = 13.sp) },
              singleLine = true,
              keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Email),
              modifier = Modifier.fillMaxWidth(),
            )

            if (allowlistStatusMessage.isNotEmpty()) {
              Text(
                text = allowlistStatusMessage,
                color = allowlistStatusColor,
                fontSize = 12.sp,
              )
            }

            Button(
              onClick = {
                if (vm != null) {
                  val target = allowlistTargetEmail.trim()
                  vm.addFamilyEmail(target, allowlistTier) {
                    if (isValidEmail(target)) {
                      onAllowlistTargetEmailChange("")
                    }
                  }
                } else {
                  onSubmitAddFamilyEmail()
                }
              },
              colors = ButtonDefaults.buttonColors(containerColor = accentCyan, contentColor = Color.White),
              shape = RoundedCornerShape(10.dp),
              modifier = Modifier.fillMaxWidth().height(42.dp),
            ) {
              Text("Thêm vào Allowlist (Cấp $allowlistTier)", fontSize = 13.sp, fontWeight = FontWeight.Medium)
            }

            if (appState.familyAllowlist.isNotEmpty()) {
              Box(modifier = Modifier.fillMaxWidth().height(1.dp).background(cardBorder))
              Text("Danh sách Allowlist (${appState.familyAllowlist.size})", color = textSecondary, fontSize = 12.sp, fontWeight = FontWeight.Medium)
              appState.familyAllowlist.forEach { item ->
                Row(
                  modifier = Modifier
                    .fillMaxWidth()
                    .clip(RoundedCornerShape(10.dp))
                    .background(bgDark)
                    .border(1.dp, cardBorder, RoundedCornerShape(10.dp))
                    .padding(horizontal = 10.dp, vertical = 8.dp),
                  horizontalArrangement = Arrangement.SpaceBetween,
                  verticalAlignment = Alignment.CenterVertically,
                ) {
                  Column(modifier = Modifier.weight(1f)) {
                    Text(item.email, color = textPrimary, fontSize = 12.sp, fontWeight = FontWeight.Medium, maxLines = 1, overflow = TextOverflow.Ellipsis)
                    Text(
                      text = "${item.roleLabel.ifBlank { if (item.tier == 2) "Gia đình (Cấp 2)" else "Khách (Cấp 3)" }} · ${item.status}",
                      color = textSecondary,
                      fontSize = 11.sp,
                    )
                  }
                }
              }
            }

            if (appState.memberOverviewList.isNotEmpty()) {
              Box(modifier = Modifier.fillMaxWidth().height(1.dp).background(cardBorder))
              Text("Tài khoản trong hệ thống (${appState.memberOverviewList.size})", color = textSecondary, fontSize = 12.sp, fontWeight = FontWeight.Medium)
              appState.memberOverviewList.forEach { member ->
                Column(
                  modifier = Modifier
                    .fillMaxWidth()
                    .clip(RoundedCornerShape(10.dp))
                    .background(bgDark)
                    .border(1.dp, cardBorder, RoundedCornerShape(10.dp))
                    .padding(10.dp),
                  verticalArrangement = Arrangement.spacedBy(6.dp),
                ) {
                  Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.SpaceBetween,
                    verticalAlignment = Alignment.CenterVertically,
                  ) {
                    Column(modifier = Modifier.weight(1f)) {
                      Text(
                        text = member.displayName.ifBlank { member.email },
                        color = textPrimary,
                        fontSize = 13.sp,
                        fontWeight = FontWeight.SemiBold,
                        maxLines = 1,
                        overflow = TextOverflow.Ellipsis,
                      )
                      Text(
                        text = "${member.email} · Cấp ${member.tier} (${member.permissionStatus})",
                        color = textSecondary,
                        fontSize = 11.sp,
                        maxLines = 1,
                        overflow = TextOverflow.Ellipsis,
                      )
                    }
                  }
                  if (member.tier == 2) {
                    Row(
                      modifier = Modifier.fillMaxWidth(),
                      horizontalArrangement = Arrangement.SpaceBetween,
                      verticalAlignment = Alignment.CenterVertically,
                    ) {
                      Text(
                        text = if (member.canCreateLinks) "Quyền tạo link: Đang bật" else "Quyền tạo link (Cấp 2)",
                        color = if (member.canCreateLinks) accentCyan else textSecondary,
                        fontSize = 11.sp,
                        fontWeight = FontWeight.Medium,
                        modifier = Modifier.weight(1f).padding(end = 8.dp),
                      )
                      Row(
                        horizontalArrangement = Arrangement.spacedBy(6.dp),
                        verticalAlignment = Alignment.CenterVertically,
                      ) {
                        Box(
                          modifier = Modifier
                            .clip(RoundedCornerShape(8.dp))
                            .background(cardBg)
                            .border(1.dp, accentCyan, RoundedCornerShape(8.dp))
                            .clickable {
                              vm?.toggleMemberLinkPermission(member.userId, true)
                            }
                            .padding(horizontal = 10.dp, vertical = 5.dp),
                        ) {
                          Text(
                            text = "Cấp quyền",
                            color = accentCyan,
                            fontSize = 11.sp,
                            fontWeight = FontWeight.SemiBold,
                          )
                        }
                        Box(
                          modifier = Modifier
                            .clip(RoundedCornerShape(8.dp))
                            .background(cardBg)
                            .border(1.dp, accentRed, RoundedCornerShape(8.dp))
                            .clickable {
                              vm?.toggleMemberLinkPermission(member.userId, false)
                            }
                            .padding(horizontal = 10.dp, vertical = 5.dp),
                        ) {
                          Text(
                            text = "Thu hồi",
                            color = accentRed,
                            fontSize = 11.sp,
                            fontWeight = FontWeight.SemiBold,
                          )
                        }
                      }
                    }
                  }
                }
              }
            }

            // Khẩu lệnh phân quyền nhanh
            Box(modifier = Modifier.fillMaxWidth().height(1.dp).background(cardBorder))
            Text("Khẩu lệnh thu hồi / bật quyền", color = textPrimary, fontSize = 12.sp, fontWeight = FontWeight.Medium)
            Row(
              modifier = Modifier.fillMaxWidth(),
              horizontalArrangement = Arrangement.spacedBy(8.dp),
              verticalAlignment = Alignment.CenterVertically,
            ) {
              OutlinedTextField(
                value = voicePermCommandInput,
                onValueChange = { voicePermCommandInput = it },
                placeholder = { Text("VD: Thu hồi quyền của Thành viên A", fontSize = 12.sp) },
                singleLine = true,
                modifier = Modifier.weight(1f),
              )
              Button(
                onClick = {
                  val cmd = voicePermCommandInput.trim()
                  if (cmd.isNotEmpty()) {
                    vm?.voicePermissionCommand(cmd)
                    voicePermCommandInput = ""
                  }
                },
                colors = ButtonDefaults.buttonColors(containerColor = accentCyan, contentColor = Color.White),
                shape = RoundedCornerShape(10.dp),
                modifier = Modifier.height(48.dp),
              ) {
                Text("Áp dụng", fontSize = 12.sp)
              }
            }
          }

          // 2. Owner PIN Management Card (4 digits)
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
              Column(modifier = Modifier.weight(1f)) {
                Text("Mã PIN Chủ nhà (4 chữ số)", color = textPrimary, fontSize = 14.sp, fontWeight = FontWeight.SemiBold)
                Text(
                  text = if (appState.ownerPinSet) "Trạng thái: Đã thiết lập" else "Trạng thái: Chưa thiết lập",
                  color = if (appState.ownerPinSet) accentCyan else accentRed,
                  fontSize = 12.sp,
                )
              }
              Box(
                modifier = Modifier
                  .clip(RoundedCornerShape(8.dp))
                  .background(bgDark)
                  .border(1.dp, cardBorder, RoundedCornerShape(8.dp))
                  .clickable { showPinResetBox = !showPinResetBox }
                  .padding(horizontal = 10.dp, vertical = 6.dp),
              ) {
                Text(if (showPinResetBox) "Đóng" else "Quên / Đặt lại PIN", color = accentCyan, fontSize = 11.sp, fontWeight = FontWeight.SemiBold)
              }
            }

            if (showPinResetBox) {
              Button(
                onClick = {
                  scope.launch {
                    val res = vm?.forgotOwnerPin(appState.currentUserEmail)
                    if (res != null) {
                      pinResetIsError = !res.first
                      pinResetStatus = res.second
                    }
                  }
                },
                colors = ButtonDefaults.buttonColors(containerColor = bgDark, contentColor = accentCyan),
                shape = RoundedCornerShape(10.dp),
                modifier = Modifier
                  .fillMaxWidth()
                  .height(38.dp)
                  .border(1.dp, accentCyan, RoundedCornerShape(10.dp)),
              ) {
                Text("1. Gửi OTP đặt lại PIN về Gmail", fontSize = 12.sp, fontWeight = FontWeight.Medium)
              }

              OutlinedTextField(
                value = pinResetOtp,
                onValueChange = { pinResetOtp = it.filter { c -> c.isDigit() }.take(6) },
                placeholder = { Text("Mã OTP 6 số", fontSize = 12.sp) },
                singleLine = true,
                keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Number),
                modifier = Modifier.fillMaxWidth(),
              )

              OutlinedTextField(
                value = pinResetNew,
                onValueChange = { pinResetNew = it.filter { c -> c.isDigit() }.take(4) },
                placeholder = { Text("Mã PIN mới (đúng 4 chữ số)", fontSize = 12.sp) },
                singleLine = true,
                visualTransformation = if (showPinResetValues) VisualTransformation.None else PasswordVisualTransformation(),
                keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.NumberPassword),
                trailingIcon = {
                  IconButton(onClick = { showPinResetValues = !showPinResetValues }) {
                    LineIcon(if (showPinResetValues) "eye_off" else "eye", textSecondary, 18)
                  }
                },
                modifier = Modifier.fillMaxWidth(),
              )

              OutlinedTextField(
                value = pinResetConfirm,
                onValueChange = { pinResetConfirm = it.filter { c -> c.isDigit() }.take(4) },
                placeholder = { Text("Xác nhận mã PIN mới (4 số)", fontSize = 12.sp) },
                singleLine = true,
                visualTransformation = if (showPinResetValues) VisualTransformation.None else PasswordVisualTransformation(),
                keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.NumberPassword),
                modifier = Modifier.fillMaxWidth(),
              )

              if (pinResetStatus.isNotBlank()) {
                Text(
                  text = pinResetStatus,
                  color = if (pinResetIsError) accentRed else accentCyan,
                  fontSize = 12.sp,
                )
              }

              Button(
                onClick = {
                  when {
                    !isValidSixDigitOtp(pinResetOtp) -> {
                      pinResetIsError = true
                      pinResetStatus = "Mã OTP phải gồm đúng 6 chữ số."
                    }
                    !isValidFourDigitPin(pinResetNew) -> {
                      pinResetIsError = true
                      pinResetStatus = "Mã PIN phải gồm đúng 4 chữ số."
                    }
                    pinResetNew != pinResetConfirm -> {
                      pinResetIsError = true
                      pinResetStatus = "Mã PIN xác nhận không khớp."
                    }
                    else -> {
                      scope.launch {
                        val res = vm?.resetOwnerPin(pinResetOtp, pinResetNew, pinResetConfirm)
                        if (res != null) {
                          pinResetIsError = !res.first
                          pinResetStatus = res.second
                          if (res.first) {
                            pinResetOtp = ""
                            pinResetNew = ""
                            pinResetConfirm = ""
                          }
                        }
                      }
                    }
                  }
                },
                colors = ButtonDefaults.buttonColors(containerColor = accentCyan, contentColor = Color.White),
                shape = RoundedCornerShape(10.dp),
                modifier = Modifier.fillMaxWidth().height(40.dp),
              ) {
                Text("2. Xác nhận đặt lại PIN", fontSize = 12.sp, fontWeight = FontWeight.SemiBold)
              }
            }
          }
        }
      }

      "guest" -> {
        var nowEpochSec by remember { mutableLongStateOf(System.currentTimeMillis() / 1000L) }
        LaunchedEffect(accountSubScreen) {
          while (accountSubScreen == "guest") {
            nowEpochSec = System.currentTimeMillis() / 1000L
            delay(1000L)
          }
        }

        val needsPinSetupEffective = appState.needsPinSetup || guestNeedsPinSetup
        val latestInvite = appState.latestCreatedInvite

        Column(
          modifier = Modifier
            .fillMaxWidth()
            .clip(RoundedCornerShape(16.dp))
            .background(cardBg)
            .border(1.dp, cardBorder, RoundedCornerShape(16.dp))
            .padding(12.dp),
          verticalArrangement = Arrangement.spacedBy(9.dp),
        ) {
          Text(
            text = "Tạo mã mời QR (Gia đình / Khách)",
            color = textPrimary,
            fontSize = 15.sp,
            fontWeight = FontWeight.SemiBold,
          )
          Text(
            text = "Chọn vai trò, thời hạn và nhập mã PIN Chủ nhà 4 chữ số.",
            color = textSecondary,
            fontSize = 12.sp,
          )

          // Chọn vai trò mời: Cấp 2 (Gia đình) / Cấp 3 (Khách)
          Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.spacedBy(8.dp),
          ) {
            TierChip(
              label = "Cấp 2 (Gia đình)",
              selected = guestInviteTier == 2,
              activeColor = accentCyan,
              onClick = { guestInviteTier = 2 },
              modifier = Modifier.weight(1f),
            )
            TierChip(
              label = "Cấp 3 (Khách)",
              selected = guestInviteTier == 3,
              activeColor = accentCyan,
              onClick = { guestInviteTier = 3 },
              modifier = Modifier.weight(1f),
            )
          }

          OutlinedTextField(
            value = newMemberName,
            onValueChange = onNewMemberNameChange,
            placeholder = { Text("Tên người nhận (vd: Khách mời)", fontSize = 13.sp) },
            singleLine = true,
            modifier = Modifier.fillMaxWidth(),
          )

          // Đủ 7 mức thời hạn: 10m, 1h, 1d, 2d, 1w, 1m, 1y
          Text("Thời hạn hiệu lực", color = textPrimary, fontSize = 12.sp, fontWeight = FontWeight.Medium)
          val firstRow = INVITE_DURATION_PRESETS.take(4)
          val secondRow = INVITE_DURATION_PRESETS.drop(4)
          Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.spacedBy(6.dp),
          ) {
            firstRow.forEach { (dur, lbl) ->
              TierChip(
                label = lbl,
                selected = guestQrDuration == dur,
                activeColor = accentCyan,
                onClick = { onGuestQrDurationChange(dur) },
                modifier = Modifier.weight(1f),
              )
            }
          }
          Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.spacedBy(6.dp),
          ) {
            secondRow.forEach { (dur, lbl) ->
              TierChip(
                label = lbl,
                selected = guestQrDuration == dur,
                activeColor = accentCyan,
                onClick = { onGuestQrDurationChange(dur) },
                modifier = Modifier.weight(1f),
              )
            }
            Spacer(modifier = Modifier.weight(1f))
          }

          OutlinedTextField(
            value = guestPinInput,
            onValueChange = { raw ->
              localGuestError = ""
              onGuestPinInputChange(raw.filter { it.isDigit() }.take(4))
            },
            placeholder = { Text("Mã PIN Chủ nhà (đúng 4 chữ số)", fontSize = 13.sp) },
            singleLine = true,
            visualTransformation = if (showGuestPin) VisualTransformation.None else PasswordVisualTransformation(),
            keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.NumberPassword),
            trailingIcon = {
              IconButton(onClick = { showGuestPin = !showGuestPin }) {
                LineIcon(if (showGuestPin) "eye_off" else "eye", textSecondary, 18)
              }
            },
            modifier = Modifier.fillMaxWidth(),
          )

          if (needsPinSetupEffective) {
            OutlinedTextField(
              value = guestPinConfirmInput,
              onValueChange = { raw ->
                localGuestError = ""
                onGuestPinConfirmInputChange(raw.filter { it.isDigit() }.take(4))
              },
              placeholder = { Text("Xác nhận mã PIN 4 số (lần đầu)", fontSize = 13.sp) },
              singleLine = true,
              visualTransformation = if (showGuestPin) VisualTransformation.None else PasswordVisualTransformation(),
              keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.NumberPassword),
              modifier = Modifier.fillMaxWidth(),
            )
          }

          val guestStatusText = localGuestError.ifBlank { guestInviteStatus }
          if (guestStatusText.isNotBlank()) {
            Text(
              text = guestStatusText,
              color = if (localGuestError.isNotBlank() || guestInviteIsError) accentRed else accentCyan,
              fontSize = 12.sp,
              fontWeight = FontWeight.Medium,
            )
          }

          Button(
            onClick = {
              when {
                !isValidFourDigitPin(guestPinInput) -> {
                  localGuestError = "Mã PIN Chủ nhà phải gồm đúng 4 chữ số."
                }
                needsPinSetupEffective && guestPinConfirmInput != guestPinInput -> {
                  localGuestError = "Mã PIN xác nhận lần đầu không khớp."
                }
                vm != null -> {
                  localGuestError = ""
                  vm.createGuestInvite(
                    tier = guestInviteTier,
                    durationCode = guestQrDuration,
                    pin = guestPinInput,
                    guestName = newMemberName,
                    pinConfirm = if (needsPinSetupEffective) guestPinConfirmInput else null,
                  )
                }
                else -> {
                  localGuestError = ""
                  onCreateGuestInvite()
                }
              }
            },
            colors = ButtonDefaults.buttonColors(containerColor = accentCyan),
            shape = RoundedCornerShape(10.dp),
            modifier = Modifier.fillMaxWidth().height(44.dp),
          ) {
            Text("Tạo lời mời QR", color = Color.White, fontSize = 13.sp, fontWeight = FontWeight.SemiBold)
          }

          // Hiển thị mã QR vừa tạo
          val activeToken = latestInvite?.token?.ifBlank { guestInviteToken } ?: guestInviteToken
          val activeUrl = latestInvite?.url?.ifBlank { guestInviteUrl } ?: guestInviteUrl
          val activeQrSvg = latestInvite?.qrSvg.orEmpty()
          if (activeToken.isNotBlank() || activeQrSvg.isNotBlank()) {
            val clipboardManager = LocalClipboardManager.current
            val copyPayload = activeUrl.ifBlank { activeToken }
            val remSec = if (latestInvite != null && latestInvite.expiresAt > 0.0) {
              (latestInvite.expiresAt.toLong() - nowEpochSec).coerceAtLeast(0L)
            } else {
              latestInvite?.ttlRemainingSec ?: 0L
            }

            Column(
              modifier = Modifier
                .fillMaxWidth()
                .clip(RoundedCornerShape(12.dp))
                .background(bgDark)
                .border(1.dp, accentCyan, RoundedCornerShape(12.dp))
                .padding(12.dp),
              horizontalAlignment = Alignment.CenterHorizontally,
              verticalArrangement = Arrangement.spacedBy(8.dp),
            ) {
              Text(
                text = "Mã mời QR · Cấp ${latestInvite?.tier ?: guestInviteTier} (${latestInvite?.durationLabel ?: guestQrDuration})",
                color = textPrimary,
                fontSize = 13.sp,
                fontWeight = FontWeight.SemiBold,
              )

              if (activeQrSvg.isNotBlank()) {
                QrCodeView(
                  qrSvg = activeQrSvg,
                  size = 196.dp,
                )
              }

              if (remSec > 0L) {
                Text(
                  text = "Hiệu lực còn lại: ${formatCountdownSeconds(remSec.toInt())}",
                  color = accentCyan,
                  fontSize = 12.sp,
                  fontWeight = FontWeight.Medium,
                )
              }

              if (activeUrl.isNotBlank()) {
                Text(
                  text = activeUrl,
                  color = textSecondary,
                  fontSize = 11.sp,
                  maxLines = 2,
                  overflow = TextOverflow.Ellipsis,
                )
              }

              Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.spacedBy(8.dp),
              ) {
                Button(
                  onClick = { clipboardManager.setText(AnnotatedString(copyPayload)) },
                  colors = ButtonDefaults.buttonColors(containerColor = cardBg, contentColor = accentCyan),
                  shape = RoundedCornerShape(8.dp),
                  modifier = Modifier
                    .weight(1f)
                    .height(38.dp)
                    .border(1.dp, accentCyan, RoundedCornerShape(8.dp))
                    .semantics { contentDescription = "guest_invite_ready" },
                ) {
                  Text("Sao chép link", fontSize = 12.sp, fontWeight = FontWeight.Medium)
                }

                Button(
                  onClick = {
                    val shareIntent = Intent(Intent.ACTION_SEND).apply {
                      type = "text/plain"
                      putExtra(Intent.EXTRA_SUBJECT, "Lời mời truy cập Smart Home")
                      putExtra(Intent.EXTRA_TEXT, copyPayload)
                    }
                    runCatching {
                      context.startActivity(Intent.createChooser(shareIntent, "Chia sẻ link mời"))
                    }
                  },
                  colors = ButtonDefaults.buttonColors(containerColor = accentCyan, contentColor = Color.White),
                  shape = RoundedCornerShape(8.dp),
                  modifier = Modifier.weight(1f).height(38.dp),
                ) {
                  Text("Chia sẻ", fontSize = 12.sp, fontWeight = FontWeight.Medium)
                }
              }
            }
          }

          // Danh sách mã mời đã tạo + Thu hồi
          Box(modifier = Modifier.fillMaxWidth().height(1.dp).background(cardBorder))
          Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.SpaceBetween,
            verticalAlignment = Alignment.CenterVertically,
          ) {
            Text(
              text = "Danh sách mã mời (${appState.guestInvites.size})",
              color = textPrimary,
              fontSize = 13.sp,
              fontWeight = FontWeight.SemiBold,
            )
            Text(
              text = "Làm mới",
              color = accentCyan,
              fontSize = 12.sp,
              fontWeight = FontWeight.Medium,
              modifier = Modifier
                .clip(RoundedCornerShape(6.dp))
                .clickable { vm?.refreshGuestInvites() }
                .padding(horizontal = 6.dp, vertical = 2.dp),
            )
          }

          if (appState.guestInvites.isEmpty()) {
            Text("Chưa có mã mời nào.", color = textSecondary, fontSize = 12.sp)
          } else {
            appState.guestInvites.forEach { inv ->
              val isRevoked = inv.revoked || inv.status.equals("REVOKED", ignoreCase = true)
              val invRem = if (inv.expiresAt > 0.0) {
                (inv.expiresAt.toLong() - nowEpochSec).coerceAtLeast(0L)
              } else {
                inv.ttlRemainingSec
              }
              Row(
                modifier = Modifier
                  .fillMaxWidth()
                  .clip(RoundedCornerShape(10.dp))
                  .background(bgDark)
                  .border(1.dp, cardBorder, RoundedCornerShape(10.dp))
                  .padding(10.dp),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically,
              ) {
                Column(modifier = Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(2.dp)) {
                  Text(
                    text = "${inv.guestName.ifBlank { "Khách mời" }} · Cấp ${inv.tier}",
                    color = textPrimary,
                    fontSize = 13.sp,
                    fontWeight = FontWeight.SemiBold,
                    maxLines = 1,
                    overflow = TextOverflow.Ellipsis,
                  )
                  val ttlLabel = if (isRevoked) "Đã thu hồi" else if (invRem > 0) "Còn ${formatCountdownSeconds(invRem.toInt())}" else inv.durationLabel
                  Text(
                    text = "${inv.durationLabel} · $ttlLabel · Lượt dùng: ${inv.redeemCount}",
                    color = if (isRevoked) accentRed else textSecondary,
                    fontSize = 11.sp,
                  )
                }
                if (!isRevoked) {
                  Box(
                    modifier = Modifier
                      .clip(RoundedCornerShape(8.dp))
                      .background(cardBg)
                      .border(1.dp, accentRed, RoundedCornerShape(8.dp))
                      .clickable { vm?.revokeGuestInvite(inv.inviteId) }
                      .padding(horizontal = 10.dp, vertical = 6.dp),
                  ) {
                    Text("Thu hồi", color = accentRed, fontSize = 11.sp, fontWeight = FontWeight.SemiBold)
                  }
                }
              }
            }
          }

          TierChip(
            label = "Quay lại",
            selected = false,
            activeColor = textSecondary,
            onClick = { onNavigateSubScreen("menu") },
            modifier = Modifier.fillMaxWidth(),
          )
        }
      }

      "logs" -> {
        if (!isAuthenticated || selectedTier != 1) {
          Column(
            modifier = Modifier
              .fillMaxWidth()
              .clip(RoundedCornerShape(16.dp))
              .background(cardBg)
              .border(1.dp, cardBorder, RoundedCornerShape(16.dp))
              .padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(8.dp),
          ) {
            Text("Chỉ Chủ nhà Cấp 1 mới có quyền xem Nhật ký hệ thống.", color = accentRed, fontSize = 13.sp)
            TierChip("Quay lại", false, textSecondary, { onNavigateSubScreen("menu") }, Modifier.fillMaxWidth())
          }
        } else {
          val dash = appState.logsDashboard
          Column(
            modifier = Modifier
              .fillMaxWidth()
              .clip(RoundedCornerShape(16.dp))
              .background(cardBg)
              .border(1.dp, cardBorder, RoundedCornerShape(16.dp))
              .padding(14.dp),
            verticalArrangement = Arrangement.spacedBy(10.dp),
          ) {
            Row(
              modifier = Modifier.fillMaxWidth(),
              horizontalArrangement = Arrangement.SpaceBetween,
              verticalAlignment = Alignment.CenterVertically,
            ) {
              Column {
                Text("Nhật ký & Cơ sở tri thức", color = textPrimary, fontSize = 15.sp, fontWeight = FontWeight.SemiBold)
                if (dash != null && dash.serverTimeVn.isNotBlank()) {
                  Text("Máy chủ: ${dash.serverTimeVn} · Tổng ${dash.totalLogs} sự kiện", color = textSecondary, fontSize = 11.sp)
                }
              }
              Box(
                modifier = Modifier
                  .clip(RoundedCornerShape(8.dp))
                  .background(bgDark)
                  .border(1.dp, cardBorder, RoundedCornerShape(8.dp))
                  .clickable { vm?.fetchLogsDashboard(logCategory, logSearchQuery) }
                  .padding(horizontal = 10.dp, vertical = 6.dp),
              ) {
                Text("Tải lại", color = accentCyan, fontSize = 11.sp, fontWeight = FontWeight.SemiBold)
              }
            }

            // Filter categories
            Row(
              modifier = Modifier.fillMaxWidth(),
              horizontalArrangement = Arrangement.spacedBy(6.dp),
            ) {
              listOf("ALL" to "Tất cả", "SECURITY" to "Bảo mật", "DEVICE" to "Thiết bị", "VOICE" to "Giọng nói").forEach { (cat, lbl) ->
                TierChip(
                  label = lbl,
                  selected = logCategory == cat,
                  activeColor = accentCyan,
                  onClick = {
                    logCategory = cat
                    vm?.fetchLogsDashboard(cat, logSearchQuery)
                  },
                  modifier = Modifier.weight(1f),
                )
              }
            }

            Row(
              modifier = Modifier.fillMaxWidth(),
              horizontalArrangement = Arrangement.spacedBy(8.dp),
              verticalAlignment = Alignment.CenterVertically,
            ) {
              OutlinedTextField(
                value = logSearchQuery,
                onValueChange = { logSearchQuery = it },
                placeholder = { Text("Tìm từ khóa nhật ký...", fontSize = 12.sp) },
                singleLine = true,
                modifier = Modifier.weight(1f),
              )
              Button(
                onClick = { vm?.fetchLogsDashboard(logCategory, logSearchQuery) },
                colors = ButtonDefaults.buttonColors(containerColor = accentCyan, contentColor = Color.White),
                shape = RoundedCornerShape(10.dp),
                modifier = Modifier.height(48.dp),
              ) {
                Text("Lọc", fontSize = 12.sp)
              }
            }

            if (appState.isLogsLoading) {
              Row(
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(8.dp),
              ) {
                CircularProgressIndicator(color = accentCyan, modifier = Modifier.size(18.dp))
                Text("Đang tải nhật ký từ máy chủ...", color = textSecondary, fontSize = 12.sp)
              }
            }

            // SQLite WAL & Automation DB stats (real backend data)
            if (dash != null) {
              Column(
                modifier = Modifier
                  .fillMaxWidth()
                  .clip(RoundedCornerShape(10.dp))
                  .background(bgDark)
                  .border(1.dp, cardBorder, RoundedCornerShape(10.dp))
                  .padding(10.dp),
                verticalArrangement = Arrangement.spacedBy(4.dp),
              ) {
                Text(
                  text = "SQLite ${dash.sqliteWal.journalMode} (${String.format(java.util.Locale.US, "%.1f", dash.sqliteWal.sizeKb)} KB) · Đồng bộ lúc ${appState.lastSyncTime.ifBlank { lastSyncTime }}",
                  color = textPrimary,
                  fontSize = 12.sp,
                  fontWeight = FontWeight.Medium,
                )
                Text(
                  text = "Hẹn giờ: ${dash.automationDatabase.activeTimersCount} · Luật: ${dash.automationDatabase.ifElseRulesCount} · Ngữ cảnh: ${dash.automationDatabase.customAliasesCount}",
                  color = textSecondary,
                  fontSize = 11.sp,
                )
                if (dash.connectionPools.isNotEmpty()) {
                  Text(
                    text = dash.connectionPools.joinToString(" · ") { "${it.poolName}: ${it.status}" },
                    color = textSecondary,
                    fontSize = 11.sp,
                    maxLines = 2,
                    overflow = TextOverflow.Ellipsis,
                  )
                }
              }
            }

            // Audit logs list
            val auditLogs = dash?.auditLogs.orEmpty()
            if (auditLogs.isEmpty()) {
              Text(
                text = if (dash == null) "Chưa tải được dữ liệu từ máy chủ." else "Không có nhật ký phù hợp bộ lọc.",
                color = textSecondary,
                fontSize = 12.sp,
              )
            } else {
              auditLogs.take(40).forEach { entry ->
                Column(
                  modifier = Modifier
                    .fillMaxWidth()
                    .clip(RoundedCornerShape(10.dp))
                    .background(bgDark)
                    .border(1.dp, cardBorder, RoundedCornerShape(10.dp))
                    .padding(horizontal = 10.dp, vertical = 8.dp),
                  verticalArrangement = Arrangement.spacedBy(2.dp),
                ) {
                  Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.SpaceBetween,
                  ) {
                    Text(
                      text = entry.event,
                      color = textPrimary,
                      fontSize = 12.sp,
                      fontWeight = FontWeight.SemiBold,
                      maxLines = 2,
                      overflow = TextOverflow.Ellipsis,
                      modifier = Modifier.weight(1f),
                    )
                    Spacer(modifier = Modifier.width(6.dp))
                    Text(
                      text = entry.category,
                      color = accentCyan,
                      fontSize = 10.sp,
                      fontWeight = FontWeight.Bold,
                    )
                  }
                  if (entry.detail.isNotBlank()) {
                    Text(entry.detail, color = textSecondary, fontSize = 11.sp, maxLines = 2, overflow = TextOverflow.Ellipsis)
                  }
                  Text("${entry.time} · ${entry.actor}", color = textSecondary, fontSize = 10.sp)
                }
              }
            }

            // Knowledge Base section & Add form
            Box(modifier = Modifier.fillMaxWidth().height(1.dp).background(cardBorder))
            Text(
              text = "Knowledge Base (${dash?.knowledgeBase?.size ?: 0})",
              color = textPrimary,
              fontSize = 13.sp,
              fontWeight = FontWeight.SemiBold,
            )
            dash?.knowledgeBase?.take(6)?.forEach { kb ->
              Column(
                modifier = Modifier
                  .fillMaxWidth()
                  .clip(RoundedCornerShape(8.dp))
                  .background(bgDark)
                  .border(1.dp, cardBorder, RoundedCornerShape(8.dp))
                  .padding(8.dp),
              ) {
                Text("${kb.topic} (Cấp <= ${kb.minTier})", color = textPrimary, fontSize = 12.sp, fontWeight = FontWeight.Medium)
                Text(kb.content, color = textSecondary, fontSize = 11.sp, maxLines = 2, overflow = TextOverflow.Ellipsis)
              }
            }

            OutlinedTextField(
              value = kbTopic,
              onValueChange = { kbTopic = it },
              placeholder = { Text("Chủ đề tri thức mới", fontSize = 12.sp) },
              singleLine = true,
              modifier = Modifier.fillMaxWidth(),
            )
            OutlinedTextField(
              value = kbContent,
              onValueChange = { kbContent = it },
              placeholder = { Text("Nội dung tri thức", fontSize = 12.sp) },
              modifier = Modifier.fillMaxWidth(),
            )
            OutlinedTextField(
              value = kbKeywords,
              onValueChange = { kbKeywords = it },
              placeholder = { Text("Từ khóa (ngăn cách dấu phẩy)", fontSize = 12.sp) },
              singleLine = true,
              modifier = Modifier.fillMaxWidth(),
            )
            Row(
              modifier = Modifier.fillMaxWidth(),
              horizontalArrangement = Arrangement.spacedBy(6.dp),
            ) {
              listOf(1 to "Cấp 1", 2 to "Cấp <=2", 3 to "Mọi cấp").forEach { (t, lbl) ->
                TierChip(lbl, kbMinTier == t, accentCyan, { kbMinTier = t }, Modifier.weight(1f))
              }
            }
            Button(
              onClick = {
                if (kbTopic.isNotBlank() && kbContent.isNotBlank()) {
                  vm?.addKnowledgeItem(kbTopic, kbContent, kbKeywords, kbMinTier)
                  kbTopic = ""
                  kbContent = ""
                  kbKeywords = ""
                }
              },
              colors = ButtonDefaults.buttonColors(containerColor = accentCyan, contentColor = Color.White),
              shape = RoundedCornerShape(10.dp),
              modifier = Modifier.fillMaxWidth().height(40.dp),
            ) {
              Text("Thêm vào Knowledge Base", fontSize = 12.sp, fontWeight = FontWeight.Medium)
            }
          }
        }
      }

      else -> {
        // Cài đặt (KHÔNG có "Vai trò thử" — chỉ cấu hình URL máy chủ, xem trạng thái realtime & tài liệu)
        Column(
          modifier = Modifier
            .fillMaxWidth()
            .clip(RoundedCornerShape(16.dp))
            .background(cardBg)
            .border(1.dp, cardBorder, RoundedCornerShape(16.dp))
            .padding(14.dp),
          verticalArrangement = Arrangement.spacedBy(10.dp),
        ) {
          Text(
            text = "Cấu hình URL Máy chủ",
            color = textPrimary,
            fontSize = 15.sp,
            fontWeight = FontWeight.SemiBold,
          )
          Text(
            text = "Đang dùng: ${appState.activeBaseUrl}" +
              if (appState.isCustomServerUrl) " (Tùy chỉnh — không fallback)" else " (Mặc định)",
            color = textSecondary,
            fontSize = 12.sp,
          )

          OutlinedTextField(
            value = serverUrlInput,
            onValueChange = { serverUrlInput = it },
            placeholder = { Text("VD: http://127.0.0.1:18088", fontSize = 13.sp) },
            singleLine = true,
            keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Uri),
            modifier = Modifier.fillMaxWidth(),
          )

          Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.spacedBy(8.dp),
          ) {
            Button(
              onClick = {
                val cleaned = serverUrlInput.trim()
                if (cleaned.isNotBlank()) {
                  vm?.saveServerUrlConfig(cleaned, isCustom = true)
                }
              },
              colors = ButtonDefaults.buttonColors(containerColor = accentCyan, contentColor = Color.White),
              shape = RoundedCornerShape(10.dp),
              modifier = Modifier.weight(1f).height(40.dp),
            ) {
              Text("Áp dụng URL", fontSize = 12.sp, fontWeight = FontWeight.SemiBold)
            }
            Button(
              onClick = {
                vm?.saveServerUrlConfig("", isCustom = false)
                serverUrlInput = "http://127.0.0.1:8088"
              },
              colors = ButtonDefaults.buttonColors(containerColor = bgDark, contentColor = textPrimary),
              shape = RoundedCornerShape(10.dp),
              modifier = Modifier
                .weight(1f)
                .height(40.dp)
                .border(1.dp, cardBorder, RoundedCornerShape(10.dp)),
            ) {
              Text("Khôi phục mặc định", fontSize = 12.sp, fontWeight = FontWeight.Medium)
            }
          }

          Box(modifier = Modifier.fillMaxWidth().height(1.dp).background(cardBorder))

          Text("Trạng thái kết nối thời gian thực", color = textPrimary, fontSize = 14.sp, fontWeight = FontWeight.SemiBold)
          ConnectionStatusBadge("SSE Events (/api/events)", appState.sseConnected, accentCyan, accentRed, textPrimary)
          ConnectionStatusBadge("WebSocket (/ws)", appState.wsConnected, accentCyan, accentRed, textPrimary)
          ConnectionStatusBadge(
            label = if (appState.geminiLiveModel.isNotBlank()) "Gemini Live (${appState.geminiLiveModel})" else "Gemini Live",
            connected = appState.geminiLiveConnected,
            accentCyan = accentCyan,
            accentRed = accentRed,
            textPrimary = textPrimary,
          )

          Box(modifier = Modifier.fillMaxWidth().height(1.dp).background(cardBorder))
          Text("Tài liệu & Mô phỏng phần cứng", color = textPrimary, fontSize = 14.sp, fontWeight = FontWeight.SemiBold)
          Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.spacedBy(8.dp),
          ) {
            TierChip("Lắp 3D v7", false, accentCyan, { activeDocViewer = DocViewerKind.MANUAL_V7 }, Modifier.weight(1f))
            TierChip("HD Khách", false, accentCyan, { activeDocViewer = DocViewerKind.GUEST_GUIDE }, Modifier.weight(1f))
            if (isAuthenticated && selectedTier in 1..2) {
              TierChip("Wokwi", false, accentCyan, { activeDocViewer = DocViewerKind.WOKWI }, Modifier.weight(1f))
            }
          }

          TierChip(
            label = "Quay lại",
            selected = false,
            activeColor = textSecondary,
            onClick = { onNavigateSubScreen("menu") },
            modifier = Modifier.fillMaxWidth(),
          )
        }
      }
    }
  }

  val viewerKind = activeDocViewer
  if (viewerKind != null) {
    WebDocViewerDialog(
      kind = viewerKind,
      onDismiss = { activeDocViewer = null },
    )
  }
}

@Composable
private fun ProfileInfoRow(
  label: String,
  value: String,
  textPrimary: Color,
  textSecondary: Color,
) {
  Row(
    modifier = Modifier.fillMaxWidth(),
    horizontalArrangement = Arrangement.SpaceBetween,
    verticalAlignment = Alignment.CenterVertically,
  ) {
    Text(label, color = textSecondary, fontSize = 13.sp)
    Text(
      text = value,
      color = textPrimary,
      fontSize = 14.sp,
      fontWeight = FontWeight.SemiBold,
      maxLines = 1,
      overflow = TextOverflow.Ellipsis,
      modifier = Modifier.padding(start = 12.dp),
    )
  }
}

@Composable
private fun MenuActionRow(
  title: String,
  textPrimary: Color,
  textSecondary: Color,
  onClick: () -> Unit,
) {
  Row(
    modifier = Modifier
      .fillMaxWidth()
      .clickable { onClick() }
      .padding(vertical = 3.dp),
    horizontalArrangement = Arrangement.SpaceBetween,
    verticalAlignment = Alignment.CenterVertically,
  ) {
    Text(title, color = textPrimary, fontSize = 14.sp)
    Text("›", color = textSecondary, fontSize = 16.sp)
  }
}

@Composable
private fun ConnectionStatusBadge(
  label: String,
  connected: Boolean,
  accentCyan: Color,
  accentRed: Color,
  textPrimary: Color,
) {
  Row(
    modifier = Modifier.fillMaxWidth(),
    horizontalArrangement = Arrangement.SpaceBetween,
    verticalAlignment = Alignment.CenterVertically,
  ) {
    Row(
      verticalAlignment = Alignment.CenterVertically,
      horizontalArrangement = Arrangement.spacedBy(8.dp),
    ) {
      Box(
        modifier = Modifier
          .size(8.dp)
          .clip(CircleShape)
          .background(if (connected) Color(0xFF15803D) else accentRed),
      )
      Text(label, color = textPrimary, fontSize = 12.sp)
    }
    Text(
      text = if (connected) "Đã kết nối" else "Chưa kết nối",
      color = if (connected) accentCyan else accentRed,
      fontSize = 12.sp,
      fontWeight = FontWeight.Medium,
    )
  }
}
