import logging
import time
from typing import Any

import httpx

from app.core.config import Settings, get_settings
from app.integrations.fhir.constants import (
    DEFAULT_SEARCH_PAGE_SIZE,
    FHIR_JSON_MIME_TYPE,
    JSON_MIME_TYPE,
    MAX_SEARCH_PAGES,
    RESOURCE_CONDITION,
    RESOURCE_OBSERVATION,
    RESOURCE_PATIENT,
)
from app.integrations.fhir.exceptions import (
    FHIRConnectionError,
    FHIRError,
    FHIRNotFoundError,
    FHIRParseError,
    FHIRResponseError,
    FHIRTimeoutError,
)

logger = logging.getLogger(__name__)


class FHIRClient:
    """Asynchronous HTTP client for interacting with FHIR R4 clinical servers."""

    def __init__(
        self,
        base_url: str | None = None,
        timeout_seconds: float | None = None,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        settings: Settings = get_settings()
        self.base_url = (base_url or settings.fhir_base_url).rstrip("/")
        self.timeout_seconds = timeout_seconds or settings.fhir_timeout_seconds

        headers = {
            "Accept": f"{FHIR_JSON_MIME_TYPE}, {JSON_MIME_TYPE}",
            "User-Agent": f"PregnancyHealthServices/{settings.app_version}",
        }

        # If an external client is provided (e.g. In tests or app lifespan), reuse it
        if client is not None:
            self._client = client
            self._owns_client = False
        else:
            self._client = httpx.AsyncClient(
                base_url=self.base_url,
                timeout=httpx.Timeout(self.timeout_seconds),
                headers=headers,
                limits=httpx.Limits(max_keepalive_connections=20, max_connections=100),
                follow_redirects=True,
            )
            self._owns_client = True

    async def close(self) -> None:
        """Gracefully release HTTP connection pool."""
        if self._owns_client and not self._client.is_closed:
            await self._client.aclose()
            logger.debug("FHIR HTTP client connections closed")

    async def _request(
        self,
        method: str,
        path_or_url: str,
        params: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Execute an asynchronous HTTP request with error normalization and timing logs."""
        start_time = time.monotonic()
        try:
            # Handle full pagination URLs vs relative endpoints
            if path_or_url.startswith("http://") or path_or_url.startswith("https://"):
                response = await self._client.request(method, path_or_url, params=params)
            else:
                endpoint = path_or_url if path_or_url.startswith("/") else f"/{path_or_url}"
                response = await self._client.request(method, endpoint, params=params)

            duration_ms = (time.monotonic() - start_time) * 1000

            logger.debug(
                "FHIR request %s %s completed in %.2fms with status %s",
                method,
                path_or_url,
                duration_ms,
                response.status_code,
            )

            if response.status_code == 404:
                raise FHIRNotFoundError("Resource", path_or_url)

            if response.status_code >= 400:
                raise FHIRResponseError(
                    status_code=response.status_code,
                    message=f"FHIR server error on {path_or_url}",
                )

            try:
                return response.json()
            except Exception as parse_err:
                raise FHIRParseError(
                    f"Malformed JSON in FHIR response from {path_or_url}: {parse_err}"
                ) from parse_err

        except httpx.TimeoutException as exc:
            duration_ms = (time.monotonic() - start_time) * 1000
            logger.error("FHIR request %s timed out after %.2fms", path_or_url, duration_ms)
            raise FHIRTimeoutError(f"Request to {path_or_url} timed out: {exc}") from exc

        except httpx.ConnectError as exc:
            logger.error("FHIR server connection refused for %s", path_or_url)
            raise FHIRConnectionError(f"Connection error to {path_or_url}: {exc}") from exc

        except httpx.HTTPError as exc:
            logger.error("HTTP client error when querying %s: %s", path_or_url, exc)
            raise FHIRError(f"HTTP error communicating with FHIR server: {exc}") from exc

    async def get_patient(self, fhir_id: str) -> dict[str, Any]:
        """Fetch a single Patient resource by FHIR ID."""
        try:
            data = await self._request("GET", f"/{RESOURCE_PATIENT}/{fhir_id}")
            if data.get("resourceType") != RESOURCE_PATIENT:
                raise FHIRParseError(
                    f"Expected Patient resource but received {data.get('resourceType')}"
                )
            return data
        except FHIRNotFoundError as exc:
            raise FHIRNotFoundError(RESOURCE_PATIENT, fhir_id) from exc

    async def search_observations_by_patient(
        self,
        patient_fhir_id: str,
        category: str | None = None,
        max_pages: int = MAX_SEARCH_PAGES,
        page_size: int = DEFAULT_SEARCH_PAGE_SIZE,
    ) -> list[dict[str, Any]]:
        """Query observations for a patient across paginated FHIR Bundles."""
        params: dict[str, Any] = {
            "subject": f"Patient/{patient_fhir_id}",
            "_count": page_size,
            "_sort": "-date",
        }
        if category:
            params["category"] = category

        return await self._fetch_all_bundle_resources(
            initial_url=f"/{RESOURCE_OBSERVATION}",
            params=params,
            target_resource_type=RESOURCE_OBSERVATION,
            max_pages=max_pages,
        )

    async def search_conditions_by_patient(
        self,
        patient_fhir_id: str,
        max_pages: int = MAX_SEARCH_PAGES,
        page_size: int = DEFAULT_SEARCH_PAGE_SIZE,
    ) -> list[dict[str, Any]]:
        """Query conditions for a patient across paginated FHIR Bundles."""
        params: dict[str, Any] = {
            "subject": f"Patient/{patient_fhir_id}",
            "_count": page_size,
        }

        return await self._fetch_all_bundle_resources(
            initial_url=f"/{RESOURCE_CONDITION}",
            params=params,
            target_resource_type=RESOURCE_CONDITION,
            max_pages=max_pages,
        )

    async def _fetch_all_bundle_resources(
        self,
        initial_url: str,
        params: dict[str, Any] | None,
        target_resource_type: str,
        max_pages: int,
    ) -> list[dict[str, Any]]:
        """Traverse FHIR Bundle pagination using 'next' relation links with loop detection."""
        resources: list[dict[str, Any]] = []
        next_url: str | None = initial_url
        current_params = params
        pages_retrieved = 0
        visited_urls: set[str] = set()

        while next_url and pages_retrieved < max_pages:
            if next_url in visited_urls:
                logger.warning("Detected circular pagination loop at URL %s", next_url)
                break
            visited_urls.add(next_url)

            bundle = await self._request("GET", next_url, params=current_params)
            pages_retrieved += 1

            if bundle.get("resourceType") != "Bundle":
                logger.warning("Response was not a Bundle: %s", bundle.get("resourceType"))
                break

            entries = bundle.get("entry", [])
            for entry in entries:
                resource = entry.get("resource")
                if resource and resource.get("resourceType") == target_resource_type:
                    resources.append(resource)

            # Advance to next page URL if available
            next_url = self._extract_next_url(bundle)
            current_params = None  # Params are already encoded in the 'next' URL

        logger.info(
            "Retrieved %d %s resources across %d pages",
            len(resources),
            target_resource_type,
            pages_retrieved,
        )
        return resources

    @staticmethod
    def _extract_next_url(bundle: dict[str, Any]) -> str | None:
        """Locate the next page URL in Bundle link elements."""
        links = bundle.get("link", [])
        for link in links:
            if link.get("relation") == "next":
                return link.get("url")
        return None


# Global shared client instance provider
_fhir_client: FHIRClient | None = None


def get_fhir_client() -> FHIRClient:
    """Retrieve or initialize the application-wide FHIRClient instance."""
    global _fhir_client
    if _fhir_client is None:
        _fhir_client = FHIRClient()
    return _fhir_client


async def close_fhir_client() -> None:
    """Shut down the global FHIRClient instance."""
    global _fhir_client
    if _fhir_client is not None:
        await _fhir_client.close()
        _fhir_client = None
