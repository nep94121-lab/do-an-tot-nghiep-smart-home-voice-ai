package vn.edu.hust.seee.smarthome.data.realtime

import java.io.BufferedInputStream
import java.io.BufferedReader
import java.io.ByteArrayOutputStream
import java.io.EOFException
import java.io.IOException
import java.io.InputStream
import java.io.InputStreamReader
import java.net.HttpURLConnection
import java.net.InetSocketAddress
import java.net.Socket
import java.net.SocketTimeoutException
import java.net.URI
import java.net.URL
import java.net.URLEncoder
import java.nio.charset.StandardCharsets
import java.security.MessageDigest
import java.security.SecureRandom
import java.util.Base64
import java.util.Locale
import java.util.concurrent.atomic.AtomicLong
import javax.net.ssl.HttpsURLConnection
import javax.net.ssl.SSLParameters
import javax.net.ssl.SSLSocket
import javax.net.ssl.SSLSocketFactory
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.delay
import kotlinx.coroutines.isActive
import kotlinx.coroutines.launch
import vn.edu.hust.seee.smarthome.ui.main.models.ParsedSnapshot
import vn.edu.hust.seee.smarthome.ui.main.models.SimpleJson
import vn.edu.hust.seee.smarthome.ui.main.models.bool
import vn.edu.hust.seee.smarthome.ui.main.models.obj
import vn.edu.hust.seee.smarthome.ui.main.models.parseSnapshotMap
import vn.edu.hust.seee.smarthome.ui.main.models.str

sealed interface RealtimeMessage {
  data class Snapshot(val snapshot: ParsedSnapshot, val source: String) : RealtimeMessage
  data class DeviceUpdated(val deviceId: String, val newState: String) : RealtimeMessage
  data class GeminiStatus(val connected: Boolean, val model: String) : RealtimeMessage
}

/**
 * Khách đồng bộ thời gian thực qua cả SSE (`/api/events?ticket=...`) và WebSocket RFC 6455 (`/ws?ticket=...`).
 * Tương thích `minSdk 26` (không phụ thuộc `java.net.http` hay thư viện Maven ngoài).
 * Hỗ trợ `stop()` / `disconnect()` ngắt socket tức thời khi đăng xuất hoặc gặp `401`.
 */
class RealtimeSyncClient(
  private val issueTicket: suspend () -> String?,
  private val resolveBaseUrls: () -> List<String>,
  private val getSessionToken: () -> String,
  private val getCookiesHeader: () -> String,
  private val onSnapshot: (snapshot: ParsedSnapshot, source: String) -> Unit,
  private val onDeviceUpdated: (deviceId: String, newState: String) -> Unit,
  private val onGeminiStatus: (connected: Boolean, model: String) -> Unit,
  private val onUnauthorized: () -> Unit,
  private val onStatusChanged: (sseConnected: Boolean, wsConnected: Boolean, baseUrl: String) -> Unit = { _, _, _ -> },
) {
  @Volatile
  private var isRunning: Boolean = false

  @Volatile
  private var sseConnected: Boolean = false

  @Volatile
  private var wsConnected: Boolean = false

  @Volatile
  private var activeBaseUrl: String = ""

  @Volatile
  private var activeSseConn: HttpURLConnection? = null

  @Volatile
  private var activeWsSocket: Socket? = null

  private var parentJob: Job? = null
  private val activeGeneration = AtomicLong(0L)
  private val disconnectScope = CoroutineScope(SupervisorJob() + Dispatchers.IO)
  private val random = SecureRandom()
  private val wsWriteLock = Any()

  fun start(scope: CoroutineScope) {
    stop()
    val gen = activeGeneration.incrementAndGet()
    isRunning = true
    parentJob = scope.launch(Dispatchers.IO) {
      val wsJob = launch { runWebSocketLoop(gen) }
      val sseJob = launch { runSseLoop(gen) }
      wsJob.join()
      sseJob.join()
    }
  }

  fun stop() {
    activeGeneration.incrementAndGet()
    isRunning = false
    sseConnected = false
    wsConnected = false
    val sse = activeSseConn
    activeSseConn = null
    val ws = activeWsSocket
    activeWsSocket = null
    if (sse != null || ws != null) {
      disconnectScope.launch {
        if (sse != null) runCatching { sse.disconnect() }
        if (ws != null) runCatching { ws.close() }
      }
    }
    parentJob?.cancel()
    parentJob = null
    notifyStatus()
  }

  fun disconnect() = stop()

  private fun notifyStatus() {
    onStatusChanged(sseConnected, wsConnected, activeBaseUrl)
  }

  private fun isGenerationActive(gen: Long): Boolean =
    isRunning && activeGeneration.get() == gen

  private suspend fun runSseLoop(gen: Long) {
    var backoffMs = 1000L
    while (isGenerationActive(gen) && kotlin.coroutines.coroutineContext.isActive) {
      val token = getSessionToken().trim()
      if (token.isEmpty()) {
        if (activeGeneration.get() == gen) {
          sseConnected = false
          notifyStatus()
        }
        break
      }

      val ticket = runCatching { issueTicket() }.getOrNull()
      if (!isGenerationActive(gen)) break

      val bases = resolveBaseUrls()
      var connectedAtLeastOnce = false
      var unauthorized = false

      for (base in bases) {
        if (!isGenerationActive(gen) || getSessionToken().isBlank()) break
        val cleanBase = base.trimEnd('/')
        val path = if (!ticket.isNullOrBlank()) {
          "/api/events?ticket=${URLEncoder.encode(ticket, "UTF-8")}"
        } else {
          "/api/events"
        }

        var conn: HttpURLConnection? = null
        try {
          conn = (URL("$cleanBase$path").openConnection() as HttpURLConnection).apply {
            requestMethod = "GET"
            connectTimeout = 5000
            readTimeout = 40000
            useCaches = false
            setRequestProperty("Accept", "text/event-stream")
            setRequestProperty("Cache-Control", "no-cache")
            if (token.isNotEmpty()) {
              setRequestProperty("X-Session-Token", token)
              setRequestProperty("Authorization", "Bearer $token")
            }
            val cookie = getCookiesHeader().trim()
            if (cookie.isNotEmpty()) {
              setRequestProperty("Cookie", cookie)
            }
          }
          if (!isGenerationActive(gen)) {
            runCatching { conn.disconnect() }
            break
          }
          activeSseConn = conn
          val code = conn.responseCode
          if (code == 401) {
            unauthorized = true
            break
          }
          if (code in 200..299) {
            connectedAtLeastOnce = true
            if (activeGeneration.get() == gen) {
              sseConnected = true
              activeBaseUrl = cleanBase
              backoffMs = 1000L
              notifyStatus()
            }

            BufferedReader(InputStreamReader(conn.inputStream, StandardCharsets.UTF_8)).use { reader ->
              var currentEvent = ""
              val dataBuf = StringBuilder()
              while (isGenerationActive(gen) && kotlin.coroutines.coroutineContext.isActive) {
                val line = reader.readLine() ?: break
                if (line.isEmpty()) {
                  if (dataBuf.isNotEmpty()) {
                    val payload = dataBuf.toString().trim()
                    dataBuf.setLength(0)
                    dispatchSseEvent(currentEvent, payload)
                  }
                  currentEvent = ""
                  continue
                }
                if (line.startsWith(":")) continue
                when {
                  line.startsWith("event:") -> {
                    currentEvent = line.removePrefix("event:").trim()
                  }
                  line.startsWith("retry:") -> {
                    val nextRetry = line.removePrefix("retry:").trim().toLongOrNull()
                    if (nextRetry != null && nextRetry in 250L..30_000L) {
                      backoffMs = nextRetry
                    }
                  }
                  line.startsWith("data:") -> {
                    val piece = line.removePrefix("data:").let {
                      if (it.startsWith(" ")) it.substring(1) else it
                    }
                    if (dataBuf.isNotEmpty()) dataBuf.append('\n')
                    dataBuf.append(piece)
                  }
                }
              }
            }
            break
          }
        } catch (ce: CancellationException) {
          throw ce
        } catch (_: Exception) {
          if (connectedAtLeastOnce) break
        } finally {
          if (activeSseConn === conn) {
            activeSseConn = null
          }
          runCatching { conn?.disconnect() }
          if (activeGeneration.get() == gen) {
            sseConnected = false
            notifyStatus()
          }
        }
      }

      if (unauthorized && activeGeneration.get() == gen) {
        isRunning = false
        onUnauthorized()
        break
      }

      if (!isGenerationActive(gen)) break
      delay(if (connectedAtLeastOnce) 500L else backoffMs)
      if (!connectedAtLeastOnce) {
        backoffMs = (backoffMs * 2L).coerceAtMost(15_000L)
      }
    }
  }

  private suspend fun runWebSocketLoop(gen: Long) {
    var backoffMs = 1000L
    while (isGenerationActive(gen) && kotlin.coroutines.coroutineContext.isActive) {
      val token = getSessionToken().trim()
      if (token.isEmpty()) {
        if (activeGeneration.get() == gen) {
          wsConnected = false
          notifyStatus()
        }
        break
      }

      val ticket = runCatching { issueTicket() }.getOrNull()
      if (!isGenerationActive(gen)) break
      if (ticket.isNullOrBlank()) {
        delay(backoffMs)
        backoffMs = (backoffMs * 2L).coerceAtMost(15_000L)
        continue
      }

      val rawBases = resolveBaseUrls()
      val bases = if (activeBaseUrl.isNotBlank() && activeBaseUrl in rawBases) {
        listOf(activeBaseUrl) + rawBases.filter { it != activeBaseUrl }
      } else {
        rawBases
      }
      var connectedAtLeastOnce = false
      var unauthorized = false

      for (base in bases) {
        if (!isGenerationActive(gen) || getSessionToken().isBlank()) break
        val cleanBase = base.trimEnd('/')
        var socket: Socket? = null
        var pingJob: Job? = null
        try {
          val uri = URI(cleanBase)
          val useSsl = uri.scheme.equals("https", ignoreCase = true) ||
            uri.scheme.equals("wss", ignoreCase = true)
          val host = uri.host ?: continue
          val port = if (uri.port > 0) uri.port else if (useSsl) 443 else 80
          val basePath = uri.path.orEmpty().trimEnd('/')
          val wsPath = "$basePath/ws?ticket=${URLEncoder.encode(ticket, "UTF-8")}"

          val rawSocket = Socket()
          rawSocket.connect(InetSocketAddress(host, port), 5000)
          rawSocket.soTimeout = 45000

          socket = if (useSsl) {
            val sslFactory = SSLSocketFactory.getDefault() as SSLSocketFactory
            val sslSocket = sslFactory.createSocket(rawSocket, host, port, true) as SSLSocket
            val params = sslSocket.sslParameters ?: SSLParameters()
            params.endpointIdentificationAlgorithm = "HTTPS"
            sslSocket.sslParameters = params
            sslSocket.startHandshake()
            if (!HttpsURLConnection.getDefaultHostnameVerifier().verify(host, sslSocket.session)) {
              runCatching { sslSocket.close() }
              throw IOException("SSL hostname verification failed for $host")
            }
            sslSocket
          } else {
            rawSocket
          }

          if (!isGenerationActive(gen)) {
            runCatching { socket.close() }
            break
          }
          activeWsSocket = socket
          val input = BufferedInputStream(socket.getInputStream())
          val output = socket.getOutputStream()

          val keyBytes = ByteArray(16)
          random.nextBytes(keyBytes)
          val wsKey = Base64.getEncoder().encodeToString(keyBytes)
          val hostHeader = if ((useSsl && port == 443) || (!useSsl && port == 80)) host else "$host:$port"

          val req = buildString {
            append("GET ").append(wsPath).append(" HTTP/1.1\r\n")
            append("Host: ").append(hostHeader).append("\r\n")
            append("Upgrade: websocket\r\n")
            append("Connection: Upgrade\r\n")
            append("Sec-WebSocket-Key: ").append(wsKey).append("\r\n")
            append("Sec-WebSocket-Version: 13\r\n")
            if (token.isNotEmpty()) {
              append("X-Session-Token: ").append(token).append("\r\n")
            }
            val cookie = getCookiesHeader().trim()
            if (cookie.isNotEmpty()) {
              append("Cookie: ").append(cookie).append("\r\n")
            }
            append("\r\n")
          }
          synchronized(wsWriteLock) {
            output.write(req.toByteArray(StandardCharsets.UTF_8))
            output.flush()
          }

          val handshake = readHttpResponseHeaders(input)
          if (handshake.statusCode == 401) {
            unauthorized = true
            break
          }
          val expectedAccept = computeWebSocketAcceptKey(wsKey)
          val actualAccept = handshake.headers["sec-websocket-accept"]?.trim().orEmpty()
          if (handshake.statusCode != 101 || actualAccept != expectedAccept) {
            continue
          }

          connectedAtLeastOnce = true
          if (activeGeneration.get() == gen) {
            wsConnected = true
            activeBaseUrl = cleanBase
            backoffMs = 1000L
            notifyStatus()
          }

          pingJob = disconnectScope.launch {
            while (isActive && isGenerationActive(gen)) {
              delay(20_000L)
              if (!isGenerationActive(gen)) break
              val sent = runCatching {
                sendWsFrame(output, opcode = 0x9, payload = ByteArray(0))
                true
              }.getOrDefault(false)
              if (!sent) break
            }
          }

          readWebSocketFrames(gen, input, output)
          break
        } catch (ce: CancellationException) {
          throw ce
        } catch (_: Exception) {
          // Nếu đã từng kết nối thành công tới base hiện tại (ví dụ timeout), giữ nguyên base URL hiện tại
          if (connectedAtLeastOnce) break
        } finally {
          pingJob?.cancel()
          if (activeWsSocket === socket) {
            activeWsSocket = null
          }
          runCatching { socket?.close() }
          if (activeGeneration.get() == gen) {
            wsConnected = false
            notifyStatus()
          }
        }
      }

      if (unauthorized && activeGeneration.get() == gen) {
        isRunning = false
        onUnauthorized()
        break
      }

      if (!isGenerationActive(gen)) break
      delay(if (connectedAtLeastOnce) 750L else backoffMs)
      if (!connectedAtLeastOnce) {
        backoffMs = (backoffMs * 2L).coerceAtMost(15_000L)
      }
    }
  }

  private fun readWebSocketFrames(gen: Long, input: InputStream, output: java.io.OutputStream) {
    var fragmentedOpcode = -1
    val fragmentedBuf = ByteArrayOutputStream()

    while (isGenerationActive(gen)) {
      val b0 = try {
        input.read()
      } catch (_: SocketTimeoutException) {
        // Gửi Ping định kỳ để kiểm tra kết nối thay vì văng lỗi timeout ngay
        sendWsFrame(output, opcode = 0x9, payload = ByteArray(0))
        continue
      }
      if (b0 < 0) break
      val b1 = input.read()
      if (b1 < 0) break

      val fin = (b0 and 0x80) != 0
      val opcode = b0 and 0x0F
      val masked = (b1 and 0x80) != 0
      var length = (b1 and 0x7F).toLong()

      if (length == 126L) {
        val hi = readByteOrThrow(input)
        val lo = readByteOrThrow(input)
        length = ((hi shl 8) or lo).toLong()
      } else if (length == 127L) {
        var acc = 0L
        repeat(8) {
          acc = (acc shl 8) or readByteOrThrow(input).toLong()
        }
        length = acc
      }

      if (length < 0 || length > MAX_WS_FRAME_BYTES) {
        throw IOException("Invalid WebSocket frame length: $length")
      }

      val maskKey = if (masked) {
        ByteArray(4).also { readFully(input, it) }
      } else {
        null
      }

      val payload = ByteArray(length.toInt())
      readFully(input, payload)
      if (maskKey != null) {
        for (i in payload.indices) {
          payload[i] = (payload[i].toInt() xor maskKey[i % 4].toInt()).toByte()
        }
      }

      when (opcode) {
        0x8 -> {
          // Close frame
          runCatching { sendWsFrame(output, opcode = 0x8, payload = ByteArray(0)) }
          break
        }
        0x9 -> {
          // Ping -> Pong
          runCatching { sendWsFrame(output, opcode = 0xA, payload = payload) }
        }
        0xA -> {
          // Pong -> ignore
        }
        0x1, 0x2 -> {
          if (fin) {
            if (opcode == 0x1) {
              dispatchJsonText(String(payload, StandardCharsets.UTF_8), "WS")
            }
          } else {
            fragmentedOpcode = opcode
            fragmentedBuf.reset()
            fragmentedBuf.write(payload)
          }
        }
        0x0 -> {
          if (fragmentedOpcode != -1) {
            fragmentedBuf.write(payload)
            if (fin) {
              if (fragmentedOpcode == 0x1) {
                dispatchJsonText(String(fragmentedBuf.toByteArray(), StandardCharsets.UTF_8), "WS")
              }
              fragmentedOpcode = -1
              fragmentedBuf.reset()
            }
          }
        }
      }
    }
  }

  private fun sendWsFrame(output: java.io.OutputStream, opcode: Int, payload: ByteArray) {
    val maskKey = ByteArray(4)
    random.nextBytes(maskKey)
    val len = payload.size
    val header = ByteArrayOutputStream(14)
    header.write(0x80 or (opcode and 0x0F))
    when {
      len <= 125 -> header.write(0x80 or len)
      len <= 65535 -> {
        header.write(0x80 or 126)
        header.write((len ushr 8) and 0xFF)
        header.write(len and 0xFF)
      }
      else -> {
        header.write(0x80 or 127)
        val longLen = len.toLong()
        for (shift in 56 downTo 0 step 8) {
          header.write(((longLen ushr shift) and 0xFFL).toInt())
        }
      }
    }
    header.write(maskKey)
    val maskedPayload = ByteArray(len)
    for (i in 0 until len) {
      maskedPayload[i] = (payload[i].toInt() xor maskKey[i % 4].toInt()).toByte()
    }
    synchronized(wsWriteLock) {
      output.write(header.toByteArray())
      if (maskedPayload.isNotEmpty()) {
        output.write(maskedPayload)
      }
      output.flush()
    }
  }

  private fun dispatchSseEvent(eventName: String, rawJson: String) {
    val msg = parseRealtimePayload(rawJson, defaultSource = "SSE", eventName = eventName) ?: return
    dispatchMessage(msg)
  }

  private fun dispatchJsonText(rawJson: String, source: String) {
    val msg = parseRealtimePayload(rawJson, defaultSource = source, eventName = "") ?: return
    dispatchMessage(msg)
  }

  private fun dispatchMessage(msg: RealtimeMessage) {
    when (msg) {
      is RealtimeMessage.Snapshot -> onSnapshot(msg.snapshot, msg.source)
      is RealtimeMessage.DeviceUpdated -> onDeviceUpdated(msg.deviceId, msg.newState)
      is RealtimeMessage.GeminiStatus -> onGeminiStatus(msg.connected, msg.model)
    }
  }

  private data class HttpHandshakeResponse(
    val statusCode: Int,
    val headers: Map<String, String>,
  )

  private fun readHttpResponseHeaders(input: InputStream): HttpHandshakeResponse {
    val buf = ByteArrayOutputStream()
    var matchCount = 0
    while (buf.size() < 16_384) {
      val b = input.read()
      if (b < 0) throw EOFException("Unexpected EOF during WebSocket handshake")
      buf.write(b)
      matchCount = when {
        matchCount == 0 && b == '\r'.code -> 1
        matchCount == 1 && b == '\n'.code -> 2
        matchCount == 2 && b == '\r'.code -> 3
        matchCount == 3 && b == '\n'.code -> 4
        b == '\r'.code -> 1
        else -> 0
      }
      if (matchCount == 4) break
    }
    val rawHeaders = String(buf.toByteArray(), StandardCharsets.ISO_8859_1)
    val lines = rawHeaders.split("\r\n").filter { it.isNotEmpty() }
    val statusLine = lines.firstOrNull().orEmpty()
    val statusCode = statusLine.split(' ').getOrNull(1)?.toIntOrNull() ?: 0
    val map = LinkedHashMap<String, String>()
    for (i in 1 until lines.size) {
      val idx = lines[i].indexOf(':')
      if (idx > 0) {
        val k = lines[i].substring(0, idx).trim().lowercase(Locale.ROOT)
        val v = lines[i].substring(idx + 1).trim()
        map[k] = v
      }
    }
    return HttpHandshakeResponse(statusCode = statusCode, headers = map)
  }

  private fun readByteOrThrow(input: InputStream): Int {
    val b = input.read()
    if (b < 0) throw EOFException("Unexpected EOF in WebSocket frame")
    return b
  }

  private fun readFully(input: InputStream, dest: ByteArray) {
    var offset = 0
    while (offset < dest.size) {
      val read = input.read(dest, offset, dest.size - offset)
      if (read < 0) throw EOFException("Unexpected EOF while reading WebSocket payload")
      offset += read
    }
  }

  companion object {
    private const val WS_GUID = "258EAFA5-E914-47DA-95CA-C5AB0DC85B11"
    private const val MAX_WS_FRAME_BYTES = 8 * 1024 * 1024L

    fun computeWebSocketAcceptKey(secWebSocketKey: String): String {
      val digest = MessageDigest.getInstance("SHA-1")
      val bytes = digest.digest((secWebSocketKey.trim() + WS_GUID).toByteArray(StandardCharsets.ISO_8859_1))
      return Base64.getEncoder().encodeToString(bytes)
    }

    fun parseRealtimePayload(
      rawJson: String,
      defaultSource: String = "WS",
      eventName: String = "",
    ): RealtimeMessage? {
      val trimmed = rawJson.trim()
      if (!trimmed.startsWith("{")) return null
      val root = try {
        SimpleJson.parseObject(trimmed)
      } catch (_: Exception) {
        null
      } ?: return null

      val msgType = root.str("type").ifBlank { eventName }.trim().lowercase(Locale.ROOT)
      return when (msgType) {
        "device_updated" -> {
          val devId = root.str("device_id").ifBlank { root.str("id") }.trim()
          val newState = root.str("new_state").ifBlank { root.str("state") }.trim().uppercase(Locale.ROOT)
          if (devId.isNotEmpty() && newState.isNotEmpty()) {
            RealtimeMessage.DeviceUpdated(deviceId = devId, newState = newState)
          } else {
            null
          }
        }
        "gemini_status" -> {
          RealtimeMessage.GeminiStatus(
            connected = root.bool("connected", false),
            model = root.str("model", ""),
          )
        }
        "state_snapshot", "" -> {
          val snapMap = root.obj("snapshot")
            ?: if (root.containsKey("devices") || root.containsKey("sensors") || root.containsKey("revision_seq")) {
              root
            } else {
              null
            }
          snapMap?.let { RealtimeMessage.Snapshot(parseSnapshotMap(it), defaultSource) }
        }
        else -> {
          val snapMap = root.obj("snapshot")
          if (snapMap != null) {
            RealtimeMessage.Snapshot(parseSnapshotMap(snapMap), defaultSource)
          } else if (root.containsKey("devices") && root.containsKey("sensors")) {
            RealtimeMessage.Snapshot(parseSnapshotMap(root), defaultSource)
          } else {
            null
          }
        }
      }
    }
  }
}
