package vn.edu.hust.seee.smarthome.data.network

import junit.framework.TestCase.assertEquals
import junit.framework.TestCase.assertFalse
import junit.framework.TestCase.assertTrue
import org.junit.Test
import vn.edu.hust.seee.smarthome.data.storage.InMemorySessionStorage

class SmartHomeApiClientTest {

  private class RecordingTransport(
    private val handler: (url: String, method: String, headers: Map<String, String>, body: String?) -> ApiResult,
  ) : HttpTransport {
    val recordedCalls = ArrayList<RecordedCall>()

    override fun execute(
      url: String,
      method: String,
      headers: Map<String, String>,
      body: String?,
      connectTimeoutMs: Int,
      readTimeoutMs: Int,
    ): ApiResult {
      recordedCalls.add(RecordedCall(url = url, method = method, headers = LinkedHashMap(headers), body = body))
      return handler(url, method, headers, body)
    }
  }

  private data class RecordedCall(
    val url: String,
    val method: String,
    val headers: Map<String, String>,
    val body: String?,
  )

  @Test
  fun customServerUrl_neverFallsBackToProdOrTailscale() {
    val storage = InMemorySessionStorage(
      initialServerUrl = "http://127.0.0.1:18088/",
      initialIsCustomUrl = true,
    )
    val transport = RecordingTransport { _, _, _, _ ->
      ApiResult(statusCode = 0, body = "Connection refused", isNetworkError = true)
    }
    val client = SmartHomeApiClient(storage, transport)

    assertEquals(listOf("http://127.0.0.1:18088"), client.resolveBaseUrls())
    val res = client.executeBlocking("GET", "/api/state")

    assertTrue(res.isNetworkError)
    assertEquals(1, transport.recordedCalls.size)
    assertEquals("http://127.0.0.1:18088/api/state", transport.recordedCalls.first().url)
  }

  @Test
  fun defaultBaseUrls_preserveExpectedPriorityOrder() {
    val storage = InMemorySessionStorage()
    val client = SmartHomeApiClient(storage)
    assertEquals(
      listOf(
        "http://127.0.0.1:8088",
        "http://10.0.2.2:8088",
        "https://laptop-6i654f8c.tail3020d6.ts.net",
      ),
      client.resolveBaseUrls(),
    )
  }

  @Test
  fun requestHeaders_attachSessionTokenAndCookies_andPersistSetCookie() {
    val storage = InMemorySessionStorage(
      initialToken = "sess_abc_123",
      initialServerUrl = "http://127.0.0.1:18088",
      initialIsCustomUrl = true,
    )
    storage.setCookiesMap(mapOf("sh_session_token" to "ck_old"))
    val transport = RecordingTransport { _, _, _, _ ->
      ApiResult(
        statusCode = 200,
        body = """{"ok":true}""",
        headers = mapOf(
          "Set-Cookie" to listOf("session_token=ck_new; Path=/; HttpOnly", "mobileLoggedIn=1; Path=/"),
        ),
      )
    }
    val client = SmartHomeApiClient(storage, transport)

    val res = client.executeBlocking("POST", "/api/device", """{"device_id":"living_room_light"}""")
    assertTrue(res.isOk)

    val sentHeaders = transport.recordedCalls.single().headers
    assertEquals("sess_abc_123", sentHeaders["X-Session-Token"])
    assertEquals("sh_session_token=ck_old", sentHeaders["Cookie"])
    assertEquals("application/json; charset=utf-8", sentHeaders["Content-Type"])
    assertEquals("ck_new", storage.getCookiesMap()["session_token"])
    assertEquals("1", storage.getCookiesMap()["mobileLoggedIn"])
  }

  @Test
  fun unauthorized401_triggersCallbackForProtectedPath_butSkipsPublicExemptPaths() {
    val storage = InMemorySessionStorage(
      initialToken = "expired_tok",
      initialServerUrl = "http://127.0.0.1:18088",
      initialIsCustomUrl = true,
    )
    val transport = RecordingTransport { _, _, _, _ ->
      ApiResult(statusCode = 401, body = """{"ok":false,"error":"Unauthorized"}""")
    }
    val client = SmartHomeApiClient(storage, transport)
    val unauthorizedPaths = ArrayList<String>()
    client.onUnauthorized = { path, _ -> unauthorizedPaths.add(path) }

    client.executeBlocking("POST", "/api/auth3/layer1_login", """{"email":"a@b.com","password":"wrong"}""")
    client.executeBlocking("GET", "/api/version")
    assertTrue(unauthorizedPaths.isEmpty())

    val protectedRes = client.executeBlocking("GET", "/api/state")
    assertTrue(protectedRes.isUnauthorized)
    assertEquals(listOf("/api/state"), unauthorizedPaths)
  }

  @Test
  fun rateLimit429_readsRetryAfterFromBodyOrHeader_andInvokesCallback() {
    val storage = InMemorySessionStorage(
      initialServerUrl = "http://127.0.0.1:18088",
      initialIsCustomUrl = true,
    )
    var nextHeaderMode = false
    val transport = RecordingTransport { _, _, _, _ ->
      if (!nextHeaderMode) {
        ApiResult(
          statusCode = 429,
          body = """{"ok":false,"retry_after_seconds":42,"error":"Too many requests"}""",
        )
      } else {
        ApiResult(
          statusCode = 429,
          body = """{"ok":false,"error":"Too many requests"}""",
          headers = mapOf("retry-after" to listOf("17")),
        )
      }
    }
    val client = SmartHomeApiClient(storage, transport)
    val captured = ArrayList<Int>()
    client.onRateLimited = { _, retrySec, _ -> captured.add(retrySec) }

    val r1 = client.executeBlocking("POST", "/api/auth3/layer1_login", "{}")
    assertTrue(r1.isRateLimited)
    assertEquals(42, r1.retryAfterSeconds())

    nextHeaderMode = true
    val r2 = client.executeBlocking("POST", "/api/auth3/layer2_send_otp", "{}")
    assertFalse(r2.isOk)
    assertEquals(17, r2.retryAfterSeconds())
    assertEquals(listOf(42, 17), captured)
  }

  @Test
  fun retryAfterSeconds_ignoresCooldownOnHttp200_andReadsCooldownOnHttp429() {
    val ok200 = ApiResult(
      statusCode = 200,
      body = """{"ok":true,"otp_required":true,"cooldown_remaining_seconds":60}""",
      headers = emptyMap(),
    )
    assertEquals(0, ok200.retryAfterSeconds())

    val limited429 = ApiResult(
      statusCode = 429,
      body = """{"ok":false,"cooldown_remaining_seconds":45}""",
      headers = emptyMap(),
    )
    assertEquals(45, limited429.retryAfterSeconds())
  }
}
