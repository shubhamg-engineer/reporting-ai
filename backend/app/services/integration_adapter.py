"""
Integration Adapter — Simulated connectors for ERP, CRM, and Analytics.
In production these would make real API calls to Tally/Zoho/SAP, HubSpot/Salesforce, and Google Analytics/Mixpanel.
For the demo environment they return realistic synthetic data that mirrors what a real integration would produce.
"""
from datetime import datetime, timezone
from typing import Dict, List, Any
import random


class ERPConnector:
    """Simulates Tally / Zoho Books / SAP integration."""
    name = "ERP (Zoho Books)"

    @staticmethod
    async def fetch_financials() -> Dict[str, Any]:
        """Returns latest P&L and cash data from ERP."""
        return {
            "source": ERPConnector.name,
            "last_synced": datetime.now(timezone.utc).isoformat(),
            "revenue": round(random.uniform(7_800_000, 8_600_000), 0),
            "expenses": round(random.uniform(5_000_000, 5_500_000), 0),
            "cogs": round(random.uniform(2_000_000, 2_400_000), 0),
            "gross_margin_pct": round(random.uniform(70.0, 75.0), 2),
            "ebitda": round(random.uniform(2_200_000, 2_700_000), 0),
            "cash_position": round(random.uniform(20_000_000, 24_000_000), 0),
            "burn_rate_monthly": round(random.uniform(1_100_000, 1_400_000), 0),
            "department_spend": {
                "Sales":      round(random.uniform(650_000, 750_000), 0),
                "Marketing":  round(random.uniform(850_000, 1_000_000), 0),
                "Operations": round(random.uniform(1_350_000, 1_550_000), 0),
                "Engineering":round(random.uniform(700_000, 900_000), 0),
                "G&A":        round(random.uniform(280_000, 360_000), 0),
            },
            "status": "connected",
        }


class CRMConnector:
    """Simulates HubSpot / Salesforce integration."""
    name = "CRM (HubSpot)"

    @staticmethod
    async def fetch_customer_metrics() -> Dict[str, Any]:
        """Returns CAC, LTV, churn, pipeline from CRM."""
        cac = round(random.uniform(380, 520), 0)
        ltv = round(random.uniform(3_800, 4_600), 0)
        return {
            "source": CRMConnector.name,
            "last_synced": datetime.now(timezone.utc).isoformat(),
            "cac": cac,
            "ltv": ltv,
            "ltv_cac_ratio": round(ltv / cac, 2),
            "churn_rate_pct": round(random.uniform(1.4, 2.3), 2),
            "new_customers": round(random.uniform(280, 380), 0),
            "pipeline_value": round(random.uniform(8_000_000, 11_000_000), 0),
            "deals_closed": round(random.uniform(120, 165), 0),
            "cpl": round(random.uniform(190, 260), 0),
            "leads_generated": round(random.uniform(3_500, 5_000), 0),
            "status": "connected",
        }


class AnalyticsConnector:
    """Simulates Google Analytics / Mixpanel integration."""
    name = "Analytics (Mixpanel)"

    @staticmethod
    async def fetch_product_metrics() -> Dict[str, Any]:
        """Returns conversion rates, engagement, and funnel data."""
        return {
            "source": AnalyticsConnector.name,
            "last_synced": datetime.now(timezone.utc).isoformat(),
            "conversion_rate_pct": round(random.uniform(2.8, 4.2), 2),
            "dau": round(random.uniform(42_000, 68_000), 0),
            "mau": round(random.uniform(310_000, 420_000), 0),
            "avg_session_minutes": round(random.uniform(6.2, 9.8), 1),
            "feature_adoption_rate_pct": round(random.uniform(38.0, 62.0), 1),
            "nps_score": round(random.uniform(42, 68), 0),
            "status": "connected",
        }


class DataWarehouseConnector:
    """Simulates a data warehouse / BigQuery integration."""
    name = "Data Warehouse (BigQuery)"

    @staticmethod
    async def fetch_aggregated_kpis() -> Dict[str, Any]:
        """Returns pre-computed KPI aggregations."""
        return {
            "source": DataWarehouseConnector.name,
            "last_synced": datetime.now(timezone.utc).isoformat(),
            "mom_growth_pct": round(random.uniform(1.5, 3.2), 2),
            "yoy_growth_pct": round(random.uniform(22.0, 35.0), 2),
            "runway_months": round(random.uniform(16.0, 21.0), 1),
            "status": "connected",
        }


# ── Unified refresh function called by /kpi/refresh ──────────────────────────

async def pull_all_sources() -> Dict[str, Any]:
    """
    Aggregates data from all integration sources.
    Returns a unified dict keyed by source name.
    """
    erp   = await ERPConnector.fetch_financials()
    crm   = await CRMConnector.fetch_customer_metrics()
    analytics = await AnalyticsConnector.fetch_product_metrics()
    dw    = await DataWarehouseConnector.fetch_aggregated_kpis()

    return {
        "erp": erp,
        "crm": crm,
        "analytics": analytics,
        "data_warehouse": dw,
        "integration_health": {
            ERPConnector.name:           erp["status"],
            CRMConnector.name:           crm["status"],
            AnalyticsConnector.name:     analytics["status"],
            DataWarehouseConnector.name: dw["status"],
        },
        "pulled_at": datetime.now(timezone.utc).isoformat(),
    }
