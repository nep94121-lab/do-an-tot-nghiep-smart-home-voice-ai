package vn.edu.hust.seee.smarthome.ui.main

import android.Manifest
import android.content.pm.PackageManager
import android.view.ViewGroup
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
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.OutlinedTextFieldDefaults
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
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
import androidx.compose.ui.platform.LocalClipboardManager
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
import com.google.zxing.NotFoundException
import com.google.zxing.PlanarYUVLuminanceSource
import com.google.zxing.common.HybridBinarizer
import java.util.concurrent.Executors
import java.util.concurrent.atomic.AtomicBoolean
import vn.edu.hust.seee.smarthome.theme.V1Accent
import vn.edu.hust.seee.smarthome.theme.V1Card
import vn.edu.hust.seee.smarthome.theme.V1Ink
import vn.edu.hust.seee.smarthome.theme.V1Line
import vn.edu.hust.seee.smarthome.theme.V1Muted
import vn.edu.hust.seee.smarthome.theme.V1Page
import vn.edu.hust.seee.smarthome.theme.V1Red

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
  val tightY = ByteArray(width * height)

  buffer.rewind()
  if (pixelStride == 1 && rowStride == width) {
    val available = minOf(buffer.remaining(), tightY.size)
    buffer.get(tightY, 0, available)
  } else {
    val rowBuf = ByteArray(rowStride)
    for (row in 0 until height) {
      val remaining = buffer.remaining()
      if (remaining <= 0) break
      val toRead = minOf(rowStride, remaining)
      buffer.get(rowBuf, 0, toRead)
      val dstOffset = row * width
      if (pixelStride == 1) {
        val copyLen = minOf(width, toRead)
        System.arraycopy(rowBuf, 0, tightY, dstOffset, copyLen)
      } else {
        var col = 0
        var srcIdx = 0
        while (col < width && srcIdx < toRead) {
          tightY[dstOffset + col] = rowBuf[srcIdx]
          col++
          srcIdx += pixelStride
        }
      }
    }
  }

  val source = PlanarYUVLuminanceSource(
    tightY,
    width,
    height,
    0,
    0,
    width,
    height,
    false,
  )
  val bitmap = BinaryBitmap(HybridBinarizer(source))
  return try {
    reader.decodeWithState(bitmap).text?.trim()?.takeIf { it.isNotEmpty() }
  } catch (_: NotFoundException) {
    null
  } catch (_: Exception) {
    null
  } finally {
    reader.reset()
  }
}

/**
 * M5: QR Scanner Screen with real CameraX PreviewView + ZXing ImageAnalysis,
 * plus an accessible manual code / link input fallback for emulator or clipboard use.
 */
@Composable
fun QrScannerScreen(
  onCodeScanned: (String) -> Unit = {},
  onClose: () -> Unit = {},
  modifier: Modifier = Modifier,
) {
  val context = LocalContext.current
  val lifecycleOwner = LocalLifecycleOwner.current
  val clipboardManager = LocalClipboardManager.current

  var hasCameraPermission by remember {
    mutableStateOf(
      ContextCompat.checkSelfPermission(context, Manifest.permission.CAMERA) ==
        PackageManager.PERMISSION_GRANTED
    )
  }
  var isCameraActive by remember { mutableStateOf(hasCameraPermission) }
  var showManualInput by remember { mutableStateOf(false) }
  var manualCode by remember { mutableStateOf("") }
  var cameraErrorMessage by remember { mutableStateOf("") }
  var statusMessage by remember {
    mutableStateOf(
      if (hasCameraPermission) {
        "Camera đang sẵn sàng. Đưa mã QR vào trong khung để quét."
      } else {
        "Bấm \"Bật camera\" để cấp quyền quét QR hoặc chọn \"Nhập mã / Dán link\"."
      }
    )
  }
  val hasDeliveredScan = remember { AtomicBoolean(false) }

  val permissionLauncher = rememberLauncherForActivityResult(
    ActivityResultContracts.RequestPermission()
  ) { granted ->
    hasCameraPermission = granted
    if (granted) {
      isCameraActive = true
      showManualInput = false
      cameraErrorMessage = ""
      hasDeliveredScan.set(false)
      statusMessage = "Camera đang hoạt động. Đưa mã QR vào khung."
    } else {
      isCameraActive = false
      showManualInput = true
      statusMessage = "Chưa có quyền camera. Bạn vẫn có thể nhập mã hoặc dán link lời mời bên dưới."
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
      .background(V1Page)
      .padding(bottom = 16.dp),
    horizontalAlignment = Alignment.CenterHorizontally,
  ) {
    Column(
      modifier = Modifier
        .fillMaxWidth()
        .padding(vertical = 4.dp),
      horizontalAlignment = Alignment.CenterHorizontally,
    ) {
      // Camera Container (CameraX PreviewView when active, dark frame fallback otherwise)
      Box(
        modifier = Modifier
          .fillMaxWidth()
          .height(310.dp)
          .clip(RoundedCornerShape(16.dp))
          .background(Color(0xFF172B31)),
        contentAlignment = Alignment.Center,
      ) {
        if (isCameraActive && hasCameraPermission && cameraErrorMessage.isBlank()) {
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
          val previewView = remember {
            PreviewView(context).apply {
              layoutParams = ViewGroup.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT,
                ViewGroup.LayoutParams.MATCH_PARENT,
              )
              scaleType = PreviewView.ScaleType.FILL_CENTER
            }
          }

          DisposableEffect(lifecycleOwner, isCameraActive, hasCameraPermission) {
            val cameraProviderFuture = ProcessCameraProvider.getInstance(context)
            var boundProvider: ProcessCameraProvider? = null
            val mainExecutor = ContextCompat.getMainExecutor(context)

            val bindRunnable = Runnable {
              try {
                val provider = cameraProviderFuture.get()
                boundProvider = provider
                val preview = Preview.Builder().build().apply {
                  surfaceProvider = previewView.surfaceProvider
                }
                val analysis = ImageAnalysis.Builder()
                  .setBackpressureStrategy(ImageAnalysis.STRATEGY_KEEP_ONLY_LATEST)
                  .build()
                  .apply {
                    setAnalyzer(analysisExecutor) { imageProxy ->
                      try {
                        if (!hasDeliveredScan.get()) {
                          val decoded = decodeQrFromImageProxy(imageProxy, qrReader)
                          if (!decoded.isNullOrBlank() && hasDeliveredScan.compareAndSet(false, true)) {
                            mainExecutor.execute {
                              isCameraActive = false
                              statusMessage = "Đã quét được mã QR. Đang xác thực..."
                              onCodeScanned(decoded)
                            }
                          }
                        }
                      } finally {
                        imageProxy.close()
                      }
                    }
                  }

                provider.unbindAll()
                val selector = when {
                  provider.hasCamera(CameraSelector.DEFAULT_BACK_CAMERA) -> CameraSelector.DEFAULT_BACK_CAMERA
                  provider.hasCamera(CameraSelector.DEFAULT_FRONT_CAMERA) -> CameraSelector.DEFAULT_FRONT_CAMERA
                  else -> null
                }
                if (selector == null) {
                  cameraErrorMessage = "Thiết bị không có camera khả dụng."
                  isCameraActive = false
                  showManualInput = true
                  statusMessage = "Không tìm thấy camera trên thiết bị. Hãy dùng nút Nhập mã / Dán link."
                } else {
                  provider.bindToLifecycle(lifecycleOwner, selector, preview, analysis)
                }
              } catch (exc: Exception) {
                cameraErrorMessage = exc.message ?: "Không thể khởi động camera."
                isCameraActive = false
                showManualInput = true
                statusMessage = "Không mở được camera. Hãy dùng nút Nhập mã / Dán link."
              }
            }

            cameraProviderFuture.addListener(bindRunnable, mainExecutor)

            onDispose {
              try {
                boundProvider?.unbindAll()
              } catch (_: Exception) {}
              analysisExecutor.shutdown()
            }
          }

          AndroidView(
            factory = { previewView },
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

            if (isCameraActive && hasCameraPermission && cameraErrorMessage.isBlank()) {
              val laserY = h * laserProgress
              drawLine(
                color = Color(0xFF087D85),
                start = Offset(10.dp.toPx(), laserY),
                end = Offset(w - 10.dp.toPx(), laserY),
                strokeWidth = 2.5.dp.toPx(),
                cap = StrokeCap.Round,
              )
            }
          }

          if (!isCameraActive || !hasCameraPermission || cameraErrorMessage.isNotBlank()) {
            Text(
              text = when {
                cameraErrorMessage.isNotBlank() -> cameraErrorMessage
                !hasCameraPermission -> "Cần cấp quyền Camera\nhoặc nhập mã thủ công"
                else -> "Camera đang tạm dừng"
              },
              color = Color(0xFFD9E6E8),
              fontSize = 12.sp,
              textAlign = TextAlign.Center,
              modifier = Modifier.padding(12.dp),
            )
          }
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
        text = "Quét mã đang hiển thị trên màn hình Chủ nhà hoặc dán link mời.",
        color = V1Muted,
        fontSize = 12.sp,
        textAlign = TextAlign.Center,
      )

      if (showManualInput) {
        Spacer(modifier = Modifier.height(12.dp))
        Row(
          modifier = Modifier.fillMaxWidth(),
          horizontalArrangement = Arrangement.spacedBy(8.dp),
          verticalAlignment = Alignment.CenterVertically,
        ) {
          OutlinedTextField(
            value = manualCode,
            onValueChange = { manualCode = it },
            placeholder = { Text("Nhập mã hoặc dán link lời mời...", color = V1Muted, fontSize = 13.sp) },
            singleLine = true,
            colors = OutlinedTextFieldDefaults.colors(
              focusedTextColor = V1Ink,
              unfocusedTextColor = V1Ink,
              focusedBorderColor = V1Accent,
              unfocusedBorderColor = V1Line,
              focusedContainerColor = V1Card,
              unfocusedContainerColor = V1Card,
            ),
            modifier = Modifier.weight(1f),
          )
          Button(
            onClick = {
              val clipText = clipboardManager.getText()?.text?.trim().orEmpty()
              if (clipText.isNotBlank()) {
                manualCode = clipText
                statusMessage = "Đã dán nội dung từ khay nhớ tạm."
              } else {
                statusMessage = "Khay nhớ tạm đang trống."
              }
            },
            colors = ButtonDefaults.buttonColors(containerColor = V1Card, contentColor = V1Accent),
            shape = RoundedCornerShape(10.dp),
            contentPadding = PaddingValues(horizontal = 12.dp, vertical = 10.dp),
            modifier = Modifier
              .heightIn(min = 48.dp)
              .border(1.dp, V1Accent, RoundedCornerShape(10.dp)),
          ) {
            Text("Dán", fontSize = 13.sp, fontWeight = FontWeight.Medium)
          }
        }
      }

      Spacer(modifier = Modifier.height(14.dp))

      Column(
        modifier = Modifier.fillMaxWidth(),
        verticalArrangement = Arrangement.spacedBy(10.dp),
      ) {
        if (showManualInput) {
          Button(
            onClick = {
              val trimmed = manualCode.trim()
              if (trimmed.isBlank()) {
                statusMessage = "Vui lòng nhập mã lời mời hoặc dán link QR."
              } else {
                statusMessage = "Đang gửi mã lên máy chủ để xác thực..."
                onCodeScanned(trimmed)
              }
            },
            colors = ButtonDefaults.buttonColors(containerColor = V1Accent),
            shape = RoundedCornerShape(10.dp),
            modifier = Modifier.fillMaxWidth().heightIn(min = 46.dp),
          ) {
            Text(
              text = "Xác nhận mã",
              color = Color.White,
              fontSize = 14.sp,
              fontWeight = FontWeight.Medium,
            )
          }
        }

        Button(
          onClick = {
            if (!hasCameraPermission) {
              permissionLauncher.launch(Manifest.permission.CAMERA)
            } else {
              cameraErrorMessage = ""
              hasDeliveredScan.set(false)
              isCameraActive = !isCameraActive
              if (isCameraActive) {
                showManualInput = false
                statusMessage = "Camera đang hoạt động. Đưa mã QR vào khung..."
              } else {
                statusMessage = "Đã tạm dừng camera."
              }
            }
          },
          colors = ButtonDefaults.buttonColors(
            containerColor = if (showManualInput) V1Card else V1Accent,
            contentColor = if (showManualInput) V1Ink else Color.White,
          ),
          shape = RoundedCornerShape(10.dp),
          modifier = Modifier
            .fillMaxWidth()
            .heightIn(min = 46.dp)
            .then(
              if (showManualInput) Modifier.border(1.dp, V1Line, RoundedCornerShape(10.dp))
              else Modifier
            ),
        ) {
          Text(
            text = if (isCameraActive) "Tắt camera" else "Bật camera quét QR",
            fontSize = 14.sp,
            fontWeight = FontWeight.Medium,
          )
        }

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
            .fillMaxWidth()
            .heightIn(min = 46.dp)
            .border(1.dp, V1Line, RoundedCornerShape(10.dp)),
        ) {
          Text(
            text = if (showManualInput) "Ẩn ô nhập mã" else "Nhập mã / Dán link",
            fontSize = 14.sp,
            fontWeight = FontWeight.Medium,
          )
        }

        Button(
          onClick = onClose,
          colors = ButtonDefaults.buttonColors(containerColor = V1Page, contentColor = V1Muted),
          shape = RoundedCornerShape(10.dp),
          modifier = Modifier
            .fillMaxWidth()
            .heightIn(min = 44.dp)
            .border(1.dp, V1Line, RoundedCornerShape(10.dp)),
        ) {
          Text("Quay lại", fontSize = 13.sp, fontWeight = FontWeight.Medium)
        }
      }

      Spacer(modifier = Modifier.height(10.dp))

      Text(
        text = statusMessage,
        color = if (cameraErrorMessage.isNotBlank()) V1Red else V1Muted,
        fontSize = 12.sp,
        textAlign = TextAlign.Center,
      )
    }
  }
}
