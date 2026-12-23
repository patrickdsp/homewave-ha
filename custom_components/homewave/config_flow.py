"""Adding Homewave: found on the network by itself, or by its address."""

from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any

import voluptuous as vol
from homeassistant.config_entries import SOURCE_REAUTH, ConfigEntry, ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.const import CONF_HOST, CONF_PASSWORD, CONF_PIN, CONF_PORT
from homeassistant.core import callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import TextSelector, TextSelectorConfig, TextSelectorType
from homeassistant.helpers.service_info.zeroconf import ZeroconfServiceInfo

from .api import HomewaveApi, HomewaveError, HomewaveLocked, HomewaveSignin
from .const import DEFAULT_PORT, DOMAIN

HIDDEN = TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD))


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
        return self.async_show_form(step_id="init", data_schema=vol.Schema({vol.Optional(CONF_PIN): HIDDEN}), errors=errors)

    async def _try(self, pin: str) -> dict[str, str]:
        """Ask Homewave: a wrong PIN that is saved would use up the tries it allows."""
        d = self.config_entry.data
        try:
            await HomewaveApi(async_get_clientsession(self.hass), d[CONF_HOST], d[CONF_PORT], pin, d.get(CONF_PASSWORD, "")).check_pin()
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

    async def _check(self, password: str = "") -> str:
        """Ask Homewave: '' when it lets Home Assistant in, else what is wrong."""
        try:
            await HomewaveApi(async_get_clientsession(self.hass), self._host, self._port, password=password).state()
        except HomewaveSignin:
            return "wrong_password"
        except HomewaveError as e:
            return "wait" if str(e).startswith("Too many") else "cannot_connect"
        return ""

    def _add(self, **more: str) -> ConfigFlowResult:
        return self.async_create_entry(title="Homewave", data={CONF_HOST: self._host, CONF_PORT: self._port, **more})

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            self._host, self._port = user_input[CONF_HOST].strip(), int(user_input[CONF_PORT])
            await self.async_set_unique_id(f"{self._host}:{self._port}")
            self._abort_if_unique_id_configured()
            if not (why := await self._check()):
                return self._add()
            if why == "wrong_password":
                return await self.async_step_password()
            errors["base"] = why
        schema = vol.Schema({vol.Required(CONF_HOST): str, vol.Required(CONF_PORT, default=DEFAULT_PORT): int})
        return self.async_show_form(step_id="user", data_schema=schema, errors=errors)

    async def async_step_zeroconf(self, discovery_info: ZeroconfServiceInfo) -> ConfigFlowResult:
        self._host, self._port = str(discovery_info.ip_address), int(discovery_info.port or DEFAULT_PORT)
        self._name = discovery_info.name.split("._homewave", 1)[0] or "Homewave"
        await self.async_set_unique_id(f"{self._host}:{self._port}")
        self._abort_if_unique_id_configured(updates={CONF_HOST: self._host, CONF_PORT: self._port})
        if await self._check() == "cannot_connect":
            return self.async_abort(reason="cannot_connect")
        self.context["title_placeholders"] = {"name": self._name}
        return await self.async_step_confirm()

    async def async_step_confirm(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            return await self.async_step_password() if await self._check() else self._add()
        return self.async_show_form(step_id="confirm", description_placeholders={"name": self._name})

    async def async_step_password(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """The password, for a Homewave that has one."""
        errors: dict[str, str] = {}
        if user_input is not None:
            password = user_input.get(CONF_PASSWORD) or ""
            if not (why := await self._check(password)):
                return self._signed_in(password) if self.source == SOURCE_REAUTH else self._add(**{CONF_PASSWORD: password})
            errors["base"] = why
        return self.async_show_form(step_id="password", data_schema=vol.Schema({vol.Optional(CONF_PASSWORD): HIDDEN}), errors=errors)

    async def async_step_reauth(self, entry_data: Mapping[str, Any]) -> ConfigFlowResult:
        """Homewave has got a password, or another one."""
        self._host, self._port = entry_data[CONF_HOST], entry_data[CONF_PORT]
        return await self.async_step_password()

    def _signed_in(self, password: str) -> ConfigFlowResult:
        entry, entries = self._get_reauth_entry(), self.hass.config_entries
        changed = entries.async_update_entry(entry, data={**entry.data, CONF_PASSWORD: password})
        if not (changed and entry.update_listeners):  # else it starts again by itself, see _reload
            entries.async_schedule_reload(entry.entry_id)
        return self.async_abort(reason="reauth_successful")
