// WiFi settings of the firmware. To change them, copy this file to secrets.h in
// the same folder (secrets.h is in .gitignore and is used instead of this file).
#pragma once

// 0: the board opens its own access point (default).
// 1: the board joins an existing network (e.g. a phone hotspot).
#define LINK_WIFI_STATION 0

// Access point mode: the network the board opens (WPA2, password >= 8 characters).
// Station mode: the network to join.
#define LINK_WIFI_SSID "elevator-esp32"
#define LINK_WIFI_PASSWORD "elevator-demo"

// TCP port. In access point mode the PC uses --address 192.168.4.1:3333
#define LINK_TCP_PORT 3333
