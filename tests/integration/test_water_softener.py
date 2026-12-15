from decimal import Decimal

from sqlmodel import select

from app.models.water_softener import (
    WaterSoftener,
    WaterSoftenerAlert,
    WaterSoftenerLog,
    WaterSoftenerPacket,
    WaterSoftenerRegeneration,
)
from app.routers.water_softener import extract_readings

SERIAL = "RHW4221-00000-0001"
URL = f"/v1/water-softeners/{SERIAL}"

# A subset of a real Rheem RHW42's /properties, flattened to name -> value.
PROPERTIES = {
    "average_exhaustion_percent": 832,
    "avg_daily_use_gals": 47,
    "avg_days_between_regens": 560,
    "avg_salt_per_regen_lbs": 37166,
    "base_software_version": "r4.5 MPC01155",
    "capacity_remaining_percent": 914,
    "current_water_flow_gpm": 0,
    "daily_avg_rock_removed_lbs": 3894,
    "days_in_operation": 1671,
    "days_since_last_regen": 2,
    "error_code": 0,
    "excessive_water_use_alert": 0,
    "flow_monitor_alert": 0,
    "gallons_used_today": 12,
    "hardness_grains": 58,
    "low_salt_alert": 0,
    "manual_regens": 7,
    "model_description": "Rheem RHW42",
    "operating_capacity_grains": 17870,
    "out_of_salt_estimate_days": 0,
    "peak_water_flow_gpm": 147,
    "power_outage_count": 115,
    "regen_time_rem_secs": 0,
    "resin_alert": 1,
    "rf_signal_bars": 3,
    "rf_signal_strength_dbm": -50,
    "salt_effic_grains_per_lb": 4105,
    "salt_level_tenths": 0,
    "time_lost_events": 9,
    "total_outlet_water_gals": 67998,
    "total_regens": 253,
    "total_rock_removed_lbs": 5514,
    "total_salt_use_lbs": 9403,
    "total_untreated_water_gals": 1323,
    "treated_water_avail_gals": 186,
}
ENRICHED = {
    "model": "Rheem RHW42",
    "control_version": "r4.5 MPC01155",
    "wifi_module_version": "7397335",
    "salt_level": {"monitoring_enabled": True, "salt_level_percent": 40},
    "recharge": {"state": "ready", "current_valve_state": "Service"},
    "water_treatment_status": {
        "alert_badge_count": 1,
        "salt_level_alert": False,
        "connection_alert": False,
        "water_usage_alert": False,
        "resin_alert": True,
    },
    "total_water_used": {"value": 66675, "units": "Gallons"},
}
BODY = {
    "name": "Softener 1",
    "device_id": "60b491bb-0000-0000-0000-000000000000",
    "system_type": "demand softener",
    "is_online": True,
    "properties": PROPERTIES,
    "enriched": ENRICHED,
    "settings": {"inlet_hardness": 58, "regeneration_time": 36000},
}


def _logs(session):
    return session.exec(select(WaterSoftenerLog).order_by(WaterSoftenerLog.id)).all()


def test_extract_readings_scales_controller_values():
    r = extract_readings(PROPERTIES, ENRICHED)
    assert r["salt_level_pct"] == 40
    assert r["avg_days_between_regens"] == Decimal("5.60")
    assert r["total_salt_used_lbs"] == Decimal("940.3")
    assert r["avg_salt_per_regen_lbs"] == Decimal("3.7166")
    assert r["total_hardness_removed_lbs"] == Decimal("551.4")
    assert r["daily_avg_hardness_removed_lbs"] == Decimal("0.3894")
    assert r["capacity_remaining_pct"] == Decimal("91.4")
    assert r["average_exhaustion_pct"] == Decimal("83.2")
    assert r["peak_flow_gpm"] == Decimal("14.7")
    assert r["total_treated_water_gal"] == 66675
    assert r["regen_state"] == "ready"
    assert r["valve_state"] == "Service"
    assert r["resin_alert"] is True
    assert r["low_salt_alert"] is False
    assert r["rf_signal_dbm"] == -50


def test_extract_readings_tolerates_missing_data():
    r = extract_readings({}, {})
    assert r["salt_level_pct"] is None
    assert r["total_salt_used_lbs"] is None
    assert r["regen_state"] is None


def test_log_creates_softener_log_and_packet(client, session):
    response = client.post(f"{URL}/log", json=BODY)
    assert response.status_code == 200
    assert response.json() == {"external_id": SERIAL, "created": True}

    softener = session.get(WaterSoftener, SERIAL)
    assert (softener.name, softener.model, softener.control_version) == (
        "Softener 1",
        "Rheem RHW42",
        "r4.5 MPC01155",
    )
    assert softener.settings["inlet_hardness"] == 58

    log = _logs(session)[0]
    assert log.is_online is True
    assert log.treated_water_avail_gal == 186
    assert log.total_salt_used_lbs == Decimal("940.3")
    assert log.current_flow_gpm == Decimal("0.00")

    packet = session.exec(select(WaterSoftenerPacket)).one()
    assert packet.properties["total_regens"] == 253
    assert packet.enriched["recharge"]["state"] == "ready"


def test_log_dedups_but_keeps_every_packet(client, session):
    assert client.post(f"{URL}/log", json=BODY).json()["created"] is True
    assert client.post(f"{URL}/log", json=BODY).json()["created"] is False
    assert len(_logs(session)) == 1
    assert len(session.exec(select(WaterSoftenerPacket)).all()) == 2


def test_signal_and_flow_changes_do_not_insert(client, session):
    client.post(f"{URL}/log", json=BODY)
    changed = {**PROPERTIES, "rf_signal_strength_dbm": -61, "rf_signal_bars": 2, "current_water_flow_gpm": 23}
    response = client.post(f"{URL}/log", json={**BODY, "properties": changed})
    assert response.json()["created"] is False


def test_water_use_change_inserts(client, session):
    client.post(f"{URL}/log", json=BODY)
    changed = {**PROPERTIES, "gallons_used_today": 15, "treated_water_avail_gals": 183}
    assert client.post(f"{URL}/log", json={**BODY, "properties": changed}).json()["created"] is True
    assert [log.gallons_used_today for log in _logs(session)] == [12, 15]


def test_regenerations_upsert_and_finish(client, session):
    running = {"id": "r1", "start_time": "2026-12-12T16:00:02Z", "end_time": None}
    first = client.post(f"{URL}/regenerations", json={"events": [running]})
    assert first.json() == {"external_id": SERIAL, "inserted": 1, "updated": 0}

    done = {**running, "end_time": "2026-12-12T18:06:36Z"}
    second = client.post(f"{URL}/regenerations", json={"events": [done]})
    assert second.json()["updated"] == 1
    third = client.post(f"{URL}/regenerations", json={"events": [done]})
    assert (third.json()["inserted"], third.json()["updated"]) == (0, 0)

    row = session.exec(select(WaterSoftenerRegeneration)).one()
    assert row.duration_s == 2 * 3600 + 6 * 60 + 34


def test_alerts_upsert_by_id(client, session):
    alert = {
        "id": "a1",
        "timestamp": "2026-12-12T16:39:32Z",
        "type": "flow_monitor_alert",
        "level": "critical",
        "title": "Flow Monitor",
        "is_read": False,
    }
    assert client.post(f"{URL}/alerts", json={"alerts": [alert]}).json()["inserted"] == 1
    assert client.post(f"{URL}/alerts", json={"alerts": [alert]}).json()["inserted"] == 0
    read = client.post(f"{URL}/alerts", json={"alerts": [{**alert, "is_read": True}]})
    assert read.json()["updated"] == 1
    row = session.exec(select(WaterSoftenerAlert)).one()
    assert (row.type, row.is_read) == ("flow_monitor_alert", True)
