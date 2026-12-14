package vn.edu.hust.seee.smarthome.data.storage

import android.content.Context
import android.content.SharedPreferences
import java.util.UUID
import vn.edu.hust.seee.smarthome.ui.main.models.SimpleJson

interface SessionStorage {
  fun getSessionToken(): String
  fun setSessionToken(token: String)

  fun getCookiesMap(): Map<String, String>
  fun setCookiesMap(cookies: Map<String, String>)
  fun mergeCookies(newCookies: Map<String, String>)

  fun getConfiguredServerUrl(): String
  fun isCustomServerUrl(): Boolean
  fun setCustomServerUrl(url: String)
  fun clearCustomServerUrl()

  fun getOfflineLanHost(): String
  fun setOfflineLanHost(host: String)

  fun getOrCreateClientId(): String

  fun clearSession()
}

class InMemorySessionStorage(
  initialToken: String = "",
  initialServerUrl: String = "",
  initialIsCustomUrl: Boolean = false,
  initialLanHost: String = DEFAULT_OFFLINE_LAN_HOST,
) : SessionStorage {
  private var token: String = initialToken.trim()
  private val cookies = LinkedHashMap<String, String>()
  private var serverUrl: String = normalizeServerUrl(initialServerUrl)
  private var customUrl: Boolean = initialIsCustomUrl && serverUrl.isNotEmpty()
  private var lanHost: String = initialLanHost.trim().ifBlank { DEFAULT_OFFLINE_LAN_HOST }
  private var clientId: String = "android_${UUID.randomUUID().toString().replace("-", "").take(12)}"

  override fun getSessionToken(): String = token

  override fun setSessionToken(token: String) {
    this.token = token.trim()
  }

  override fun getCookiesMap(): Map<String, String> = LinkedHashMap(cookies)

  override fun setCookiesMap(cookies: Map<String, String>) {
    this.cookies.clear()
    for ((k, v) in cookies) {
      if (k.isNotBlank() && v.isNotBlank()) {
        this.cookies[k.trim()] = v.trim()
      }
    }
  }

  override fun mergeCookies(newCookies: Map<String, String>) {
    for ((k, v) in newCookies) {
      val key = k.trim()
      if (key.isEmpty()) continue
      val value = v.trim()
      if (value.isEmpty()) {
        this.cookies.remove(key)
      } else {
        this.cookies[key] = value
      }
    }
  }

  override fun getConfiguredServerUrl(): String = serverUrl

  override fun isCustomServerUrl(): Boolean = customUrl && serverUrl.isNotEmpty()

  override fun setCustomServerUrl(url: String) {
    val clean = normalizeServerUrl(url)
    if (clean.isEmpty()) {
      clearCustomServerUrl()
    } else {
      serverUrl = clean
      customUrl = true
    }
  }

  override fun clearCustomServerUrl() {
    serverUrl = ""
    customUrl = false
  }

  override fun getOfflineLanHost(): String = lanHost

  override fun setOfflineLanHost(host: String) {
    lanHost = host.trim().ifBlank { DEFAULT_OFFLINE_LAN_HOST }
  }

  override fun getOrCreateClientId(): String = clientId

  override fun clearSession() {
    token = ""
    cookies.clear()
  }

  companion object {
    const val DEFAULT_OFFLINE_LAN_HOST = "smarthome-esp8266.local"

    fun normalizeServerUrl(raw: String): String {
      val trimmed = raw.trim().trimEnd('/')
      if (trimmed.isEmpty()) return ""
      return if (trimmed.startsWith("http://", ignoreCase = true) ||
        trimmed.startsWith("https://", ignoreCase = true)
      ) {
        trimmed
      } else {
        "http://$trimmed"
      }
    }
  }
}

/**
 * Lưu bền vững metadata phiên đăng nhập và cấu hình kết nối bằng SharedPreferences.
 * Tuyệt đối KHÔNG lưu mật khẩu hay mã PIN.
 */
class SessionPreferences(context: Context) : SessionStorage {
  private val appContext = context.applicationContext
  private val prefs: SharedPreferences =
    appContext.getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)
  private val legacyPrefs: SharedPreferences =
    appContext.getSharedPreferences(LEGACY_PREFS_NAME, Context.MODE_PRIVATE)

  override fun getSessionToken(): String =
    prefs.getString(KEY_SESSION_TOKEN, "")?.trim().orEmpty()

  override fun setSessionToken(token: String) {
    val clean = token.trim()
    prefs.edit().apply {
      if (clean.isEmpty()) remove(KEY_SESSION_TOKEN) else putString(KEY_SESSION_TOKEN, clean)
    }.apply()
  }

  override fun getCookiesMap(): Map<String, String> {
    val raw = prefs.getString(KEY_COOKIES_JSON, "")?.trim().orEmpty()
    if (raw.isEmpty()) return emptyMap()
    val parsed = try {
      SimpleJson.parseObject(raw)
    } catch (_: Exception) {
      null
    } ?: return emptyMap()
    val out = LinkedHashMap<String, String>()
    for ((k, v) in parsed) {
      val s = v?.toString()?.trim().orEmpty()
      if (k.isNotBlank() && s.isNotEmpty()) {
        out[k.trim()] = s
      }
    }
    return out
  }

  override fun setCookiesMap(cookies: Map<String, String>) {
    val cleaned = LinkedHashMap<String, String>()
    for ((k, v) in cookies) {
      val key = k.trim()
      val value = v.trim()
      if (key.isNotEmpty() && value.isNotEmpty()) {
        cleaned[key] = value
      }
    }
    prefs.edit().apply {
      if (cleaned.isEmpty()) {
        remove(KEY_COOKIES_JSON)
      } else {
        putString(KEY_COOKIES_JSON, SimpleJson.stringify(cleaned))
      }
    }.apply()
  }

  override fun mergeCookies(newCookies: Map<String, String>) {
    if (newCookies.isEmpty()) return
    val current = LinkedHashMap(getCookiesMap())
    var changed = false
    for ((k, v) in newCookies) {
      val key = k.trim()
      if (key.isEmpty()) continue
      val value = v.trim()
      if (value.isEmpty()) {
        if (current.remove(key) != null) changed = true
      } else {
        if (current[key] != value) {
          current[key] = value
          changed = true
        }
      }
    }
    if (changed) {
      setCookiesMap(current)
    }
  }

  override fun getConfiguredServerUrl(): String =
    prefs.getString(KEY_CONFIGURED_SERVER_URL, "")?.trim().orEmpty()

  override fun isCustomServerUrl(): Boolean {
    val url = getConfiguredServerUrl()
    return prefs.getBoolean(KEY_IS_CUSTOM_SERVER_URL, false) && url.isNotEmpty()
  }

  override fun setCustomServerUrl(url: String) {
    val clean = InMemorySessionStorage.normalizeServerUrl(url)
    if (clean.isEmpty()) {
      clearCustomServerUrl()
      return
    }
    prefs.edit()
      .putString(KEY_CONFIGURED_SERVER_URL, clean)
      .putBoolean(KEY_IS_CUSTOM_SERVER_URL, true)
      .apply()
  }

  override fun clearCustomServerUrl() {
    prefs.edit()
      .remove(KEY_CONFIGURED_SERVER_URL)
      .putBoolean(KEY_IS_CUSTOM_SERVER_URL, false)
      .apply()
  }

  override fun getOfflineLanHost(): String {
    val current = prefs.getString(KEY_OFFLINE_LAN_HOST, "")?.trim().orEmpty()
    if (current.isNotEmpty()) return current
    val legacy = legacyPrefs.getString(LEGACY_KEY_BOARD_LAN_HOST, "")?.trim().orEmpty()
    return legacy.ifBlank { InMemorySessionStorage.DEFAULT_OFFLINE_LAN_HOST }
  }

  override fun setOfflineLanHost(host: String) {
    val clean = host.trim().ifBlank { InMemorySessionStorage.DEFAULT_OFFLINE_LAN_HOST }
    prefs.edit().putString(KEY_OFFLINE_LAN_HOST, clean).apply()
    legacyPrefs.edit().putString(LEGACY_KEY_BOARD_LAN_HOST, clean).apply()
  }

  override fun getOrCreateClientId(): String {
    val existing = prefs.getString(KEY_CLIENT_ID, "")?.trim().orEmpty()
    if (existing.isNotEmpty()) return existing
    val created = "android_${UUID.randomUUID().toString().replace("-", "").take(12)}"
    prefs.edit().putString(KEY_CLIENT_ID, created).apply()
    return created
  }

  override fun clearSession() {
    prefs.edit()
      .remove(KEY_SESSION_TOKEN)
      .remove(KEY_COOKIES_JSON)
      .apply()
  }

  companion object {
    private const val PREFS_NAME = "smarthome_session_prefs"
    private const val LEGACY_PREFS_NAME = "smarthome_prefs"
    private const val LEGACY_KEY_BOARD_LAN_HOST = "board_lan_host"

    private const val KEY_SESSION_TOKEN = "session_token"
    private const val KEY_COOKIES_JSON = "cookies_json"
    private const val KEY_CONFIGURED_SERVER_URL = "configured_server_url"
    private const val KEY_IS_CUSTOM_SERVER_URL = "is_custom_server_url"
    private const val KEY_OFFLINE_LAN_HOST = "offline_lan_host"
    private const val KEY_CLIENT_ID = "client_id"
  }
}
