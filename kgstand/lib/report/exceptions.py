"""Base exception for FactoryStand Reporting."""


class ReportingBaseException(Exception):
    """All custom FactoryStand Reporting exceptions must inherit this."""


class ReportingClientException(ReportingBaseException):
    """Raised in case of reporting client error.

    Spooler will interpret this exception to mean that the action raising it SHOULD NOT be retried, as there is an issue
    on our side that needs to be resolved.
    """


class ReportingServerException(ReportingBaseException):
    """Raised in case of server error.

    Spooler will interpret this exception to mean that the action raising it MAY be retried, as the action failed on the
    database side.
    """
