
#include <WiFi.h>
#include <HTTPClient.h>
#include <OneWire.h>
#include <DallasTemperature.h>
#include <esp_system.h>
#include <esp_sntp.h>
#include <time.h>
#include "secrets.h"

// ==============================================
// AQUASENTINEL AI
// ESP32 - FASTAPI HTTP INTEGRATION
// ==============================================

const char* WIFI_SSID = AQUA_WIFI_SSID;
const char* WIFI_PASSWORD = AQUA_WIFI_PASSWORD;
const char* DEVICE_TOKEN = AQUA_DEVICE_TOKEN;

// Device-local base URL; update secrets.h when hotspot DHCP changes.
String API_BASE_URL = AQUA_API_BASE_URL;
String HEALTH_URL;
String API_URL;

// Hardware pins
#define TDS_PIN 34
#define TEMP_PIN 18

// Sampling configuration
const int SAMPLE_COUNT = 31;
const unsigned long SEND_INTERVAL_MS = 3000;
const uint8_t RETRY_QUEUE_CAPACITY = 4;
const uint8_t MAX_SEND_ATTEMPTS = 5;
const unsigned long REQUEST_TIMEOUT_MS = 5000;
const unsigned long WIFI_RECONNECT_INTERVAL_MS = 10000;
const unsigned long HEALTH_CHECK_INTERVAL_MS = 60000;

// Sensor setup
OneWire oneWire(TEMP_PIN);
DallasTemperature temperatureSensor(&oneWire);

// Device identification
const char* DEVICE_ID = "AQUASENTINEL_ESP32_01";

// Unique identifier for each ESP32 boot session.
// Prevents sequence collisions after restarting the board.
String bootId;

uint32_t sequenceNumber = 0;
unsigned long lastSampleTime = 0;
unsigned long lastReconnectAttempt = 0;
unsigned long lastHealthCheck = 0;
unsigned long nextRetryAt = 0;
uint8_t retryAttempts = 0;
bool ntpConfigured = false;
volatile bool ntpSynchronized = false;

void onNtpTimeSynchronized(struct timeval *timeInfo) {
  (void)timeInfo;
  ntpSynchronized = true;
}

struct PendingMeasurement {
  uint16_t adc;
  uint32_t voltageMv;
  float temperatureC;
  bool temperatureValid;
  uint32_t sequence;
  bool hasSampledAt;
  char sampledAt[25];
};

bool sendMeasurement(const PendingMeasurement &measurement);

PendingMeasurement retryQueue[RETRY_QUEUE_CAPACITY];
uint8_t queueHead = 0;
uint8_t queueCount = 0;

// ==============================================
// SORTING FUNCTIONS
// ==============================================

void sortRaw(uint16_t values[], int count) {

  for (int i = 0; i < count - 1; i++) {

    for (int j = 0; j < count - i - 1; j++) {

      if (values[j] > values[j + 1]) {

        uint16_t temp = values[j];
        values[j] = values[j + 1];
        values[j + 1] = temp;
      }
    }
  }
}

void sortVoltage(uint32_t values[], int count) {

  for (int i = 0; i < count - 1; i++) {

    for (int j = 0; j < count - i - 1; j++) {

      if (values[j] > values[j + 1]) {

        uint32_t temp = values[j];
        values[j] = values[j + 1];
        values[j + 1] = temp;
      }
    }
  }
}

// ==============================================
// WIFI CONNECTION
// ==============================================

bool connectWiFi() {

  WiFi.mode(WIFI_STA);
  WiFi.setSleep(false);
  WiFi.setAutoReconnect(true);

  Serial.println();
  Serial.println("Connecting to configured Wi-Fi...");

  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);

  unsigned long startTime = millis();

  while (
    WiFi.status() != WL_CONNECTED &&
    millis() - startTime < 30000
  ) {

    Serial.print(".");
    delay(500);
  }

  Serial.println();

  if (WiFi.status() == WL_CONNECTED) {

    Serial.println("Wi-Fi connected!");

    Serial.print("ESP32 IP: ");
    Serial.println(WiFi.localIP());

    Serial.print("Signal strength: ");
    Serial.print(WiFi.RSSI());
    Serial.println(" dBm");

    return true;
  }

  Serial.println("Wi-Fi connection failed.");

  return false;
}

// ==============================================
// TEST BACKEND CONNECTIVITY
// ==============================================

void checkBackendHealth() {

  if (WiFi.status() != WL_CONNECTED) {
    Serial.println("Cannot check backend: Wi-Fi disconnected.");
    return;
  }

  WiFiClient client;
  HTTPClient http;

  http.setTimeout(5000);

  Serial.println();
  Serial.println("Checking FastAPI backend...");

  if (!http.begin(client, HEALTH_URL)) {

    Serial.println("Could not initialize HTTP connection.");
    return;
  }

  int httpCode = http.GET();

  Serial.print("Health HTTP status: ");
  Serial.println(httpCode);

  if (httpCode > 0) {

    Serial.println(http.getString());

  } else {

    Serial.print("Health request error: ");
    Serial.println(HTTPClient::errorToString(httpCode));
  }

  http.end();
}

// ==============================================
// READ SENSORS
// ==============================================

bool readSensors(
  uint16_t &medianADC,
  uint32_t &medianVoltage,
  float &temperatureC,
  bool &temperatureValid
) {

  uint16_t rawSamples[SAMPLE_COUNT];
  uint32_t voltageSamples[SAMPLE_COUNT];

  // Read 31 analog samples
  for (int i = 0; i < SAMPLE_COUNT; i++) {

    rawSamples[i] = analogRead(TDS_PIN);

    voltageSamples[i] =
      analogReadMilliVolts(TDS_PIN);

    delay(20);
  }

  sortRaw(rawSamples, SAMPLE_COUNT);
  sortVoltage(voltageSamples, SAMPLE_COUNT);

  medianADC = rawSamples[SAMPLE_COUNT / 2];

  medianVoltage =
    voltageSamples[SAMPLE_COUNT / 2];

  // Read temperature
  temperatureSensor.requestTemperatures();

  temperatureC =
    temperatureSensor.getTempCByIndex(0);

  temperatureValid =
    temperatureC != DEVICE_DISCONNECTED_C &&
    temperatureC > -55.0 &&
    temperatureC < 125.0;

  return true;
}

// ==============================================
// SEND DATA TO FASTAPI
// ==============================================

bool makeSampleTimestamp(char* buffer, size_t capacity) {
  if (!ntpSynchronized) return false;
  time_t now = time(nullptr);
  if (now < 1735689600) return false;
  struct tm utcTime;
  gmtime_r(&now, &utcTime);
  return strftime(buffer, capacity, "%Y-%m-%dT%H:%M:%SZ", &utcTime) > 0;
}

bool sendMeasurement(const PendingMeasurement &measurement) {

  if (WiFi.status() != WL_CONNECTED) {

    Serial.println("HTTP skipped: Wi-Fi disconnected.");
    return false;
  }

  if (DEVICE_TOKEN[0] == '\0' || String(DEVICE_TOKEN) == "PASTE_DEVICE_TOKEN_HERE") {
    Serial.println("Device token is not configured in the ignored secrets.h file.");
    return false;
  }

  // Construct JSON payload matching FastAPI schema
  String payload;
  payload.reserve(512);

  payload += "{";

  payload += "\"device_id\":\"";
  payload += DEVICE_ID;
  payload += "\",";

  payload += "\"boot_id\":\"";
  payload += bootId;
  payload += "\",";

  payload += "\"sequence\":";
  payload += String(measurement.sequence);
  payload += ",";

  payload += "\"tds_adc_raw\":";
  payload += String(measurement.adc);
  payload += ",";

  payload += "\"tds_probe_voltage_mv\":";
  payload += String(measurement.voltageMv);
  payload += ",";

  payload += "\"water_temp_c\":";

  if (measurement.temperatureValid) {
    payload += String(measurement.temperatureC, 2);
  } else {
    payload += "null";
  }

  payload += ",";

  payload += "\"temperature_valid\":";
  payload += measurement.temperatureValid ? "true" : "false";
  payload += ",";

  payload += "\"calibration_status\":";
  payload += "\"uncalibrated_voltage_only\",";

  payload += "\"source\":\"demo_sample\"";

  if (measurement.hasSampledAt) {
    payload += ",\"sampled_at_utc\":\"";
    payload += measurement.sampledAt;
    payload += "\"";
  }

  payload += ",\"firmware_version\":\"1.1.0\"";
  payload += ",\"hardware_model\":\"ESP32 DevKit V1 + TDS Meter V1.0 + DS18B20\"";
  payload += ",\"wifi_rssi_dbm\":";
  payload += String(WiFi.RSSI());

  payload += "}";

  Serial.println();
  Serial.print("Sending sequence ");
  Serial.print(measurement.sequence);
  Serial.println(" to AquaSentinel backend...");

  WiFiClient client;
  HTTPClient http;

  http.setTimeout(REQUEST_TIMEOUT_MS);

  if (!http.begin(client, API_URL)) {

    Serial.println("HTTP initialization failed.");
    return false;
  }

  http.addHeader("Content-Type", "application/json");
  http.addHeader("Authorization", String("Bearer ") + DEVICE_TOKEN);

  int httpCode = http.POST(payload);

  Serial.print("HTTP response code: ");
  Serial.println(httpCode);

  if (httpCode > 0) {

    if (httpCode >= 200 && httpCode < 300) {

      Serial.println("MEASUREMENT TRANSMITTED SUCCESSFULLY");

    } else {

      Serial.println("Backend rejected the measurement; retry remains bounded.");
    }

  } else {

    Serial.print("HTTP transmission failed: ");

    Serial.println(
      HTTPClient::errorToString(httpCode)
    );
  }

  http.end();
  return httpCode >= 200 && httpCode < 300;
}

void enqueueMeasurement(uint16_t adc, uint32_t voltageMv, float tempC, bool tempValid) {
  if (queueCount >= RETRY_QUEUE_CAPACITY) {
    Serial.println("Retry queue full; new sample skipped (queue is volatile). ");
    return;
  }
  uint8_t tail = (queueHead + queueCount) % RETRY_QUEUE_CAPACITY;
  PendingMeasurement &item = retryQueue[tail];
  item.adc = adc;
  item.voltageMv = voltageMv;
  item.temperatureC = tempC;
  item.temperatureValid = tempValid;
  item.sequence = ++sequenceNumber;
  item.hasSampledAt = makeSampleTimestamp(item.sampledAt, sizeof(item.sampledAt));
  queueCount++;
}

void processRetryQueue() {
  if (queueCount == 0 || WiFi.status() != WL_CONNECTED || millis() < nextRetryAt) return;
  PendingMeasurement &item = retryQueue[queueHead];
  if (sendMeasurement(item)) {
    queueHead = (queueHead + 1) % RETRY_QUEUE_CAPACITY;
    queueCount--;
    retryAttempts = 0;
    nextRetryAt = millis();
    return;
  }
  retryAttempts++;
  if (retryAttempts >= MAX_SEND_ATTEMPTS) {
    Serial.println("Retry limit reached; dropping this volatile sample.");
    queueHead = (queueHead + 1) % RETRY_QUEUE_CAPACITY;
    queueCount--;
    retryAttempts = 0;
    nextRetryAt = millis();
    return;
  }
  unsigned long backoff = 1000UL << (retryAttempts - 1);
  if (backoff > 16000UL) backoff = 16000UL;
  nextRetryAt = millis() + backoff;
}

// ==============================================
// SETUP
// ==============================================

void setup() {

  Serial.begin(115200);
  delay(1200);

  Serial.println();
  Serial.println("======================================");
  Serial.println("       AQUASENTINEL AI");
  Serial.println("       IOT INTEGRATION SYSTEM");
  Serial.println("======================================");

  // Configure ADC
  analogReadResolution(12);
  analogSetPinAttenuation(TDS_PIN, ADC_2_5db);

  // Start DS18B20
  temperatureSensor.begin();

  Serial.print("DS18B20 devices detected: ");
  Serial.println(temperatureSensor.getDeviceCount());

  // Generate a unique boot-session identifier
  uint32_t bootRandom = esp_random();

  char bootBuffer[20];

  snprintf(
    bootBuffer,
    sizeof(bootBuffer),
    "%08lX",
    (unsigned long)bootRandom
  );

  bootId = String(bootBuffer);

  while (API_BASE_URL.endsWith("/")) API_BASE_URL.remove(API_BASE_URL.length() - 1);
  HEALTH_URL = API_BASE_URL + "/health";
  API_URL = API_BASE_URL + "/api/v1/readings";

  Serial.print("Device ID: ");
  Serial.println(DEVICE_ID);

  Serial.print("Boot ID: ");
  Serial.println(bootId);

  bool connected = connectWiFi();

  if (connected) {

    checkBackendHealth();
    sntp_set_time_sync_notification_cb(onNtpTimeSynchronized);
    configTime(0, 0, AQUA_NTP_SERVER);
    ntpConfigured = true;
    lastHealthCheck = millis();

  } else {

    lastReconnectAttempt = millis();
  }
}

// ==============================================
// MAIN LOOP
// ==============================================

void loop() {

  // Attempt Wi-Fi reconnection every 10 seconds
  if (WiFi.status() != WL_CONNECTED) {

    if (millis() - lastReconnectAttempt >= WIFI_RECONNECT_INTERVAL_MS) {

      lastReconnectAttempt = millis();

      Serial.println("Attempting Wi-Fi reconnection...");

      WiFi.reconnect();
    }
  }

  if (WiFi.status() == WL_CONNECTED && millis() - lastHealthCheck >= HEALTH_CHECK_INTERVAL_MS) {
    lastHealthCheck = millis();
    checkBackendHealth();
  }

  if (WiFi.status() == WL_CONNECTED && !ntpConfigured) {
    sntp_set_time_sync_notification_cb(onNtpTimeSynchronized);
    configTime(0, 0, AQUA_NTP_SERVER);
    ntpConfigured = true;
  }

  // Sample every three seconds; retries retain the original boot ID and sequence.
  if (millis() - lastSampleTime >= SEND_INTERVAL_MS) {

    lastSampleTime = millis();

    uint16_t medianADC = 0;
    uint32_t medianVoltage = 0;

    float temperatureC = 0.0;
    bool temperatureValid = false;

    readSensors(
      medianADC,
      medianVoltage,
      temperatureC,
      temperatureValid
    );

    Serial.println();
    Serial.println("--------------------------------------");

    Serial.print("ADC: ");
    Serial.println(medianADC);

    Serial.print("TDS voltage: ");
    Serial.print(medianVoltage);
    Serial.println(" mV");

    if (temperatureValid) {

      Serial.print("Temperature: ");
      Serial.print(temperatureC, 2);
      Serial.println(" C");

    } else {

      Serial.println("Temperature sensor unavailable.");
    }

    Serial.print("Wi-Fi: ");

    Serial.println(
      WiFi.status() == WL_CONNECTED
      ? "Connected"
      : "Disconnected"
    );

    enqueueMeasurement(medianADC, medianVoltage, temperatureC, temperatureValid);
  }

  processRetryQueue();

  delay(20);
}
