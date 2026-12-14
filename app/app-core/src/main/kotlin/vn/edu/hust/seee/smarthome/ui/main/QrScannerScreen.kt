package vn.edu.hust.seee.smarthome.ui.main

import android.Manifest
import android.content.pm.PackageManager
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.camera.core.CameraSelector
import androidx.camera.core.ImageAnalysis
import androidx.camera.core.ImageProxy
import androidx.camera.core.Preview
import androidx.camera.lifecycle.ProcessCameraProvider
import androidx.camera.view.PreviewView
import androidx.compose.animation.core.FastOutSlowInEasing
import androidx.compose.animation.core.RepeatMode
import androidx.compose.animation.core.animateFloat
import androidx.compose.animation.core.infiniteRepeatable
import androidx.compose.animation.core.rememberInfiniteTransition
import androidx.compose.animation.core.tween
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.border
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
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.OutlinedTextFieldDefaults
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.collectAsState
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
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.compose.ui.viewinterop.AndroidView
import androidx.core.content.ContextCompat
import androidx.lifecycle.compose.LocalLifecycleOwner
import com.google.zxing.BarcodeFormat
import com.google.zxing.BinaryBitmap
import com.google.zxing.DecodeHintType
import com.google.zxing.MultiFormatReader
import com.google.zxing.PlanarYUVLuminanceSource
import com.google.zxing.common.HybridBinarizer
import java.util.concurrent.Executors
import java.util.concurrent.atomic.AtomicBoolean
import kotlinx.coroutines.launch
import vn.edu.hust.seee.smarthome.theme.V1Accent
import vn.edu.hust.seee.smarthome.theme.V1AccentSoft
import vn.edu.hust.seee.smarthome.theme.V1Card
import vn.edu.hust.seee.smarthome.theme.V1Ink
import vn.edu.hust.seee.smarthome.theme.V1Line
import vn.edu.hust.seee.smarthome.theme.V1Muted
import vn.edu.hust.seee.smarthome.theme.V1Page
import vn.edu.hust.seee.smarthome.theme.V1Red
import vn.edu.hust.seee.smarthome.ui.main.models.GuestInviteItem
import vn.edu.hust.seee.smarthome.ui.main.models.extractInviteToken
import vn.edu.hust.seee.smarthome.ui.main.models.formatCountdownSeconds

/**
 * M3: Real CameraX + ZXing QR Scanner Screen
 * Viewfinder with 215x215dp 4-corner frame, runtime CAMERA permission,
 * CameraX PreviewView + ImageAnalysis -> ZXing QR decode -> validateGuestInvite -> confirm redeem.
 */
@Composable
fun QrScannerScreen(
  onCodeScanned: (String) -> Unit = {},
  onClose: () -> Unit = {},
  modifier: Modifier = Modifier,
) {
  val context = LocalContext.current
  val lifecycleOwner = LocalLifecycleOwner.current
  val vm = LocalSmartHomeViewModel.current
  val appState by vm?.appState?.collectAsState() ?: remember { mutableStateOf(SmartHomeAppState()) }
  val scope = rememberCoroutineScope()

  var hasCameraPermission by remember {
    mutableStateOf(
      ContextCompat.checkSelfPermission(context, Manifest.permission.CAMERA) == PackageManager.PERMISSION_GRANTED
    )
  }
  var isCameraActive by remember { mutableStateOf(false) }
  var showManualInput by remember { mutableStateOf(false) }
  var manualCode by remember { mutableStateOf("") }
  var statusMessage by remember { mutableStateOf("Bấm \"Bật camera\" để quét mã QR mời từ Chủ nhà.") }
  var statusIsError by remember { mutableStateOf(false) }

  var isValidating by remember { mutableStateOf(false) }
  var pendingToken by remember { mutableStateOf("") }
  var validatedInvite by remember { mutableStateOf<GuestInviteItem?>(null) }

  val scanLock = remember { AtomicBoolean(false) }

  fun handleDetectedRawCode(rawCode: String) {
    val token = extractInviteToken(rawCode)
    if (token.isBlank()) {
      statusMessage = "Không tìm thấy mã lời mời hợp lệ trong dữ liệu QR."
      statusIsError = true
      scanLock.set(false)
      return
    }
    if (vm == null) {
      isCameraActive = false
      statusMessage = "Đã nhận mã mời, đang xử lý..."
      statusIsError = false
      onCodeScanned(token)
      return
    }
    isCameraActive = false
    isValidating = true
    statusIsError = false
    statusMessage = "Đang kiểm tra tính hợp lệ của mã mời..."
    scope.launch {
      val outcome = vm.validateGuestInvite(token)
      isValidating = false
      if (outcome.ok && outcome.valid) {
        pendingToken = token
        validatedInvite = outcome.invite ?: GuestInviteItem(
          inviteId = "",
          token = token,
          tier = 3,
          durationLabel = "Tạm thời",
        )
        statusIsError = false
        statusMessage = "Mã mời hợp lệ. Bấm \"Xác nhận tham gia\" để kích hoạt."
      } else {
        pendingToken = ""
        validatedInvite = null
        scanLock.set(false)
        statusIsError = true
        statusMessage = outcome.error.ifBlank {
          outcome.reason.ifBlank { "Mã mời không hợp lệ, đã thu hồi hoặc đã hết hạn." }
        }
      }
    }
  }

  val cameraPermissionLauncher = rememberLauncherForActivityResult(
    ActivityResultContracts.RequestPermission()
  ) { granted ->
    hasCameraPermission = granted
    if (granted) {
      validatedInvite = null
      pendingToken = ""
      scanLock.set(false)
      showManualInput = false
      isCameraActive = true
      statusIsError = false
      statusMessage = "Camera đang hoạt động. Đưa mã QR vào khung."
    } else {
      isCameraActive = false
      statusIsError = true
      statusMessage = "Chưa được cấp quyền Camera. Hãy cấp quyền hoặc bấm \"Nhập mã\" thủ công."
    }
  }

  // Scanning laser line animation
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

  Column(
    modifier = modifier
      .fillMaxWidth()
      .background(V1Page),
    horizontalAlignment = Alignment.CenterHorizontally,
  ) {
    Column(
      modifier = Modifier
        .fillMaxWidth()
        .padding(vertical = 4.dp),
      horizontalAlignment = Alignment.CenterHorizontally,
    ) {
      // Camera Container
      Box(
        modifier = Modifier
          .fillMaxWidth()
          .height(320.dp)
          .clip(RoundedCornerShape(16.dp))
          .background(Color(0xFF1A2D32)),
        contentAlignment = Alignment.Center,
      ) {
        if (isCameraActive && hasCameraPermission) {
          CameraQrPreview(
            lifecycleOwner = lifecycleOwner,
            onQrDecoded = { decodedRaw ->
              if (scanLock.compareAndSet(false, true)) {
                handleDetectedRawCode(decodedRaw)
              }
            },
            onCameraError = { errMsg ->
              isCameraActive = false
              statusIsError = true
              statusMessage = errMsg
            },
            modifier = Modifier.fillMaxSize(),
          )
        }

        // 215x215dp Scanframe with 4 Corner Brackets
        Box(
          modifier = Modifier.size(215.dp),
          contentAlignment = Alignment.Center,
        ) {
          Canvas(modifier = Modifier.fillMaxSize()) {
            val strokeWidth = 3.dp.toPx()
            val bracketLen = 38.dp.toPx()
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
                color = Color(0xFF19B5BE),
                start = Offset(10.dp.toPx(), laserY),
                end = Offset(w - 10.dp.toPx(), laserY),
                strokeWidth = 2.dp.toPx(),
                cap = StrokeCap.Round,
              )
            }
          }

          if (!isCameraActive) {
            Column(
              horizontalAlignment = Alignment.CenterHorizontally,
              verticalArrangement = Arrangement.spacedBy(8.dp),
            ) {
              if (isValidating || appState.isAuthBusy) {
                CircularProgressIndicator(color = Color.White, modifier = Modifier.size(28.dp))
                Text(
                  text = "Đang xác thực mã...",
                  color = Color(0xFFE0ECEE),
                  fontSize = 12.sp,
                  textAlign = TextAlign.Center,
                )
              } else {
                LineIcon("qr_code", Color(0xFFC0D3D5), 32)
                Text(
                  text = if (validatedInvite != null) "Đã nhận diện mã QR" else "Vùng camera sau",
                  color = Color(0xFFC0D3D5),
                  fontSize = 12.sp,
                  textAlign = TextAlign.Center,
                )
              }
            }
          }
        }
      }

      Spacer(modifier = Modifier.height(14.dp))

      // Validated Invite Preview Card before confirming redeem
      val invite = validatedInvite
      if (invite != null) {
        Column(
          modifier = Modifier
            .fillMaxWidth()
            .clip(RoundedCornerShape(14.dp))
            .background(V1Card)
            .border(1.dp, V1Accent, RoundedCornerShape(14.dp))
            .padding(14.dp),
          verticalArrangement = Arrangement.spacedBy(8.dp),
        ) {
          Text(
            text = "Thông tin lời mời hợp lệ",
            color = V1Accent,
            fontSize = 14.sp,
            fontWeight = FontWeight.SemiBold,
          )
          val roleDisplay = if (invite.tier == 2) "Cấp 2 · Gia đình" else "Cấp 3 · Khách"
          Text("Vai trò: $roleDisplay", color = V1Ink, fontSize = 13.sp, fontWeight = FontWeight.Medium)
          if (invite.guestName.isNotBlank()) {
            Text("Tên hiển thị: ${invite.guestName}", color = V1Ink, fontSize = 13.sp)
          }
          val ttlText = if (invite.ttlRemainingSec > 0L) {
            formatCountdownSeconds(invite.ttlRemainingSec.toInt())
          } else {
            invite.durationLabel.ifBlank { "Tạm thời" }
          }
          Text("Thời hạn hiệu lực: $ttlText", color = V1Muted, fontSize = 12.sp)

          Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.spacedBy(8.dp),
          ) {
            Button(
              onClick = {
                validatedInvite = null
                pendingToken = ""
                scanLock.set(false)
                statusIsError = false
                statusMessage = "Đã hủy xác nhận. Bạn có thể quét lại mã khác."
              },
              colors = ButtonDefaults.buttonColors(containerColor = V1Page, contentColor = V1Ink),
              shape = RoundedCornerShape(10.dp),
              modifier = Modifier
                .weight(1f)
                .height(42.dp)
                .border(1.dp, V1Line, RoundedCornerShape(10.dp)),
            ) {
              Text("Quét lại", fontSize = 13.sp, fontWeight = FontWeight.Medium)
            }
            Button(
              enabled = !appState.isAuthBusy,
              onClick = {
                val tok = pendingToken
                if (tok.isNotBlank()) {
                  onCodeScanned(tok)
                }
              },
              colors = ButtonDefaults.buttonColors(containerColor = V1Accent, contentColor = Color.White),
              shape = RoundedCornerShape(10.dp),
              modifier = Modifier.weight(1f).height(42.dp),
            ) {
              Text(
                if (appState.isAuthBusy) "Đang kích hoạt..." else "Xác nhận tham gia",
                fontSize = 13.sp,
                fontWeight = FontWeight.SemiBold,
              )
            }
          }
        }
        Spacer(modifier = Modifier.height(12.dp))
      }

      Text(
        text = "Đưa mã QR vào trong khung để quét",
        color = V1Ink,
        fontSize = 14.sp,
        fontWeight = FontWeight.Medium,
        textAlign = TextAlign.Center,
      )
      Spacer(modifier = Modifier.height(4.dp))
      Text(
        text = "Hỗ trợ quét QR trực tiếp hoặc dán link/token lời mời từ Chủ nhà.",
        color = V1Muted,
        fontSize = 12.sp,
        textAlign = TextAlign.Center,
      )

      if (showManualInput) {
        Spacer(modifier = Modifier.height(12.dp))
        OutlinedTextField(
          value = manualCode,
          onValueChange = { manualCode = it },
          placeholder = { Text("Dán link /guest?token=... hoặc mã mời...", color = V1Muted, fontSize = 13.sp) },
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
          enabled = !isValidating && !appState.isAuthBusy,
          onClick = {
            if (showManualInput) {
              val raw = manualCode.trim()
              if (raw.isBlank()) {
                statusIsError = true
                statusMessage = "Vui lòng nhập mã hoặc dán URL lời mời."
              } else {
                handleDetectedRawCode(raw)
              }
            } else if (isCameraActive) {
              isCameraActive = false
              statusIsError = false
              statusMessage = "Đã tắt camera."
            } else {
              validatedInvite = null
              pendingToken = ""
              scanLock.set(false)
              val grantedNow = ContextCompat.checkSelfPermission(
                context,
                Manifest.permission.CAMERA,
              ) == PackageManager.PERMISSION_GRANTED
              hasCameraPermission = grantedNow
              if (grantedNow) {
                isCameraActive = true
                statusIsError = false
                statusMessage = "Camera đang hoạt động. Di chuyển lại gần mã QR..."
              } else {
                cameraPermissionLauncher.launch(Manifest.permission.CAMERA)
              }
            }
          },
          colors = ButtonDefaults.buttonColors(containerColor = V1Accent),
          shape = RoundedCornerShape(10.dp),
          modifier = Modifier.fillMaxWidth().height(44.dp),
        ) {
          Text(
            text = when {
              showManualInput -> "Xác nhận mã"
              isCameraActive -> "Tắt camera"
              else -> "Bật camera"
            },
            color = Color.White,
            fontSize = 14.sp,
            fontWeight = FontWeight.Medium,
          )
        }

        Row(
          modifier = Modifier.fillMaxWidth(),
          horizontalArrangement = Arrangement.spacedBy(8.dp),
        ) {
          Button(
            onClick = {
              showManualInput = !showManualInput
              if (showManualInput) {
                isCameraActive = false
              }
            },
            colors = ButtonDefaults.buttonColors(containerColor = V1Card, contentColor = V1Ink),
            shape = RoundedCornerShape(10.dp),
            modifier = Modifier
              .weight(1f)
              .height(44.dp)
              .border(1.dp, V1Line, RoundedCornerShape(10.dp)),
          ) {
            Text(
              text = if (showManualInput) "Quét qua Camera" else "Nhập mã",
              fontSize = 14.sp,
              fontWeight = FontWeight.Medium,
            )
          }

          Button(
            onClick = {
              isCameraActive = false
              onClose()
            },
            colors = ButtonDefaults.buttonColors(containerColor = V1AccentSoft, contentColor = V1Accent),
            shape = RoundedCornerShape(10.dp),
            modifier = Modifier
              .height(44.dp)
              .border(1.dp, V1Accent.copy(alpha = 0.4f), RoundedCornerShape(10.dp)),
          ) {
            Text("Đóng", fontSize = 14.sp, fontWeight = FontWeight.Medium)
          }
        }
      }

      Spacer(modifier = Modifier.height(12.dp))

      Text(
        text = statusMessage,
        color = if (statusIsError) V1Red else V1Muted,
        fontSize = 12.sp,
        textAlign = TextAlign.Center,
      )
    }
  }
}

@Composable
private fun CameraQrPreview(
  lifecycleOwner: androidx.lifecycle.LifecycleOwner,
  onQrDecoded: (String) -> Unit,
  onCameraError: (String) -> Unit,
  modifier: Modifier = Modifier,
) {
  val context = LocalContext.current
  val previewView = remember {
    PreviewView(context).apply {
      implementationMode = PreviewView.ImplementationMode.COMPATIBLE
      scaleType = PreviewView.ScaleType.FILL_CENTER
    }
  }
  val analysisExecutor = remember { Executors.newSingleThreadExecutor() }
  val qrReader = remember {
    MultiFormatReader().apply {
      setHints(
        mapOf(
          DecodeHintType.POSSIBLE_FORMATS to listOf(BarcodeFormat.QR_CODE),
          DecodeHintType.TRY_HARDER to true,
        )
      )
    }
  }

  DisposableEffect(lifecycleOwner, previewView) {
    val mainExecutor = ContextCompat.getMainExecutor(context)
    val providerFuture = ProcessCameraProvider.getInstance(context)
    var boundProvider: ProcessCameraProvider? = null
    var disposed = false

    providerFuture.addListener(
      {
        if (disposed) return@addListener
        try {
          val provider = providerFuture.get()
          boundProvider = provider

          val preview = Preview.Builder().build().also {
            it.surfaceProvider = previewView.surfaceProvider
          }

          val analysis = ImageAnalysis.Builder()
            .setBackpressureStrategy(ImageAnalysis.STRATEGY_KEEP_ONLY_LATEST)
            .build()

          analysis.setAnalyzer(analysisExecutor) { imageProxy ->
            try {
              val decoded = decodeQrFromImageProxy(imageProxy, qrReader)
              if (!decoded.isNullOrBlank()) {
                mainExecutor.execute { onQrDecoded(decoded) }
              }
            } finally {
              imageProxy.close()
            }
          }

          provider.unbindAll()
          val selector = if (provider.hasCamera(CameraSelector.DEFAULT_BACK_CAMERA)) {
            CameraSelector.DEFAULT_BACK_CAMERA
          } else {
            CameraSelector.DEFAULT_FRONT_CAMERA
          }
          provider.bindToLifecycle(lifecycleOwner, selector, preview, analysis)
        } catch (e: Exception) {
          onCameraError("Không mở được camera (${e.message ?: "thiết bị không hỗ trợ"}). Hãy dùng \"Nhập mã\".")
        }
      },
      mainExecutor,
    )

    onDispose {
      disposed = true
      runCatching { boundProvider?.unbindAll() }
      runCatching { analysisExecutor.shutdownNow() }
    }
  }

  AndroidView(
    factory = { previewView },
    modifier = modifier,
  )
}

private fun decodeQrFromImageProxy(
  imageProxy: ImageProxy,
  reader: MultiFormatReader,
): String? {
  val plane = imageProxy.planes.firstOrNull() ?: return null
  val width = imageProxy.width
  val height = imageProxy.height
  if (width <= 0 || height <= 0) return null

  val buffer = plane.buffer
  val rowStride = plane.rowStride
  val pixelStride = plane.pixelStride
  val yBytes = ByteArray(width * height)

  buffer.rewind()
  if (pixelStride == 1 && rowStride == width) {
    val len = minOf(yBytes.size, buffer.remaining())
    buffer.get(yBytes, 0, len)
  } else {
    val rowBuf = ByteArray(rowStride)
    var outIdx = 0
    for (row in 0 until height) {
      val toRead = minOf(rowStride, buffer.remaining())
      if (toRead <= 0) break
      buffer.get(rowBuf, 0, toRead)
      for (col in 0 until width) {
        val srcIdx = col * pixelStride
        if (srcIdx < toRead && outIdx < yBytes.size) {
          yBytes[outIdx++] = rowBuf[srcIdx]
        }
      }
    }
  }

  // Try raw orientation first, then 90-degree rotated luminance bytes
  tryDecodeLuminance(yBytes, width, height, reader)?.let { return it }
  val rotated = rotateY90(yBytes, width, height)
  return tryDecodeLuminance(rotated, height, width, reader)
}

private fun tryDecodeLuminance(
  data: ByteArray,
  width: Int,
  height: Int,
  reader: MultiFormatReader,
): String? {
  return try {
    val source = PlanarYUVLuminanceSource(data, width, height, 0, 0, width, height, false)
    val bitmap = BinaryBitmap(HybridBinarizer(source))
    reader.decodeWithState(bitmap)?.text?.takeIf { it.isNotBlank() }
  } catch (_: Exception) {
    null
  } finally {
    reader.reset()
  }
}

private fun rotateY90(src: ByteArray, width: Int, height: Int): ByteArray {
  val out = ByteArray(src.size)
  var idx = 0
  for (x in 0 until width) {
    for (y in height - 1 downTo 0) {
      out[idx++] = src[y * width + x]
    }
  }
  return out
}
