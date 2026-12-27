/*
  CathLab Gamepad Controller - Arduino/ESP32 Serial Gateway (LAB/SIMULATOR ONLY)

  Receives JSON lines over USB serial:
    {"cmd":"PHILIPS_XRAY_FLUORO","v":1.000,"mode":"carm"}

  Maps commands to relay/LED outputs. USE ONLY ON A TEST RIG (lamps/buzzer), NOT
  on clinical equipment. Real systems require vendor-qualified interfaces, isolation,
  and hardware deadman/e-stop interlocks.

  Safety features in this sketch:
  - Watchdog: all outputs OFF if no heartbeat/command within WATCHDOG_MS
  - E-stop input (NC) forces all outputs OFF
  - Deadman input required for motion outputs
*/
#include <Arduino.h>

#define WATCHDOG_MS 500
#define ESTOP_PIN 2        // NC e-stop input, pulled up; LOW when pressed/open
#define DEADMAN_PIN 3      // Deadman input (footswitch/contact closure)
#define RELAY_FLUORO 4
#define RELAY_ACQUIRE 5
#define RELAY_DSA 6
#define RELAY_MOTION_ENABLE 7

unsigned long lastCmdMs = 0;
bool estopLatched = false;

void allOff() {
  digitalWrite(RELAY_FLUORO, LOW);
  digitalWrite(RELAY_ACQUIRE, LOW);
  digitalWrite(RELAY_DSA, LOW);
  digitalWrite(RELAY_MOTION_ENABLE, LOW);
}

void setup() {
  Serial.begin(115200);
  pinMode(ESTOP_PIN, INPUT_PULLUP);
  pinMode(DEADMAN_PIN, INPUT_PULLUP);
  pinMode(RELAY_FLUORO, OUTPUT);
  pinMode(RELAY_ACQUIRE, OUTPUT);
  pinMode(RELAY_DSA, OUTPUT);
  pinMode(RELAY_MOTION_ENABLE, OUTPUT);
  allOff();
  lastCmdMs = millis();
  Serial.println("{\"status\":\"ready\",\"mode\":\"lab-simulator-only\"}");
}

String readLine() {
  static String buf = "";
  while (Serial.available()) {
    char c = (char)Serial.read();
    if (c == '\n') { String out = buf; buf = ""; return out; }
    if (c != '\r') buf += c;
    if (buf.length() > 256) buf = ""; // prevent overflow
  }
  return "";
}

// Minimal JSON field extraction (no JSON lib) for simple gateway use.
String jsonStr(const String &s, const char *key) {
  String pat = String("\"") + key + "\":\"";
  int i = s.indexOf(pat); if (i < 0) return "";
  i += pat.length(); int j = s.indexOf("\"", i); if (j < 0) return "";
  return s.substring(i, j);
}
float jsonNum(const String &s, const char *key) {
  String pat = String("\"") + key + "\":";
  int i = s.indexOf(pat); if (i < 0) return 0;
  i += pat.length(); int j = i;
  while (j < (int)s.length() && (isDigit(s[j]) || s[j]=='-' || s[j]=='.')) j++;
  return s.substring(i, j).toFloat();
}

void loop() {
  bool estopOpen = digitalRead(ESTOP_PIN) == HIGH; // NC opened => estop
  bool deadman = digitalRead(DEADMAN_PIN) == LOW;   // closed => pressed

  if (estopOpen) { estopLatched = true; allOff(); }
  if (estopLatched) {
    // require explicit reset command to clear (sent as {"cmd":"RESET_ERRORS","v":1})
  }

  String line = readLine();
  if (line.length() > 0) {
    lastCmdMs = millis();
    String cmd = jsonStr(line, "cmd");
    float v = jsonNum(line, "v");
    bool on = v > 0.5;

    if (cmd == "RESET_ERRORS" && on && !estopOpen) {
      estopLatched = false;
      Serial.println("{\"ack\":\"reset\"}");
      return;
    }
    if (estopLatched) { allOff(); return; }

    // Example mapping (adapt to your lab rig). Motion outputs require deadman.
    if (cmd.indexOf("FLUORO") >= 0) digitalWrite(RELAY_FLUORO, (on && deadman) ? HIGH : LOW);
    else if (cmd.indexOf("ACQUIRE") >= 0 || cmd.indexOf("CINE") >= 0 || cmd.indexOf("SNAPSHOT") >= 0) digitalWrite(RELAY_ACQUIRE, (on && deadman) ? HIGH : LOW);
    else if (cmd.indexOf("DSA") >= 0) digitalWrite(RELAY_DSA, (on && deadman) ? HIGH : LOW);
    else if (cmd.indexOf("CARM_") >= 0 || cmd.indexOf("TABLE_") >= 0) digitalWrite(RELAY_MOTION_ENABLE, (on && deadman) ? HIGH : LOW);
    else if (cmd.indexOf("EMERGENCY_STOP") >= 0) { estopLatched = true; allOff(); }

    Serial.print("{\"ack\":\"ok\",\"cmd\":\""); Serial.print(cmd); Serial.println("\"}");
  }

  if (millis() - lastCmdMs > WATCHDOG_MS) {
    allOff(); // watchdog safe state
  }
}
