from fastapi import FastAPI

from app.core.errors import ApiFieldError, api_field_error_handler
from app.routers import (
    alarm,
    almanac,
    anemometer,
    aqsensors,
    cameras,
    energy,
    hvac,
    ikea,
    login,
    photo_uvmeter,
    raingauge,
    register,
    ring,
    rtl433,
    spa,
    stats,
    thermohygrometers,
    thermometers,
    tstats,
    users,
    propane,
    water_softener,
    waterheater,
)

app = FastAPI(title="sensors-backend-fastapi")

app.add_exception_handler(ApiFieldError, api_field_error_handler)

# Mounted under /v1, matching Django's root-mount (no /api/ prefix), so
# existing mobile clients' hardcoded base URLs keep working unchanged.
app.include_router(login.router, prefix="/v1")
app.include_router(register.router, prefix="/v1")
app.include_router(users.router, prefix="/v1")
app.include_router(aqsensors.router, prefix="/v1")
app.include_router(cameras.router, prefix="/v1")
app.include_router(thermometers.router, prefix="/v1")
app.include_router(thermohygrometers.router, prefix="/v1")
app.include_router(tstats.router, prefix="/v1")
app.include_router(stats.router, prefix="/v1")
app.include_router(energy.router, prefix="/v1")
app.include_router(ikea.router, prefix="/v1")
app.include_router(ring.router, prefix="/v1")
app.include_router(hvac.router, prefix="/v1")
app.include_router(anemometer.router, prefix="/v1")
app.include_router(photo_uvmeter.router, prefix="/v1")
app.include_router(raingauge.router, prefix="/v1")
app.include_router(spa.router, prefix="/v1")
app.include_router(alarm.router, prefix="/v1")
app.include_router(almanac.router, prefix="/v1")
app.include_router(rtl433.router, prefix="/v1")
app.include_router(propane.router, prefix="/v1")
app.include_router(water_softener.router, prefix="/v1")
app.include_router(waterheater.router, prefix="/v1")
