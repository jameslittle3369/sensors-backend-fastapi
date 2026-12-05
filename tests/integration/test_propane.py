from decimal import Decimal

from sqlmodel import select

from app.models.propane import PropaneTank, PropaneTankLog, PropaneTankPacket
from app.routers.propane import decode_mopeka_raw

# Mopeka Pro manufacturer data: type 0x03, battery 0x60 (3.0 V), byte 2 =
# sync bit + temperature (0x3C -> 20 C), level/quality, MAC tail, accel X/Y.
RAW = "0360bc1234aabbcc10f0"

# What sensors-apps/mopeka-esp/propane.yaml POSTs: ESPHome floats.
READING = {
    "name": "Propane Tank",
    "mac": "AA:BB:CC:DD:EE:FF",
    "tank_type": "20LB_V",
    "level_pct": 62.0,
    "distance_mm": 172.0,
    "temperature_c": 20.0,
    "battery_pct": 100.0,
    "signal_quality": 3.0,
    "ignored_reads": 0.0,
    "rssi_dbm": -78.0,
    "wifi_rssi_dbm": -61.0,
    "raw": RAW,
    "raw_age_s": 2,
}


def _logs(session, external_id="propane-tank"):
    return session.exec(
        select(PropaneTankLog).where(PropaneTankLog.propane_tank_id == external_id)
    ).all()


def _packets(session, external_id="propane-tank"):
    return session.exec(
        select(PropaneTankPacket).where(PropaneTankPacket.propane_tank_id == external_id)
    ).all()


def test_decode_mopeka_raw():
    assert decode_mopeka_raw(RAW) == {
        "sensor_type": 0x03,
        "battery_v": Decimal("3.000"),
        "sync_pressed": True,
        "accel_x": 0x10,
        "accel_y": 0xF0,
    }


def test_decode_mopeka_raw_rejects_bad_input():
    assert decode_mopeka_raw(None) == {}
    assert decode_mopeka_raw("zz") == {}
    assert decode_mopeka_raw("0360bc") == {}  # wrong length


def test_log_creates_tank_log_and_packet(client, session):
    response = client.post("/v1/propane-tanks/propane-tank/log", json=READING)
    assert response.status_code == 200
    assert response.json() == {"external_id": "propane-tank", "created": True}

    tank = session.get(PropaneTank, "propane-tank")
    assert (tank.name, tank.mac, tank.tank_type) == ("Propane Tank", "AA:BB:CC:DD:EE:FF", "20LB_V")

    log = _logs(session)[0]
    assert log.level_pct == 62
    assert log.distance_mm == 172
    assert log.temperature_c == 20
    assert log.signal_quality == 3
    assert log.battery_v == Decimal("3.000")
    assert log.sync_pressed is True
    assert (log.accel_x, log.accel_y) == (0x10, 0xF0)
    assert log.rssi_dbm == -78

    packet = _packets(session)[0]
    assert packet.raw == RAW
    assert packet.raw_age_s == 2
    assert packet.payload["level_pct"] == 62


def test_log_dedups_unchanged_reading_but_keeps_every_packet(client, session):
    first = client.post("/v1/propane-tanks/propane-tank/log", json=READING)
    second = client.post("/v1/propane-tanks/propane-tank/log", json=READING)
    assert first.json()["created"] is True
    assert second.json()["created"] is False
    assert len(_logs(session)) == 1
    assert len(_packets(session)) == 2


def test_rssi_only_change_does_not_insert(client, session):
    client.post("/v1/propane-tanks/propane-tank/log", json=READING)
    response = client.post(
        "/v1/propane-tanks/propane-tank/log",
        json={**READING, "rssi_dbm": -90.0, "wifi_rssi_dbm": -70.0, "raw_age_s": 9},
    )
    assert response.json()["created"] is False
    assert len(_logs(session)) == 1


def test_level_change_inserts(client, session):
    client.post("/v1/propane-tanks/propane-tank/log", json=READING)
    response = client.post(
        "/v1/propane-tanks/propane-tank/log", json={**READING, "level_pct": 61.0}
    )
    assert response.json()["created"] is True
    assert [log.level_pct for log in _logs(session)] == [62, 61]


def test_missing_values_land_as_null(client, session):
    # Before the first good read: only battery/temperature/quality known.
    body = {"name": "Propane Tank", "battery_pct": 100.0, "signal_quality": 0.0, "raw": "bad"}
    response = client.post("/v1/propane-tanks/propane-tank/log", json=body)
    assert response.json()["created"] is True
    log = _logs(session)[0]
    assert log.level_pct is None
    assert log.distance_mm is None
    assert log.battery_v is None  # raw didn't decode
    tank = session.get(PropaneTank, "propane-tank")
    assert tank.mac is None
