package vn.edu.hust.seee.smarthome.ui.main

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
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.IconButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.OutlinedTextFieldDefaults
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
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
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.input.PasswordVisualTransformation
import androidx.compose.ui.text.input.VisualTransformation
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import vn.edu.hust.seee.smarthome.theme.V1Accent
import vn.edu.hust.seee.smarthome.theme.V1Amber
import vn.edu.hust.seee.smarthome.theme.V1Card
import vn.edu.hust.seee.smarthome.theme.V1Ink
import vn.edu.hust.seee.smarthome.theme.V1Line
import vn.edu.hust.seee.smarthome.theme.V1Muted
import vn.edu.hust.seee.smarthome.theme.V1Page
import vn.edu.hust.seee.smarthome.theme.V1Red
import vn.edu.hust.seee.smarthome.ui.main.models.isValidEmail
import vn.edu.hust.seee.smarthome.ui.main.models.isValidSixDigitOtp
import vn.edu.hust.seee.smarthome.ui.main.models.maskEmail

/**
 * M3: Forgot Password / Change Password OTP Flow
 * 3-step sequence: Email -> 6-digit OTP -> Reset password.
 */
@Composable
fun ForgotPasswordScreen(
  initialEmail: String = "",
  onBack: () -> Unit = {},
  onComplete: () -> Unit = onBack,
  onSendResetOtp: suspend (email: String) -> Pair<Boolean, String> = { true to "Đã gửi mã OTP." },
  onVerifyResetOtp: suspend (email: String, otp: String) -> Pair<Boolean, String> = { _, _ -> true to "Mã OTP hợp lệ." },
  onConfirmResetPassword: suspend (email: String, otp: String, newPassword: String, confirmPassword: String) -> Pair<Boolean, String> = { _, _, _, _ -> true to "Đặt lại mật khẩu thành công!" },
  modifier: Modifier = Modifier,
) {
  val vm = LocalSmartHomeViewModel.current
  val appState by vm?.appState?.collectAsState() ?: remember { mutableStateOf(SmartHomeAppState()) }

  val prefillEmail = remember(initialEmail, appState.currentUserEmail) {
    val cleanInit = initialEmail.trim()
    when {
      cleanInit.isNotBlank() && !cleanInit.contains("***") -> cleanInit
      appState.currentUserEmail.isNotBlank() -> appState.currentUserEmail.trim()
      else -> ""
    }
  }
  val isChangePasswordMode = appState.isAuthenticated && appState.currentUserEmail.isNotBlank()

  var emailInput by remember(prefillEmail) { mutableStateOf(prefillEmail) }
  var currentStep by remember { mutableIntStateOf(1) }
  var otpInput by remember { mutableStateOf("") }
  var newPassword by remember { mutableStateOf("") }
  var confirmPassword by remember { mutableStateOf("") }
  var showNewPassword by remember { mutableStateOf(false) }
  var showConfirmPassword by remember { mutableStateOf(false) }

  var errorMessage by remember { mutableStateOf<String?>(null) }
  var successMessage by remember { mutableStateOf<String?>(null) }
  var resendCountdown by remember { mutableIntStateOf(0) }
  var isSubmitting by remember { mutableStateOf(false) }

  val scope = rememberCoroutineScope()

  // Countdown timer for resend OTP
  LaunchedEffect(currentStep, resendCountdown) {
    if (currentStep == 2 && resendCountdown > 0) {
      delay(1000)
      resendCountdown -= 1
    }
  }

  val effectiveResendCooldown = maxOf(resendCountdown, appState.otpCooldownSeconds)
  val effectiveRateLimit = appState.rateLimitRemainingSeconds

  val maskedTargetEmail = remember(emailInput) {
    if (emailInput.contains("@")) maskEmail(emailInput) else "t***@gmail.com"
  }

  Column(
    modifier = modifier
      .fillMaxWidth()
      .background(V1Page),
    verticalArrangement = Arrangement.spacedBy(12.dp),
  ) {
    // Step Progress Header Row
    Row(
      modifier = Modifier
        .fillMaxWidth()
        .clip(RoundedCornerShape(12.dp))
        .background(V1Card)
        .border(1.dp, V1Line, RoundedCornerShape(12.dp))
        .padding(horizontal = 12.dp, vertical = 10.dp),
      horizontalArrangement = Arrangement.SpaceBetween,
      verticalAlignment = Alignment.CenterVertically,
    ) {
      Row(
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(8.dp),
        modifier = Modifier
          .clip(RoundedCornerShape(8.dp))
          .clickable {
            if (currentStep > 1) {
              currentStep -= 1
              errorMessage = null
            } else {
              onBack()
            }
          }
          .padding(horizontal = 4.dp, vertical = 4.dp),
      ) {
        LineIcon("chevron_left", V1Ink, 18)
        Text(
          text = if (currentStep > 1) "Quay lại bước trước" else "Quay lại",
          color = V1Ink,
          fontSize = 13.sp,
          fontWeight = FontWeight.Medium,
        )
      }

      Text(
        text = "Bước $currentStep/3",
        color = V1Accent,
        fontSize = 13.sp,
        fontWeight = FontWeight.SemiBold,
      )
    }

    // Form content
    Column(
      modifier = Modifier.fillMaxWidth(),
      verticalArrangement = Arrangement.spacedBy(14.dp),
    ) {
      Text(
        text = if (isChangePasswordMode) "Đổi mật khẩu (OTP Gmail)" else "Quên mật khẩu",
        color = V1Ink,
        fontSize = 22.sp,
        fontWeight = FontWeight.SemiBold,
      )

      Text(
        text = when (currentStep) {
          1 -> if (isChangePasswordMode) {
            "Xác nhận Gmail tài khoản để nhận mã OTP 6 số đổi mật khẩu mới."
          } else {
            "Nhập địa chỉ email của tài khoản để nhận mã xác nhận."
          }
          2 -> "Nhập mã 6 số đã gửi tới Gmail của bạn."
          else -> "Tạo mật khẩu mới cho tài khoản của bạn (tối thiểu 6 ký tự)."
        },
        color = V1Muted,
        fontSize = 13.sp,
        fontWeight = FontWeight.Normal,
      )

      if (effectiveRateLimit > 0) {
        Text(
          text = "Giới hạn thao tác (429): Vui lòng đợi ${effectiveRateLimit}s trước khi thử lại.",
          color = V1Red,
          fontSize = 12.sp,
          fontWeight = FontWeight.Medium,
        )
      }

      // Main Card for Form Step
      Column(
        modifier = Modifier
          .fillMaxWidth()
          .clip(RoundedCornerShape(16.dp))
          .background(V1Card)
          .border(1.dp, V1Line, RoundedCornerShape(16.dp))
          .padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp),
      ) {
        when (currentStep) {
          1 -> {
            Text(
              text = "Địa chỉ Email",
              color = V1Ink,
              fontSize = 13.sp,
              fontWeight = FontWeight.Medium,
            )
            OutlinedTextField(
              value = emailInput,
              onValueChange = {
                emailInput = it
                errorMessage = null
              },
              readOnly = isChangePasswordMode && prefillEmail.isNotBlank(),
              placeholder = { Text("nhap_email@gmail.com", color = V1Muted, fontSize = 13.sp) },
              singleLine = true,
              keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Email),
              colors = OutlinedTextFieldDefaults.colors(
                focusedBorderColor = V1Accent,
                unfocusedBorderColor = V1Line,
                focusedContainerColor = V1Card,
                unfocusedContainerColor = V1Card,
              ),
              modifier = Modifier.fillMaxWidth(),
            )

            if (errorMessage != null) {
              Text(
                text = errorMessage!!,
                color = V1Red,
                fontSize = 12.sp,
              )
            }

            Spacer(modifier = Modifier.height(4.dp))

            Button(
              enabled = !isSubmitting && effectiveRateLimit == 0,
              onClick = {
                val cleanEmail = emailInput.trim()
                if (!isValidEmail(cleanEmail)) {
                  errorMessage = "Vui lòng nhập địa chỉ email hợp lệ."
                } else {
                  isSubmitting = true
                  errorMessage = null
                  scope.launch {
                    val (ok, msg) = onSendResetOtp(cleanEmail)
                    isSubmitting = false
                    if (ok) {
                      currentStep = 2
                      resendCountdown = 60
                      errorMessage = null
                    } else {
                      errorMessage = msg.ifBlank { "Không thể gửi mã OTP đặt lại mật khẩu." }
                    }
                  }
                }
              },
              colors = ButtonDefaults.buttonColors(containerColor = V1Accent),
              shape = RoundedCornerShape(10.dp),
              modifier = Modifier.fillMaxWidth().height(44.dp),
            ) {
              Text(
                text = when {
                  isSubmitting -> "Đang gửi..."
                  effectiveRateLimit > 0 -> "Đợi ${effectiveRateLimit}s"
                  else -> "Gửi mã OTP"
                },
                color = Color.White,
                fontSize = 13.sp,
                fontWeight = FontWeight.Medium,
              )
            }
          }

          2 -> {
            Text(
              text = "Đã gửi tới $maskedTargetEmail",
              color = V1Muted,
              fontSize = 12.sp,
            )

            Text(
              text = "Mã xác nhận (6 chữ số)",
              color = V1Ink,
              fontSize = 13.sp,
              fontWeight = FontWeight.Medium,
            )

            OutlinedTextField(
              value = otpInput,
              onValueChange = {
                if (it.length <= 6 && it.all { ch -> ch.isDigit() }) {
                  otpInput = it
                  errorMessage = null
                }
              },
              placeholder = { Text("Nhập 6 chữ số", color = V1Muted, fontSize = 13.sp) },
              singleLine = true,
              keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Number),
              colors = OutlinedTextFieldDefaults.colors(
                focusedBorderColor = V1Accent,
                unfocusedBorderColor = V1Line,
                focusedContainerColor = V1Card,
                unfocusedContainerColor = V1Card,
              ),
              modifier = Modifier.fillMaxWidth(),
            )

            Text(
              text = if (effectiveResendCooldown > 0) {
                "Có thể gửi lại mã sau ${effectiveResendCooldown}s."
              } else {
                "Mã có hiệu lực theo thời hạn hệ thống."
              },
              color = if (effectiveResendCooldown > 0) V1Amber else V1Muted,
              fontSize = 12.sp,
            )

            if (errorMessage != null) {
              Text(
                text = errorMessage!!,
                color = V1Red,
                fontSize = 12.sp,
              )
            }

            Spacer(modifier = Modifier.height(4.dp))

            Button(
              enabled = !isSubmitting && effectiveRateLimit == 0,
              onClick = {
                if (!isValidSixDigitOtp(otpInput)) {
                  errorMessage = "Vui lòng nhập đủ 6 chữ số mã xác nhận."
                } else {
                  isSubmitting = true
                  errorMessage = null
                  scope.launch {
                    val (ok, msg) = onVerifyResetOtp(emailInput.trim(), otpInput.trim())
                    isSubmitting = false
                    if (ok) {
                      currentStep = 3
                      errorMessage = null
                    } else {
                      errorMessage = msg.ifBlank { "Mã OTP không đúng hoặc đã hết hạn." }
                    }
                  }
                }
              },
              colors = ButtonDefaults.buttonColors(containerColor = V1Accent),
              shape = RoundedCornerShape(10.dp),
              modifier = Modifier.fillMaxWidth().height(44.dp),
            ) {
              Text(
                if (isSubmitting) "Đang kiểm tra..." else "Xác nhận mã",
                color = Color.White,
                fontSize = 13.sp,
                fontWeight = FontWeight.Medium,
              )
            }

            Button(
              onClick = {
                if (effectiveResendCooldown == 0 && !isSubmitting && effectiveRateLimit == 0) {
                  isSubmitting = true
                  scope.launch {
                    val (ok, msg) = onSendResetOtp(emailInput.trim())
                    isSubmitting = false
                    if (ok) {
                      resendCountdown = 60
                      otpInput = ""
                      errorMessage = null
                    } else {
                      errorMessage = msg.ifBlank { "Không thể gửi lại mã OTP." }
                    }
                  }
                }
              },
              enabled = effectiveResendCooldown == 0 && !isSubmitting && effectiveRateLimit == 0,
              colors = ButtonDefaults.buttonColors(
                containerColor = V1Card,
                contentColor = if (effectiveResendCooldown == 0) V1Ink else V1Muted,
              ),
              shape = RoundedCornerShape(10.dp),
              modifier = Modifier
                .fillMaxWidth()
                .height(44.dp)
                .border(1.dp, V1Line, RoundedCornerShape(10.dp)),
            ) {
              Text(
                text = if (effectiveResendCooldown > 0) "Gửi lại mã (${effectiveResendCooldown}s)" else "Gửi lại mã",
                fontSize = 13.sp,
                fontWeight = FontWeight.Medium,
              )
            }

            if (!isChangePasswordMode) {
              Box(
                modifier = Modifier
                  .fillMaxWidth()
                  .clickable {
                    currentStep = 1
                    errorMessage = null
                  }
                  .padding(vertical = 8.dp),
                contentAlignment = Alignment.Center,
              ) {
                Text(
                  text = "Đổi email",
                  color = V1Accent,
                  fontSize = 13.sp,
                  fontWeight = FontWeight.Medium,
                )
              }
            }
          }

          else -> {
            Text(
              text = "Mật khẩu mới",
              color = V1Ink,
              fontSize = 13.sp,
              fontWeight = FontWeight.Medium,
            )
            OutlinedTextField(
              value = newPassword,
              onValueChange = {
                newPassword = it
                errorMessage = null
              },
              placeholder = { Text("Tối thiểu 6 ký tự", color = V1Muted, fontSize = 13.sp) },
              singleLine = true,
              visualTransformation = if (showNewPassword) VisualTransformation.None else PasswordVisualTransformation(),
              keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Password),
              trailingIcon = {
                IconButton(onClick = { showNewPassword = !showNewPassword }) {
                  LineIcon(
                    kind = if (showNewPassword) "eye_off" else "eye",
                    tint = V1Muted,
                    sizeDp = 18,
                  )
                }
              },
              colors = OutlinedTextFieldDefaults.colors(
                focusedBorderColor = V1Accent,
                unfocusedBorderColor = V1Line,
                focusedContainerColor = V1Card,
                unfocusedContainerColor = V1Card,
              ),
              modifier = Modifier.fillMaxWidth(),
            )

            Text(
              text = "Xác nhận mật khẩu",
              color = V1Ink,
              fontSize = 13.sp,
              fontWeight = FontWeight.Medium,
            )
            OutlinedTextField(
              value = confirmPassword,
              onValueChange = {
                confirmPassword = it
                errorMessage = null
              },
              placeholder = { Text("Nhập lại mật khẩu mới", color = V1Muted, fontSize = 13.sp) },
              singleLine = true,
              visualTransformation = if (showConfirmPassword) VisualTransformation.None else PasswordVisualTransformation(),
              keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Password),
              trailingIcon = {
                IconButton(onClick = { showConfirmPassword = !showConfirmPassword }) {
                  LineIcon(
                    kind = if (showConfirmPassword) "eye_off" else "eye",
                    tint = V1Muted,
                    sizeDp = 18,
                  )
                }
              },
              colors = OutlinedTextFieldDefaults.colors(
                focusedBorderColor = V1Accent,
                unfocusedBorderColor = V1Line,
                focusedContainerColor = V1Card,
                unfocusedContainerColor = V1Card,
              ),
              modifier = Modifier.fillMaxWidth(),
            )

            if (errorMessage != null) {
              Text(
                text = errorMessage!!,
                color = V1Red,
                fontSize = 12.sp,
              )
            }

            if (successMessage != null) {
              Text(
                text = successMessage!!,
                color = Color(0xFF15803D),
                fontSize = 12.sp,
                fontWeight = FontWeight.Medium,
              )
            }

            Spacer(modifier = Modifier.height(4.dp))

            Button(
              enabled = !isSubmitting,
              onClick = {
                when {
                  newPassword.length < 6 -> errorMessage = "Mật khẩu phải có ít nhất 6 ký tự."
                  newPassword != confirmPassword -> errorMessage = "Mật khẩu xác nhận không khớp."
                  else -> {
                    isSubmitting = true
                    errorMessage = null
                    scope.launch {
                      val (ok, msg) = onConfirmResetPassword(
                        emailInput.trim(),
                        otpInput.trim(),
                        newPassword,
                        confirmPassword,
                      )
                      isSubmitting = false
                      if (ok) {
                        successMessage = msg.ifBlank { "Đặt lại mật khẩu thành công!" }
                        delay(800)
                        onComplete()
                      } else {
                        errorMessage = msg.ifBlank { "Không thể đặt lại mật khẩu." }
                      }
                    }
                  }
                }
              },
              colors = ButtonDefaults.buttonColors(containerColor = V1Accent),
              shape = RoundedCornerShape(10.dp),
              modifier = Modifier.fillMaxWidth().height(44.dp),
            ) {
              Text(
                if (isSubmitting) "Đang lưu..." else "Đặt mật khẩu mới",
                color = Color.White,
                fontSize = 13.sp,
                fontWeight = FontWeight.Medium,
              )
            }
          }
        }
      }

      Text(
        text = "Nếu mã sai hoặc hết hạn, thông báo xuất hiện ngay dưới ô nhập.",
        color = V1Muted,
        fontSize = 12.sp,
      )
    }
  }
}
