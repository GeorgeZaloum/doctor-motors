"""Which durable handlers listen to which event type. Filled once, in the subscribers' AppConfig.ready()."""
import dataclasses
import datetime
import typing
from collections.abc import Callable
from decimal import Decimal

_handlers: dict[str, dict[str, Callable]] = {}
_event_types: dict[str, type] = {}


def type_name(event_type: type) -> str:
    return f"{event_type.__module__}.{event_type.__qualname__}"


def handler_name(handler: Callable) -> str:
    return f"{handler.__module__}.{handler.__qualname__}"


def subscribe(event_type: type, handler: Callable) -> None:
    if not dataclasses.is_dataclass(event_type):
        raise TypeError("Durable events must be dataclasses.")
    name = type_name(event_type)
    _event_types[name] = event_type
    _handlers.setdefault(name, {})[handler_name(handler)] = handler


def handlers_for(event_type_name: str) -> dict[str, Callable]:
    return dict(_handlers.get(event_type_name, {}))


def handler(event_type_name: str, name: str) -> Callable | None:
    return _handlers.get(event_type_name, {}).get(name)


def _plain(value):
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, (datetime.date, datetime.datetime)):
        return value.isoformat()
    if isinstance(value, (list, tuple)):
        return [_plain(item) for item in value]
    return value


def to_payload(event: object) -> dict:
    return {field.name: _plain(getattr(event, field.name)) for field in dataclasses.fields(event)}


def _revive(kind, value):
    if value is None:
        return None
    origin = typing.get_origin(kind)
    if origin in (typing.Union, getattr(__import__("types"), "UnionType", None)):
        options = [arg for arg in typing.get_args(kind) if arg is not type(None)]
        return _revive(options[0], value) if options else value
    if origin in (tuple, list):
        (inner, *_rest) = typing.get_args(kind) or (object,)
        items = [_revive(inner, item) for item in value]
        return tuple(items) if origin is tuple else items
    if kind is Decimal:
        return Decimal(value)
    if kind is datetime.datetime:
        return datetime.datetime.fromisoformat(value)
    if kind is datetime.date:
        return datetime.date.fromisoformat(value)
    return value


def from_payload(event_type_name: str, payload: dict) -> object:
    event_type = _event_types[event_type_name]
    hints = typing.get_type_hints(event_type)
    return event_type(**{name: _revive(hints.get(name, object), value) for name, value in payload.items()})


def clear() -> None:
    """For tests only."""
    _handlers.clear()
    _event_types.clear()
