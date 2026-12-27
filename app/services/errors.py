"""Errors raised by the service layer. Messages are shown to the user."""


class ServiceError(Exception):
    pass


class ValidationError(ServiceError):
    pass


class BusinessRuleError(ServiceError):
    pass


class PermissionDenied(ServiceError):
    pass


class NotFound(ServiceError):
    pass
