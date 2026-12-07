"""Django-friendly validators.

Usage::

    from fatoorah.django_validators import vat_number_validator

    class Company(models.Model):
        vat_number = models.CharField(max_length=15, validators=[vat_number_validator])
"""

from __future__ import annotations

from django.core.exceptions import ValidationError
from django.utils.deconstruct import deconstructible

from . import validators


@deconstructible
class _Wrapped:
    def __init__(self, func_name: str, code: str):
        self.func_name = func_name
        self.code = code

    def __call__(self, value):
        try:
            getattr(validators, self.func_name)(value)
        except ValueError as exc:
            raise ValidationError(str(exc), code=self.code) from exc

    def __eq__(self, other):
        return isinstance(other, _Wrapped) and other.func_name == self.func_name


vat_number_validator = _Wrapped("validate_vat_number", "invalid_vat_number")
crn_validator = _Wrapped("validate_crn", "invalid_crn")
