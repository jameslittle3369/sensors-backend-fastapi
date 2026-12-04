from sqlmodel import select

from app.models.alarm import (
    AlarmCidEvent,
    AlarmKeypadLog,
    AlarmPartition,
    AlarmPartitionLog,
    AlarmTpiMessage,
    AlarmTroubleLog,
    AlarmZone,
    AlarmZoneLog,
)

# What sensors-apps/alarm/envisalink_2_postgres.py posts for the live
# line "%00,01,1C28,08,00, DISARMED CHIME   Ready to Arm  $".
KEYPAD = {
    "name": "MiCasa",
    "icon_bits": 0x1C28,
    "armed_stay": False,
    "low_battery": False,
    "fire": False,
    "ready": True,
    "check_trouble": False,
    "armed_zero_entry": False,
    "chime": True,
    "bypass": False,
    "ac_present": True,
    "armed_away": False,
    "alarm_memory": False,
    "alarm": False,
    "zone_or_user": "08",
    "beep": 0,
    "display_text": "DISARMED CHIME   Ready to Arm",
}


def _troubles(session):
    return [
        row.condition
        for row in session.exec(select(AlarmTroubleLog).order_by(AlarmTroubleLog.id)).all()
    ]


def test_zone_log_creates_zone_and_dedups_repeat(client, session):
    body = {"name": "Front Door", "zone_type": "door", "event": "open"}
    first = client.post("/v1/alarm-zones/1/log", json=body)
    second = client.post("/v1/alarm-zones/1/log", json=body)
    closed = client.post("/v1/alarm-zones/1/log", json={**body, "event": "restored"})

    assert first.json() == {"external_id": "1", "created": True}
    assert second.json()["created"] is False
    assert closed.json()["created"] is True
    assert session.get(AlarmZone, "1").current_open is False
    logs = session.exec(select(AlarmZoneLog).where(AlarmZoneLog.zone_id == "1")).all()
    assert [log.event for log in logs] == ["open", "restored"]


def test_partition_log_dedups_unchanged_status(client, session):
    first = client.post("/v1/alarm-partitions/1/log", json={"name": "MiCasa", "status": "ready"})
    second = client.post("/v1/alarm-partitions/1/log", json={"name": "MiCasa", "status": "ready"})
    armed = client.post(
        "/v1/alarm-partitions/1/log", json={"name": "MiCasa", "status": "armed_stay"}
    )

    assert first.json()["created"] is True
    assert second.json()["created"] is False
    assert armed.json()["created"] is True
    assert session.get(AlarmPartition, "1").current_status == "armed_stay"
    assert len(session.exec(select(AlarmPartitionLog)).all()) == 2


def test_trouble_dedups_per_condition(client, session):
    # Two troubles active together: each keypad refresh re-reports both.
    for _ in range(3):
        client.post("/v1/alarm-trouble/log", json={"condition": "low_battery"})
        client.post("/v1/alarm-trouble/log", json={"condition": "ac_trouble"})

    assert _troubles(session) == ["low_battery", "ac_trouble"]


def test_trouble_restore_logs_once(client, session):
    client.post("/v1/alarm-trouble/log", json={"condition": "ac_trouble"})
    first = client.post("/v1/alarm-trouble/log", json={"condition": "ac_trouble_restored"})
    second = client.post("/v1/alarm-trouble/log", json={"condition": "ac_trouble_restored"})
    again = client.post("/v1/alarm-trouble/log", json={"condition": "ac_trouble"})

    assert first.json()["created"] is True
    assert second.json()["created"] is False
    assert again.json()["created"] is True
    assert _troubles(session) == ["ac_trouble", "ac_trouble_restored", "ac_trouble"]


def test_trouble_restore_without_history_is_skipped(client, session):
    # The app sends a restore for every clear condition after a reconnect.
    response = client.post("/v1/alarm-trouble/log", json={"condition": "fire_restored"})
    assert response.json()["created"] is False
    assert _troubles(session) == []


def test_keypad_log_creates_partition_and_row(client, session):
    response = client.post("/v1/alarm-partitions/1/keypad", json=KEYPAD)
    assert response.json() == {"external_id": "1", "created": True}

    assert session.get(AlarmPartition, "1").name == "MiCasa"
    log = session.exec(select(AlarmKeypadLog)).one()
    assert log.icon_bits == 0x1C28
    assert log.ready is True
    assert log.chime is True
    assert log.ac_present is True
    assert log.display_text == "DISARMED CHIME   Ready to Arm"
    assert log.zone_or_user == "08"


def test_keypad_log_dedups_unchanged_state(client, session):
    first = client.post("/v1/alarm-partitions/1/keypad", json=KEYPAD)
    second = client.post("/v1/alarm-partitions/1/keypad", json=KEYPAD)
    assert first.json()["created"] is True
    assert second.json()["created"] is False
    assert len(session.exec(select(AlarmKeypadLog)).all()) == 1


def test_keypad_log_inserts_on_display_text_change(client, session):
    client.post("/v1/alarm-partitions/1/keypad", json=KEYPAD)
    response = client.post(
        "/v1/alarm-partitions/1/keypad",
        json={**KEYPAD, "ready": False, "display_text": "FAULT 05 KITCHEN WINDOW"},
    )
    assert response.json()["created"] is True
    texts = [log.display_text for log in session.exec(select(AlarmKeypadLog)).all()]
    assert texts == ["DISARMED CHIME   Ready to Arm", "FAULT 05 KITCHEN WINDOW"]


def test_cid_event_known_code_gets_description(client, session):
    # "%03,344101003$": user 3 armed stay, partition 1.
    response = client.post(
        "/v1/alarm-cid/events",
        json={"qualifier": 3, "code": 441, "partition": 1, "zone_or_user": 3, "raw": "344101003"},
    )
    assert response.status_code == 200
    assert response.json()["description"] == "Armed stay"
    event = session.exec(select(AlarmCidEvent)).one()
    assert (event.qualifier, event.code, event.partition, event.zone_or_user) == (3, 441, 1, 3)


def test_cid_event_unknown_code_is_still_stored(client, session):
    response = client.post(
        "/v1/alarm-cid/events", json={"qualifier": 1, "code": 999, "raw": "199900000"}
    )
    assert response.json()["description"] is None
    assert session.exec(select(AlarmCidEvent)).one().code == 999


def test_tpi_messages_are_never_deduped(client, session):
    body = {"command": "00", "data": "01,1C28,08,00, DISARMED", "payload": {"partition": 1}}
    client.post("/v1/alarm-tpi/messages", json=body)
    client.post("/v1/alarm-tpi/messages", json=body)
    client.post("/v1/alarm-tpi/messages", json={"command": "FF", "data": "raw"})

    messages = session.exec(select(AlarmTpiMessage).order_by(AlarmTpiMessage.id)).all()
    assert [m.command for m in messages] == ["00", "00", "FF"]
    assert messages[0].payload == {"partition": 1}
    assert messages[2].payload == {}
