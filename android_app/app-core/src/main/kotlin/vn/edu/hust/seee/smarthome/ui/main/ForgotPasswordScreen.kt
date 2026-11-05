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
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.OutlinedTextFieldDefaults
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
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
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.input.PasswordVisualTransformation
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import java.io.OutputStreamWriter
import java.net.HttpURLConnection
import java.net.URL
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import org.json.JSONObject
import vn.edu.hust.seee.smarthome.theme.V1Accent
import vn.edu.hust.seee.smarthome.theme.V1Card
import vn.edu.hust.seee.smarthome.theme.V1Ink
import vn.edu.hust.seee.smarthome.theme.V1Line
import vn.edu.hust.seee.smarthome.theme.V1Muted
import vn.edu.hust.seee.smarthome.theme.V1Page
import vn.edu.hust.seee.smarthome.theme.V1Red

/**
 * M3: Forgot Password OTP Flow (np_m3_forgot_otp.html)
 * 3-step sequence: Step 1 (Email) -> Step 2 (6-digit OTP verified on server) -> Step 3 (Reset password).
 * Fixed `P0-03`, `P1-10`, `P2-01`, `P2-05`.
 */
@Composable
fun ForgotPasswordScreen(
  initialEmail: String = "nep94121@gmail.com",
  serverUrl: String = "https://smarthome-20222170.vercel.app",
  onBack: () -> Unit = {},
  onComplete: () -> Unit = onBack,
  modifier: Modifier = Modifier,
) {
  var currentStep by remember { mutableIntStateOf(1) }
  var emailInput by remember {
    mutableStateOf(if (initialEmail.contains("***") || initialEmail.isBlank()) "nep94121@gmail.com" else initialEmail)
  }
  var otpInput by remember { mutableStateOf("") }
  var newPassword by remember { mutableStateOf("") }
  var confirmPassword by remember { mutableStateOf("") }

  var errorMessage by remember { mutableStateOf<String?>(null) }
  var successMessage by remember { mutableStateOf<String?>(null) }
  var resendCountdown by remember { mutableIntStateOf(60) }
  var isSubmitting by remember { mutableStateOf(false) }

  val scope = rememberCoroutineScope()

  LaunchedEffect(currentStep, resendCountdown) {
    if (currentStep == 2 && resendCountdown > 0) {
      delay(1000)
      resendCountdown -= 1
    }
  }

  val maskedEmail = remember(emailInput) {
    val atIdx = emailInput.indexOf('@')
    if (atIdx > 1) {
      val prefix = emailInput.substring(0, 1)
      val domain = emailInput.substring(atIdx)
      "$prefix***$domain"
    } else {
      "n***@gmail.com"
    }
  }

  suspend fun postJson(endpoint: String, body: JSONObject): Pair<Boolean, String> = withContext(Dispatchers.IO) {
    try {
      val conn = (URL("${serverUrl.trimEnd('/')}$endpoint").openConnection() as HttpURLConnection).apply {
        requestMethod = "POST"
        connectTimeout = 8000
        readTimeout = 8000
        doOutput = true
        setRequestProperty("Content-Type", "application/json; charset=UTF-8")
      }
      OutputStreamWriter(conn.outputStream, Charsets.UTF_8).use { it.write(body.toString()) }
      val code = conn.responseCode
      val stream = if (code in 200..299) conn.inputStream else conn.errorStream
      val respText = stream?.bufferedReader(Charsets.UTF_8)?.use { it.readText() }.orEmpty()
      val json = if (respText.isNotBlank()) JSONObject(respText) else JSONObject()
      val ok = (code in 200..299) && json.optBoolean("ok", false)
      val msg = if (ok) {
        json.optString("message", "Thành công")
      } else {
        json.optString("error", json.optString("message", "Yêu cầu không hợp lệ (HTTP $code)"))
      }
      ok to msg
    } catch (e: Exception) {
      false to "Lỗi kết nối máy chủ: ${e.message ?: "Không phản hồi"}"
    }
  }

  Column(
    modifier = modifier
      .fillMaxWidth()
      .background(V1Page),
    verticalArrangement = Arrangement.spacedBy(12.dp),
  ) {
    // Sub-screen navigation bar (NO duplicate "Nhà thông minh | Đã kết nối" Top Bar - fixes `P1-10`)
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
        modifier = Modifier
          .clip(RoundedCornerShape(8.dp))
          .semantics { contentDescription = "Quay lại" }
          .clickable {
            if (currentStep > 1) {
              currentStep -= 1
              errorMessage = null
            } else {
              onBack()
            }
          }
          .padding(horizontal = 8.dp, vertical = 6.dp),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(6.dp),
      ) {
        LineIcon("back", V1Ink, 18)
        Text(
          text = "Quay lại",
          color = V1Ink,
          fontSize = 13.sp,
          fontWeight = FontWeight.Medium,
        )
      }

      Text(
        text = "Bước $currentStep/3",
        color = V1Muted,
        fontSize = 13.sp,
        fontWeight = FontWeight.Medium,
      )
    }

    Text(
      text = "Quên mật khẩu",
      color = V1Ink,
      fontSize = 20.sp,
      fontWeight = FontWeight.SemiBold,
    )

    Text(
      text = when (currentStep) {
        1 -> "Nhập địa chỉ email của tài khoản để nhận mã xác nhận OTP 6 số."
        2 -> "Nhập mã 6 số đã gửi tới Gmail của bạn."
        else -> "Tạo mật khẩu mới cho tài khoản của bạn."
      },
      color = V1Muted,
      fontSize = 13.sp,
    )

    // Main Card for Form Step (No nested verticalScroll - fixes `P2-01`)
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
            placeholder = { Text("nep94121@gmail.com", color = V1Muted, fontSize = 13.sp) },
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
            Text(text = errorMessage!!, color = V1Red, fontSize = 12.sp)
          }

          Button(
            onClick = {
              val cleanEmail = emailInput.trim()
              if (cleanEmail.isBlank() || !cleanEmail.contains("@")) {
                errorMessage = "Vui lòng nhập địa chỉ email hợp lệ."
              } else if (!isSubmitting) {
                isSubmitting = true
                errorMessage = null
                scope.launch {
                  val (ok, msg) = postJson(
                    "/api/auth3/forgot_password_send_otp",
                    JSONObject().apply {
                      put("email", cleanEmail)
                      put("send_gmail", true)
                      put("source", "Android App Quên Mật Khẩu")
                    },
                  )
                  isSubmitting = false
                  if (ok) {
                    currentStep = 2
                    resendCountdown = 60
                    errorMessage = null
                  } else {
                    errorMessage = msg
                  }
                }
              }
            },
            enabled = !isSubmitting,
            colors = ButtonDefaults.buttonColors(containerColor = V1Accent),
            shape = RoundedCornerShape(10.dp),
            modifier = Modifier.fillMaxWidth().height(44.dp),
          ) {
            Text(
              text = if (isSubmitting) "Đang gửi mã..." else "Gửi mã OTP",
              color = Color.White,
              fontSize = 13.sp,
              fontWeight = FontWeight.Medium,
            )
          }
        }

        2 -> {
          Text(
            text = "Đã gửi tới $maskedEmail",
            color = V1Muted,
            fontSize = 12.sp,
          )

          Text(
            text = "Mã xác nhận",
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

          if (errorMessage != null) {
            Text(text = errorMessage!!, color = V1Red, fontSize = 12.sp)
          }

          Button(
            onClick = {
              val cleanOtp = otpInput.trim()
              if (cleanOtp.length != 6) {
                errorMessage = "Vui lòng nhập đủ 6 chữ số mã xác nhận."
              } else if (!isSubmitting) {
                isSubmitting = true
                errorMessage = null
                scope.launch {
                  val (ok, msg) = postJson(
                    "/api/auth3/forgot_password_verify_otp",
                    JSONObject().apply {
                      put("email", emailInput.trim())
                      put("otp_code", cleanOtp)
                      put("source", "Android App Quên Mật Khẩu")
                    },
                  )
                  isSubmitting = false
                  if (ok) {
                    currentStep = 3
                    errorMessage = null
                  } else {
                    errorMessage = msg
                  }
                }
              }
            },
            enabled = !isSubmitting,
            colors = ButtonDefaults.buttonColors(containerColor = V1Accent),
            shape = RoundedCornerShape(10.dp),
            modifier = Modifier.fillMaxWidth().height(44.dp),
          ) {
            Text(
              text = if (isSubmitting) "Đang kiểm tra..." else "Xác nhận mã",
              color = Color.White,
              fontSize = 13.sp,
              fontWeight = FontWeight.Medium,
            )
          }

          Button(
            onClick = {
              if (resendCountdown == 0 && !isSubmitting) {
                isSubmitting = true
                scope.launch {
                  val (ok, msg) = postJson(
                    "/api/auth3/forgot_password_send_otp",
                    JSONObject().apply {
                      put("email", emailInput.trim())
                      put("send_gmail", true)
                      put("source", "Android App Quên Mật Khẩu")
                    },
                  )
                  isSubmitting = false
                  if (ok) {
                    resendCountdown = 60
                    otpInput = ""
                    errorMessage = null
                  } else {
                    errorMessage = msg
                  }
                }
              }
            },
            enabled = resendCountdown == 0 && !isSubmitting,
            colors = ButtonDefaults.buttonColors(
              containerColor = V1Card,
              contentColor = if (resendCountdown == 0) V1Ink else V1Muted,
            ),
            shape = RoundedCornerShape(10.dp),
            modifier = Modifier
              .fillMaxWidth()
              .height(44.dp)
              .border(1.dp, V1Line, RoundedCornerShape(10.dp)),
          ) {
            Text(
              text = if (resendCountdown > 0) "Gửi lại mã (${resendCountdown}s)" else "Gửi lại mã",
              fontSize = 13.sp,
              fontWeight = FontWeight.Medium,
            )
          }

          Box(
            modifier = Modifier
              .fillMaxWidth()
              .clickable {
                currentStep = 1
                errorMessage = null
              }
              .padding(vertical = 6.dp),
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
            placeholder = { Text("Nhập mật khẩu mới", color = V1Muted, fontSize = 13.sp) },
            singleLine = true,
            visualTransformation = PasswordVisualTransformation(),
            keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Password),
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
            visualTransformation = PasswordVisualTransformation(),
            keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Password),
            colors = OutlinedTextFieldDefaults.colors(
              focusedBorderColor = V1Accent,
              unfocusedBorderColor = V1Line,
              focusedContainerColor = V1Card,
              unfocusedContainerColor = V1Card,
            ),
            modifier = Modifier.fillMaxWidth(),
          )

          if (errorMessage != null) {
            Text(text = errorMessage!!, color = V1Red, fontSize = 12.sp)
          }

          if (successMessage != null) {
            Text(text = successMessage!!, color = Color(0xFF15803D), fontSize = 12.sp)
          }

          Button(
            onClick = {
              when {
                newPassword.length < 4 -> errorMessage = "Mật khẩu phải có ít nhất 4 ký tự."
                newPassword != confirmPassword -> errorMessage = "Hai ô mật khẩu xác nhận không khớp."
                !isSubmitting -> {
                  isSubmitting = true
                  errorMessage = null
                  scope.launch {
                    val (ok, msg) = postJson(
                      "/api/auth3/forgot_password_reset",
                      JSONObject().apply {
                        put("email", emailInput.trim())
                        put("otp_code", otpInput.trim())
                        put("new_password", newPassword)
                        put("confirm_password", confirmPassword)
                        put("source", "Android App Quên Mật Khẩu")
                      },
                    )
                    isSubmitting = false
                    if (ok) {
                      successMessage = msg
                      delay(800)
                      onComplete()
                    } else {
                      errorMessage = msg
                    }
                  }
                }
              }
            },
            enabled = !isSubmitting,
            colors = ButtonDefaults.buttonColors(containerColor = V1Accent),
            shape = RoundedCornerShape(10.dp),
            modifier = Modifier.fillMaxWidth().height(44.dp),
          ) {
            Text(
              text = if (isSubmitting) "Đang lưu..." else "Đặt mật khẩu mới",
              color = Color.White,
              fontSize = 13.sp,
              fontWeight = FontWeight.Medium,
            )
          }
        }
      }
    }
  }
}
