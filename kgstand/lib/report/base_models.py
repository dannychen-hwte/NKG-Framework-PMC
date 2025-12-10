"""Definitions and utilities for model base classes that e.g. define notion of 'schema version'."""
import logging
from typing import ClassVar, Optional

import semver
from pydantic import BaseModel, ConfigDict, Field, GetJsonSchemaHandler, field_validator
from pydantic.json_schema import JsonSchemaValue
from pydantic_core import CoreSchema

logger = logging.getLogger(__name__)


class FactoryStandBaseModel(BaseModel):
    """Base model containing configurations inherited by (almost) all Pydantic models in this repo.

    Configurations from this class will merge with those defined in subclasses. Additionally, provides some global
    configuration on how our models generate JSON Schema.

    Pydantic config common to all test report models:
        validate_assignment: True. Checks validity of instance after assignment of fields post-creation.
        extra: 'forbid'. Raises ValidationError if extra kwargs are specified during instantiation.
            NOTE: This accomplishes more than just validation, since for fields with multiple valid types, e.g.
            SRMeasurement, Pydantic needs a little help to deserialize JSON. Disallowing extra attributes gives Pydantic
            a much better idea about what a JSON blob could represent within the space of possible types, and helps
            avoid deserializing JSON into an incorrect type.
    """

    model_config = ConfigDict(
        validate_assignment=True,
        extra="forbid",
    )

    @classmethod
    def __get_pydantic_json_schema__(
        cls, core_schema: CoreSchema, handler: GetJsonSchemaHandler
    ) -> JsonSchemaValue:
        """Custom JSON Schema configuration applied to all subclasses.

        By default, field description in schema is the entire docstring, which is a bit verbose. This function replaces
        the description with the first line of the docstring instead.
        """
        if cls.__doc__ is None:
            return super().__get_pydantic_json_schema__(core_schema, handler)
        json_schema = handler(core_schema)
        json_schema = handler.resolve_ref_schema(json_schema)
        if json_schema["description"].strip() == cls.__doc__.strip():
            json_schema["description"] = cls.__doc__.partition("\n")[0]
        return json_schema


class VersionedModel(FactoryStandBaseModel):
    """Used in FactoryStand models that require versioning.

    Version is defined in two places: 'schema_version' top level attribute of generated JSON Schema, and
    'schema_version' field in model. The JSON Schema attribute is non-functional, but the model attribute will be
    validated against the SCHEMA_VERSION class var to ensure input data is comapatible with model.
    """

    SCHEMA_VERSION: ClassVar[str] = "0.0.0"

    @classmethod
    def __get_pydantic_json_schema__(
        cls, core_schema: CoreSchema, handler: GetJsonSchemaHandler
    ) -> JsonSchemaValue:
        """Adds cls.SCHEMA_VERSION to top level of JSON Schema as 'schema_version' attribute.

        This is mainly for informational purposes, and will not actually enforce version compatibility in an external
        JSON Schema validator. Internal validation is done below in the field validator for 'schema_version' field.
        """
        json_schema = super(VersionedModel, cls).__get_pydantic_json_schema__(core_schema, handler)
        json_schema["schema_version"] = cls.SCHEMA_VERSION
        return json_schema

    def __init__(self, **data):
        """Custom init to set schema version to self.SCHEMA_VERSION."""
        if data.get("schema_version") is None:
            data["schema_version"] = self.SCHEMA_VERSION
        super().__init__(**data)

    schema_version: Optional[str] = Field(
        default=None,
        frozen=True,
        description=(
            "Schema version of input data, to be checked against schema version of model validating data. If "
            "no value is given, the input data will be assumed to be from the schema version of the "
            "validating model."
        ),
    )

    @field_validator("schema_version", mode="after")
    @classmethod
    def validate_input_schema_version(cls, input_version: str):
        """Check that the data provided is compatible with the schema version of the class.

        Args:
            input_version (str): Input 'schema_version' field.

        Returns:
            str: cls.SCHEMA_VERSION. Passed version is overwritten.

        Raises:
            ValueError: Passed 'schema_version' is incompatible with SCHEMA_VERSION class var.
        """
        parsed_input_version = semver.Version.parse(input_version)
        parsed_class_version = semver.Version.parse(cls.SCHEMA_VERSION)
        if not parsed_input_version.is_compatible(parsed_class_version):
            raise ValueError(
                f"Specified version {input_version} is incompatible with class schema version "
                f"{cls.SCHEMA_VERSION}"
            )
        return cls.SCHEMA_VERSION
