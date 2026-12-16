import httpx

from .Contracts import AlertKind, DisplayResource, InterventionResource


class APIClient:
    def __init__(self, settings):
        self._settings = settings

    async def _request(self, method, path, data=None):
        async with httpx.AsyncClient(base_url=self._settings.apiURL, timeout=10, trust_env=False,
                                    headers={"Authorization": f"Bearer {self._settings.token}"}) as client:
            response = await client.request(method, path, json=data)
            response.raise_for_status()
            return response.json()

    async def effects(self):
        return await self._request("GET", DisplayResource.EFFECTS)

    async def status(self):
        return await self._request("GET", DisplayResource.INTERVENTION)

    async def apply(self, mode, durationSeconds):
        return await self._request("PUT", DisplayResource.INTERVENTION, {"mode": mode, "durationSeconds": durationSeconds})

    async def restore(self):
        return await self._request("DELETE", DisplayResource.INTERVENTION)

    async def capabilities(self):
        return await self._request("GET", InterventionResource.CAPABILITIES)

    async def interventions(self):
        return await self._request("GET", InterventionResource.INTERVENTIONS)

    async def applyAlert(self, kind, options):
        path = InterventionResource.ALERT.format(kind=AlertKind.fromName(kind).name.lower())
        return await self._request("PUT", path, options.model_dump())

    async def stopAlert(self, kind):
        path = InterventionResource.ALERT.format(kind=AlertKind.fromName(kind).name.lower())
        return await self._request("DELETE", path)

    async def clear(self):
        return await self._request("DELETE", InterventionResource.INTERVENTIONS)

    async def showOverlay(self, options):
        return await self._request("PUT", InterventionResource.OVERLAY, options.model_dump())

    async def hideOverlay(self):
        return await self._request("DELETE", InterventionResource.OVERLAY)
