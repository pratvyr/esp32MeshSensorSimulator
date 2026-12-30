/*
 * ESP-NOW mesh sensor node - DRAFT, NOT hardware-validated.
 *
 * I wrote this sketch to match the host simulator in ../mesh_sim so I can
 * think through the protocol before flashing anything. It has not been
 * compiled against a real board in this repo and definitely not tested
 * over the air. Treat it as pseudocode-with-real-API-names.
 *
 * Idea: each node broadcasts a HELLO, learns neighbours, and forwards
 * sensor readings towards the gateway either by flooding (rebroadcast
 * once, duplicate suppression via src+seq cache) or by a next-hop table
 * filled from route advertisements. The simulator compares both.
 */
#include <WiFi.h>
#include <esp_now.h>

#define NODE_ID 1          // change per board
#define GATEWAY_ID 0
#define MAX_NEIGHBOURS 16
#define SEEN_CACHE 32

struct __attribute__((packed)) MeshPacket {
  uint8_t src;
  uint8_t dst;
  uint16_t seq;
  uint8_t ttl;
  float sensorValue;
};

static uint8_t broadcastMac[6] = {0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF};
static uint16_t seqCounter = 0;
static uint16_t seenCache[SEEN_CACHE];  // (src << 8) | (seq & 0xFF), rough
static uint8_t seenIdx = 0;

static bool alreadySeen(const MeshPacket &p) {
  uint16_t key = (p.src << 8) | (p.seq & 0xFF);
  for (int i = 0; i < SEEN_CACHE; i++) if (seenCache[i] == key) return true;
  seenCache[seenIdx++ % SEEN_CACHE] = key;
  return false;
}

static void broadcast(const MeshPacket &p) {
  esp_now_send(broadcastMac, (const uint8_t *)&p, sizeof(p));
}

static void onReceive(const esp_now_recv_info_t *info, const uint8_t *data, int len) {
  if (len != sizeof(MeshPacket)) return;
  MeshPacket p;
  memcpy(&p, data, sizeof(p));
  if (alreadySeen(p)) return;
  if (p.dst == NODE_ID) {
    Serial.printf("delivered from %u seq %u value %.1f\n", p.src, p.seq, p.sensorValue);
    return;
  }
  if (p.ttl == 0) return;            // flooding forward, once
  p.ttl--;
  broadcast(p);
}

void setup() {
  Serial.begin(115200);
  WiFi.mode(WIFI_STA);
  if (esp_now_init() != ESP_OK) { Serial.println("esp_now_init failed"); return; }
  esp_now_register_recv_cb(onReceive);
  esp_now_peer_info_t peer = {};
  memcpy(peer.peer_addr, broadcastMac, 6);
  peer.channel = 0;
  peer.encrypt = false;
  esp_now_add_peer(&peer);
}

void loop() {
  // TODO: replace with a real sensor read (DHT / BME280 over I2C).
  MeshPacket p = {NODE_ID, GATEWAY_ID, seqCounter++, 16, 24.5f};
  alreadySeen(p);
  broadcast(p);
  delay(5000);
}
