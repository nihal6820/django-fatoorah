"""Django template tags.

    {% load fatoorah %}
    {% zatca_qr invoice %}                      -> <img> tag
    {% zatca_qr invoice size=160 %}
    <img src="{{ invoice|zatca_qr_uri }}">       -> just the data URI
    {{ invoice|zatca_qr_text }}                  -> the Base64 TLV text

``invoice`` can be a :class:`fatoorah.Invoice` or an already-built QR string.
"""

from __future__ import annotations

from django import template
from django.utils.html import format_html

from ..models import Invoice
from ..qr import invoice_qr, qr_svg_data_uri

register = template.Library()


def _text(value) -> str:
    if isinstance(value, Invoice):
        return invoice_qr(value)
    if isinstance(value, str):
        return value
    raise template.TemplateSyntaxError(
        "zatca_qr expects a fatoorah.Invoice or a QR string; "
        f"got {type(value).__name__}. Convert your model with a to_fatoorah() method."
    )


@register.filter
def zatca_qr_text(value) -> str:
    return _text(value)


@register.filter
def zatca_qr_uri(value) -> str:
    return qr_svg_data_uri(_text(value))


@register.simple_tag
def zatca_qr(value, size=180, alt="ZATCA e-invoice QR code", css_class="zatca-qr"):
    return format_html(
        '<img src="{}" width="{}" height="{}" alt="{}" class="{}">',
        qr_svg_data_uri(_text(value)),
        size,
        size,
        alt,
        css_class,
    )
