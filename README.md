# langchain-nexusfeed

> [!WARNING]
> **NexusFeed is discontinued (December 2026).** The hosted API at `api.nexusfeed.dev` is offline and the `nexusfeed.dev` domain will not be renewed. This repository is archived for reference only — do not point it at any `nexusfeed.dev` URL.

LangChain tools for **LTL fuel surcharges** and **ABC liquor license compliance**, powered by [NexusFeed](https://nexusfeed.dev).

Two tools. Zero scraping. Verifiable provenance on every response.

```python
from langchain_nexusfeed import LTLFuelSurchargeTool, ABCLicenseSearchTool
from langchain_openai import ChatOpenAI
from langgraph.prebuilt import create_react_agent

agent = create_react_agent(
    ChatOpenAI(model="gpt-4o-mini"),
    tools=[LTLFuelSurchargeTool(), ABCLicenseSearchTool()],
)

result = agent.invoke({
    "messages": [
        ("user", "Verify ACME Bar & Grill in CA holds a valid liquor license."),
    ]
})
```

## Why this exists

Freight and compliance are two of the most expensive blind spots for agents:

- **Freight:** every LTL invoice has a fuel surcharge line item that moves weekly. Without real-time data, agents either hallucinate a number or skip the check.
- **Compliance:** verifying that a bar, restaurant, or retailer holds a valid liquor license is legally required for distributors, insurers, and marketplaces — but the state records are trapped behind JS-rendered pages, CAPTCHAs, and session state.

This package drops two ready-to-use tools into any LangChain / LangGraph agent.

## Install

```bash
pip install langchain-nexusfeed
```

## API key

Get a free key (100 calls/day) at [nexusfeed.dev](https://nexusfeed.dev) or on [RapidAPI](https://rapidapi.com/ladourv). Pass it explicitly or set `NEXUSFEED_API_KEY`:

```python
tool = LTLFuelSurchargeTool(api_key="sk_live_...")
# or
import os; os.environ["NEXUSFEED_API_KEY"] = "sk_live_..."
tool = LTLFuelSurchargeTool()
```

## `LTLFuelSurchargeTool`

| Field | |
|---|---|
| **Name** | `ltl_fuel_surcharge` |
| **Args** | `carrier: Literal["ODFL","SAIA","ESTES","ABF","RLC","TFORCE","XPO","SEFL","AVERITT","FEDEX"]`, `weeks: int = 1` |
| **Returns** | `{carrier, weeks: [{effective_date, fuel_surcharge_pct, doe_diesel_price_usd}], _verifiability: {...}}` |

```python
tool = LTLFuelSurchargeTool()
tool.invoke({"carrier": "ODFL", "weeks": 4})
```

## `ABCLicenseSearchTool`

| Field | |
|---|---|
| **Name** | `abc_license_search` |
| **Args** | `state: Literal["CA","TX","NY","FL","IL"]`, at least one of `dba_name`, `owner_name`, `address` |
| **Returns** | `{state, results: [{license_number, status, expiration_date, owner_name, address, ...}], _verifiability: {...}}` |

```python
tool = ABCLicenseSearchTool()
tool.invoke({"state": "CA", "dba_name": "ACME BAR"})
```

## Provenance

Every response carries a `_verifiability` block with:

- `source_timestamp` (when extraction ran)
- `extraction_confidence` (0.0–1.0)
- `raw_data_evidence_url` (the upstream page)
- `extraction_method` (`api_mirror` / `structured_parse` / `playwright_dom`)

Agents should check `_verifiability.extraction_confidence >= 0.9` before using a value in a cost calculation or compliance decision.

## License

MIT.
