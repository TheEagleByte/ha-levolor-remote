"""Config flow for Levolor BLE Blinds integration."""

from __future__ import annotations

import logging
from typing import Any

import voluptuous as vol
from homeassistant.components.bluetooth import (
    BluetoothServiceInfoBleak,
    async_discovered_service_info,
)
from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlow,
)
from homeassistant.const import CONF_ADDRESS
from homeassistant.core import callback

from .const import (
    CONF_BLIND_NAME,
    CONF_CHANNEL,
    CONF_REMOTE_CODE,
    DOMAIN,
    LEVOLOR_DEVICE_NAME,
    normalize_remote_code,
)

_LOGGER = logging.getLogger(__name__)


class LevolorBLEConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Levolor BLE Blinds (one entry per blind)."""

    VERSION = 2

    def __init__(self) -> None:
        """Initialize the config flow."""
        self._address: str | None = None
        self._name = "Levolor"

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        """Allow the remote code to be changed later."""
        return LevolorBLEOptionsFlow()

    def _entries_for(self, address: str) -> list[ConfigEntry]:
        """Return the configured blinds that use this remote."""
        return [
            entry
            for entry in self._async_current_entries()
            if entry.data.get(CONF_ADDRESS) == address
        ]

    async def async_step_bluetooth(
        self, discovery_info: BluetoothServiceInfoBleak
    ) -> ConfigFlowResult:
        """Handle the Bluetooth discovery step."""
        _LOGGER.debug("Discovered Levolor device: %s", discovery_info.address)
        await self.async_set_unique_id(discovery_info.address)
        # Only offer discovery for remotes with no blinds configured yet
        if self._entries_for(discovery_info.address):
            return self.async_abort(reason="already_configured")

        self._address = discovery_info.address
        self._name = discovery_info.name or "Levolor"
        self.context["title_placeholders"] = {"name": self._name}

        return await self.async_step_bluetooth_confirm()

    async def async_step_bluetooth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Confirm Bluetooth discovery and configure the first blind."""
        return await self._async_blind_form("bluetooth_confirm", user_input)

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Handle the user-initiated flow."""
        if user_input is not None:
            self._address = user_input[CONF_ADDRESS]
            return await self.async_step_configure()

        # Remotes seen now, plus configured ones (which may not be advertising)
        options = {
            entry.data[CONF_ADDRESS]: f"Configured remote ({entry.data[CONF_ADDRESS]})"
            for entry in self._async_current_entries()
        }
        for discovery in async_discovered_service_info(self.hass, connectable=True):
            if discovery.name and LEVOLOR_DEVICE_NAME in discovery.name:
                options[discovery.address] = f"{discovery.name} ({discovery.address})"

        if not options:
            return self.async_abort(reason="no_devices_found")

        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema({vol.Required(CONF_ADDRESS): vol.In(options)}),
        )

    async def async_step_configure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Configure name, channel and remote code for a blind."""
        return await self._async_blind_form("configure", user_input)

    async def _async_blind_form(
        self, step_id: str, user_input: dict[str, Any] | None
    ) -> ConfigFlowResult:
        """Show and process the blind form."""
        assert self._address is not None
        errors: dict[str, str] = {}
        existing = self._entries_for(self._address)

        if user_input is not None:
            try:
                code = normalize_remote_code(user_input[CONF_REMOTE_CODE])
            except ValueError:
                errors[CONF_REMOTE_CODE] = "invalid_remote_code"
            else:
                channel = user_input[CONF_CHANNEL]
                await self.async_set_unique_id(f"{self._address}_{channel}")
                self._abort_if_unique_id_configured()
                # One code per remote: keep the other blinds in step
                for entry in existing:
                    if entry.data.get(CONF_REMOTE_CODE) != code:
                        self.hass.config_entries.async_update_entry(
                            entry, data={**entry.data, CONF_REMOTE_CODE: code}
                        )
                return self.async_create_entry(
                    title=user_input[CONF_BLIND_NAME],
                    data={
                        CONF_ADDRESS: self._address,
                        CONF_CHANNEL: channel,
                        CONF_BLIND_NAME: user_input[CONF_BLIND_NAME],
                        CONF_REMOTE_CODE: code,
                    },
                )

        used = {entry.data[CONF_CHANNEL] for entry in existing}
        free = [channel for channel in range(1, 7) if channel not in used]
        if not free:
            return self.async_abort(reason="already_configured")

        known_code = existing[0].data.get(CONF_REMOTE_CODE) if existing else None
        code_key = (
            vol.Required(CONF_REMOTE_CODE, default=known_code)
            if known_code
            else vol.Required(CONF_REMOTE_CODE)
        )
        schema = vol.Schema(
            {
                vol.Required(CONF_BLIND_NAME, default="Levolor Blind"): str,
                vol.Required(CONF_CHANNEL, default=free[0]): vol.In(
                    {channel: f"Channel {channel}" for channel in free}
                ),
                code_key: str,
            }
        )
        if user_input is not None:
            schema = self.add_suggested_values_to_schema(schema, user_input)

        return self.async_show_form(
            step_id=step_id,
            data_schema=schema,
            errors=errors,
            description_placeholders={"name": self._name, "address": self._address},
        )


class LevolorBLEOptionsFlow(OptionsFlow):
    """Change the remote code for every blind on a remote."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Edit the remote code."""
        errors: dict[str, str] = {}
        address = self.config_entry.data[CONF_ADDRESS]

        if user_input is not None:
            try:
                code = normalize_remote_code(user_input[CONF_REMOTE_CODE])
            except ValueError:
                errors[CONF_REMOTE_CODE] = "invalid_remote_code"
            else:
                for entry in self.hass.config_entries.async_entries(DOMAIN):
                    if entry.data.get(CONF_ADDRESS) == address:
                        self.hass.config_entries.async_update_entry(
                            entry, data={**entry.data, CONF_REMOTE_CODE: code}
                        )
                return self.async_create_entry(data={})

        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema(
                {
                    vol.Required(
                        CONF_REMOTE_CODE,
                        default=self.config_entry.data.get(CONF_REMOTE_CODE, ""),
                    ): str
                }
            ),
            errors=errors,
        )
