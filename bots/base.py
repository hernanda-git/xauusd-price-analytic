"""Abstract base class for all bots."""
from __future__ import annotations

import logging
from abc import ABC, abstractmethod

from core.state import get_bot_state, save_bot_state

logger = logging.getLogger(__name__)


class BaseBot(ABC):
    """Every bot must implement *run_cycle* and declare a unique *name*."""

    name: str = "base"

    def __init__(self) -> None:
        self.state = get_bot_state(self.name)
        logger.info("[%s] Loaded state: %s", self.name, self.state or "(empty)")

    def save_state(self, **kwargs) -> None:
        save_bot_state(self.name, **kwargs)
        self.state = get_bot_state(self.name)

    @abstractmethod
    def run_cycle(self, full_init: bool = False) -> bool:
        """Execute one work cycle. Return True if new data was produced."""
        ...

    def run(self, full_init: bool = False) -> bool:
        logger.info("[%s] Starting cycle (full_init=%s)", self.name, full_init)
        try:
            updated = self.run_cycle(full_init=full_init)
            logger.info("[%s] Cycle complete. Updated=%s", self.name, updated)
            return updated
        except Exception:
            logger.exception("[%s] Cycle failed", self.name)
            return False
