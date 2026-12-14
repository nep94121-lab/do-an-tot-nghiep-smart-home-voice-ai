package vn.edu.hust.seee.smarthome.ui.main

import junit.framework.TestCase.assertEquals
import junit.framework.TestCase.assertFalse
import junit.framework.TestCase.assertTrue
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.flow.flow
import kotlinx.coroutines.test.UnconfinedTestDispatcher
import kotlinx.coroutines.test.resetMain
import kotlinx.coroutines.test.setMain
import org.junit.After
import org.junit.Before
import org.junit.Test
import vn.edu.hust.seee.smarthome.data.DataRepository
import vn.edu.hust.seee.smarthome.data.Layer1LoginOutcome
import vn.edu.hust.seee.smarthome.data.OtpSendOutcome
import vn.edu.hust.seee.smarthome.data.RegisterOutcome
import vn.edu.hust.seee.smarthome.data.SessionRoleOutcome
import vn.edu.hust.seee.smarthome.data.storage.InMemorySessionStorage
import vn.edu.hust.seee.smarthome.data.storage.SessionStorage
import vn.edu.hust.seee.smarthome.ui.main.components.parseQrSvg
import vn.edu.hust.seee.smarthome.ui.main.models.VALID_INVITE_DURATION_CODES
import vn.edu.hust.seee.smarthome.ui.main.models.extractInviteToken
import vn.edu.hust.seee.smarthome.ui.main.models.isValidFourDigitPin
import vn.edu.hust.seee.smarthome.ui.main.models.maskEmail

@OptIn(ExperimentalCoroutinesApi::class)
class Auth3AndGuestContractTest {

  @Before
  fun setUp() {
    Dispatchers.setMain(UnconfinedTestDispatcher())
  }

  @After
  fun tearDown() {
    Dispatchers.resetMain()
  }

  @Test
  fun layer1Login_withOtpRequiredAndNotSent_callsLayer2SendOtpAndSetsCooldown() {
    var sendOtpCalls = 0
    val repo = object : DataRepository {
      override val data = flow { emit(emptyList<String>()) }
      override suspend fun layer1Login(email: String, password: String): Layer1LoginOutcome {
        return Layer1LoginOutcome(
          ok = true,
          otpRequired = true,
          otpSent = false,
          cooldownSeconds = 0,
          email = email,
        )
      }

      override suspend fun layer2SendOtp(email: String, purpose: String): OtpSendOutcome {
        sendOtpCalls++
        return OtpSendOutcome(ok = true, cooldownSeconds = 60, message = "Đã gửi OTP")
      }
    }
    val vm = MainScreenViewModel(repo)
    vm.layer1Login("nep94121@gmail.com", "TestOwner#2026")

    assertEquals(1, sendOtpCalls)
    assertEquals("nep94121@gmail.com", vm.appState.value.pendingOtpEmail)
    assertEquals(60, vm.appState.value.otpCooldownSeconds)
    assertFalse(vm.appState.value.isAuthenticated)
  }

  @Test
  fun registerAccount_validatesPasswordsClientSideBeforeNetworkCall() {
    var registerCalls = 0
    val repo = object : DataRepository {
      override val data = flow { emit(emptyList<String>()) }
      override suspend fun registerOrSetPassword(
        email: String,
        displayName: String,
        password: String,
        confirmPassword: String,
        inviteToken: String,
      ): RegisterOutcome {
        registerCalls++
        return RegisterOutcome(ok = true)
      }
    }
    val vm = MainScreenViewModel(repo)

    vm.registerAccount("bad-email", "Test", "123456", "123456")
    assertTrue(vm.appState.value.authErrorMessage.isNotBlank())
    assertEquals(0, registerCalls)

    vm.registerAccount("user@gmail.com", "Test", "12345", "12345")
    assertTrue(vm.appState.value.authErrorMessage.contains("6"))
    assertEquals(0, registerCalls)

    vm.registerAccount("user@gmail.com", "Test", "123456", "654321")
    assertTrue(vm.appState.value.authErrorMessage.contains("không khớp"))
    assertEquals(0, registerCalls)

    vm.registerAccount("user@gmail.com", "Test", "123456", "123456")
    assertEquals(1, registerCalls)
  }

  @Test
  fun unauthorized401_clearsSessionStorageAndResetsToLoginGate() {
    val storage = InMemorySessionStorage(initialToken = "active_tok")
    storage.setCookiesMap(mapOf("session_token" to "ck"))
    val repo = object : DataRepository {
      override val data = flow { emit(emptyList<String>()) }
      override fun getSessionStorage(): SessionStorage = storage
    }
    val vm = MainScreenViewModel(repo)
    vm.handleApiUnauthorized()

    assertEquals("", storage.getSessionToken())
    assertTrue(storage.getCookiesMap().isEmpty())
    assertFalse(vm.appState.value.isAuthenticated)
    assertEquals(0, vm.appState.value.selectedTier)
  }

  @Test
  fun inviteTokenExtractor_pinAndDurationAndMaskEmail_matchContracts() {
    assertEquals("inv_abc.sig123", extractInviteToken("inv_abc.sig123"))
    assertEquals("inv_abc.sig123", extractInviteToken("/guest?token=inv_abc.sig123"))
    assertEquals(
      "inv_xyz.sig456",
      extractInviteToken("https://laptop-6i654f8c.tail3020d6.ts.net/guest?token=inv_xyz.sig456&foo=bar"),
    )
    assertEquals(
      "INV-T1-TO-TIER2",
      extractInviteToken("https://laptop-6i654f8c.tail3020d6.ts.net/auth?invite=INV-T1-TO-TIER2"),
    )
    assertEquals("", extractInviteToken("https://example.com/no-token"))

    assertTrue(isValidFourDigitPin("1234"))
    assertFalse(isValidFourDigitPin("123"))
    assertFalse(isValidFourDigitPin("12345"))
    assertFalse(isValidFourDigitPin("12a4"))

    assertEquals(setOf("10m", "1h", "1d", "2d", "1w", "1m", "1y"), VALID_INVITE_DURATION_CODES)
    assertEquals("n***@gmail.com", maskEmail("nep94121@gmail.com"))
    assertEquals("k***@gmail.com", maskEmail("kbanh376@gmail.com"))
  }

  @Test
  fun parseQrSvg_supportsBothRectAndPathSvgFromBackend() {
    val rectSvg = """
      <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 21 21">
        <rect width="21" height="21" fill="#ffffff"/>
        <rect x="1" y="1" width="7" height="7" fill="#000000"/>
      </svg>
    """.trimIndent()
    val parsedRect = parseQrSvg(rectSvg)
    assertTrue(parsedRect.isValid)
    assertEquals(21f, parsedRect.viewBoxWidth)
    assertEquals(1, parsedRect.rects.size)

    val pathSvg = """
      <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 29 29">
        <path fill="#000000" d="M2 2h7v7H2zM4 4v3h3V4z"/>
      </svg>
    """.trimIndent()
    val parsedPath = parseQrSvg(pathSvg)
    assertTrue(parsedPath.isValid)
    assertEquals(29f, parsedPath.viewBoxWidth)
    assertTrue(parsedPath.pathOps.isNotEmpty())
  }

  @Test
  fun registerAccount_neverEscalatesTierWhenSessionRoleFailsOr401() {
    val storage = InMemorySessionStorage()
    var roleOutcome = SessionRoleOutcome(ok = false, isUnauthorized = true, error = "401")
    val repo = object : DataRepository {
      override val data = flow { emit(emptyList<String>()) }
      override fun getSessionStorage(): SessionStorage = storage

      override suspend fun registerOrSetPassword(
        email: String,
        displayName: String,
        password: String,
        confirmPassword: String,
        inviteToken: String,
      ): RegisterOutcome {
        storage.setSessionToken("sess_reg_tmp")
        return RegisterOutcome(ok = true, sessionToken = "sess_reg_tmp")
      }

      override suspend fun getSessionRole(): SessionRoleOutcome = roleOutcome
    }
    val vm = MainScreenViewModel(repo)

    // Case 1: getSessionRole returns 401 -> clears session, resets tier = 0
    vm.registerAccount("guest@gmail.com", "Guest", "123456", "123456", inviteToken = "inv_1")
    assertFalse(vm.appState.value.isAuthenticated)
    assertEquals(0, vm.appState.value.selectedTier)
    assertEquals("", storage.getSessionToken())

    // Case 2: getSessionRole returns ok=false, tier=0 -> clears session, never escalates to Tier 1..3
    roleOutcome = SessionRoleOutcome(ok = false, tier = 0, error = "Role check failed")
    vm.registerAccount("guest@gmail.com", "Guest", "123456", "123456", inviteToken = "inv_1")
    assertFalse(vm.appState.value.isAuthenticated)
    assertEquals(0, vm.appState.value.selectedTier)
    assertEquals("", storage.getSessionToken())
  }

  @Test
  fun redeemGuestInvite_rejectsTier0_computesTtlFromExpiresAtOrDurationSeconds_andClearsOldIdentity() = kotlinx.coroutines.runBlocking {
    val storage = vn.edu.hust.seee.smarthome.data.storage.InMemorySessionStorage()
    var redeemBody = """{"ok":true,"session_token":"bad_guest_tok","tier":0,"role":"UNKNOWN"}"""
    var roleBody = """{"ok":true,"authenticated":true,"active_user_id":"u_owner","email":"owner@gmail.com","display_name":"Chủ nhà","tier":1,"role":"ADMIN"}"""

    val transport = object : vn.edu.hust.seee.smarthome.data.network.HttpTransport {
      override fun execute(
        url: String,
        method: String,
        headers: Map<String, String>,
        body: String?,
        connectTimeoutMs: Int,
        readTimeoutMs: Int,
      ): vn.edu.hust.seee.smarthome.data.network.ApiResult {
        return when {
          url.endsWith("/api/auth3/layer1_login") -> vn.edu.hust.seee.smarthome.data.network.ApiResult(
            200,
            """{"ok":true,"otp_required":false,"session_token":"owner_tok","tier":1,"role":"ADMIN","email":"owner@gmail.com","display_name":"Chủ nhà"}""",
          )
          url.endsWith("/api/session/role") -> vn.edu.hust.seee.smarthome.data.network.ApiResult(200, roleBody)
          url.endsWith("/api/guest/redeem") -> vn.edu.hust.seee.smarthome.data.network.ApiResult(200, redeemBody)
          else -> vn.edu.hust.seee.smarthome.data.network.ApiResult(200, """{"ok":true}""")
        }
      }
    }

    val apiClient = vn.edu.hust.seee.smarthome.data.network.SmartHomeApiClient(storage, transport)
    val repo = vn.edu.hust.seee.smarthome.data.DefaultDataRepository(storage, apiClient)
    val vm = MainScreenViewModel(repo)

    // Seed previous Owner identity
    vm.layer1Login("owner@gmail.com", "Pass#123")
    for (i in 0..40) {
      if (vm.appState.value.isAuthenticated) break
      Thread.sleep(20)
    }
    assertTrue(vm.appState.value.isAuthenticated)
    assertEquals("owner@gmail.com", vm.appState.value.currentUserEmail)
    assertEquals("u_owner", vm.appState.value.currentUserId)

    // Case 1: Redeem valid Tier 3 invite with expires_at (no ttl_remaining_sec) clears old Owner identity
    val futureExpSec = (System.currentTimeMillis() / 1000.0) + 600.0
    redeemBody = """{"ok":true,"session_token":"guest_tok_1","tier":3,"role":"CHILD_GUEST","guest_name":"Khách A","duration_code":"10m","duration_label":"10 phút","expires_at":$futureExpSec}"""
    roleBody = """{"ok":true,"authenticated":true,"active_user_id":"guest_1","email":"","display_name":"Khách A","tier":3,"role":"CHILD_GUEST"}"""
    vm.redeemGuestInvite("https://example.local/guest_guide?token=inv_exp")
    for (i in 0..40) {
      if (!vm.appState.value.isAuthBusy && vm.appState.value.selectedTier == 3) break
      Thread.sleep(20)
    }
    assertTrue(vm.appState.value.isAuthenticated)
    assertEquals(3, vm.appState.value.selectedTier)
    assertEquals("", vm.appState.value.currentUserEmail)
    assertEquals("", vm.appState.value.maskedEmail)
    assertEquals("", vm.appState.value.currentUserId)
    assertTrue("Expected TTL from expires_at ~600s, got ${vm.appState.value.sessionTtlRemainingSec}", vm.appState.value.sessionTtlRemainingSec in 580L..610L)

    // Case 2: tier = 0 from server must be rejected and clear session on a fresh VM
    val storage2 = vn.edu.hust.seee.smarthome.data.storage.InMemorySessionStorage()
    storage2.setSessionToken("preexisting_tok")
    redeemBody = """{"ok":true,"session_token":"bad_guest_tok","tier":0,"role":"UNKNOWN"}"""
    val vm2 = MainScreenViewModel(
      vn.edu.hust.seee.smarthome.data.DefaultDataRepository(
        storage2,
        vn.edu.hust.seee.smarthome.data.network.SmartHomeApiClient(storage2, transport),
      ),
    )
    vm2.redeemGuestInvite("inv_tier0")
    for (i in 0..40) {
      if (!vm2.appState.value.isAuthBusy && storage2.getSessionToken().isEmpty()) break
      Thread.sleep(20)
    }
    assertFalse(vm2.appState.value.isAuthenticated)
    assertEquals(0, vm2.appState.value.selectedTier)
    assertEquals("", storage2.getSessionToken())

    // Case 3: DefaultDataRepository computes ttlRemainingSec from duration_seconds when expires_at absent
    redeemBody = """{"ok":true,"session_token":"guest_tok_2","tier":3,"role":"CHILD_GUEST","duration_seconds":1800}"""
    val durOut = repo.redeemGuestInvite("inv_dur")
    assertTrue(durOut.ok)
    assertEquals(1800L, durOut.ttlRemainingSec)
  }

  @Test
  fun bootstrapSession_rejectsTier0AndClearsStoredSession() = kotlinx.coroutines.runBlocking {
    val storage = vn.edu.hust.seee.smarthome.data.storage.InMemorySessionStorage()
    storage.setSessionToken("stale_tok_tier0")
    val transport = object : vn.edu.hust.seee.smarthome.data.network.HttpTransport {
      override fun execute(
        url: String,
        method: String,
        headers: Map<String, String>,
        body: String?,
        connectTimeoutMs: Int,
        readTimeoutMs: Int,
      ): vn.edu.hust.seee.smarthome.data.network.ApiResult {
        if (url.endsWith("/api/session/role")) {
          return vn.edu.hust.seee.smarthome.data.network.ApiResult(
            200,
            """{"ok":true,"authenticated":true,"tier":0,"role":"UNKNOWN"}""",
          )
        }
        return vn.edu.hust.seee.smarthome.data.network.ApiResult(200, """{"ok":true}""")
      }
    }
    val vm = MainScreenViewModel(
      vn.edu.hust.seee.smarthome.data.DefaultDataRepository(
        storage,
        vn.edu.hust.seee.smarthome.data.network.SmartHomeApiClient(storage, transport),
      ),
    )
    vm.bootstrapSession(force = true)
    for (i in 0..40) {
      if (!vm.appState.value.isBootstrapping && storage.getSessionToken().isEmpty()) break
      Thread.sleep(20)
    }
    assertFalse(vm.appState.value.isAuthenticated)
    assertEquals(0, vm.appState.value.selectedTier)
    assertEquals("", storage.getSessionToken())
  }

  @Test
  fun authGenerationRace_logoutDuringPendingLoginPreventsStaleOverwrite() = kotlinx.coroutines.runBlocking {
    val storage = vn.edu.hust.seee.smarthome.data.storage.InMemorySessionStorage()
    val loginStarted = java.util.concurrent.CountDownLatch(1)
    val allowLoginReturn = java.util.concurrent.CountDownLatch(1)
    val loginReturned = java.util.concurrent.CountDownLatch(1)

    val transport = object : vn.edu.hust.seee.smarthome.data.network.HttpTransport {
      override fun execute(
        url: String,
        method: String,
        headers: Map<String, String>,
        body: String?,
        connectTimeoutMs: Int,
        readTimeoutMs: Int,
      ): vn.edu.hust.seee.smarthome.data.network.ApiResult {
        return when {
          url.endsWith("/api/auth3/layer1_login") -> {
            loginStarted.countDown()
            allowLoginReturn.await(3, java.util.concurrent.TimeUnit.SECONDS)
            loginReturned.countDown()
            vn.edu.hust.seee.smarthome.data.network.ApiResult(
              200,
              """{"ok":true,"otp_required":false,"session_token":"tok_stale_race","tier":1,"role":"ADMIN","email":"owner@gmail.com","display_name":"Chủ nhà"}""",
            )
          }
          url.endsWith("/api/session/role") -> vn.edu.hust.seee.smarthome.data.network.ApiResult(
            200,
            """{"ok":true,"authenticated":true,"active_user_id":"u1","email":"owner@gmail.com","display_name":"Chủ nhà","tier":1,"role":"ADMIN"}""",
          )
          else -> vn.edu.hust.seee.smarthome.data.network.ApiResult(200, """{"ok":true}""")
        }
      }
    }

    val vm = MainScreenViewModel(
      vn.edu.hust.seee.smarthome.data.DefaultDataRepository(
        storage,
        vn.edu.hust.seee.smarthome.data.network.SmartHomeApiClient(storage, transport),
      ),
    )

    vm.layer1Login("owner@gmail.com", "Pass#123")
    assertTrue("login_layer1 call did not start in time", loginStarted.await(3, java.util.concurrent.TimeUnit.SECONDS))

    // Logout concurrently increments authGeneration while layer1Login is still awaiting IO
    vm.logout()
    allowLoginReturn.countDown()
    assertTrue(loginReturned.await(3, java.util.concurrent.TimeUnit.SECONDS))
    Thread.sleep(150)

    assertFalse("Stale login coroutine must not overwrite logged-out state", vm.appState.value.isAuthenticated)
    assertEquals(0, vm.appState.value.selectedTier)
    assertEquals("", vm.appState.value.currentUserEmail)
    assertEquals("", vm.appState.value.pendingOtpEmail)
  }
}
