"""Editable, forgiving plain-language activity wording."""
from typing import Any


def duration(seconds: float) -> str:
    seconds=max(0,round(seconds));minutes,seconds=divmod(seconds,60);hours,minutes=divmod(minutes,60)
    return (f'{hours}h ' if hours else '')+(f'{minutes}m ' if minutes or hours else '')+f'{seconds}s'


def render(catalog: dict,kind: str,data: dict[str,Any],stage: str | None = None) -> str:
    template=catalog.get(kind,kind.replace('_',' ').capitalize())
    if isinstance(template,dict):template=template.get(stage,stage or 'Working...')
    try:return str(template).format(**data)
    except (KeyError,ValueError,TypeError):return kind.replace('_',' ').capitalize()+': working' if kind.endswith('progress') else kind.replace('_',' ').capitalize()
