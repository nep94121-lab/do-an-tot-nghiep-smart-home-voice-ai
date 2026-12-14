package vn.edu.hust.seee.smarthome.ui.main

import junit.framework.TestCase.assertEquals
import junit.framework.TestCase.assertFalse
import junit.framework.TestCase.assertNotNull
import junit.framework.TestCase.assertNull
import junit.framework.TestCase.assertTrue
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.test.UnconfinedTestDispatcher
import kotlinx.coroutines.test.resetMain
import kotlinx.coroutines.test.setMain
import org.junit.After
import org.junit.Before
import org.junit.Test
import vn.edu.hust.seee.smarthome.data.DataRepository
import vn.edu.hust.seee.smarthome.data.DeviceControlOutcome
import vn.edu.hust.seee.smarthome.data.realtime.RealtimeMessage
import vn.edu.hust.seee.smarthome.data.realtime.RealtimeSyncClient
import vn.edu.hust.seee.smarthome.ui.main.models.HouseMode
import vn.edu.hust.seee.smarthome.ui.main.models.ParsedSnapshot
import vn.edu.hust.seee.smarthome.ui.main.models.parseSnapshotJson

@OptIn(ExperimentalCoroutinesApi::class)
class SnapshotAndDeviceGuardTest {

  private var fakeNowMs = 1_000_000L

  @Before
  fun setUp() {
    Dispatchers.setMain(UnconfinedTestDispatcher())
    fakeNowMs = 1_000_000L
  }

  @After
  fun tearDown() {
    Dispatchers.resetMain()
  }

  @Test
  fun parseSnapshotJson_parsesCompoundRulesWeekdaysAndHouseMode() {
    val rawJson = """
      {
        "ok": true,
        "snapshot": {
          "revision_seq": 42,
          "house_mode": "AWAY",
          "authenticated": true,
          "current_user_id": "tuan_anh",
          "current_user_name": "Nguyễn Tuấn Anh",
          "current_user_email": "nep94121@gmail.com",
          "current_tier": 1,
          "allowed_device_ids": ["living_room_light", "bedroom_light", "main_door", "garden_pump", "alarm_siren", "speaker_amp"],
          "system_policies": {
            "tier2_can_override_tier1": false,
            "tier3_can_custom_rules": false,
            "require_rule_confirmation": true
          },
          "devices": [
            {"id": "living_room_light", "state": "ON", "version": 5, "last_client_id": "android_1", "last_client_seq": 2}
          ],
          "schedules": [
            {
              "schedule_id": "sch_wk_1",
              "device_id": "bedroom_light",
              "action": "turn_on",
              "time_hhmm": "06:30",
              "schedule_type": "weekly",
              "weekdays": [0, 2, 4],
              "enabled": true
            }
          ],
          "compound_rules": [
            {
              "rule_id": "cr_1",
              "name": "Nóng bật bơm",
              "logic": "AND",
              "conditions": [
                {"source": "temp_sensor", "operator": ">=", "value": 33.0, "hysteresis": 1.5},
                {"source": "house_mode", "state": "AWAY"},
                {"source": "time_window", "start_hhmm": "08:00", "end_hhmm": "18:00", "weekdays": [0, 1, 2, 3, 4]}
              ],
              "actions": [{"device_id": "garden_pump", "action": "turn_on"}],
              "else_actions": [{"device_id": "garden_pump", "action": "turn_off"}],
              "cooldown_seconds": 30,
              "enabled": true,
              "owner_user_id": "tuan_anh"
            }
          ]
        }
      }
    """.trimIndent()

    val snap = parseSnapshotJson(rawJson)
    assertNotNull(snap)
    snap!!
    assertEquals(42L, snap.revisionSeq)
    assertEquals(HouseMode.AWAY, snap.houseMode)
    assertEquals(1, snap.currentTier)
    assertEquals(1, snap.schedules.size)
    assertEquals("weekly", snap.schedules.first().scheduleType)
    assertEquals(listOf(0, 2, 4), snap.schedules.first().weekdays)
    assertEquals(1, snap.compoundRules.size)
    val cr = snap.compoundRules.first()
    assertEquals("AND", cr.logic)
    assertEquals(3, cr.conditions.size)
    assertEquals(33.0, cr.conditions[0].value)
    assertEquals(1.5, cr.conditions[0].hysteresis)
    assertEquals("AWAY", cr.conditions[1].state)
    assertEquals("08:00", cr.conditions[2].startHhmm)
    assertEquals("garden_pump", cr.actions.first().deviceId)
    assertEquals("turn_off", cr.elseActions.first().action)
  }

  @Test
  fun applyParsedSnapshot_rejectsStaleRevisionSeqAndOlderDeviceVersion() {
    val vm = MainScreenViewModel(FakeControlRepository("android_self"), nowMsProvider = { fakeNowMs })
    val baseSnap = parseSnapshotJson(
      """
      {
        "revision_seq": 10,
        "authenticated": true,
        "current_tier": 1,
        "current_user_id": "tuan_anh",
        "devices": [
          {"id": "living_room_light", "state": "ON", "version": 7}
        ]
      }
      """.trimIndent()
    )!!
    vm.applyParsedSnapshot(baseSnap, "HTTP")
    assertEquals(10L, vm.appState.value.lastRevisionSeq)
    assertTrue(vm.appState.value.deviceStates["living_room_light"] == true)

    // Snapshot với revision_seq cũ hơn -> bị bỏ qua hoàn toàn
    val olderRevSnap = parseSnapshotJson(
      """
      {
        "revision_seq": 9,
        "authenticated": true,
        "current_tier": 1,
        "devices": [
          {"id": "living_room_light", "state": "OFF", "version": 8}
        ]
      }
      """.trimIndent()
    )!!
    vm.applyParsedSnapshot(olderRevSnap, "SSE")
    assertEquals(10L, vm.appState.value.lastRevisionSeq)
    assertTrue(vm.appState.value.deviceStates["living_room_light"] == true)

    // Snapshot revision mới hơn nhưng device.version cũ hơn -> giữ nguyên trạng thái version mới hơn
    val staleDevSnap = parseSnapshotJson(
      """
      {
        "revision_seq": 11,
        "authenticated": true,
        "current_tier": 1,
        "devices": [
          {"id": "living_room_light", "state": "OFF", "version": 6}
        ]
      }
      """.trimIndent()
    )!!
    vm.applyParsedSnapshot(staleDevSnap, "WS")
    assertEquals(11L, vm.appState.value.lastRevisionSeq)
    assertTrue(vm.appState.value.deviceStates["living_room_light"] == true)
  }

  @Test
  fun toggleDevice_holdsOptimisticStateAgainstStaleSeqAndPendingWindow() {
    val repo = FakeControlRepository("android_self")
    repo.deferControlResult = true
    val vm = MainScreenViewModel(repo, nowMsProvider = { fakeNowMs })

    val initialSnap = parseSnapshotJson(
      """
      {
        "revision_seq": 5,
        "authenticated": true,
        "current_tier": 1,
        "current_user_id": "tuan_anh",
        "devices": [
          {"id": "living_room_light", "state": "OFF", "version": 2, "last_client_id": "android_self", "last_client_seq": 0}
        ]
      }
      """.trimIndent()
    )!!
    vm.applyParsedSnapshot(initialSnap, "HTTP")
    assertFalse(vm.appState.value.deviceStates["living_room_light"] == true)

    // User toggles ON -> seq = 1, pending hold active
    vm.toggleDevice("living_room_light", true)
    assertTrue(vm.appState.value.deviceStates["living_room_light"] == true)
    assertEquals(1L, vm.appState.value.deviceControls["living_room_light"]?.seq)

    // device_updated OFF đến trong cửa sổ pending -> bị bỏ qua, không flicker
    vm.applyDeviceUpdatedEvent("living_room_light", "OFF")
    assertTrue(vm.appState.value.deviceStates["living_room_light"] == true)

    // Snapshot đến trong cửa sổ pending với OFF (chưa ack seq 1) -> vẫn giữ desiredState ON
    fakeNowMs += 500L
    val conflictingSnap = parseSnapshotJson(
      """
      {
        "revision_seq": 6,
        "authenticated": true,
        "current_tier": 1,
        "devices": [
          {"id": "living_room_light", "state": "OFF", "version": 2, "last_client_id": "android_self", "last_client_seq": 0}
        ]
      }
      """.trimIndent()
    )!!
    vm.applyParsedSnapshot(conflictingSnap, "SSE")
    assertTrue(vm.appState.value.deviceStates["living_room_light"] == true)

    // Snapshot ack đúng last_client_seq == 1 với ON -> xác nhận đồng bộ
    val ackSnap = parseSnapshotJson(
      """
      {
        "revision_seq": 7,
        "authenticated": true,
        "current_tier": 1,
        "devices": [
          {"id": "living_room_light", "state": "ON", "version": 3, "last_client_id": "android_self", "last_client_seq": 1}
        ]
      }
      """.trimIndent()
    )!!
    vm.applyParsedSnapshot(ackSnap, "WS")
    assertTrue(vm.appState.value.deviceStates["living_room_light"] == true)
    assertEquals(0, vm.appState.value.deviceControls["living_room_light"]?.pendingCount)
  }

  @Test
  fun realtimeSyncClient_parsesWsAndSsePayloads_andComputesRfc6455AcceptKey() {
    assertEquals(
      "s3pPLMBiTxaQ9kYGzzhZRbK+xOo=",
      RealtimeSyncClient.computeWebSocketAcceptKey("dGhlIHNhbXBsZSBub25jZQ=="),
    )

    val devMsg = RealtimeSyncClient.parseRealtimePayload(
      """{"type":"device_updated","device_id":"garden_pump","new_state":"ON"}""",
      defaultSource = "WS",
    )
    assertTrue(devMsg is RealtimeMessage.DeviceUpdated)
    assertEquals("garden_pump", (devMsg as RealtimeMessage.DeviceUpdated).deviceId)
    assertEquals("ON", devMsg.newState)

    val geminiMsg = RealtimeSyncClient.parseRealtimePayload(
      """{"type":"gemini_status","connected":true,"model":"gemini-3.8-live"}""",
      defaultSource = "WS",
    )
    assertTrue(geminiMsg is RealtimeMessage.GeminiStatus)
    assertTrue((geminiMsg as RealtimeMessage.GeminiStatus).connected)
    assertEquals("gemini-3.8-live", geminiMsg.model)

    val snapMsg = RealtimeSyncClient.parseRealtimePayload(
      """{"snapshot":{"revision_seq":15,"house_mode":"HOME","devices":[{"id":"main_door","state":"OPEN"}]}}""",
      defaultSource = "SSE",
      eventName = "state_snapshot",
    )
    assertTrue(snapMsg is RealtimeMessage.Snapshot)
    assertEquals(15L, (snapMsg as RealtimeMessage.Snapshot).snapshot.revisionSeq)

    assertNull(RealtimeSyncClient.parseRealtimePayload("invalid-json", defaultSource = "WS"))
  }

  @Test
  fun parseLogsDashboardJson_and_parseManualV7ManifestJson_parseBackendSchemas() {
    val logsJson = """
      {
        "ok": true,
        "server_time_vn": "14:05:10",
        "total_logs": 42,
        "sqlite_Wal": {
          "journal_mode": "WAL",
          "size_kb": 128.5,
          "tables": {"users": 4, "audit_logs": 42}
        },
        "automation_database": {
          "active_timers_count": 2,
          "word_mappings_count": 5,
          "custom_aliases_count": 3,
          "if_else_rules_count": 4,
          "system_directives_count": 1
        },
        "connection_pools": [
          {"pool_name": "SQLite WAL Engine (smarthome.db)", "status": "CONNECTED", "latency_ms": 0.4},
          {"pool_name": "ESP8266 MQTT Bridge", "status": "ACTIVE", "latency_ms": 1.2}
        ],
        "knowledge_base": [
          {"topic": "Đèn", "content": "Điều khiển đèn qua ESP8266", "keywords": "den", "min_tier": 3}
        ],
        "audit_logs": [
          {"time_vn": "14:05:00", "event": "Bật đèn", "actor": "Chủ nhà", "detail": "GPIO16 ON", "level": "INFO", "category": "DEVICE", "tier": 1}
        ]
      }
    """.trimIndent()

    val parsedLogs = vn.edu.hust.seee.smarthome.ui.main.models.parseLogsDashboardJson(logsJson)
    assertNotNull(parsedLogs)
    assertEquals("14:05:10", parsedLogs!!.serverTimeVn)
    assertEquals(42, parsedLogs.totalLogs)
    assertEquals("WAL", parsedLogs.sqliteWal.journalMode)
    assertEquals(128.5, parsedLogs.sqliteWal.sizeKb, 0.01)
    assertEquals(4, parsedLogs.sqliteWal.tables["users"])
    assertEquals(2, parsedLogs.automationDatabase.activeTimersCount)
    assertEquals(4, parsedLogs.automationDatabase.ifElseRulesCount)
    assertEquals(2, parsedLogs.connectionPools.size)
    assertEquals("CONNECTED", parsedLogs.connectionPools[0].status)
    assertEquals(1, parsedLogs.knowledgeBase.size)
    assertEquals(1, parsedLogs.auditLogs.size)

    val manifestJson = """
      {
        "ok": true,
        "version": "v7",
        "total_pages": 56,
        "assets_ready": true,
        "pdf_url": "/huong-dan-lap/download.pdf",
        "pages": [
          {"page_number": 1, "filename": "page_01.webp", "title": "Trang bìa", "image_path": "/manual-v7/pages/page_01.webp", "caption": "Bìa"},
          {"page_number": 56, "filename": "page_56.webp", "title": "Trang cuối", "image_path": "/manual-v7/pages/page_56.webp", "caption": "Cuối"}
        ]
      }
    """.trimIndent()

    val parsedManifest = vn.edu.hust.seee.smarthome.ui.main.models.parseManualV7ManifestJson(manifestJson)
    assertNotNull(parsedManifest)
    assertEquals("v7", parsedManifest!!.version)
    assertEquals(56, parsedManifest.totalPages)
    assertTrue(parsedManifest.assetsReady)
    assertEquals("/huong-dan-lap/download.pdf", parsedManifest.pdfUrl)
    assertEquals(2, parsedManifest.pages.size)
    assertEquals(1, parsedManifest.pages[0].pageNumber)
    assertEquals("/manual-v7/pages/page_56.webp", parsedManifest.pages[1].imagePath)
  }

  private class FakeControlRepository(private val cid: String) : DataRepository {
    override val data = kotlinx.coroutines.flow.flow { emit(emptyList<String>()) }
    var deferControlResult = false

    override fun clientId(): String = cid

    override suspend fun controlDevice(
      deviceId: String,
      action: String,
      targetState: String,
      clientSeq: Long,
      clientTsMs: Long,
      requestId: String,
    ): DeviceControlOutcome {
      if (deferControlResult) {
        kotlinx.coroutines.CompletableDeferred<Unit>().await()
      }
      return DeviceControlOutcome(ok = true, snapshot = ParsedSnapshot(revisionSeq = 99))
    }
  }
}
