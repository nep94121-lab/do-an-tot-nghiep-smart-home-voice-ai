package vn.edu.hust.seee.smarthome.ui.main.components

import android.annotation.SuppressLint
import android.net.Uri
import android.view.ViewGroup
import android.webkit.WebChromeClient
import android.webkit.WebSettings
import android.webkit.WebView
import android.webkit.WebViewClient
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.foundation.shape.RoundedCornerShape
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
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.compose.ui.viewinterop.AndroidView
import androidx.compose.ui.window.Dialog
import androidx.compose.ui.window.DialogProperties

@SuppressLint("SetJavaScriptEnabled")
@Composable
fun House3dViewerDialog(
  serverBaseUrl: String,
  sessionToken: String,
  accentCyan: Color,
  cardBg: Color,
  cardBorder: Color,
  textPrimary: Color,
  textSecondary: Color,
  onDismiss: () -> Unit,
) {
  val viewerUrl = remember(serverBaseUrl, sessionToken) {
    val cleanBase = serverBaseUrl.trim().trimEnd('/')
    val uriBuilder = Uri.parse("$cleanBase/view3d").buildUpon()
    if (sessionToken.isNotBlank()) {
      uriBuilder.appendQueryParameter("token", sessionToken)
    }
    uriBuilder.build().toString()
  }

  var loadError by remember { mutableStateOf("") }
  var webViewRef by remember { mutableStateOf<WebView?>(null) }

  DisposableEffect(Unit) {
    onDispose {
      webViewRef?.let { wv ->
        try {
          wv.loadUrl("about:blank")
          wv.stopLoading()
          wv.destroy()
        } catch (_: Exception) {}
      }
      webViewRef = null
    }
  }

  Dialog(
    onDismissRequest = onDismiss,
    properties = DialogProperties(usePlatformDefaultWidth = false),
  ) {
    Column(
      modifier = Modifier
        .fillMaxSize()
        .background(cardBg)
        .statusBarsPadding(),
    ) {
      Row(
        modifier = Modifier
          .fillMaxWidth()
          .background(cardBg)
          .padding(horizontal = 14.dp, vertical = 10.dp),
        horizontalArrangement = Arrangement.SpaceBetween,
        verticalAlignment = Alignment.CenterVertically,
      ) {
        Column(verticalArrangement = Arrangement.spacedBy(1.dp)) {
          Text(
            text = "Mô hình nhà 3D",
            color = textPrimary,
            fontSize = 16.sp,
            fontWeight = FontWeight.SemiBold,
          )
          Text(
            text = "Đồng bộ trực tuyến · Xoay & chạm thiết bị",
            color = textSecondary,
            fontSize = 11.sp,
          )
        }
        Box(
          modifier = Modifier
            .clip(RoundedCornerShape(999.dp))
            .background(Color(0xFFE6F3F2))
            .border(1.dp, accentCyan.copy(alpha = 0.4f), RoundedCornerShape(999.dp))
            .clickable { onDismiss() }
            .padding(horizontal = 14.dp, vertical = 6.dp),
        ) {
          Text(
            text = "Đóng",
            color = accentCyan,
            fontSize = 12.sp,
            fontWeight = FontWeight.SemiBold,
          )
        }
      }

      Box(modifier = Modifier.fillMaxWidth().background(cardBorder).padding(top = 1.dp))

      Box(modifier = Modifier.fillMaxSize()) {
        AndroidView(
          modifier = Modifier.fillMaxSize(),
          factory = { ctx ->
            WebView(ctx).apply {
              layoutParams = ViewGroup.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT,
                ViewGroup.LayoutParams.MATCH_PARENT,
              )
              settings.javaScriptEnabled = true
              settings.domStorageEnabled = true
              settings.useWideViewPort = true
              settings.loadWithOverviewMode = true
              settings.builtInZoomControls = false
              settings.displayZoomControls = false
              settings.cacheMode = WebSettings.LOAD_DEFAULT
              settings.mixedContentMode = WebSettings.MIXED_CONTENT_COMPATIBILITY_MODE
              webChromeClient = WebChromeClient()
              webViewClient = object : WebViewClient() {
                override fun onReceivedError(
                  view: WebView?,
                  errorCode: Int,
                  description: String?,
                  failingUrl: String?,
                ) {
                  if (failingUrl == viewerUrl) {
                    loadError = "Không tải được mô hình 3D: ${description ?: "kiểm tra mạng"}."
                  }
                }
              }
              webViewRef = this
              loadUrl(viewerUrl)
            }
          },
          update = { wv ->
            webViewRef = wv
          },
        )

        if (loadError.isNotBlank()) {
          Box(
            modifier = Modifier
              .fillMaxSize()
              .background(Color(0xFFF5F7F7))
              .padding(24.dp),
            contentAlignment = Alignment.Center,
          ) {
            Column(
              horizontalAlignment = Alignment.CenterHorizontally,
              verticalArrangement = Arrangement.spacedBy(10.dp),
            ) {
              Text(
                text = loadError,
                color = Color(0xFFB42318),
                fontSize = 13.sp,
                fontWeight = FontWeight.Medium,
              )
              Box(
                modifier = Modifier
                  .clip(RoundedCornerShape(10.dp))
                  .background(accentCyan)
                  .clickable {
                    loadError = ""
                    webViewRef?.loadUrl(viewerUrl)
                  }
                  .padding(horizontal = 16.dp, vertical = 10.dp),
              ) {
                Text("Thử tải lại", color = Color.White, fontSize = 13.sp, fontWeight = FontWeight.Medium)
              }
            }
          }
        }
      }
    }
  }
}
