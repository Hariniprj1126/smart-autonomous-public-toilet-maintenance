#ifndef CONFIG_H
#define CONFIG_H

// Wi-Fi Credentials
#define WIFI_SSID       "YOUR_WIFI_SSID"
#define WIFI_PASSWORD   "YOUR_WIFI_PASSWORD"

// Device Identity
#define DEVICE_ID       "esp32-unit-01"

// MQTT Broker Configuration
#define MQTT_ENABLED    true
#define MQTT_BROKER     "192.168.1.100"
#define MQTT_PORT       1883
#define MQTT_USER       ""
#define MQTT_PASS       ""

// HTTP Fallback Backend Endpoint
#define BACKEND_URL     "http://192.168.1.100:8000/api/v1"

// Physical Tank & Dustbin Calibration (cm)
#define TANK_HEIGHT_CM     100.0
#define DUSTBIN_HEIGHT_CM  50.0

// Local Failsafe Thresholds (also synced from server)
#define GAS_THRESHOLD_PPM       350.0
#define LOW_WATER_PCT           20.0
#define MAX_PUMP_RUNTIME_MS     45000UL
#define TELEMETRY_INTERVAL_MS   2000UL

#endif

