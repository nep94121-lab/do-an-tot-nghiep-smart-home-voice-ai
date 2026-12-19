package vn.edu.hust.seee.smarthome.data

import android.annotation.SuppressLint
import android.media.AudioAttributes
import android.media.AudioFormat
import android.media.AudioRecord
import android.media.AudioTrack
import android.media.MediaRecorder
import android.media.audiofx.AutomaticGainControl
import android.util.Base64
import android.util.Log
import java.nio.ByteBuffer
import java.nio.ByteOrder
import java.util.concurrent.atomic.AtomicBoolean
import kotlin.math.abs
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.isActive
import kotlinx.coroutines.launch

/**
 * Handles real-time 16kHz PCM AudioRecord mic streaming and 24kHz PCM AudioTrack.MODE_STREAM
 * Aoede playback with reference-aware Echo Guard & barge-in interruption.
 */
class VoiceAudioEngine(
  val echoGuard: AndroidEchoGuard = AndroidEchoGuard(),
) {
  companion object {
    const val MIC_SAMPLE_RATE = 16000
    const val PLAYBACK_SAMPLE_RATE = 24000
    private const val FRAME_SAMPLES = 320 // 20ms @ 16kHz = 640 bytes
    private const val PRE_ROLL_MAX = 4
    private const val SILENCE_END_MS = 950L
    private const val MAX_UTTERANCE_MS = 12000L

    fun stripWavHeaderToPcm24k(wavBytes: ByteArray): ByteArray {
      if (wavBytes.size <= 44) return ByteArray(0)
      var pos = 12
      while (pos + 8 <= wavBytes.size) {
        val id = String(wavBytes, pos, 4, Charsets.US_ASCII)
        val chunkSize = (wavBytes[pos + 4].toInt() and 0xFF) or
          ((wavBytes[pos + 5].toInt() and 0xFF) shl 8) or
          ((wavBytes[pos + 6].toInt() and 0xFF) shl 16) or
          ((wavBytes[pos + 7].toInt() and 0xFF) shl 24)
        if (id == "data" && chunkSize > 0 && pos + 8 + chunkSize <= wavBytes.size) {
          return wavBytes.copyOfRange(pos + 8, pos + 8 + chunkSize)
        }
        pos += 8 + maxOf(0, chunkSize) + (chunkSize and 1)
      }
      return wavBytes.copyOfRange(44, wavBytes.size)
    }

    fun shortsToLittleEndianBytes(samples: ShortArray, count: Int): ByteArray {
      val buf = ByteBuffer.allocate(count * 2).order(ByteOrder.LITTLE_ENDIAN)
      for (i in 0 until count) {
        buf.putShort(samples[i])
      }
      return buf.array()
    }
  }

  private val playbackLock = Any()
  private var audioTrack: AudioTrack? = null
  private val recordingActive = AtomicBoolean(false)
  private var captureJob: Job? = null

  private fun ensureStreamTrack(): AudioTrack {
    synchronized(playbackLock) {
      val existing = audioTrack
      if (existing != null && existing.state == AudioTrack.STATE_INITIALIZED) {
        if (existing.playState != AudioTrack.PLAYSTATE_PLAYING) {
          existing.play()
        }
        return existing
      }
      try {
        existing?.release()
      } catch (_: Exception) {}
      val minBuf = AudioTrack.getMinBufferSize(
        PLAYBACK_SAMPLE_RATE,
        AudioFormat.CHANNEL_OUT_MONO,
        AudioFormat.ENCODING_PCM_16BIT,
      ).coerceAtLeast(9600)
      val track = AudioTrack.Builder()
        .setAudioAttributes(
          AudioAttributes.Builder()
            .setUsage(AudioAttributes.USAGE_MEDIA)
            .setContentType(AudioAttributes.CONTENT_TYPE_SPEECH)
            .build()
        )
        .setAudioFormat(
          AudioFormat.Builder()
            .setEncoding(AudioFormat.ENCODING_PCM_16BIT)
            .setSampleRate(PLAYBACK_SAMPLE_RATE)
            .setChannelMask(AudioFormat.CHANNEL_OUT_MONO)
            .build()
        )
        .setBufferSizeInBytes(minBuf * 2)
        .setTransferMode(AudioTrack.MODE_STREAM)
        .build()
      track.play()
      audioTrack = track
      return track
    }
  }

  fun writeStreamPcm24kChunk(pcmBytes: ByteArray, sourceTag: String = "aoede_stream") {
    if (pcmBytes.isEmpty()) return
    val evenLen = pcmBytes.size - (pcmBytes.size and 1)
    if (evenLen <= 0) return
    val durationMs = ((evenLen.toLong() * 1000L) / (PLAYBACK_SAMPLE_RATE * 2L)).coerceAtLeast(20L)
    echoGuard.notePlaybackQueued(durationMs)
    try {
      val track = ensureStreamTrack()
      var offset = 0
      while (offset < evenLen) {
        val written = track.write(pcmBytes, offset, evenLen - offset, AudioTrack.WRITE_BLOCKING)
        if (written <= 0) break
        offset += written
      }
    } catch (e: Exception) {
      Log.w("SmartHomeTTS", "AudioTrack stream write failed ($sourceTag): ${e.message}")
    }
  }

  fun writeStreamPcm24kBase64(pcm24kB64: String, sourceTag: String = "aoede_stream") {
    if (pcm24kB64.isBlank()) return
    try {
      val decoded = Base64.decode(pcm24kB64, Base64.DEFAULT)
      writeStreamPcm24kChunk(decoded, sourceTag)
    } catch (e: Exception) {
      Log.w("SmartHomeTTS", "Base64 decode for Aoede stream failed: ${e.message}")
    }
  }

  fun stopPlaybackImmediately() {
    echoGuard.clearPlayback()
    synchronized(playbackLock) {
      val track = audioTrack ?: return
      try {
        if (track.playState == AudioTrack.PLAYSTATE_PLAYING) {
          track.pause()
        }
        track.flush()
      } catch (_: Exception) {}
    }
  }

  fun isRecording(): Boolean = recordingActive.get()

  @SuppressLint("MissingPermission")
  fun startMicCapture(
    scope: CoroutineScope,
    onRmsLevel: (rms: Float, echoSuppressed: Boolean) -> Unit,
    onMicChunk: (pcmBytes: ByteArray, isSpeech: Boolean, bargeIn: Boolean) -> Unit,
    onUtteranceEnded: (capturedPcm: ByteArray) -> Unit,
    onError: (String) -> Unit,
  ) {
    if (recordingActive.get()) return
    recordingActive.set(true)
    captureJob = scope.launch(Dispatchers.IO) {
      var recorder: AudioRecord? = null
      var agc: AutomaticGainControl? = null
      try {
        val minBuf = AudioRecord.getMinBufferSize(
          MIC_SAMPLE_RATE,
          AudioFormat.CHANNEL_IN_MONO,
          AudioFormat.ENCODING_PCM_16BIT,
        )
        if (minBuf <= 0) {
          recordingActive.set(false)
          onError("Thiết bị không hỗ trợ thu âm 16kHz PCM.")
          return@launch
        }
        val recBufSize = maxOf(minBuf * 2, FRAME_SAMPLES * 8)
        var usedSource = "MIC"
        recorder = AudioRecord(
          MediaRecorder.AudioSource.MIC,
          MIC_SAMPLE_RATE,
          AudioFormat.CHANNEL_IN_MONO,
          AudioFormat.ENCODING_PCM_16BIT,
          recBufSize,
        )
        if (recorder.state != AudioRecord.STATE_INITIALIZED) {
          try { recorder.release() } catch (_: Exception) {}
          usedSource = "VOICE_COMMUNICATION"
          recorder = AudioRecord(
            MediaRecorder.AudioSource.VOICE_COMMUNICATION,
            MIC_SAMPLE_RATE,
            AudioFormat.CHANNEL_IN_MONO,
            AudioFormat.ENCODING_PCM_16BIT,
            recBufSize,
          )
        }
        if (recorder.state != AudioRecord.STATE_INITIALIZED) {
          recordingActive.set(false)
          onError("Không khởi tạo được micro 16kHz.")
          return@launch
        }
        try {
          val sid = recorder.audioSessionId
          if (AutomaticGainControl.isAvailable()) {
            agc = AutomaticGainControl.create(sid)?.apply { enabled = false }
          }
        } catch (_: Exception) {}

        recorder.startRecording()
        Log.i("SmartHomeMic", "Started AudioRecord source=$usedSource minBuf=$minBuf state=${recorder.state}")
        val sampleBuf = ShortArray(FRAME_SAMPLES)
        val preRoll = ArrayDeque<ByteArray>(PRE_ROLL_MAX + 1)
        val utteranceChunks = ArrayList<ByteArray>()
        val manualFallbackChunks = ArrayList<ByteArray>()
        var manualFallbackBytes = 0
        val maxFallbackBytes = 12 * 32000
        var maxObservedRms = 0f
        var lastRmsEmitMs = 0L
        var lastEmittedRms = -1f
        var lastEchoSuppressed = false
        var wasSpeaking = false
        var speechStartMs = 0L
        var silenceStartMs = 0L

        while (isActive && recordingActive.get()) {
          val readCount = recorder.read(sampleBuf, 0, FRAME_SAMPLES)
          if (readCount <= 0) continue
          val nowMs = System.currentTimeMillis()
          val frameDurMs = maxOf(10L, (readCount * 1000L) / MIC_SAMPLE_RATE)
          val eval = echoGuard.evaluateMicFrame(sampleBuf, readCount, nowMs, frameDurMs)
          val echoSuppressed = eval.playbackActive && !eval.allowSend
          if (
            nowMs - lastRmsEmitMs >= 90L &&
            (
              abs(eval.rms - lastEmittedRms) >= 0.01f ||
                echoSuppressed != lastEchoSuppressed ||
                nowMs - lastRmsEmitMs >= 300L
              )
          ) {
            lastRmsEmitMs = nowMs
            lastEmittedRms = eval.rms
            lastEchoSuppressed = echoSuppressed
            onRmsLevel(eval.rms, echoSuppressed)
          }
          if (!eval.allowSend) {
            wasSpeaking = false
            silenceStartMs = 0L
            continue
          }
          if (eval.rms > maxObservedRms) {
            maxObservedRms = eval.rms
          }
          if (eval.bargeInTriggered) {
            stopPlaybackImmediately()
          }
          val chunkBytes = shortsToLittleEndianBytes(sampleBuf, readCount)
          if (manualFallbackBytes + chunkBytes.size <= maxFallbackBytes) {
            manualFallbackChunks.add(chunkBytes)
            manualFallbackBytes += chunkBytes.size
          }
          if (!eval.isSpeech && !eval.bargeInTriggered && !wasSpeaking) {
            preRoll.addLast(chunkBytes)
            if (preRoll.size > PRE_ROLL_MAX) preRoll.removeFirst()
            continue
          }
          if (eval.isSpeech || eval.bargeInTriggered) {
            if (!wasSpeaking) {
              speechStartMs = nowMs
              while (preRoll.isNotEmpty()) {
                val pre = preRoll.removeFirst()
                utteranceChunks.add(pre)
                onMicChunk(pre, true, eval.bargeInTriggered)
              }
            }
            wasSpeaking = true
            silenceStartMs = 0L
            utteranceChunks.add(chunkBytes)
            onMicChunk(chunkBytes, true, eval.bargeInTriggered)
            if (speechStartMs > 0L && nowMs - speechStartMs >= MAX_UTTERANCE_MS) {
              val merged = mergeChunks(utteranceChunks)
              utteranceChunks.clear()
              manualFallbackChunks.clear()
              manualFallbackBytes = 0
              wasSpeaking = false
              speechStartMs = 0L
              silenceStartMs = 0L
              onUtteranceEnded(merged)
            }
          } else if (wasSpeaking) {
            utteranceChunks.add(chunkBytes)
            onMicChunk(chunkBytes, false, false)
            if (silenceStartMs == 0L) {
              silenceStartMs = nowMs
            } else if (nowMs - silenceStartMs >= SILENCE_END_MS) {
              val merged = mergeChunks(utteranceChunks)
              utteranceChunks.clear()
              manualFallbackChunks.clear()
              manualFallbackBytes = 0
              wasSpeaking = false
              speechStartMs = 0L
              silenceStartMs = 0L
              onUtteranceEnded(merged)
            }
          }
        }

        Log.i(
          "SmartHomeMic",
          "Stopped AudioRecord maxRms=${"%.5f".format(maxObservedRms)} vadChunks=${utteranceChunks.size} fallbackChunks=${manualFallbackChunks.size}",
        )
        if (utteranceChunks.isNotEmpty()) {
          val merged = mergeChunks(utteranceChunks)
          utteranceChunks.clear()
          onUtteranceEnded(merged)
        } else if (manualFallbackChunks.isNotEmpty()) {
          val fbBytes = manualFallbackChunks.sumOf { it.size }
          if (fbBytes >= 3200 && maxObservedRms >= 0.0012f) {
            val merged = mergeChunks(manualFallbackChunks)
            manualFallbackChunks.clear()
            onUtteranceEnded(merged)
          } else if (maxObservedRms < 0.0012f) {
            onError("Micro chưa thu được tín hiệu âm thanh (RMS 0%). Hãy kiểm tra micro máy tính / quyền micro.")
          }
        } else {
          onError("Chưa thu được dữ liệu micro. Hãy thử lại.")
        }
      } catch (e: Exception) {
        onError(e.message ?: "Lỗi thu âm micro.")
      } finally {
        recordingActive.set(false)
        onRmsLevel(0f, false)
        try { recorder?.stop() } catch (_: Exception) {}
        try { agc?.release() } catch (_: Exception) {}
        try { recorder?.release() } catch (_: Exception) {}
      }
    }
  }

  fun stopMicCapture() {
    recordingActive.set(false)
  }

  fun release() {
    stopMicCapture()
    captureJob?.cancel()
    captureJob = null
    synchronized(playbackLock) {
      try { audioTrack?.stop() } catch (_: Exception) {}
      try { audioTrack?.release() } catch (_: Exception) {}
      audioTrack = null
    }
  }

  private fun mergeChunks(chunks: List<ByteArray>): ByteArray {
    if (chunks.isEmpty()) return ByteArray(0)
    val total = chunks.sumOf { it.size }
    val out = ByteArray(total)
    var pos = 0
    for (c in chunks) {
      System.arraycopy(c, 0, out, pos, c.size)
      pos += c.size
    }
    return out
  }
}
