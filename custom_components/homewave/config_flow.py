"""Adding Homewave: found on the network by itself, or by its address."""

from __future__ import annotations

import re
from typing import Any

import voluptuous as vol
from homeassistant.config_entries import ConfigEntry, ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.const import CONF_HOST, CONF_PIN, CONF_PORT
from homeassistant.core import callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import TextSelector, TextSelectorConfig, TextSelectorType
from homeassistant.helpers.service_info.zeroconf import ZeroconfServiceInfo

from .api import HomewaveApi, HomewaveError, HomewaveLocked
from .const import DEFAULT_PORT, DOMAIN


class HomewaveOptions(OptionsFlow):
    """The PIN, for a Homewave that has one."""

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            pin = (user_input.get(CONF_PIN) or "").strip()
            if pin and not re.fullmatch(r"[0-9]{4}", pin):
                errors["base"] = "bad_pin"
            elif pin:
                errors = await self._try(pin)
            if not errors:
                return self.async_create_entry(data={CONF_PIN: pin})
        field = TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD))
        return self.async_show_form(step_id="init", data_schema=vol.Schema({vol.Optional(CONF_PIN): field}), errors=errors)

    async def _try(self, pin: str) -> dict[str, str]:
        """Ask Homewave: a wrong PIN that is saved would use up the tries it allows."""
        d = self.config_entry.data
        try:
            await HomewaveApi(async_get_clientsession(self.hass), d[CONF_HOST], d[CONF_PORT], pin).check_pin()
        except HomewaveLocked as e:
            return {"base": "wrong_pin" if str(e) == "Wrong PIN" else "wait"}
        except HomewaveError:
            return {"base": "cannot_connect"}
        return {}


class HomewaveConfigFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> HomewaveOptions:
        return HomewaveOptions()

    def __init__(self) -> None:
        self._host: str | None = None
        self._port: int = DEFAULT_PORT
        self._name = "Homewave"

    async def _check(self, host: str, port: int) -> bool:
        try:
            await HomewaveApi(async_get_clientsession(self.hass), host, port).state()
        except HomewaveError:
            return False
        return True

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            host, port = user_input[CONF_HOST].strip(), int(user_input[CONF_PORT])
            await self.async_set_unique_id(f"{host}:{port}")
            self._abort_if_unique_id_configured()
            if await self._check(host, port):
                return self.async_create_entry(title="Homewave", data={CONF_HOST: host, CONF_PORT: port})
            errors["base"] = "cannot_connect"
        schema = vol.Schema({vol.Required(CONF_HOST): str, vol.Required(CONF_PORT, default=DEFAULT_PORT): int})
        return self.async_show_form(step_id="user", data_schema=schema, errors=errors)

    async def async_step_zeroconf(self, discovery_info: ZeroconfServiceInfo) -> ConfigFlowResult:
        self._host, self._port = str(discovery_info.ip_address), int(discovery_info.port or DEFAULT_PORT)
        self._name = discovery_info.name.split("._homewave", 1)[0] or "Homewave"
        await self.async_set_unique_id(f"{self._host}:{self._port}")
        self._abort_if_unique_id_configured(updates={CONF_HOST: self._host, CONF_PORT: self._port})
        if not await self._check(self._host, self._port):
            return self.async_abort(reason="cannot_connect")
        self.context["title_placeholders"] = {"name": self._name}
        return await self.async_step_confirm()

    async def async_step_confirm(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            return self.async_create_entry(title="Homewave", data={CONF_HOST: self._host, CONF_PORT: self._port})
        return self.async_show_form(step_id="confirm", description_placeholders={"name": self._name})
