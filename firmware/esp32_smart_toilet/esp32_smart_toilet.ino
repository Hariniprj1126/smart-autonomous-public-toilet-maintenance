/**
 * Smart Autonomous Public Toilet Maintenance System - ESP32 Firmware
 * Hardware: ESP32 DevKit V1, PIR, Dual IR, MQ-135, 2x HC-SR04, Moisture,
 *           Leakage, YF-S201 Flow Sensor, 2-Ch Relay (Pump/Fan), Servo, Buzzer, I2C LCD
 * Communication: MQTT (Primary) + HTTP REST (Fallback)
 */

#include <WiFi.h>
#include <PubSubClient.h>
#include <HTTPClient.h>
#include <ArduinoJson.h>
#include <ESP32Servo.h>
#include <Wire.h>
#include <LiquidCrystal_I2C.h>

#if __has_include("config.h")
  #include "config.h"
#else
  #include "config.example.h"
#endif

// ---- GPIO Pin Assignments (All analog sensors on Wi-Fi-safe ADC1) ----
#define PIN_PIR             36  // Input-only
#define PIN_IR_ENTRY        39  // Input-only
#define PIN_IR_EXIT         33
#define PIN_MQ135_AO        34  // ADC1_CH6
#define PIN_MOISTURE_AO     35  // ADC1_CH7
#define PIN_LEAKAGE_AO      32  // ADC1_CH4
#define PIN_FLOW_SENSOR     18  // Interrupt pin for YF-S201
#define PIN_TANK_TRIG       5
#define PIN_TANK_ECHO       19
#define PIN_BIN_TRIG        17
#define PIN_BIN_ECHO        16
#define PIN_RELAY_PUMP      26  // Active HIGH relay module
#define PIN_RELAY_FAN       27
#define PIN_SERVO_SPRAY     13
#define PIN_BUZZER          14
#define PIN_ESTOP_BTN       4   // Active LOW emergency stop button

WiFiClient wifiClient;
PubSubClient mqttClient(wifiClient);
Servo freshenerServo;
LiquidCrystal_I2C lcd(0x27, 16, 2);

// State Variables
volatile unsigned long flowPulseCount = 0;
int peopleInside = 0;
int pendingEntries = 0;
int pendingExits = 0;
bool lastIrEntryState = HIGH;
bool lastIrExitState = HIGH;

bool pumpState = false;
bool fanState = false;
bool buzzerState = false;
bool emergencyStop = false;
unsigned long pumpStartMs = 0;
unsigned long lastTelemetryMs = 0;

void IRAM_ATTR onFlowPulse() {
  flowPulseCount++;
}

float readUltrasonicCm(int trigPin, int echoPin) {
  digitalWrite(trigPin, LOW);
  delayMicroseconds(2);
  digitalWrite(trigPin, HIGH);
  delayMicroseconds(10);
  digitalWrite(trigPin, LOW);
  long duration = pulseIn(echoPin, HIGH, 30000);
  if (duration == 0) return -1.0; // Sensor timeout
  return (duration * 0.0343f) / 2.0f;
}

void triggerAirFreshenerSpray() {
  if (emergencyStop) return;
  freshenerServo.write(120);
  delay(450);
  freshenerServo.write(0);
}

void setPumpSafe(bool state, bool occupied) {
  if (state && (occupied || emergencyStop)) {
    // Hard local safety interlock: NEVER run pump while occupied or E-stopped
    state = false;
  }
  pumpState = state;
  digitalWrite(PIN_RELAY_PUMP, pumpState ? HIGH : LOW);
  if (pumpState) {
    pumpStartMs = millis();
  }
}

void setFanSafe(bool state) {
  if (emergencyStop) state = false;
  fanState = state;
  digitalWrite(PIN_RELAY_FAN, fanState ? HIGH : LOW);
}

void applyActuatorCommand(const char* actuator, bool state, bool occupied) {
  if (strcmp(actuator, "water_pump") == 0) {
    setPumpSafe(state, occupied);
  } else if (strcmp(actuator, "exhaust_fan") == 0) {
    setFanSafe(state);
  } else if (strcmp(actuator, "dispenser_servo") == 0 && state) {
    triggerAirFreshenerSpray();
  } else if (strcmp(actuator, "buzzer") == 0) {
    buzzerState = state;
    digitalWrite(PIN_BUZZER, state ? HIGH : LOW);
  }
}

void mqttCallback(char* topic, byte* payload, unsigned int length) {
  StaticJsonDocument<256> doc;
  DeserializationError err = deserializeJson(doc, payload, length);
  if (err) return;

  const char* actuator = doc["actuator"];
  bool state = doc["state"] | false;
  bool occupied = (peopleInside > 0) || (digitalRead(PIN_PIR) == HIGH);
  if (actuator) {
    applyActuatorCommand(actuator, state, occupied);
  }
}

void ensureWiFiAndMQTT() {
  if (WiFi.status() != WL_CONNECTED) {
    WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
    unsigned long start = millis();
    while (WiFi.status() != WL_CONNECTED && millis() - start < 8000) {
      delay(250);
    }
  }
  if (MQTT_ENABLED && WiFi.status() == WL_CONNECTED && !mqttClient.connected()) {
    String clientId = String("esp32-") + DEVICE_ID;
    if (mqttClient.connect(clientId.c_str(), MQTT_USER, MQTT_PASS)) {
      String cmdTopic = String("smart_toilet/") + DEVICE_ID + "/commands";
      mqttClient.subscribe(cmdTopic.c_str());
    }
  }
}

void setup() {
  Serial.begin(115200);

  pinMode(PIN_PIR, INPUT);
  pinMode(PIN_IR_ENTRY, INPUT);
  pinMode(PIN_IR_EXIT, INPUT);
  pinMode(PIN_FLOW_SENSOR, INPUT_PULLUP);
  attachInterrupt(digitalPinToInterrupt(PIN_FLOW_SENSOR), onFlowPulse, RISING);

  pinMode(PIN_TANK_TRIG, OUTPUT);
  pinMode(PIN_TANK_ECHO, INPUT);
  pinMode(PIN_BIN_TRIG, OUTPUT);
  pinMode(PIN_BIN_ECHO, INPUT);

  pinMode(PIN_RELAY_PUMP, OUTPUT);
  pinMode(PIN_RELAY_FAN, OUTPUT);
  pinMode(PIN_BUZZER, OUTPUT);
  pinMode(PIN_ESTOP_BTN, INPUT_PULLUP);

  digitalWrite(PIN_RELAY_PUMP, LOW);
  digitalWrite(PIN_RELAY_FAN, LOW);
  digitalWrite(PIN_BUZZER, LOW);

  freshenerServo.attach(PIN_SERVO_SPRAY);
  freshenerServo.write(0);

  Wire.begin(21, 22);
  lcd.init();
  lcd.backlight();
  lcd.setCursor(0, 0);
  lcd.print("SanitAI ESP32");
  lcd.setCursor(0, 1);
  lcd.print("Connecting...");

  mqttClient.setServer(MQTT_BROKER, MQTT_PORT);
  mqttClient.setCallback(mqttCallback);
  ensureWiFiAndMQTT();
}

void loop() {
  ensureWiFiAndMQTT();
  if (MQTT_ENABLED) mqttClient.loop();

  // Hardware Emergency Stop button check
  if (digitalRead(PIN_ESTOP_BTN) == LOW) {
    emergencyStop = true;
    setPumpSafe(false, true);
    setFanSafe(false);
    digitalWrite(PIN_BUZZER, HIGH);
  }

  // Dual IR Beam Entry / Exit Counting (Active LOW IR obstacle sensors)
  bool irEntry = digitalRead(PIN_IR_ENTRY);
  if (lastIrEntryState == HIGH && irEntry == LOW) {
    peopleInside++;
    pendingEntries++;
  }
  lastIrEntryState = irEntry;

  bool irExit = digitalRead(PIN_IR_EXIT);
  if (lastIrExitState == HIGH && irExit == LOW) {
    if (peopleInside > 0) peopleInside--;
    pendingExits++;
  }
  lastIrExitState = irExit;

  bool pirDetected = digitalRead(PIN_PIR) == HIGH;
  bool occupied = (peopleInside > 0) || pirDetected;

  // Real-time local safety guard: abort pump immediately if human enters or timeout reached
  if (pumpState && (occupied || (millis() - pumpStartMs >= MAX_PUMP_RUNTIME_MS))) {
    setPumpSafe(false, occupied);
  }

  // Periodic Telemetry Publish
  if (millis() - lastTelemetryMs >= TELEMETRY_INTERVAL_MS) {
    lastTelemetryMs = millis();

    int mqRaw = analogRead(PIN_MQ135_AO);
    float gasPpm = (mqRaw / 4095.0f) * 800.0f + 60.0f;

    int moistRaw = analogRead(PIN_MOISTURE_AO);
    float floorMoisturePct = constrain(map(moistRaw, 4095, 1200, 0, 100), 0, 100);

    int leakRaw = analogRead(PIN_LEAKAGE_AO);
    bool waterLeakage = leakRaw > 1800;

    float tankCm = readUltrasonicCm(PIN_TANK_TRIG, PIN_TANK_ECHO);
    float tankPct = (tankCm < 0) ? 0.0f : constrain(((TANK_HEIGHT_CM - tankCm) / TANK_HEIGHT_CM) * 100.0f, 0.0f, 100.0f);

    float binCm = readUltrasonicCm(PIN_BIN_TRIG, PIN_BIN_ECHO);
    float binPct = (binCm < 0) ? 0.0f : constrain(((DUSTBIN_HEIGHT_CM - binCm) / DUSTBIN_HEIGHT_CM) * 100.0f, 0.0f, 100.0f);

    noInterrupts();
    unsigned long pulses = flowPulseCount;
    flowPulseCount = 0;
    interrupts();
    // YF-S201: ~7.5 pulses per L/min over 2s window
    float flowLpm = (pulses / (TELEMETRY_INTERVAL_MS / 1000.0f)) / 7.5f;

    // Local autonomous odor failsafe
    if (!emergencyStop && gasPpm >= GAS_THRESHOLD_PPM && !fanState) {
      setFanSafe(true);
    }

    // Update LCD
    lcd.clear();
    lcd.setCursor(0, 0);
    lcd.print(occupied ? "OCCUPIED " : "VACANT   ");
    lcd.print("G:");
    lcd.print((int)gasPpm);
    lcd.setCursor(0, 1);
    lcd.print("T:");
    lcd.print((int)tankPct);
    lcd.print("% B:");
    lcd.print((int)binPct);
    lcd.print("%");

    // Build JSON Telemetry
    StaticJsonDocument<512> doc;
    doc["device_id"] = DEVICE_ID;
    doc["occupied"] = occupied;
    doc["occupancy_count_inside"] = peopleInside;
    doc["entries_delta"] = pendingEntries;
    doc["exits_delta"] = pendingExits;
    doc["gas_ppm"] = gasPpm;
    doc["water_tank_pct"] = tankPct;
    doc["water_tank_cm"] = (tankCm < 0) ? 0 : tankCm;
    doc["dustbin_fill_pct"] = binPct;
    doc["dustbin_cm"] = (binCm < 0) ? 0 : binCm;
    doc["floor_moisture_pct"] = floorMoisturePct;
    doc["water_leakage"] = waterLeakage;
    doc["water_flow_lpm"] = flowLpm;

    JsonObject health = doc.createNestedObject("sensor_health");
    health["pir"] = "ok";
    health["ir_entry"] = "ok";
    health["ir_exit"] = "ok";
    health["mq135"] = (mqRaw == 0) ? "fault" : "ok";
    health["ultrasonic_tank"] = (tankCm < 0) ? "fault" : "ok";
    health["ultrasonic_bin"] = (binCm < 0) ? "fault" : "ok";
    health["moisture"] = "ok";
    health["leakage"] = "ok";
    health["flow_sensor"] = "ok";

    String payload;
    serializeJson(doc, payload);

    bool sentViaMqtt = false;
    if (MQTT_ENABLED && mqttClient.connected()) {
      String topic = String("smart_toilet/") + DEVICE_ID + "/telemetry";
      sentViaMqtt = mqttClient.publish(topic.c_str(), payload.c_str());
    }

    if (!sentViaMqtt && WiFi.status() == WL_CONNECTED) {
      HTTPClient http;
      http.begin(String(BACKEND_URL) + "/sensors/telemetry");
      http.addHeader("Content-Type", "application/json");
      http.POST(payload);
      http.end();

      // Poll pending commands over HTTP fallback
      HTTPClient cmdHttp;
      cmdHttp.begin(String(BACKEND_URL) + "/devices/" + DEVICE_ID + "/commands");
      if (cmdHttp.GET() == 200) {
        StaticJsonDocument<512> cmdDoc;
        if (!deserializeJson(cmdDoc, cmdHttp.getString())) {
          if (cmdDoc["emergency_stop"] | false) {
            emergencyStop = true;
            setPumpSafe(false, true);
            setFanSafe(false);
          }
          JsonObject desired = cmdDoc["desired_actuators"];
          if (!desired.isNull()) {
            setPumpSafe(desired["water_pump"] | false, occupied);
            setFanSafe(desired["exhaust_fan"] | false);
          }
        }
      }
      cmdHttp.end();
    }

    pendingEntries = 0;
    pendingExits = 0;
  }
}

