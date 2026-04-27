from fastapi import APIRouter
from app.services.integration_adapter import pull_all_sources

router = APIRouter()

@router.get("/status")
async def integration_status():
    """Returns health and last-sync status of all connected data sources."""
    data = await pull_all_sources()
    return {
        "sources": [
            {"name": "ERP (Zoho Books)",      "status": data["erp"]["status"],           "last_synced": data["erp"]["last_synced"],           "metrics": ["Revenue", "Expenses", "EBITDA", "Gross Margin", "Dept Spend"]},
            {"name": "CRM (HubSpot)",          "status": data["crm"]["status"],           "last_synced": data["crm"]["last_synced"],           "metrics": ["CAC", "LTV", "Churn Rate", "Pipeline", "Deals"]},
            {"name": "Analytics (Mixpanel)",   "status": data["analytics"]["status"],     "last_synced": data["analytics"]["last_synced"],     "metrics": ["Conversion Rate", "DAU", "MAU", "NPS"]},
            {"name": "Data Warehouse (BigQuery)","status": data["data_warehouse"]["status"],"last_synced": data["data_warehouse"]["last_synced"],"metrics": ["MoM Growth", "YoY Growth", "Runway"]},
        ],
        "overall_health": "healthy",
        "pulled_at": data["pulled_at"],
    }

@router.get("/pull")
async def pull_all():
    """Pull raw data from all integration sources — debug / admin use."""
    return await pull_all_sources()
