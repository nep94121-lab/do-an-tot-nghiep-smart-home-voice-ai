package vn.edu.hust.seee.smarthome.data

import java.util.Locale
import org.json.JSONArray
import org.json.JSONObject
import vn.edu.hust.seee.smarthome.ui.main.models.AuditLogEntry
import vn.edu.hust.seee.smarthome.ui.main.models.AutomationRuleItem
import vn.edu.hust.seee.smarthome.ui.main.models.AwayPolicyConfig
import vn.edu.hust.seee.smarthome.ui.main.models.BoardHealthState
import vn.edu.hust.seee.smarthome.ui.main.models.ClockScheduleItem
import vn.edu.hust.seee.smarthome.ui.main.models.CompoundActionItem
import vn.edu.hust.seee.smarthome.ui.main.models.CompoundConditionItem
import vn.edu.hust.seee.smarthome.ui.main.models.CompoundRuleItem
import vn.edu.hust.seee.smarthome.ui.main.models.CountdownTimerItem
import vn.edu.hust.seee.smarthome.ui.main.models.CustomSceneItem
import vn.edu.hust.seee.smarthome.ui.main.models.CustomSceneStep
import vn.edu.hust.seee.smarthome.ui.main.models.FamilyMemberEntry
import vn.edu.hust.seee.smarthome.ui.main.models.GuestInviteItem
import vn.edu.hust.seee.smarthome.ui.main.models.HardwareDevice
import vn.edu.hust.seee.smarthome.ui.main.models.KnowledgeBaseEntry
import vn.edu.hust.seee.smarthome.ui.main.models.formatWeekdaysVi

data class ParsedSnapshot(
  val authenticated: Boolean?,
  val currentTier: Int?,
  val currentUserName: String?,
  val currentUserEmail: String?,
  val revisionSeq: Long,
  val houseMode: String?,
  val boardHealth: BoardHealthState?,
  val offlineLockedDevices: List<String>,
  val devices: List<ReconciledDeviceInput>,
  val deviceBoardOnline: Map<String, Boolean>,
  val deviceLastSeenVi: Map<String, String>,
  val allowedDeviceIds: List<String>,
  val temperature: Double?,
  val humidity: Int?,
  val soilMoisture: Int?,
  val soundDetected: Boolean?,
  val soundEventCount: Int?,
  val timers: List<CountdownTimerItem>?,
  val schedules: List<ClockScheduleItem>?,
  val automationRules: List<AutomationRuleItem>?,
  val compoundRules: List<CompoundRuleItem>?,
  val customScenes: List<CustomSceneItem>?,
  val awayPolicy: AwayPolicyConfig? = null,
  val serverTimestampMs: Long = 0L,
)

data class ParsedLogsDashboard(
  val auditLogs: List<AuditLogEntry>,
  val knowledgeBase: List<KnowledgeBaseEntry>,
  val serverTimeVn: String,
  val totalLogs: Int,
)

object SnapshotParser {
  fun canonicalHardwareDevices(): List<HardwareDevice> = listOf(
    HardwareDevice(
      serverId = "living_room_light",
      name = "Đèn phòng khách",
      pinInfo = "Phòng khách",
      icon = "lamp",
      onLabel = "Đang bật",
      offLabel = "Đang tắt",
      gpioLabel = "D0 / GPIO16",
    ),
    HardwareDevice(
      serverId = "bedroom_light",
      name = "Đèn phòng ngủ",
      pinInfo = "Phòng ngủ",
      icon = "lamp",
      onLabel = "Đang bật",
      offLabel = "Đang tắt",
      gpioLabel = "D4 / GPIO2",
    ),
    HardwareDevice(
      serverId = "speaker_amp",
      name = "Nguồn mạch loa PAM8403",
      pinInfo = "Phòng khách",
      icon = "speaker",
      onLabel = "Đang bật",
      offLabel = "Đang tắt",
      gpioLabel = "D7 / GPIO13 · PWM D3",
    ),
    HardwareDevice(
      serverId = "main_door",
      name = "Cửa chính",
      pinInfo = "Lối vào",
      icon = "door",
      onLabel = "Đang mở",
      offLabel = "Đang khóa",
      gpioLabel = "D1 / GPIO5",
    ),
    HardwareDevice(
      serverId = "alarm_siren",
      name = "Còi báo động",
      pinInfo = "Toàn nhà",
      icon = "bell",
      onLabel = "Đang bật",
      offLabel = "Đang tắt",
      gpioLabel = "D8 / GPIO15",
    ),
    HardwareDevice(
      serverId = "garden_pump",
      name = "Máy bơm tưới cây",
      pinInfo = "Sân vườn",
      icon = "drop",
      onLabel = "Đang bật",
      offLabel = "Đang tắt",
      gpioLabel = "D6 / GPIO12",
    ),
  )

  fun parseServerSnapshot(jsonStr: String): ParsedSnapshot? {
    val raw = try {
      JSONObject(jsonStr)
    } catch (_: Exception) {
      return null
    }
    val root = raw.optJSONObject("snapshot") ?: raw
    val authenticated = if (root.has("authenticated")) root.optBoolean("authenticated", true) else null
    val curTier = root.optInt("current_tier", 0).takeIf { it in 1..3 }
    val userName = root.optString("current_user_name", "").trim().ifBlank { null }
    val userEmail = root.optString("current_user_email", "").trim().ifBlank { null }
    val revSeq = maxOf(
      root.optLong("revision_seq", 0L),
      root.optLong("state_revision", 0L),
    )
    val revTsNs = root.optLong("revision_ts_ns", 0L)
    val serverTimestampMs = if (revTsNs > 0L) revTsNs / 1_000_000L else 0L
    val houseMode = root.optString("house_mode", "").trim().uppercase(Locale.ROOT)
      .takeIf { it == "HOME" || it == "AWAY" }

    val lockedArr = root.optJSONArray("offline_locked_devices")
    val lockedList = if (lockedArr != null) {
      (0 until lockedArr.length()).mapNotNull { idx ->
        lockedArr.optString(idx, "").trim().takeIf { it.isNotEmpty() }
      }
    } else {
      emptyList()
    }

    val bhObj = root.optJSONObject("board_health")
    val boardHealth = bhObj?.let { bh ->
      val online = bh.optBoolean("online", true)
      BoardHealthState(
        nodeId = bh.optString("node_id", "esp8266_node_01").ifBlank { "esp8266_node_01" },
        online = online,
        statusVi = bh.optString("status_vi").ifBlank {
          if (online) "Đang kết nối" else "Mất kết nối"
        },
        lastSeenVi = bh.optString("last_seen_vi", "").trim(),
        offlineResyncCount = bh.optInt("offline_resync_count", 0),
        wifiRssiDbm = if (bh.has("wifi_rssi_dbm") && !bh.isNull("wifi_rssi_dbm")) {
          bh.optInt("wifi_rssi_dbm")
        } else {
          null
        },
        offlineLockedDevices = if (lockedList.isNotEmpty()) lockedList else listOf("main_door", "alarm_siren"),
      )
    }

    val devArr = root.optJSONArray("devices")
    val devices = mutableListOf<ReconciledDeviceInput>()
    val devOnlineMap = LinkedHashMap<String, Boolean>()
    val devLastSeenMap = LinkedHashMap<String, String>()
    if (devArr != null) {
      for (i in 0 until devArr.length()) {
        val obj = devArr.optJSONObject(i) ?: continue
        val id = obj.optString("id", "").trim()
        val st = obj.optString("state", "").trim()
        if (id.isEmpty()) continue
        devices.add(
          ReconciledDeviceInput(
            id = id,
            state = st,
            version = obj.optLong("version", 0L),
            lastClientSeq = obj.optLong("last_client_seq", 0L),
            lastClientId = obj.optString("last_client_id", "").trim(),
            lastClientTsMs = obj.optLong("last_client_ts_ms", 0L),
          )
        )
        if (obj.has("board_online")) {
          devOnlineMap[id] = obj.optBoolean("board_online", boardHealth?.online ?: true)
        }
        val ls = obj.optString("last_seen_vi", "").trim()
        if (ls.isNotEmpty()) devLastSeenMap[id] = ls
      }
    }

    val allowedArr = root.optJSONArray("allowed_device_ids")
    val allowedIds = if (allowedArr != null) {
      (0 until allowedArr.length()).mapNotNull { i ->
        allowedArr.optString(i, "").trim().takeIf { it.isNotEmpty() }
      }
    } else {
      devices.map { it.id }
    }

    val mqttObj = root.optJSONObject("mqtt")
    val sensorsObj = root.optJSONObject("sensors")
    val dhtObj = mqttObj?.optJSONObject("dht11_telemetry") ?: sensorsObj?.optJSONObject("dht11")
    val soilObj = mqttObj?.optJSONObject("soil_moisture_telemetry") ?: sensorsObj?.optJSONObject("soil")
    val soundObj = mqttObj?.optJSONObject("sound_telemetry") ?: sensorsObj?.optJSONObject("sound")

    val temp = dhtObj?.takeIf { it.has("temp_c") && !it.isNull("temp_c") }?.optDouble("temp_c")
    val hum = dhtObj?.takeIf { it.has("humidity_pct") && !it.isNull("humidity_pct") }?.optDouble("humidity_pct")?.toInt()
    val soil = soilObj?.takeIf { it.has("soil_moisture_pct") && !it.isNull("soil_moisture_pct") }?.optDouble("soil_moisture_pct")?.toInt()
    val soundDetected = soundObj?.takeIf { it.has("sound_detected") }?.optBoolean("sound_detected")
    val soundCount = soundObj?.takeIf { it.has("event_count") }?.optInt("event_count")

    val timers = root.optJSONArray("timers")?.let { parseTimers(it) }
    val schedules = root.optJSONArray("schedules")?.let { parseSchedules(it) }
    val rules = root.optJSONArray("automation_rules")?.let { parseRules(it) }
    val compoundRules = root.optJSONArray("compound_rules")?.let { parseCompoundRules(it) }
    val scenes = (root.optJSONArray("scenes") ?: root.optJSONArray("custom_commands"))?.let { parseScenes(it) }
    val awayPolicy = parseAwayPolicy(root.optJSONObject("away_policy"))

    return ParsedSnapshot(
      authenticated = authenticated,
      currentTier = curTier,
      currentUserName = userName,
      currentUserEmail = userEmail,
      revisionSeq = revSeq,
      houseMode = houseMode,
      boardHealth = boardHealth,
      offlineLockedDevices = lockedList,
      devices = devices,
      deviceBoardOnline = devOnlineMap,
      deviceLastSeenVi = devLastSeenMap,
      allowedDeviceIds = allowedIds,
      temperature = temp,
      humidity = hum,
      soilMoisture = soil,
      soundDetected = soundDetected,
      soundEventCount = soundCount,
      timers = timers,
      schedules = schedules,
      automationRules = rules,
      compoundRules = compoundRules,
      customScenes = scenes,
      awayPolicy = awayPolicy,
      serverTimestampMs = serverTimestampMs,
    )
  }

  fun parseAwayPolicy(obj: JSONObject?): AwayPolicyConfig? {
    if (obj == null) return null
    val defaults = AwayPolicyConfig()
    val lockGuest = obj.optBoolean("lock_guest_tier3", defaults.lockGuestTier3)
    val autoClose = if (obj.has("auto_close_devices") && !obj.isNull("auto_close_devices")) {
      val arr = obj.optJSONArray("auto_close_devices")
      if (arr != null) {
        (0 until arr.length()).mapNotNull { idx ->
          arr.optString(idx, "").trim().takeIf { it.isNotEmpty() }
        }
      } else {
        defaults.autoCloseDevices
      }
    } else {
      defaults.autoCloseDevices
    }
    return AwayPolicyConfig(
      lockGuestTier3 = lockGuest,
      autoCloseDevices = autoClose,
    )
  }

  private fun parseTimers(arr: JSONArray): List<CountdownTimerItem> {
    val out = mutableListOf<CountdownTimerItem>()
    for (i in 0 until arr.length()) {
      val obj = arr.optJSONObject(i) ?: continue
      val id = obj.optString("id").ifBlank { obj.optString("timer_id") }
      val devId = obj.optString("device_id")
      if (id.isBlank() && devId.isBlank()) continue
      val devName = obj.optString("device_name").ifBlank { devId }
      val act = obj.optString("action", "turn_on").lowercase(Locale.ROOT)
      val targetOn = act == "turn_on" || act == "open"
      val remSec = obj.optDouble("remaining_seconds", 0.0).toInt().coerceAtLeast(0)
      out.add(
        CountdownTimerItem(
          id = id.ifBlank { "${devId}_$i" },
          deviceId = devId,
          deviceName = devName,
          targetStateOn = targetOn,
          remainingSeconds = remSec,
          action = act,
          actionVi = obj.optString("action_vi").ifBlank { if (targetOn) "Bật" else "Tắt" },
          remainingLabel = obj.optString("remaining_label"),
          repeat = obj.optString("repeat", "once"),
          targetVnTime = obj.optString("target_vn_time"),
          reason = obj.optString("reason"),
          label = obj.optString("label"),
          ownerId = obj.optString("owner_id").ifBlank { obj.optString("owner_user_id") },
          ownerName = obj.optString("owner_name"),
          ownerTier = obj.optInt("owner_tier", 1),
        )
      )
    }
    return out
  }

  private fun parseSchedules(arr: JSONArray): List<ClockScheduleItem> {
    val out = mutableListOf<ClockScheduleItem>()
    for (i in 0 until arr.length()) {
      val obj = arr.optJSONObject(i) ?: continue
      val sid = obj.optString("schedule_id").ifBlank { obj.optString("id") }
      if (sid.isBlank()) continue
      val devId = obj.optString("device_id")
      val devName = obj.optString("device_name").ifBlank { devId }
      val act = obj.optString("action", "turn_on").lowercase(Locale.ROOT)
      val wdArr = obj.optJSONArray("weekdays")
      val weekdays = if (wdArr != null) {
        (0 until wdArr.length()).mapNotNull { idx ->
          val d = wdArr.optInt(idx, -1)
          d.takeIf { it in 0..6 }
        }.distinct().sorted()
      } else {
        emptyList()
      }
      val rawType = obj.optString("schedule_type", obj.optString("repeat", "once")).lowercase(Locale.ROOT)
      val effectiveType = if (weekdays.isNotEmpty() && rawType == "daily") "weekly" else rawType
      val wdLabel = obj.optString("weekdays_vi", "").ifBlank { formatWeekdaysVi(weekdays) }
      out.add(
        ClockScheduleItem(
          id = obj.optString("id").ifBlank { sid },
          scheduleId = sid,
          deviceId = devId,
          deviceName = devName,
          action = act,
          actionVi = obj.optString("action_vi"),
          timeHhmm = obj.optString("time_hhmm"),
          scheduleType = effectiveType,
          weekdays = weekdays,
          weekdaysLabel = wdLabel,
          runDateVn = obj.optString("run_date_vn"),
          timezone = obj.optString("timezone", "Asia/Saigon"),
          enabled = obj.optBoolean("enabled", true),
          lastFiredDateVn = obj.optString("last_fired_date_vn"),
          label = obj.optString("label"),
          ownerUserId = obj.optString("owner_user_id"),
          ownerName = obj.optString("owner_name"),
          ownerTier = obj.optInt("owner_tier", 1),
        )
      )
    }
    return out
  }

  private fun parseRules(arr: JSONArray): List<AutomationRuleItem> {
    val out = mutableListOf<AutomationRuleItem>()
    for (i in 0 until arr.length()) {
      val obj = arr.optJSONObject(i) ?: continue
      val rid = obj.optString("rule_id").ifBlank { obj.optString("id") }
      if (rid.isBlank()) continue
      val wDev = obj.optString("when_device_id")
      val tDev = obj.optString("then_device_id")
      val eDev = obj.optString("else_device_id")
      out.add(
        AutomationRuleItem(
          id = obj.optString("id").ifBlank { rid },
          ruleId = rid,
          whenDeviceId = wDev,
          whenDeviceName = obj.optString("when_device_name").ifBlank { wDev },
          whenState = obj.optString("when_state", "ON"),
          thenDeviceId = tDev,
          thenDeviceName = obj.optString("then_device_name").ifBlank { tDev },
          thenAction = obj.optString("then_action", "turn_on"),
          elseDeviceId = eDev,
          elseDeviceName = obj.optString("else_device_name").ifBlank { eDev },
          elseAction = obj.optString("else_action"),
          delaySeconds = obj.optDouble("delay_seconds", 0.0),
          enabled = obj.optBoolean("enabled", true),
          label = obj.optString("label"),
          ownerUserId = obj.optString("owner_user_id"),
          ownerName = obj.optString("owner_name"),
          ownerTier = obj.optInt("owner_tier", 1),
        )
      )
    }
    return out
  }

  private fun parseCompoundRules(arr: JSONArray): List<CompoundRuleItem> {
    val out = mutableListOf<CompoundRuleItem>()
    for (i in 0 until arr.length()) {
      val obj = arr.optJSONObject(i) ?: continue
      val rid = obj.optString("rule_id").ifBlank { obj.optString("id") }
      if (rid.isBlank()) continue
      val condArr = obj.optJSONArray("conditions")
      val conds = mutableListOf<CompoundConditionItem>()
      if (condArr != null) {
        for (j in 0 until condArr.length()) {
          val c = condArr.optJSONObject(j) ?: continue
          val src = c.optString("source").ifBlank { c.optString("device_id").ifBlank { c.optString("sensor") } }
          val op = c.optString("op").ifBlank { c.optString("operator", ">=") }
          val rawVal = if (c.has("value") && !c.isNull("value")) c.opt("value")?.toString().orEmpty() else ""
          val startH = c.optString("start").ifBlank { c.optString("start_hhmm") }
          val endH = c.optString("end").ifBlank { c.optString("end_hhmm") }
          conds.add(
            CompoundConditionItem(
              source = src,
              operator = op,
              value = rawVal,
              startHhmm = startH,
              endHhmm = endH,
            )
          )
        }
      }
      val actArr = obj.optJSONArray("actions")
      val acts = parseCompoundActions(actArr)
      val elseArr = obj.optJSONArray("else_actions")
      val elseActs = parseCompoundActions(elseArr)
      val hyst = if (obj.has("hysteresis") && !obj.isNull("hysteresis")) obj.optDouble("hysteresis") else null
      out.add(
        CompoundRuleItem(
          id = obj.optString("id").ifBlank { rid },
          ruleId = rid,
          name = obj.optString("name"),
          label = obj.optString("label").ifBlank { obj.optString("summary_vi") },
          logic = obj.optString("logic", "AND").uppercase(Locale.ROOT),
          conditions = conds,
          actions = acts,
          elseActions = elseActs,
          cooldownSeconds = obj.optDouble("cooldown_seconds", 10.0),
          hysteresis = hyst,
          enabled = obj.optBoolean("enabled", true),
          ownerUserId = obj.optString("owner_user_id"),
          ownerName = obj.optString("owner_name"),
          ownerTier = obj.optInt("owner_tier", 1),
        )
      )
    }
    return out
  }

  private fun parseCompoundActions(arr: JSONArray?): List<CompoundActionItem> {
    if (arr == null) return emptyList()
    val out = mutableListOf<CompoundActionItem>()
    for (i in 0 until arr.length()) {
      val a = arr.optJSONObject(i) ?: continue
      val dev = a.optString("device_id").trim()
      val act = a.optString("action").trim()
      if (dev.isNotEmpty() && act.isNotEmpty()) {
        out.add(CompoundActionItem(deviceId = dev, action = act))
      }
    }
    return out
  }

  private fun parseScenes(arr: JSONArray): List<CustomSceneItem> {
    val out = mutableListOf<CustomSceneItem>()
    for (i in 0 until arr.length()) {
      val obj = arr.optJSONObject(i) ?: continue
      val cid = obj.optString("command_id").ifBlank { obj.optString("id") }
      if (cid.isBlank()) continue
      val stepsArr = obj.optJSONArray("steps")
      val steps = mutableListOf<CustomSceneStep>()
      if (stepsArr != null) {
        for (j in 0 until stepsArr.length()) {
          val st = stepsArr.optJSONObject(j) ?: continue
          val sDev = st.optString("device_id")
          val sAct = st.optString("action")
          if (sDev.isNotBlank() && sAct.isNotBlank()) {
            steps.add(CustomSceneStep(deviceId = sDev, action = sAct))
          }
        }
      }
      out.add(
        CustomSceneItem(
          id = obj.optString("id").ifBlank { cid },
          commandId = cid,
          phrase = obj.optString("phrase"),
          phraseNorm = obj.optString("phrase_norm"),
          steps = steps,
          stepsSummary = obj.optString("steps_summary"),
          enabled = obj.optBoolean("enabled", true),
          ownerUserId = obj.optString("owner_user_id"),
          ownerName = obj.optString("owner_name"),
          ownerTier = obj.optInt("owner_tier", 1),
        )
      )
    }
    return out
  }

  fun deriveLogResultLabel(event: String, detail: String, level: String): String {
    val combined = "$event $detail $level".uppercase(Locale.ROOT)
    return when {
      combined.contains("BLOCK") ||
        combined.contains("DENIED") ||
        combined.contains("FAIL") ||
        combined.contains("ERROR") ||
        combined.contains("TỪ CHỐI") ||
        combined.contains("LỖI") -> "Thất bại"
      combined.contains("WARN") ||
        combined.contains("RETRY") ||
        combined.contains("THỬ LẠI") -> "Cần kiểm tra"
      else -> "Thành công"
    }
  }

  fun parseLogsDashboard(jsonStr: String): ParsedLogsDashboard? {
    val obj = try {
      JSONObject(jsonStr)
    } catch (_: Exception) {
      return null
    }
    if (!obj.optBoolean("ok", true)) return null
    val logsArr = obj.optJSONArray("audit_logs")
    val logs = mutableListOf<AuditLogEntry>()
    if (logsArr != null) {
      for (i in 0 until logsArr.length()) {
        val row = logsArr.optJSONObject(i) ?: continue
        val ev = row.optString("event", "Sự kiện")
        val det = row.optString("detail", "")
        val lvl = row.optString("level", "INFO")
        logs.add(
          AuditLogEntry(
            time = row.optString("time_vn").ifBlank { row.optString("time") },
            event = ev,
            actor = row.optString("actor").ifBlank { row.optString("user", "Hệ thống") },
            detail = det,
            level = lvl,
            category = row.optString("category", "SYSTEM"),
            resultLabel = deriveLogResultLabel(ev, det, lvl),
          )
        )
      }
    }
    val kbArr = obj.optJSONArray("knowledge_base")
    val kbItems = mutableListOf<KnowledgeBaseEntry>()
    if (kbArr != null) {
      for (i in 0 until kbArr.length()) {
        val row = kbArr.optJSONObject(i) ?: continue
        kbItems.add(
          KnowledgeBaseEntry(
            id = row.optString("id"),
            topic = row.optString("topic"),
            content = row.optString("content"),
            keywords = row.optString("keywords"),
            minTier = row.optInt("min_tier", 3),
          )
        )
      }
    }
    return ParsedLogsDashboard(
      auditLogs = logs,
      knowledgeBase = kbItems,
      serverTimeVn = obj.optString("server_time_vn", "--:--:--"),
      totalLogs = obj.optInt("total_logs", logs.size),
    )
  }

  fun parseAuthOverviewMembers(jsonStr: String): List<FamilyMemberEntry> {
    val obj = try {
      JSONObject(jsonStr)
    } catch (_: Exception) {
      return emptyList()
    }
    val out = mutableListOf<FamilyMemberEntry>()
    val seenEmails = mutableSetOf<String>()
    val accountsArr = obj.optJSONArray("accounts")
    if (accountsArr != null) {
      for (i in 0 until accountsArr.length()) {
        val acc = accountsArr.optJSONObject(i) ?: continue
        val email = acc.optString("email", "").trim()
        val id = acc.optString("account_id").ifBlank { acc.optString("id") }
        val tier = acc.optInt("tier", 3)
        val active = acc.optBoolean("permission_active", acc.optBoolean("active", true))
        val name = acc.optString("display_name").ifBlank { email.substringBefore("@") }
        if (email.isNotBlank()) seenEmails.add(email.lowercase(Locale.ROOT))
        out.add(
          FamilyMemberEntry(
            id = id,
            email = email,
            displayName = name,
            tier = tier,
            role = acc.optString("role").ifBlank { if (tier == 1) "ADMIN" else if (tier == 2) "MEMBER" else "CHILD_GUEST" },
            active = active,
            source = acc.optString("source", "account"),
          )
        )
      }
    }
    val allowArr = obj.optJSONArray("family_email_allowlist") ?: obj.optJSONArray("allowlist")
    if (allowArr != null) {
      for (i in 0 until allowArr.length()) {
        val item = allowArr.opt(i)
        when (item) {
          is JSONObject -> {
            val email = item.optString("email", "").trim()
            if (email.isNotBlank() && email.lowercase(Locale.ROOT) !in seenEmails) {
              seenEmails.add(email.lowercase(Locale.ROOT))
              val tier = item.optInt("tier", item.optInt("target_tier", 2))
              out.add(
                FamilyMemberEntry(
                  id = email,
                  email = email,
                  displayName = item.optString("display_name").ifBlank { email.substringBefore("@") },
                  tier = tier,
                  role = if (tier == 2) "MEMBER" else "CHILD_GUEST",
                  active = item.optBoolean("active", true),
                  source = "allowlist",
                )
              )
            }
          }
          is String -> {
            val email = item.trim()
            if (email.isNotBlank() && email.lowercase(Locale.ROOT) !in seenEmails) {
              seenEmails.add(email.lowercase(Locale.ROOT))
              out.add(
                FamilyMemberEntry(
                  id = email,
                  email = email,
                  displayName = email.substringBefore("@"),
                  tier = 2,
                  role = "MEMBER",
                  active = true,
                  source = "allowlist",
                )
              )
            }
          }
        }
      }
    }
    return out
  }

  fun parseGuestInvitesList(jsonStr: String): List<GuestInviteItem> {
    val obj = try {
      JSONObject(jsonStr)
    } catch (_: Exception) {
      return emptyList()
    }
    val arr = obj.optJSONArray("invites") ?: return emptyList()
    val out = mutableListOf<GuestInviteItem>()
    for (i in 0 until arr.length()) {
      val row = arr.optJSONObject(i) ?: continue
      val iid = row.optString("invite_id").ifBlank { row.optString("jti") }
      if (iid.isBlank()) continue
      out.add(
        GuestInviteItem(
          inviteId = iid,
          tier = row.optInt("tier", 3),
          guestName = row.optString("guest_name", ""),
          durationCode = row.optString("duration_code", "1d"),
          durationLabel = row.optString("duration_label", ""),
          createdAtEpochSec = row.optDouble("created_at", 0.0),
          expiresAtEpochSec = row.optDouble("expires_at", 0.0),
          revoked = row.optBoolean("revoked", false),
          redeemCount = row.optInt("redeem_count", 0),
          url = row.optString("url", ""),
        )
      )
    }
    return out
  }
}
