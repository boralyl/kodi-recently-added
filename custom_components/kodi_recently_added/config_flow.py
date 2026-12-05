import logging
from typing import Any, Dict, Optional

import voluptuous as vol
from homeassistant import config_entries
from homeassistant.components.kodi.const import DOMAIN as KODI_DOMAIN
from homeassistant.core import callback

from .const import CONF_HIDE_WATCHED, CONF_KODI_INSTANCE, DOMAIN

_LOGGER = logging.getLogger(__name__)
OPTIONS_SCHEMA = vol.Schema({vol.Optional(CONF_HIDE_WATCHED, default=False): bool})


class KodiRecentlyAddedConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Kodi Recently Added config flow."""

    async def async_step_user(self, user_input: Optional[Dict[str, Any]] = None):
        """Handle a flow initialized via the user interface."""
        return await self._async_select_kodi_instance("user", user_input)

    async def async_step_reconfigure(
        self, user_input: Optional[Dict[str, Any]] = None
    ):
        """Let the user pick a different Kodi instance, e.g. after Kodi was re-added."""
        return await self._async_select_kodi_instance("reconfigure", user_input)

    async def _async_select_kodi_instance(
        self, step_id: str, user_input: Optional[Dict[str, Any]]
    ):
        """Show and handle the form for selecting a Kodi instance."""
        # Find all configured kodi instances to allow the user to select one.
        kodi_instances: Dict[str, str] = {
            entry.entry_id: entry.title
            for entry in self.hass.config_entries.async_entries(KODI_DOMAIN)
            if entry.source != "ignore"
        }
        data_schema = vol.Schema(
            {vol.Required(CONF_KODI_INSTANCE): vol.In(list(kodi_instances.values()))}
        )

        errors = {}
        if not kodi_instances:
            errors["base"] = "kodi_not_configured"

        if user_input is not None:
            config_entry_id: Optional[str] = None
            for entry_id, title in kodi_instances.items():
                if title == user_input[CONF_KODI_INSTANCE]:
                    config_entry_id = entry_id
                    break
            if config_entry_id is None:
                errors["base"] = "kodi_not_configured"

            if not errors:
                data = {"kodi_entry_id": config_entry_id}
                if step_id == "reconfigure":
                    return self.async_update_reload_and_abort(
                        self._get_reconfigure_entry(), data=data
                    )
                return self.async_create_entry(title="Kodi Recently Added", data=data)

        return self.async_show_form(
            step_id=step_id,
            data_schema=data_schema,
            errors=errors,
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry):
        """Get the options flow for this handler."""
        return OptionsFlowHandler()


class OptionsFlowHandler(config_entries.OptionsFlow):
    """Handles options flow for the component."""

    async def async_step_init(self, user_input=None):
        """Manage the options."""
        if user_input is not None:
            return self.async_create_entry(title="", data=user_input)

        hide_watched = self.config_entry.options.get(CONF_HIDE_WATCHED, False)
        options_schema = vol.Schema(
            {vol.Optional(CONF_HIDE_WATCHED, default=hide_watched): bool}
        )
        return self.async_show_form(
            step_id="init",
            data_schema=options_schema,
        )
