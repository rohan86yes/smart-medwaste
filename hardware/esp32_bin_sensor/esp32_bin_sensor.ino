// Smart bin fill-level node: ESP32 + HC-SR04 ultrasonic sensor
// Mount the sensor under the bin lid, pointing down. Every 10 s it measures
// the distance to the waste surface and POSTs it to the dashboard server.
//
// Wiring:  HC-SR04 VCC -> 5V (VIN), GND -> GND, TRIG -> GPIO 5,
//          ECHO -> GPIO 18 through a voltage divider (5V echo -> 3.3V)
//
// This sketch is a reference for building the real hardware. The project
// demo uses smartwaste/sensor_simulator.py instead, which sends the same JSON.

#include <WiFi.h>
#include <HTTPClient.h>

const char* WIFI_SSID   = "YOUR_WIFI";
const char* WIFI_PASS   = "YOUR_PASSWORD";
// IP of the laptop running the Flask app (start it with --host 0.0.0.0)
const char* SERVER      = "http://192.168.1.10:5050";
const char* BIN_ID      = "BIN-R1";

const int TRIG_PIN = 5;
const int ECHO_PIN = 18;
const unsigned long INTERVAL_MS = 10000;

float readDistanceCm() {
  digitalWrite(TRIG_PIN, LOW);
  delayMicroseconds(2);
  digitalWrite(TRIG_PIN, HIGH);
  delayMicroseconds(10);
  digitalWrite(TRIG_PIN, LOW);
  long us = pulseIn(ECHO_PIN, HIGH, 30000);  // 30 ms timeout (~5 m)
  if (us == 0) return -1;
  return us * 0.0343 / 2.0;
}

float medianDistance() {
  // take 5 readings and use the median to ignore odd echoes
  float r[5];
  for (int i = 0; i < 5; i++) { r[i] = readDistanceCm(); delay(60); }
  for (int i = 0; i < 4; i++)
    for (int j = i + 1; j < 5; j++)
      if (r[j] < r[i]) { float t = r[i]; r[i] = r[j]; r[j] = t; }
  return r[2];
}

void setup() {
  Serial.begin(115200);
  pinMode(TRIG_PIN, OUTPUT);
  pinMode(ECHO_PIN, INPUT);
  WiFi.begin(WIFI_SSID, WIFI_PASS);
  Serial.print("Connecting to WiFi");
  while (WiFi.status() != WL_CONNECTED) { delay(500); Serial.print("."); }
  Serial.println(" connected");
}

void loop() {
  float d = medianDistance();
  if (d > 0 && WiFi.status() == WL_CONNECTED) {
    HTTPClient http;
    String url = String(SERVER) + "/api/bins/" + BIN_ID + "/reading";
    http.begin(url);
    http.addHeader("Content-Type", "application/json");
    String body = String("{\"distance_cm\": ") + String(d, 1) + "}";
    int code = http.POST(body);
    Serial.printf("distance=%.1f cm  HTTP %d  %s\n", d, code, http.getString().c_str());
    http.end();
  }
  delay(INTERVAL_MS);
}
