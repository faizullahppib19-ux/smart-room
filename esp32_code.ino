#include <WiFi.h>
#include <WiFiClientSecure.h>
#include <HTTPClient.h>
#include <ArduinoJson.h>
#include <DHT.h>

// =========================================
// WIFI (BISA HOTSPOT HP / WIFI RUMAH / LAPTOP)
// =========================================

const char* ssid = "DELL GUE";
const char* password = "angkaganjil";

// =========================================
// SERVER VERCEL (GANTI DENGAN URL VERCEL ANDA)
// =========================================

const char* serverHost = "smart-room-6mapmqdln-pe-ca3d.vercel.app";

// =========================================
// SENSOR DHT11
// =========================================

#define DHTPIN 15
#define DHTTYPE DHT11

DHT dht(DHTPIN, DHTTYPE);

// =========================================
// L298N
// =========================================

#define ENA 25
#define IN1 26
#define IN2 27

// =========================================
// DATA SISTEM
// =========================================

float temperature = 0;
float humidity = 0;

int peopleCount = 0;
int fanPWM = 0;
int fanPercent = 0;

String controlMode = "AUTO";
int manualFanSpeed = 0;

bool serverDataValid = false;
bool dhtDataValid = false;

unsigned long previousMillis = 0;
const unsigned long interval = 2500;

// =========================================
// BACA DATA YOLO & MODE KONTROL DARI VERCEL
// =========================================

bool getServerData() {

  if (WiFi.status() != WL_CONNECTED) {
    Serial.println("WiFi terputus!");
    return false;
  }

  WiFiClientSecure client;
  client.setInsecure(); // Lewati verifikasi sertifikat SSL agar koneksi HTTPS cepat

  HTTPClient http;
  String url = String(serverHost) + "/api/data";

  http.begin(client, url);
  http.setTimeout(5000);

  int httpCode = http.GET();

  if (httpCode != 200) {
    Serial.print("Gagal membaca data Vercel. HTTP: ");
    Serial.println(httpCode);
    http.end();
    return false;
  }

  String payload = http.getString();
  http.end();

  JsonDocument doc;
  DeserializationError error = deserializeJson(doc, payload);

  if (error) {
    Serial.println("JSON Vercel gagal dibaca!");
    return false;
  }

  if (!doc["people"].isNull()) {
    peopleCount = doc["people"].as<int>();
    if (peopleCount < 0) peopleCount = 0;
  } else {
    return false;
  }

  if (!doc["mode"].isNull()) {
    controlMode = doc["mode"].as<String>();
  } else {
    controlMode = "AUTO";
  }

  if (!doc["manual_fan_speed"].isNull()) {
    manualFanSpeed = constrain(doc["manual_fan_speed"].as<int>(), 0, 100);
  } else {
    manualFanSpeed = 0;
  }

  return true;
}

// =========================================
// LOGIKA PWM BERDASARKAN SUHU (MODE AUTO)
// =========================================

int getFanPWM(float temp) {
  if (temp < 30.0) return 0;
  else if (temp < 32.0) return 100;   // Rendah
  else if (temp < 34.0) return 160;   // Sedang
  else if (temp < 36.0) return 210;   // Tinggi
  else return 255;                    // Maksimum
}

// =========================================
// KONTROL KIPAS (AUTO & MANUAL)
// =========================================

void controlFan() {

  // MODE 1: MANUAL OVERRIDE DARI WEB
  if (controlMode == "MANUAL") {

    fanPercent = manualFanSpeed;
    fanPWM = map(fanPercent, 0, 100, 0, 255);

    if (fanPWM > 0) {
      digitalWrite(IN1, HIGH);
      digitalWrite(IN2, LOW);
      analogWrite(ENA, fanPWM);
    } else {
      analogWrite(ENA, 0);
    }

    Serial.println("==============================");
    Serial.println("MODE        : MANUAL");
    Serial.print("PWM         : ");
    Serial.println(fanPWM);
    Serial.print("Kecepatan   : ");
    Serial.print(fanPercent);
    Serial.println("%");
    Serial.println(fanPWM > 0 ? "KIPAS: ON" : "KIPAS: OFF");
    Serial.println("==============================");

    return;
  }

  // MODE 2: OTOMATIS (DHT11 + YOLOv8)
  if (!dhtDataValid || !serverDataValid || peopleCount <= 0) {

    fanPWM = 0;
    fanPercent = 0;
    analogWrite(ENA, 0);

    Serial.println("==============================");
    Serial.println("MODE        : OTOMATIS");
    Serial.println("ORANG: 0 / SENSOR & YOLO INVALID");
    Serial.println("KIPAS: OFF | PWM: 0");
    Serial.println("==============================");

    return;
  }

  fanPWM = getFanPWM(temperature);
  fanPercent = map(fanPWM, 0, 255, 0, 100);

  if (fanPWM > 0) {
    digitalWrite(IN1, HIGH);
    digitalWrite(IN2, LOW);
    analogWrite(ENA, fanPWM);
  } else {
    analogWrite(ENA, 0);
  }

  Serial.println("==============================");
  Serial.println("MODE        : OTOMATIS");
  Serial.print("Jumlah Orang : ");
  Serial.println(peopleCount);
  Serial.print("Suhu        : ");
  Serial.print(temperature);
  Serial.println(" C");
  Serial.print("PWM         : ");
  Serial.println(fanPWM);
  Serial.print("Kecepatan   : ");
  Serial.print(fanPercent);
  Serial.println("%");
  Serial.println(fanPWM > 0 ? "KIPAS: ON" : "KIPAS: OFF");
  Serial.println("==============================");
}

// =========================================
// KIRIM DATA SENSOR KE VERCEL
// =========================================

void sendDataToServer() {

  if (WiFi.status() != WL_CONNECTED) {
    Serial.println("WiFi terputus, data tidak dikirim");
    return;
  }

  WiFiClientSecure client;
  client.setInsecure();

  HTTPClient http;
  String url = String(serverHost) + "/api/esp32";

  http.begin(client, url);
  http.setTimeout(5000);
  http.addHeader("Content-Type", "application/json");

  String jsonData = "{";
  if (dhtDataValid) {
    jsonData += "\"temperature\":" + String(temperature, 1) + ",";
    jsonData += "\"humidity\":" + String(humidity, 1) + ",";
  }
  jsonData += "\"fan_speed\":" + String(fanPercent);
  jsonData += "}";

  int httpCode = http.POST(jsonData);

  Serial.print("HTTP POST Vercel: ");
  Serial.println(httpCode);

  http.end();
}

// =========================================
// SETUP
// =========================================

void setup() {

  Serial.begin(115200);

  pinMode(ENA, OUTPUT);
  pinMode(IN1, OUTPUT);
  pinMode(IN2, OUTPUT);

  digitalWrite(IN1, HIGH);
  digitalWrite(IN2, LOW);
  analogWrite(ENA, 0);

  dht.begin();

  WiFi.mode(WIFI_STA);
  WiFi.begin(ssid, password);
  Serial.print("Menghubungkan ke WiFi");

  while (WiFi.status() != WL_CONNECTED) {
    delay(500);
    Serial.print(".");
  }

  Serial.println();
  Serial.println("WiFi terhubung!");
  Serial.print("IP ESP32: ");
  Serial.println(WiFi.localIP());
  Serial.print("Target Server Vercel: ");
  Serial.println(serverHost);
  Serial.println("SMART ROOM SYSTEM READY");
}

// =========================================
// LOOP
// =========================================

void loop() {

  unsigned long currentMillis = millis();

  if (currentMillis - previousMillis >= interval) {

    previousMillis = currentMillis;

    // 1. BACA SENSOR DHT11
    float t = dht.readTemperature();
    float h = dht.readHumidity();

    if (isnan(t) || isnan(h)) {
      Serial.println("DHT11 ERROR!");
      dhtDataValid = false;
    } else {
      temperature = t;
      humidity = h;
      dhtDataValid = true;
    }

    // 2. AMBIL DATA YOLO & MODE KONTROL DARI VERCEL
    serverDataValid = getServerData();

    // 3. KONTROL KIPAS (OTOMATIS ATAU MANUAL)
    controlFan();

    // 4. KIRIM DATA SENSOR & HEARTBEAT KE VERCEL
    sendDataToServer();
  }
}
