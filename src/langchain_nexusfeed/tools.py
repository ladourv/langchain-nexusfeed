"""LangChain tools for NexusFeed — LTL fuel surcharges and ABC liquor licenses.

Get a free API key (100 calls/day) at https://nexusfeed.dev.
"""
from __future__ import annotations

import os
from typing import Any, Literal

import httpx
from langchain_core.callbacks import (
    AsyncCallbackManagerForToolRun,
    CallbackManagerForToolRun,
)
from langchain_core.tools import BaseTool
from pydantic import BaseModel, Field

API_BASE_DEFAULT = "https://api.nexusfeed.dev"
USER_AGENT = "langchain-nexusfeed/0.1.0"

CARRIERS = (
    "ODFL",
    "SAIA",
    "ESTES",
    "ABF",
    "RLC",
    "TFORCE",
    "XPO",
    "SEFL",
    "AVERITT",
    "FEDEX",
)

ABC_STATES = ("CA", "TX", "NY", "FL", "IL")


class NexusFeedError(RuntimeError):
    """Raised when a NexusFeed API call fails."""


def _resolve_api_key(explicit: str | None) -> str:
    key = explicit or os.environ.get("NEXUSFEED_API_KEY")
    if not key:
        raise NexusFeedError(
            "NexusFeed API key required. Pass api_key= to the tool or set "
            "NEXUSFEED_API_KEY. Get a free key at https://nexusfeed.dev."
        )
    return key


def _headers(api_key: str) -> dict[str, str]:
    return {"X-API-Key": api_key, "User-Agent": USER_AGENT}


def _raise_for_status(resp: httpx.Response) -> None:
    if resp.status_code >= 400:
        raise NexusFeedError(f"NexusFeed {resp.status_code}: {resp.text[:300]}")


class LTLFuelSurchargeInput(BaseModel):
    """Schema for the LTL fuel surcharge tool."""

    carrier: Literal[
        "ODFL", "SAIA", "ESTES", "ABF", "RLC",
        "TFORCE", "XPO", "SEFL", "AVERITT", "FEDEX",
    ] = Field(
        description="LTL carrier code. One of: ODFL, SAIA, ESTES, ABF, RLC, TFORCE, XPO, SEFL, AVERITT, FEDEX."
    )
    weeks: int = Field(
        default=1,
        ge=1,
        le=26,
        description="Number of weeks of history to return (1–26). Use 1 for the current rate only.",
    )


class LTLFuelSurchargeTool(BaseTool):
    """Look up real-time LTL fuel surcharge rates by carrier.

    Returns the current fuel surcharge percentage, the DOE diesel price that
    triggered it, the effective date, and a verifiable source URL. Use this
    whenever an agent needs to verify a freight invoice line item, compare
    carriers before booking, or audit historical surcharges.
    """

    name: str = "ltl_fuel_surcharge"
    description: str = (
        "Get the current fuel surcharge percentage for a US LTL freight carrier "
        "(ODFL, SAIA, ESTES, ABF, RLC, TFORCE, XPO, SEFL, AVERITT, FEDEX). "
        "Returns effective date, surcharge %, DOE diesel price, and a verifiable "
        "source URL. Use this before confirming any LTL freight invoice or quote."
    )
    args_schema: type[BaseModel] = LTLFuelSurchargeInput

    api_key: str | None = None
    api_base: str = API_BASE_DEFAULT
    timeout: float = 15.0

    def _run(
        self,
        carrier: str,
        weeks: int = 1,
        run_manager: CallbackManagerForToolRun | None = None,
    ) -> dict[str, Any]:
        key = _resolve_api_key(self.api_key)
        with httpx.Client(timeout=self.timeout) as client:
            resp = client.get(
                f"{self.api_base}/v1/ltl/fuel-surcharge",
                params={"carriers": carrier, "weeks": weeks},
                headers=_headers(key),
            )
        _raise_for_status(resp)
        return resp.json()

    async def _arun(
        self,
        carrier: str,
        weeks: int = 1,
        run_manager: AsyncCallbackManagerForToolRun | None = None,
    ) -> dict[str, Any]:
        key = _resolve_api_key(self.api_key)
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            resp = await client.get(
                f"{self.api_base}/v1/ltl/fuel-surcharge",
                params={"carriers": carrier, "weeks": weeks},
                headers=_headers(key),
            )
        _raise_for_status(resp)
        return resp.json()


class ABCLicenseSearchInput(BaseModel):
    """Schema for the ABC liquor license search tool."""

    state: Literal["CA", "TX", "NY", "FL", "IL"] = Field(
        description="Two-letter US state code. Supported: CA, TX, NY, FL, IL."
    )
    dba_name: str | None = Field(
        default=None,
        description="Trade name / DBA to search. Partial matches supported.",
    )
    owner_name: str | None = Field(
        default=None,
        description="License owner or applicant name. Partial matches supported.",
    )
    address: str | None = Field(
        default=None,
        description="Street address or city to filter by.",
    )


class ABCLicenseSearchTool(BaseTool):
    """Search ABC (Alcoholic Beverage Control) liquor license records.

    Returns license number, type, status (ACTIVE/SUSPENDED/EXPIRED/REVOKED),
    expiration date, and owner. At least one of dba_name, owner_name, or
    address is required. Use this whenever an agent needs to verify that a
    bar, restaurant, or retailer holds a valid liquor license before a sale,
    onboarding, or compliance review.
    """

    name: str = "abc_license_search"
    description: str = (
        "Verify a business's liquor license status by searching the state ABC "
        "database (CA, TX, NY, FL, IL). Returns license number, type, status "
        "(ACTIVE/SUSPENDED/EXPIRED/REVOKED), expiration, and owner. Provide at "
        "least one of dba_name, owner_name, or address."
    )
    args_schema: type[BaseModel] = ABCLicenseSearchInput

    api_key: str | None = None
    api_base: str = API_BASE_DEFAULT
    timeout: float = 30.0

    def _build_params(
        self,
        state: str,
        dba_name: str | None,
        owner_name: str | None,
        address: str | None,
    ) -> dict[str, str]:
        search = {"dba_name": dba_name, "owner_name": owner_name, "address": address}
        filtered = {k: v for k, v in search.items() if v}
        if not filtered:
            raise NexusFeedError(
                "At least one of dba_name, owner_name, or address is required."
            )
        return {"state": state, **filtered}

    def _run(
        self,
        state: str,
        dba_name: str | None = None,
        owner_name: str | None = None,
        address: str | None = None,
        run_manager: CallbackManagerForToolRun | None = None,
    ) -> dict[str, Any]:
        key = _resolve_api_key(self.api_key)
        params = self._build_params(state, dba_name, owner_name, address)
        with httpx.Client(timeout=self.timeout) as client:
            resp = client.get(
                f"{self.api_base}/v1/abc/search",
                params=params,
                headers=_headers(key),
            )
        _raise_for_status(resp)
        return resp.json()

    async def _arun(
        self,
        state: str,
        dba_name: str | None = None,
        owner_name: str | None = None,
        address: str | None = None,
        run_manager: AsyncCallbackManagerForToolRun | None = None,
    ) -> dict[str, Any]:
        key = _resolve_api_key(self.api_key)
        params = self._build_params(state, dba_name, owner_name, address)
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            resp = await client.get(
                f"{self.api_base}/v1/abc/search",
                params=params,
                headers=_headers(key),
            )
        _raise_for_status(resp)
        return resp.json()
