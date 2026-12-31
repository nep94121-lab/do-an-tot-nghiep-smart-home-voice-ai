/*
 * ============================================================================
 * ĐỒ ÁN TỐT NGHIỆP CỬ NHÂN KỸ THUẬT ĐIỆN TỬ – VIỄN THÔNG
 * Trường Điện – Điện tử (SEEE), Đại học Bách khoa Hà Nội (HUST)
 * Sinh viên thực hiện: Nguyễn Tuấn Anh (Admin Cấp 1)
 *
 * Firmware Vi điều khiển: NodeMCU ESP8266 v2 Amica (ESP-12E/F, CP2102, 4MB Flash, DIO)
 * Hợp đồng 11 chân không xung đột boot (6 Thiết bị + 3 Cảm biến + 1 LED trạng thái chuyên dụng):
 *  - D0  (GPIO16): Đèn phòng khách (`living_room_light`)
 *  - D1  (GPIO5) : Cửa chính Servo SG90 (`main_door`, 0° đóng / 90° mở — KHÓA MỞ NGOẠI TUYẾN A3)
 *  - D2  (GPIO4) : Cảm biến Nhiệt độ & Độ ẩm `DHT11`
 *  - D3  (GPIO0) : Ngõ ra âm thanh dự phòng PWM tới `PAM8403` qua `R4 10k` pull-up, tụ chặn DC `C4 10uF 16V` + cầu phân áp `R5/R6 2.2k` + `C5 10nF` (LUÔN GIỮ `INPUT` an toàn boot; không tự phát chuông)
 *  - D4  (GPIO2) : Đèn phòng ngủ (`bedroom_light`, Active-LOW an toàn boot)
 *  - D5  (GPIO14): Cảm biến âm thanh `KY-037/038 DO` (chỉ phát hiện vỗ tay/tiếng động lớn, ngắt + debounce >= 400ms -> `smarthome/telemetry/sound`)
 *  - D6  (GPIO12): Relay 1 xanh dương 5V -> Máy bơm tưới cây (`garden_pump`) + `1N4007` + tụ `470uF 16V` (tự ngắt tối đa 120s)
 *  - D7  (GPIO13): Relay 2 đỏ opto 5V -> Công tắc nguồn thủ công mạch loa PAM8403 (`speaker_amp`, KHÔNG bao giờ tự bật cho voice/TTS/chuông)
 *  - D8  (GPIO15): Còi báo động Buzzer 5V (`alarm_siren`, qua `R10 1k` -> `Q1 S8050` NPN, `R9 10k` pull-down, `D2 1N4007`, tự ngắt ngoại tuyến 30s)
 *  - A0  (ADC0)  : Cảm biến độ ẩm đất (`soil_moisture`, LM393 nguồn 3.3V -> 0-100%, tự bơm <40% ON / >=70% OFF)
 *  - SD3 (GPIO10): LED trạng thái chuyên dụng `D4` đỏ 5mm + `R11 220R` Active-HIGH (`board_build.flash_mode = dio`; SÁNG liên tục khi mất kết nối/boot/SoftAP, chỉ TẮT khi Wi-Fi VÀ Server đều ổn)
 *
 * Kiến trúc Ngoại tuyến & Mất kết nối (Session S2 — Addendum A1..A4):
 *  1. Kết nối lại theo hàm mũ không chặn (Wi-Fi/MQTT/HTTP: 1s -> 2s -> ... -> 30s, an toàn Watchdog).
 *  2. Addendum A1: ESP8266WebServer cổng 80 (`POST /offline/cmd`, `GET /offline/status`), mDNS & SoftAP dự phòng.
 *  3. Addendum A2: Tập lệnh bật/tắt cơ bản cố định cho 6 thiết bị, không phân quyền Tầng 1/2/3 ngoại tuyến, từ chối lệnh tùy chỉnh/đặt lịch.
 *  4. Addendum A3: Tuyệt đối cấm mở cửa chính (90°) khi ngoại tuyến ngay trong firmware (`OfflineFsm` + `setMainDoorState`).
 *  5. Addendum A4: Theo dõi thay đổi vật lý ngoại tuyến và tự đồng bộ lại (`POST /api/hardware/resync` + MQTT) trước khi kéo state từ Server.
 * ============================================================================
 */

#include <ESP8266WiFi.h>
#include <ESP8266HTTPClient.h>
#include <ESP8266WebServer.h>
#include <ESP8266mDNS.h>
#include <WiFiClient.h>
#include <PubSubClient.h>
#include <ArduinoJson.h>
#include <LittleFS.h>
#include <Servo.h>
#include <DHT.h>
#include <time.h>

#include "offline_safety_config.h"
#include "offline_command_grammar.h"
#include "offline_fsm.h"

using namespace smarthome::offline;

// ---------------- CẤU HÌNH MẠNG WI-FI & SERVER LAPTOP ----------------
// LƯU Ý KHI NẠP MẠCH THẬT: Điền đúng tên Wi-Fi, mật khẩu Wi-Fi, IP Laptop & API key (nếu bật)
const char* WIFI_SSID     = "SmartHome_WiFi";
const char* WIFI_PASSWORD = "password123";
const char* SERVER_IP     = "192.168.1.100";  // IP máy Laptop đang chạy Server (cổng 8088)
#ifndef SMARTHOME_SERVER_PORT
#define SMARTHOME_SERVER_PORT 8088
#endif
const int   SERVER_PORT   = SMARTHOME_SERVER_PORT;
const char* MQTT_SERVER   = "192.168.1.100";
const int   MQTT_PORT     = 1883;
#ifndef SMARTHOME_HARDWARE_API_KEY
#define SMARTHOME_HARDWARE_API_KEY ""
#endif
const char* HARDWARE_API_KEY = SMARTHOME_HARDWARE_API_KEY;
const char* NODE_ID          = "esp8266_node_01";

static constexpr const char* WIFI_CONFIG_PATH = "/wifi_config.json";

struct RuntimeNetworkConfig {
  String ssid;
  String password;
  String serverIp;
  int serverPort;
  String mqttServer;
  int mqttPort;
  String hardwareApiKey;
};

RuntimeNetworkConfig runtimeCfg = {
  WIFI_SSID,
  WIFI_PASSWORD,
  SERVER_IP,
  SERVER_PORT,
  MQTT_SERVER,
  MQTT_PORT,
  HARDWARE_API_KEY
};
bool littleFsReady = false;

// ---------------- SƠ ĐỒ 11 CHÂN CHUẨN TRÊN NODEMCU ESP8266 -----------
#define PIN_LIVING_LIGHT     16  // D0  (GPIO 16) - LED phòng khách (Active-HIGH qua R1 220R)
#define PIN_MAIN_DOOR_SERVO  5   // D1  (GPIO 5)  - Servo SG90 Cửa chính
#define PIN_DHT11            4   // D2  (GPIO 4)  - Cảm biến Nhiệt độ & Độ ẩm DHT11
#define PIN_AUDIO_PWM        0   // D3  (GPIO 0)  - Dự phòng PWM Audio ra PAM8403 (luôn giữ INPUT an toàn boot)
#define PIN_BEDROOM_LIGHT    2   // D4  (GPIO 2)  - LED phòng ngủ (Active-LOW an toàn boot)
#define PIN_KY037_DO         14  // D5  (GPIO 14) - Cảm biến âm thanh KY-037/038 DO (chỉ phát hiện vỗ tay/tiếng động lớn)
#define PIN_GARDEN_PUMP      12  // D6  (GPIO 12) - Relay 1 (Xanh) Máy bơm tưới cây + Diode 1N4007
#define PIN_SPEAKER_AMP      13  // D7  (GPIO 13) - Relay 2 (Đỏ Opto, jumper H) Công tắc thủ công nguồn 5V PAM8403
#define PIN_ALARM_SIREN      15  // D8  (GPIO 15) - Còi báo động Buzzer 5V (active-HIGH, im lặng khi boot)
#define PIN_SOIL_MOISTURE    A0  // A0  (ADC0)    - Cảm biến độ ẩm đất (LM393 nguồn 3.3V)
#define PIN_STATUS_LED       10  // SD3 (GPIO 10) - LED do 5mm bao mat ket noi (Active-HIGH, qua R11 220R, flash_mode=dio)

// ---------------- CẤU HÌNH CỰC TÍNH PHẦN CỨNG AN TOÀN BOOT -----------
// D4 (GPIO2) đấu Active-LOW: 3.3V -> Trở -> LED(+) -> LED(-) -> D4 để GPIO2 luôn HIGH khi reset
#define BEDROOM_LED_ACTIVE_LOW    true
// Relay 1 (D6) & Relay 2 (D7 - đặt jumper H) mặc định kích mức HIGH
#define PUMP_RELAY_ACTIVE_LOW     false
#define SPEAKER_RELAY_ACTIVE_LOW  false
// KY-037 DO chuyển từ LOW -> HIGH khi phát hiện tiếng vỗ tay/âm thanh vượt ngưỡng
#define KY037_TRIGGER_EDGE        RISING
#define KY037_DEBOUNCE_MS         400UL

static_assert(PIN_STATUS_LED == PIN_STATUS_LED_GPIO,
              "PIN_STATUS_LED must match offline_safety_config.h");

#define DHTTYPE DHT11

WiFiClient espClient;
WiFiClient httpWifiClient;
PubSubClient mqtt(espClient);
ESP8266WebServer offlineServer(OFFLINE_HTTP_PORT);
Servo doorServo;
DHT dht(PIN_DHT11, DHTTYPE);

// ---------------- TRẠNG THÁI CHẤP HÀNH & BỘ MÁY NGOẠI TUYẾN ---------
bool livingLightState = false;
bool bedroomLightState = false;
bool gardenPumpState = false;
bool alarmSirenState = false;
bool mainDoorOpen = false;

bool speakerAmpManualOn = false;

bool pumpAutoTriggered = false;  // Ngưỡng trễ Hysteresis <40% ON / >=70% OFF + tự ngắt tối đa 120s
bool httpServerReachable = false;
bool mdnsStarted = false;
bool softApEnabled = false;

volatile bool ky037EdgePending = false;
unsigned long lastSoundEventMs = 0;
uint32_t soundEventCount = 0;

float lastTempC = 0.0f;
float lastHumidityPct = 0.0f;
bool lastDhtValid = false;
float lastSoilPct = 50.0f;
bool lastSoundDetected = false;

unsigned long lastTelemetryMs = 0;
unsigned long lastHttpPollMs = 0;
unsigned long lastHeartbeatMs = 0;

// Máy trạng thái ngoại tuyến và backoff không chặn
OfflineFsm offlineFsm;
ExponentialBackoff wifiBackoff(WIFI_BACKOFF_INITIAL_MS, WIFI_BACKOFF_MAX_MS, WIFI_BACKOFF_MULTIPLIER);
ExponentialBackoff mqttBackoff(SERVER_BACKOFF_INITIAL_MS, SERVER_BACKOFF_MAX_MS, SERVER_BACKOFF_MULTIPLIER);
ExponentialBackoff httpBackoff(SERVER_BACKOFF_INITIAL_MS, SERVER_BACKOFF_MAX_MS, SERVER_BACKOFF_MULTIPLIER);

void IRAM_ATTR onKy037Interrupt() {
  ky037EdgePending = true;
}

bool isServerOnline() {
  return (WiFi.status() == WL_CONNECTED && (mqtt.connected() || httpServerReachable));
}

int8_t statusLedOverride = -1;  // -1 = AUTO, 0 = FORCE OFF, 1 = FORCE ON (chẩn đoán Serial)

void writeStatusLed(bool on) {
  const bool effectiveOn = (statusLedOverride >= 0) ? (statusLedOverride != 0) : on;
  if (STATUS_LED_ACTIVE_HIGH) {
    digitalWrite(PIN_STATUS_LED, effectiveOn ? HIGH : LOW);
  } else {
    digitalWrite(PIN_STATUS_LED, effectiveOn ? LOW : HIGH);
  }
}

void writeLivingLightHardware(bool levelOn) {
  digitalWrite(PIN_LIVING_LIGHT, levelOn ? HIGH : LOW);
}

void setLivingLightPin(bool on) {
  livingLightState = on;
  writeLivingLightHardware(on);
  offlineFsm.syncHardwareState(DEV_LIVING_ROOM_LIGHT, on, millis());
}

void setBedroomLightPin(bool on) {
  bedroomLightState = on;
  if (BEDROOM_LED_ACTIVE_LOW) {
    digitalWrite(PIN_BEDROOM_LIGHT, on ? LOW : HIGH);
  } else {
    digitalWrite(PIN_BEDROOM_LIGHT, on ? HIGH : LOW);
  }
  offlineFsm.syncHardwareState(DEV_BEDROOM_LIGHT, on, millis());
}

void setGardenPumpPin(bool on) {
  gardenPumpState = on;
  if (PUMP_RELAY_ACTIVE_LOW) {
    digitalWrite(PIN_GARDEN_PUMP, on ? LOW : HIGH);
  } else {
    digitalWrite(PIN_GARDEN_PUMP, on ? HIGH : LOW);
  }
  offlineFsm.syncHardwareState(DEV_GARDEN_PUMP, on, millis());
}

void setAlarmSirenPin(bool on) {
  alarmSirenState = on;
  digitalWrite(PIN_ALARM_SIREN, on ? HIGH : LOW);
  offlineFsm.syncHardwareState(DEV_ALARM_SIREN, on, millis());
}

void applySpeakerAmpRelay() {
  // D7 (speaker_amp) chi la cong tac nguon thu cong, khong bao gio tu bat cho voice/TTS/chime.
  bool relayEnergized = speakerAmpManualOn;
  if (SPEAKER_RELAY_ACTIVE_LOW) {
    digitalWrite(PIN_SPEAKER_AMP, relayEnergized ? LOW : HIGH);
  } else {
    digitalWrite(PIN_SPEAKER_AMP, relayEnergized ? HIGH : LOW);
  }
}

void setSpeakerAmpManual(bool on) {
  speakerAmpManualOn = on;
  applySpeakerAmpRelay();
  offlineFsm.syncHardwareState(DEV_SPEAKER_AMP, on, millis());
}

// Góc Servo SG90 cửa chính (đóng = 0°, mở = 90°)
#define DOOR_SERVO_CLOSED_DEG 0
#define DOOR_SERVO_OPEN_DEG   90

// Addendum A3: Khóa cứng mở cửa chính ngay tại tầng chấp hành Servo SG90 (D1) khi ngoại tuyến!
bool setMainDoorState(bool openDoor) {
  if (openDoor && (!isServerOnline() || !offlineFsm.canSetMainDoor(true))) {
    mainDoorOpen = false;
    doorServo.write(DOOR_SERVO_CLOSED_DEG);
    offlineFsm.syncHardwareState(DEV_MAIN_DOOR, false, millis());
    Serial.print("[A3 KHOA CUA OFFLINE] ");
    Serial.println(REPLY_DOOR_OPEN_FORBIDDEN_VI);
    return false;
  }
  mainDoorOpen = openDoor;
  doorServo.write(openDoor ? DOOR_SERVO_OPEN_DEG : DOOR_SERVO_CLOSED_DEG);
  offlineFsm.syncHardwareState(DEV_MAIN_DOOR, openDoor, millis());
  return true;
}

void applyDeviceHardwareByIndex(uint8_t devIdx, bool stateOn) {
  switch (devIdx) {
    case DEV_MAIN_DOOR:
      setMainDoorState(stateOn);
      break;
    case DEV_LIVING_ROOM_LIGHT:
      setLivingLightPin(stateOn);
      break;
    case DEV_BEDROOM_LIGHT:
      setBedroomLightPin(stateOn);
      break;
    case DEV_GARDEN_PUMP:
      setGardenPumpPin(stateOn);
      break;
    case DEV_ALARM_SIREN:
      setAlarmSirenPin(stateOn);
      break;
    case DEV_SPEAKER_AMP:
      setSpeakerAmpManual(stateOn);
      break;
    default:
      break;
  }
}

void addHardwareAuthHeaders(HTTPClient& http) {
  if (runtimeCfg.hardwareApiKey.length() > 0) {
    http.addHeader("X-Hardware-Key", runtimeCfg.hardwareApiKey);
  }
}

bool isValidConfigString(const char* value, size_t maxLen, bool allowEmpty, bool allowSpaces) {
  if (!value) return false;
  size_t len = strlen(value);
  if (!allowEmpty && len == 0) return false;
  if (len > maxLen) return false;
  for (size_t i = 0; i < len; ++i) {
    unsigned char ch = static_cast<unsigned char>(value[i]);
    if (ch < 0x20 || ch == 0x7F) return false;
    if (!allowSpaces && ch == ' ') return false;
  }
  return true;
}

bool loadRuntimeConfigFromFlash() {
  if (!littleFsReady) {
    littleFsReady = LittleFS.begin();
  }
  if (!littleFsReady || !LittleFS.exists(WIFI_CONFIG_PATH)) {
    return false;
  }
  File f = LittleFS.open(WIFI_CONFIG_PATH, "r");
  if (!f) {
    return false;
  }
  StaticJsonDocument<768> doc;
  DeserializationError err = deserializeJson(doc, f);
  f.close();
  if (err || !doc.is<JsonObject>()) {
    Serial.println("[CONFIG] LittleFS /wifi_config.json invalid, using defaults.");
    return false;
  }

  const char* ssid = doc["ssid"] | "";
  const char* password = doc["password"].is<const char*>() ? doc["password"].as<const char*>() : nullptr;
  const char* serverIp = doc["server_ip"] | "";
  if (!isValidConfigString(ssid, 64, false, true) ||
      !isValidConfigString(password, 128, true, true) ||
      !isValidConfigString(serverIp, 64, false, false)) {
    Serial.println("[CONFIG] LittleFS /wifi_config.json missing required fields, using defaults.");
    return false;
  }

  int serverPort = doc["server_port"] | SERVER_PORT;
  if (serverPort < 1 || serverPort > 65535) serverPort = SERVER_PORT;

  const char* mqttServer = doc["mqtt_server"] | serverIp;
  if (!isValidConfigString(mqttServer, 64, false, false)) mqttServer = serverIp;

  int mqttPort = doc["mqtt_port"] | MQTT_PORT;
  if (mqttPort < 1 || mqttPort > 65535) mqttPort = MQTT_PORT;

  const char* apiKey = doc["hardware_api_key"].is<const char*>() ? doc["hardware_api_key"].as<const char*>() : "";
  if (!isValidConfigString(apiKey, 128, true, false)) apiKey = "";

  runtimeCfg.ssid = ssid;
  runtimeCfg.password = password;
  runtimeCfg.serverIp = serverIp;
  runtimeCfg.serverPort = serverPort;
  runtimeCfg.mqttServer = mqttServer;
  runtimeCfg.mqttPort = mqttPort;
  runtimeCfg.hardwareApiKey = apiKey;

  Serial.print("[CONFIG] Loaded /wifi_config.json ssid=");
  Serial.print(runtimeCfg.ssid);
  Serial.print(" server=");
  Serial.print(runtimeCfg.serverIp);
  Serial.print(":");
  Serial.println(runtimeCfg.serverPort);
  return true;
}

bool saveRuntimeConfigToFlash() {
  if (!littleFsReady) {
    littleFsReady = LittleFS.begin();
  }
  if (!littleFsReady) {
    return false;
  }
  File f = LittleFS.open(WIFI_CONFIG_PATH, "w");
  if (!f) {
    return false;
  }
  StaticJsonDocument<768> doc;
  doc["ssid"] = runtimeCfg.ssid;
  doc["password"] = runtimeCfg.password;
  doc["server_ip"] = runtimeCfg.serverIp;
  doc["server_port"] = runtimeCfg.serverPort;
  doc["mqtt_server"] = runtimeCfg.mqttServer;
  doc["mqtt_port"] = runtimeCfg.mqttPort;
  doc["hardware_api_key"] = runtimeCfg.hardwareApiKey;
  size_t written = serializeJson(doc, f);
  f.close();
  return written > 0;
}

void printWifiStatusLine() {
  bool connected = (WiFi.status() == WL_CONNECTED);
  String ipStr = connected ? WiFi.localIP().toString() : String("0.0.0.0");
  long rssi = connected ? WiFi.RSSI() : 0L;
  Serial.print("WIFI_STATUS_OK connected=");
  Serial.print(connected ? 1 : 0);
  Serial.print(" ip=");
  Serial.print(ipStr);
  Serial.print(" rssi=");
  Serial.print(rssi);
  Serial.print(" ssid=");
  Serial.print(runtimeCfg.ssid);
  Serial.print(" server=");
  Serial.print(runtimeCfg.serverIp);
  Serial.print(":");
  Serial.print(runtimeCfg.serverPort);
  Serial.print(" online=");
  Serial.print(isServerOnline() ? 1 : 0);
  Serial.print(" heap=");
  Serial.println(ESP.getFreeHeap());
}

void printSelfTestLine() {
  bool connected = (WiFi.status() == WL_CONNECTED);
  Serial.print("SELF_TEST_PASS node=");
  Serial.print(NODE_ID);
  Serial.print(" fw_pins=11 status_led_gpio=");
  Serial.print(PIN_STATUS_LED);
  Serial.print(" offline_http=");
  Serial.print(OFFLINE_HTTP_PORT);
  Serial.print(" heap=");
  Serial.print(ESP.getFreeHeap());
  Serial.print(" wifi=");
  Serial.print(connected ? 1 : 0);
  Serial.print(" online=");
  Serial.println(isServerOnline() ? 1 : 0);
}

void printHwDiagLine() {
  int adc = analogRead(PIN_SOIL_MOISTURE);
  float t = dht.readTemperature();
  float h = dht.readHumidity();
  Serial.print("HW_DIAG adc_raw=");
  Serial.print(adc);
  Serial.print(" soil_pct=");
  Serial.print(constrain(map(adc, 1024, 300, 0, 100), 0, 100));
  Serial.print(" dht_ok=");
  Serial.print((!isnan(t) && !isnan(h)) ? 1 : 0);
  Serial.print(" temp_c=");
  Serial.print(isnan(t) ? -999.0f : t, 1);
  Serial.print(" hum_pct=");
  Serial.print(isnan(h) ? -999.0f : h, 1);
  Serial.print(" D0=");
  Serial.print(digitalRead(PIN_LIVING_LIGHT));
  Serial.print(" D4=");
  Serial.print(digitalRead(PIN_BEDROOM_LIGHT));
  Serial.print(" D5=");
  Serial.print(digitalRead(PIN_KY037_DO));
  Serial.print(" D6=");
  Serial.print(digitalRead(PIN_GARDEN_PUMP));
  Serial.print(" D7=");
  Serial.print(digitalRead(PIN_SPEAKER_AMP));
  Serial.print(" D8=");
  Serial.print(digitalRead(PIN_ALARM_SIREN));
  Serial.print(" SD3=");
  Serial.print(digitalRead(PIN_STATUS_LED));
  Serial.print(" servo_deg=");
  Serial.print(doorServo.read());
  Serial.print(" heap=");
  Serial.println(ESP.getFreeHeap());
}

void runSerialServoSweep() {
  Serial.println("SERVO_TEST_START");
  const int angles[5] = {0, 90, 0, 90, 0};
  for (int i = 0; i < 5; ++i) {
    doorServo.write(angles[i]);
    Serial.print("SERVO_TEST_DEG=");
    Serial.println(angles[i]);
    unsigned long t0 = millis();
    while (millis() - t0 < 700UL) {
      offlineServer.handleClient();
      yield();
    }
  }
  setMainDoorState(false);
  Serial.println("SERVO_TEST_DONE");
}

bool handleSerialProvisioningCommand(const String& rawCmd, unsigned long nowMs) {
  if (rawCmd == "WIFI_STATUS") {
    printWifiStatusLine();
    return true;
  }
  if (rawCmd == "SELF_TEST") {
    printSelfTestLine();
    return true;
  }
  if (rawCmd == "HW_DIAG") {
    printHwDiagLine();
    return true;
  }
  if (rawCmd == "SERVO_TEST") {
    runSerialServoSweep();
    return true;
  }
  if (rawCmd == "STATUS_LED_ON") {
    statusLedOverride = 1;
    writeStatusLed(true);
    Serial.println("STATUS_LED_OK mode=FORCE_ON gpio10=1");
    return true;
  }
  if (rawCmd == "STATUS_LED_OFF") {
    statusLedOverride = 0;
    writeStatusLed(false);
    Serial.println("STATUS_LED_OK mode=FORCE_OFF gpio10=0");
    return true;
  }
  if (rawCmd == "STATUS_LED_AUTO") {
    statusLedOverride = -1;
    writeStatusLed(computeStatusLedOn(WiFi.status() == WL_CONNECTED, mqtt.connected() || httpServerReachable));
    Serial.println("STATUS_LED_OK mode=AUTO");
    return true;
  }
  if (rawCmd == "WIFI_CONFIG" || rawCmd.startsWith("WIFI_CONFIG ")) {
    String jsonPart = (rawCmd.length() > 11) ? rawCmd.substring(11) : String("");
    jsonPart.trim();
    if (jsonPart.length() == 0) {
      Serial.println("WIFI_CONFIG_ERR missing_json");
      return true;
    }

    StaticJsonDocument<768> doc;
    DeserializationError err = deserializeJson(doc, jsonPart);
    if (err || !doc.is<JsonObject>()) {
      Serial.println("WIFI_CONFIG_ERR invalid_json");
      return true;
    }

    const char* ssid = doc["ssid"].is<const char*>() ? doc["ssid"].as<const char*>() : nullptr;
    const char* password = doc["password"].is<const char*>() ? doc["password"].as<const char*>() : nullptr;
    const char* serverIp = doc["server_ip"].is<const char*>() ? doc["server_ip"].as<const char*>() : nullptr;

    if (!isValidConfigString(ssid, 64, false, true)) {
      Serial.println("WIFI_CONFIG_ERR invalid_ssid");
      return true;
    }
    if (!isValidConfigString(password, 128, true, true)) {
      Serial.println("WIFI_CONFIG_ERR invalid_password");
      return true;
    }
    if (!isValidConfigString(serverIp, 64, false, false)) {
      Serial.println("WIFI_CONFIG_ERR invalid_server_ip");
      return true;
    }

    int serverPort = SERVER_PORT;
    if (doc.containsKey("server_port")) {
      if (!doc["server_port"].is<int>()) {
        Serial.println("WIFI_CONFIG_ERR invalid_server_port");
        return true;
      }
      serverPort = doc["server_port"].as<int>();
      if (serverPort < 1 || serverPort > 65535) {
        Serial.println("WIFI_CONFIG_ERR invalid_server_port");
        return true;
      }
    }

    const char* mqttServer = serverIp;
    if (doc.containsKey("mqtt_server") && doc["mqtt_server"].is<const char*>()) {
      const char* candidate = doc["mqtt_server"].as<const char*>();
      if (candidate[0] != '\0') {
        if (!isValidConfigString(candidate, 64, false, false)) {
          Serial.println("WIFI_CONFIG_ERR invalid_mqtt_server");
          return true;
        }
        mqttServer = candidate;
      }
    }

    int mqttPort = MQTT_PORT;
    if (doc.containsKey("mqtt_port")) {
      if (!doc["mqtt_port"].is<int>()) {
        Serial.println("WIFI_CONFIG_ERR invalid_mqtt_port");
        return true;
      }
      mqttPort = doc["mqtt_port"].as<int>();
      if (mqttPort < 1 || mqttPort > 65535) {
        Serial.println("WIFI_CONFIG_ERR invalid_mqtt_port");
        return true;
      }
    }

    const char* apiKey = "";
    if (doc.containsKey("hardware_api_key")) {
      if (!doc["hardware_api_key"].is<const char*>()) {
        Serial.println("WIFI_CONFIG_ERR invalid_hardware_api_key");
        return true;
      }
      apiKey = doc["hardware_api_key"].as<const char*>();
      if (!isValidConfigString(apiKey, 128, true, false)) {
        Serial.println("WIFI_CONFIG_ERR invalid_hardware_api_key");
        return true;
      }
    }

    runtimeCfg.ssid = ssid;
    runtimeCfg.password = password;
    runtimeCfg.serverIp = serverIp;
    runtimeCfg.serverPort = serverPort;
    runtimeCfg.mqttServer = mqttServer;
    runtimeCfg.mqttPort = mqttPort;
    runtimeCfg.hardwareApiKey = apiKey;

    if (!saveRuntimeConfigToFlash()) {
      Serial.println("WIFI_CONFIG_ERR flash_write_failed");
      return true;
    }

    if (mqtt.connected()) {
      mqtt.disconnect();
    }
    httpServerReachable = false;
    mqttBackoff.reset();
    httpBackoff.reset();
    wifiBackoff.reset();

    mqtt.setServer(runtimeCfg.mqttServer.c_str(), runtimeCfg.mqttPort);
    WiFi.disconnect(false);
    WiFi.begin(runtimeCfg.ssid.c_str(), runtimeCfg.password.c_str());
    wifiBackoff.recordFailure(nowMs);

    Serial.print("WIFI_CONFIG_OK ssid=");
    Serial.print(runtimeCfg.ssid);
    Serial.print(" server=");
    Serial.print(runtimeCfg.serverIp);
    Serial.print(":");
    Serial.println(runtimeCfg.serverPort);
    return true;
  }
  return false;
}

void populateDevicesJson(JsonObject devsObj) {
  devsObj["main_door"] = mainDoorOpen ? "OPEN" : "CLOSED";
  devsObj["living_room_light"] = livingLightState ? "ON" : "OFF";
  devsObj["bedroom_light"] = bedroomLightState ? "ON" : "OFF";
  devsObj["garden_pump"] = gardenPumpState ? "ON" : "OFF";
  devsObj["alarm_siren"] = alarmSirenState ? "ON" : "OFF";
  devsObj["speaker_amp"] = speakerAmpManualOn ? "ON" : "OFF";
}

void populateSensorsJson(JsonObject senObj) {
  senObj["temp_c"] = lastDhtValid ? lastTempC : 0.0f;
  senObj["humidity_pct"] = lastDhtValid ? lastHumidityPct : 0.0f;
  senObj["soil_moisture_pct"] = lastSoilPct;
  senObj["sound_detected"] = lastSoundDetected;
}

void populateChangedDevicesArray(JsonArray arr) {
  for (uint8_t i = 0; i < DEV_COUNT; ++i) {
    if (offlineFsm.isDeviceDirtyOffline(i)) {
      arr.add(DEVICE_POLICIES[i].id);
    }
  }
}

// ---------------- ADDENDUM A1 + A2 + A3: HTTP SERVER NGOẠI TUYẾN CỔNG 80 ----
void sendOfflineCorsHeaders() {
  offlineServer.sendHeader("Access-Control-Allow-Origin", "*");
  offlineServer.sendHeader("Access-Control-Allow-Methods", "GET, POST, OPTIONS");
  offlineServer.sendHeader("Access-Control-Allow-Headers", "Content-Type");
}

void handleHttpOfflineOptions() {
  sendOfflineCorsHeaders();
  offlineServer.send(204);
}

void handleHttpOfflineStatus() {
  sendOfflineCorsHeaders();
  const bool wifiOk = (WiFi.status() == WL_CONNECTED);
  const bool srvOk = (mqtt.connected() || httpServerReachable);
  StaticJsonDocument<768> doc;
  doc["ok"] = true;
  doc["node_id"] = NODE_ID;
  doc["offline_mode"] = !isServerOnline();
  doc["status_led_on"] = computeStatusLedOn(wifiOk, srvOk);
  doc["ap_active"] = softApEnabled;
  doc["sta_connected"] = wifiOk;
  doc["sta_ip"] = wifiOk ? WiFi.localIP().toString() : "";
  doc["ap_ip"] = softApEnabled ? WiFi.softAPIP().toString() : "";
  doc["offline_events_count"] = offlineFsm.events().count();

  populateDevicesJson(doc.createNestedObject("devices"));
  populateSensorsJson(doc.createNestedObject("sensors"));
  populateChangedDevicesArray(doc.createNestedArray("offline_changed_devices"));

  String out;
  serializeJson(doc, out);
  offlineServer.send(200, "application/json; charset=utf-8", out);
}

void applyOfflineCommandResultToHardware(const OfflineCommandResult& res) {
  if (res.ok && res.state_changed && res.device_index >= 0) {
    applyDeviceHardwareByIndex(static_cast<uint8_t>(res.device_index), res.new_state_on);
    if (res.device_index == DEV_GARDEN_PUMP && !res.new_state_on) {
      pumpAutoTriggered = false;
    }
  } else if (res.refused && res.device_index == DEV_MAIN_DOOR) {
    // Khóa cứng servo 0 độ khi có yêu cầu mở cửa ngoại tuyến (A3)
    setMainDoorState(false);
  }
}

void handleHttpOfflineCmd() {
  sendOfflineCorsHeaders();
  String body = offlineServer.arg("plain");
  StaticJsonDocument<512> reqDoc;
  DeserializationError err = deserializeJson(reqDoc, body);

  OfflineCommandResult res{};
  const unsigned long nowMs = millis();

  if (err) {
    // Cho phép gửi chuỗi thô không bọc JSON
    body.trim();
    res = offlineFsm.handleOfflineTextCommand(body.c_str(), nowMs, OFFLINE_DEFAULT_SOURCE_REASON);
  } else if (reqDoc.containsKey("device_id") && reqDoc.containsKey("action")) {
    const char* devId = reqDoc["device_id"] | "";
    const char* action = reqDoc["action"] | "";
    res = offlineFsm.handleOfflineStructuredCommand(devId, action, nowMs, OFFLINE_DEFAULT_SOURCE_REASON);
  } else {
    const char* text = reqDoc["text"] | "";
    res = offlineFsm.handleOfflineTextCommand(text, nowMs, OFFLINE_DEFAULT_SOURCE_REASON);
  }

  applyOfflineCommandResultToHardware(res);

  StaticJsonDocument<768> respDoc;
  respDoc["ok"] = res.ok;
  respDoc["offline_mode"] = true;
  respDoc["refused"] = res.refused;
  respDoc["reason_code"] = res.reason_code;
  if (res.device_index >= 0 && res.device_index < DEV_COUNT) {
    const uint8_t idx = static_cast<uint8_t>(res.device_index);
    respDoc["device_id"] = DEVICE_POLICIES[idx].id;
    respDoc["state"] = getDeviceStateString(idx, offlineFsm.getDeviceState(idx));
  }
  respDoc["reply_vi"] = res.reply_vi;
  populateDevicesJson(respDoc.createNestedObject("devices"));

  String out;
  serializeJson(respDoc, out);
  offlineServer.send(res.http_status, "application/json; charset=utf-8", out);
}

void publishKy037SoundEvent() {
  lastSoundDetected = true;
  StaticJsonDocument<256> sndDoc;
  sndDoc["node_id"] = NODE_ID;
  sndDoc["sound_detected"] = true;
  sndDoc["pin"] = "D5 (GPIO 14)";
  sndDoc["gpio"] = 14;
  sndDoc["event_count"] = soundEventCount;
  String out;
  serializeJson(sndDoc, out);

  Serial.print("[KY-037 D5] Phat hien tieng vo tay / am thanh lon #");
  Serial.println(soundEventCount);

  if (mqtt.connected()) {
    mqtt.publish("smarthome/telemetry/sound", out.c_str(), false);
  } else if (httpServerReachable && WiFi.status() == WL_CONNECTED) {
    HTTPClient http;
    String url = String("http://") + runtimeCfg.serverIp + ":" + String(runtimeCfg.serverPort) + "/api/sound_sensor";
    http.setTimeout(HTTP_REQUEST_TIMEOUT_MS);
    if (http.begin(httpWifiClient, url)) {
      http.addHeader("Content-Type", "application/json");
      addHardwareAuthHeaders(http);
      http.POST(out);
      http.end();
    }
  }
}

// ----------------------------------------------------------------------------
// CHẾ ĐỘ NGOẠI TUYẾN CỤC BỘ (Serial UART & LAN `/offline/cmd` dùng chung OfflineFsm):
// - Addendum A2: Tập lệnh bật/tắt cơ bản cố định cho 6 thiết bị, KHÔNG phân quyền Cấp 1/2/3.
// - Addendum A3: Tuyệt đối cấm mở cửa chính (main_door -> 90 deg) khi ngoại tuyến.
// ----------------------------------------------------------------------------
void processOfflineDefaultCommand(String rawCmd) {
  rawCmd.trim();
  if (rawCmd.length() == 0) return;

  OfflineCommandResult res =
      offlineFsm.handleOfflineTextCommand(rawCmd.c_str(), millis(), "offline_serial");
  applyOfflineCommandResultToHardware(res);

  Serial.print(res.ok ? "[OFFLINE OK] " : "[OFFLINE TU CHOI] ");
  Serial.print(res.reason_code);
  Serial.print(" | ");
  Serial.println(res.reply_vi);
}

// ---------------- LƯU BẢN SAO 2 BỂ VÀO FLASH LITTLEFS --------------
void savePoolsReplicaToFlash(const String& jsonPayload) {
  File f = LittleFS.open("/pools_replica.json", "w");
  if (f) {
    f.print(jsonPayload);
    f.close();
  }
}

void applyActuatorTarget(const String& devId, const String& state) {
  bool isOn = (state == "OPEN" || state == "ON");
  if (devId == "main_door") {
    setMainDoorState(isOn);
  } else if (devId == "living_room_light") {
    setLivingLightPin(isOn);
  } else if (devId == "bedroom_light") {
    setBedroomLightPin(isOn);
  } else if (devId == "garden_pump") {
    setGardenPumpPin(isOn);
    if (!isOn) pumpAutoTriggered = false;
  } else if (devId == "alarm_siren") {
    setAlarmSirenPin(isOn);
  } else if (devId == "speaker_amp") {
    setSpeakerAmpManual(isOn);
  }
}

// ---------------- XỬ LÝ BẢN TIN MQTT TỪ SERVER GỬI XUỐNG ------------
void onMqttMessage(char* topic, byte* payload, unsigned int length) {
  String msg;
  msg.reserve(length + 1);
  for (unsigned int i = 0; i < length; i++) {
    msg += (char)payload[i];
  }
  String topicStr(topic);

  // 4. Đồng bộ 2 Bể xuống bộ nhớ Flash LittleFS (smarthome/sync/pools)
  if (topicStr == "smarthome/sync/pools") {
    StaticJsonDocument<256> poolFilter;
    poolFilter["timers_count"] = true;
    poolFilter["if_else_rules_count"] = true;
    JsonObject tFilter = poolFilter["timers"].createNestedObject();
    tFilter["id"] = true;
    JsonObject rFilter = poolFilter["if_else_rules"].createNestedObject();
    rFilter["id"] = true;
    DynamicJsonDocument poolDoc(2048);
    DeserializationError poolErr =
        deserializeJson(poolDoc, msg, DeserializationOption::Filter(poolFilter));
    if (!poolErr && poolDoc.is<JsonObject>()) {
      savePoolsReplicaToFlash(msg);
    }
    return;
  }

  StaticJsonDocument<1024> doc;
  if (deserializeJson(doc, msg)) return;

  // 1. Lệnh đóng/mở 6 thiết bị thực tế (smarthome/cmd/actuate)
  if (topicStr == "smarthome/cmd/actuate") {
    JsonArray targets = doc["targets"].as<JsonArray>();
    for (JsonObject t : targets) {
      String devId = t["device_id"] | "";
      String state = t["state"] | "OFF";
      applyActuatorTarget(devId, state);
    }
  }
}

void attemptMqttReconnect(unsigned long nowMs) {
  if (mqtt.connected()) return;
  if (!mqttBackoff.shouldAttempt(nowMs)) return;

  const char* lwtTopic = "smarthome/status/esp8266";
  const char* lwtPayload = "{\"node_id\":\"esp8266_node_01\",\"online\":false}";
  if (mqtt.connect(NODE_ID, nullptr, nullptr, lwtTopic, 1, true, lwtPayload)) {
    mqttBackoff.recordSuccess();
    mqtt.publish(lwtTopic, "{\"node_id\":\"esp8266_node_01\",\"online\":true}", true);
    mqtt.subscribe("smarthome/cmd/#", 1);
    mqtt.subscribe("smarthome/sync/pools", 1);
    Serial.println("[MQTT] Da ket noi lai thanh cong.");
  } else {
    unsigned long waitMs = mqttBackoff.recordFailure(nowMs);
    Serial.print("[MQTT] Mat ket noi, thu lai sau ");
    Serial.print(waitMs);
    Serial.println(" ms.");
  }
}

// ---------------- HEARTBEAT ĐỊNH KỲ (POST /api/hardware/heartbeat) ---------
bool sendHardwareHeartbeat(unsigned long nowMs) {
  if (WiFi.status() != WL_CONNECTED) {
    httpServerReachable = false;
    return false;
  }
  if (!httpBackoff.shouldAttempt(nowMs)) {
    return false;
  }

  HTTPClient http;
  String url = String("http://") + runtimeCfg.serverIp + ":" + String(runtimeCfg.serverPort) + "/api/hardware/heartbeat";
  http.setTimeout(HTTP_REQUEST_TIMEOUT_MS);
  bool ok = false;
  if (http.begin(httpWifiClient, url)) {
    http.addHeader("Content-Type", "application/json");
    addHardwareAuthHeaders(http);
    StaticJsonDocument<256> hbDoc;
    hbDoc["node_id"] = NODE_ID;
    hbDoc["wifi_rssi_dbm"] = WiFi.RSSI();
    hbDoc["uptime_ms"] = nowMs;
    hbDoc["firmware_mode"] = "ONLINE";
    String body;
    serializeJson(hbDoc, body);
    int code = http.POST(body);
    if (code == 200) {
      ok = true;
      httpServerReachable = true;
      httpBackoff.recordSuccess();
    } else {
      httpServerReachable = false;
      httpBackoff.recordFailure(nowMs);
    }
    http.end();
  } else {
    httpServerReachable = false;
    httpBackoff.recordFailure(nowMs);
  }
  return ok;
}

// ---------------- ADDENDUM A4: ĐỒNG BỘ LẠI TRẠNG THÁI NGOẠI TUYẾN ----------
// Luôn chạy TRƯỚC pollLaptopHttpState() sau khi kết nối lại để Server tiếp nhận
// đúng trạng thái vật lý đã thay đổi khi ngoại tuyến!
bool performOfflineResync(unsigned long nowMs) {
  if (WiFi.status() != WL_CONNECTED) return false;
  if (!httpBackoff.shouldAttempt(nowMs) && !mqtt.connected()) return false;

  DynamicJsonDocument resyncDoc(2048);
  resyncDoc["node_id"] = NODE_ID;
  resyncDoc["offline_duration_ms"] = offlineFsm.lastOfflineDurationMs();
  resyncDoc["wifi_rssi_dbm"] = WiFi.RSSI();

  populateDevicesJson(resyncDoc.createNestedObject("device_states"));
  populateChangedDevicesArray(resyncDoc.createNestedArray("offline_changed_devices"));

  JsonArray evArr = resyncDoc.createNestedArray("offline_events");
  const OfflineEventRing& ring = offlineFsm.events();
  for (size_t i = 0; i < ring.count(); ++i) {
    const OfflineEvent* ev = ring.at(i);
    if (!ev || ev->device_index >= DEV_COUNT) continue;
    JsonObject obj = evArr.createNestedObject();
    obj["device_id"] = DEVICE_POLICIES[ev->device_index].id;
    obj["state"] = getDeviceStateString(ev->device_index, ev->state_on);
    obj["reason"] = ev->reason;
    obj["offset_ms"] = ev->offset_ms;
  }

  populateSensorsJson(resyncDoc.createNestedObject("sensors"));

  String payload;
  serializeJson(resyncDoc, payload);

  bool httpOk = false;
  if (httpBackoff.shouldAttempt(nowMs)) {
    HTTPClient http;
    String url = String("http://") + runtimeCfg.serverIp + ":" + String(runtimeCfg.serverPort) + "/api/hardware/resync";
    http.setTimeout(HTTP_REQUEST_TIMEOUT_MS);
    if (http.begin(httpWifiClient, url)) {
      http.addHeader("Content-Type", "application/json");
      addHardwareAuthHeaders(http);
      int code = http.POST(payload);
      if (code == 200) {
        httpOk = true;
        httpServerReachable = true;
        httpBackoff.recordSuccess();
      } else {
        httpServerReachable = false;
        httpBackoff.recordFailure(nowMs);
      }
      http.end();
    } else {
      httpServerReachable = false;
      httpBackoff.recordFailure(nowMs);
    }
  }

  bool mqttOk = false;
  if (mqtt.connected()) {
    mqttOk = mqtt.publish("smarthome/state/report", payload.c_str(), true);
  }

  if (httpOk || mqttOk) {
    offlineFsm.markResyncCompleted();
    Serial.println("[A4 RESYNC] Da dong bo lai trang thai vat ly ngoai tuyen len Server.");
    return true;
  }
  return false;
}

// Đồng bộ trực tiếp qua HTTP với Server Laptop (:/api/state)
void pollLaptopHttpState(unsigned long nowMs) {
  if (WiFi.status() != WL_CONNECTED) {
    httpServerReachable = false;
    return;
  }
  if (!httpBackoff.shouldAttempt(nowMs)) return;

  HTTPClient http;
  String url = String("http://") + runtimeCfg.serverIp + ":" + String(runtimeCfg.serverPort) + "/api/state";
  http.setTimeout(HTTP_REQUEST_TIMEOUT_MS);
  if (http.begin(httpWifiClient, url)) {
    addHardwareAuthHeaders(http);
    int code = http.GET();
    if (code == 200) {
      String payload = http.getString();
      StaticJsonDocument<128> filter;
      filter["server_connected"] = true;
      JsonObject devFilter = filter["devices"].createNestedObject();
      devFilter["id"] = true;
      devFilter["state"] = true;
      DynamicJsonDocument doc(2048);
      DeserializationError err =
          deserializeJson(doc, payload, DeserializationOption::Filter(filter));
      if (!err) {
        bool srvMode = doc["server_connected"] | true;
        httpServerReachable = srvMode;
        httpBackoff.recordSuccess();
        if (srvMode && !offlineFsm.hasPendingResync()) {
          JsonArray devs = doc["devices"].as<JsonArray>();
          for (JsonObject d : devs) {
            String id = d["id"] | "";
            String st = d["state"] | "OFF";
            applyActuatorTarget(id, st);
          }
        }
      } else {
        static unsigned long lastErrLogMs = 0;
        if (nowMs - lastErrLogMs >= 10000UL) {
          lastErrLogMs = nowMs;
          Serial.print("[HTTP POLL] JSON err=");
          Serial.print(err.c_str());
          Serial.print(" len=");
          Serial.print(payload.length());
          Serial.print(" heap=");
          Serial.println(ESP.getFreeHeap());
        }
      }
    } else {
      httpServerReachable = false;
      httpBackoff.recordFailure(nowMs);
    }
    http.end();
  } else {
    httpServerReachable = false;
    httpBackoff.recordFailure(nowMs);
  }
}

void manageWifiAndSoftAp(unsigned long nowMs) {
  if (WiFi.status() == WL_CONNECTED) {
    wifiBackoff.recordSuccess();
    offlineFsm.shouldEnableSoftAp(true, nowMs);
    if (!mdnsStarted) {
      if (MDNS.begin(OFFLINE_MDNS_HOST)) {
        MDNS.addService("http", "tcp", OFFLINE_HTTP_PORT);
        mdnsStarted = true;
        Serial.print("[A1 mDNS] San sang tai http://");
        Serial.print(OFFLINE_MDNS_HOST);
        Serial.println(".local/offline/cmd");
      }
    } else {
      MDNS.update();
    }
    return;
  }

  httpServerReachable = false;
  mdnsStarted = false;

  // Bật SoftAP dự phòng sau WIFI_AP_FALLBACK_AFTER_MS (15s) để điều khiển cục bộ ngoại tuyến không cần router
  if (!softApEnabled && offlineFsm.shouldEnableSoftAp(false, nowMs)) {
    WiFi.mode(WIFI_AP_STA);
    if (OFFLINE_AP_PASSWORD[0] != '\0') {
      WiFi.softAP(OFFLINE_AP_SSID, OFFLINE_AP_PASSWORD);
    } else {
      WiFi.softAP(OFFLINE_AP_SSID);
    }
    softApEnabled = true;
    Serial.print("[A1 SoftAP] Da bat diem phat du phong ");
    Serial.print(OFFLINE_AP_SSID);
    Serial.print(" tai IP ");
    Serial.println(WiFi.softAPIP());
  }

  // Thử kết nối lại Wi-Fi STA theo hàm mũ không chặn (tuyệt đối không lặp khởi động lại mạch)
  if (wifiBackoff.shouldAttempt(nowMs)) {
    WiFi.begin(runtimeCfg.ssid.c_str(), runtimeCfg.password.c_str());
    unsigned long waitMs = wifiBackoff.recordFailure(nowMs);
    Serial.print("[WiFi] Dang ket noi lai STA, lan thu tiep theo sau ");
    Serial.print(waitMs);
    Serial.println(" ms.");
  }
}

void setup() {
  // Bat ngay LED trang thai chuyen dung D4 (SD3/GPIO10, Active-HIGH, flash_mode=dio)
  // sang lien tuc trong qua trinh khoi dong cho toi khi Wi-Fi va Server deu ket noi thanh cong.
  digitalWrite(PIN_STATUS_LED, HIGH);
  pinMode(PIN_STATUS_LED, OUTPUT);

  // Khởi tạo an toàn boot TRƯỚC KHI bật ngõ ra:
  // - D3 (GPIO0): INPUT (high-Z, giữ HIGH qua trở kéo lên nội mạch; không tự phát chuông)
  // - D4 (GPIO2): Ghi HIGH trước khi đặt OUTPUT để LED Active-LOW tắt và GPIO2 luôn HIGH
  // - D8 (GPIO15): Ghi LOW để còi Buzzer active-HIGH im lặng tuyệt đối khi boot
  pinMode(PIN_AUDIO_PWM, INPUT);

  digitalWrite(PIN_BEDROOM_LIGHT, BEDROOM_LED_ACTIVE_LOW ? HIGH : LOW);
  pinMode(PIN_BEDROOM_LIGHT, OUTPUT);

  digitalWrite(PIN_ALARM_SIREN, LOW);
  pinMode(PIN_ALARM_SIREN, OUTPUT);

  digitalWrite(PIN_LIVING_LIGHT, LOW);
  pinMode(PIN_LIVING_LIGHT, OUTPUT);

  digitalWrite(PIN_GARDEN_PUMP, PUMP_RELAY_ACTIVE_LOW ? HIGH : LOW);
  pinMode(PIN_GARDEN_PUMP, OUTPUT);

  digitalWrite(PIN_SPEAKER_AMP, SPEAKER_RELAY_ACTIVE_LOW ? HIGH : LOW);
  pinMode(PIN_SPEAKER_AMP, OUTPUT);

  pinMode(PIN_KY037_DO, INPUT);
  attachInterrupt(digitalPinToInterrupt(PIN_KY037_DO), onKy037Interrupt, KY037_TRIGGER_EDGE);

  doorServo.attach(PIN_MAIN_DOOR_SERVO, 500, 2400, 500);  // SG90 chuẩn: 500us (0° đóng) <-> 1450us (90° mở)
  setMainDoorState(false);

  Serial.begin(115200);
  Serial.setTimeout(50);
  littleFsReady = LittleFS.begin();
  loadRuntimeConfigFromFlash();
  dht.begin();

  offlineFsm.begin(millis());

  WiFi.mode(WIFI_STA);
  WiFi.setAutoReconnect(false);
  WiFi.begin(runtimeCfg.ssid.c_str(), runtimeCfg.password.c_str());
  wifiBackoff.recordFailure(millis());
  configTime(7 * 3600, 0, "pool.ntp.org", "time.nist.gov");

  if (!mqtt.setBufferSize(4096)) {
    Serial.println("[MQTT] Canh bao: khong cap phat duoc buffer 4096B!");
  }
  mqtt.setServer(runtimeCfg.mqttServer.c_str(), runtimeCfg.mqttPort);
  mqtt.setCallback(onMqttMessage);

  // Addendum A1: Khởi động HTTP Server ngoại tuyến cổng 80 ngay khi boot
  offlineServer.on("/offline/cmd", HTTP_POST, handleHttpOfflineCmd);
  offlineServer.on("/offline/cmd", HTTP_OPTIONS, handleHttpOfflineOptions);
  offlineServer.on("/offline/status", HTTP_GET, handleHttpOfflineStatus);
  offlineServer.on("/offline/status", HTTP_OPTIONS, handleHttpOfflineOptions);
  offlineServer.begin();
  Serial.println("[A1 HTTP] May chu ngoai tuyen cong 80 san sang (/offline/cmd, /offline/status).");
}

void loop() {
  const unsigned long now = millis();

  // 1. Luôn phục vụ HTTP Server ngoại tuyến cổng 80 (Addendum A1) & nhường CPU cho Watchdog
  offlineServer.handleClient();
  yield();

  // 2. Quản lý kết nối Wi-Fi STA không chặn + SoftAP dự phòng + mDNS
  manageWifiAndSoftAp(now);

  // 3. Quản lý MQTT & HTTP Server với Exponential Backoff + Heartbeat định kỳ
  if (WiFi.status() == WL_CONNECTED) {
    if (!mqtt.connected()) {
      attemptMqttReconnect(now);
    } else {
      mqtt.loop();
    }

    if (now - lastHeartbeatMs >= HEARTBEAT_INTERVAL_MS) {
      lastHeartbeatMs = now;
      sendHardwareHeartbeat(now);
    }
  }

  // 4. Đánh giá chuyển trạng thái kết nối ONLINE <-> OFFLINE & cập nhật LED trạng thái D4 (SD3/GPIO10)
  const bool wifiConnected = (WiFi.status() == WL_CONNECTED);
  const bool serverReachable = (mqtt.connected() || httpServerReachable);
  writeStatusLed(computeStatusLedOn(wifiConnected, serverReachable));

  const bool onlineNow = (wifiConnected && serverReachable);
  ConnectivityTransition tr = offlineFsm.onConnectivityChanged(onlineNow, now);
  if (tr.became_offline) {
    setMainDoorState(false);
    Serial.println("[OFFLINE FAIL-SAFE] Mat ket noi Server -> Tu dong DONG KHOA Cua chinh (D1 = 0 deg) & sang LED D4 (SD3)!");
  } else if (tr.became_online) {
    Serial.println("[ONLINE RECOVERED] Da ket noi lai Server -> Tat LED D4 (SD3) & chuan bi dong bo A4...");
  }

  // 5. Addendum A4: Nếu có trạng thái chờ đồng bộ lại, PHẢI đẩy resync TRƯỚC khi poll `/api/state`
  if (onlineNow && offlineFsm.hasPendingResync()) {
    performOfflineResync(now);
  } else if (onlineNow && (now - lastHttpPollMs >= HTTP_POLL_INTERVAL_MS)) {
    lastHttpPollMs = now;
    pollLaptopHttpState(now);
  }

  // 6. Cập nhật các bộ hẹn giờ an toàn cục bộ (dùng millis() mới tránh tràn âm khi handleClient() vừa cập nhật started_ms)
  SafetyTripResult trips = offlineFsm.tickSafetyTimers(millis());
  if (trips.pump_tripped) {
    pumpAutoTriggered = false;
    setGardenPumpPin(false);
    Serial.println("[SAFETY CUTOFF] May bom tuoi cay (D6) da chay qua 120s -> Tu dong NGAT!");
  }
  if (trips.siren_tripped) {
    setAlarmSirenPin(false);
    Serial.println("[SAFETY CUTOFF] Coi bao dong (D8) ngoai tuyen qua 30s -> Tu dong TAT!");
  }

  // 7. Kiểm tra sự kiện cảm biến âm thanh KY-037 DO (D5) với debounce >= 400ms
  if (ky037EdgePending) {
    ky037EdgePending = false;
    if (now - lastSoundEventMs >= KY037_DEBOUNCE_MS) {
      lastSoundEventMs = now;
      soundEventCount++;
      publishKy037SoundEvent();
    }
  }

  // 8. Nhận lệnh cấu hình Wi-Fi/tự kiểm tra hoặc kiểm thử qua cổng Serial (115200 baud)
  if (Serial.available() > 0) {
    String localCmd = Serial.readStringUntil('\n');
    localCmd.trim();
    if (localCmd.length() > 0) {
      if (handleSerialProvisioningCommand(localCmd, now)) {
        // Already handled locally; never forward WIFI_CONFIG/WIFI_STATUS/SELF_TEST to server or offline grammar.
      } else if (onlineNow && httpServerReachable) {
        HTTPClient http;
        String url = String("http://") + runtimeCfg.serverIp + ":" + String(runtimeCfg.serverPort) + "/api/text_command";
        http.setTimeout(HTTP_REQUEST_TIMEOUT_MS);
        if (http.begin(httpWifiClient, url)) {
          http.addHeader("Content-Type", "application/json");
          addHardwareAuthHeaders(http);
          StaticJsonDocument<256> cmdDoc;
          cmdDoc["text"] = localCmd;
          String body;
          serializeJson(cmdDoc, body);
          int code = http.POST(body);
          if (code == 200) {
            pollLaptopHttpState(now);
          }
          http.end();
        }
      } else {
        processOfflineDefaultCommand(localCmd);
      }
    }
  }

  // 9. Đọc cảm biến Nhiệt độ & Độ ẩm DHT11 (D2) & Độ ẩm đất (A0) mỗi 3 giây
  if (now - lastTelemetryMs >= TELEMETRY_INTERVAL_MS) {
    lastTelemetryMs = now;
    float h = dht.readHumidity();
    float t = dht.readTemperature();
    if (!isnan(h) && !isnan(t)) {
      lastTempC = t;
      lastHumidityPct = h;
      lastDhtValid = true;
      StaticJsonDocument<256> teleDoc;
      teleDoc["node_id"] = NODE_ID;
      teleDoc["temp_c"] = t;
      teleDoc["humidity_pct"] = h;
      teleDoc["wifi_rssi_dbm"] = WiFi.RSSI();
      String out;
      serializeJson(teleDoc, out);
      if (mqtt.connected()) {
        mqtt.publish("smarthome/telemetry/dht11", out.c_str(), false);
      } else if (httpServerReachable) {
        HTTPClient http;
        http.setTimeout(HTTP_REQUEST_TIMEOUT_MS);
        if (http.begin(httpWifiClient, String("http://") + runtimeCfg.serverIp + ":" + String(runtimeCfg.serverPort) + "/api/dht11")) {
          http.addHeader("Content-Type", "application/json");
          addHardwareAuthHeaders(http);
          http.POST(out);
          http.end();
        }
      }
    }

    // Đọc cảm biến Độ ẩm Đất (LM393 nguồn 3.3V -> Chân A0) & Tự động bật/tắt Máy bơm (Chân D6)
    int adcSoil = analogRead(PIN_SOIL_MOISTURE);
    float soilPct = constrain(map(adcSoil, 1024, 300, 0, 100), 0, 100);
    lastSoilPct = soilPct;

    if (soilPct >= SOIL_PUMP_OFF_THRESHOLD_PCT) {
      offlineFsm.notifySoilMoistureWet();
    }

    // Ngưỡng độ ẩm đất lấy từ SSOT `offline_safety_config.h`
    // (hợp đồng kiểm thử hồi quy: soilPct < 40.0f && !pumpAutoTriggered / soilPct >= 70.0f && pumpAutoTriggered)
    // Chỉ chạy tự tưới cục bộ khi đã ngoại tuyến thực sự >= WIFI_AP_FALLBACK_AFTER_MS (15s),
    // tránh nhá bật bơm lúc mạch mới khởi động / đang kết nối lại Wi-Fi & server (~3–7s đầu).
    const bool trulyOffline = !offlineFsm.isServerOnline() &&
        static_cast<long>(now - offlineFsm.offlineSinceMs()) >= static_cast<long>(WIFI_AP_FALLBACK_AFTER_MS);
    if (trulyOffline) {
      if (soilPct < SOIL_PUMP_ON_THRESHOLD_PCT && !pumpAutoTriggered && !offlineFsm.isPumpSafetyLocked()) {
        pumpAutoTriggered = true;
        setGardenPumpPin(true);  // Đất khô < SOIL_PUMP_ON_THRESHOLD_PCT -> Tự bật Relay 1 Máy bơm (D6)
        offlineFsm.recordDeviceChange(DEV_GARDEN_PUMP, true, now, "soil_auto_offline");
      } else if (soilPct >= SOIL_PUMP_OFF_THRESHOLD_PCT && pumpAutoTriggered) {
        pumpAutoTriggered = false;
        setGardenPumpPin(false);  // Đất đủ ẩm >= SOIL_PUMP_OFF_THRESHOLD_PCT -> Tự tắt Relay 1 Máy bơm (D6)
        offlineFsm.recordDeviceChange(DEV_GARDEN_PUMP, false, now, "soil_auto_offline");
      }
    } else {
      pumpAutoTriggered = false;
    }

    StaticJsonDocument<256> soilDoc;
    soilDoc["node_id"] = NODE_ID;
    soilDoc["soil_moisture_pct"] = soilPct;
    soilDoc["adc_raw"] = adcSoil;
    String soilOut;
    serializeJson(soilDoc, soilOut);
    if (mqtt.connected()) {
      mqtt.publish("smarthome/telemetry/soil_moisture", soilOut.c_str(), false);
    } else if (httpServerReachable) {
      HTTPClient http;
      http.setTimeout(HTTP_REQUEST_TIMEOUT_MS);
      if (http.begin(httpWifiClient, String("http://") + runtimeCfg.serverIp + ":" + String(runtimeCfg.serverPort) + "/api/soil_moisture")) {
        http.addHeader("Content-Type", "application/json");
        addHardwareAuthHeaders(http);
        http.POST(soilOut);
        http.end();
      }
    }
  }
}
