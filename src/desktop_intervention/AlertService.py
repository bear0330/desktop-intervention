import logging
import time
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from .Contracts import AlertKind, AlertRequest
from .Process import ManagedProcess


class AlertError(RuntimeError):
    pass


@dataclass
class AlertLease:
    options: AlertRequest
    deadline: float
    expiresAt: datetime
    nextAt: float
    process: ManagedProcess
    promotionAt: float | None = None
    promotion: ManagedProcess | None = None


class AlertService:
    """Own one bounded process per alert kind; caller serializes operations."""

    _logger = logging.getLogger(__name__)
    _PROMOTION_DELAY_SECONDS = 0.5

    def __init__(self, adapter):
        self._adapter = adapter
        self._leases = {}

    def _launch(self, kind, options, deadline, now):
        return self._adapter.start(self._adapter.command(kind, options, deadline - now))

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
            self._logger.exception("Unable to stop owned alert process")
            raise AlertError("Alert restoration failed") from error

        del self._leases[kind]
        return self.status()

    async def clear(self):
        failures = []
        for kind in list(self._leases):
            try:
                await self.stop(kind)
            except AlertError:
                self._logger.exception("Alert cleanup failed for %s", kind.name)
                failures.append(kind)

        if failures:
            raise AlertError("Some alerts could not be stopped")

        return self.status()

    async def apply(self, kind, options):
        if not self._adapter.available:
            raise AlertError("NirCmd is not installed")
        if kind != AlertKind.BEEP and not options.message.strip():
            raise ValueError("This alert requires a message")

        await self.stop(kind)
        now = time.monotonic()
        deadline = now + options.durationSeconds

        try:
            process = self._launch(kind, options, deadline, now)
        except OSError as error:
            self._logger.exception("Unable to launch alert")
            raise AlertError("NirCmd launch failed") from error

        self._leases[kind] = AlertLease(options, deadline,
                                        datetime.now(timezone.utc) + timedelta(seconds=options.durationSeconds),
                                        now + options.repeatIntervalSeconds, process,
                                        now + self._PROMOTION_DELAY_SECONDS if kind == AlertKind.DIALOG else None)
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
            self._logger.error("Alert %s exited with code %s", kind.name, lease.process.exitCode)
            await self.stop(kind)
            return

        if not lease.options.repeatIntervalSeconds:
            await self.stop(kind)
            return
        if now < lease.nextAt:
            return

        if lease.promotion is not None:
            await lease.promotion.stop()
            lease.promotion = None

        lease.process = self._launch(kind, lease.options, lease.deadline, now)
        lease.nextAt = now + lease.options.repeatIntervalSeconds
        lease.promotionAt = now + self._PROMOTION_DELAY_SECONDS if kind == AlertKind.DIALOG else None

    async def advance(self):
        now = time.monotonic()
        for kind, lease in list(self._leases.items()):
            try:
                await self._advance(kind, lease, now)
            except (OSError, AlertError):
                self._logger.exception("Alert lifecycle failed for %s", kind.name)
                try:
                    await self.stop(kind)
                except AlertError:
                    self._logger.exception("Alert cleanup remains pending")
