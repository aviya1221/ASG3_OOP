// The ESP32 chooses the car for the liftsim simulator on the PC, over WiFi (TCP).
//
// Every line goes to choose::Service and the reply goes back as one line. A result also gets
// "us", the time of the calculation on the board, so that the PC can tell it from the time
// on the network. Log on USB: address, connections, errors, and every 100 choices the free
// memory and the slowest choice.
#include <Arduino.h>
#include <WiFi.h>

#include "service.h"

#if __has_include("secrets.h")
#include "secrets.h"            // local, never committed
#else
#include "secrets.example.h"
#endif

static choose::Service g_service;
static WiFiServer g_server(LINK_TCP_PORT);
static WiFiClient g_client;
static char g_line[choose::kMaxLine];
static char g_reply[choose::kMaxReply + 32];
static size_t g_len = 0;
static bool g_overflow = false;
static uint32_t g_slowest_us = 0;

static void startWifi() {
#if LINK_WIFI_STATION
  WiFi.mode(WIFI_STA);
  WiFi.begin(LINK_WIFI_SSID, LINK_WIFI_PASSWORD);
  while (WiFi.status() != WL_CONNECTED) {
    delay(500);
    Serial.print('.');
  }
#else
  WiFi.mode(WIFI_AP);
  WiFi.softAP(LINK_WIFI_SSID, LINK_WIFI_PASSWORD);
#endif
  WiFi.setSleep(false);         // shorter round trip
  g_server.begin();
  g_server.setNoDelay(true);
}

static void printAddress() {
#if LINK_WIFI_STATION
  IPAddress ip = WiFi.localIP();
#else
  IPAddress ip = WiFi.softAPIP();
#endif
  Serial.printf("choose firmware %s, address %s:%d, free memory %u\n", CHOOSE_FW_VERSION,
                ip.toString().c_str(), LINK_TCP_PORT, (unsigned)ESP.getFreeHeap());
}

void setup() {
  Serial.begin(115200);
  startWifi();
}

static void handleLine() {
  uint32_t start = micros();
  size_t n = g_overflow ? choose::Service::tooLong(g_reply) : g_service.handleLine(g_line, g_len, g_reply);
  uint32_t took = micros() - start;
  if (strncmp(g_reply, "{\"type\":\"result\"", 16) == 0) {
    n += snprintf(g_reply + n - 1, sizeof g_reply - n, ",\"us\":%lu}", (unsigned long)took) - 1;
    if (took > g_slowest_us) g_slowest_us = took;
    if (g_service.choices() % 100 == 0)
      Serial.printf("%lu choices, free memory %u, slowest %lu us\n", g_service.choices(),
                    (unsigned)ESP.getFreeHeap(), (unsigned long)g_slowest_us);
  } else {
    Serial.println(g_reply);    // ready or error
    g_slowest_us = 0;
  }
  g_reply[n] = '\n';
  g_client.write((const uint8_t*)g_reply, n + 1);
}

void loop() {
  // a new connection replaces the old one: after a lost network the old one may look alive
  WiFiClient next = g_server.available();
  if (next) {
    g_client = next;
    g_client.setNoDelay(true);
    g_len = 0;
    g_overflow = false;
    Serial.printf("PC connected from %s\n", g_client.remoteIP().toString().c_str());
  }
  if (!g_client || !g_client.connected()) {
    static uint32_t last = 0;   // repeated, so that it is seen whenever the log is opened
    if (last == 0 || millis() - last > 5000) {
      printAddress();
      last = millis();
    }
    delay(1);
    return;
  }
  static uint8_t chunk[512];
  int got = g_client.available() ? g_client.read(chunk, sizeof chunk) : 0;
  for (int i = 0; i < got; ++i) {
    char c = (char)chunk[i];
    if (c == '\r') continue;
    if (c != '\n') {
      if (g_len + 1 < sizeof g_line) g_line[g_len++] = c;
      else g_overflow = true;
      continue;
    }
    handleLine();
    g_len = 0;
    g_overflow = false;
  }
  if (got <= 0) delay(0);
}
