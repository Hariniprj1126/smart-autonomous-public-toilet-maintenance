# Test Cases & Expected Outputs

| ID | Test Case | Steps / Trigger | Expected Output |
| :--- | :--- | :--- | :--- |
| **TC-01** | Admin Authentication | `POST /api/v1/auth/login` with `admin/admin123` | `200 OK` with JWT `access_token`; protected endpoints return `401` without token. |
| **TC-02** | Occupancy Safety Interlock (Pump) | Inject `person_enter`, then `POST /devices/esp32-unit-01/actuator` (`water_pump=true`) | `409 Conflict` (`SAFETY LOCK: Cannot activate water pump while a person is inside`); pump remains OFF. |
| **TC-03** | Occupancy Safety Interlock (Cleaning) | Inject `person_enter`, then `POST /cleaning/trigger` | `409 Conflict` (`SAFETY INTERLOCK: Person detected inside restroom`); cycle not started. |
| **TC-04** | Verified Cleaning Success | Ensure vacant & water > 20%, trigger cleaning, allow full duration | Status transitions `Pending` -> `In Progress` -> `Completed`; `flow_verified=true` and `moisture_verified=true`; `users_since_last_clean` resets to `0`. |
| **TC-05** | Cleaning Verification Failure | Trigger cleaning with `force_verify_fail=true` (zero flow) | Pump stops after cycle, status becomes `Failed` (`flow_verified=false`), `cleaning_failure` alert created. |
| **TC-06** | Smart Odor Control | Inject `odor_spike` (490 ppm >= 350 ppm threshold) | `exhaust_fan` turns `ON`, `dispenser_servo` pulses, `high_gas` alert created. |
| **TC-07** | Low Water Protection | Inject `low_water` (12% <= 20% threshold), trigger cleaning | `409 Conflict` (`Low water tank level`), `low_water` critical alert raised, pump disabled. |
| **TC-08** | Dustbin Full & Waste Log | Inject `dustbin_full` (92%), then `POST /alerts/waste/collect` | `dustbin_full` alert created on 92%, resolved and logged in `waste_logs` after collection. |
| **TC-09** | Emergency Stop & Reset | `POST /devices/esp32-unit-01/estop`, attempt cleaning, then `/estop/reset` | All pumps/fans/servos shut OFF, buzzer ON, cleaning blocked (`409`), resumes after reset. |
| **TC-10** | AI Predictive Maintenance | `GET /api/v1/ai/insights` | Returns 12 hourly `RandomForestRegressor` predictions, `cleaning_prediction` ETA, `IsolationForest` anomalies, and recommendations. |

