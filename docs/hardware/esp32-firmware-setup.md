# ESP32 firmware setup

## Prototype hardware and wiring

The repository firmware targets the existing ESP32 DevKit V1 / classic ESP32 board with a CP2102 USB bridge, Analog TDS Meter V1.0 module (LMV324A marking), and waterproof DS18B20. The TDS output is wired to GPIO34. DS18B20 data is wired to GPIO18 with the existing 4.8 kOhm pull-up between GPIO18 and 3.3 V. Both sensors use 3.3 V and common ground. Do not change the assembled wiring for this task.

The firmware keeps GPIO34/GPIO18, 12-bit ADC readings, 31-sample median filtering, and the approximately three-second sample interval. The repository copy previously used `ADC_11db`, as does the original Arduino Documents sketch. The latest successfully corrected prototype configuration specified for this task is `ADC_2_5db`; only the repository copy was changed to that setting. The original sketch was not edited. Verify analog behavior on the actual board after uploading because the board/module calibration has not been independently established.

The sensor payload reports `tds_probe_voltage_mv`; it does not report calibrated EC or TDS ppm. Temperature is sent only when valid and within the DS18B20 range. Source remains `demo_sample` for this exhibition device.

## Local secrets

The sketch includes `secrets.h`, which is ignored by Git. The repository already had a local secrets file with Wi-Fi/API settings; it was preserved and given only a token placeholder if missing. Never paste credentials into the tracked sketch or `secrets.example.h`.

If a local `secrets.h` does not exist, copy the example once:

```powershell
$firmwareDir = "firmware/esp32/AquaSentinel_ESP32_IoT_Firmware_V1"
if (-not (Test-Path "$firmwareDir/secrets.h")) {
    Copy-Item "$firmwareDir/secrets.example.h" "$firmwareDir/secrets.h"
}
```

Set these local macros in `secrets.h`:

```cpp
#define AQUA_WIFI_SSID "<your 2.4 GHz hotspot SSID>"
#define AQUA_WIFI_PASSWORD "<your hotspot password>"
#define AQUA_API_BASE_URL "http://<current-laptop-wifi-ipv4>:8000"
#define AQUA_DEVICE_TOKEN "<one-time provisioned device token>"
#define AQUA_NTP_SERVER "pool.ntp.org"
```

Use `ipconfig` to find the laptop's current IPv4 on the active hotspot Wi-Fi interface. The old `10.84.209.99` address is DHCP-dependent and is only a historical example. The base URL must end at port 8000; the sketch appends `/health` and `/api/v1/readings`.

## Provision the demonstration device

Start PostgreSQL, apply Alembic migrations, and start the API. Generate a high-entropy local admin credential if needed with `python -c "import secrets; print(secrets.token_urlsafe(32))"` and set it as `ADMIN_API_TOKEN` in ignored `.env`. Load that value into the current PowerShell environment without printing it:

```powershell
$adminLine = Get-Content .env | Where-Object { $_ -like "ADMIN_API_TOKEN=*" } | Select-Object -First 1
$env:ADMIN_API_TOKEN = $adminLine.Substring("ADMIN_API_TOKEN=".Length).Trim('"')
Remove-Variable adminLine
```

Then provision the current unit:

```powershell
$body = @{
    device_id = "AQUASENTINEL_ESP32_01"
    device_name = "AquaSentinel ESP32 demonstration device"
    hardware_model = "ESP32 DevKit V1 + TDS Meter V1.0 + DS18B20"
    firmware_version = "1.1.0"
    sample_source = "demo_sample"
} | ConvertTo-Json
$provisioned = Invoke-RestMethod `
    -Uri "http://127.0.0.1:8000/api/v1/admin/devices" `
    -Method Post `
    -Headers @{ Authorization = "Bearer $env:ADMIN_API_TOKEN" } `
    -ContentType "application/json" `
    -Body $body
$provisioned.device_token
```

The generated token is returned once. Copy it directly into the ignored `secrets.h` as `AQUA_DEVICE_TOKEN`; do not save it in documentation or shell history. If the device already exists, the request returns a conflict; use the admin token-rotation endpoint and replace the local token. Device-list/detail responses never include token material or hashes. Revoke a compromised token using the API described in `docs/api/iot-api.md`.

The demonstration device is created with no station assignment. Do not assign a location until a real station and coordinate have been verified.

## Upload

Install Arduino IDE or Arduino CLI, the ESP32 board package, `OneWire`, and `DallasTemperature`. Select the ESP32 Dev Module and the CP2102 serial port, then compile/upload the repository sketch. Arduino tooling was unavailable in the Task 03 implementation environment, so the changed sketch has not been compiled here. The original Arduino Documents sketch is separate and must not be overwritten.

The firmware sends `Authorization: Bearer <device token>`, uses HTTP timeouts, retries the same boot ID and sequence in a four-item RAM queue, and drops a sample after five total attempts. Queued measurements are volatile and are lost on power loss. A sampled timestamp is included only after the ESP-IDF SNTP time-sync callback reports a successful synchronization; server receipt time remains authoritative.
