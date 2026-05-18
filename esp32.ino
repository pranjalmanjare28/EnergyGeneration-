

#include <Arduino.h>
#include <WiFi.h>
#include <HTTPClient.h>
#include <U8g2lib.h>
#include <Wire.h>
#include <ArduinoJson.h>

/* ================= OLED ================= */
U8G2_SSD1306_128X64_NONAME_F_HW_I2C
u8g2(U8G2_R0, U8X8_PIN_NONE);

/* ================= PINS ================= */
#define PIEZO_PIN    34
#define VOLTAGE_PIN  35
#define WIFI_LED     2
#define STEP_LED     4

/* ================= WIFI ================= */
const char* ssid = "~Galaxy-Pranjal";
const char* password = "1234567890";
const char* serverUpdateURL = "http://10.176.37.88:5000/update";
 
/* ================= TIMERS ================= */
unsigned long lastOLED   = 0;
unsigned long lastSend   = 0;
unsigned long lastStepMs = 0;
unsigned long ledOffMs   = 0;

/* ================= INTERVALS ================= */
const unsigned long OLED_INTERVAL = 150;
const unsigned long SEND_INTERVAL = 5000;
const unsigned long STEP_DEBOUNCE = 250;
const unsigned long LED_BLINK_MS  = 50;

/* ================= STEP DATA ================= */
unsigned long stepCount     = 0;
unsigned long bufferedSteps = 0;

/* ================= PIEZO ================= */
int peakValue = 0;
const int threshold = 650;

/* ================= POWER FILTER ================= */
float voltageFiltered = 0;
float currentFiltered = 0;

/* ================= FLAGS ================= */
bool sending   = false;
bool ledActive = false;

/* ================= UTILS ================= */
int centerX(const String& text) {
  return (128 - u8g2.getStrWidth(text.c_str())) / 2;
}

/* ================= SETUP ================= */
void setup() {
  Serial.begin(115200);
  delay(1000);

  pinMode(WIFI_LED, OUTPUT);
  pinMode(STEP_LED, OUTPUT);

  Wire.begin(21, 22);
  u8g2.begin();
  u8g2.setFont(u8g2_font_5x8_tf);

  Serial.println("🚀 ESP32 Footstep Generator Starting...");
  bootAnimation();
  connectWiFi();
}

/* ================= LOOP ================= */
void loop() {

  /* -------- PIEZO PEAK DETECTION -------- */
  int val = analogRead(PIEZO_PIN);
  if (val > peakValue) peakValue = val;

  /* -------- STEP DETECT -------- */
  if (peakValue > threshold &&
      millis() - lastStepMs > STEP_DEBOUNCE) {

    stepCount++;
    bufferedSteps++;

    Serial.println("⚡ STEP DETECTED");
    Serial.print("Total Steps    : ");
    Serial.println(stepCount);
    Serial.print("Buffered Steps : ");
    Serial.println(bufferedSteps);
    Serial.print("Peak Value     : ");
    Serial.println(peakValue);
    Serial.println("----------------------------");

    peakValue = 0;
    lastStepMs = millis();

    digitalWrite(STEP_LED, HIGH);
    ledOffMs = millis();
    ledActive = true;
  }

  if (ledActive && millis() - ledOffMs > LED_BLINK_MS) {
    digitalWrite(STEP_LED, LOW);
    ledActive = false;
  }

  /* -------- POWER READ -------- */
  float v = readVoltage();
  float i = calcCurrent(v);

  voltageFiltered = 0.95 * voltageFiltered + 0.05 * v;
  currentFiltered = 0.95 * currentFiltered + 0.05 * i;

  /* -------- OLED UPDATE -------- */
  if (millis() - lastOLED > OLED_INTERVAL) {
    drawOLED();
    lastOLED = millis();
  }

  /* -------- WIFI -------- */
  if (WiFi.status() != WL_CONNECTED) {
    digitalWrite(WIFI_LED, LOW);
    connectWiFi();
  } else {
    digitalWrite(WIFI_LED, HIGH);

    if (bufferedSteps > 0 && millis() - lastSend > SEND_INTERVAL) {
      sendBufferedSteps();
      lastSend = millis();
    }
  }
}

/* ================= BOOT ANIMATION ================= */
void bootAnimation() {
  for (int i = 0; i <= 100; i += 10) {
    u8g2.clearBuffer();
    u8g2.drawStr(centerX("Footstep Generator"), 20, "Footstep Generator");
    u8g2.drawFrame(14, 36, 100, 8);
    u8g2.drawBox(14, 36, i, 8);
    u8g2.sendBuffer();
    delay(120);
  }
}

/* ================= WIFI ================= */
void connectWiFi() {
  Serial.print("📡 Connecting to WiFi: ");
  Serial.println(ssid);
  WiFi.disconnect(); // Clear old connections
  WiFi.begin(ssid, password);
  
  int attempts = 0;
  // Wait and print dots instead of spamming
  while (WiFi.status() != WL_CONNECTED && attempts < 15) {
    delay(500);
    Serial.print(".");
    attempts++;
  }
  
  if (WiFi.status() == WL_CONNECTED) {
    Serial.println("\n✅ WiFi Connected!");
    Serial.print("IP Address: ");
    Serial.println(WiFi.localIP());
  } else {
    Serial.println("\n❌ Failed to connect. Check phone hotspot settings!");
    delay(5000); // Wait 5 seconds before trying again so it doesn't crash
  }
}

/* ================= SEND DATA ================= */
void sendBufferedSteps() {
  sending = true;

  Serial.println("📤 Sending data to server...");
  Serial.print("Steps Sent: ");
  Serial.println(bufferedSteps);

  HTTPClient http;
  http.begin(serverUpdateURL);
  http.addHeader("Content-Type", "application/json");

  StaticJsonDocument<150> doc;
  doc["steps"] = bufferedSteps;

  
/* this divce id */


  doc["device_id"] ="ESP32_FOOTSTEP_01";

  String payload;
  serializeJson(doc, payload);

  Serial.print("Payload: ");
  Serial.println(payload);

  int httpCode = http.POST(payload);
  Serial.print("HTTP Code: ");
  Serial.println(httpCode);

  if (httpCode == 200) {
    Serial.println("✅ Server ACK, buffer cleared");
    bufferedSteps = 0;
  } else {
    Serial.println("❌ Send failed, retry later");
  }

  http.end();
  sending = false;
}

/* ================= MEASURE ================= */
float readVoltage() {
  int raw = analogRead(VOLTAGE_PIN);
  float v = (raw / 4095.0) * 3.3;
  return v * 2.0;   // voltage divider
}

float calcCurrent(float v) {
  return v / 200.0; // estimated load
}

/* ================= OLED DRAW ================= */
void drawOLED() {
  static int animX = 0;

  u8g2.clearBuffer();

  u8g2.drawStr(centerX("Footstep Generator"), 8, "Footstep Generator");

  String s1 = "Steps   : " + String(stepCount);
  String s2 = "Pending : " + String(bufferedSteps);
  String s3 = "V: " + String(voltageFiltered, 2) + "V";
  String s4 = "I: " + String(currentFiltered * 1000, 1) + "mA";

  u8g2.drawStr(centerX(s1), 20, s1.c_str());
  u8g2.drawStr(centerX(s2), 30, s2.c_str());
  u8g2.drawStr(centerX(s3), 42, s3.c_str());
  u8g2.drawStr(centerX(s4), 52, s4.c_str());

  /* Animation */
  u8g2.drawDisc(animX, 63, 2);
  animX = (animX + 4) % 128;

  /* WiFi icon */
  if (WiFi.status() == WL_CONNECTED) {
    u8g2.drawCircle(120, 6, 2);
    u8g2.drawCircle(120, 6, 4);
  }

  /* Sending icon */
  if (sending) {
    u8g2.drawTriangle(110, 60, 120, 60, 115, 54);
  }

  u8g2.sendBuffer();
}
