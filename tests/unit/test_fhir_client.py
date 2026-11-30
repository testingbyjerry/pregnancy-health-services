"""Unit tests for FHIRClient error handling, pagination, and mock transports."""

import httpx
import pytest

from app.integrations.fhir.client import FHIRClient
from app.integrations.fhir.exceptions import (
    FHIRConnectionError,
    FHIRNotFoundError,
    FHIRResponseError,
    FHIRTimeoutError,
)


@pytest.mark.asyncio
async def test_fhir_client_get_patient_success():
    mock_resp = httpx.Response(
        status_code=200,
        json={"resourceType": "Patient", "id": "p-100"},
        request=httpx.Request("GET", "https://hapi.fhir.org/baseR4/Patient/p-100"),
    )
    transport = httpx.MockTransport(lambda req: mock_resp)
    async with httpx.AsyncClient(
        transport=transport, base_url="https://hapi.fhir.org/baseR4"
    ) as async_client:
        client = FHIRClient(client=async_client)
        patient = await client.get_patient("p-100")
        assert patient["id"] == "p-100"
        assert patient["resourceType"] == "Patient"


@pytest.mark.asyncio
async def test_fhir_client_get_patient_not_found():
    mock_resp = httpx.Response(
        status_code=404,
        json={"resourceType": "OperationOutcome"},
        request=httpx.Request("GET", "https://hapi.fhir.org/baseR4/Patient/missing"),
    )
    transport = httpx.MockTransport(lambda req: mock_resp)
    async with httpx.AsyncClient(
        transport=transport, base_url="https://hapi.fhir.org/baseR4"
    ) as async_client:
        client = FHIRClient(client=async_client)
        with pytest.raises(FHIRNotFoundError) as exc_info:
            await client.get_patient("missing")
        assert "missing" in str(exc_info.value)


@pytest.mark.asyncio
async def test_fhir_client_server_error_500():
    mock_resp = httpx.Response(
        status_code=500,
        json={"resourceType": "OperationOutcome", "issue": ["Server internal failure"]},
        request=httpx.Request("GET", "https://hapi.fhir.org/baseR4/Patient/err"),
    )
    transport = httpx.MockTransport(lambda req: mock_resp)
    async with httpx.AsyncClient(
        transport=transport, base_url="https://hapi.fhir.org/baseR4"
    ) as async_client:
        client = FHIRClient(client=async_client)
        with pytest.raises(FHIRResponseError) as exc_info:
            await client.get_patient("err")
        assert exc_info.value.status_code == 500


@pytest.mark.asyncio
async def test_fhir_client_timeout():
    def raise_timeout(req):
        raise httpx.ReadTimeout("Request timed out", request=req)

    transport = httpx.MockTransport(raise_timeout)
    async with httpx.AsyncClient(
        transport=transport, base_url="https://hapi.fhir.org/baseR4"
    ) as async_client:
        client = FHIRClient(client=async_client)
        with pytest.raises(FHIRTimeoutError):
            await client.get_patient("timeout-pat")


@pytest.mark.asyncio
async def test_fhir_client_connection_error():
    def raise_connect_err(req):
        raise httpx.ConnectError("Failed to resolve host", request=req)

    transport = httpx.MockTransport(raise_connect_err)
    async with httpx.AsyncClient(
        transport=transport, base_url="https://hapi.fhir.org/baseR4"
    ) as async_client:
        client = FHIRClient(client=async_client)
        with pytest.raises(FHIRConnectionError):
            await client.get_patient("conn-err-pat")


@pytest.mark.asyncio
async def test_fhir_client_bundle_pagination():
    def handler(req: httpx.Request):
        url = str(req.url)
        if "page=2" in url:
            return httpx.Response(
                200,
                json={
                    "resourceType": "Bundle",
                    "entry": [
                        {
                            "resource": {
                                "resourceType": "Observation",
                                "id": "obs-p2",
                            }
                        }
                    ],
                    "link": [],
                },
                request=req,
            )
        else:
            return httpx.Response(
                200,
                json={
                    "resourceType": "Bundle",
                    "entry": [
                        {
                            "resource": {
                                "resourceType": "Observation",
                                "id": "obs-p1",
                            }
                        }
                    ],
                    "link": [
                        {
                            "relation": "next",
                            "url": "https://hapi.fhir.org/baseR4/Observation?subject=Patient/123&page=2",
                        }
                    ],
                },
                request=req,
            )

    transport = httpx.MockTransport(handler)
    async with httpx.AsyncClient(
        transport=transport, base_url="https://hapi.fhir.org/baseR4"
    ) as async_client:
        client = FHIRClient(client=async_client)
        obs_list = await client.search_observations_by_patient("123", max_pages=3)
        assert len(obs_list) == 2
        assert obs_list[0]["id"] == "obs-p1"
        assert obs_list[1]["id"] == "obs-p2"


@pytest.mark.asyncio
async def test_fhir_client_pagination_loop_detection():
    # Circular link: next URL points back to itself
    def handler(req: httpx.Request):
        return httpx.Response(
            200,
            json={
                "resourceType": "Bundle",
                "entry": [{"resource": {"resourceType": "Observation", "id": "obs-loop"}}],
                "link": [{"relation": "next", "url": "https://hapi.fhir.org/baseR4/Observation"}],
            },
            request=req,
        )

    transport = httpx.MockTransport(handler)
    async with httpx.AsyncClient(
        transport=transport, base_url="https://hapi.fhir.org/baseR4"
    ) as async_client:
        client = FHIRClient(client=async_client)
        obs_list = await client.search_observations_by_patient("loop", max_pages=5)
        # Should stop after detecting loop (page 2) rather than fetching all 5 pages
        assert len(obs_list) == 2
