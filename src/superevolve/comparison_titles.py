"""A title says one thing. Archives keep the words they were saved with, new ones may not join two."""
import re

from .errors import invalid_input
from .i18n import _


def single_title(*titles: object) -> None:
    for title in titles:
        if isinstance(title, str) and re.search(r"\s·\s", title):
            raise invalid_input(_("Name one thing in a title or column, without joining parts with a middle dot: {title}").format(title=title))
