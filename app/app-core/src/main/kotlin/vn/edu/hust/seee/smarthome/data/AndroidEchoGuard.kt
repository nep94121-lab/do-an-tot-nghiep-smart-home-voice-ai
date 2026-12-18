package vn.edu.hust.seee.smarthome.data

import kotlin.math.max
import kotlin.math.min
import kotlin.math.sqrt

data class EchoGuardEvaluation(
  val allowSend: Boolean,
  val bargeInTriggered: Boolean,
  val rms: Float,
  val isSpeech: Boolean,
  val playbackActive: Boolean,
)

/**
 * Reference-aware client-side Echo Guard + Barge-in gate matching web/js/voice_echo_guard.js.
 * Prevents speaker TTS Aoede playback from looping back into the 16kHz mic stream
 * while still allowing deliberate user barge-in when speech energy clearly exceeds echo.
 */
class AndroidEchoGuard(
  private val tailHoldMs: Long = 400L,
  private val bargeInHoldMs: Long = 250L,
  private val bargeInMinRms: Float = 0.038f,
  private val bargeInEchoRatio: Float = 1.85f,
  private val bargeInFloorRatio: Float = 3.0f,
  private val gapToleranceMs: Long = 140L,
  private val warmupMs: Long = 340L,
  private val warmupNearRms: Float = 0.095f,
) {
  private var playbackStartMs: Long = 0L
  private var playbackEndMs: Long = 0L
  private var estimatedEchoRms: Float = 0.008f
  private var ambientNoiseFloorRms: Float = 0.002f
  private var bargeInAccumMs: Long = 0L
  private var bargeInMissMs: Long = 0L
  private var bargeInActive: Boolean = false

  @Synchronized
  fun notePlaybackQueued(durationMs: Long, nowMs: Long = System.currentTimeMillis()) {
    val dur = max(0L, durationMs)
    val wasPlaying = playbackEndMs > nowMs
    val base = if (wasPlaying) playbackEndMs else nowMs
    if (!wasPlaying) {
      playbackStartMs = base
      bargeInActive = false
      bargeInAccumMs = 0L
      bargeInMissMs = 0L
    }
    playbackEndMs = base + dur
  }

  @Synchronized
  fun clearPlayback() {
    playbackStartMs = 0L
    playbackEndMs = 0L
    bargeInActive = false
    bargeInAccumMs = 0L
    bargeInMissMs = 0L
  }

  @Synchronized
  fun isPlaybackActive(nowMs: Long = System.currentTimeMillis()): Boolean {
    return playbackEndMs > 0L && nowMs < playbackEndMs + tailHoldMs
  }

  @Synchronized
  fun evaluateMicFrame(
    pcm16Samples: ShortArray,
    sampleCount: Int = pcm16Samples.size,
    nowMs: Long = System.currentTimeMillis(),
    frameDurationMs: Long = 20L,
  ): EchoGuardEvaluation {
    val n = min(sampleCount, pcm16Samples.size)
    if (n <= 0) {
      return EchoGuardEvaluation(
        allowSend = false,
        bargeInTriggered = false,
        rms = 0f,
        isSpeech = false,
        playbackActive = isPlaybackActive(nowMs),
      )
    }
    var sumSq = 0.0
    for (i in 0 until n) {
      val s = pcm16Samples[i].toDouble() / 32768.0
      sumSq += s * s
    }
    val rms = sqrt(sumSq / n.toDouble()).toFloat()
    val playingOrTail = isPlaybackActive(nowMs)

    if (!playingOrTail) {
      val speechThresh = min(0.04f, max(0.0045f, ambientNoiseFloorRms * 2.2f))
      val isSpeech = rms > speechThresh
      if (!isSpeech) {
        ambientNoiseFloorRms = min(0.012f, ambientNoiseFloorRms * 0.92f + rms * 0.08f)
      }
      bargeInActive = false
      bargeInAccumMs = 0L
      bargeInMissMs = 0L
      return EchoGuardEvaluation(
        allowSend = true,
        bargeInTriggered = false,
        rms = rms,
        isSpeech = isSpeech,
        playbackActive = false,
      )
    }

    // While AI is speaking (or in tail hold): track echo envelope unless user already barged in.
    if (bargeInActive) {
      return EchoGuardEvaluation(
        allowSend = true,
        bargeInTriggered = false,
        rms = rms,
        isSpeech = rms > max(0.006f, ambientNoiseFloorRms * 2.0f),
        playbackActive = true,
      )
    }

    val elapsedInPlayback = max(0L, nowMs - playbackStartMs)
    val inWarmup = elapsedInPlayback < warmupMs
    val requiredBargeRms = max(
      if (inWarmup) warmupNearRms else bargeInMinRms,
      max(estimatedEchoRms * bargeInEchoRatio, ambientNoiseFloorRms * bargeInFloorRatio),
    )

    if (rms >= requiredBargeRms) {
      bargeInAccumMs += max(10L, frameDurationMs)
      bargeInMissMs = 0L
      if (bargeInAccumMs >= bargeInHoldMs) {
        bargeInActive = true
        clearPlayback()
        return EchoGuardEvaluation(
          allowSend = true,
          bargeInTriggered = true,
          rms = rms,
          isSpeech = true,
          playbackActive = false,
        )
      }
    } else {
      bargeInMissMs += max(10L, frameDurationMs)
      if (bargeInMissMs > gapToleranceMs) {
        bargeInAccumMs = 0L
      }
      // Update echo level estimate slowly from suppressed echo frames.
      estimatedEchoRms = min(0.075f, max(0.004f, estimatedEchoRms * 0.88f + rms * 0.12f))
    }

    return EchoGuardEvaluation(
      allowSend = false,
      bargeInTriggered = false,
      rms = rms,
      isSpeech = false,
      playbackActive = true,
    )
  }

  companion object {
    fun computePcm16Rms(samples: ShortArray, count: Int = samples.size): Float {
      val n = min(count, samples.size)
      if (n <= 0) return 0f
      var sumSq = 0.0
      for (i in 0 until n) {
        val s = samples[i].toDouble() / 32768.0
        sumSq += s * s
      }
      return sqrt(sumSq / n.toDouble()).toFloat()
    }
  }
}
