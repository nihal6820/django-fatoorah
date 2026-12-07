import pytest
from django.core.exceptions import ValidationError
from django.template import Context, Template

from fatoorah.django_validators import crn_validator, vat_number_validator


def test_template_tag(invoice):
    html = Template("{% load fatoorah %}{% zatca_qr invoice size=120 %}").render(
        Context({"invoice": invoice})
    )
    assert html.startswith('<img src="data:image/svg+xml;base64,')
    assert 'width="120"' in html


def test_template_filters(invoice):
    out = Template("{% load fatoorah %}{{ invoice|zatca_qr_text }}").render(
        Context({"invoice": invoice})
    )
    assert out.startswith("AQ")


def test_django_validators():
    vat_number_validator("310122393500003")
    crn_validator("1010010000")
    with pytest.raises(ValidationError):
        vat_number_validator("12345")
    with pytest.raises(ValidationError):
        crn_validator("abc")
