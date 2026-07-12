from decimal import Decimal, InvalidOperation

from django import template

register = template.Library()


@register.filter
def brl(value: object) -> str:
    """Format a number as Brazilian currency: 1.234.567,89"""
    try:
        amount = Decimal(str(value))
    except (InvalidOperation, TypeError):
        return str(value)

    formatted = f"{amount:,.2f}"  # 1,234,567.89
    # Swap separators: , → . and . → ,
    return formatted.replace(",", "X").replace(".", ",").replace("X", ".")
