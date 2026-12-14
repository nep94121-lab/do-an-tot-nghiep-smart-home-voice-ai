package vn.edu.hust.seee.smarthome.ui.main.screens

import android.annotation.SuppressLint
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.net.Uri
import android.webkit.CookieManager
import android.webkit.WebResourceError
import android.webkit.WebResourceRequest
import android.webkit.WebSettings
import android.webkit.WebView
import android.webkit.WebViewClient
import androidx.compose.foundation.Image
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
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateListOf
import androidx.compose.runtime.mutableStateMapOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.compose.ui.viewinterop.AndroidView
import androidx.compose.ui.window.Dialog
import androidx.compose.ui.window.DialogProperties
import java.net.HttpURLConnection
import java.net.URL
import java.util.Locale
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import vn.edu.hust.seee.smarthome.data.storage.SessionPreferences
import vn.edu.hust.seee.smarthome.theme.V1Accent
import vn.edu.hust.seee.smarthome.theme.V1AccentSoft
import vn.edu.hust.seee.smarthome.theme.V1Card
import vn.edu.hust.seee.smarthome.theme.V1Ink
import vn.edu.hust.seee.smarthome.theme.V1Line
import vn.edu.hust.seee.smarthome.theme.V1Muted
import vn.edu.hust.seee.smarthome.theme.V1Page
import vn.edu.hust.seee.smarthome.theme.V1Red
import vn.edu.hust.seee.smarthome.ui.main.LineIcon
import vn.edu.hust.seee.smarthome.ui.main.LocalSmartHomeViewModel
import vn.edu.hust.seee.smarthome.ui.main.SmartHomeAppState
import vn.edu.hust.seee.smarthome.ui.main.models.ManualV7Page

enum class DocViewerKind(
  val title: String,
  val subtitle: String,
  val path: String,
) {
  MANUAL_V7(
    title = "Hướng dẫn lắp 3D v7",
    subtitle = "Sách hướng dẫn lắp mô hình Smart Home (56 trang)",
    path = "/huong-dan-lap",
  ),
  GUEST_GUIDE(
    title = "Hướng dẫn Khách",
    subtitle = "Cách sử dụng đèn, giọng nói và quét mã QR mời",
    path = "/guest_guide",
  ),
  WOKWI(
    title = "Mô phỏng Wokwi & Sơ đồ chân",
    subtitle = "Sơ đồ chân ESP8266 NodeMCU & mô phỏng phần cứng",
    path = "/wokwi",
  ),
}

@Composable
fun WebDocViewerDialog(
  kind: DocViewerKind,
  onDismiss: () -> Unit,
) {
  val context = LocalContext.current
  val vm = LocalSmartHomeViewModel.current
  val appState by vm?.appState?.collectAsState() ?: remember { mutableStateOf(SmartHomeAppState()) }
  val baseUrl = appState.activeBaseUrl.trimEnd('/').ifBlank { "http://127.0.0.1:8088" }
  val sessionPrefs = remember(context) { SessionPreferences(context) }
  val sessionToken = remember(kind, appState.isAuthenticated, appState.selectedTier) {
    sessionPrefs.getSessionToken()
  }
  val cookiesMap = remember(kind, appState.isAuthenticated, appState.selectedTier) {
    sessionPrefs.getCookiesMap()
  }
  val isWokwiDenied = kind == DocViewerKind.WOKWI && (!appState.isAuthenticated || appState.selectedTier !in 1..2)
  var useWebFallbackForManual by remember(kind) { mutableStateOf(false) }

  LaunchedEffect(kind, vm) {
    if (kind == DocViewerKind.MANUAL_V7) {
      vm?.fetchManualV7Manifest()
    }
  }

  Dialog(
    onDismissRequest = onDismiss,
    properties = DialogProperties(
      usePlatformDefaultWidth = false,
      dismissOnBackPress = true,
      dismissOnClickOutside = false,
    ),
  ) {
    Column(
      modifier = Modifier
        .fillMaxSize()
        .background(V1Page),
    ) {
      // Top header bar
      Row(
        modifier = Modifier
          .fillMaxWidth()
          .background(V1Card)
          .padding(horizontal = 12.dp, vertical = 10.dp),
        horizontalArrangement = Arrangement.SpaceBetween,
        verticalAlignment = Alignment.CenterVertically,
      ) {
        Row(
          modifier = Modifier.weight(1f),
          verticalAlignment = Alignment.CenterVertically,
          horizontalArrangement = Arrangement.spacedBy(8.dp),
        ) {
          Box(
            modifier = Modifier
              .size(40.dp)
              .clip(RoundedCornerShape(10.dp))
              .background(V1Page)
              .border(1.dp, V1Line, RoundedCornerShape(10.dp))
              .clickable { onDismiss() },
            contentAlignment = Alignment.Center,
          ) {
            LineIcon("chevron_left", V1Ink, 18)
          }
          Column(modifier = Modifier.weight(1f)) {
            Text(
              text = kind.title,
              color = V1Ink,
              fontSize = 16.sp,
              fontWeight = FontWeight.SemiBold,
              maxLines = 1,
              overflow = TextOverflow.Ellipsis,
            )
            Text(
              text = "$baseUrl${kind.path}",
              color = V1Muted,
              fontSize = 11.sp,
              maxLines = 1,
              overflow = TextOverflow.Ellipsis,
            )
          }
        }

        if (kind == DocViewerKind.MANUAL_V7) {
          Box(
            modifier = Modifier
              .clip(RoundedCornerShape(8.dp))
              .background(V1AccentSoft)
              .border(1.dp, V1Accent, RoundedCornerShape(8.dp))
              .clickable { useWebFallbackForManual = !useWebFallbackForManual }
              .padding(horizontal = 10.dp, vertical = 6.dp),
          ) {
            Text(
              text = if (useWebFallbackForManual) "Xem ảnh 56 trang" else "Mở Web",
              color = V1Accent,
              fontSize = 11.sp,
              fontWeight = FontWeight.SemiBold,
            )
          }
        }
      }

      Box(modifier = Modifier.fillMaxWidth().height(1.dp).background(V1Line))

      if (isWokwiDenied) {
        Box(
          modifier = Modifier
            .weight(1f)
            .fillMaxWidth()
            .padding(20.dp),
          contentAlignment = Alignment.Center,
        ) {
          Column(
            modifier = Modifier
              .fillMaxWidth()
              .clip(RoundedCornerShape(14.dp))
              .background(V1Card)
              .border(1.dp, V1Red, RoundedCornerShape(14.dp))
              .padding(16.dp),
            horizontalAlignment = Alignment.CenterHorizontally,
            verticalArrangement = Arrangement.spacedBy(8.dp),
          ) {
            Text(
              text = "Không có quyền truy cập Wokwi",
              color = V1Red,
              fontSize = 15.sp,
              fontWeight = FontWeight.SemiBold,
            )
            Text(
              text = "Mô phỏng phần cứng & sơ đồ chân chỉ khả dụng cho Chủ nhà (Cấp 1) và Gia đình (Cấp 2).",
              color = V1Muted,
              fontSize = 13.sp,
              textAlign = TextAlign.Center,
            )
          }
        }
      } else if (kind == DocViewerKind.MANUAL_V7 && !useWebFallbackForManual) {
        ManualV7PagerContent(
          baseUrl = baseUrl,
          manifest = appState.manualV7Manifest,
          onOpenWebView = { useWebFallbackForManual = true },
          modifier = Modifier.weight(1f).fillMaxWidth(),
        )
      } else {
        WebDocWebViewContent(
          baseUrl = baseUrl,
          targetUrl = "$baseUrl${kind.path}",
          sessionToken = sessionToken,
          cookiesMap = cookiesMap,
          modifier = Modifier.weight(1f).fillMaxWidth(),
        )
      }
    }
  }
}

@Composable
private fun ManualV7PagerContent(
  baseUrl: String,
  manifest: vn.edu.hust.seee.smarthome.ui.main.models.ManualV7Manifest?,
  onOpenWebView: () -> Unit,
  modifier: Modifier = Modifier,
) {
  val totalPages = manifest?.totalPages?.coerceAtLeast(1) ?: 56
  val pages = remember(manifest, totalPages) {
    val fromManifest = manifest?.pages.orEmpty()
    if (fromManifest.isNotEmpty()) {
      fromManifest
    } else {
      (1..totalPages).map { p ->
        val fname = String.format(Locale.ROOT, "page_%02d.webp", p)
        ManualV7Page(
          pageNumber = p,
          filename = fname,
          title = "Trang $p",
          imagePath = "/manual-v7/pages/$fname",
        )
      }
    }
  }

  var pageIndex by remember(pages.size) { mutableIntStateOf(0) }
  val safeIdx = pageIndex.coerceIn(0, (pages.size - 1).coerceAtLeast(0))
  val currentPage = pages[safeIdx]
  val imageUrl = remember(baseUrl, currentPage) {
    if (currentPage.imagePath.startsWith("http://") || currentPage.imagePath.startsWith("https://")) {
      currentPage.imagePath
    } else {
      val path = if (currentPage.imagePath.startsWith("/")) currentPage.imagePath else "/${currentPage.imagePath}"
      "$baseUrl$path"
    }
  }

  val bitmapCache = remember { mutableStateMapOf<String, Bitmap>() }
  val bitmapOrder = remember { mutableStateListOf<String>() }
  var isLoading by remember { mutableStateOf(false) }
  var loadError by remember { mutableStateOf("") }
  val currentBitmap = bitmapCache[imageUrl]

  LaunchedEffect(imageUrl) {
    if (bitmapCache[imageUrl] != null) {
      bitmapOrder.remove(imageUrl)
      bitmapOrder.add(imageUrl)
      isLoading = false
      loadError = ""
      return@LaunchedEffect
    }
    isLoading = true
    loadError = ""
    val fetched = withContext(Dispatchers.IO) {
      fetchBitmapFromUrl(imageUrl)
    }
    if (fetched != null) {
      if (!bitmapCache.containsKey(imageUrl)) {
        while (bitmapCache.size >= 8 && bitmapOrder.isNotEmpty()) {
          val oldestKey = bitmapOrder.removeAt(0)
          bitmapCache.remove(oldestKey)
        }
        while (bitmapCache.size >= 8) {
          val fallbackKey = bitmapCache.keys.firstOrNull() ?: break
          bitmapCache.remove(fallbackKey)
        }
      } else {
        bitmapOrder.remove(imageUrl)
      }
      bitmapCache[imageUrl] = fetched
      bitmapOrder.add(imageUrl)
      loadError = ""
    } else {
      loadError = "Không tải được trang ${currentPage.pageNumber} từ máy chủ."
    }
    isLoading = false
  }

  Column(
    modifier = modifier.padding(12.dp),
    verticalArrangement = Arrangement.spacedBy(10.dp),
  ) {
    // Metadata & page counter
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
      Column(modifier = Modifier.weight(1f)) {
        Text(
          text = currentPage.title.ifBlank { "Trang ${currentPage.pageNumber}" },
          color = V1Ink,
          fontSize = 14.sp,
          fontWeight = FontWeight.SemiBold,
          maxLines = 1,
          overflow = TextOverflow.Ellipsis,
        )
        if (currentPage.caption.isNotBlank()) {
          Text(
            text = currentPage.caption,
            color = V1Muted,
            fontSize = 11.sp,
            maxLines = 2,
            overflow = TextOverflow.Ellipsis,
          )
        }
      }
      Text(
        text = "${currentPage.pageNumber}/${pages.size}",
        color = V1Accent,
        fontSize = 14.sp,
        fontWeight = FontWeight.Bold,
      )
    }

    // Main image area
    Box(
      modifier = Modifier
        .weight(1f)
        .fillMaxWidth()
        .clip(RoundedCornerShape(14.dp))
        .background(V1Card)
        .border(1.dp, V1Line, RoundedCornerShape(14.dp))
        .padding(8.dp),
      contentAlignment = Alignment.Center,
    ) {
      when {
        currentBitmap != null -> {
          Column(
            modifier = Modifier
              .fillMaxSize()
              .verticalScroll(rememberScrollState()),
            horizontalAlignment = Alignment.CenterHorizontally,
            verticalArrangement = Arrangement.Center,
          ) {
            Image(
              bitmap = currentBitmap.asImageBitmap(),
              contentDescription = "Hướng dẫn lắp 3D trang ${currentPage.pageNumber}",
              contentScale = ContentScale.FillWidth,
              modifier = Modifier.fillMaxWidth(),
            )
          }
        }
        isLoading -> {
          Column(
            horizontalAlignment = Alignment.CenterHorizontally,
            verticalArrangement = Arrangement.spacedBy(10.dp),
          ) {
            CircularProgressIndicator(color = V1Accent, modifier = Modifier.size(32.dp))
            Text("Đang tải trang ${currentPage.pageNumber}...", color = V1Muted, fontSize = 12.sp)
          }
        }
        else -> {
          Column(
            horizontalAlignment = Alignment.CenterHorizontally,
            verticalArrangement = Arrangement.spacedBy(8.dp),
            modifier = Modifier.padding(16.dp),
          ) {
            Text(
              text = loadError.ifBlank { "Chưa tải được ảnh hướng dẫn." },
              color = V1Red,
              fontSize = 13.sp,
              textAlign = TextAlign.Center,
            )
            Button(
              onClick = onOpenWebView,
              colors = ButtonDefaults.buttonColors(containerColor = V1Accent, contentColor = Color.White),
              shape = RoundedCornerShape(10.dp),
            ) {
              Text("Mở bản Web (/huong-dan-lap)", fontSize = 12.sp)
            }
          }
        }
      }
    }

    // Quick jump presets
    Row(
      modifier = Modifier.fillMaxWidth(),
      horizontalArrangement = Arrangement.spacedBy(6.dp),
    ) {
      val milestones = listOf(1, 10, 20, 30, 45, pages.size).distinct().filter { it in 1..pages.size }
      milestones.forEach { targetPage ->
        val selected = currentPage.pageNumber == targetPage
        Box(
          modifier = Modifier
            .weight(1f)
            .height(32.dp)
            .clip(RoundedCornerShape(8.dp))
            .background(if (selected) V1AccentSoft else V1Card)
            .border(1.dp, if (selected) V1Accent else V1Line, RoundedCornerShape(8.dp))
            .clickable { pageIndex = (targetPage - 1).coerceIn(0, pages.size - 1) },
          contentAlignment = Alignment.Center,
        ) {
          Text(
            text = "Tr.$targetPage",
            color = if (selected) V1Accent else V1Muted,
            fontSize = 11.sp,
            fontWeight = FontWeight.Medium,
          )
        }
      }
    }

    // Prev / Next controls
    Row(
      modifier = Modifier.fillMaxWidth(),
      horizontalArrangement = Arrangement.spacedBy(10.dp),
    ) {
      Button(
        onClick = { if (safeIdx > 0) pageIndex = safeIdx - 1 },
        enabled = safeIdx > 0,
        colors = ButtonDefaults.buttonColors(containerColor = V1Card, contentColor = V1Ink),
        shape = RoundedCornerShape(10.dp),
        modifier = Modifier
          .weight(1f)
          .height(44.dp)
          .border(1.dp, V1Line, RoundedCornerShape(10.dp)),
      ) {
        Text("Trang trước", fontSize = 13.sp, fontWeight = FontWeight.Medium)
      }
      Button(
        onClick = { if (safeIdx < pages.size - 1) pageIndex = safeIdx + 1 },
        enabled = safeIdx < pages.size - 1,
        colors = ButtonDefaults.buttonColors(containerColor = V1Accent, contentColor = Color.White),
        shape = RoundedCornerShape(10.dp),
        modifier = Modifier
          .weight(1f)
          .height(44.dp),
      ) {
        Text("Trang sau", fontSize = 13.sp, fontWeight = FontWeight.Medium)
      }
    }
  }
}

@SuppressLint("SetJavaScriptEnabled")
@Composable
private fun WebDocWebViewContent(
  baseUrl: String,
  targetUrl: String,
  sessionToken: String,
  cookiesMap: Map<String, String>,
  modifier: Modifier = Modifier,
) {
  var isLoading by remember(targetUrl) { mutableStateOf(true) }
  var errorText by remember(targetUrl) { mutableStateOf("") }
  var loadedTargetUrl by remember { mutableStateOf("") }
  val authHeaders = remember(sessionToken) {
    if (sessionToken.isNotBlank()) mapOf("X-Session-Token" to sessionToken) else emptyMap()
  }
  val baseUri = remember(baseUrl) { runCatching { Uri.parse(baseUrl) }.getOrNull() }

  Box(modifier = modifier.fillMaxSize()) {
    AndroidView(
      modifier = Modifier.fillMaxSize(),
      factory = { ctx ->
        WebView(ctx).apply {
          settings.javaScriptEnabled = true
          settings.domStorageEnabled = true
          settings.loadWithOverviewMode = true
          settings.useWideViewPort = true
          settings.builtInZoomControls = true
          settings.displayZoomControls = false
          settings.mixedContentMode = WebSettings.MIXED_CONTENT_COMPATIBILITY_MODE
          syncSessionCookies(this, baseUrl, sessionToken, cookiesMap)
          webViewClient = object : WebViewClient() {
            override fun shouldOverrideUrlLoading(
              view: WebView?,
              request: WebResourceRequest?,
            ): Boolean {
              val reqUri = request?.url ?: return false
              val sameOrigin = baseUri != null &&
                reqUri.scheme.equals(baseUri.scheme, ignoreCase = true) &&
                reqUri.host.equals(baseUri.host, ignoreCase = true) &&
                reqUri.port == baseUri.port
              if (sameOrigin && !request.isRedirect && authHeaders.isNotEmpty()) {
                syncSessionCookies(view, baseUrl, sessionToken, cookiesMap)
                view?.loadUrl(reqUri.toString(), authHeaders)
                return true
              }
              return false
            }

            override fun onPageFinished(view: WebView?, url: String?) {
              isLoading = false
            }

            override fun onReceivedError(
              view: WebView?,
              request: WebResourceRequest?,
              error: WebResourceError?,
            ) {
              if (request?.isForMainFrame == true) {
                isLoading = false
                errorText = "Không tải được trang web ($targetUrl)."
              }
            }
          }
          loadedTargetUrl = targetUrl
          loadUrl(targetUrl, authHeaders)
        }
      },
      update = { webView ->
        if (loadedTargetUrl != targetUrl) {
          isLoading = true
          errorText = ""
          loadedTargetUrl = targetUrl
          syncSessionCookies(webView, baseUrl, sessionToken, cookiesMap)
          webView.loadUrl(targetUrl, authHeaders)
        }
      },
    )

    if (isLoading) {
      Box(
        modifier = Modifier
          .fillMaxSize()
          .background(V1Page.copy(alpha = 0.7f)),
        contentAlignment = Alignment.Center,
      ) {
        Column(horizontalAlignment = Alignment.CenterHorizontally, verticalArrangement = Arrangement.spacedBy(8.dp)) {
          CircularProgressIndicator(color = V1Accent, modifier = Modifier.size(32.dp))
          Text("Đang tải nội dung...", color = V1Ink, fontSize = 12.sp)
        }
      }
    }

    if (errorText.isNotBlank()) {
      Box(
        modifier = Modifier
          .align(Alignment.BottomCenter)
          .fillMaxWidth()
          .background(V1Card)
          .border(1.dp, V1Red)
          .padding(12.dp),
      ) {
        Text(text = errorText, color = V1Red, fontSize = 12.sp)
      }
    }
  }
}

private fun syncSessionCookies(
  webView: WebView?,
  baseUrl: String,
  sessionToken: String,
  cookiesMap: Map<String, String>,
) {
  val cookieManager = runCatching { CookieManager.getInstance() }.getOrNull() ?: return
  runCatching {
    cookieManager.setAcceptCookie(true)
    if (webView != null) {
      cookieManager.setAcceptThirdPartyCookies(webView, true)
    }
    if (sessionToken.isNotBlank()) {
      cookieManager.setCookie(baseUrl, "session_token=$sessionToken; Path=/")
      cookieManager.setCookie(baseUrl, "sh_session_token=$sessionToken; Path=/")
    }
    for ((k, v) in cookiesMap) {
      val key = k.trim()
      val value = v.trim()
      if (key.isNotEmpty() && value.isNotEmpty()) {
        cookieManager.setCookie(baseUrl, "$key=$value; Path=/")
      }
    }
    cookieManager.flush()
  }
}

private fun fetchBitmapFromUrl(rawUrl: String): Bitmap? {
  var conn: HttpURLConnection? = null
  return try {
    conn = (URL(rawUrl).openConnection() as HttpURLConnection).apply {
      connectTimeout = 5000
      readTimeout = 8000
      instanceFollowRedirects = true
    }
    if (conn.responseCode in 200..299) {
      conn.inputStream.use { input ->
        BitmapFactory.decodeStream(input)
      }
    } else {
      null
    }
  } catch (_: Exception) {
    null
  } finally {
    runCatching { conn?.disconnect() }
  }
}
