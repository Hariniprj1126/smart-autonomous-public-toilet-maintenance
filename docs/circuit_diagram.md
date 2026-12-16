# Circuit Connection Table & Wiring Diagram

## Complete ESP32 GPIO Pin Assignment Table

> All analog sensors are wired exclusively to **ADC1** (`GPIO 32–39`) because ESP32 **ADC2** cannot be used concurrently with Wi-Fi.

| Component | Signal / Pin | ESP32 GPIO | Direction | Notes / Conditioning |
| :--- | :--- | :--- | :--- | :--- |
| **PIR Motion Sensor (HC-SR501)** | OUT | `GPIO 36 (VP)` | Input | Presence detection (3.3V logic) |
| **IR Sensor #1 (Entry)** | OUT | `GPIO 39 (VN)` | Input | Active LOW beam-break / obstacle |
| **IR Sensor #2 (Exit)** | OUT | `GPIO 33` | Input | Active LOW beam-break / obstacle |
| **MQ-135 Gas Sensor** | AO | `GPIO 34` | Analog In (ADC1) | Use voltage divider (5V -> 3.3V max) |
| **Floor Soil Moisture Sensor** | AO | `GPIO 35` | Analog In (ADC1) | Cleaning wash coverage verification |
| **Water Leakage Sensor** | AO / DO | `GPIO 32` | Analog In (ADC1) | Floor spill / valve leak detection |
| **YF-S201 Water Flow Sensor** | Signal | `GPIO 18` | Interrupt In | 10k pull-up; 5V->3.3V divider on pulse |
| **HC-SR04 #1 (Water Tank)** | TRIG | `GPIO 5` | Output | Ultrasonic trigger pulse |
| **HC-SR04 #1 (Water Tank)** | ECHO | `GPIO 19` | Input | 1k/2k resistor divider (5V -> 3.3V) |
| **HC-SR04 #2 (Dustbin)** | TRIG | `GPIO 17` | Output | Ultrasonic trigger pulse |
| **HC-SR04 #2 (Dustbin)** | ECHO | `GPIO 16` | Input | 1k/2k resistor divider (5V -> 3.3V) |
| **2-Ch Relay Module (CH1)** | IN1 | `GPIO 26` | Output | Controls 12V DC Water Pump + Flyback diode |
| **2-Ch Relay Module (CH2)** | IN2 | `GPIO 27` | Output | Controls 12V Exhaust Fan |
| **Servo Motor (SG90/MG995)** | PWM | `GPIO 13` | PWM Output | Air freshener aerosol dispenser |
| **Active Buzzer** | + | `GPIO 14` | Output | Fault / E-Stop audible alarm |
| **16x2 I2C LCD (Optional)** | SDA / SCL | `GPIO 21` / `GPIO 22` | I2C Bus | Address `0x27` |
| **Hardware E-Stop Button** | NO Switch | `GPIO 4` | Input Pull-up | Short to GND triggers immediate E-Stop |

## Wiring Diagram

```mermaid
flowchart LR
    ESP["ESP32 DevKit V1"]
    ESP ---|"GPIO 36 / 39 / 33"| OCC["PIR + Dual IR Entry/Exit"]
    ESP ---|"GPIO 34 / 35 / 32 (ADC1)"| ANA["MQ-135 + Moisture + Leakage"]
    ESP ---|"GPIO 5,19 & 17,16"| US["2x HC-SR04 (Tank & Dustbin)"]
    ESP ---|"GPIO 18 (INT)"| FLOW["YF-S201 Water Flow Sensor"]
    ESP ---|"GPIO 26 & 27"| REL["2-Ch Relay -> 12V Pump & Exhaust Fan"]
    ESP ---|"GPIO 13 & 14"| ACT["Dispenser Servo & Warning Buzzer"]
    ESP ---|"GPIO 21 (SDA), 22 (SCL)"| LCD["16x2 I2C LCD"]
    ESP ---|"GPIO 4 (GND)"| ESTOP["Emergency Stop Pushbutton"]
```

## Power Supply Recommendations
- **ESP32 & Logic Sensors**: Regulated 5V USB / buck converter (shared common GND).
- **12V DC Water Pump & Exhaust Fan**: Dedicated 12V 3A power supply switched through opto-isolated relay contacts with a 1N4007 flyback diode across the DC pump terminals.
- **Servo Motor**: Separate 5V 2A rail (shares GND with ESP32) to prevent brownouts during actuation.

