package vn.edu.hust.seee.smarthome.ui.main

import android.Manifest
import android.content.pm.PackageManager
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.animation.core.FastOutSlowInEasing
import androidx.compose.animation.core.RepeatMode
import androidx.compose.animation.core.animateFloat
import androidx.compose.animation.core.infiniteRepeatable
import androidx.compose.animation.core.rememberInfiniteTransition
import androidx.compose.animation.core.tween
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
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
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.OutlinedTextFieldDefaults
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.StrokeJoin
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.core.content.ContextCompat
import java.io.OutputStreamWriter
import java.net.HttpURLConnection
import java.net.URL
import kotlinx.coroutines.Dispatchers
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
 * M5: QR Scanner Screen (np_m5_qr_scanner.html)
 * Viewfinder with 215x215dp 4-corner frame, "Bật camera", "Nhập mã", and real server verification via `/api/auth3/guest_qr_handshake`.
 * Fixed `P0-05`, `P1-10`, `P2-01`, `P2-05`.
 */
@Composable
fun QrScannerScreen(
  serverUrl: String = "https://smarthome-20222170.vercel.app",
  onCodeScanned: (String) -> Unit = {},
  onClose: () -> Unit = {},
  modifier: Modifier = Modifier,
) {
  var isCameraActive by remember { mutableStateOf(false) }
  var showManualInput by remember { mutableStateOf(false) }
  var manualCode by remember { mutableStateOf("") }
  var statusMessage by remember { mutableStateOf("Đưa mã QR vào khung hoặc bấm Nhập mã lời mời.") }
  var isErrorStatus by remember { mutableStateOf(false) }
  var isVerifying by remember { mutableStateOf(false) }
  val context = LocalContext.current
  val scope = rememberCoroutineScope()

  val cameraPermissionLauncher = rememberLauncherForActivityResult(
    ActivityResultContracts.RequestPermission()
  ) { granted ->
    if (granted) {
      isCameraActive = true
      isErrorStatus = false
      statusMessage = "Camera đang hoạt động. Di chuyển lại gần mã QR..."
    } else {
      isCameraActive = false
      isErrorStatus = true
      statusMessage = "Chưa cấp quyền Camera. Vui lòng bấm Nhập mã để nhập thủ công."
    }
  }

  val infiniteTransition = rememberInfiniteTransition(label = "scanLaserTransition")
  val laserProgress by infiniteTransition.animateFloat(
    initialValue = 0.05f,
    targetValue = 0.95f,
    animationSpec = infiniteRepeatable(
      animation = tween(1500, easing = FastOutSlowInEasing),
      repeatMode = RepeatMode.Reverse,
    ),
    label = "laserProgress",
  )

  suspend fun verifyHandshakeOnServer(token: String): Pair<Boolean, String> = withContext(Dispatchers.IO) {
    try {
      val conn = (URL("${serverUrl.trimEnd('/')}/api/auth3/guest_qr_handshake").openConnection() as HttpURLConnection).apply {
        requestMethod = "POST"
        connectTimeout = 8000
        readTimeout = 8000
        doOutput = true
        setRequestProperty("Content-Type", "application/json; charset=UTF-8")
      }
      val payload = JSONObject().apply {
        put("token", token)
        put("duration", "1d")
      }
      OutputStreamWriter(conn.outputStream, Charsets.UTF_8).use { it.write(payload.toString()) }
      val code = conn.responseCode
      val stream = if (code in 200..299) conn.inputStream else conn.errorStream
      val respText = stream?.bufferedReader(Charsets.UTF_8)?.use { it.readText() }.orEmpty()
      val json = if (respText.isNotBlank()) JSONObject(respText) else JSONObject()
      val ok = (code in 200..299) && json.optBoolean("ok", false)
      val msg = if (ok) {
        json.optString("message", "Mã hợp lệ! Đã mở phiên đăng ký khách.")
      } else {
        json.optString("error", json.optString("message", "Mã QR không hợp lệ hoặc đã hết hạn!"))
      }
      ok to msg
    } catch (e: Exception) {
      false to "Lỗi kết nối máy chủ khi kiểm tra mã: ${e.message ?: "Không phản hồi"}"
    }
  }

  Column(
    modifier = modifier
      .fillMaxWidth()
      .background(V1Page),
    verticalArrangement = Arrangement.spacedBy(12.dp),
  ) {
    // Sub-screen Header (NO duplicate "Nhà thông minh | Đã kết nối" Top Bar - fixes `P1-10`)
    Row(
      modifier = Modifier
        .fillMaxWidth()
        .clip(RoundedCornerShape(12.dp))
        .background(V1Card)
        .border(1.dp, V1Line, RoundedCornerShape(12.dp))
        .padding(horizontal = 14.dp, vertical = 12.dp),
      horizontalArrangement = Arrangement.SpaceBetween,
      verticalAlignment = Alignment.CenterVertically,
    ) {
      Column {
        Text(
          text = "Quét mã QR",
          color = V1Ink,
          fontSize = 19.sp,
          fontWeight = FontWeight.SemiBold,
        )
        Text(
          text = "Quét lời mời từ Chủ nhà",
          color = V1Muted,
          fontSize = 12.sp,
        )
      }

      Box(
        modifier = Modifier
          .size(40.dp)
          .clip(RoundedCornerShape(8.dp))
          .semantics { contentDescription = "Đóng quét mã QR" }
          .clickable { onClose() },
        contentAlignment = Alignment.Center,
      ) {
        LineIcon("x", V1Muted, 20)
      }
    }

    // Main Content (No nested weight(1f).verticalScroll - fixes `P2-01`)
    Column(
      modifier = Modifier
        .fillMaxWidth()
        .clip(RoundedCornerShape(16.dp))
        .background(V1Card)
        .border(1.dp, V1Line, RoundedCornerShape(16.dp))
        .padding(16.dp),
      horizontalAlignment = Alignment.CenterHorizontally,
    ) {
      // Camera Container (background #22383D, rounded 16dp)
      Box(
        modifier = Modifier
          .fillMaxWidth()
          .height(260.dp)
          .clip(RoundedCornerShape(16.dp))
          .background(Color(0xFF22383D)),
        contentAlignment = Alignment.Center,
      ) {
        Box(
          modifier = Modifier.size(195.dp),
          contentAlignment = Alignment.Center,
        ) {
          Canvas(modifier = Modifier.fillMaxSize()) {
            val strokeWidth = 3.dp.toPx()
            val bracketLen = 36.dp.toPx()
            val cornerRadius = 8.dp.toPx()
            val w = size.width
            val h = size.height
            val color = Color.White
            val stroke = Stroke(width = strokeWidth, cap = StrokeCap.Round, join = StrokeJoin.Round)

            val tlPath = Path().apply {
              moveTo(0f, bracketLen)
              lineTo(0f, cornerRadius)
              quadraticTo(0f, 0f, cornerRadius, 0f)
              lineTo(bracketLen, 0f)
            }
            drawPath(tlPath, color, style = stroke)

            val trPath = Path().apply {
              moveTo(w - bracketLen, 0f)
              lineTo(w - cornerRadius, 0f)
              quadraticTo(w, 0f, w, cornerRadius)
              lineTo(w, bracketLen)
            }
            drawPath(trPath, color, style = stroke)

            val blPath = Path().apply {
              moveTo(0f, h - bracketLen)
              lineTo(0f, h - cornerRadius)
              quadraticTo(0f, h, cornerRadius, h)
              lineTo(bracketLen, h)
            }
            drawPath(blPath, color, style = stroke)

            val brPath = Path().apply {
              moveTo(w - bracketLen, h)
              lineTo(w - cornerRadius, h)
              quadraticTo(w, h, w, h - cornerRadius)
              lineTo(w, h - bracketLen)
            }
            drawPath(brPath, color, style = stroke)

            if (isCameraActive) {
              val laserY = h * laserProgress
              drawLine(
                color = Color(0xFF087D85),
                start = Offset(10.dp.toPx(), laserY),
                end = Offset(w - 10.dp.toPx(), laserY),
                strokeWidth = 2.dp.toPx(),
                cap = StrokeCap.Round,
              )
            }
          }

          Text(
            text = if (isCameraActive) "Đang tìm mã QR..." else "Vùng camera sau",
            color = Color(0xFFC0D3D5),
            fontSize = 12.sp,
            textAlign = TextAlign.Center,
          )
        }
      }

      Spacer(modifier = Modifier.height(14.dp))

      Text(
        text = "Đưa mã QR vào trong khung để quét",
        color = V1Ink,
        fontSize = 14.sp,
        fontWeight = FontWeight.Medium,
        textAlign = TextAlign.Center,
      )

      Spacer(modifier = Modifier.height(4.dp))

      Text(
        text = "Quét mã đang hiển thị trên màn hình Chủ nhà.",
        color = V1Muted,
        fontSize = 12.sp,
        textAlign = TextAlign.Center,
      )

      if (showManualInput) {
        Spacer(modifier = Modifier.height(12.dp))
        OutlinedTextField(
          value = manualCode,
          onValueChange = {
            manualCode = it
            isErrorStatus = false
          },
          placeholder = { Text("Nhập mã lời mời (6 chữ số)...", color = V1Muted, fontSize = 13.sp) },
          singleLine = true,
          colors = OutlinedTextFieldDefaults.colors(
            focusedBorderColor = V1Accent,
            unfocusedBorderColor = V1Line,
            focusedContainerColor = V1Card,
            unfocusedContainerColor = V1Card,
          ),
          modifier = Modifier.fillMaxWidth(),
        )
      }

      Spacer(modifier = Modifier.height(16.dp))

      Column(
        modifier = Modifier.fillMaxWidth(),
        verticalArrangement = Arrangement.spacedBy(10.dp),
      ) {
        Button(
          onClick = {
            if (showManualInput) {
              val code = manualCode.trim()
              if (code.isBlank()) {
                isErrorStatus = true
                statusMessage = "Vui lòng nhập mã lời mời để kiểm tra."
              } else if (!isVerifying) {
                isVerifying = true
                isErrorStatus = false
                statusMessage = "Đang kiểm tra mã: $code..."
                scope.launch {
                  val (ok, msg) = verifyHandshakeOnServer(code)
                  isVerifying = false
                  if (ok) {
                    isErrorStatus = false
                    statusMessage = msg
                    onCodeScanned(code)
                  } else {
                    isErrorStatus = true
                    statusMessage = "❌ $msg"
                  }
                }
              }
            } else {
              if (!isCameraActive) {
                val hasPerm = ContextCompat.checkSelfPermission(
                  context,
                  Manifest.permission.CAMERA,
                ) == PackageManager.PERMISSION_GRANTED
                if (hasPerm) {
                  isCameraActive = true
                  isErrorStatus = false
                  statusMessage = "Camera đang hoạt động. Di chuyển lại gần mã QR..."
                } else {
                  cameraPermissionLauncher.launch(Manifest.permission.CAMERA)
                }
              } else {
                isCameraActive = false
                isErrorStatus = false
                statusMessage = "Đã tắt camera. Bấm Bật camera hoặc Nhập mã lời mời."
              }
            }
          },
          enabled = !isVerifying,
          colors = ButtonDefaults.buttonColors(containerColor = V1Accent),
          shape = RoundedCornerShape(10.dp),
          modifier = Modifier.fillMaxWidth().height(44.dp),
        ) {
          Text(
            text = when {
              showManualInput && isVerifying -> "Đang xác thực..."
              showManualInput -> "Xác nhận mã"
              isCameraActive -> "Tắt camera"
              else -> "Bật camera"
            },
            color = Color.White,
            fontSize = 14.sp,
            fontWeight = FontWeight.Medium,
          )
        }

        Button(
          onClick = {
            showManualInput = !showManualInput
            isErrorStatus = false
          },
          colors = ButtonDefaults.buttonColors(containerColor = V1Card, contentColor = V1Ink),
          shape = RoundedCornerShape(10.dp),
          modifier = Modifier
            .fillMaxWidth()
            .height(44.dp)
            .border(1.dp, V1Line, RoundedCornerShape(10.dp)),
        ) {
          Text(
            text = if (showManualInput) "Quét qua Camera" else "Nhập mã",
            fontSize = 14.sp,
            fontWeight = FontWeight.Medium,
          )
        }
      }

      Spacer(modifier = Modifier.height(12.dp))

      Text(
        text = statusMessage,
        color = if (isErrorStatus) V1Red else V1Muted,
        fontSize = 12.sp,
        fontWeight = if (isErrorStatus) FontWeight.Medium else FontWeight.Normal,
        textAlign = TextAlign.Center,
      )
    }
  }
}
