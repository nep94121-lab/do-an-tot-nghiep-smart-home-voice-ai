package vn.edu.hust.seee.smarthome.data

import java.util.UUID

data class DeviceToggleIntent(
  val deviceId: String,
  val desiredOn: Boolean,
  val clientId: String,
  val clientSeq: Long,
  val requestId: String,
  val targetState: String,
  val action: String,
  val clientTsMs: Long = System.currentTimeMillis(),
)

data class ReconciledDeviceInput(
  val id: String,
  val state: String,
  val version: Long,
  val lastClientSeq: Long,
  val lastClientId: String,
  val lastClientTsMs: Long = 0L,
)

private data class DeviceControlTracker(
  var seq: Long = 0L,
  var lastConfirmedSeq: Long = 0L,
  var lastVersion: Long = 0L,
  var serverKnownVersion: Long = 0L,
  var serverKnownRevisionSeq: Long = 0L,
  var desiredOn: Boolean = false,
  var confirmedOn: Boolean = false,
  var pendingCount: Int = 0,
  var pendingExpiresAtMs: Long = 0L,
)

/**
 * Prevents optimistic toggle flicker across rapid multi-taps, REST responses,
 * WebSocket broadcasts, and SSE snapshots by matching client_id, client_seq,
 * device version, and snapshot revision_seq.
 */
class DeviceSyncReconciler(
  val clientId: String = "android_${UUID.randomUUID().toString().replace("-", "").take(12)}",
) {
  private val trackers = LinkedHashMap<String, DeviceControlTracker>()
  private var lastRevisionSeq: Long = 0L
  private var maxObservedServerTsMs: Long = 0L
  private var lastSentTsMs: Long = 0L

  @Synchronized
  fun observeServerTimestampMs(tsMs: Long) {
    if (tsMs > maxObservedServerTsMs) {
      maxObservedServerTsMs = tsMs
    }
  }

  @Synchronized
  fun beginToggleIntent(
    deviceId: String,
    desiredOn: Boolean,
    nowMs: Long = System.currentTimeMillis(),
  ): DeviceToggleIntent {
    val tracker = trackers.getOrPut(deviceId) { DeviceControlTracker() }
    tracker.seq += 1L
    tracker.desiredOn = desiredOn
    tracker.pendingCount += 1
    tracker.pendingExpiresAtMs = nowMs + 4500L
    val safeTsMs = maxOf(nowMs, maxObservedServerTsMs + 50L, lastSentTsMs + 1L)
    lastSentTsMs = safeTsMs
    val targetState = if (deviceId == "main_door") {
      if (desiredOn) "OPEN" else "CLOSED"
    } else {
      if (desiredOn) "ON" else "OFF"
    }
    val action = if (deviceId == "main_door") {
      if (desiredOn) "open" else "close"
    } else {
      if (desiredOn) "turn_on" else "turn_off"
    }
    val reqId = "${clientId}_${deviceId}_${tracker.seq}"
    return DeviceToggleIntent(
      deviceId = deviceId,
      desiredOn = desiredOn,
      clientId = clientId,
      clientSeq = tracker.seq,
      requestId = reqId,
      targetState = targetState,
      action = action,
      clientTsMs = safeTsMs,
    )
  }

  @Synchronized
  fun onRestToggleResult(
    deviceId: String,
    sentSeq: Long,
    ok: Boolean,
    serverState: String? = null,
    deviceVersion: Long = 0L,
    revisionSeq: Long = 0L,
    serverTimestampMs: Long = 0L,
  ): Boolean? {
    observeServerTimestampMs(serverTimestampMs)
    val tracker = trackers.getOrPut(deviceId) { DeviceControlTracker() }
    if (tracker.pendingCount > 0) {
      tracker.pendingCount -= 1
    }
    if (revisionSeq > lastRevisionSeq) {
      lastRevisionSeq = revisionSeq
    }
    if (!ok) {
      if (tracker.pendingCount == 0) {
        tracker.desiredOn = tracker.confirmedOn
      }
      return tracker.confirmedOn
    }
    if (sentSeq > tracker.lastConfirmedSeq) {
      tracker.lastConfirmedSeq = sentSeq
    }
    if (deviceVersion > tracker.lastVersion) {
      tracker.lastVersion = deviceVersion
    }
    if (!serverState.isNullOrBlank() && tracker.pendingCount == 0 && sentSeq >= tracker.seq) {
      val on = isStateActive(serverState)
      tracker.confirmedOn = on
      tracker.desiredOn = on
    }
    return null
  }

  @Synchronized
  fun reconcileSnapshot(
    revisionSeq: Long,
    devices: List<ReconciledDeviceInput>,
    forceBoardResync: Boolean = false,
    nowMs: Long = System.currentTimeMillis(),
    serverTimestampMs: Long = 0L,
  ): Map<String, Boolean> {
    observeServerTimestampMs(serverTimestampMs)
    val isStaleRevision = !forceBoardResync &&
      revisionSeq > 0L &&
      lastRevisionSeq > 0L &&
      revisionSeq < lastRevisionSeq
    if (revisionSeq > lastRevisionSeq) {
      lastRevisionSeq = revisionSeq
    }

    val result = LinkedHashMap<String, Boolean>()
    for (dev in devices) {
      observeServerTimestampMs(dev.lastClientTsMs)
      val tracker = trackers.getOrPut(dev.id) {
        val initOn = isStateActive(dev.state)
        DeviceControlTracker(desiredOn = initOn, confirmedOn = initOn)
      }
      val incomingOn = isStateActive(dev.state)
      val sameClient = dev.lastClientId.isNotBlank() && dev.lastClientId == clientId

      if (forceBoardResync) {
        tracker.pendingCount = 0
        tracker.pendingExpiresAtMs = 0L
        tracker.confirmedOn = incomingOn
        tracker.desiredOn = incomingOn
        if (dev.version > tracker.lastVersion) tracker.lastVersion = dev.version
        if (dev.version > tracker.serverKnownVersion) tracker.serverKnownVersion = dev.version
        if (revisionSeq > tracker.serverKnownRevisionSeq) tracker.serverKnownRevisionSeq = revisionSeq
        result[dev.id] = incomingOn
        continue
      }

      if (tracker.pendingCount > 0 && nowMs > tracker.pendingExpiresAtMs) {
        tracker.pendingCount = 0
      }
      val hasPending = tracker.pendingCount > 0

      if (
        !isStaleRevision &&
        (dev.version > tracker.serverKnownVersion ||
          (revisionSeq > tracker.serverKnownRevisionSeq && dev.version >= tracker.serverKnownVersion))
      ) {
        if (dev.version > tracker.serverKnownVersion) tracker.serverKnownVersion = dev.version
        if (revisionSeq > tracker.serverKnownRevisionSeq) tracker.serverKnownRevisionSeq = revisionSeq
        tracker.confirmedOn = incomingOn
      }

      if (isStaleRevision) {
        result[dev.id] = if (hasPending) tracker.desiredOn else tracker.confirmedOn
        continue
      }

      if (hasPending && !(sameClient && dev.lastClientSeq >= tracker.seq)) {
        result[dev.id] = tracker.desiredOn
        continue
      }

      if (dev.version > 0L && tracker.lastVersion > 0L && dev.version < tracker.lastVersion) {
        result[dev.id] = if (hasPending) tracker.desiredOn else tracker.confirmedOn
        continue
      }

      if (
        sameClient &&
        tracker.lastConfirmedSeq > 0L &&
        dev.lastClientSeq in 1L until tracker.lastConfirmedSeq &&
        dev.version <= tracker.lastVersion
      ) {
        result[dev.id] = tracker.desiredOn
        continue
      }

      tracker.confirmedOn = incomingOn
      if (!hasPending) {
        tracker.desiredOn = incomingOn
        if (sameClient && dev.lastClientSeq > tracker.seq) {
          tracker.seq = dev.lastClientSeq
        }
      }
      if (sameClient && dev.lastClientSeq > tracker.lastConfirmedSeq) {
        tracker.lastConfirmedSeq = dev.lastClientSeq
      }
      if (dev.version > tracker.lastVersion) {
        tracker.lastVersion = dev.version
      }
      result[dev.id] = if (hasPending) tracker.desiredOn else incomingOn
    }
    return result
  }

  @Synchronized
  fun reset() {
    trackers.clear()
    lastRevisionSeq = 0L
    maxObservedServerTsMs = 0L
    lastSentTsMs = 0L
  }

  companion object {
    fun isStateActive(state: String?): Boolean {
      val s = state?.trim()?.uppercase().orEmpty()
      return s == "ON" || s == "OPEN"
    }
  }
}
