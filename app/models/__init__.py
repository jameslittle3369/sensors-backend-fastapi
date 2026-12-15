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
from app.models.almanac import AlmanacDay
from app.models.anemometer import Anemometer, AnemometerLog
from app.models.aqsensor import AQLog, AQSensor
from app.models.camera import Camera
from app.models.energy import EnergyCircuit, EnergyCircuitLog
from app.models.hvac import HvacZone, HvacZoneLog
from app.models.ikea import IkeaDevice, IkeaDeviceLog
from app.models.photo_uvmeter import PhotoUvmeter, PhotoUvmeterLog
from app.models.propane import PropaneTank, PropaneTankLog, PropaneTankPacket
from app.models.raingauge import RainGauge, RainGaugeLog
from app.models.rtl433 import Rtl433Packet
from app.models.ring import RingDevice, RingDeviceLog
from app.models.spa import Spa, SpaLog
from app.models.thermohygrometer import ThermoHygrometer, ThermoHygrostatLog
from app.models.token import Token
from app.models.tstat import Thermometer, TstatLog
from app.models.user import User
from app.models.water_softener import (
    WaterSoftener,
    WaterSoftenerAlert,
    WaterSoftenerLog,
    WaterSoftenerPacket,
    WaterSoftenerRegeneration,
)
from app.models.waterheater import WaterHeater, WaterHeaterLog

__all__ = [
    "AQLog",
    "AQSensor",
    "AlarmCidEvent",
    "AlarmKeypadLog",
    "AlarmPartition",
    "AlarmPartitionLog",
    "AlarmTpiMessage",
    "AlarmTroubleLog",
    "AlarmZone",
    "AlarmZoneLog",
    "AlmanacDay",
    "Anemometer",
    "AnemometerLog",
    "Camera",
    "EnergyCircuit",
    "EnergyCircuitLog",
    "HvacZone",
    "HvacZoneLog",
    "IkeaDevice",
    "IkeaDeviceLog",
    "PhotoUvmeter",
    "PhotoUvmeterLog",
    "PropaneTank",
    "PropaneTankLog",
    "PropaneTankPacket",
    "RainGauge",
    "RainGaugeLog",
    "RingDevice",
    "RingDeviceLog",
    "Rtl433Packet",
    "Spa",
    "SpaLog",
    "ThermoHygrometer",
    "ThermoHygrostatLog",
    "Thermometer",
    "Token",
    "TstatLog",
    "User",
    "WaterHeater",
    "WaterSoftener",
    "WaterSoftenerAlert",
    "WaterSoftenerLog",
    "WaterSoftenerPacket",
    "WaterSoftenerRegeneration",
    "WaterHeaterLog",
]
