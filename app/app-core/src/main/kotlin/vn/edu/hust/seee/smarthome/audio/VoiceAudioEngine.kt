package vn.edu.hust.seee.smarthome.audio

import android.Manifest
import android.content.Context
import android.content.pm.PackageManager
import android.media.AudioAttributes
import android.media.AudioFormat
import android.media.AudioManager
import android.media.AudioRecord
import android.media.AudioTrack
import android.media.MediaRecorder
import android.util.Base64
import androidx.core.content.ContextCompat
import java.io.ByteArrayOutputStream
import java.lang.ref.WeakReference
import java.util.concurrent.atomic.AtomicBoolean
import kotlin.math.min
import kotlin.math.sqrt
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.CoroutineStart
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.isActive
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext

const val VOICE_CAPTURE_SAMPLE_RATE = 16000
const val AOEDE_PLAYBACK_SAMPLE_RATE = 24000
const val ECHO_GUARD_TAIL_HOLD_MS = 450L
const val DEFAULT_MAX_PCM_SECONDS = 15
const val DEFAULT_SILENCE_RMS_THRESHOLD = 0.008f
const val DEFAULT_VAD_SPEECH_THRESHOLD = 0.035f

/**
 * Tính mức RMS chuẩn hóa trong khoảng `0f..1f` từ mảng byte PCM 16-bit signed little-endian mono.
 * Hàm thuần JVM (không phụ thuộc Android SDK) để kiểm thử trực tiếp trong `hostTest`.
 */
fun computeRmsLevel(pcmBytes: ByteArray, length: Int = pcmBytes.size): Float {
  val safeLen = min(length, pcmBytes.size)
  val sampleCount = safeLen / 2
  if (sampleCount <= 0) return 0f

  var sumSq = 0.0
  var idx = 0
  val limit = sampleCount * 2
  while (idx < limit) {
    val lo = pcmBytes[idx].toInt() and 0xFF
    val hi = pcmBytes[idx + 1].toInt()
    val sample = ((hi shl 8) or lo).toShort().toDouble()
    sumSq += sample * sample
    idx += 2
  }
  val rms = sqrt(sumSq / sampleCount.toDouble()) / 32768.0
  if (rms.isNaN() || rms <= 0.0) return 0f
  return rms.toFloat().coerceIn(0f, 1f)
}

/**
 * Kiểm tra cổng Echo Guard theo mốc thời gian hiện tại và thời điểm kết thúc cửa sổ chặn.
 * Hàm thuần JVM dùng cho `hostTest`.
 */
fun shouldGateMicForEcho(nowMs: Long, muteUntilMs: Long): Boolean {
  return muteUntilMs > 0L && nowMs < muteUntilMs
}

/**
 * Tính mốc thời gian kết thúc Echo Guard = hiện tại + thời lượng âm thanh + tail hold (mặc định 450ms).
 */
fun computeEchoMuteUntilMs(
  nowMs: Long,
  audioDurationMs: Long,
  tailHoldMs: Long = ECHO_GUARD_TAIL_HOLD_MS,
): Long {
  return nowMs + audioDurationMs.coerceAtLeast(0L) + tailHoldMs.coerceAtLeast(0L)
}

/**
 * Ước lượng thời lượng phát (ms) của luồng PCM 24kHz 16-bit mono (48.000 byte/giây).
 */
fun estimatePcm24kDurationMs(pcmByteCount: Int): Long {
  if (pcmByteCount <= 0) return 0L
  return (pcmByteCount.toLong() * 1000L) / 48000L
}

/**
 * Cắt khoảng lặng đầu/cuối theo khung 20ms và giới hạn độ dài tối đa của dữ liệu PCM 16kHz 16-bit mono.
 * Hàm thuần JVM dùng cho `hostTest`.
 */
fun trimAndLimitPcm16k(
  pcmBytes: ByteArray,
  maxSeconds: Int = DEFAULT_MAX_PCM_SECONDS,
  trimSilence: Boolean = true,
  silenceRmsThreshold: Float = DEFAULT_SILENCE_RMS_THRESHOLD,
  dropIfAllSilent: Boolean = false,
): ByteArray {
  val evenLen = pcmBytes.size - (pcmBytes.size % 2)
  if (evenLen <= 0) return ByteArray(0)

  val maxBytes = maxSeconds.coerceAtLeast(1) * VOICE_CAPTURE_SAMPLE_RATE * 2
  if (!trimSilence) {
    val capped = min(evenLen, maxBytes)
    return pcmBytes.copyOfRange(0, capped)
  }

  val frameBytes = (VOICE_CAPTURE_SAMPLE_RATE / 50) * 2 // 20ms = 640 bytes
  val totalFrames = (evenLen + frameBytes - 1) / frameBytes
  var firstVoiceFrame = -1
  var lastVoiceFrame = -1

  for (frameIdx in 0 until totalFrames) {
    val start = frameIdx * frameBytes
    val end = min(start + frameBytes, evenLen)
    val frameLen = end - start
    if (frameLen < 2) continue
    val frameSlice = pcmBytes.copyOfRange(start, end)
    val rms = computeRmsLevel(frameSlice, frameLen)
    if (rms >= silenceRmsThreshold) {
      if (firstVoiceFrame < 0) firstVoiceFrame = frameIdx
      lastVoiceFrame = frameIdx
    }
  }

  if (firstVoiceFrame < 0) {
    return if (dropIfAllSilent) {
      ByteArray(0)
    } else {
      pcmBytes.copyOfRange(0, min(evenLen, maxBytes))
    }
  }

  val startFrame = (firstVoiceFrame - 1).coerceAtLeast(0)
  val endFrame = (lastVoiceFrame + 1).coerceAtMost(totalFrames - 1)
  val startByte = startFrame * frameBytes
  val endByte = min((endFrame + 1) * frameBytes, evenLen)
  val trimmedLen = (endByte - startByte).coerceAtMost(maxBytes)
  val alignedLen = trimmedLen - (trimmedLen % 2)
  if (alignedLen <= 0) return ByteArray(0)
  return pcmBytes.copyOfRange(startByte, startByte + alignedLen)
}

/**
 * Bộ xử lý âm thanh giọng nói thật (minSdk 26):
 * - Thu âm 16kHz PCM 16-bit mono (`AudioRecord`) + RMS + VAD tùy chọn.
 * - Echo Guard (`playbackMuteUntilMs` + tail hold 450ms + kiểm tra `AudioManager.isMusicActive` phụ trợ).
 * - Phát phản hồi Aoede 24kHz PCM 16-bit mono (`AudioTrack`).
 */
class VoiceAudioEngine(
  private val context: Context,
  private val scope: CoroutineScope,
  private val nowMsProvider: () -> Long = { System.currentTimeMillis() },
) {
  private val appContext: Context = context.applicationContext
  private val audioManager: AudioManager? =
    runCatching { appContext.getSystemService(Context.AUDIO_SERVICE) as? AudioManager }.getOrNull()

  private val _isRecording = MutableStateFlow(false)
  val isRecording: StateFlow<Boolean> = _isRecording.asStateFlow()

  private val _amplitudeFlow = MutableStateFlow(0f)
  val amplitudeFlow: StateFlow<Float> = _amplitudeFlow.asStateFlow()

  private val _elapsedSecondsFlow = MutableStateFlow(0)
  val elapsedSecondsFlow: StateFlow<Int> = _elapsedSecondsFlow.asStateFlow()

  private val _echoGuardActiveFlow = MutableStateFlow(false)
  val echoGuardActiveFlow: StateFlow<Boolean> = _echoGuardActiveFlow.asStateFlow()

  private val _statusMessageFlow = MutableStateFlow("")
  val statusMessageFlow: StateFlow<String> = _statusMessageFlow.asStateFlow()

  private val _lastErrorFlow = MutableStateFlow("")
  val lastErrorFlow: StateFlow<String> = _lastErrorFlow.asStateFlow()

  private val bufferLock = Any()
  private val recorderLock = Any()
  private var pcmBuffer = ByteArrayOutputStream()

  @Volatile
  private var activeAudioRecord: AudioRecord? = null

  @Volatile
  private var recordingJob: Job? = null

  private var nextRecordingToken: Long = 0L

  @Volatile
  private var activeRecordingToken: Long = 0L

  @Volatile
  private var playbackMuteUntilMs: Long = 0L

  @Volatile
  private var manuallyStopped: Boolean = false

  @Volatile
  private var echoGuardResetJob: Job? = null

  init {
    synchronized(ECHO_LOCK) {
      activeInstances.removeAll { it.get() == null }
      activeInstances.add(WeakReference(this))
    }
  }

  fun hasRecordPermission(): Boolean {
    return ContextCompat.checkSelfPermission(
      appContext,
      Manifest.permission.RECORD_AUDIO,
    ) == PackageManager.PERMISSION_GRANTED
  }

  /**
   * Đánh dấu cửa sổ phát âm thanh AI (Aoede / TTS) + tail hold 450ms để chặn thu ngược mic.
   */
  fun markAiSpeakingWindow(
    durationMs: Long,
    tailHoldMs: Long = ECHO_GUARD_TAIL_HOLD_MS,
  ) {
    val until = computeEchoMuteUntilMs(nowMsProvider(), durationMs, tailHoldMs)
    synchronized(ECHO_LOCK) {
      playbackMuteUntilMs = maxOf(playbackMuteUntilMs, until)
      sharedPlaybackMuteUntilMs = maxOf(sharedPlaybackMuteUntilMs, until)
    }
    syncEchoGuardStateAndSchedule()
  }

  private fun syncEchoGuardStateAndSchedule() {
    val now = nowMsProvider()
    val sysNow = System.currentTimeMillis()
    val muteUntil = synchronized(ECHO_LOCK) {
      maxOf(playbackMuteUntilMs, sharedPlaybackMuteUntilMs)
    }
    val windowActive = shouldGateMicForEcho(now, muteUntil) || shouldGateMicForEcho(sysNow, sharedPlaybackMuteUntilMs)
    if (windowActive) {
      _echoGuardActiveFlow.value = true
      if (!_isRecording.value) {
        val remCustom = (muteUntil - now).coerceAtLeast(0L)
        val remSys = (sharedPlaybackMuteUntilMs - sysNow).coerceAtLeast(0L)
        val waitMs = maxOf(remCustom, remSys)
        echoGuardResetJob?.cancel()
        echoGuardResetJob = scope.launch(Dispatchers.Default) {
          delay(waitMs + 16L)
          if (!_isRecording.value) {
            val checkNow = nowMsProvider()
            val checkSysNow = System.currentTimeMillis()
            val latestMuteUntil = synchronized(ECHO_LOCK) {
              maxOf(playbackMuteUntilMs, sharedPlaybackMuteUntilMs)
            }
            if (checkSysNow >= sharedPlaybackMuteUntilMs && checkNow >= latestMuteUntil) {
              _echoGuardActiveFlow.value = false
            } else {
              syncEchoGuardStateAndSchedule()
            }
          }
        }
      }
    } else {
      echoGuardResetJob?.cancel()
      echoGuardResetJob = null
      _echoGuardActiveFlow.value = if (_isRecording.value) isEchoGuardActive() else false
    }
  }

  fun isEchoGuardActive(includeAudioManager: Boolean = true): Boolean {
    val now = nowMsProvider()
    val muteUntil = synchronized(ECHO_LOCK) {
      maxOf(playbackMuteUntilMs, sharedPlaybackMuteUntilMs)
    }
    if (shouldGateMicForEcho(now, muteUntil)) return true
    if (includeAudioManager) {
      val musicActive = runCatching { audioManager?.isMusicActive == true }.getOrDefault(false)
      if (musicActive) return true
    }
    return false
  }

  fun startRecording(
    enableVadAutoStop: Boolean = false,
    vadSpeechThreshold: Float = DEFAULT_VAD_SPEECH_THRESHOLD,
    vadSilenceTimeoutMs: Long = 1600L,
    maxDurationSec: Int = DEFAULT_MAX_PCM_SECONDS,
    onAutoStopped: ((pcm16kB64: String) -> Unit)? = null,
  ): Boolean {
    if (!hasRecordPermission()) {
      _lastErrorFlow.value = "Chưa được cấp quyền micro (RECORD_AUDIO)."
      _statusMessageFlow.value = "Cần quyền micro để thu âm."
      _isRecording.value = false
      return false
    }

    cancelRecording()

    val minBuffer = AudioRecord.getMinBufferSize(
      VOICE_CAPTURE_SAMPLE_RATE,
      AudioFormat.CHANNEL_IN_MONO,
      AudioFormat.ENCODING_PCM_16BIT,
    )
    if (minBuffer <= 0) {
      _lastErrorFlow.value = "Thiết bị không hỗ trợ thu âm PCM 16kHz."
      _statusMessageFlow.value = "Không khởi tạo được micro."
      return false
    }
    val bufferSize = maxOf(minBuffer * 2, VOICE_CAPTURE_SAMPLE_RATE / 5 * 2)

    val recorder = createAudioRecordWithFallback(bufferSize)
    if (recorder == null) {
      _lastErrorFlow.value = "Không thể mở AudioRecord 16kHz."
      _statusMessageFlow.value = "Lỗi khởi tạo micro."
      return false
    }

    synchronized(bufferLock) {
      pcmBuffer = ByteArrayOutputStream()
    }
    val myToken: Long
    synchronized(recorderLock) {
      manuallyStopped = false
      myToken = ++nextRecordingToken
      activeRecordingToken = myToken
      activeAudioRecord = recorder
    }
    _lastErrorFlow.value = ""
    _elapsedSecondsFlow.value = 0
    _amplitudeFlow.value = 0f

    val guardNow = isEchoGuardActive()
    _echoGuardActiveFlow.value = guardNow
    _statusMessageFlow.value = if (guardNow) {
      "Echo Guard: đang đợi giọng Aoede phát xong..."
    } else {
      "Đang thu âm 16kHz PCM..."
    }

    try {
      recorder.startRecording()
    } catch (se: SecurityException) {
      synchronized(recorderLock) {
        if (activeRecordingToken == myToken) {
          activeRecordingToken = ++nextRecordingToken
          activeAudioRecord = null
        }
      }
      runCatching { recorder.release() }
      _lastErrorFlow.value = "Thiếu quyền thu âm: ${se.message.orEmpty()}"
      return false
    } catch (e: Exception) {
      synchronized(recorderLock) {
        if (activeRecordingToken == myToken) {
          activeRecordingToken = ++nextRecordingToken
          activeAudioRecord = null
        }
      }
      runCatching { recorder.release() }
      _lastErrorFlow.value = "Không thể bắt đầu thu âm: ${e.message.orEmpty()}"
      return false
    }

    _isRecording.value = true
    val maxBytes = maxDurationSec.coerceAtLeast(1) * VOICE_CAPTURE_SAMPLE_RATE * 2
    val releasedFlag = AtomicBoolean(false)

    val launchedJob = scope.launch(Dispatchers.IO, start = CoroutineStart.ATOMIC) {
      val chunk = ByteArray(1280) // 40ms @ 16kHz 16-bit mono
      val startAtMs = nowMsProvider()
      var speechDetected = false
      var silenceStartMs = 0L
      var autoStopTriggered = false

      try {
        while (isActive && _isRecording.value && activeRecordingToken == myToken) {
          val readBytes = try {
            recorder.read(chunk, 0, chunk.size)
          } catch (_: Exception) {
            break
          }
          if (readBytes <= 0) {
            if (readBytes == AudioRecord.ERROR_INVALID_OPERATION || readBytes == AudioRecord.ERROR_BAD_VALUE) {
              break
            }
            continue
          }
          if (!isActive || activeRecordingToken != myToken) break

          val now = nowMsProvider()
          _elapsedSecondsFlow.value = ((now - startAtMs) / 1000L).toInt().coerceAtLeast(0)

          val echoGated = isEchoGuardActive()
          _echoGuardActiveFlow.value = echoGated
          if (echoGated) {
            _amplitudeFlow.value = 0f
            _statusMessageFlow.value = "Echo Guard: tạm chặn mic khi Aoede đang phát..."
            continue
          }

          val rms = computeRmsLevel(chunk, readBytes)
          _amplitudeFlow.value = rms
          _statusMessageFlow.value = "Đang thu âm 16kHz PCM..."

          val currentSize = synchronized(bufferLock) {
            val remaining = maxBytes - pcmBuffer.size()
            if (remaining > 0) {
              val toWrite = min(readBytes, remaining)
              val alignedWrite = toWrite - (toWrite % 2)
              if (alignedWrite > 0) {
                pcmBuffer.write(chunk, 0, alignedWrite)
              }
            }
            pcmBuffer.size()
          }

          if (currentSize >= maxBytes) {
            if (enableVadAutoStop) {
              autoStopTriggered = true
            }
            break
          }

          if (enableVadAutoStop) {
            if (rms >= vadSpeechThreshold) {
              speechDetected = true
              silenceStartMs = 0L
            } else if (speechDetected) {
              if (silenceStartMs == 0L) {
                silenceStartMs = now
              } else if ((now - silenceStartMs) >= vadSilenceTimeoutMs) {
                autoStopTriggered = true
                break
              }
            }
          }
        }
      } catch (_: CancellationException) {
        // Bị hủy có chủ đích
      } finally {
        runCatching {
          if (recorder.recordingState == AudioRecord.RECORDSTATE_RECORDING) {
            recorder.stop()
          }
        }
        if (releasedFlag.compareAndSet(false, true)) {
          runCatching { recorder.release() }
        }

        val isCurrentSession = synchronized(recorderLock) {
          val matches = (activeRecordingToken == myToken)
          if (matches) {
            if (activeAudioRecord === recorder) activeAudioRecord = null
            recordingJob = null
          }
          matches
        }
        if (isCurrentSession) {
          _isRecording.value = false
          _amplitudeFlow.value = 0f
          _echoGuardActiveFlow.value = isEchoGuardActive()
        }

        if (isCurrentSession && autoStopTriggered && !manuallyStopped && onAutoStopped != null) {
          val rawBytes = synchronized(bufferLock) {
            val out = pcmBuffer.toByteArray()
            pcmBuffer.reset()
            out
          }
          val trimmed = trimAndLimitPcm16k(rawBytes, maxSeconds = maxDurationSec, trimSilence = true)
          val b64 = if (trimmed.isNotEmpty()) Base64.encodeToString(trimmed, Base64.NO_WRAP) else ""
          withContext(Dispatchers.Main) {
            onAutoStopped(b64)
          }
        }
      }
    }
    synchronized(recorderLock) {
      if (activeRecordingToken == myToken) {
        recordingJob = launchedJob
      }
    }
    return true
  }

  /**
   * Dừng thu âm ngay lập tức và trả về chuỗi Base64 PCM 16kHz 16-bit mono.
   */
  fun stopRecordingAndGetBase64(
    trimSilence: Boolean = true,
    maxSeconds: Int = DEFAULT_MAX_PCM_SECONDS,
  ): String {
    val recorder: AudioRecord?
    val job: Job?
    synchronized(recorderLock) {
      manuallyStopped = true
      activeRecordingToken = ++nextRecordingToken
      recorder = activeAudioRecord
      job = recordingJob
      activeAudioRecord = null
      recordingJob = null
    }
    _isRecording.value = false
    runCatching {
      if (recorder != null && recorder.recordingState == AudioRecord.RECORDSTATE_RECORDING) {
        recorder.stop()
      }
    }
    job?.cancel()

    _amplitudeFlow.value = 0f
    _echoGuardActiveFlow.value = isEchoGuardActive()

    val rawBytes = synchronized(bufferLock) {
      val out = pcmBuffer.toByteArray()
      pcmBuffer.reset()
      out
    }
    if (rawBytes.size < 2) return ""
    val processed = trimAndLimitPcm16k(
      pcmBytes = rawBytes,
      maxSeconds = maxSeconds,
      trimSilence = trimSilence,
    )
    if (processed.isEmpty()) return ""
    return Base64.encodeToString(processed, Base64.NO_WRAP)
  }

  fun cancelRecording() {
    val recorder: AudioRecord?
    val job: Job?
    synchronized(recorderLock) {
      manuallyStopped = true
      activeRecordingToken = ++nextRecordingToken
      recorder = activeAudioRecord
      job = recordingJob
      activeAudioRecord = null
      recordingJob = null
    }
    _isRecording.value = false
    runCatching {
      if (recorder != null && recorder.recordingState == AudioRecord.RECORDSTATE_RECORDING) {
        recorder.stop()
      }
    }
    job?.cancel()

    synchronized(bufferLock) {
      pcmBuffer.reset()
    }
    _amplitudeFlow.value = 0f
    _elapsedSecondsFlow.value = 0
    _echoGuardActiveFlow.value = isEchoGuardActive()
    _statusMessageFlow.value = ""
  }

  /**
   * Phát phản hồi Aoede 24kHz PCM 16-bit mono qua `AudioTrack` và tự cập nhật Echo Guard.
   */
  suspend fun playPcm24kBase64(pcm24kB64: String): Boolean {
    val played = playPcm24kBase64WithEchoGuard(pcm24kB64)
    _echoGuardActiveFlow.value = isEchoGuardActive()
    return played
  }

  fun stopPlayback() {
    stopGlobalPlayback()
    _echoGuardActiveFlow.value = isEchoGuardActive()
  }

  fun release() {
    echoGuardResetJob?.cancel()
    echoGuardResetJob = null
    synchronized(ECHO_LOCK) {
      activeInstances.removeAll { it.get() == null || it.get() === this }
    }
    cancelRecording()
  }

  private fun createAudioRecordWithFallback(bufferSize: Int): AudioRecord? {
    val sources = intArrayOf(
      MediaRecorder.AudioSource.VOICE_COMMUNICATION,
      MediaRecorder.AudioSource.MIC,
    )
    for (src in sources) {
      val candidate = try {
        AudioRecord.Builder()
          .setAudioSource(src)
          .setAudioFormat(
            AudioFormat.Builder()
              .setEncoding(AudioFormat.ENCODING_PCM_16BIT)
              .setSampleRate(VOICE_CAPTURE_SAMPLE_RATE)
              .setChannelMask(AudioFormat.CHANNEL_IN_MONO)
              .build()
          )
          .setBufferSizeInBytes(bufferSize)
          .build()
      } catch (_: Exception) {
        null
      }
      if (candidate != null) {
        if (candidate.state == AudioRecord.STATE_INITIALIZED) {
          return candidate
        }
        runCatching { candidate.release() }
      }
    }
    return null
  }

  companion object {
    private val ECHO_LOCK = Any()
    private val PLAYBACK_LOCK = Any()

    @Volatile
    private var sharedPlaybackMuteUntilMs: Long = 0L

    @Volatile
    private var activeGlobalAudioTrack: AudioTrack? = null

    private val activeInstances = ArrayList<WeakReference<VoiceAudioEngine>>()

    /**
     * Đánh dấu cửa sổ phát âm thanh AI dùng chung toàn app (`MainScreen.kt` + `VoiceAudioEngine`).
     */
    fun markGlobalAiSpeakingWindow(
      durationMs: Long,
      tailHoldMs: Long = ECHO_GUARD_TAIL_HOLD_MS,
      clampToCurrent: Boolean = false,
    ) {
      val until = computeEchoMuteUntilMs(
        nowMs = System.currentTimeMillis(),
        audioDurationMs = durationMs,
        tailHoldMs = tailHoldMs,
      )
      val instances = synchronized(ECHO_LOCK) {
        sharedPlaybackMuteUntilMs = if (clampToCurrent) {
          until
        } else {
          maxOf(sharedPlaybackMuteUntilMs, until)
        }
        val live = ArrayList<VoiceAudioEngine>(activeInstances.size)
        val iter = activeInstances.iterator()
        while (iter.hasNext()) {
          val inst = iter.next().get()
          if (inst == null) {
            iter.remove()
          } else {
            if (clampToCurrent) {
              inst.playbackMuteUntilMs = minOf(inst.playbackMuteUntilMs, until)
            }
            live.add(inst)
          }
        }
        live
      }
      instances.forEach { it.syncEchoGuardStateAndSchedule() }
    }

    /**
     * Phát phản hồi Aoede 24kHz PCM 16-bit mono dùng chung toàn app và cập nhật Echo Guard.
     */
    suspend fun playPcm24kBase64WithEchoGuard(pcm24kB64: String): Boolean {
      if (pcm24kB64.isBlank()) return false
      val pcmBytes = runCatching { Base64.decode(pcm24kB64, Base64.DEFAULT) }.getOrNull()
      if (pcmBytes == null || pcmBytes.isEmpty()) return false

      return withContext(Dispatchers.IO) {
        stopGlobalPlayback()
        val durationMs = estimatePcm24kDurationMs(pcmBytes.size).coerceIn(300L, 15000L)
        markGlobalAiSpeakingWindow(durationMs)

        val minBuf = AudioTrack.getMinBufferSize(
          AOEDE_PLAYBACK_SAMPLE_RATE,
          AudioFormat.CHANNEL_OUT_MONO,
          AudioFormat.ENCODING_PCM_16BIT,
        ).coerceAtLeast(4800)

        val track = try {
          AudioTrack.Builder()
            .setAudioAttributes(
              AudioAttributes.Builder()
                .setUsage(AudioAttributes.USAGE_MEDIA)
                .setContentType(AudioAttributes.CONTENT_TYPE_SPEECH)
                .build()
            )
            .setAudioFormat(
              AudioFormat.Builder()
                .setEncoding(AudioFormat.ENCODING_PCM_16BIT)
                .setSampleRate(AOEDE_PLAYBACK_SAMPLE_RATE)
                .setChannelMask(AudioFormat.CHANNEL_OUT_MONO)
                .build()
            )
            .setBufferSizeInBytes(maxOf(minBuf, pcmBytes.size))
            .setTransferMode(AudioTrack.MODE_STATIC)
            .build()
        } catch (_: Exception) {
          return@withContext false
        }

        synchronized(PLAYBACK_LOCK) {
          activeGlobalAudioTrack = track
        }
        try {
          track.write(pcmBytes, 0, pcmBytes.size)
          track.play()
          delay(durationMs + 200L)
          true
        } catch (ce: CancellationException) {
          throw ce
        } catch (_: Exception) {
          false
        } finally {
          synchronized(PLAYBACK_LOCK) {
            if (activeGlobalAudioTrack === track) {
              activeGlobalAudioTrack = null
              runCatching { track.stop() }
              runCatching { track.release() }
            }
          }
        }
      }
    }

    fun stopGlobalPlayback() {
      synchronized(PLAYBACK_LOCK) {
        val current = activeGlobalAudioTrack
        activeGlobalAudioTrack = null
        if (current != null) {
          runCatching { current.stop() }
          runCatching { current.release() }
        }
      }
      val instances = synchronized(ECHO_LOCK) {
        sharedPlaybackMuteUntilMs = 0L
        val live = ArrayList<VoiceAudioEngine>(activeInstances.size)
        val iter = activeInstances.iterator()
        while (iter.hasNext()) {
          val inst = iter.next().get()
          if (inst == null) {
            iter.remove()
          } else {
            inst.playbackMuteUntilMs = 0L
            live.add(inst)
          }
        }
        live
      }
      instances.forEach { it.syncEchoGuardStateAndSchedule() }
    }
  }
}
