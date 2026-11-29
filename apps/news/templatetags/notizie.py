"""Template helpers of the news pages (ILE-7.2): the «updated on» date, shown only when it says something."""

from __future__ import annotations

from django import template
from django.utils import timezone

register = template.Library()


def _day(value):
    return timezone.localtime(value).date() if timezone.is_aware(value) else value.date()


@register.filter
def updated_on(article):
    """The article's editorial update date, or None when there is none or it falls on the publication day."""
    updated = getattr(article, "last_updated", None)
    published = getattr(article, "date_published", None)
    if not updated:
        return None
    if published and _day(updated) <= _day(published):
        return None
    return updated
