package vn.edu.hust.seee.smarthome.data

import android.content.Context
import android.content.Intent
import android.net.Uri
import android.os.Build
import android.provider.Settings
import androidx.core.content.FileProvider
import java.io.File
import java.io.FileOutputStream
import java.net.HttpURLConnection
import java.net.URL
import java.security.MessageDigest
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import org.json.JSONObject

data class AppReleaseInfo(
  val versionCode: Int,
  val versionName: String,
  val apkUrl: String,
  val sizeBytes: Long,
  val sha256: String,
  val notes: String,
  val available: Boolean,
  val forceUpdate: Boolean,
)

data class InstalledAppVersion(
  val versionCode: Long,
  val versionName: String,
)

sealed class AppUpdateCheckResult {
  data class UpdateAvailable(val release: AppReleaseInfo) : AppUpdateCheckResult()
  data class UpToDate(val release: AppReleaseInfo?) : AppUpdateCheckResult()
  data class Error(val message: String) : AppUpdateCheckResult()
}

sealed class ApkInstallResult {
  data object LaunchedInstaller : ApkInstallResult()
  data object NeedsInstallPermission : ApkInstallResult()
  data class Error(val message: String) : ApkInstallResult()
}

object AppUpdater {
  fun getInstalledVersion(context: Context): InstalledAppVersion {
    val pkgInfo = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
      context.packageManager.getPackageInfo(
        context.packageName,
        android.content.pm.PackageManager.PackageInfoFlags.of(0),
      )
    } else {
      @Suppress("DEPRECATION")
      context.packageManager.getPackageInfo(context.packageName, 0)
    }
    val code = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.P) {
      pkgInfo.longVersionCode
    } else {
      @Suppress("DEPRECATION")
      pkgInfo.versionCode.toLong()
    }
    return InstalledAppVersion(
      versionCode = code,
      versionName = pkgInfo.versionName?.ifBlank { "1.0" } ?: "1.0",
    )
  }

  fun parseReleaseInfo(json: JSONObject, baseUrl: String): AppReleaseInfo {
    val rawUrl = json.optString("apk_url").trim()
    val dlPath = json.optString("download_path").trim()
    val resolvedUrl = when {
      rawUrl.startsWith("http://") || rawUrl.startsWith("https://") -> rawUrl
      dlPath.isNotBlank() -> baseUrl.trimEnd('/') + (if (dlPath.startsWith("/")) dlPath else "/$dlPath")
      else -> baseUrl.trimEnd('/') + "/static/downloads/SmartHomeVoiceAI-latest.apk"
    }
    return AppReleaseInfo(
      versionCode = json.optInt("version_code", 0),
      versionName = json.optString("version_name", ""),
      apkUrl = resolvedUrl,
      sizeBytes = json.optLong("size_bytes", 0L),
      sha256 = json.optString("sha256", "").trim().lowercase(),
      notes = json.optString("notes", "").trim(),
      available = json.optBoolean("available", true),
      forceUpdate = json.optBoolean("force_update", false),
    )
  }

  suspend fun checkForUpdate(
    context: Context,
    baseUrl: String,
  ): AppUpdateCheckResult = withContext(Dispatchers.IO) {
    val cleanBase = baseUrl.trim().trimEnd('/')
    if (cleanBase.isBlank()) {
      return@withContext AppUpdateCheckResult.Error("Chưa cấu hình địa chỉ máy chủ.")
    }
    try {
      val conn = (URL("$cleanBase/api/app/latest").openConnection() as HttpURLConnection).apply {
        requestMethod = "GET"
        connectTimeout = 5000
        readTimeout = 6000
      }
      try {
        val code = conn.responseCode
        val body = (if (code in 200..299) conn.inputStream else conn.errorStream)
          ?.bufferedReader(Charsets.UTF_8)
          ?.use { it.readText() }
          .orEmpty()
        if (code == 404) {
          return@withContext AppUpdateCheckResult.UpToDate(null)
        }
        if (code !in 200..299) {
          return@withContext AppUpdateCheckResult.Error("Máy chủ trả mã HTTP $code khi kiểm tra cập nhật.")
        }
        val json = JSONObject(body)
        if (!json.optBoolean("ok", true)) {
          return@withContext AppUpdateCheckResult.Error(json.optString("error", "Không đọc được thông tin cập nhật."))
        }
        val release = parseReleaseInfo(json, cleanBase)
        val installed = getInstalledVersion(context)
        if (release.available && release.versionCode > installed.versionCode) {
          AppUpdateCheckResult.UpdateAvailable(release)
        } else {
          AppUpdateCheckResult.UpToDate(release)
        }
      } finally {
        conn.disconnect()
      }
    } catch (e: Exception) {
      AppUpdateCheckResult.Error("Không thể kiểm tra cập nhật: ${e.message ?: "lỗi mạng"}")
    }
  }

  suspend fun downloadAndLaunchInstall(
    context: Context,
    release: AppReleaseInfo,
    onProgress: (percent: Int) -> Unit,
  ): ApkInstallResult = withContext(Dispatchers.IO) {
    try {
      val updatesDir = File(context.cacheDir, "updates").apply { mkdirs() }
      val outFile = File(updatesDir, "SmartHomeVoiceAI-update-v${release.versionCode}.apk")
      val tmpFile = File(updatesDir, "SmartHomeVoiceAI-update-v${release.versionCode}.apk.tmp")
      if (tmpFile.exists()) tmpFile.delete()

      val conn = (URL(release.apkUrl).openConnection() as HttpURLConnection).apply {
        requestMethod = "GET"
        connectTimeout = 8000
        readTimeout = 30000
        instanceFollowRedirects = true
      }
      val digest = MessageDigest.getInstance("SHA-256")
      try {
        val code = conn.responseCode
        if (code !in 200..299) {
          return@withContext ApkInstallResult.Error("Tải APK thất bại (HTTP $code).")
        }
        val total = if (conn.contentLengthLong > 0L) conn.contentLengthLong else release.sizeBytes
        var downloaded = 0L
        var lastPct = -1
        conn.inputStream.use { input ->
          FileOutputStream(tmpFile).use { output ->
            val buf = ByteArray(16 * 1024)
            while (true) {
              val read = input.read(buf)
              if (read <= 0) break
              output.write(buf, 0, read)
              digest.update(buf, 0, read)
              downloaded += read
              if (total > 0L) {
                val pct = ((downloaded * 100L) / total).toInt().coerceIn(0, 100)
                if (pct != lastPct) {
                  lastPct = pct
                  withContext(Dispatchers.Main) { onProgress(pct) }
                }
              }
            }
            output.flush()
          }
        }
      } finally {
        conn.disconnect()
      }

      if (release.sha256.isNotBlank()) {
        val actualSha = digest.digest().joinToString("") { "%02x".format(it) }
        if (!actualSha.equals(release.sha256, ignoreCase = true)) {
          tmpFile.delete()
          return@withContext ApkInstallResult.Error("Tệp APK tải về không khớp mã kiểm tra SHA-256.")
        }
      }

      if (outFile.exists()) outFile.delete()
      if (!tmpFile.renameTo(outFile)) {
        tmpFile.copyTo(outFile, overwrite = true)
        tmpFile.delete()
      }

      withContext(Dispatchers.Main) {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O && !context.packageManager.canRequestPackageInstalls()) {
          val settingsIntent = Intent(
            Settings.ACTION_MANAGE_UNKNOWN_APP_SOURCES,
            Uri.parse("package:${context.packageName}"),
          ).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
          context.startActivity(settingsIntent)
          ApkInstallResult.NeedsInstallPermission
        } else {
          val uri = FileProvider.getUriForFile(
            context,
            "${context.packageName}.fileprovider",
            outFile,
          )
          val installIntent = Intent(Intent.ACTION_VIEW).apply {
            setDataAndType(uri, "application/vnd.android.package-archive")
            addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
            addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
          }
          context.startActivity(installIntent)
          ApkInstallResult.LaunchedInstaller
        }
      }
    } catch (e: Exception) {
      ApkInstallResult.Error("Lỗi tải/cài cập nhật: ${e.message ?: "không xác định"}")
    }
  }
}
