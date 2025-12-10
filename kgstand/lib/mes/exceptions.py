from kgstand.exceptoins.exceptions import FactoryStandBaseException


class MESBaseException(FactoryStandBaseException):
    pass


class MESConfigException(MESBaseException):
    pass


class MESError(MESBaseException):
    pass


class MESValidationError(MESBaseException):
    pass
