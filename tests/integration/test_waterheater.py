from decimal import Decimal

from sqlmodel import select

from app.models.waterheater import WaterHeater, WaterHeaterLog

# What sensors-apps/econet-esp/waterheater.yaml POSTs: ESPHome floats,
# so values arrive with float noise, not exact decimals.
READING = {
    "name": "Rheem Water Heater",
    "model_number": "PROE50 T2 RH95",
    "serial_number": "Q123456789",
    "sw_version": "1.2.3",
    "upper_tank_temp_f": 120.30000305,
    "lower_tank_temp_f": 98.69999695,
    "setpoint_f": 120.0,
    "power_w": 0.0,
    "upper_element_runtime_h": 1234.567891,
    "lower_element_runtime_h": 2345.678912,
    "hot_water_pct": 100,
    "enabled": True,
    "preset": "Energy Saver",
    "action": "IDLE",
    "heating_element_state": "Off",
    "mode": "Off: No Demand",
    "vacation": "Off",
    "active_alerts": 0,
    "mcu_connected": True,
    "beep_on_alarm": True,
    "screen_lock": False,
    "display_celsius": False,
    "wifi_rssi_dbm": -61,
}


def _logs(session, external_id):
    return session.exec(
        select(WaterHeaterLog).where(WaterHeaterLog.water_heater_id == external_id)
    ).all()


def test_log_creates_heater_and_log_when_new(client, session):
    response = client.post("/v1/waterheaters/rheem-water-heater/log", json=READING)
    assert response.status_code == 200
    assert response.json() == {"external_id": "rheem-water-heater", "created": True}

    heater = session.get(WaterHeater, "rheem-water-heater")
    assert heater.name == "Rheem Water Heater"
    assert heater.model_number == "PROE50 T2 RH95"
    assert heater.serial_number == "Q123456789"
    assert heater.sw_version == "1.2.3"

    logs = _logs(session, "rheem-water-heater")
    assert len(logs) == 1
    log = logs[0]
    # Float noise is rounded to the column scale.
    assert log.upper_tank_temp_f == Decimal("120.3")
    assert log.lower_tank_temp_f == Decimal("98.7")
    assert log.upper_element_runtime_h == Decimal("1234.567891")
    assert log.hot_water_pct == 100
    assert log.mode == "Off: No Demand"
    assert log.mcu_connected is True
    assert log.wifi_rssi_dbm == -61
    # Absent from the payload (no alarm active) -> null.
    assert log.alarm_1 is None


def test_log_dedups_unchanged_reading(client, session):
    first = client.post("/v1/waterheaters/wh-2/log", json=READING)
    # Same reading with different float noise still counts as unchanged.
    second = client.post(
        "/v1/waterheaters/wh-2/log", json={**READING, "upper_tank_temp_f": 120.29999542}
    )
    assert first.json()["created"] is True
    assert second.json()["created"] is False
    assert len(_logs(session, "wh-2")) == 1


def test_log_inserts_when_a_single_field_changes(client, session):
    client.post("/v1/waterheaters/wh-3/log", json=READING)
    response = client.post(
        "/v1/waterheaters/wh-3/log", json={**READING, "heating_element_state": "Upper"}
    )
    assert response.json()["created"] is True
    assert len(_logs(session, "wh-3")) == 2


def test_wifi_rssi_alone_does_not_insert(client, session):
    client.post("/v1/waterheaters/wh-4/log", json=READING)
    response = client.post("/v1/waterheaters/wh-4/log", json={**READING, "wifi_rssi_dbm": -70})
    assert response.json()["created"] is False
    assert len(_logs(session, "wh-4")) == 1


def test_device_info_kept_when_absent_from_later_posts(client, session):
    client.post("/v1/waterheaters/wh-5/log", json=READING)
    later = {
        k: v
        for k, v in READING.items()
        if k not in ("model_number", "serial_number", "sw_version")
    }
    client.post("/v1/waterheaters/wh-5/log", json={**later, "name": "Garage Heater"})

    heater = session.get(WaterHeater, "wh-5")
    assert heater.name == "Garage Heater"
    assert heater.model_number == "PROE50 T2 RH95"
    assert heater.serial_number == "Q123456789"
    assert heater.sw_version == "1.2.3"


def test_minimal_payload_before_heater_reports(client, session):
    response = client.post("/v1/waterheaters/wh-6/log", json={"name": "Test"})
    assert response.status_code == 200
    log = _logs(session, "wh-6")[0]
    assert log.upper_tank_temp_f is None
    assert log.enabled is None
