import asyncio
from datetime import datetime, timedelta, timezone
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from app.models.kpi import KPISnapshot
from app.core.database import AsyncSessionLocal
import random

# ─────────────────────────────────────────────────────────────────────────────
# Company-wide metrics
# ─────────────────────────────────────────────────────────────────────────────
COMPANY_WIDE_METRICS = [
    # Core financials
    {"name": "Revenue",          "base": 8_000_000,  "unit": "USD", "vol": 0.05, "trend": 1.02,  "budget": 7_800_000,  "source": "ERP / Stripe"},
    {"name": "Expenses",         "base": 5_200_000,  "unit": "USD", "vol": 0.06, "trend": 1.01,  "budget": 5_000_000,  "source": "ERP"},
    {"name": "Net Profit",       "base": 2_800_000,  "unit": "USD", "vol": 0.08, "trend": 1.025, "budget": 2_600_000,  "source": "ERP"},
    {"name": "Cash Position",    "base": 22_000_000, "unit": "USD", "vol": 0.03, "trend": 0.995, "budget": 24_000_000, "source": "Treasury"},
    {"name": "Gross Margin",     "base": 72.5,       "unit": "%",   "vol": 0.02, "trend": 1.005, "budget": 70.0,       "source": "ERP"},
    {"name": "EBITDA",           "base": 2_400_000,  "unit": "USD", "vol": 0.10, "trend": 1.03,  "budget": 2_200_000,  "source": "ERP"},
    # Unit economics
    {"name": "CAC",              "base": 450,        "unit": "USD", "vol": 0.15, "trend": 0.98,  "budget": 480,        "source": "CRM / HubSpot"},
    {"name": "LTV",              "base": 4_200,      "unit": "USD", "vol": 0.05, "trend": 1.01,  "budget": 4_000,      "source": "CRM"},
    {"name": "LTV_CAC_Ratio",    "base": 9.33,       "unit": "x",   "vol": 0.08, "trend": 1.01,  "budget": 8.5,        "source": "CRM / ERP"},
    {"name": "Churn Rate",       "base": 1.8,        "unit": "%",   "vol": 0.12, "trend": 1.005, "budget": 1.5,        "source": "CRM"},
    {"name": "Conversion Rate",  "base": 3.4,        "unit": "%",   "vol": 0.10, "trend": 1.008, "budget": 3.0,        "source": "Analytics"},
    # Cash health
    {"name": "Burn Rate",        "base": 1_200_000,  "unit": "USD", "vol": 0.08, "trend": 0.99,  "budget": 1_300_000,  "source": "Finance"},
    {"name": "Runway",           "base": 18.5,       "unit": "Months", "vol": 0.02, "trend": 1.0, "budget": 18.0,      "source": "Treasury"},
    # Growth
    {"name": "MoM Growth",       "base": 2.1,        "unit": "%",   "vol": 0.20, "trend": 1.005, "budget": 2.0,        "source": "ERP"},
    {"name": "YoY Growth",       "base": 28.4,       "unit": "%",   "vol": 0.08, "trend": 1.002, "budget": 25.0,       "source": "ERP"},
]

# ─────────────────────────────────────────────────────────────────────────────
# Department-specific metrics
# ─────────────────────────────────────────────────────────────────────────────
DEPARTMENT_METRICS = [
    # Sales
    {"name": "Sales Revenue",       "dept": "Sales",     "base": 3_200_000, "unit": "USD", "vol": 0.07, "trend": 1.025, "budget": 3_000_000, "source": "CRM / Salesforce"},
    {"name": "Deals Closed",        "dept": "Sales",     "base": 142,       "unit": "Count","vol": 0.10, "trend": 1.02,  "budget": 130,       "source": "CRM"},
    {"name": "Sales Spend",         "dept": "Sales",     "base": 680_000,   "unit": "USD", "vol": 0.06, "trend": 1.01,  "budget": 650_000,   "source": "ERP"},
    {"name": "Pipeline Value",      "dept": "Sales",     "base": 9_400_000, "unit": "USD", "vol": 0.12, "trend": 1.03,  "budget": 8_500_000, "source": "CRM"},
    # Marketing
    {"name": "Marketing Spend",     "dept": "Marketing", "base": 920_000,   "unit": "USD", "vol": 0.09, "trend": 1.015, "budget": 850_000,   "source": "ERP"},
    {"name": "Leads Generated",     "dept": "Marketing", "base": 4_180,     "unit": "Count","vol": 0.15, "trend": 1.04,  "budget": 3_800,     "source": "Analytics / HubSpot"},
    {"name": "CPL",                 "dept": "Marketing", "base": 220,       "unit": "USD", "vol": 0.12, "trend": 0.97,  "budget": 240,       "source": "Analytics"},
    {"name": "Marketing CAC",       "dept": "Marketing", "base": 385,       "unit": "USD", "vol": 0.14, "trend": 0.975, "budget": 420,       "source": "CRM / Analytics"},
    # Operations
    {"name": "Operations Cost",     "dept": "Operations","base": 1_450_000, "unit": "USD", "vol": 0.05, "trend": 1.008, "budget": 1_400_000, "source": "ERP"},
    {"name": "Headcount Cost",      "dept": "Operations","base": 890_000,   "unit": "USD", "vol": 0.04, "trend": 1.005, "budget": 880_000,   "source": "HR / ERP"},
    {"name": "Infrastructure Cost", "dept": "Operations","base": 340_000,   "unit": "USD", "vol": 0.10, "trend": 0.99,  "budget": 380_000,   "source": "AWS / Finance"},
    {"name": "Support Cost",        "dept": "Operations","base": 220_000,   "unit": "USD", "vol": 0.07, "trend": 1.01,  "budget": 210_000,   "source": "ERP"},
]


def _compute_deltas(values: list[float]) -> list[tuple[float, float | None]]:
    """
    Given a list of daily values (index 0 = oldest, -1 = newest),
    return list of (delta_mom %, delta_yoy %) tuples.
    delta_mom: vs ~30 days ago; delta_yoy: stubbed as mom * 12 approximation.
    """
    results = []
    n = len(values)
    for i, v in enumerate(values):
        # MoM: compare to the very first value in the 30-day window
        if i > 0 and values[0] != 0:
            delta_mom = round((v - values[0]) / abs(values[0]) * 100, 2)
        else:
            delta_mom = 0.0
        # YoY: approximated as 4× MoM for demo purposes
        delta_yoy = round(delta_mom * 4.2, 2) if delta_mom else None
        results.append((delta_mom, delta_yoy))
    return results


async def seed_kpis():
    async with AsyncSessionLocal() as session:
        # Idempotent check
        result = await session.execute(select(KPISnapshot).limit(1))
        if result.scalar_one_or_none():
            print("Database already seeded with KPIs.")
            return

        print("Seeding enriched KPI data...")
        now = datetime.now(timezone.utc)
        snapshots = []

        # ── Company-wide metrics (30 days) ───────────────────────────────────
        for m in COMPANY_WIDE_METRICS:
            # generate the 31 values first so we can compute deltas
            raw_values = []
            for day_offset in range(30, -1, -1):
                days_passed = 30 - day_offset
                drift = m["trend"] ** (days_passed / 30.0)
                noise = 1.0 + random.uniform(-m["vol"], m["vol"])
                value = m["base"] * drift * noise
                if m["unit"] == "%":
                    value = round(min(100.0, value), 2)
                elif m["unit"] in ("Months", "x"):
                    value = round(value, 2)
                else:
                    value = round(value, 0)
                raw_values.append(value)

            deltas = _compute_deltas(raw_values)

            for i, day_offset in enumerate(range(30, -1, -1)):
                date = now - timedelta(days=day_offset)
                period = date.strftime("%Y-%m")
                value = raw_values[i]
                delta_mom, delta_yoy = deltas[i]

                # Budget variance: (actual - budget) / budget * 100
                vs_budget = round((value - m["budget"]) / abs(m["budget"]) * 100, 2) if m.get("budget") else None

                snapshots.append(KPISnapshot(
                    metric_name=m["name"],
                    value=value,
                    unit=m["unit"],
                    period=period,
                    delta_mom=delta_mom,
                    delta_yoy=delta_yoy,
                    vs_budget=vs_budget,
                    department="Company-wide",
                    confidence=round(random.uniform(0.88, 1.0), 2),
                    timestamp=date,
                    source=m.get("source", "ERP"),
                    metadata_json={"budget": m.get("budget")}
                ))

        # ── Department metrics (30 days) ──────────────────────────────────────
        for m in DEPARTMENT_METRICS:
            raw_values = []
            for day_offset in range(30, -1, -1):
                days_passed = 30 - day_offset
                drift = m["trend"] ** (days_passed / 30.0)
                noise = 1.0 + random.uniform(-m["vol"], m["vol"])
                value = m["base"] * drift * noise
                if m["unit"] == "%":
                    value = round(min(100.0, value), 2)
                elif m["unit"] == "x":
                    value = round(value, 2)
                elif m["unit"] == "Count":
                    value = round(value, 0)
                else:
                    value = round(value, 0)
                raw_values.append(value)

            deltas = _compute_deltas(raw_values)

            for i, day_offset in enumerate(range(30, -1, -1)):
                date = now - timedelta(days=day_offset)
                period = date.strftime("%Y-%m")
                value = raw_values[i]
                delta_mom, delta_yoy = deltas[i]
                vs_budget = round((value - m["budget"]) / abs(m["budget"]) * 100, 2)

                snapshots.append(KPISnapshot(
                    metric_name=m["name"],
                    value=value,
                    unit=m["unit"],
                    period=period,
                    delta_mom=delta_mom,
                    delta_yoy=delta_yoy,
                    vs_budget=vs_budget,
                    department=m["dept"],
                    confidence=round(random.uniform(0.85, 0.99), 2),
                    timestamp=date,
                    source=m.get("source", "ERP"),
                    metadata_json={"budget": m.get("budget")}
                ))

        session.add_all(snapshots)
        await session.commit()
        print(f"[OK] Seeded {len(snapshots)} KPI snapshots ({len(COMPANY_WIDE_METRICS)} company-wide + {len(DEPARTMENT_METRICS)} dept metrics x 31 days).")
