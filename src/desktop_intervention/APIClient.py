import httpx

from .Contracts import DisplayResource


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
