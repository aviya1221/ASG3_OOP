// ESP32 allocation firmware (SDD §2.9, EDD-Firmware), board: Waveshare ESP32-S3-Zero.
//
// The board opens its own WiFi access point (S11 decision) and listens on one TCP
// port; the PC simulator connects and sends one JSON line per request. Each line
// goes to AllocationService::handleLine and the reply goes back as one line.
// Serial (USB) log: connections, errors, and every 100 allocations the free heap
// and the slowest decision since the last hello (TC-045, performance budget in
// docs/06-design.md).
#include <Arduino.h>
#include <WiFi.h>

#include "service.h"

#if __has_include("secrets.h")
#include "secrets.h"            // local, never committed (.gitignore)
#else
#include "secrets.example.h"    // defaults: see firmware/README.md
#endif

static alloc::AllocationService g_service;
static WiFiServer g_server(LINK_TCP_PORT);
static WiFiClient g_client;
static char g_line[alloc::kMaxLine];
static char g_reply[256];
static size_t g_len = 0;
static bool g_overflow = false;
static uint32_t g_slowest_us = 0;

static void startWifi() {
#if LINK_WIFI_STATION
  WiFi.mode(WIFI_STA);
  WiFi.begin(LINK_WIFI_SSID, LINK_WIFI_PASSWORD);
  Serial.printf("joining WiFi %s", LINK_WIFI_SSID);
  while (WiFi.status() != WL_CONNECTED) {
    delay(500);
    Serial.print('.');
  }
  Serial.printf("\nconnected, address %s:%d\n", WiFi.localIP().toString().c_str(), LINK_TCP_PORT);
#else
  WiFi.mode(WIFI_AP);
  WiFi.softAP(LINK_WIFI_SSID, LINK_WIFI_PASSWORD);
  Serial.printf("access point %s, address %s:%d\n", LINK_WIFI_SSID,
                WiFi.softAPIP().toString().c_str(), LINK_TCP_PORT);
#endif
  WiFi.setSleep(false);  // lower round trip
  g_server.begin();
  g_server.setNoDelay(true);
}

void setup() {
  Serial.begin(115200);
  delay(1000);
  Serial.printf("elevator allocation firmware %s, free heap %u\n", FW_VERSION,
                (unsigned)ESP.getFreeHeap());
  startWifi();
}

static void handleLine() {
  uint32_t start = micros();
  size_t n = g_overflow ? alloc::AllocationService::tooLong(g_reply, sizeof g_reply)
                        : g_service.handleLine(g_line, g_len, g_reply, sizeof g_reply);
  uint32_t took = micros() - start;
  g_reply[n] = '\n';
  g_client.write((const uint8_t*)g_reply, n + 1);
  if (strncmp(g_reply, "{\"type\":\"error\"", 15) == 0) {
    g_reply[n] = '\0';
    Serial.printf("error reply: %s\n", g_reply);
  } else if (strncmp(g_reply, "{\"type\":\"result\"", 16) == 0) {
    if (took > g_slowest_us) g_slowest_us = took;
    unsigned long count = g_service.allocations();
    if (count % 100 == 0)
      Serial.printf("%lu allocations, free heap %u, slowest decision %lu us\n", count,
                    (unsigned)ESP.getFreeHeap(), (unsigned long)g_slowest_us);
  } else {
    g_reply[n] = '\0';
    Serial.printf("%s\n", g_reply);  // ready
    g_slowest_us = 0;
  }
}

void loop() {
  if (!g_client || !g_client.connected()) {
    WiFiClient next = g_server.available();
    if (next) {
      g_client = next;
      g_client.setNoDelay(true);
      g_len = 0;
      g_overflow = false;
      Serial.printf("PC connected from %s\n", g_client.remoteIP().toString().c_str());
    } else {
      delay(1);
      return;
    }
  }
  while (g_client.available()) {
    int c = g_client.read();
    if (c < 0) break;
    if (c == '\r') continue;
    if (c != '\n') {
      if (g_len + 1 < sizeof g_line) g_line[g_len++] = (char)c;
      else g_overflow = true;  // dropped, answered too_long at the "\n"
      continue;
    }
    handleLine();
    g_len = 0;
    g_overflow = false;
  }
  delay(0);
}
