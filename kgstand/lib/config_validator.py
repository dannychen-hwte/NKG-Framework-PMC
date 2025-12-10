"""Factorystand configuration validation module."""

import json
from enum import IntEnum
from logging import getLogger
from os.path import abspath, dirname

from jsonschema import validate
from jsonschema.exceptions import SchemaError, ValidationError
from jsonschema.validators import RefResolver

from kgstand import schema
from kgstand.base_exception import FactoryStandBaseException

LOGGER = getLogger(__name__)


class ConfigType(IntEnum):
    """A simple class to hold all currently supported schemas.

    This will be used as a simple lookup into the ConfigValidator's internal lookup table which maps
    to the real schema files.
    """

    REPORT_SCHEMA = 0
    LIMITS_SCHEMA = 1
    SEQUENCES_SCHEMA = 2


class ConfigValidatorException(FactoryStandBaseException):
    """Exception class for all things ConfigValidator related."""

    pass


class ConfigValidator:
    """This class is for validating different FactoryStand supported JSON config files using Json Schema files.

    Args:
        config (ConfigType): The config file which you want to validate schema.

    Raises:
        ConfigValidatorException: On error.
    """

    def __init__(self, config: ConfigType):  # noqa: D107
        self.schema_lookup = {
            ConfigType.REPORT_SCHEMA: "reporting.jsonschema.json",
            ConfigType.LIMITS_SCHEMA: "limits.jsonschema.json",
            ConfigType.SEQUENCES_SCHEMA: "sequences-config.jsonschema.json",
        }
        self.schema_base_path = abspath(dirname(schema.__file__))
        self.schema_file = f"{self.schema_base_path}/{self.schema_lookup[config]}"
        self.schema_json_obj = None
        self.resolver: RefResolver = None

        try:
            with open(self.schema_file) as fd:
                self.schema_json_obj = json.load(fd)

            self.resolver = RefResolver(base_uri=self.schema_base_path, referrer=self.schema_json_obj)
        except (json.JSONDecodeError, SchemaError) as e:
            raise ConfigValidatorException from e

    def validate(self, user_data: dict):
        """This will valid the json data of a config file for the configued schema file.

        Args:
            user_data (dict): This is the json dict that was created from using json to load the file.

        Raises:
            ConfigValidatorException: On error.
        """
        try:
            validate(user_data, self.schema_json_obj, resolver=self.resolver)
        except (SchemaError, ValidationError) as e:
            raise ConfigValidatorException from e
