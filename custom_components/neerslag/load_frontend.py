from homeassistant.core import HomeAssistant
from homeassistant.components.http import StaticPathConfig
from homeassistant.components.lovelace.const import (
    CONF_RESOURCE_TYPE_WS,
    LOVELACE_DATA,
    MODE_STORAGE,
)
from homeassistant.const import CONF_URL
from aiohttp import web
import logging
import os
from .const import FRONTEND_SCRIPT_URL
import time

_LOGGER = logging.getLogger(__name__)


async def setup_view(hass: HomeAssistant):
    dir_path = os.path.dirname(os.path.realpath(__file__))
    path_to_file = os.path.join(
        dir_path,
        "home-assistant-neerslag-card",
        "neerslag-card.js",
    )

    should_cache = False

    _LOGGER.debug(
        "Neerslag frontend: registering static path %s -> %s",
        FRONTEND_SCRIPT_URL,
        path_to_file,
    )

    await hass.http.async_register_static_paths(
        [
            StaticPathConfig(
                FRONTEND_SCRIPT_URL,
                path_to_file,
                should_cache,
            )
        ]
    )

    await async_register_lovelace_resource(hass)


async def async_register_lovelace_resource(hass: HomeAssistant) -> None:
    """Register the card as a Lovelace resource, if it is not already.

    The card must not be added with add_extra_js_url(): that loads it during
    frontend bootstrap, concurrently with Home Assistant's own app.*.js. The
    frontend replaces window.customElements with a scoped custom element
    registry, so a card that registers before the replacement lands in the
    native registry and stays invisible to Lovelace, which then renders
    "Custom element doesn't exist: neerslag-card". Lovelace resources are
    loaded after bootstrap and are not subject to that race.
    """
    lovelace_data = hass.data.get(LOVELACE_DATA)

    if lovelace_data is None:
        _LOGGER.warning(
            "Neerslag frontend: Lovelace is not set up, cannot register %s. "
            "Add it manually under Settings > Dashboards > Resources",
            FRONTEND_SCRIPT_URL,
        )
        return

    if lovelace_data.resource_mode != MODE_STORAGE:
        _LOGGER.warning(
            "Neerslag frontend: Lovelace resources are managed in YAML, so %s "
            "cannot be registered automatically. Add it to the lovelace "
            "resources section of your configuration as a module",
            FRONTEND_SCRIPT_URL,
        )
        return

    resources = lovelace_data.resources

    # async_items() reflects storage only once the collection has been loaded,
    # and async_get_info() is the public call that guarantees that. Without it
    # an unloaded collection looks empty and a duplicate would be created.
    await resources.async_get_info()

    for resource in resources.async_items():
        if resource.get(CONF_URL, "").startswith(FRONTEND_SCRIPT_URL):
            _LOGGER.debug(
                "Neerslag frontend: %s is already registered as a Lovelace "
                "resource, nothing to do",
                FRONTEND_SCRIPT_URL,
            )
            return

    await resources.async_create_item(
        {
            CONF_RESOURCE_TYPE_WS: "module",
            CONF_URL: FRONTEND_SCRIPT_URL,
        }
    )

    _LOGGER.debug(
        "Neerslag frontend: registered %s as a Lovelace resource",
        FRONTEND_SCRIPT_URL,
    )
