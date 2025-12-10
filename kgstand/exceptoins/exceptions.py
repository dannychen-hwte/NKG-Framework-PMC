"""All kind of exceptions base on FactoryStandBaseException."""
from kgstand.base_exception import FactoryStandBaseException


class SequenceExecutorError(FactoryStandBaseException):
    """All custom Sequence Executor Exceptions must inherit this."""

    pass


class CommonMethodsExecutionError(SequenceExecutorError):
    """Raised in the event of exception catch within the common task helper methods used in TaskSequence."""

    pass


class TaskExecutionFailure(SequenceExecutorError):
    """Raised in the event of a task failure."""

    pass


class BarcodeScannerParseError(SequenceExecutorError):
    """Raised if unexpected SN, PN barcode format is being scanned."""

    pass


class StationConfigurationError(SequenceExecutorError):
    """Raised if unexpected HW or configuration file selection is made."""

    pass
