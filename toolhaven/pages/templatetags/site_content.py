from django import template

from utils.content import get_image_url, get_text

register = template.Library()


@register.simple_tag(takes_context=True)
def content(context, key):
    """{% content 'home.hero_title' %}"""
    return get_text(context["request"], key)


@register.simple_tag(takes_context=True)
def content_image(context, key):
    """{% content_image 'home.hero_image' %}"""
    return get_image_url(context["request"], key)
