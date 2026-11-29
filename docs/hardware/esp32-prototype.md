# ESP32 prototype

## Verified hardware and wiring

| Part / signal                         | Current configuration                                                                                                                                                                                                        |
| ------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Controller                            | ESP32 DevKit V1 / classic ESP32 Dev Module                                                                                                                                                                                   |
| USB-to-serial                         | CP2102                                                                                                                                                                                                                       |
| TDS module                            | Analog TDS Meter V1.0; amplifier marked LMV324A, with additional marking XBLW 2401Z. Exact manufacturer and calibration characteristics are unverified.                                                                      |
| TDS analog output                     | GPIO34                                                                                                                                                                                                                       |
| Temperature                           | DS18B20 waterproof probe, data on GPIO18                                                                                                                                                                                     |
| Pull-up                               | 4.8 kΩ between 3.3 V and GPIO18                                                                                                                                                                                              |
| Sensor supply/common                  | 3.3 V and common GND                                                                                                                                                                                                         |
| ADC code in inspected original sketch | 12-bit resolution and `ADC_11db` attenuation. The supplied task notes refer to `ADC_2_5db`; that differs from the actual sketch. The copied sketch preserves the original `ADC_11db` behavior pending hardware verification. |
| Sampling                              | 31 analog samples, median selection                                                                                                                                                                                          |
| Send interval                         | Approximately 3 seconds                                                                                                                                                                                                      |

No wiring changes are part of Task 01. Verify actual board and module characteristics before any electrical or calibration changes.

## Measurement limits

The TDS module has responded to changes in dissolved-ion concentration, but it is uncalibrated. Record the measured output as probe voltage in millivolts and raw ADC count. Do not label it verified EC in µS/cm or infer a TDS ppm value. The response does not uniquely identify seawater intrusion. The DS18B20 reports temperature in degrees Celsius when its reading is valid.

Prototype demonstration messages use `source: "demo_sample"`. They have no verified regional station coordinate and must not be shown as Netravati–Gurupura field observations.

## Existing telemetry contract

The firmware payload shape is:

```json
{
  "device_id": "AQUASENTINEL_ESP32_01",
  "boot_id": "DEVICE_BOOT_IDENTIFIER",
  "sequence": 1,
  "tds_adc_raw": 245,
  "tds_probe_voltage_mv": 344,
  "water_temp_c": 25.31,
  "temperature_valid": true,
  "calibration_status": "uncalibrated_voltage_only",
  "source": "demo_sample"
}
```

Numbers above illustrate the shape only; they are not fixed or asserted measurements. Preserve the field names and meanings for compatibility. A missing/invalid temperature is sent as JSON `null` with `temperature_valid: false`.

## Firmware configuration and preservation

The original Arduino sketch is at `C:\Users\Adith\Documents\Arduino\AquaSentinel_ESP32_IoT_Firmware_V1\AquaSentinel_ESP32_IoT_Firmware_V1.ino` and remains untouched. A separately configured repository copy is at `firmware/esp32/AquaSentinel_ESP32_IoT_Firmware_V1/`. Wi-Fi credentials and API base URL are read from ignored `secrets.h`; `secrets.example.h` contains placeholders only. Change only the local base URL when the laptop's hotspot DHCP address changes. Never commit `secrets.h`.
