package vn.edu.hust.seee.smarthome.ui.main

import junit.framework.TestCase.assertEquals
import junit.framework.TestCase.assertFalse
import junit.framework.TestCase.assertNotNull
import junit.framework.TestCase.assertNull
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
import vn.edu.hust.seee.smarthome.audio.VoiceAudioEngine
import vn.edu.hust.seee.smarthome.audio.computeEchoMuteUntilMs
import vn.edu.hust.seee.smarthome.audio.computeRmsLevel
import vn.edu.hust.seee.smarthome.audio.estimatePcm24kDurationMs
import vn.edu.hust.seee.smarthome.audio.shouldGateMicForEcho
import vn.edu.hust.seee.smarthome.audio.trimAndLimitPcm16k
import vn.edu.hust.seee.smarthome.data.AoedePhraseOutcome
import vn.edu.hust.seee.smarthome.data.DataRepository
import vn.edu.hust.seee.smarthome.data.MutationOutcome
import vn.edu.hust.seee.smarthome.data.VoiceCommandOutcome
import vn.edu.hust.seee.smarthome.ui.main.models.parseSnapshotJson
import vn.edu.hust.seee.smarthome.ui.main.models.CompoundAction
import vn.edu.hust.seee.smarthome.ui.main.models.CompoundCondition
import vn.edu.hust.seee.smarthome.ui.main.models.CompoundRuleItem
import vn.edu.hust.seee.smarthome.ui.main.models.DEFAULT_DEVICE_CATALOG
import vn.edu.hust.seee.smarthome.ui.main.models.PendingConfirmationState
import vn.edu.hust.seee.smarthome.ui.main.models.SimpleJson
import vn.edu.hust.seee.smarthome.ui.main.models.formatCountdownSeconds
import vn.edu.hust.seee.smarthome.ui.main.models.serializeCompoundRule

@OptIn(ExperimentalCoroutinesApi::class)
class AutomationAndVoiceContractTest {

  @Before
  fun setUp() {
    Dispatchers.setMain(UnconfinedTestDispatcher())
  }

  @After
  fun tearDown() {
    Dispatchers.resetMain()
  }

  @Test
  fun requiresConfirmation_neverAutoConfirmsAndRequiresExplicitUserAction() {
    val confirmCalls = ArrayList<Pair<String, Boolean>>()
    val repo = object : DataRepository {
      override val data = flow { emit(emptyList<String>()) }

      override suspend fun createSimpleRule(
        whenDeviceId: String,
        whenState: String,
        thenDeviceId: String,
        thenAction: String,
        elseDeviceId: String,
        elseAction: String,
        delaySeconds: Double,
        label: String,
        confirmToken: String?,
      ): MutationOutcome {
        return MutationOutcome(
          ok = true,
          requiresConfirmation = true,
          pendingConfirmation = PendingConfirmationState(
            token = "tok_confirm_99",
            summary = "Xác nhận tạo luật Cửa mở -> Bật đèn?",
            expiresAtMs = System.currentTimeMillis() + 20_000L,
            source = "Android App",
          ),
        )
      }

      override suspend fun confirmAutomation(confirmToken: String, confirmed: Boolean): MutationOutcome {
        confirmCalls.add(confirmToken to confirmed)
        return MutationOutcome(ok = true, message = if (confirmed) "OK" else "Cancelled")
      }
    }

    val vm = MainScreenViewModel(repo)
    vm.createSimpleRule("main_door", "OPEN", "living_room_light", "turn_on")

    // Tuyệt đối không tự gọi confirmAutomation
    assertTrue(confirmCalls.isEmpty())
    assertNotNull(vm.appState.value.pendingConfirmation)
    assertEquals("tok_confirm_99", vm.appState.value.pendingConfirmation?.token)

    // Chỉ gửi khi người dùng bấm Xác nhận hoặc Hủy
    vm.confirmPendingAction(false)
    assertNull(vm.appState.value.pendingConfirmation)
    assertEquals(listOf("tok_confirm_99" to false), confirmCalls)
  }

  @Test
  fun formatCountdownSeconds_andDeviceGpioCatalog_matchSpec() {
    assertEquals("0s", formatCountdownSeconds(0))
    assertEquals("45s", formatCountdownSeconds(45))
    assertEquals("01:00", formatCountdownSeconds(60))
    assertEquals("02:05", formatCountdownSeconds(125))
    assertEquals("01:00:00", formatCountdownSeconds(3600))
    assertEquals("01:01:05", formatCountdownSeconds(3665))

    val byId = DEFAULT_DEVICE_CATALOG.associateBy { it.id }
    assertEquals(6, byId.size)
    assertEquals("Toàn nhà", byId["alarm_siren"]?.room)
    assertEquals("D8 / GPIO15", byId["alarm_siren"]?.gpio)
    assertEquals("D1 / GPIO5", byId["main_door"]?.gpio)
    assertEquals("D0 / GPIO16", byId["living_room_light"]?.gpio)
    assertEquals("D4 / GPIO2", byId["bedroom_light"]?.gpio)
    assertEquals("D6 / GPIO12", byId["garden_pump"]?.gpio)
    assertTrue(byId["garden_pump"]?.hint?.contains("<40%") == true)
    assertTrue(byId["garden_pump"]?.hint?.contains(">=70%") == true)
    assertEquals("D7 / GPIO13 + PWM D3/GPIO0", byId["speaker_amp"]?.gpio)
  }

  @Test
  fun serializeCompoundRule_producesExpectedBackendSchema() {
    val rule = CompoundRuleItem(
      id = "",
      name = "Tự tưới khi nóng",
      logic = "OR",
      conditions = listOf(
        CompoundCondition(source = "soil_sensor", operator = "<", value = 40.0, hysteresis = 2.0),
        CompoundCondition(source = "time_window", startHhmm = "06:00", endHhmm = "08:00", weekdays = listOf(0, 3, 5)),
      ),
      actions = listOf(CompoundAction("garden_pump", "turn_on")),
      elseActions = listOf(CompoundAction("garden_pump", "turn_off")),
      cooldownSeconds = 15.0,
      enabled = true,
    )
    val json = serializeCompoundRule(rule)
    val parsed = SimpleJson.parseObject(json)!!
    assertEquals("OR", parsed["logic"])
    assertEquals("Tự tưới khi nóng", parsed["name"])
    assertEquals(15.0, (parsed["cooldown_seconds"] as Number).toDouble())
    assertEquals(true, parsed["enabled"])
    val conds = parsed["conditions"] as List<*>
    assertEquals(2, conds.size)
    val c0 = conds[0] as Map<*, *>
    assertEquals("soil_sensor", c0["source"])
    assertEquals("<", c0["operator"])
    assertEquals(40.0, (c0["value"] as Number).toDouble())
    val c1 = conds[1] as Map<*, *>
    assertEquals("time_window", c1["source"])
    assertEquals("06:00", c1["start_hhmm"])
    assertEquals("08:00", c1["end_hhmm"])
  }

  @Test
  fun voiceAudioPureHelpers_computeRmsEchoGuardAndPcm24kDuration() {
    // 16-bit LE silence -> 0f
    assertEquals(0f, computeRmsLevel(ByteArray(320)))

    // Non-zero PCM signal -> > 0f and <= 1f
    val pcm = ByteArray(640)
    for (i in pcm.indices step 2) {
      pcm[i] = 0x00
      pcm[i + 1] = 0x40 // 16384 (~0.5 FS)
    }
    val rms = computeRmsLevel(pcm)
    assertTrue(rms in 0.45f..0.55f)

    // Echo guard + 450ms tail hold
    val muteUntil = computeEchoMuteUntilMs(nowMs = 1000L, audioDurationMs = 1500L)
    assertEquals(2950L, muteUntil)
    assertTrue(shouldGateMicForEcho(nowMs = 2000L, muteUntilMs = muteUntil))
    assertTrue(shouldGateMicForEcho(nowMs = 2949L, muteUntilMs = muteUntil))
    assertFalse(shouldGateMicForEcho(nowMs = 2950L, muteUntilMs = muteUntil))

    // 24kHz 16-bit mono = 48000 bytes/sec
    assertEquals(1000L, estimatePcm24kDurationMs(48000))
    assertEquals(0L, estimatePcm24kDurationMs(0))

    // trimAndLimitPcm16k drops all-silent buffer when requested
    assertEquals(0, trimAndLimitPcm16k(ByteArray(1280), dropIfAllSilent = true).size)

    // Global AI speaking window helper runs cleanly on JVM without throwing
    VoiceAudioEngine.markGlobalAiSpeakingWindow(1000L)
  }

  @Test
  fun emptyTranscript_mapsToFriendlyVietnamesePromptWithoutSpeakingRawError() {
    var aoedeCalls = 0
    val repo = object : DataRepository {
      override val data = flow { emit(emptyList<String>()) }

      override suspend fun sendVoiceCommand(
        pcm16kB64: String,
        text: String,
        sampleRate: Int,
        confirmToken: String?,
      ): VoiceCommandOutcome {
        return VoiceCommandOutcome(
          ok = false,
          reply = "empty_transcript",
          error = "empty_transcript",
        )
      }

      override suspend fun fetchAoedePhrase(phrase: String): AoedePhraseOutcome {
        aoedeCalls++
        return AoedePhraseOutcome(ok = true, pcm24kB64 = "AAAA")
      }
    }

    val vm = MainScreenViewModel(repo)
    vm.applyParsedSnapshot(
      parseSnapshotJson("""{"revision_seq":1,"authenticated":true,"current_tier":1,"current_user_id":"tuan_anh"}""")!!
    )
    vm.sendVoiceCommand(pcm16kB64 = "AAAA")

    assertEquals("", vm.appState.value.lastVoiceTranscript)
    assertEquals("Chưa nghe rõ khẩu lệnh, vui lòng nói lại.", vm.appState.value.lastVoiceReply)
    assertFalse(vm.appState.value.lastVoiceReply.contains("empty_transcript", ignoreCase = true))
    assertEquals(0, aoedeCalls)
  }

  @Test
  fun voiceAudioEngine_resetsEchoGuardActiveFlowToFalseAfterWindowExpiresWhenNotRecording() {
    val mockCtx = object : android.content.ContextWrapper(null) {
      override fun getApplicationContext(): android.content.Context = this
      override fun getSystemService(name: String): Any? = null
    }
    val scope = kotlinx.coroutines.CoroutineScope(
      kotlinx.coroutines.SupervisorJob() + kotlinx.coroutines.Dispatchers.Default,
    )
    try {
      val engine = vn.edu.hust.seee.smarthome.audio.VoiceAudioEngine(mockCtx, scope)
      engine.markAiSpeakingWindow(durationMs = 80L, tailHoldMs = 20L)
      assertTrue(engine.echoGuardActiveFlow.value)

      // Allow any shared global window from prior test plus this 100ms window to expire
      var cleared = false
      for (i in 0..50) {
        if (!engine.echoGuardActiveFlow.value) {
          cleared = true
          break
        }
        Thread.sleep(50)
      }
      assertTrue("echoGuardActiveFlow must reset to false after window expires", cleared)
    } finally {
      scope.coroutineContext[kotlinx.coroutines.Job]?.cancel()
    }
  }
}
