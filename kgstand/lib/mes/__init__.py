"""MES base interface implementation."""

from enum import Enum
from logging import Logger
from typing import Optional, Union

from .exceptions import MESConfigException
from .nkg import NKG  # noqa: F401


class SupportedMESSystems(Enum):
    """Supported MES systems."""

    NKG = "nkg"


MES_System = Union[NKG]


def load_mes_from_config(mes_configuration: dict, logr: Optional[Logger] = None) -> MES_System:
    """Loads the MES configuration settings from the config file and initiate the corresponding MES system class.

    Note: This call includes logic to validate the config for each MES system.
        self._handle_load_config_file() method within the TaskSequence class would call
        self._load_mes which will invoke this method. That way configuration file MES system
        declaration check will occur during the initialization of the executor process.

    Args:
        mes_configuration (dict): MES configuration. Configuration dictionary might be different for
            each MES system interface. However, there is common keys that all the MES systems
            need to use.

            "mes_system":
            {
                "type": "flexrest",
                "base_url": "http://10.10.50.10/websocket/api"
            }

            Supported MES Types: [flexrest, flexsoap, chargepoint, celestica, nkg, mt]
        logr (Optional[Logger]): task sequence logger object to pass for logging

    Returns:
        Union[NKG]: Returns the active MES system class dynamically
        created from the dictionary retrieved from the configuration file

    Raises:
        MESConfigException: If the mes system dictionary within configuration file has not been defined as expected.
    """
    if isinstance(mes_configuration, dict):
        mes_cfg_type = mes_configuration.get("type", "").strip()
        mes_cfg_base_url = mes_configuration.get("base_url", "").strip()
    else:
        raise MESConfigException(
            "Make sure the provided MES configuration is in dictionary format"
            "with the 'type' and 'base_url' keys defined."
        )

    if not mes_cfg_type:
        raise MESConfigException("No 'type' information been provided in 'mes_system' configuration.")
    if not mes_cfg_base_url:
        raise MESConfigException("No 'base_url' information been provided in 'mes_system' configuration.")

    try:
        mes_type = SupportedMESSystems(mes_cfg_type)
    except ValueError as ex:
        raise MESConfigException(f"Invalid board type within mes_system - {mes_cfg_type}") from ex

    mes_type = SupportedMESSystems(mes_cfg_type)

    expected_mes_systems = {
        SupportedMESSystems.NKG: NKG.from_station_config
    }

    if (mes_constructor := expected_mes_systems.get(mes_type, None)) is None:
        raise MESConfigException(
            "'type' value in MES config dictionary is not recognized.\nFound: "
            f"{mes_cfg_type}\nExpected one of the types listed: {expected_mes_systems.keys()}"
        )
    return mes_constructor(mes_configuration, logr)
