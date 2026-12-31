package vn.edu.hust.seee.smarthome.ui.main

import junit.framework.TestCase.assertEquals
import junit.framework.TestCase.assertFalse
import junit.framework.TestCase.assertNotNull
import junit.framework.TestCase.assertNull
import junit.framework.TestCase.assertTrue
import org.junit.Test
import vn.edu.hust.seee.smarthome.data.AndroidEchoGuard
import vn.edu.hust.seee.smarthome.data.DeviceSyncReconciler
import vn.edu.hust.seee.smarthome.data.ReconciledDeviceInput
import vn.edu.hust.seee.smarthome.data.ServerHttpClient
import vn.edu.hust.seee.smarthome.data.SnapshotParser
import vn.edu.hust.seee.smarthome.ui.main.models.formatWeekdaysVi

class SyncLogicTest {
  @Test
  fun deviceSyncReconciler_preventsStaleSnapshotFlickerAndRollsBackOnError() {
    val reconciler = DeviceSyncReconciler(clientId = "android_test_1")
    reconciler.reconcileSnapshot(
      revisionSeq = 10L,
      devices = listOf(ReconciledDeviceInput("living_room_light", "OFF", version = 1L, lastClientSeq = 0L, lastClientId = "")),
    )

    val intent = reconciler.beginToggleIntent("living_room_light", desiredOn = true, nowMs = 1000L)
    assertEquals("android_test_1", intent.clientId)
    assertEquals(1L, intent.clientSeq)
    assertEquals("turn_on", intent.action)
    assertTrue(intent.requestId.contains("living_room_light"))

    // Stale snapshot (seq < 1 and old revision) must preserve optimistic ON state
    val staleReconciled = reconciler.reconcileSnapshot(
      revisionSeq = 9L,
      devices = listOf(ReconciledDeviceInput("living_room_light", "OFF", version = 1L, lastClientSeq = 0L, lastClientId = "")),
      nowMs = 1200L,
    )
    assertEquals(true, staleReconciled["living_room_light"])

    // Pending REST fails -> rolls back to confirmed OFF
    val rollback = reconciler.onRestToggleResult("living_room_light", sentSeq = intent.clientSeq, ok = false)
    assertEquals(false, rollback)
  }

  @Test
  fun snapshotParser_parsesHouseModeCompoundRulesWeekdaysAndNoFakeSensors() {
    val canonical = SnapshotParser.canonicalHardwareDevices()
    assertEquals(6, canonical.size)
    val siren = canonical.first { it.serverId == "alarm_siren" }
    assertEquals("Toàn nhà", siren.pinInfo)
    assertTrue(canonical.all { it.gpioLabel.isNotBlank() })

    val json = """
      {
        "authenticated": true,
        "current_tier": 1,
        "revision_seq": 42,
        "house_mode": "AWAY",
        "offline_locked_devices": ["main_door", "alarm_siren"],
        "board_health": {"node_id": "esp8266_node_01", "online": true, "status_vi": "Đang kết nối", "wifi_rssi_dbm": -55},
        "devices": [
          {"id": "living_room_light", "state": "ON", "version": 3, "last_client_seq": 1, "last_client_id": "c1"}
        ],
        "schedules": [
          {
            "schedule_id": "sc_1",
            "device_id": "living_room_light",
            "device_name": "Đèn phòng khách",
            "action": "turn_on",
            "time_hhmm": "18:30",
            "schedule_type": "daily",
            "weekdays": [0, 2, 4]
          }
        ],
        "compound_rules": [
          {
            "rule_id": "cr_1",
            "name": "Nóng bật đèn",
            "logic": "AND",
            "conditions": [{"source": "temp_sensor", "op": ">=", "value": 33}],
            "actions": [{"device_id": "garden_pump", "action": "turn_on"}],
            "cooldown_seconds": 15.0,
            "enabled": true
          }
        ]
      }
    """.trimIndent()

    val parsed = SnapshotParser.parseServerSnapshot(json)
    assertNotNull(parsed)
    assertEquals("AWAY", parsed!!.houseMode)
    assertEquals(42L, parsed.revisionSeq)
    // Sensors were absent -> must remain null, never fake 28.5/65/62
    assertNull(parsed.temperature)
    assertNull(parsed.humidity)
    assertNull(parsed.soilMoisture)

    val sched = parsed.schedules!!.first()
    assertEquals("weekly", sched.scheduleType)
    assertEquals(listOf(0, 2, 4), sched.weekdays)
    assertEquals("T2, T4, T6", formatWeekdaysVi(sched.weekdays))

    val comp = parsed.compoundRules!!.first()
    assertEquals("cr_1", comp.ruleId)
    assertEquals("AND", comp.logic)
    assertEquals("temp_sensor", comp.conditions.first().source)
    assertEquals("garden_pump", comp.actions.first().deviceId)
  }

  @Test
  fun snapshotParser_logsDashboardDerivesRealResultStatus() {
    val json = """
      {
        "ok": true,
        "server_time_vn": "12:00:00 PM (GMT+7)",
        "total_logs": 2,
        "audit_logs": [
          {"time_vn": "12:00:01", "event": "Bật đèn", "actor": "Owner", "detail": "OK", "level": "INFO", "category": "DEVICE"},
          {"time_vn": "12:00:02", "event": "Mở cửa bị chặn", "actor": "Guest", "detail": "RBAC DENIED", "level": "ERROR", "category": "SECURITY"}
        ],
        "knowledge_base": [
          {"id": "kb_1", "topic": "WiFi", "content": "Kết nối Tailscale", "keywords": "wifi", "min_tier": 3}
        ]
      }
    """.trimIndent()
    val parsed = SnapshotParser.parseLogsDashboard(json)
    assertNotNull(parsed)
    assertEquals(2, parsed!!.auditLogs.size)
    assertEquals("Thành công", parsed.auditLogs[0].resultLabel)
    assertEquals("Thất bại", parsed.auditLogs[1].resultLabel)
    assertEquals(1, parsed.knowledgeBase.size)
  }

  @Test
  fun serverHttpClient_defaultsAndEmulatorFallback() {
    val client = ServerHttpClient(allowLocalDebugFallback = true)
    assertEquals("https://desktop-iavbgcd.tail3020d6.ts.net", ServerHttpClient.DEFAULT_PRIMARY_BASE)
    val bases = client.candidateBases()
    assertEquals("https://desktop-iavbgcd.tail3020d6.ts.net", bases.first())
    assertTrue(bases.contains("http://10.0.2.2:8088"))
    assertTrue(bases.contains("http://127.0.0.1:8088"))
    assertEquals(
      "wss://desktop-iavbgcd.tail3020d6.ts.net/ws?ticket=abc",
      ServerHttpClient.toWebSocketUrl("https://desktop-iavbgcd.tail3020d6.ts.net", "/ws?ticket=abc"),
    )
    assertEquals(
      "ws://10.0.2.2:8088/ws?ticket=abc",
      ServerHttpClient.toWebSocketUrl("http://10.0.2.2:8088", "/ws?ticket=abc"),
    )
  }

  @Test
  fun echoGuard_suppressesPlaybackEchoAndAllowsLoudBargeIn() {
    val guard = AndroidEchoGuard()
    guard.notePlaybackQueued(durationMs = 2000L, nowMs = 1000L)

    // Quiet echo (~0.01 RMS) must be suppressed during playback
    val echoFrame = ShortArray(320) { 330 }
    val suppressed = guard.evaluateMicFrame(echoFrame, nowMs = 1200L, frameDurationMs = 20L)
    assertFalse(suppressed.allowSend)
    assertTrue(suppressed.playbackActive)

    // Loud user speech (~0.25 RMS) sustained >= 250ms triggers barge-in
    val loudFrame = ShortArray(320) { 8200 }
    var triggered = false
    for (step in 0 until 15) {
      val res = guard.evaluateMicFrame(loudFrame, nowMs = 1500L + step * 20L, frameDurationMs = 20L)
      if (res.bargeInTriggered) {
        triggered = true
        assertTrue(res.allowSend)
        break
      }
    }
    assertTrue(triggered)
    assertFalse(guard.isPlaybackActive(nowMs = 1900L))
  }

  @Test
  fun deviceSyncReconciler_freshClientEpochAndClockSkewCompensation() {
    val first = DeviceSyncReconciler()
    val second = DeviceSyncReconciler()
    assertTrue(first.clientId != second.clientId)
    val i1 = first.beginToggleIntent("main_door", desiredOn = true, nowMs = 10_000L)
    val i2 = second.beginToggleIntent("main_door", desiredOn = true, nowMs = 10_000L)
    assertEquals(1L, i1.clientSeq)
    assertEquals(1L, i2.clientSeq)

    // Simulate server snapshot 5,000ms ahead of phone clock
    val serverTsMs = 15_000L
    second.reconcileSnapshot(
      revisionSeq = 10L,
      devices = listOf(
        ReconciledDeviceInput("living_room_light", "OFF", version = 2L, lastClientSeq = 5L, lastClientId = "web_1", lastClientTsMs = serverTsMs),
      ),
      serverTimestampMs = serverTsMs,
      nowMs = 10_000L,
    )
    val tap1 = second.beginToggleIntent("living_room_light", desiredOn = true, nowMs = 10_010L)
    val tap2 = second.beginToggleIntent("living_room_light", desiredOn = false, nowMs = 10_020L)
    assertTrue(tap1.clientTsMs > serverTsMs)
    assertTrue(tap2.clientTsMs > tap1.clientTsMs)
  }
}
