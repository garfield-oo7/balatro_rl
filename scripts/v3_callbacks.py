"""Recognize the trainer callbacks that can consume completed steps in order."""

from weakref import WeakKeyDictionary

_HOOKS = ("on_step", "_on_step", "update_locals", "update_child_locals")
_registered = WeakKeyDictionary()


def _hooks(cls):
    return tuple(getattr(cls, name) for name in _HOOKS)


def rollout_callback(cls):
    """Register an exact built-in class and its original step handlers."""
    _registered[cls] = _hooks(cls)
    return cls


def unchanged(callback):
    cls = type(callback)
    return (cls in _registered and not any(name in vars(callback) for name in _HOOKS)
            and _hooks(cls) == _registered[cls])
