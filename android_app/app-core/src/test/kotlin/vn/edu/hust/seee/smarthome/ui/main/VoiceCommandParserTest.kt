package vn.edu.hust.seee.smarthome.ui.main

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class VoiceCommandParserTest {

  @Test
  fun isTurnOff_recognizesKhoaAndDongAndTat() {
    assertTrue("Phải nhận diện 'khóa cửa chính' là lệnh tắt/khóa", VoiceCommandParser.isTurnOff("Khóa cửa chính"))
    assertTrue("Phải nhận diện 'đóng cửa chính' là lệnh tắt/đóng", VoiceCommandParser.isTurnOff("Đóng cửa chính"))
    assertTrue("Phải nhận diện 'tắt đèn phòng khách' là lệnh tắt", VoiceCommandParser.isTurnOff("Tắt đèn phòng khách"))
    assertFalse("'Khóa cửa chính' không được nhận nhầm là lệnh bật/mở", VoiceCommandParser.isTurnOn("Khóa cửa chính"))
  }

  @Test
  fun isTurnOn_usesWordBoundariesForMo() {
    assertTrue("Phải nhận diện từ 'mở' độc lập", VoiceCommandParser.isTurnOn("Mở cửa chính"))
    assertTrue("Phải nhận diện từ 'bật' độc lập", VoiceCommandParser.isTurnOn("Bật quạt trần"))
    assertFalse("Không được khớp 'mở' bên trong từ khác như 'mới' hay 'mờ'", VoiceCommandParser.isTurnOn("Đèn phòng khách mới lắp"))
    assertFalse("Không được khớp 'mở' trong câu 'hẹn lịch khóa cửa chính'", VoiceCommandParser.isTurnOn("Hẹn lịch khóa cửa chính"))
  }

  @Test
  fun parseCommand_doorLockAndUnlockMapToOpenCloseAndCorrectBooleans() {
    val currentStates = mapOf("main_door" to true)
    val lockParsed = VoiceCommandParser.parseCommand("Khóa cửa chính", currentStates)
    assertEquals("main_door", lockParsed.targetDeviceId)
    assertEquals(false, lockParsed.targetState)
    assertEquals("close", lockParsed.serverAction)
    assertEquals("khóa", lockParsed.actionVerbVi)
    assertTrue(lockParsed.shouldToggleImmediately)

    val unlockParsed = VoiceCommandParser.parseCommand("Mở cửa chính", mapOf("main_door" to false))
    assertEquals("main_door", unlockParsed.targetDeviceId)
    assertEquals(true, unlockParsed.targetState)
    assertEquals("open", unlockParsed.serverAction)
    assertEquals("mở", unlockParsed.actionVerbVi)
    assertTrue(unlockParsed.shouldToggleImmediately)
  }

  @Test
  fun parseCommand_timerAndScheduleCommandsNeverToggleImmediately() {
    val timerLight = VoiceCommandParser.parseCommand(
      "10 giây nữa bật đèn phòng khách",
      mapOf("living_room_light" to false),
    )
    assertTrue("Phải nhận diện là lệnh hẹn giờ", timerLight.isTimerCommand)
    assertEquals(10, timerLight.timerDelaySeconds)
    assertEquals("living_room_light", timerLight.targetDeviceId)
    assertEquals(true, timerLight.targetState)
    assertEquals("turn_on", timerLight.serverAction)
    assertFalse("Lệnh hẹn giờ TUYỆT ĐỐI không được bật/tắt thiết bị ngay lập tức", timerLight.shouldToggleImmediately)

    val scheduleDoor = VoiceCommandParser.parseCommand(
      "Hẹn lịch khóa cửa chính",
      mapOf("main_door" to true),
    )
    assertTrue("Phải nhận diện 'Hẹn lịch khóa cửa chính' là lệnh hẹn lịch", scheduleDoor.isTimerCommand)
    assertEquals("main_door", scheduleDoor.targetDeviceId)
    assertEquals(false, scheduleDoor.targetState)
    assertEquals("close", scheduleDoor.serverAction)
    assertFalse("Lệnh hẹn lịch cửa TUYỆT ĐỐI không được đổi trạng thái cửa ngay lập tức", scheduleDoor.shouldToggleImmediately)
  }

  @Test
  fun resolveVoiceSheetCommandToExecute_neverExecutesSamplePhraseWhenSpeechEmpty() {
    assertNull(
      "Khi không có giọng nói nhận diện thực tế, tuyệt đối không được chạy samplePhrase",
      VoiceCommandParser.resolveVoiceSheetCommandToExecute(
        recognizedSpeech = null,
        samplePhrase = "Mở cửa chính cho tôi.",
      ),
    )
    assertNull(
      "Khi chuỗi nhận diện rỗng, tuyệt đối không được chạy samplePhrase",
      VoiceCommandParser.resolveVoiceSheetCommandToExecute(
        recognizedSpeech = "   ",
        samplePhrase = "Mở cửa chính cho tôi.",
      ),
    )
    assertEquals(
      "Tắt đèn phòng ngủ",
      VoiceCommandParser.resolveVoiceSheetCommandToExecute(
        recognizedSpeech = "  Tắt đèn phòng ngủ ",
        samplePhrase = "Mở cửa chính cho tôi.",
      ),
    )
  }
}
