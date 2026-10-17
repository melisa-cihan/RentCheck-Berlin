"""Portal adapters, one module per portal."""

from mietcheck.collector.adapters.immoscout import ImmoScoutAdapter
from mietcheck.collector.adapters.immowelt import ImmoweltAdapter
from mietcheck.collector.adapters.inberlinwohnen import InBerlinWohnenAdapter
from mietcheck.collector.adapters.kleinanzeigen import KleinanzeigenAdapter
from mietcheck.collector.base import PortalAdapter

ADAPTERS: dict[str, type[PortalAdapter]] = {
    adapter.name: adapter
    for adapter in (ImmoScoutAdapter, ImmoweltAdapter, KleinanzeigenAdapter, InBerlinWohnenAdapter)
}

__all__ = ["ADAPTERS"]
