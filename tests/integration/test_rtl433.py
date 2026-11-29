from sqlmodel import select

from app.models.rtl433 import Rtl433Packet

# Representative rtl_433 -F json -M level -M protocol lines.
TOWER_LINE = {
    "time": "2026-11-28 16:00:00",
    "protocol": 40,
    "model": "Acurite-Tower",
    "id": 5715,
    "channel": "A",
    "battery_ok": 1,
    "temperature_C": 12.3,
    "humidity": 61,
    "mic": "CHECKSUM",
    "mod": "ASK",
    "freq": 433.95,
    "rssi": -0.4,
    "snr": 24.1,
    "noise": -24.5,
}
ATLAS_LIGHTNING_LINE = {
    "time": "2026-11-28 16:00:05",
    "protocol": 197,
    "model": "Acurite-Atlas",
    "id": 1234,
    "channel": "C",
    "sequence_num": 2,
    "battery_ok": 0,
    "message_type": 39,
    "wind_avg_mi_h": 4.0,
    "uvi": 1,
    "lux": 12000,
    "strike_count": 7,
    "strike_distance": 12,
    "exception": 0,
    "mic": "CHECKSUM",
    "mod": "ASK",
    "freq": 433.9,
    "rssi": -3.2,
    "snr": 19.8,
    "noise": -23.0,
}


def test_packet_stores_columns_and_full_payload(client, session):
    response = client.post("/v1/rtl433/packets", json=TOWER_LINE)
    assert response.status_code == 200
    assert response.json()["created"] is True

    packet = session.get(Rtl433Packet, response.json()["id"])
    assert packet.model == "Acurite-Tower"
    assert packet.sensor_id == "5715"
    assert packet.channel == "A"
    assert packet.protocol == 40
    assert packet.battery_ok is True
    assert packet.rssi == -0.4
    assert packet.snr == 24.1
    assert packet.noise == -24.5
    assert packet.freq_mhz == 433.95
    assert packet.mod == "ASK"
    assert packet.payload == TOWER_LINE


def test_atlas_extra_fields_survive_in_payload(client, session):
    response = client.post("/v1/rtl433/packets", json=ATLAS_LIGHTNING_LINE)
    packet = session.get(Rtl433Packet, response.json()["id"])
    assert packet.message_type == 39
    assert packet.sequence_num == 2
    assert packet.battery_ok is False
    # Fields with no dedicated column are still queryable from payload.
    assert packet.payload["strike_count"] == 7
    assert packet.payload["strike_distance"] == 12


def test_identical_packets_are_not_deduplicated(client, session):
    client.post("/v1/rtl433/packets", json=TOWER_LINE)
    client.post("/v1/rtl433/packets", json=TOWER_LINE)
    rows = session.exec(select(Rtl433Packet).where(Rtl433Packet.sensor_id == "5715")).all()
    assert len(rows) == 2


def test_neighbour_device_without_id_or_level_fields(client, session):
    # Without -M level, or from a decoder with no id: those columns are null.
    line = {"model": "Some-Neighbour-Sensor", "temperature_C": 3.0, "freq1": 915.0}
    response = client.post("/v1/rtl433/packets", json=line)
    assert response.status_code == 200
    packet = session.get(Rtl433Packet, response.json()["id"])
    assert packet.sensor_id is None
    assert packet.rssi is None
    assert packet.battery_ok is None
    assert packet.freq_mhz == 915.0


def test_packet_without_model_is_rejected(client):
    response = client.post("/v1/rtl433/packets", json={"id": 1, "rssi": -1.0})
    assert response.status_code == 422
