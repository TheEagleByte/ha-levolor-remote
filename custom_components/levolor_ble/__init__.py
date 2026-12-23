"""The Levolor BLE Blinds integration."""

from __future__ import annotations

import asyncio
import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr

from .const import (
    CONF_ADDRESS,
    CONF_CHANNEL,
    CONF_REMOTE_CODE,
    DOMAIN,
    LEGACY_REMOTE_CODE,
)
from .coordinator import LevolorBLECoordinator

_LOGGER = logging.getLogger(__name__)

PLATFORMS: list[Platform] = [Platform.COVER]

DATA_LOCKS = f"{DOMAIN}_locks"


async def async_migrate_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Migrate version 1 entries (one blind per remote) to version 2."""
    if entry.version > 2:
        return False
    if entry.version == 1:
        address = entry.data[CONF_ADDRESS]
        key = f"{address}_{entry.data[CONF_CHANNEL]}"

        # Keep the existing device (name, area) under its new per-channel id
        registry = dr.async_get(hass)
        device = registry.async_get_device(identifiers={(DOMAIN, address)})
        if (
            device is not None
            and entry.entry_id in device.config_entries
            and registry.async_get_device(identifiers={(DOMAIN, key)}) is None
        ):
            registry.async_update_device(device.id, new_identifiers={(DOMAIN, key)})

        hass.config_entries.async_update_entry(
            entry,
            data={CONF_REMOTE_CODE: LEGACY_REMOTE_CODE, **entry.data},
            unique_id=key,
            version=2,
        )
    return True


async def _async_reload_entry(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Reload an entry after its data changes."""
    await hass.config_entries.async_reload(entry.entry_id)


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up Levolor BLE Blinds from a config entry."""
    address = entry.data[CONF_ADDRESS]

    lock = hass.data.setdefault(DATA_LOCKS, {}).setdefault(address, asyncio.Lock())
    coordinator = LevolorBLECoordinator(
        hass, address, entry.data[CONF_REMOTE_CODE], lock
    )

    hass.data.setdefault(DOMAIN, {})
    hass.data[DOMAIN][entry.entry_id] = coordinator

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)

    entry.async_on_unload(entry.add_update_listener(_async_reload_entry))
    _LOGGER.info("Levolor BLE integration set up for %s", address)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload a config entry."""
    if unload_ok := await hass.config_entries.async_unload_platforms(entry, PLATFORMS):
        hass.data[DOMAIN].pop(entry.entry_id)
        _LOGGER.info("Levolor BLE integration unloaded")

    return unload_ok
