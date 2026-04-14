import httpx
import pytest

import langchain_nexusfeed.tools as tools_mod
from langchain_nexusfeed import (
    ABC_STATES,
    CARRIERS,
    ABCLicenseSearchTool,
    LTLFuelSurchargeTool,
    NexusFeedError,
)

LTL_SAMPLE = {
    "carrier": "ODFL",
    "weeks": [
        {
            "effective_date": "2026-04-07",
            "fuel_surcharge_pct": 41.5,
            "doe_diesel_price_usd": 3.712,
        }
    ],
    "_verifiability": {
        "source_timestamp": "2026-04-07T09:00:00Z",
        "extraction_confidence": 0.97,
        "raw_data_evidence_url": "https://api.odfl.com/tools/fuel-history/v1.0/fuel-history.list",
        "extraction_method": "api_mirror",
        "data_freshness_ttl_seconds": 604800,
    },
}

ABC_SAMPLE = {
    "state": "CA",
    "results": [
        {
            "license_number": "47-123456",
            "license_type_code": "47",
            "dba_name": "ACME BAR & GRILL",
            "owner_name": "ACME HOSPITALITY LLC",
            "expiration_date": "2026-12-31",
            "status": "ACTIVE",
            "address": "100 MAIN ST, LOS ANGELES, CA 90001",
            "county": "LOS ANGELES",
        }
    ],
    "_verifiability": {
        "source_timestamp": "2026-04-07T09:00:00Z",
        "extraction_confidence": 1.0,
        "raw_data_evidence_url": "https://www.abc.ca.gov/licensing/license-lookup/?RPTTYPE=15&DBANAME=ACME",
        "extraction_method": "structured_parse",
        "data_freshness_ttl_seconds": 86400,
    },
}


def _install_transport(monkeypatch, handler):
    sync_transport = httpx.MockTransport(handler)
    async_transport = httpx.MockTransport(handler)

    real_client = httpx.Client
    real_async_client = httpx.AsyncClient

    class FakeClient(real_client):
        def __init__(self, *args, **kwargs):
            kwargs["transport"] = sync_transport
            kwargs.pop("timeout", None)
            super().__init__(*args, **kwargs)

    class FakeAsyncClient(real_async_client):
        def __init__(self, *args, **kwargs):
            kwargs["transport"] = async_transport
            kwargs.pop("timeout", None)
            super().__init__(*args, **kwargs)

    monkeypatch.setattr(tools_mod.httpx, "Client", FakeClient)
    monkeypatch.setattr(tools_mod.httpx, "AsyncClient", FakeAsyncClient)


def test_supported_codes():
    assert "ODFL" in CARRIERS
    assert "ESTES" in CARRIERS
    assert len(CARRIERS) == 10
    assert set(ABC_STATES) == {"CA", "TX", "NY", "FL", "IL"}


def test_api_key_required(monkeypatch):
    monkeypatch.delenv("NEXUSFEED_API_KEY", raising=False)
    tool = LTLFuelSurchargeTool()
    with pytest.raises(NexusFeedError):
        tool.invoke({"carrier": "ODFL"})


def test_ltl_tool_sync(monkeypatch):
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/v1/ltl/fuel-surcharge"
        assert dict(request.url.params) == {"carriers": "SAIA", "weeks": "4"}
        assert request.headers["X-API-Key"] == "sk_test_abc"
        return httpx.Response(200, json=LTL_SAMPLE)

    _install_transport(monkeypatch, handler)
    tool = LTLFuelSurchargeTool(api_key="sk_test_abc")
    out = tool.invoke({"carrier": "SAIA", "weeks": 4})
    assert out["carrier"] == "ODFL"  # echoed from mock
    assert out["weeks"][0]["fuel_surcharge_pct"] == 41.5
    assert out["_verifiability"]["extraction_confidence"] == 0.97


@pytest.mark.asyncio
async def test_ltl_tool_async(monkeypatch):
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=LTL_SAMPLE)

    _install_transport(monkeypatch, handler)
    tool = LTLFuelSurchargeTool(api_key="sk_test_abc")
    out = await tool.ainvoke({"carrier": "ODFL", "weeks": 1})
    assert out["weeks"][0]["effective_date"] == "2026-04-07"


def test_abc_tool_requires_at_least_one_filter(monkeypatch):
    _install_transport(monkeypatch, lambda r: httpx.Response(200, json={}))
    tool = ABCLicenseSearchTool(api_key="sk_test_abc")
    with pytest.raises(NexusFeedError):
        tool.invoke({"state": "CA"})


def test_abc_tool_sync(monkeypatch):
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/v1/abc/search"
        params = dict(request.url.params)
        assert params == {"state": "CA", "dba_name": "ACME"}
        return httpx.Response(200, json=ABC_SAMPLE)

    _install_transport(monkeypatch, handler)
    tool = ABCLicenseSearchTool(api_key="sk_test_abc")
    out = tool.invoke({"state": "CA", "dba_name": "ACME"})
    assert out["results"][0]["status"] == "ACTIVE"


def test_upstream_error(monkeypatch):
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(503, text="extractor down")

    _install_transport(monkeypatch, handler)
    tool = LTLFuelSurchargeTool(api_key="sk_test_abc")
    with pytest.raises(NexusFeedError):
        tool.invoke({"carrier": "ODFL"})
