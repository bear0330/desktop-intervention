# SPDX-License-Identifier: BSD-3-Clause
import logging
import time
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from .Contracts import AlertRequest, OverlayRequest
from .Process import ManagedProcess


class ProcessInterventionError(RuntimeError):
    pass


@dataclass
class ProcessLease:
    options: AlertRequest | OverlayRequest
    repeatIntervalSeconds: int
    deadline: float
    expiresAt: datetime
    nextAt: float
    process: ManagedProcess
    promotionAt: float | None = None
    promotion: ManagedProcess | None = None


class ProcessInterventionService:
    """Own a bounded process per capability; caller serializes operations."""

    _logger = logging.getLogger(__name__)

    def __init__(self, adapter):
        self._adapter = adapter
        self._leases = {}

    def _launch(self, kind, options, deadline, now):
        return self._adapter.start(self._adapter.command(kind, options, deadline - now))

    def _promotionAt(self, kind, now):
        delay = self._adapter.promotionDelay(kind)
        return now + delay if delay is not None else None

    def status(self):
        return {kind.name.lower(): {"expiresAt": lease.expiresAt.isoformat(),
                                    "running": lease.process.running}
                for kind, lease in self._leases.items()}

    async def stop(self, kind):
        lease = self._leases.get(kind)
        if lease is None:
            return self.status()

        try:
            try:
                if lease.promotion is not None:
                    await lease.promotion.stop()
            finally:
                await lease.process.stop()
        except OSError as error:
            self._logger.exception("Unable to stop owned intervention process")
            raise ProcessInterventionError("Intervention restoration failed") from error

        del self._leases[kind]
        return self.status()

    async def clear(self):
        failures = []
        for kind in list(self._leases):
            try:
                await self.stop(kind)
            except ProcessInterventionError:
                self._logger.exception("Intervention cleanup failed for %s", kind.name)
                failures.append(kind)

        if failures:
            raise ProcessInterventionError("Some interventions could not be stopped")

        return self.status()

    async def apply(self, kind, options, repeatIntervalSeconds=0):
        if not self._adapter.available:
            raise ProcessInterventionError("The configured tool is unavailable")

        await self.stop(kind)
        now = time.monotonic()
        deadline = now + options.durationSeconds

        try:
            process = self._launch(kind, options, deadline, now)
        except OSError as error:
            self._logger.exception("Unable to launch intervention")
            raise ProcessInterventionError("Intervention process launch failed") from error

        self._leases[kind] = ProcessLease(options, repeatIntervalSeconds, deadline,
                                          datetime.now(timezone.utc) + timedelta(seconds=options.durationSeconds),
                                          now + repeatIntervalSeconds, process,
                                          self._promotionAt(kind, now))
        return self.status()

    async def _advance(self, kind, lease, now):
        if now >= lease.deadline:
            await self.stop(kind)
            return

        if lease.process.running:
            if lease.promotionAt is not None and now >= lease.promotionAt:
                lease.promotion = self._adapter.promote(lease.process)
                lease.promotionAt = None

            return

        if lease.process.exitCode != 0:
            self._logger.error("Intervention %s exited with code %s", kind.name, lease.process.exitCode)
            await self.stop(kind)
            return

        if not lease.repeatIntervalSeconds:
            await self.stop(kind)
            return
        if now < lease.nextAt:
            return

        if lease.promotion is not None:
            await lease.promotion.stop()
            lease.promotion = None

        lease.process = self._launch(kind, lease.options, lease.deadline, now)
        lease.nextAt = now + lease.repeatIntervalSeconds
        lease.promotionAt = self._promotionAt(kind, now)

    async def advance(self):
        now = time.monotonic()
        for kind, lease in list(self._leases.items()):
            try:
                await self._advance(kind, lease, now)
            except (OSError, ProcessInterventionError):
                self._logger.exception("Intervention lifecycle failed for %s", kind.name)
                try:
                    await self.stop(kind)
                except ProcessInterventionError:
                    self._logger.exception("Intervention cleanup remains pending")
