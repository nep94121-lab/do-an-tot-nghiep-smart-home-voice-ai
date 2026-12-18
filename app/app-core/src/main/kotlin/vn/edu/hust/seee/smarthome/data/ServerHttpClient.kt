package vn.edu.hust.seee.smarthome.data

import java.io.BufferedReader
import java.io.InputStreamReader
import java.net.URLEncoder
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale
import java.util.concurrent.ConcurrentHashMap
import java.util.concurrent.TimeUnit
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.RequestBody.Companion.toRequestBody
import okhttp3.WebSocket
import okhttp3.WebSocketListener
import org.json.JSONObject

data class HttpApiResult(
  val statusCode: Int,
  val body: String,
  val baseUrl: String = "",
  val retryAfterSeconds: Int = 0,
) {
  val isSuccess: Boolean get() = statusCode in 200..299
  val isUnauthorized: Boolean get() = statusCode == 401
  val isRateLimited: Boolean get() = statusCode == 429

  fun jsonOrNull(): JSONObject? = try {
    if (body.isBlank()) null else JSONObject(body)
  } catch (_: Exception) {
    null
  }
}

class ServerHttpClient(
  private val allowLocalDebugFallback: Boolean = true,
) {
  companion object {
    const val DEFAULT_PRIMARY_BASE = "https://desktop-iavbgcd.tail3020d6.ts.net"
    const val FALLBACK_VERCEL_BASE = "https://do-an-tot-nghiep-smart-home-voice-a.vercel.app"
    const val LOCAL_LOOPBACK_BASE = "http://127.0.0.1:8088"
    const val EMULATOR_HOST_BASE = "http://10.0.2.2:8088"
    private val JSON_MEDIA_TYPE = "application/json; charset=utf-8".toMediaType()

    fun normalizeServerBaseUrl(raw: String): String {
      val trimmed = raw.trim().trimEnd('/')
      if (trimmed.isBlank()) return ""
      return if (trimmed.startsWith("http://", ignoreCase = true) ||
        trimmed.startsWith("https://", ignoreCase = true)
      ) {
        trimmed
      } else {
        "https://$trimmed"
      }
    }

    fun toWebSocketUrl(httpBase: String, endpointPath: String): String {
      val cleanBase = httpBase.trimEnd('/')
      val wsBase = when {
        cleanBase.startsWith("https://", ignoreCase = true) ->
          "wss://" + cleanBase.substring(8)
        cleanBase.startsWith("http://", ignoreCase = true) ->
          "ws://" + cleanBase.substring(7)
        else -> "wss://$cleanBase"
      }
      return "$wsBase$endpointPath"
    }
  }

  @Volatile
  var activeWorkingBase: String = ""
    private set

  @Volatile
  var customServerBase: String = ""

  @Volatile
  var activeSessionToken: String = ""

  @Volatile
  var onSyncSuccess: ((String) -> Unit)? = null

  @Volatile
  var onUnauthorized: (() -> Unit)? = null

  val sessionCookies = ConcurrentHashMap<String, String>()

  private val httpsClient: OkHttpClient = OkHttpClient.Builder()
    .connectTimeout(8, TimeUnit.SECONDS)
    .readTimeout(20, TimeUnit.SECONDS)
    .writeTimeout(15, TimeUnit.SECONDS)
    .pingInterval(20, TimeUnit.SECONDS)
    .retryOnConnectionFailure(true)
    .build()

  private val localProbeClient: OkHttpClient = httpsClient.newBuilder()
    .connectTimeout(900, TimeUnit.MILLISECONDS)
    .readTimeout(15, TimeUnit.SECONDS)
    .build()

  private val streamingClient: OkHttpClient = httpsClient.newBuilder()
    .readTimeout(60, TimeUnit.SECONDS)
    .build()

  fun updateCustomServerBase(rawUrl: String) {
    val normalized = normalizeServerBaseUrl(rawUrl)
    if (normalized != customServerBase) {
      customServerBase = normalized
      activeWorkingBase = ""
    }
  }

  fun clearSession() {
    activeSessionToken = ""
    sessionCookies.clear()
  }

  fun invalidateWorkingBase() {
    activeWorkingBase = ""
  }

  fun candidateBases(): List<String> {
    val list = LinkedHashSet<String>()
    val custom = normalizeServerBaseUrl(customServerBase)
    val working = normalizeServerBaseUrl(activeWorkingBase)
    if (custom.isNotBlank()) list.add(custom)
    if (working.isNotBlank()) list.add(working)
    list.add(DEFAULT_PRIMARY_BASE)
    if (allowLocalDebugFallback) {
      list.add(EMULATOR_HOST_BASE)
      list.add(LOCAL_LOOPBACK_BASE)
    }
    list.add(FALLBACK_VERCEL_BASE)
    return list.toList()
  }

  private fun clientForBase(base: String): OkHttpClient {
    val isLocalProbe = (base == LOCAL_LOOPBACK_BASE || base == EMULATOR_HOST_BASE) &&
      base != customServerBase &&
      base != activeWorkingBase
    return if (isLocalProbe) localProbeClient else httpsClient
  }

  fun buildCookieHeader(): String {
    val merged = LinkedHashMap<String, String>()
    merged.putAll(sessionCookies)
    val tok = activeSessionToken
    if (tok.isNotBlank()) {
      merged.putIfAbsent("sh_session_token", tok)
      merged.putIfAbsent("session_token", tok)
    }
    if (merged.isEmpty()) return ""
    return merged.entries.joinToString("; ") { "${it.key}=${it.value}" }
  }

  private fun captureCookies(headers: okhttp3.Headers) {
    for (rawCookie in headers.values("Set-Cookie")) {
      val pair = rawCookie.substringBefore(";").trim()
      val eqIdx = pair.indexOf('=')
      if (eqIdx > 0) {
        val cName = pair.substring(0, eqIdx).trim()
        val cVal = pair.substring(eqIdx + 1).trim()
        if (cVal.isBlank() || rawCookie.contains("Max-Age=0", ignoreCase = true)) {
          sessionCookies.remove(cName)
        } else {
          sessionCookies[cName] = cVal
        }
      }
    }
  }

  private fun applyAuthHeaders(builder: Request.Builder) {
    builder.header("Accept", "application/json")
    val tok = activeSessionToken
    if (tok.isNotBlank()) {
      builder.header("X-Session-Token", tok)
      builder.header("Authorization", "Bearer $tok")
    }
    val cookieHeader = buildCookieHeader()
    if (cookieHeader.isNotBlank()) {
      builder.header("Cookie", cookieHeader)
    }
  }

  private fun isAuthCredentialEndpoint(endpoint: String): Boolean {
    return endpoint.startsWith("/api/auth3/layer1_login") ||
      endpoint.startsWith("/api/auth3/layer2_verify_otp") ||
      endpoint.startsWith("/api/auth3/layer2_send_otp") ||
      endpoint.startsWith("/api/auth3/register_or_set_password") ||
      endpoint.startsWith("/api/auth3/forgot_password") ||
      endpoint.startsWith("/api/guest/redeem")
  }

  suspend fun request(
    endpoint: String,
    method: String = "GET",
    jsonBody: String? = null,
    triggerUnauthorizedLogout: Boolean = true,
  ): HttpApiResult? = withContext(Dispatchers.IO) {
    val hadSessionToken = activeSessionToken.isNotBlank()
    val bases = candidateBases()
    for (base in bases) {
      try {
        val reqBuilder = Request.Builder().url("$base$endpoint")
        applyAuthHeaders(reqBuilder)
        val upperMethod = method.uppercase(Locale.ROOT)
        when (upperMethod) {
          "GET", "HEAD" -> reqBuilder.method(upperMethod, null)
          "DELETE" -> reqBuilder.delete(jsonBody?.toRequestBody(JSON_MEDIA_TYPE))
          else -> reqBuilder.method(upperMethod, (jsonBody ?: "{}").toRequestBody(JSON_MEDIA_TYPE))
        }
        clientForBase(base).newCall(reqBuilder.build()).execute().use { resp ->
          captureCookies(resp.headers)
          val code = resp.code
          val rawBody = resp.body?.string().orEmpty()
          if (code in 200..299 || code in 400..499 || code == 503) {
            activeWorkingBase = base
            val nowStr = SimpleDateFormat("HH:mm:ss", Locale.getDefault()).format(Date())
            onSyncSuccess?.invoke(nowStr)
            val retryHdr = resp.header("Retry-After")?.trim()?.toIntOrNull() ?: 0
            val jsonRetry = try {
              if (rawBody.startsWith("{")) JSONObject(rawBody).optInt("retry_after_seconds", 0) else 0
            } catch (_: Exception) {
              0
            }
            val effectiveRetry = maxOf(retryHdr, jsonRetry)
            if (code == 401 && hadSessionToken && triggerUnauthorizedLogout && !isAuthCredentialEndpoint(endpoint)) {
              onUnauthorized?.invoke()
            }
            val normalizedBody = if (rawBody.isNotBlank()) {
              rawBody
            } else if (code in 200..299) {
              "{}"
            } else {
              "{\"ok\":false,\"error\":\"Yêu cầu bị từ chối (HTTP $code).\"}"
            }
            return@withContext HttpApiResult(
              statusCode = code,
              body = normalizedBody,
              baseUrl = base,
              retryAfterSeconds = effectiveRetry,
            )
          }
        }
      } catch (_: Exception) {
        if (base == activeWorkingBase) {
          activeWorkingBase = ""
        }
      }
    }
    null
  }

  suspend fun streamNdjsonPost(
    endpoint: String,
    jsonBody: String,
    onLine: suspend (String) -> Unit,
  ): HttpApiResult? = withContext(Dispatchers.IO) {
    val hadSessionToken = activeSessionToken.isNotBlank()
    for (base in candidateBases()) {
      try {
        val reqBuilder = Request.Builder()
          .url("$base$endpoint")
          .post(jsonBody.toRequestBody(JSON_MEDIA_TYPE))
        applyAuthHeaders(reqBuilder)
        reqBuilder.header("Accept", "application/x-ndjson, application/json")
        streamingClient.newCall(reqBuilder.build()).execute().use { resp ->
          captureCookies(resp.headers)
          val code = resp.code
          if (code == 401 && hadSessionToken) {
            onUnauthorized?.invoke()
          }
          if (code in 200..299) {
            activeWorkingBase = base
            val bodyStream = resp.body?.byteStream()
            if (bodyStream != null) {
              BufferedReader(InputStreamReader(bodyStream, Charsets.UTF_8)).use { reader ->
                var line: String? = null
                while (reader.readLine().also { line = it } != null) {
                  val trimmed = line?.trim().orEmpty()
                  if (trimmed.isNotEmpty()) {
                    onLine(trimmed)
                  }
                }
              }
            }
            return@withContext HttpApiResult(statusCode = code, body = "{\"ok\":true}", baseUrl = base)
          }
          if (code in 400..499 || code == 503) {
            activeWorkingBase = base
            val errBody = resp.body?.string().orEmpty()
            return@withContext HttpApiResult(
              statusCode = code,
              body = errBody.ifBlank { "{\"ok\":false,\"error\":\"HTTP $code\"}" },
              baseUrl = base,
            )
          }
        }
      } catch (_: Exception) {
        if (base == activeWorkingBase) {
          activeWorkingBase = ""
        }
      }
    }
    null
  }

  fun openWebSocket(
    baseHttpUrl: String,
    ticket: String,
    listener: WebSocketListener,
  ): WebSocket {
    val path = if (ticket.isNotBlank()) {
      "/ws?ticket=${URLEncoder.encode(ticket, "UTF-8")}"
    } else {
      "/ws"
    }
    val wsUrl = toWebSocketUrl(baseHttpUrl, path)
    val reqBuilder = Request.Builder().url(wsUrl)
    val tok = activeSessionToken
    if (tok.isNotBlank()) {
      reqBuilder.header("X-Session-Token", tok)
      reqBuilder.header("Authorization", "Bearer $tok")
    }
    val cookieHeader = buildCookieHeader()
    if (cookieHeader.isNotBlank()) {
      reqBuilder.header("Cookie", cookieHeader)
    }
    return streamingClient.newWebSocket(reqBuilder.build(), listener)
  }

  suspend fun runSseOnce(
    base: String,
    ticket: String,
    isStillActive: () -> Boolean,
    onJsonEvent: suspend (String) -> Unit,
  ): Int = withContext(Dispatchers.IO) {
    val path = if (ticket.isNotBlank()) {
      "/api/events?ticket=${URLEncoder.encode(ticket, "UTF-8")}"
    } else {
      "/api/events"
    }
    val reqBuilder = Request.Builder().url("$base$path")
    applyAuthHeaders(reqBuilder)
    reqBuilder.header("Accept", "text/event-stream")
    val sseClient = httpsClient.newBuilder()
      .readTimeout(40, TimeUnit.SECONDS)
      .build()
    try {
      sseClient.newCall(reqBuilder.build()).execute().use { resp ->
        captureCookies(resp.headers)
        val code = resp.code
        if (code == 401) {
          onUnauthorized?.invoke()
          return@withContext 401
        }
        if (code != 200) {
          return@withContext code
        }
        activeWorkingBase = base
        val stream = resp.body?.byteStream() ?: return@withContext 200
        BufferedReader(InputStreamReader(stream, Charsets.UTF_8)).use { reader ->
          var line: String? = null
          while (isStillActive() && reader.readLine().also { line = it } != null) {
            val trimmed = line?.trim().orEmpty()
            if (trimmed.startsWith("data:")) {
              val payloadJson = trimmed.removePrefix("data:").trim()
              if (payloadJson.startsWith("{")) {
                onJsonEvent(payloadJson)
              }
            }
          }
        }
        return@withContext 200
      }
    } catch (_: Exception) {
      return@withContext 0
    }
  }
}
