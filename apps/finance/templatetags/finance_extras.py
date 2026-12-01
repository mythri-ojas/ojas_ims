from django import template

from common.money import format_inr as format_inr_value

register = template.Library()


@register.filter(name="inr")
def inr(value):
    return format_inr_value(value)
