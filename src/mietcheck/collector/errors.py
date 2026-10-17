"""Exceptions raised by the collection layer."""


class CollectorError(Exception):
    """Base class for collection failures."""


class PortalBlockedError(CollectorError):
    """The portal answered with an anti-bot block (401/403/captcha)."""


class ParseError(CollectorError):
    """A portal response did not have the expected structure."""
