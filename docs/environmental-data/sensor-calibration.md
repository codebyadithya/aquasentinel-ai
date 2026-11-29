# Sensor calibration framework

ESP32 historical `tds_probe_voltage_mv` remains immutable raw electrical response. The board model/manufacturer and calibration characteristics are unverified. No value is emitted as EC, TDS ppm or salinity.

Operators can submit at least two distinct raw-voltage/reference-conductivity points. The API records a least-squares proposal, point records, residual RMSE and operating range. A separate administrator review records approval/rejection and review notes. Proposed fits are not applied to telemetry; temperature compensation and applicability policy are not implemented. Approval is a review record, not proof of sensor validity. Reference temperature and instrument/standard context must be supplied and independently assessed.

Future derived results must reference an approved calibration version, acquisition-time applicability, operating range and temperature-compensation method. Preserve raw voltage and original receipt time forever.
