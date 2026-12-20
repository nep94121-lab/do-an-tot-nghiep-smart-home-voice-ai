package vn.edu.hust.seee.smarthome.ui.main.tabs

import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableDoubleStateOf
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalClipboardManager
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.AnnotatedString
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.input.PasswordVisualTransformation
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import vn.edu.hust.seee.smarthome.ui.main.ForgotPasswordScreen
import vn.edu.hust.seee.smarthome.ui.main.QrScannerScreen
import vn.edu.hust.seee.smarthome.ui.main.components.QrCodeImage
import vn.edu.hust.seee.smarthome.ui.main.components.TierChip
import vn.edu.hust.seee.smarthome.ui.main.components.formatRemainingTtlVi
import vn.edu.hust.seee.smarthome.ui.main.models.AuditLogEntry
import vn.edu.hust.seee.smarthome.ui.main.models.FamilyMemberEntry
import vn.edu.hust.seee.smarthome.ui.main.models.GuestInviteItem
import vn.edu.hust.seee.smarthome.ui.main.models.KnowledgeBaseEntry
import vn.edu.hust.seee.smarthome.ui.main.models.OtpRequestResult
import vn.edu.hust.seee.smarthome.ui.main.models.VoiceLatencyTelemetry

@Composable
fun AccountScreenTab(
  accountSubScreen: String,
  onNavigateSubScreen: (String) -> Unit,
  isAuthenticated: Boolean,
  selectedTier: Int,
  onSelectTier: (Int, String) -> Unit = { _, _ -> },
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
  historyLogs: List<String> = emptyList(),
  showTechLogs: Boolean = false,
  onToggleTechLogs: () -> Unit = {},
  lastDetectedF0: Double = 0.0,
  lastCosineScore: Double = 0.0,
  lastSyncTime: String = "",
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
  // Server URL config
  serverBaseUrl: String = "",
  activeWorkingBase: String = "",
  serverUrlInput: String = "",
  onServerUrlInputChange: (String) -> Unit = {},
  onSaveServerUrl: (String) -> Unit = {},
  onResetServerUrl: () -> Unit = {},
  // Auth3 OTP + Register
  authConfirmPassword: String = "",
  onAuthConfirmPasswordChange: (String) -> Unit = {},
  authOtpRequired: Boolean = false,
  authOtpResendCountdownSec: Int = 0,
  onResendLayer2Otp: () -> Unit = {},
  onCancelLayer2Otp: () -> Unit = {},
  onSendResetOtpDetailed: (suspend (email: String) -> OtpRequestResult)? = null,
  // Owner PIN
  ownerPinIsSet: Boolean? = null,
  ownerPinStatusMessage: String = "",
  ownerPinIsError: Boolean = false,
  onRefreshOwnerPinStatus: () -> Unit = {},
  onSendOwnerPinResetOtp: suspend () -> OtpRequestResult = { OtpRequestResult(false, "") },
  onConfirmOwnerPinReset: suspend (otp: String, newPin: String, confirmPin: String) -> Pair<Boolean, String> = { _, _, _ -> false to "" },
  // Allowlist & Voice Permission
  allowlistTargetTier: Int = 2,
  onAllowlistTargetTierChange: (Int) -> Unit = {},
  familyMembers: List<FamilyMemberEntry> = emptyList(),
  onRefreshAuthOverview: () -> Unit = {},
  onRevokeMemberPermission: (String) -> Unit = {},
  onSendVoicePermissionCommand: (String) -> Unit = {},
  // QR & Guest
  guestInviteTier: Int = 3,
  onGuestInviteTierChange: (Int) -> Unit = {},
  guestInviteExpiresAtEpochSec: Double? = null,
  guestInvitesList: List<GuestInviteItem> = emptyList(),
  onRefreshGuestInvites: () -> Unit = {},
  onRevokeGuestInvite: (String) -> Unit = {},
  guestSessionExpiresAtEpochSec: Double? = null,
  guestSessionDurationLabel: String = "",
  guestSessionName: String = "",
  // Logs & Knowledge Base
  auditLogs: List<AuditLogEntry> = emptyList(),
  knowledgeBaseItems: List<KnowledgeBaseEntry> = emptyList(),
  logsLoading: Boolean = false,
  logsErrorMessage: String = "",
  logsCategoryFilter: String = "",
  onLogsCategoryFilterChange: (String) -> Unit = {},
  logsSearchQuery: String = "",
  onLogsSearchQueryChange: (String) -> Unit = {},
  onRefreshLogsDashboard: () -> Unit = {},
  onAddKnowledgeEntry: (topic: String, keywords: String, content: String, minTier: Int) -> Unit = { _, _, _, _ -> },
  voiceTelemetry: VoiceLatencyTelemetry = VoiceLatencyTelemetry(),
  appVersionLabel: String = "",
  onCheckAppUpdate: () -> Unit = {},
) {
  var nowEpochSec by remember { mutableDoubleStateOf(System.currentTimeMillis() / 1000.0) }
  LaunchedEffect(accountSubScreen, isAuthenticated, selectedTier, guestSessionExpiresAtEpochSec, guestInviteExpiresAtEpochSec, guestInvitesList.size) {
    val needsTick = (isAuthenticated && selectedTier == 3 && guestSessionExpiresAtEpochSec != null) ||
      (accountSubScreen == "guest" && (guestInviteExpiresAtEpochSec != null || guestInvitesList.isNotEmpty()))
    if (needsTick) {
      while (true) {
        nowEpochSec = System.currentTimeMillis() / 1000.0
        delay(1000)
      }
    }
  }

  Column(
    modifier = modifier.fillMaxWidth().padding(bottom = 16.dp),
    verticalArrangement = Arrangement.spacedBy(10.dp),
  ) {
    when (accountSubScreen) {
      "menu" -> {
        // Card Hồ sơ
        Column(
          modifier = Modifier
            .fillMaxWidth()
            .clip(RoundedCornerShape(16.dp))
            .background(cardBg)
            .border(1.dp, cardBorder, RoundedCornerShape(16.dp))
            .padding(14.dp),
          verticalArrangement = Arrangement.spacedBy(8.dp),
        ) {
          Text(
            text = "Hồ sơ",
            color = textPrimary,
            fontSize = 16.sp,
            fontWeight = FontWeight.SemiBold,
          )

          Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.SpaceBetween,
            verticalAlignment = Alignment.CenterVertically,
          ) {
            Text("Vai trò", color = textSecondary, fontSize = 13.sp)
            Text(
              text = if (!isAuthenticated) {
                "Chưa đăng nhập"
              } else {
                when (selectedTier) {
                  1 -> "Chủ nhà (Tầng 1)"
                  2 -> "Gia đình (Tầng 2)"
                  else -> "Khách (Tầng 3)"
                }
              },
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
              text = if ((selectedTier == 2 || selectedTier == 3) && authEmail.isBlank()) {
                if (selectedTier == 3) "Khách" else "Thành viên"
              } else {
                "Email"
              },
              color = textSecondary,
              fontSize = 13.sp,
            )
            Text(
              text = when {
                !isAuthenticated -> "Chưa đăng nhập"
                authEmail.isNotBlank() -> authEmail
                guestSessionName.isNotBlank() -> guestSessionName
                selectedTier == 2 -> "Phiên QR gia đình"
                else -> "Phiên QR khách"
              },
              color = textPrimary,
              fontSize = 14.sp,
              fontWeight = FontWeight.SemiBold,
              maxLines = 1,
              overflow = TextOverflow.Ellipsis,
              modifier = Modifier.weight(1f, fill = false).padding(start = 12.dp),
            )
          }

          Box(modifier = Modifier.fillMaxWidth().height(1.dp).background(cardBorder))

          Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.SpaceBetween,
            verticalAlignment = Alignment.CenterVertically,
          ) {
            Text("Thời hạn", color = textSecondary, fontSize = 13.sp)
            val ttlLabel = when {
              !isAuthenticated -> "Chưa kích hoạt"
              selectedTier == 3 -> formatRemainingTtlVi(guestSessionExpiresAtEpochSec, nowEpochSec, guestSessionDurationLabel)
              else -> "Không giới hạn"
            }
            Text(
              text = ttlLabel,
              color = if (ttlLabel == "Đã hết hạn") accentRed else if (selectedTier == 3) accentCyan else textPrimary,
              fontSize = 13.sp,
              fontWeight = FontWeight.SemiBold,
              maxLines = 1,
              overflow = TextOverflow.Ellipsis,
              modifier = Modifier.padding(start = 12.dp),
            )
          }
        }

        // Card Quản lý
        Column(
          modifier = Modifier
            .fillMaxWidth()
            .clip(RoundedCornerShape(16.dp))
            .background(cardBg)
            .border(1.dp, cardBorder, RoundedCornerShape(16.dp))
            .padding(14.dp),
          verticalArrangement = Arrangement.spacedBy(6.dp),
        ) {
          Text(
            text = "Quản lý",
            color = textPrimary,
            fontSize = 15.sp,
            fontWeight = FontWeight.SemiBold,
          )

          MenuLinkItem("Đăng nhập / Xác thực", textPrimary, textSecondary) { onNavigateSubScreen("auth") }
          Box(modifier = Modifier.fillMaxWidth().height(1.dp).background(cardBorder))
          MenuLinkItem("Quét mã QR mời khách", textPrimary, textSecondary) { onNavigateSubScreen("qr_scanner") }
          Box(modifier = Modifier.fillMaxWidth().height(1.dp).background(cardBorder))
          MenuLinkItem("Quên mật khẩu", textPrimary, textSecondary) { onNavigateSubScreen("forgot_otp") }
          Box(modifier = Modifier.fillMaxWidth().height(1.dp).background(cardBorder))
          MenuLinkItem("Cài đặt máy chủ (${activeWorkingBase.ifBlank { serverBaseUrl.ifBlank { "Mặc định" } }})", textPrimary, textSecondary) {
            onNavigateSubScreen("settings")
          }
          Box(modifier = Modifier.fillMaxWidth().height(1.dp).background(cardBorder))
          MenuLinkItem(
            title = if (appVersionLabel.isNotBlank()) "Kiểm tra cập nhật ($appVersionLabel)" else "Kiểm tra cập nhật ứng dụng",
            textPrimary = textPrimary,
            textSecondary = textSecondary,
            onClick = onCheckAppUpdate,
          )

          if (isAuthenticated && selectedTier == 1) {
            Box(modifier = Modifier.fillMaxWidth().height(1.dp).background(cardBorder))
            MenuLinkItem("Lời mời QR & Khách", textPrimary, textSecondary) { onNavigateSubScreen("guest") }
            Box(modifier = Modifier.fillMaxWidth().height(1.dp).background(cardBorder))
            MenuLinkItem("Thành viên & Phân quyền", textPrimary, textSecondary) { onNavigateSubScreen("allowlist") }
            Box(modifier = Modifier.fillMaxWidth().height(1.dp).background(cardBorder))
            MenuLinkItem("Mã PIN Chủ nhà", textPrimary, textSecondary) { onNavigateSubScreen("owner_pin") }
            Box(modifier = Modifier.fillMaxWidth().height(1.dp).background(cardBorder))
            MenuLinkItem("Nhật ký & Tri thức hệ thống", textPrimary, textSecondary) { onNavigateSubScreen("logs") }
          }
        }

        if (isAuthenticated) {
          Button(
            onClick = onLogout,
            colors = ButtonDefaults.buttonColors(containerColor = cardBg, contentColor = accentRed),
            shape = RoundedCornerShape(10.dp),
            modifier = Modifier
              .fillMaxWidth()
              .heightIn(min = 46.dp)
              .border(1.dp, accentRed.copy(alpha = 0.45f), RoundedCornerShape(10.dp)),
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
              .heightIn(min = 46.dp),
          ) {
            Text("Đăng nhập tài khoản", fontSize = 14.sp, fontWeight = FontWeight.Medium)
          }
        }
      }

      "forgot_otp" -> {
        ForgotPasswordScreen(
          initialEmail = authEmail,
          onBack = { onNavigateSubScreen(if (isAuthenticated) "menu" else "auth") },
          onComplete = { onNavigateSubScreen("auth") },
          onSendResetOtp = onSendResetOtp,
          onVerifyResetOtp = onVerifyResetOtp,
          onConfirmResetPassword = onConfirmResetPassword,
          onSendResetOtpDetailed = onSendResetOtpDetailed,
        )
      }

      "qr_scanner" -> {
        QrScannerScreen(
          onCodeScanned = onQrCodeScanned,
          onClose = { onNavigateSubScreen(if (isAuthenticated) "menu" else "auth") },
        )
      }

      "auth" -> {
        var isRegisterMode by remember { mutableStateOf(false) }

        Column(
          modifier = Modifier
            .fillMaxWidth()
            .clip(RoundedCornerShape(16.dp))
            .background(cardBg)
            .border(1.dp, cardBorder, RoundedCornerShape(16.dp))
            .padding(14.dp),
          verticalArrangement = Arrangement.spacedBy(10.dp),
        ) {
          if (authOtpRequired) {
            // Bước 2/2: Xác thực OTP 2 bước (Auth3)
            Text(
              text = "Xác thực OTP Gmail (Bước 2/2)",
              color = textPrimary,
              fontSize = 16.sp,
              fontWeight = FontWeight.SemiBold,
            )
            Text(
              text = "Nhập mã OTP 6 chữ số đã gửi tới email của bạn để hoàn tất đăng nhập Chủ nhà.",
              color = textSecondary,
              fontSize = 12.sp,
            )
            OutlinedTextField(
              value = authOtpInput,
              onValueChange = { raw -> onAuthOtpInputChange(raw.filter { it.isDigit() }.take(6)) },
              label = { Text("Mã OTP 6 chữ số", fontSize = 12.sp) },
              placeholder = { Text("000000", fontSize = 13.sp) },
              singleLine = true,
              keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Number),
              modifier = Modifier.fillMaxWidth(),
            )
            val hideDefaultLoginHint = isRegisterMode &&
              authStatusMessage == "Nhập email và mật khẩu để đăng nhập hoặc quét mã QR mời khách."
            if (authStatusMessage.isNotBlank() && !hideDefaultLoginHint) {
              Text(
                text = authStatusMessage,
                color = authStatusColor,
                fontSize = 12.sp,
                fontWeight = FontWeight.Medium,
              )
            }
            Button(
              onClick = onPerformLayer2OtpVerify,
              colors = ButtonDefaults.buttonColors(containerColor = accentCyan, contentColor = Color.White),
              shape = RoundedCornerShape(10.dp),
              modifier = Modifier.fillMaxWidth().heightIn(min = 46.dp),
            ) {
              Text("Xác nhận mã OTP", fontSize = 14.sp, fontWeight = FontWeight.Medium)
            }
            Button(
              onClick = onResendLayer2Otp,
              enabled = authOtpResendCountdownSec <= 0,
              colors = ButtonDefaults.buttonColors(
                containerColor = cardBg,
                contentColor = if (authOtpResendCountdownSec <= 0) accentCyan else textSecondary,
              ),
              shape = RoundedCornerShape(10.dp),
              modifier = Modifier
                .fillMaxWidth()
                .heightIn(min = 44.dp)
                .border(1.dp, cardBorder, RoundedCornerShape(10.dp)),
            ) {
              Text(
                text = if (authOtpResendCountdownSec > 0) "Gửi lại OTP (${authOtpResendCountdownSec}s)" else "Gửi lại mã OTP",
                fontSize = 13.sp,
                fontWeight = FontWeight.Medium,
              )
            }
            Button(
              onClick = onCancelLayer2Otp,
              colors = ButtonDefaults.buttonColors(containerColor = bgDark, contentColor = textPrimary),
              shape = RoundedCornerShape(10.dp),
              modifier = Modifier
                .fillMaxWidth()
                .heightIn(min = 44.dp)
                .border(1.dp, cardBorder, RoundedCornerShape(10.dp)),
            ) {
              Text("Quay lại nhập mật khẩu", fontSize = 13.sp, fontWeight = FontWeight.Medium)
            }
          } else {
            // Chuyển đổi Đăng nhập / Đăng ký
            Row(
              modifier = Modifier.fillMaxWidth(),
              horizontalArrangement = Arrangement.spacedBy(8.dp),
            ) {
              TierChip(
                label = "Đăng nhập",
                selected = !isRegisterMode,
                activeColor = accentCyan,
                onClick = { isRegisterMode = false },
                modifier = Modifier.weight(1f),
              )
              TierChip(
                label = "Đăng ký tài khoản",
                selected = isRegisterMode,
                activeColor = accentCyan,
                onClick = { isRegisterMode = true },
                modifier = Modifier.weight(1f),
              )
            }

            Text(
              text = if (isRegisterMode) {
                "Tạo tài khoản mới với xác nhận mật khẩu. Chủ nhà sẽ cấp quyền sử dụng sau khi đăng ký."
              } else {
                "Nhập tài khoản đã đăng ký. Chủ nhà Cấp 1 xác nhận thêm OTP Gmail khi được yêu cầu."
              },
              color = textSecondary,
              fontSize = 12.sp,
            )

            OutlinedTextField(
              value = authEmail,
              onValueChange = onAuthEmailChange,
              label = { Text("Email tài khoản", fontSize = 12.sp) },
              placeholder = { Text("name@gmail.com", fontSize = 13.sp) },
              singleLine = true,
              keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Email),
              modifier = Modifier.fillMaxWidth(),
            )
            OutlinedTextField(
              value = authPassword,
              onValueChange = onAuthPasswordChange,
              label = { Text("Mật khẩu", fontSize = 12.sp) },
              placeholder = { Text("Nhập mật khẩu", fontSize = 13.sp) },
              singleLine = true,
              visualTransformation = PasswordVisualTransformation(),
              keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Password),
              modifier = Modifier.fillMaxWidth(),
            )

            if (isRegisterMode) {
              OutlinedTextField(
                value = authConfirmPassword,
                onValueChange = onAuthConfirmPasswordChange,
                label = { Text("Xác nhận mật khẩu", fontSize = 12.sp) },
                placeholder = { Text("Nhập lại mật khẩu", fontSize = 13.sp) },
                singleLine = true,
                visualTransformation = PasswordVisualTransformation(),
                keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Password),
                modifier = Modifier.fillMaxWidth(),
              )
              if (authConfirmPassword.isNotEmpty() && authConfirmPassword != authPassword) {
                Text(
                  text = "Mật khẩu xác nhận chưa khớp.",
                  color = accentRed,
                  fontSize = 12.sp,
                )
              }
            }

            val hideDefaultLoginHint = isRegisterMode &&
              authStatusMessage == "Nhập email và mật khẩu để đăng nhập hoặc quét mã QR mời khách."
            if (authStatusMessage.isNotBlank() && !hideDefaultLoginHint) {
              Text(
                text = authStatusMessage,
                color = authStatusColor,
                fontSize = 12.sp,
                fontWeight = FontWeight.Medium,
              )
            }

            if (isRegisterMode) {
              Button(
                onClick = onPerformRegister,
                colors = ButtonDefaults.buttonColors(containerColor = accentCyan, contentColor = Color.White),
                shape = RoundedCornerShape(10.dp),
                modifier = Modifier.fillMaxWidth().heightIn(min = 46.dp),
              ) {
                Text("Đăng ký tài khoản", fontSize = 14.sp, fontWeight = FontWeight.Medium)
              }
            } else {
              Button(
                onClick = { onPerformLayer1Login("password") },
                colors = ButtonDefaults.buttonColors(containerColor = accentCyan, contentColor = Color.White),
                shape = RoundedCornerShape(10.dp),
                modifier = Modifier.fillMaxWidth().heightIn(min = 46.dp),
              ) {
                Text("Đăng nhập", fontSize = 14.sp, fontWeight = FontWeight.Medium)
              }
              Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
              ) {
                Text(
                  text = "Quên mật khẩu?",
                  color = accentCyan,
                  fontSize = 12.sp,
                  fontWeight = FontWeight.Medium,
                  modifier = Modifier
                    .clip(RoundedCornerShape(6.dp))
                    .clickable { onNavigateSubScreen("forgot_otp") }
                    .padding(horizontal = 4.dp, vertical = 6.dp),
                )
                Text(
                  text = "Đổi địa chỉ máy chủ",
                  color = textSecondary,
                  fontSize = 12.sp,
                  fontWeight = FontWeight.Medium,
                  modifier = Modifier
                    .clip(RoundedCornerShape(6.dp))
                    .clickable { onNavigateSubScreen("settings") }
                    .padding(horizontal = 4.dp, vertical = 6.dp),
                )
              }
            }

            Box(modifier = Modifier.fillMaxWidth().height(1.dp).background(cardBorder))

            Button(
              onClick = { onNavigateSubScreen("qr_scanner") },
              colors = ButtonDefaults.buttonColors(containerColor = cardBg, contentColor = textPrimary),
              shape = RoundedCornerShape(10.dp),
              modifier = Modifier
                .fillMaxWidth()
                .heightIn(min = 46.dp)
                .border(1.dp, cardBorder, RoundedCornerShape(10.dp)),
            ) {
              Text("Quét mã QR mời khách", fontSize = 13.sp, fontWeight = FontWeight.Medium)
            }
          }
        }
      }

      "allowlist" -> {
        var voicePermCmd by remember { mutableStateOf("") }

        LaunchedEffect(Unit) {
          onRefreshAuthOverview()
        }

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
            text = "Cấp quyền thành viên (Allowlist)",
            color = textPrimary,
            fontSize = 15.sp,
            fontWeight = FontWeight.SemiBold,
          )
          OutlinedTextField(
            value = allowlistTargetEmail,
            onValueChange = onAllowlistTargetEmailChange,
            label = { Text("Email thành viên", fontSize = 12.sp) },
            placeholder = { Text("thanhvien@gmail.com", fontSize = 13.sp) },
            singleLine = true,
            keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Email),
            modifier = Modifier.fillMaxWidth(),
          )
          Text("Chọn bậc phân quyền:", color = textSecondary, fontSize = 12.sp)
          Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.spacedBy(8.dp),
          ) {
            TierChip(
              label = "Tầng 2 · Gia đình",
              selected = allowlistTargetTier == 2,
              activeColor = accentCyan,
              onClick = { onAllowlistTargetTierChange(2) },
              modifier = Modifier.weight(1f),
            )
            TierChip(
              label = "Tầng 3 · Khách",
              selected = allowlistTargetTier == 3,
              activeColor = accentCyan,
              onClick = { onAllowlistTargetTierChange(3) },
              modifier = Modifier.weight(1f),
            )
          }
          if (allowlistStatusMessage.isNotEmpty()) {
            Text(
              text = allowlistStatusMessage,
              color = allowlistStatusColor,
              fontSize = 12.sp,
              fontWeight = FontWeight.Medium,
            )
          }
          Button(
            onClick = onSubmitAddFamilyEmail,
            colors = ButtonDefaults.buttonColors(containerColor = accentCyan, contentColor = Color.White),
            shape = RoundedCornerShape(10.dp),
            modifier = Modifier.fillMaxWidth().heightIn(min = 44.dp),
          ) {
            Text("Cấp quyền cho email này", fontSize = 13.sp, fontWeight = FontWeight.Medium)
          }
        }

        // Khẩu lệnh phân quyền
        Column(
          modifier = Modifier
            .fillMaxWidth()
            .clip(RoundedCornerShape(16.dp))
            .background(cardBg)
            .border(1.dp, cardBorder, RoundedCornerShape(16.dp))
            .padding(14.dp),
          verticalArrangement = Arrangement.spacedBy(8.dp),
        ) {
          Text(
            text = "Khẩu lệnh phân quyền",
            color = textPrimary,
            fontSize = 15.sp,
            fontWeight = FontWeight.SemiBold,
          )
          Text(
            text = "VD: \"Cấp quyền tầng 2 cho Thành viên A\" hoặc \"Thu hồi quyền Thành viên B\"",
            color = textSecondary,
            fontSize = 12.sp,
          )
          OutlinedTextField(
            value = voicePermCmd,
            onValueChange = { voicePermCmd = it },
            placeholder = { Text("Nhập khẩu lệnh phân quyền...", fontSize = 13.sp) },
            singleLine = true,
            modifier = Modifier.fillMaxWidth(),
          )
          Button(
            onClick = {
              val clean = voicePermCmd.trim()
              if (clean.isNotEmpty()) {
                onSendVoicePermissionCommand(clean)
                voicePermCmd = ""
              }
            },
            colors = ButtonDefaults.buttonColors(containerColor = accentCyan, contentColor = Color.White),
            shape = RoundedCornerShape(10.dp),
            modifier = Modifier.fillMaxWidth().heightIn(min = 44.dp),
          ) {
            Text("Thực thi khẩu lệnh", fontSize = 13.sp, fontWeight = FontWeight.Medium)
          }
        }

        // Danh sách thành viên đã cấp quyền + nút Thu hồi độc lập
        Column(
          modifier = Modifier
            .fillMaxWidth()
            .clip(RoundedCornerShape(16.dp))
            .background(cardBg)
            .border(1.dp, cardBorder, RoundedCornerShape(16.dp))
            .padding(14.dp),
          verticalArrangement = Arrangement.spacedBy(8.dp),
        ) {
          Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.SpaceBetween,
            verticalAlignment = Alignment.CenterVertically,
          ) {
            Text(
              text = "Danh sách đã cấp quyền",
              color = textPrimary,
              fontSize = 15.sp,
              fontWeight = FontWeight.SemiBold,
            )
            Box(
              modifier = Modifier
                .heightIn(min = 36.dp)
                .clip(RoundedCornerShape(8.dp))
                .background(Color(0xFFE6F3F2))
                .border(1.dp, accentCyan, RoundedCornerShape(8.dp))
                .clickable { onRefreshAuthOverview() }
                .padding(horizontal = 10.dp, vertical = 6.dp),
              contentAlignment = Alignment.Center,
            ) {
              Text("Làm mới", color = accentCyan, fontSize = 12.sp, fontWeight = FontWeight.Medium)
            }
          }

          if (familyMembers.isEmpty()) {
            Text(
              text = "Chưa có thành viên nào trong danh sách.",
              color = textSecondary,
              fontSize = 12.sp,
            )
          } else {
            familyMembers.forEach { member ->
              val isOwner = member.tier == 1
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
                Column(
                  modifier = Modifier.weight(1f).padding(end = 8.dp),
                  verticalArrangement = Arrangement.spacedBy(2.dp),
                ) {
                  Text(
                    text = member.displayName.ifBlank { member.email.ifBlank { member.id } },
                    color = textPrimary,
                    fontSize = 13.sp,
                    fontWeight = FontWeight.SemiBold,
                    maxLines = 1,
                    overflow = TextOverflow.Ellipsis,
                  )
                  if (member.email.isNotBlank()) {
                    Text(
                      text = member.email,
                      color = textSecondary,
                      fontSize = 11.sp,
                      maxLines = 1,
                      overflow = TextOverflow.Ellipsis,
                    )
                  }
                  Text(
                    text = "Tầng ${member.tier} (${member.role}) · ${if (member.active) "Đang hoạt động" else "Đã thu hồi"}",
                    color = if (member.active) accentCyan else accentRed,
                    fontSize = 11.sp,
                    fontWeight = FontWeight.Medium,
                  )
                }
                if (!isOwner && member.active) {
                  Button(
                    onClick = { onRevokeMemberPermission(member.id.ifBlank { member.email }) },
                    colors = ButtonDefaults.buttonColors(containerColor = Color(0xFFFDF2F2), contentColor = accentRed),
                    shape = RoundedCornerShape(8.dp),
                    contentPadding = PaddingValues(horizontal = 12.dp, vertical = 6.dp),
                    modifier = Modifier
                      .heightIn(min = 40.dp)
                      .border(1.dp, Color(0xFFF1C6C5), RoundedCornerShape(8.dp)),
                  ) {
                    Text("Thu hồi", fontSize = 12.sp, fontWeight = FontWeight.Medium)
                  }
                }
              }
            }
          }
        }
      }

      "owner_pin" -> {
        val scope = rememberCoroutineScope()
        var pinOtpInput by remember { mutableStateOf("") }
        var newPinInput by remember { mutableStateOf("") }
        var confirmPinInput by remember { mutableStateOf("") }
        var localPinMsg by remember { mutableStateOf("") }
        var localPinError by remember { mutableStateOf(false) }
        var pinCountdown by remember { mutableIntStateOf(0) }
        var pinBusy by remember { mutableStateOf(false) }

        LaunchedEffect(Unit) {
          onRefreshOwnerPinStatus()
        }
        LaunchedEffect(pinCountdown) {
          if (pinCountdown > 0) {
            delay(1000)
            pinCountdown -= 1
          }
        }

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
            Text(
              text = "Quản lý mã PIN Chủ nhà",
              color = textPrimary,
              fontSize = 15.sp,
              fontWeight = FontWeight.SemiBold,
            )
            Text(
              text = when (ownerPinIsSet) {
                true -> "Đã thiết lập"
                false -> "Chưa thiết lập"
                null -> "Đang kiểm tra"
              },
              color = if (ownerPinIsSet == true) accentCyan else Color(0xFF9D6825),
              fontSize = 11.sp,
              fontWeight = FontWeight.SemiBold,
              modifier = Modifier
                .clip(RoundedCornerShape(999.dp))
                .background(if (ownerPinIsSet == true) Color(0xFFE6F3F2) else Color(0xFFF6EFE4))
                .padding(horizontal = 8.dp, vertical = 3.dp),
            )
          }

          Text(
            text = "Nếu quên mã PIN 4 số dùng để cấp mã QR mời khách, hãy gửi mã OTP xác nhận về Gmail của Chủ nhà để đặt lại.",
            color = textSecondary,
            fontSize = 12.sp,
          )

          Button(
            onClick = {
              pinBusy = true
              localPinMsg = ""
              scope.launch {
                val res = onSendOwnerPinResetOtp()
                pinBusy = false
                localPinError = !res.ok
                localPinMsg = res.message.ifBlank {
                  if (res.ok) "Đã gửi mã OTP đặt lại PIN về Gmail." else "Không thể gửi OTP đặt lại PIN."
                }
                if (res.ok) {
                  pinCountdown = if (res.retryAfterSeconds > 0) res.retryAfterSeconds else 60
                } else if (res.retryAfterSeconds > 0) {
                  pinCountdown = res.retryAfterSeconds
                }
              }
            },
            enabled = !pinBusy && pinCountdown <= 0,
            colors = ButtonDefaults.buttonColors(containerColor = accentCyan, contentColor = Color.White),
            shape = RoundedCornerShape(10.dp),
            modifier = Modifier.fillMaxWidth().heightIn(min = 44.dp),
          ) {
            Text(
              text = if (pinCountdown > 0) "Gửi lại OTP (${pinCountdown}s)" else "Gửi mã OTP đặt lại PIN",
              fontSize = 13.sp,
              fontWeight = FontWeight.Medium,
            )
          }

          OutlinedTextField(
            value = pinOtpInput,
            onValueChange = { raw -> pinOtpInput = raw.filter { it.isDigit() }.take(6) },
            label = { Text("Mã OTP 6 số từ Gmail", fontSize = 12.sp) },
            singleLine = true,
            keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Number),
            modifier = Modifier.fillMaxWidth(),
          )
          OutlinedTextField(
            value = newPinInput,
            onValueChange = { raw -> newPinInput = raw.filter { it.isDigit() }.take(4) },
            label = { Text("Mã PIN mới (4 chữ số)", fontSize = 12.sp) },
            singleLine = true,
            visualTransformation = PasswordVisualTransformation(),
            keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.NumberPassword),
            modifier = Modifier.fillMaxWidth(),
          )
          OutlinedTextField(
            value = confirmPinInput,
            onValueChange = { raw -> confirmPinInput = raw.filter { it.isDigit() }.take(4) },
            label = { Text("Xác nhận mã PIN mới", fontSize = 12.sp) },
            singleLine = true,
            visualTransformation = PasswordVisualTransformation(),
            keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.NumberPassword),
            modifier = Modifier.fillMaxWidth(),
          )

          val displayMsg = localPinMsg.ifBlank { ownerPinStatusMessage }
          val displayErr = if (localPinMsg.isNotBlank()) localPinError else ownerPinIsError
          if (displayMsg.isNotBlank()) {
            Text(
              text = displayMsg,
              color = if (displayErr) accentRed else accentCyan,
              fontSize = 12.sp,
              fontWeight = FontWeight.Medium,
            )
          }

          Button(
            onClick = {
              when {
                pinOtpInput.length != 6 -> {
                  localPinError = true
                  localPinMsg = "Vui lòng nhập đủ 6 chữ số mã OTP."
                }
                newPinInput.length != 4 -> {
                  localPinError = true
                  localPinMsg = "Mã PIN mới phải gồm đúng 4 chữ số."
                }
                newPinInput != confirmPinInput -> {
                  localPinError = true
                  localPinMsg = "Mã PIN xác nhận không khớp."
                }
                else -> {
                  pinBusy = true
                  scope.launch {
                    val (ok, msg) = onConfirmOwnerPinReset(pinOtpInput, newPinInput, confirmPinInput)
                    pinBusy = false
                    localPinError = !ok
                    localPinMsg = msg.ifBlank {
                      if (ok) "Đã đặt lại mã PIN Chủ nhà thành công." else "Không thể đặt lại mã PIN."
                    }
                    if (ok) {
                      pinOtpInput = ""
                      newPinInput = ""
                      confirmPinInput = ""
                      onRefreshOwnerPinStatus()
                    }
                  }
                }
              }
            },
            enabled = !pinBusy,
            colors = ButtonDefaults.buttonColors(containerColor = accentCyan, contentColor = Color.White),
            shape = RoundedCornerShape(10.dp),
            modifier = Modifier.fillMaxWidth().heightIn(min = 44.dp),
          ) {
            Text("Đặt lại mã PIN", fontSize = 14.sp, fontWeight = FontWeight.Medium)
          }
        }
      }

      "guest" -> {
        LaunchedEffect(Unit) {
          onRefreshGuestInvites()
        }

        // Tạo mã mời QR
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
            text = "Tạo mã mời QR",
            color = textPrimary,
            fontSize = 15.sp,
            fontWeight = FontWeight.SemiBold,
          )
          Text(
            text = "Chọn bậc quyền (Tầng 2 hoặc Tầng 3) và thời hạn hiệu lực.",
            color = textSecondary,
            fontSize = 12.sp,
          )
          OutlinedTextField(
            value = newMemberName,
            onValueChange = onNewMemberNameChange,
            label = { Text("Tên khách / thành viên", fontSize = 12.sp) },
            placeholder = { Text("VD: Khách đến chơi", fontSize = 13.sp) },
            singleLine = true,
            modifier = Modifier.fillMaxWidth(),
          )

          Text("Bậc quyền:", color = textSecondary, fontSize = 12.sp)
          Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.spacedBy(8.dp),
          ) {
            TierChip(
              label = "Tầng 2 · Gia đình",
              selected = guestInviteTier == 2,
              activeColor = accentCyan,
              onClick = { onGuestInviteTierChange(2) },
              modifier = Modifier.weight(1f),
            )
            TierChip(
              label = "Tầng 3 · Khách",
              selected = guestInviteTier == 3,
              activeColor = accentCyan,
              onClick = { onGuestInviteTierChange(3) },
              modifier = Modifier.weight(1f),
            )
          }

          Text("Thời hạn hiệu lực (TTL):", color = textSecondary, fontSize = 12.sp)
          val ttlOptions = listOf(
            "10m" to "10 phút",
            "1h" to "1 giờ",
            "1d" to "1 ngày",
            "2d" to "2 ngày",
            "3d" to "3 ngày",
            "1w" to "7 ngày",
            "1m" to "1 tháng",
            "1y" to "1 năm",
          )
          ttlOptions.chunked(4).forEach { rowItems ->
            Row(
              modifier = Modifier.fillMaxWidth(),
              horizontalArrangement = Arrangement.spacedBy(6.dp),
            ) {
              rowItems.forEach { (dur, lbl) ->
                TierChip(
                  label = lbl,
                  selected = guestQrDuration == dur,
                  activeColor = accentCyan,
                  onClick = { onGuestQrDurationChange(dur) },
                  modifier = Modifier.weight(1f),
                )
              }
            }
          }

          OutlinedTextField(
            value = guestPinInput,
            onValueChange = { raw -> onGuestPinInputChange(raw.filter { it.isDigit() }.take(4)) },
            label = { Text("Mã PIN Chủ nhà (4 số)", fontSize = 12.sp) },
            placeholder = { Text("****", fontSize = 13.sp) },
            singleLine = true,
            visualTransformation = PasswordVisualTransformation(),
            keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.NumberPassword),
            modifier = Modifier.fillMaxWidth(),
          )
          if (guestNeedsPinSetup || ownerPinIsSet == false) {
            OutlinedTextField(
              value = guestPinConfirmInput,
              onValueChange = { raw -> onGuestPinConfirmInputChange(raw.filter { it.isDigit() }.take(4)) },
              label = { Text("Xác nhận mã PIN 4 số (lần đầu)", fontSize = 12.sp) },
              singleLine = true,
              visualTransformation = PasswordVisualTransformation(),
              keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.NumberPassword),
              modifier = Modifier.fillMaxWidth(),
            )
          }

          if (guestInviteStatus.isNotBlank()) {
            Text(
              text = guestInviteStatus,
              color = if (guestInviteIsError) accentRed else accentCyan,
              fontSize = 12.sp,
              fontWeight = FontWeight.Medium,
            )
          }

          Button(
            onClick = onCreateGuestInvite,
            colors = ButtonDefaults.buttonColors(containerColor = accentCyan),
            shape = RoundedCornerShape(10.dp),
            modifier = Modifier.fillMaxWidth().heightIn(min = 46.dp),
          ) {
            Text("Tạo mã mời QR", color = Color.White, fontSize = 14.sp, fontWeight = FontWeight.Medium)
          }

          if (guestInviteToken.isNotBlank() || guestInviteUrl.isNotBlank()) {
            val clipboardManager = LocalClipboardManager.current
            val qrPayload = guestInviteUrl.ifBlank { guestInviteToken }
            val maskedToken = if (guestInviteToken.length > 14) {
              "${guestInviteToken.take(6)}••••••${guestInviteToken.takeLast(6)}"
            } else {
              "••••••"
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
                text = "Mã QR mời ${if (guestInviteTier == 2) "Gia đình (Tầng 2)" else "Khách (Tầng 3)"}",
                color = textPrimary,
                fontSize = 13.sp,
                fontWeight = FontWeight.SemiBold,
              )
              QrCodeImage(content = qrPayload, sizeDp = 200)
              Text(
                text = "Mã: $maskedToken · ${formatRemainingTtlVi(guestInviteExpiresAtEpochSec, nowEpochSec)}",
                color = accentCyan,
                fontSize = 12.sp,
                fontWeight = FontWeight.SemiBold,
              )
              Button(
                onClick = { clipboardManager.setText(AnnotatedString(qrPayload)) },
                colors = ButtonDefaults.buttonColors(containerColor = cardBg, contentColor = accentCyan),
                shape = RoundedCornerShape(8.dp),
                modifier = Modifier
                  .fillMaxWidth()
                  .heightIn(min = 44.dp)
                  .border(1.dp, accentCyan, RoundedCornerShape(8.dp))
                  .semantics { contentDescription = "guest_invite_ready" },
              ) {
                Text("Sao chép link / mã mời", fontSize = 13.sp, fontWeight = FontWeight.Medium)
              }
            }
          }
        }

        // Danh sách mã mời đã cấp & Thu hồi
        Column(
          modifier = Modifier
            .fillMaxWidth()
            .clip(RoundedCornerShape(16.dp))
            .background(cardBg)
            .border(1.dp, cardBorder, RoundedCornerShape(16.dp))
            .padding(14.dp),
          verticalArrangement = Arrangement.spacedBy(8.dp),
        ) {
          Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.SpaceBetween,
            verticalAlignment = Alignment.CenterVertically,
          ) {
            Text(
              text = "Danh sách mã mời (${guestInvitesList.size})",
              color = textPrimary,
              fontSize = 15.sp,
              fontWeight = FontWeight.SemiBold,
            )
            Box(
              modifier = Modifier
                .heightIn(min = 36.dp)
                .clip(RoundedCornerShape(8.dp))
                .background(Color(0xFFE6F3F2))
                .border(1.dp, accentCyan, RoundedCornerShape(8.dp))
                .clickable { onRefreshGuestInvites() }
                .padding(horizontal = 10.dp, vertical = 6.dp),
              contentAlignment = Alignment.Center,
            ) {
              Text("Làm mới", color = accentCyan, fontSize = 12.sp, fontWeight = FontWeight.Medium)
            }
          }

          if (guestInvitesList.isEmpty()) {
            Text(
              text = "Chưa có mã mời QR nào.",
              color = textSecondary,
              fontSize = 12.sp,
            )
          } else {
            guestInvitesList.forEach { inv ->
              val ttlStr = if (inv.revoked) {
                "Đã thu hồi"
              } else {
                formatRemainingTtlVi(inv.expiresAtEpochSec, nowEpochSec, inv.durationLabel)
              }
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
                Column(
                  modifier = Modifier.weight(1f).padding(end = 8.dp),
                  verticalArrangement = Arrangement.spacedBy(2.dp),
                ) {
                  Text(
                    text = "${inv.guestName.ifBlank { "Khách" }} · Tầng ${inv.tier}",
                    color = textPrimary,
                    fontSize = 13.sp,
                    fontWeight = FontWeight.SemiBold,
                    maxLines = 1,
                    overflow = TextOverflow.Ellipsis,
                  )
                  Text(
                    text = "${inv.durationLabel.ifBlank { inv.durationCode }} · Đã dùng: ${inv.redeemCount}",
                    color = textSecondary,
                    fontSize = 11.sp,
                  )
                  Text(
                    text = ttlStr,
                    color = if (inv.revoked || ttlStr == "Đã hết hạn") accentRed else accentCyan,
                    fontSize = 11.sp,
                    fontWeight = FontWeight.Medium,
                  )
                }
                if (!inv.revoked) {
                  Button(
                    onClick = { onRevokeGuestInvite(inv.inviteId) },
                    colors = ButtonDefaults.buttonColors(containerColor = Color(0xFFFDF2F2), contentColor = accentRed),
                    shape = RoundedCornerShape(8.dp),
                    contentPadding = PaddingValues(horizontal = 12.dp, vertical = 6.dp),
                    modifier = Modifier
                      .heightIn(min = 40.dp)
                      .border(1.dp, Color(0xFFF1C6C5), RoundedCornerShape(8.dp)),
                  ) {
                    Text("Thu hồi", fontSize = 12.sp, fontWeight = FontWeight.Medium)
                  }
                }
              }
            }
          }
        }
      }

      "logs" -> {
        LogsScreenTab(
          selectedTier = selectedTier,
          auditLogs = auditLogs,
          knowledgeBaseItems = knowledgeBaseItems,
          logsLoading = logsLoading,
          logsErrorMessage = logsErrorMessage,
          logsCategoryFilter = logsCategoryFilter,
          onLogsCategoryFilterChange = onLogsCategoryFilterChange,
          logsSearchQuery = logsSearchQuery,
          onLogsSearchQueryChange = onLogsSearchQueryChange,
          onRefreshLogsDashboard = onRefreshLogsDashboard,
          onAddKnowledgeEntry = onAddKnowledgeEntry,
          voiceTelemetry = voiceTelemetry,
          lastSyncTime = lastSyncTime,
          accentCyan = accentCyan,
          accentRed = accentRed,
          cardBg = cardBg,
          cardBorder = cardBorder,
          bgDark = bgDark,
          textPrimary = textPrimary,
          textSecondary = textSecondary,
        )
      }

      else -> {
        // Cài đặt máy chủ SmartHome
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
            text = "Cài đặt máy chủ SmartHome",
            color = textPrimary,
            fontSize = 15.sp,
            fontWeight = FontWeight.SemiBold,
          )
          Text(
            text = "URL đang cấu hình: ${serverBaseUrl.ifBlank { "Mặc định hệ thống" }}",
            color = textSecondary,
            fontSize = 12.sp,
          )
          Text(
            text = "Kênh đang kết nối: ${activeWorkingBase.ifBlank { "Chưa kết nối" }}",
            color = if (activeWorkingBase.isNotBlank()) accentCyan else textSecondary,
            fontSize = 12.sp,
            fontWeight = FontWeight.Medium,
          )
          OutlinedTextField(
            value = serverUrlInput,
            onValueChange = onServerUrlInputChange,
            label = { Text("Địa chỉ Server URL", fontSize = 12.sp) },
            placeholder = { Text("https://desktop-iavbgcd.tail3020d6.ts.net", fontSize = 12.sp) },
            singleLine = true,
            keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Uri),
            modifier = Modifier.fillMaxWidth(),
          )
          Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.spacedBy(6.dp),
          ) {
            listOf(
              "Tailscale" to "https://desktop-iavbgcd.tail3020d6.ts.net",
              "Emulator" to "http://10.0.2.2:8088",
              "Localhost" to "http://127.0.0.1:8088",
            ).forEach { (lbl, presetUrl) ->
              TierChip(
                label = lbl,
                selected = serverUrlInput.trim().equals(presetUrl, ignoreCase = true),
                activeColor = accentCyan,
                onClick = { onServerUrlInputChange(presetUrl) },
                modifier = Modifier.weight(1f),
              )
            }
          }
          Button(
            onClick = { onSaveServerUrl(serverUrlInput.trim()) },
            colors = ButtonDefaults.buttonColors(containerColor = accentCyan, contentColor = Color.White),
            shape = RoundedCornerShape(10.dp),
            modifier = Modifier.fillMaxWidth().heightIn(min = 46.dp),
          ) {
            Text("Lưu & Kết nối lại", fontSize = 14.sp, fontWeight = FontWeight.Medium)
          }
          Button(
            onClick = onResetServerUrl,
            colors = ButtonDefaults.buttonColors(containerColor = bgDark, contentColor = textPrimary),
            shape = RoundedCornerShape(10.dp),
            modifier = Modifier
              .fillMaxWidth()
              .heightIn(min = 44.dp)
              .border(1.dp, cardBorder, RoundedCornerShape(10.dp)),
          ) {
            Text("Khôi phục URL mặc định", fontSize = 13.sp, fontWeight = FontWeight.Medium)
          }
        }
      }
    }
  }
}

@Composable
private fun MenuLinkItem(
  title: String,
  textPrimary: Color,
  textSecondary: Color,
  onClick: () -> Unit,
) {
  Row(
    modifier = Modifier
      .fillMaxWidth()
      .heightIn(min = 44.dp)
      .clip(RoundedCornerShape(8.dp))
      .clickable { onClick() }
      .padding(horizontal = 4.dp, vertical = 8.dp),
    horizontalArrangement = Arrangement.SpaceBetween,
    verticalAlignment = Alignment.CenterVertically,
  ) {
    Text(
      text = title,
      color = textPrimary,
      fontSize = 14.sp,
      maxLines = 1,
      overflow = TextOverflow.Ellipsis,
      modifier = Modifier.weight(1f).padding(end = 8.dp),
    )
    Text("›", color = textSecondary, fontSize = 16.sp)
  }
}
