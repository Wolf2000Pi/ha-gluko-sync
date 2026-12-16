"""Config Flow fuer ha-gluko-sync."""
from __future__ import annotations

from typing import Any

import voluptuous as vol
from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.helpers import selector
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import NightscoutAuthError, NightscoutConnectionError, nightscout_get
from .const import (
    CONF_AUTH,
    CONF_HIGH,
    CONF_LOG_ENABLED,
    CONF_LOG_PATH,
    CONF_LOW,
    CONF_NOTIFY_ENTITY,
    CONF_SENSORS,
    CONF_URL,
    CONF_VERY_HIGH,
    CONF_VERY_LOW,
    DEFAULT_HIGH,
    DEFAULT_LOG_PATH,
    DEFAULT_LOW,
    DEFAULT_VERY_HIGH,
    DEFAULT_VERY_LOW,
    DOMAIN,
    OPTIONAL_LOOP_SENSORS,
)


class GlukoSyncConfigFlow(ConfigFlow, domain=DOMAIN):
    """Einrichtung ueber die UI."""

    VERSION = 1

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}

        if user_input is not None:
            url = user_input[CONF_URL].rstrip("/")
            user_input[CONF_URL] = url
            if user_input[CONF_VERY_LOW] >= user_input[CONF_LOW] or user_input[CONF_LOW] >= user_input[CONF_HIGH] or user_input[CONF_HIGH] >= user_input[CONF_VERY_HIGH]:
                errors["base"] = "invalid_thresholds"
            else:
                try:
                    await nightscout_get(
                        async_get_clientsession(self.hass),
                        url,
                        user_input.get(CONF_AUTH, ""),
                        "/api/v1/entries/sgv.json",
                        {"count": 1},
                    )
                except NightscoutAuthError:
                    errors["base"] = "invalid_auth"
                except NightscoutConnectionError:
                    errors["base"] = "cannot_connect"
                else:
                    await self.async_set_unique_id(url)
                    self._abort_if_unique_id_configured()
                    return self.async_create_entry(title="ha-gluko-sync", data=user_input)

        schema = vol.Schema(
            {
                vol.Required(CONF_URL, default=(user_input or {}).get(CONF_URL, "http://")): str,
                vol.Optional(CONF_AUTH, default=""): str,
                vol.Optional(CONF_NOTIFY_ENTITY): selector.EntitySelector(
                    selector.EntitySelectorConfig(domain="sensor")
                ),
                vol.Optional(CONF_SENSORS, default=OPTIONAL_LOOP_SENSORS): selector.SelectSelector(
                    selector.SelectSelectorConfig(
                        options=[
                            selector.SelectOptionDict(value="iob", label="Insulin an Bord (IOB)"),
                            selector.SelectOptionDict(value="cob", label="Kohlenhydrate an Bord (COB)"),
                            selector.SelectOptionDict(value="battery", label="Uploader-Akku"),
                        ],
                        multiple=True,
                        mode=selector.SelectSelectorMode.LIST,
                    )
                ),
                vol.Optional(CONF_LOG_ENABLED, default=False): selector.BooleanSelector(),
                vol.Optional(CONF_LOG_PATH, default=DEFAULT_LOG_PATH): str,
                vol.Required(CONF_VERY_LOW, default=DEFAULT_VERY_LOW): vol.Coerce(int),
                vol.Required(CONF_LOW, default=DEFAULT_LOW): vol.Coerce(int),
                vol.Required(CONF_HIGH, default=DEFAULT_HIGH): vol.Coerce(int),
                vol.Required(CONF_VERY_HIGH, default=DEFAULT_VERY_HIGH): vol.Coerce(int),
            }
        )
        return self.async_show_form(step_id="user", data_schema=schema, errors=errors)
