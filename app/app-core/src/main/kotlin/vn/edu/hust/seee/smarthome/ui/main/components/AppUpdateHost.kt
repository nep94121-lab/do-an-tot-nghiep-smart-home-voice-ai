package vn.edu.hust.seee.smarthome.ui.main.components

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import java.util.Locale
import kotlinx.coroutines.launch
import vn.edu.hust.seee.smarthome.data.ApkInstallResult
import vn.edu.hust.seee.smarthome.data.AppReleaseInfo
import vn.edu.hust.seee.smarthome.data.AppUpdateCheckResult
import vn.edu.hust.seee.smarthome.data.AppUpdater

@Composable
fun AppUpdateHost(
  serverBaseUrl: String,
  isOnlineMode: Boolean,
  manualCheckTrigger: Int,
  cardBg: Color,
  textPrimary: Color,
  textSecondary: Color,
  accentCyan: Color,
  accentRed: Color,
  onFeedback: (String, Boolean) -> Unit,
) {
  val context = LocalContext.current
  val scope = rememberCoroutineScope()
  val installed = remember { AppUpdater.getInstalledVersion(context) }

  var availableUpdate by remember { mutableStateOf<AppReleaseInfo?>(null) }
  var isDownloading by remember { mutableStateOf(false) }
  var downloadProgress by remember { mutableIntStateOf(0) }
  var errorText by remember { mutableStateOf("") }
  var dialogOpen by remember { mutableStateOf(false) }
  var checkedForBase by remember { mutableStateOf("") }

  LaunchedEffect(serverBaseUrl, isOnlineMode) {
    if (serverBaseUrl.isNotBlank() && isOnlineMode && serverBaseUrl != checkedForBase) {
      checkedForBase = serverBaseUrl
      val res = AppUpdater.checkForUpdate(context, serverBaseUrl)
      if (res is AppUpdateCheckResult.UpdateAvailable) {
        availableUpdate = res.release
        errorText = ""
        downloadProgress = 0
        dialogOpen = true
      }
    }
  }

  LaunchedEffect(manualCheckTrigger) {
    if (manualCheckTrigger <= 0) return@LaunchedEffect
    if (serverBaseUrl.isBlank()) {
      onFeedback("Chưa cấu hình địa chỉ máy chủ.", true)
      return@LaunchedEffect
    }
    val res = AppUpdater.checkForUpdate(context, serverBaseUrl)
    when (res) {
      is AppUpdateCheckResult.UpdateAvailable -> {
        availableUpdate = res.release
        errorText = ""
        downloadProgress = 0
        dialogOpen = true
      }
      is AppUpdateCheckResult.UpToDate -> {
        onFeedback("Bạn đang dùng bản mới nhất (v${installed.versionName}).", false)
      }
      is AppUpdateCheckResult.Error -> {
        onFeedback(res.message, true)
      }
    }
  }

  if (!dialogOpen) return
  val release = availableUpdate ?: return

  AlertDialog(
    onDismissRequest = {
      if (!isDownloading && !release.forceUpdate) dialogOpen = false
    },
    containerColor = cardBg,
    title = {
      Text(
        text = "Có bản cập nhật mới (v${release.versionName})",
        color = textPrimary,
        fontSize = 16.sp,
        fontWeight = FontWeight.SemiBold,
      )
    },
    text = {
      Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
        Text(
          text = "Phiên bản hiện tại: v${installed.versionName} (build ${installed.versionCode})\nPhiên bản mới: v${release.versionName} (build ${release.versionCode})",
          color = textSecondary,
          fontSize = 12.sp,
        )
        if (release.notes.isNotBlank()) {
          Text(
            text = release.notes,
            color = textPrimary,
            fontSize = 13.sp,
          )
        }
        if (release.sizeBytes > 0L) {
          val mb = String.format(Locale.US, "%.1f", release.sizeBytes / (1024.0 * 1024.0))
          Text(
            text = "Dung lượng: $mb MB · Kiểm tra toàn vẹn SHA-256",
            color = textSecondary,
            fontSize = 11.sp,
          )
        }
        if (isDownloading) {
          Text(
            text = "Đang tải bản cập nhật: $downloadProgress%",
            color = accentCyan,
            fontSize = 12.sp,
            fontWeight = FontWeight.Medium,
          )
        }
        if (errorText.isNotBlank()) {
          Text(
            text = errorText,
            color = accentRed,
            fontSize = 12.sp,
          )
        }
      }
    },
    confirmButton = {
      Button(
        enabled = !isDownloading,
        onClick = {
          errorText = ""
          isDownloading = true
          downloadProgress = 0
          scope.launch {
            val res = AppUpdater.downloadAndLaunchInstall(
              context = context,
              release = release,
              onProgress = { pct -> downloadProgress = pct },
            )
            isDownloading = false
            when (res) {
              ApkInstallResult.LaunchedInstaller -> {
                dialogOpen = false
              }
              ApkInstallResult.NeedsInstallPermission -> {
                errorText = "Hãy bật quyền 'Cài đặt ứng dụng không rõ nguồn gốc' rồi bấm Tải & Cập nhật lại."
              }
              is ApkInstallResult.Error -> {
                errorText = res.message
              }
            }
          }
        },
        colors = ButtonDefaults.buttonColors(containerColor = accentCyan),
      ) {
        Text(if (isDownloading) "Đang tải..." else "Tải & Cập nhật", color = Color.White)
      }
    },
    dismissButton = {
      if (!isDownloading && !release.forceUpdate) {
        TextButton(onClick = { dialogOpen = false }) {
          Text("Để sau", color = textSecondary)
        }
      }
    },
  )
}
