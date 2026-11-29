from pathlib import Path
import re


REPOSITORY_ROOT = Path(__file__).resolve().parents[3]
FIRMWARE_DIR = REPOSITORY_ROOT / "firmware/esp32/AquaSentinel_ESP32_IoT_Firmware_V1"


def test_firmware_keeps_hardware_configuration_and_uses_latest_adc_attenuation():
    source = (FIRMWARE_DIR / "AquaSentinel_ESP32_IoT_Firmware_V1.ino").read_text(encoding="utf-8")
    assert "#define TDS_PIN 34" in source
    assert "#define TEMP_PIN 18" in source
    assert "SAMPLE_COUNT = 31" in source
    assert "ADC_2_5db" in source
    assert "ADC_11db" not in source
    assert "analogReadResolution(12)" in source


def test_firmware_authentication_optional_time_and_bounded_same_measurement_retry():
    source = (FIRMWARE_DIR / "AquaSentinel_ESP32_IoT_Firmware_V1.ino").read_text(encoding="utf-8")
    example = (FIRMWARE_DIR / "secrets.example.h").read_text(encoding="utf-8")
    assert 'http.addHeader("Authorization", String("Bearer ") + DEVICE_TOKEN)' in source
    assert "measurement.sequence" in source
    assert "retryQueue[queueHead]" in source
    assert "MAX_SEND_ATTEMPTS" in source
    assert "sampled_at_utc" in source
    assert "sntp_set_time_sync_notification_cb" in source
    assert "if (!ntpSynchronized) return false" in source
    assert "AQUA_DEVICE_TOKEN" in example
    assert "PASTE_DEVICE_TOKEN_HERE" in example
    assert "10.84.209.99" not in source
    assert "AQUA_API_BASE_URL" in source


def test_tracked_firmware_does_not_contain_wifi_or_device_credentials():
    source = (FIRMWARE_DIR / "AquaSentinel_ESP32_IoT_Firmware_V1.ino").read_text(encoding="utf-8")
    assert '#include "secrets.h"' in source
    assert not re.search(r"(?i)(?:password|token)\s*=\s*\"[^\"]{12,}\"", source)
