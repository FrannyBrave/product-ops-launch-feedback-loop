"""Deterministic synthetic commercial data generator for Meridian Travel Media.

Generates 17 coherent relational CSV tables + a DuckDB analytical database
(data/meridian/meridian.duckdb) + shipped releases JSON for GrowthPilot AI.

All entities, accounts, contacts, and commercial figures are 100% fictional.
"""

from __future__ import annotations

import csv
import json
import os
import random
from datetime import date, timedelta
from pathlib import Path
from typing import Any

SEED = 42
AS_OF_DATE = date(2026, 11, 28)

ROOT_DIR = Path(__file__).resolve().parent.parent
MERIDIAN_DIR = ROOT_DIR / "data" / "meridian"
CSV_DIR = MERIDIAN_DIR / "csv"
DUCKDB_PATH = MERIDIAN_DIR / "meridian.duckdb"

VERTICALS = [
    "DMO",
    "Hotel & Resort",
    "Airline",
    "Cruise & Mobility",
    "Travel Fintech",
]

REPS = ["Maya Lin", "Devon Brooks", "Elena Alvarez", "Marcus Reid"]

STAGES = [
    "Prospecting",
    "Qualified",
    "Proposal",
    "Negotiation",
    "Closed Won",
]

AUDIENCE_SEGMENTS = [
    {
        "segment_id": "SEG-01",
        "segment_name": "Pacific Northwest Leisure Flyers (30-60d Window)",
        "travel_vertical": "DMO",
        "origin_region": "US West & Midwest",
        "intent_window": "30-60 days",
        "benchmark_cpm": 18.50,
        "benchmark_ctr": 0.0115,
        "benchmark_cvr": 0.0052,
        "avg_booking_value": 890.0,
        "base_monthly_searches": 420000,
        "yoy_growth_base": 0.44,
    },
    {
        "segment_id": "SEG-02",
        "segment_name": "Luxury Beachfront Resort Planners (60-90d Window)",
        "travel_vertical": "Hotel & Resort",
        "origin_region": "US Northeast & Canada",
        "intent_window": "60-90 days",
        "benchmark_cpm": 24.00,
        "benchmark_ctr": 0.0105,
        "benchmark_cvr": 0.0038,
        "avg_booking_value": 1650.0,
        "base_monthly_searches": 360000,
        "yoy_growth_base": 0.39,
    },
    {
        "segment_id": "SEG-03",
        "segment_name": "Winter Alpine & Ski Destination Searchers",
        "travel_vertical": "DMO",
        "origin_region": "US National",
        "intent_window": "45-90 days",
        "benchmark_cpm": 20.00,
        "benchmark_ctr": 0.0120,
        "benchmark_cvr": 0.0044,
        "avg_booking_value": 1240.0,
        "base_monthly_searches": 310000,
        "yoy_growth_base": 0.41,
    },
    {
        "segment_id": "SEG-04",
        "segment_name": "Direct Transatlantic Fare Shoppers",
        "travel_vertical": "Airline",
        "origin_region": "US East Coast",
        "intent_window": "30-75 days",
        "benchmark_cpm": 21.50,
        "benchmark_ctr": 0.0125,
        "benchmark_cvr": 0.0048,
        "avg_booking_value": 1120.0,
        "base_monthly_searches": 540000,
        "yoy_growth_base": 0.24,
    },
    {
        "segment_id": "SEG-05",
        "segment_name": "Last-Minute Weekend City Hotel Bookers (0-14d)",
        "travel_vertical": "Hotel & Resort",
        "origin_region": "US Major Metros",
        "intent_window": "0-14 days",
        "benchmark_cpm": 19.00,
        "benchmark_ctr": 0.0140,
        "benchmark_cvr": 0.0072,
        "avg_booking_value": 540.0,
        "base_monthly_searches": 610000,
        "yoy_growth_base": 0.29,
    },
    {
        "segment_id": "SEG-06",
        "segment_name": "Caribbean & Mediterranean Cruise Intenders",
        "travel_vertical": "Cruise & Mobility",
        "origin_region": "US Southeast & Midwest",
        "intent_window": "90-150 days",
        "benchmark_cpm": 22.50,
        "benchmark_ctr": 0.0095,
        "benchmark_cvr": 0.0031,
        "avg_booking_value": 2150.0,
        "base_monthly_searches": 250000,
        "yoy_growth_base": 0.31,
    },
    {
        "segment_id": "SEG-07",
        "segment_name": "Airport Car Rental & Mobility Add-On Shoppers",
        "travel_vertical": "Cruise & Mobility",
        "origin_region": "US National",
        "intent_window": "7-30 days",
        "benchmark_cpm": 15.50,
        "benchmark_ctr": 0.0145,
        "benchmark_cvr": 0.0085,
        "avg_booking_value": 340.0,
        "base_monthly_searches": 490000,
        "yoy_growth_base": 0.19,
    },
    {
        "segment_id": "SEG-08",
        "segment_name": "Frequent Flyer Travel Rewards Card Prospects",
        "travel_vertical": "Travel Fintech",
        "origin_region": "US High-Income Metros",
        "intent_window": "15-60 days",
        "benchmark_cpm": 26.00,
        "benchmark_ctr": 0.0110,
        "benchmark_cvr": 0.0042,
        "avg_booking_value": 1450.0,
        "base_monthly_searches": 380000,
        "yoy_growth_base": 0.27,
    },
    {
        "segment_id": "SEG-09",
        "segment_name": "Southwest Cultural & Desert Getaway Searchers",
        "travel_vertical": "DMO",
        "origin_region": "US West & South",
        "intent_window": "30-60 days",
        "benchmark_cpm": 17.50,
        "benchmark_ctr": 0.0118,
        "benchmark_cvr": 0.0056,
        "avg_booking_value": 780.0,
        "base_monthly_searches": 295000,
        "yoy_growth_base": 0.38,
    },
    {
        "segment_id": "SEG-10",
        "segment_name": "Boutique Wellness & Spa Retreat Seekers",
        "travel_vertical": "Hotel & Resort",
        "origin_region": "US Coastal Metros",
        "intent_window": "45-90 days",
        "benchmark_cpm": 25.00,
        "benchmark_ctr": 0.0102,
        "benchmark_cvr": 0.0036,
        "avg_booking_value": 1820.0,
        "base_monthly_searches": 225000,
        "yoy_growth_base": 0.42,
    },
    {
        "segment_id": "SEG-11",
        "segment_name": "Domestic Hub-to-Leisure Nonstop Route Shoppers",
        "travel_vertical": "Airline",
        "origin_region": "US National",
        "intent_window": "14-45 days",
        "benchmark_cpm": 18.00,
        "benchmark_ctr": 0.0135,
        "benchmark_cvr": 0.0078,
        "avg_booking_value": 470.0,
        "base_monthly_searches": 680000,
        "yoy_growth_base": 0.22,
    },
    {
        "segment_id": "SEG-12",
        "segment_name": "Trip Protection & Flexible Fare Upgrade Buyers",
        "travel_vertical": "Travel Fintech",
        "origin_region": "US & Canada",
        "intent_window": "0-30 days",
        "benchmark_cpm": 16.50,
        "benchmark_ctr": 0.0130,
        "benchmark_cvr": 0.0082,
        "avg_booking_value": 390.0,
        "base_monthly_searches": 440000,
        "yoy_growth_base": 0.33,
    },
]

# 45 fictional B2B travel advertisers (no real companies, no Hopper affiliation)
ACCOUNT_SPECS: list[tuple[str, str, str, int, str, str, str, str]] = [
    # (id, name, vertical, annual_potential, tier, region, status, primary_segment)
    # 6 Untapped High-Intent Tier A Demand Gen Targets (no active campaigns yet)
    ("ACC-001", "Visit Cascadia Tourism", "DMO", 420000, "Tier A", "North America", "Prospect", "SEG-01"),
    ("ACC-002", "Solstice Resorts Group", "Hotel & Resort", 580000, "Tier A", "North America", "Prospect", "SEG-02"),
    ("ACC-003", "Alpenglow Mountain Destinations", "DMO", 360000, "Tier A", "North America", "Prospect", "SEG-03"),
    ("ACC-004", "RedRock Mesa Tourism Board", "DMO", 310000, "Tier A", "North America", "Prospect", "SEG-09"),
    ("ACC-005", "Serenity Cove Wellness Hotels", "Hotel & Resort", 460000, "Tier A", "North America", "Prospect", "SEG-10"),
    ("ACC-006", "Cobalt Sky Regional Air", "Airline", 510000, "Tier A", "North America", "Prospect", "SEG-11"),
    # 5 High-ROAS Expansion Pool Active Customers
    ("ACC-007", "AeroNova Airlines", "Airline", 920000, "Tier A", "North America", "Active Customer", "SEG-04"),
    ("ACC-008", "Azure Bay Resorts", "Hotel & Resort", 740000, "Tier A", "Caribbean & US", "Active Customer", "SEG-02"),
    ("ACC-009", "CompassPay Travel Rewards", "Travel Fintech", 680000, "Tier A", "North America", "Active Customer", "SEG-08"),
    ("ACC-010", "Harborline Cruises", "Cruise & Mobility", 620000, "Tier A", "North America", "Active Customer", "SEG-06"),
    ("ACC-011", "Visit Emerald Coast DMO", "DMO", 490000, "Tier A", "North America", "Active Customer", "SEG-01"),
    # Active Customers & In-Pipeline Accounts
    ("ACC-012", "Meridian Peak Hospitality", "Hotel & Resort", 520000, "Tier A", "North America", "Active Customer", "SEG-05"),
    ("ACC-013", "Vanguard Jetways", "Airline", 840000, "Tier A", "Transatlantic", "Active Customer", "SEG-04"),
    ("ACC-014", "Suncrest Vacation Villas", "Hotel & Resort", 410000, "Tier B", "North America", "Active Customer", "SEG-02"),
    ("ACC-015", "MetroDrive Mobility", "Cruise & Mobility", 470000, "Tier A", "North America", "Active Customer", "SEG-07"),
    ("ACC-016", "ShieldTrip Insurance", "Travel Fintech", 390000, "Tier B", "North America", "Active Customer", "SEG-12"),
    ("ACC-017", "Visit Coastal Pines", "DMO", 290000, "Tier B", "North America", "Active Customer", "SEG-01"),
    ("ACC-018", "Pacific Crest Hotels", "Hotel & Resort", 540000, "Tier A", "North America", "Active Customer", "SEG-05"),
    ("ACC-019", "BlueHorizon Voyages", "Cruise & Mobility", 510000, "Tier A", "Europe & US", "Active Customer", "SEG-06"),
    ("ACC-020", "SkyBridge Express", "Airline", 640000, "Tier A", "North America", "Active Customer", "SEG-11"),
    ("ACC-021", "NomadCard Financial", "Travel Fintech", 560000, "Tier A", "North America", "Active Customer", "SEG-08"),
    ("ACC-022", "Golden Dunes Resorts", "Hotel & Resort", 480000, "Tier A", "North America", "Active Customer", "SEG-02"),
    ("ACC-023", "Visit Canyonlands Collective", "DMO", 330000, "Tier B", "North America", "Active Customer", "SEG-09"),
    ("ACC-024", "NorthStar Aviation", "Airline", 710000, "Tier A", "North America", "Active Customer", "SEG-04"),
    ("ACC-025", "Driftwood Boutique Inns", "Hotel & Resort", 280000, "Tier B", "North America", "Active Customer", "SEG-10"),
    ("ACC-026", "ClearRoute Car Rentals", "Cruise & Mobility", 380000, "Tier B", "North America", "Active Customer", "SEG-07"),
    ("ACC-027", "FlexFare Protection Co.", "Travel Fintech", 350000, "Tier B", "North America", "Active Customer", "SEG-12"),
    ("ACC-028", "Summit Valley Tourism", "DMO", 340000, "Tier B", "North America", "In Pipeline", "SEG-03"),
    ("ACC-029", "Coral Reef Resorts", "Hotel & Resort", 495000, "Tier A", "Caribbean & US", "In Pipeline", "SEG-02"),
    ("ACC-030", "SilverWing Airlines", "Airline", 610000, "Tier A", "North America", "In Pipeline", "SEG-11"),
    ("ACC-031", "Seascape Cruise Lines", "Cruise & Mobility", 440000, "Tier B", "North America", "In Pipeline", "SEG-06"),
    ("ACC-032", "JetSet Loyalty Bank", "Travel Fintech", 590000, "Tier A", "North America", "In Pipeline", "SEG-08"),
    ("ACC-033", "Visit Harbor Bay", "DMO", 260000, "Tier B", "North America", "In Pipeline", "SEG-01"),
    ("ACC-034", "Timberline Lodge Group", "Hotel & Resort", 370000, "Tier B", "North America", "In Pipeline", "SEG-10"),
    ("ACC-035", "Atlas Urban Stays", "Hotel & Resort", 310000, "Tier B", "North America", "In Pipeline", "SEG-05"),
    ("ACC-036", "BreezeWay Mobility", "Cruise & Mobility", 275000, "Tier B", "North America", "Prospect", "SEG-07"),
    ("ACC-037", "Visit High Sierra", "DMO", 240000, "Tier B", "North America", "Prospect", "SEG-03"),
    ("ACC-038", "Crestline Travel Credit", "Travel Fintech", 320000, "Tier B", "North America", "Prospect", "SEG-12"),
    ("ACC-039", "Canyon Air Charter", "Airline", 190000, "Tier C", "North America", "Prospect", "SEG-11"),
    ("ACC-040", "Maple Leaf Inns", "Hotel & Resort", 175000, "Tier C", "Canada", "Prospect", "SEG-05"),
    ("ACC-041", "Riverbend Tourism Bureau", "DMO", 150000, "Tier C", "North America", "Prospect", "SEG-09"),
    ("ACC-042", "Bayfront Shuttle Network", "Cruise & Mobility", 140000, "Tier C", "North America", "Prospect", "SEG-07"),
    # 3 Intentionally Sparse-Evidence Accounts (for "flag, don't guess" testing)
    ("ACC-043", "Veridian Heritage Stays", "Hotel & Resort", 210000, "Tier C", "North America", "Prospect", "SEG-10"),
    ("ACC-044", "Tidewater Regional Tourism", "DMO", 165000, "Tier C", "North America", "Prospect", "SEG-01"),
    ("ACC-045", "OrbitPass Travel Wallet", "Travel Fintech", 195000, "Tier C", "North America", "Prospect", "SEG-12"),
]

FIRST_NAMES = [
    "Claire", "Jordan", "Priya", "Nathan", "Hannah", "David", "Tessa", "Omar",
    "Rachel", "Liam", "Sofia", "Ethan", "Chloe", "Nikhil", "Kendra", "Samir",
    "Audrey", "Carlos", "Mei", "Trevor", "Naomi", "Gavin", "Aisha", "Lucas",
]
LAST_NAMES = [
    "Bennett", "Patel", "Morales", "Kowalski", "Nguyen", "Foster", "Al-Mansoor",
    "Sinclair", "Kim", "O'Connor", "Delgado", "Takahashi", "Brooks", "Hollis",
    "Chatterjee", "Ramirez", "Keller", "Sato", "Whitman", "Vargas", "Park", "Reeves",
]
CONTACT_ROLES = [
    ("VP of Media & Partnerships", "Economic Buyer"),
    ("Director of Digital Acquisition", "Champion"),
    ("Head of Campaign Operations", "Technical Evaluator"),
    ("Senior Media Planner", "Influencer"),
]


def _quarter(d: date) -> str:
    q = (d.month - 1) // 3 + 1
    return f"{d.year}-Q{q}"


def _write_csv(filename: str, rows: list[dict[str, Any]]) -> None:
    CSV_DIR.mkdir(parents=True, exist_ok=True)
    path = CSV_DIR / filename
    if not rows:
        return
    fieldnames = list(rows[0].keys())
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def generate_all() -> dict[str, list[dict[str, Any]]]:
    rng = random.Random(SEED)

    # 1. Advertiser Accounts
    accounts: list[dict[str, Any]] = []
    for idx, (aid, name, vert, pot, tier, region, status, seg_id) in enumerate(ACCOUNT_SPECS):
        accounts.append({
            "account_id": aid,
            "account_name": name,
            "vertical": vert,
            "annual_media_potential_usd": pot,
            "icp_tier": tier,
            "region": region,
            "account_status": status,
            "primary_segment_id": seg_id,
            "owner_rep": REPS[idx % len(REPS)],
            "hq_market": ["Seattle, WA", "Miami, FL", "Denver, CO", "Chicago, IL", "Boston, MA", "Austin, TX"][idx % 6],
        })
    acc_by_id = {a["account_id"]: a for a in accounts}

    # 2. Account Contacts (~110 fictional contacts; sparse accounts get 1 contact without email notes)
    contacts: list[dict[str, Any]] = []
    cid_seq = 1
    for acc in accounts:
        n_contacts = 1 if acc["account_id"] in {"ACC-043", "ACC-044", "ACC-045"} else (3 if acc["icp_tier"] == "Tier A" else 2)
        for j in range(n_contacts):
            fn = FIRST_NAMES[(cid_seq * 3 + j) % len(FIRST_NAMES)]
            ln = LAST_NAMES[(cid_seq * 5 + j) % len(LAST_NAMES)]
            title, buying_role = CONTACT_ROLES[j % len(CONTACT_ROLES)]
            domain = acc["account_name"].lower().replace(" ", "").replace("&", "").replace(".", "")[:18]
            contacts.append({
                "contact_id": f"CON-{cid_seq:03d}",
                "account_id": acc["account_id"],
                "full_name": f"{fn} {ln}",
                "role_title": title,
                "buying_role": buying_role,
                "synthetic_email": f"{fn.lower()}.{ln.lower()}@{domain}.example",
                "linkedin_handle": f"in/{fn.lower()}-{ln.lower()}-{cid_seq:03d}",
            })
            cid_seq += 1

    contacts_by_acc: dict[str, list[dict[str, Any]]] = {}
    for c in contacts:
        contacts_by_acc.setdefault(c["account_id"], []).append(c)

    # 3. Audience Segments & 4. Search & Booking Demand (12 months: 2025-12 to 2026-11)
    segments_rows = [
        {
            "segment_id": s["segment_id"],
            "segment_name": s["segment_name"],
            "travel_vertical": s["travel_vertical"],
            "origin_region": s["origin_region"],
            "intent_window": s["intent_window"],
            "benchmark_cpm": s["benchmark_cpm"],
            "benchmark_ctr": s["benchmark_ctr"],
            "benchmark_cvr": s["benchmark_cvr"],
            "avg_booking_value_usd": s["avg_booking_value"],
        }
        for s in AUDIENCE_SEGMENTS
    ]
    seg_by_id = {s["segment_id"]: s for s in AUDIENCE_SEGMENTS}

    demand_rows: list[dict[str, Any]] = []
    did_seq = 1
    months = [date(2025, 12, 1)] + [date(2026, m, 1) for m in range(1, 12)]
    for seg in AUDIENCE_SEGMENTS:
        for m_idx, m_start in enumerate(months):
            seasonal = 1.0 + 0.18 * (1 if m_start.month in {3, 6, 7, 11} else (-0.08 if m_start.month in {1, 9} else 0.04))
            trend = 1.0 + (m_idx * 0.015)
            searches = int(seg["base_monthly_searches"] * seasonal * trend * rng.uniform(0.96, 1.04))
            conv_rate = seg["benchmark_cvr"] * 1.15
            bookings = int(searches * 0.065 * conv_rate)
            yoy = round(seg["yoy_growth_base"] + rng.uniform(-0.04, 0.06), 3)
            demand_rows.append({
                "demand_id": f"DEM-{did_seq:03d}",
                "segment_id": seg["segment_id"],
                "month_start": m_start.isoformat(),
                "monthly_searches": searches,
                "monthly_bookings": bookings,
                "yoy_search_growth": yoy,
            })
            did_seq += 1

    # 5. Buying Signals (~160 grounded commercial signals; ACC-043..045 intentionally have 0 signals)
    signal_templates = {
        "search_demand_spike": "Meridian first-party search intent for {seg_name} rose {pct}% YoY over the last 60 days.",
        "seasonal_occupancy_gap": "Shoulder-season midweek room demand in {hq} trailed prior-year pace by 11%, opening immediate promo inventory.",
        "route_or_property_launch": "{name} announced 3 new seasonal leisure routes / property openings targeting Q1-Q2 travelers.",
        "marketing_leadership_hire": "{name} appointed a new performance media leader focused on measurable booking attribution.",
        "competitor_share_shift": "Competing {vertical} advertisers increased native app share-of-voice by 22% in {seg_name}.",
        "budget_planning_window": "{name} enters annual Q1/Q2 co-op media allocation cycle within the next 30 days.",
    }
    signals: list[dict[str, Any]] = []
    sig_seq = 1
    for acc in accounts:
        if acc["account_id"] in {"ACC-043", "ACC-044", "ACC-045"}:
            # Sparse evidence accounts: zero buying signals to test "Not in supplied evidence"
            continue
        seg = seg_by_id[acc["primary_segment_id"]]
        n_sigs = 5 if acc["account_id"] in {"ACC-001", "ACC-002", "ACC-003", "ACC-004", "ACC-005", "ACC-006"} else (4 if acc["icp_tier"] == "Tier A" else 3)
        chosen_types = list(signal_templates.keys())[:n_sigs]
        for k, stype in enumerate(chosen_types):
            days_ago = rng.randint(2, 28) if acc["account_id"] <= "ACC-006" else rng.randint(5, 85)
            sig_date = AS_OF_DATE - timedelta(days=days_ago)
            pct = int(seg["yoy_growth_base"] * 100) + rng.randint(2, 8)
            strength = rng.randint(82, 97) if acc["account_id"] <= "ACC-006" else (rng.randint(68, 92) if acc["icp_tier"] == "Tier A" else rng.randint(45, 76))
            text = signal_templates[stype].format(
                seg_name=seg["segment_name"],
                pct=pct,
                hq=acc["hq_market"],
                name=acc["account_name"],
                vertical=acc["vertical"],
            )
            signals.append({
                "signal_id": f"SIG-{sig_seq:03d}",
                "account_id": acc["account_id"],
                "segment_id": acc["primary_segment_id"],
                "signal_type": stype,
                "signal_date": sig_date.isoformat(),
                "evidence_text": text,
                "strength_score": strength,
                "source_tag": "first_party_demand" if stype == "search_demand_spike" else "commercial_intelligence",
            })
            sig_seq += 1

    # 6. Growth Experiments (8 structured experiments across Email, LinkedIn, Events)
    experiments = [
        {
            "experiment_id": "EXP-001",
            "name": "First-Party Search Spike Subject + Opening Hook",
            "channel": "Email",
            "design_type": "randomized",
            "hypothesis": "Citing account-specific 60-day Meridian search growth in email openers increases positive reply rate by >=4 percentage points over generic media-kit outreach.",
            "primary_metric": "Positive Reply Rate",
            "start_date": "2026-08-03",
            "end_date": "2026-09-25",
            "status": "Completed",
            "control_label": "Generic Travel Media Kit Pitch",
            "treatment_label": "Signal-Cited Search Spike Hook",
            "control_n": 340,
            "control_conv": 24,
            "treatment_n": 345,
            "treatment_conv": 45,
        },
        {
            "experiment_id": "EXP-002",
            "name": "LinkedIn Interactive Benchmark Card vs. Text InMail",
            "channel": "LinkedIn",
            "design_type": "randomized",
            "hypothesis": "Attaching a vertical CPM/ROAS benchmark card in LinkedIn outreach lifts qualified meeting booking rate by >=3 percentage points.",
            "primary_metric": "Meeting Booked Rate",
            "start_date": "2026-10-05",
            "end_date": "2026-11-22",
            "status": "Running",
            "control_label": "Plain Text InMail",
            "treatment_label": "Vertical Benchmark Card InMail",
            "control_n": 85,
            "control_conv": 6,
            "treatment_n": 88,
            "treatment_conv": 9,
        },
        {
            "experiment_id": "EXP-003",
            "name": "Generic 15% First-Campaign Discount Offer",
            "channel": "Email",
            "design_type": "randomized",
            "hypothesis": "Leading outbound emails with a 15% introductory CPM discount increases qualified discovery meetings among Tier A/B hospitality buyers.",
            "primary_metric": "Qualified Meeting Rate",
            "start_date": "2026-06-01",
            "end_date": "2026-07-24",
            "status": "Completed",
            "control_label": "Closed-Loop ROAS Value Pitch",
            "treatment_label": "15% Intro Discount Subject Line",
            "control_n": 310,
            "control_conv": 31,
            "treatment_n": 315,
            "treatment_conv": 16,
        },
        {
            "experiment_id": "EXP-004",
            "name": "TravelTech Summit Booth Visitors vs. Non-Attending Accounts",
            "channel": "Event",
            "design_type": "observational",
            "hypothesis": "Accounts visiting Meridian's TravelTech Summit booth convert to pipeline at a higher rate than non-attending ICP accounts (observational comparison; self-selection bias present).",
            "primary_metric": "30-Day Opportunity Creation Rate",
            "start_date": "2026-09-14",
            "end_date": "2026-10-15",
            "status": "Completed",
            "control_label": "Matched Non-Attending ICP Cohort",
            "treatment_label": "Summit Booth Badge Scans",
            "control_n": 220,
            "control_conv": 15,
            "treatment_n": 118,
            "treatment_conv": 23,
        },
        {
            "experiment_id": "EXP-005",
            "name": "DMO Shoulder-Season Demand Brief Follow-Up",
            "channel": "Email",
            "design_type": "randomized",
            "hypothesis": "Sending a 3-bullet shoulder-season search brief on touch #2 increases DMO reply rate over standard check-in follow-ups.",
            "primary_metric": "Positive Reply Rate",
            "start_date": "2026-09-01",
            "end_date": "2026-10-30",
            "status": "Completed",
            "control_label": "Standard Bump Follow-Up",
            "treatment_label": "3-Bullet Demand Brief Follow-Up",
            "control_n": 260,
            "control_conv": 18,
            "treatment_n": 265,
            "treatment_conv": 36,
        },
        {
            "experiment_id": "EXP-006",
            "name": "LinkedIn Executive Video Note for Airline VPs",
            "channel": "LinkedIn",
            "design_type": "randomized",
            "hypothesis": "A 45-second personalized route-demand video note improves response rate among Airline VP buyers.",
            "primary_metric": "Positive Reply Rate",
            "start_date": "2026-10-12",
            "end_date": "2026-11-24",
            "status": "Running",
            "control_label": "Concise Route-Demand Text Note",
            "treatment_label": "45-Second Route-Demand Video Note",
            "control_n": 72,
            "control_conv": 8,
            "treatment_n": 74,
            "treatment_conv": 9,
        },
        {
            "experiment_id": "EXP-007",
            "name": "Hospitality Executive Dinner Attendees vs. Invitees",
            "channel": "Event",
            "design_type": "observational",
            "hypothesis": "Executives attending the Hospitality Revenue Dinner show higher Q4 expansion pipeline than non-attending invitees (observational; high attendance selection bias).",
            "primary_metric": "Expansion Pipeline Rate",
            "start_date": "2026-10-08",
            "end_date": "2026-11-18",
            "status": "Completed",
            "control_label": "Invited Non-Attendees",
            "treatment_label": "Dinner Attendees",
            "control_n": 90,
            "control_conv": 9,
            "treatment_n": 42,
            "treatment_conv": 11,
        },
        {
            "experiment_id": "EXP-008",
            "name": "Multi-Channel Signal Sequence (Email + LinkedIn)",
            "channel": "Email",
            "design_type": "randomized",
            "hypothesis": "Coordinating a LinkedIn touch 48h after a signal-cited email increases meeting conversion vs. email-only cadence.",
            "primary_metric": "Meeting Booked Rate",
            "start_date": "2026-07-06",
            "end_date": "2026-08-28",
            "status": "Completed",
            "control_label": "Email-Only 4-Touch Sequence",
            "treatment_label": "Email + 48h LinkedIn Signal Sequence",
            "control_n": 290,
            "control_conv": 17,
            "treatment_n": 295,
            "treatment_conv": 33,
        },
    ]

    # 7. Outreach Activities (~280) & 8. Meetings (~95)
    outreach_rows: list[dict[str, Any]] = []
    meetings_rows: list[dict[str, Any]] = []
    out_seq = 1
    mtg_seq = 1
    channels = ["Email", "LinkedIn", "Event"]
    for acc in accounts:
        acc_contacts = contacts_by_acc[acc["account_id"]]
        n_touches = 4 if acc["account_status"] == "Prospect" else 7
        for t in range(n_touches):
            contact = acc_contacts[t % len(acc_contacts)]
            channel = channels[(out_seq + t) % len(channels)]
            exp = experiments[(out_seq) % len(experiments)] if channel in {"Email", "LinkedIn"} and out_seq % 3 != 0 else None
            sent_d = date(2026, 1, 5) + timedelta(days=rng.randint(0, 320))
            if sent_d > AS_OF_DATE:
                sent_d = AS_OF_DATE - timedelta(days=rng.randint(1, 15))
            variant = "treatment" if (out_seq % 2 == 0) else "control"
            reply_prob = 0.28 if (acc["icp_tier"] == "Tier A" and variant == "treatment") else 0.14
            replied = rng.random() < reply_prob
            oid = f"OUT-{out_seq:04d}"
            outreach_rows.append({
                "outreach_id": oid,
                "account_id": acc["account_id"],
                "contact_id": contact["contact_id"],
                "experiment_id": exp["experiment_id"] if exp else "",
                "channel": channel,
                "variant": variant if exp else "standard",
                "sent_date": sent_d.isoformat(),
                "replied": replied,
                "approval_status": "approved_for_export",
                "owner_rep": acc["owner_rep"],
            })
            if replied and len(meetings_rows) < 96:
                m_date = min(AS_OF_DATE, sent_d + timedelta(days=rng.randint(2, 11)))
                meetings_rows.append({
                    "meeting_id": f"MTG-{mtg_seq:03d}",
                    "account_id": acc["account_id"],
                    "outreach_id": oid,
                    "contact_id": contact["contact_id"],
                    "meeting_date": m_date.isoformat(),
                    "channel_source": channel,
                    "qualified_flag": rng.random() < (0.78 if acc["icp_tier"] == "Tier A" else 0.52),
                    "owner_rep": acc["owner_rep"],
                })
                mtg_seq += 1
            out_seq += 1

    # 9. Sales Opportunities (75) & 10. Opportunity Stage History (~260)
    opps: list[dict[str, Any]] = []
    stage_history: list[dict[str, Any]] = []
    opp_seq = 1
    hist_seq = 1

    def add_opportunity(
        account_id: str,
        opp_type: str,
        final_stage: str,
        amount_usd: float,
        created_d: date,
        is_stalled: bool = False,
        cycle_days_target: int | None = None,
    ) -> dict[str, Any]:
        nonlocal opp_seq, hist_seq
        oid = f"OPP-{opp_seq:03d}"
        opp_seq += 1
        acc = acc_by_id[account_id]
        is_won = final_stage == "Closed Won"
        is_closed = final_stage in {"Closed Won", "Closed Lost"}

        if final_stage == "Closed Lost":
            reached = ["Prospecting", "Qualified", "Proposal", "Closed Lost"] if rng.random() < 0.65 else ["Prospecting", "Qualified", "Closed Lost"]
        elif final_stage == "Closed Won":
            reached = list(STAGES)
        else:
            idx = STAGES.index(final_stage)
            reached = STAGES[: idx + 1]

        cur_date = created_d
        total_cycle = cycle_days_target or (rng.randint(24, 52) if acc["icp_tier"] == "Tier A" else rng.randint(18, 42))
        per_stage = max(4, total_cycle // max(1, len(reached) - 1))

        for s_idx, s_name in enumerate(reached):
            is_last = s_idx == len(reached) - 1
            if is_last:
                if is_closed:
                    entered = cur_date
                    exited = cur_date.isoformat()
                else:
                    if is_stalled:
                        entered = AS_OF_DATE - timedelta(days=rng.randint(18, 34))
                    else:
                        entered = AS_OF_DATE - timedelta(days=rng.randint(3, 11))
                    if entered < cur_date:
                        entered = cur_date
                    exited = ""
            else:
                entered = cur_date
                dwell = max(3, int(per_stage * rng.uniform(0.7, 1.3)))
                next_d = min(AS_OF_DATE - timedelta(days=2), cur_date + timedelta(days=dwell))
                exited = next_d.isoformat()
                cur_date = next_d

            stage_history.append({
                "history_id": f"HST-{hist_seq:04d}",
                "opp_id": oid,
                "stage_name": s_name,
                "entered_at": entered.isoformat(),
                "exited_at": exited,
            })
            hist_seq += 1

        close_d = cur_date if is_closed else (AS_OF_DATE + timedelta(days=rng.randint(14, 65)))
        opp_row = {
            "opp_id": oid,
            "account_id": account_id,
            "opp_name": f"{acc['account_name']} — {opp_type.replace('_', ' ').title()} Media IO",
            "opp_type": opp_type,
            "stage": final_stage,
            "amount_usd": round(amount_usd, 2),
            "created_date": created_d.isoformat(),
            "close_date": close_d.isoformat(),
            "owner_rep": acc["owner_rep"],
            "is_won": is_won,
            "probability": (
                1.0 if final_stage == "Closed Won" else
                0.0 if final_stage == "Closed Lost" else
                {"Prospecting": 0.15, "Qualified": 0.35, "Proposal": 0.60, "Negotiation": 0.80}[final_stage]
            ),
        }
        opps.append(opp_row)
        return opp_row

    # Closed-Won opportunities for Active Customers (ACC-007 .. ACC-027) -> 46 won deals + 9 pre-launch won deals = 55 campaigns
    won_opps: list[dict[str, Any]] = []
    active_ids = [f"ACC-{i:03d}" for i in range(7, 28)]
    # First wave: Q1-Q3 completed/live campaigns (38 won opps)
    for idx, aid in enumerate(active_ids):
        acc = acc_by_id[aid]
        n_deals = 3 if aid in {"ACC-007", "ACC-008", "ACC-009", "ACC-010", "ACC-011"} else 2
        for d_i in range(n_deals):
            if len(won_opps) >= 46:
                break
            base_month = min(10, 1 + d_i * 3 + (idx % 3))
            created_d = date(2026, base_month, rng.randint(1, 14))
            opp_type = "new_logo" if d_i == 0 else ("expansion" if aid in {"ACC-007", "ACC-008", "ACC-009", "ACC-010", "ACC-011"} else "renewal")
            amt = acc["annual_media_potential_usd"] * rng.uniform(0.16, 0.30)
            if opp_type == "expansion":
                amt *= 1.25
            won = add_opportunity(aid, opp_type, "Closed Won", amt, created_d)
            won_opps.append(won)

    # Second wave: 9 recently Closed Won deals (Nov 2026) still in Signed-to-Live launch pipeline
    launch_acc_ids = ["ACC-012", "ACC-014", "ACC-018", "ACC-022", "ACC-013", "ACC-019", "ACC-021", "ACC-023", "ACC-025"]
    for l_idx, aid in enumerate(launch_acc_ids):
        acc = acc_by_id[aid]
        created_d = date(2026, 10, 1) + timedelta(days=l_idx * 2)
        amt = acc["annual_media_potential_usd"] * rng.uniform(0.18, 0.28)
        won = add_opportunity(aid, "expansion" if l_idx % 2 == 0 else "renewal", "Closed Won", amt, created_d, cycle_days_target=32)
        won_opps.append(won)

    # Open pipeline opportunities (14 open: 8 deliberately stalled >14d, 6 healthy active)
    pipeline_specs = [
        ("ACC-028", "new_logo", "Negotiation", 115000, date(2026, 9, 18), True),
        ("ACC-029", "new_logo", "Proposal", 165000, date(2026, 9, 25), True),
        ("ACC-030", "new_logo", "Negotiation", 195000, date(2026, 10, 2), True),
        ("ACC-031", "new_logo", "Proposal", 130000, date(2026, 10, 4), True),
        ("ACC-032", "new_logo", "Qualified", 175000, date(2026, 10, 6), True),
        ("ACC-033", "new_logo", "Proposal", 88000, date(2026, 10, 1), True),
        ("ACC-034", "new_logo", "Negotiation", 122000, date(2026, 9, 29), True),
        ("ACC-008", "expansion", "Proposal", 148000, date(2026, 10, 8), True),
        ("ACC-035", "new_logo", "Qualified", 96000, date(2026, 11, 2), False),
        ("ACC-007", "expansion", "Negotiation", 210000, date(2026, 11, 5), False),
        ("ACC-009", "expansion", "Proposal", 160000, date(2026, 11, 7), False),
        ("ACC-010", "expansion", "Qualified", 140000, date(2026, 11, 10), False),
        ("ACC-011", "expansion", "Proposal", 112000, date(2026, 11, 12), False),
        ("ACC-001", "new_logo", "Prospecting", 135000, date(2026, 11, 15), False),
    ]
    for aid, otype, stg, amt, cd, stalled in pipeline_specs:
        add_opportunity(aid, otype, stg, amt, cd, is_stalled=stalled)

    # Closed Lost opportunities (11 realistic losses for accurate win rate ~70% late / ~38-45% overall)
    lost_ids = ["ACC-036", "ACC-037", "ACC-038", "ACC-039", "ACC-040", "ACC-041", "ACC-042", "ACC-014", "ACC-017", "ACC-026", "ACC-033"]
    for idx, aid in enumerate(lost_ids):
        acc = acc_by_id[aid]
        created_d = date(2026, 2 + (idx % 8), rng.randint(1, 20))
        add_opportunity(aid, "new_logo", "Closed Lost", acc["annual_media_potential_usd"] * 0.22, created_d)

    # 11. Campaigns (55), 12. Creative Asset Requirements (220), 13. Launch Events (~220), 14. Delivery (~1,800)
    campaigns: list[dict[str, Any]] = []
    assets: list[dict[str, Any]] = []
    launch_events: list[dict[str, Any]] = []
    delivery: list[dict[str, Any]] = []

    asset_seq = 1
    event_seq = 1
    del_seq = 1
    asset_types = ["creative_spec", "tracking_pixel", "landing_url", "brand_approval"]

    for c_idx, opp in enumerate(won_opps):
        cid = f"CMP-{c_idx + 1:03d}"
        acc = acc_by_id[opp["account_id"]]
        seg = seg_by_id[acc["primary_segment_id"]]
        is_prelaunch = c_idx >= 46
        signed_d = date.fromisoformat(opp["close_date"])
        if is_prelaunch:
            signed_d = AS_OF_DATE - timedelta(days=rng.randint(6, 19))
        target_launch = signed_d + timedelta(days=10)

        # Planted Scenario 1: Hotel & Resort suffers creative/tracking bottlenecks (~15-19d) vs Airlines (~7-9d)
        if acc["vertical"] == "Hotel & Resort":
            s2l_days = rng.randint(14, 21)
        elif acc["vertical"] in {"Airline", "Travel Fintech"}:
            s2l_days = rng.randint(6, 10)
        else:
            s2l_days = rng.randint(8, 13)

        if is_prelaunch:
            actual_launch = None
            status = "Blocked" if (acc["vertical"] == "Hotel & Resort" or c_idx in {50, 52}) else "Ready to Traffic"
            end_d = target_launch + timedelta(days=45)
        else:
            actual_launch = signed_d + timedelta(days=s2l_days)
            if actual_launch > AS_OF_DATE - timedelta(days=5):
                actual_launch = AS_OF_DATE - timedelta(days=14)
                signed_d = actual_launch - timedelta(days=s2l_days)
                target_launch = signed_d + timedelta(days=10)
            flight_days = rng.choice([42, 56, 70, 84])
            end_d = actual_launch + timedelta(days=flight_days)
            status = "Completed" if end_d < AS_OF_DATE else "Live"

        campaigns.append({
            "campaign_id": cid,
            "opp_id": opp["opp_id"],
            "account_id": acc["account_id"],
            "segment_id": seg["segment_id"],
            "campaign_name": f"{acc['account_name']} — {seg['segment_name'].split('(')[0].strip()}",
            "status": status,
            "booked_budget_usd": opp["amount_usd"],
            "signed_date": signed_d.isoformat(),
            "target_launch_date": target_launch.isoformat(),
            "actual_launch_date": actual_launch.isoformat() if actual_launch else "",
            "end_date": end_d.isoformat(),
            "owner_ad_ops": ["Tessa Keller", "Samir Patel", "Chloe O'Connor"][c_idx % 3],
        })

        # Creative & tracking requirements (4 per campaign)
        for a_type in asset_types:
            due_d = signed_d + timedelta(days=5 if a_type in {"creative_spec", "landing_url"} else 7)
            if is_prelaunch:
                if status == "Blocked" and a_type in {"creative_spec", "tracking_pixel"}:
                    a_status = "Missing" if a_type == "creative_spec" else "Pending QA"
                    comp_d = ""
                    blocker = (
                        "Advertiser agency submitted desktop banner without 320x50 mobile app native spec."
                        if a_type == "creative_spec"
                        else "Booking confirmation conversion pixel not firing on partner checkout test."
                    )
                elif status == "Ready to Traffic" and a_type == "brand_approval":
                    a_status = "Pending QA"
                    comp_d = ""
                    blocker = "Awaiting final legal disclaimer sign-off from advertiser brand team."
                else:
                    a_status = "Approved"
                    comp_d = min(AS_OF_DATE, signed_d + timedelta(days=4)).isoformat()
                    blocker = ""
            else:
                a_status = "Approved"
                delay_extra = (s2l_days - 8) if (acc["vertical"] == "Hotel & Resort" and a_type in {"creative_spec", "tracking_pixel"}) else 0
                comp_d = min(actual_launch - timedelta(days=1), due_d + timedelta(days=max(0, delay_extra))).isoformat()
                blocker = (
                    "Late mobile native creative revision"
                    if delay_extra > 3 and a_type == "creative_spec"
                    else ("Tracking pixel verification delay" if delay_extra > 3 and a_type == "tracking_pixel" else "")
                )

            assets.append({
                "asset_id": f"AST-{asset_seq:04d}",
                "campaign_id": cid,
                "asset_type": a_type,
                "status": a_status,
                "due_date": due_d.isoformat(),
                "completed_date": comp_d,
                "blocker_reason": blocker,
            })
            asset_seq += 1

        # Launch events
        milestones = [("signed", signed_d, "Sales"), ("handoff_complete", signed_d + timedelta(days=2), "Sales")]
        if not is_prelaunch:
            milestones += [
                ("assets_ready", actual_launch - timedelta(days=2), "Ad Ops"),
                ("trafficked", actual_launch - timedelta(days=1), "Ad Ops"),
                ("live", actual_launch, "Ad Ops"),
            ]
        elif status == "Ready to Traffic":
            milestones.append(("assets_ready", min(AS_OF_DATE, signed_d + timedelta(days=6)), "Ad Ops"))

        for m_name, m_d, owner_t in milestones:
            launch_events.append({
                "event_id": f"EVT-{event_seq:04d}",
                "campaign_id": cid,
                "milestone": m_name,
                "event_timestamp": f"{m_d.isoformat()} 10:00:00",
                "owner_team": owner_t,
            })
            event_seq += 1

        # Campaign delivery (weekly grain for Live & Completed campaigns)
        if actual_launch:
            effective_end = min(end_d, AS_OF_DATE)
            total_days = max(7, (end_d - actual_launch).days)
            elapsed_days = max(7, (effective_end - actual_launch).days)
            n_weeks = max(1, elapsed_days // 7)
            is_star_expander = acc["account_id"] in {"ACC-007", "ACC-008", "ACC-009", "ACC-010", "ACC-011"}
            is_underpacer = acc["account_id"] in {"ACC-014", "ACC-025", "ACC-026"}
            pacing_factor = rng.uniform(0.95, 1.02) if is_star_expander else (rng.uniform(0.68, 0.79) if is_underpacer else rng.uniform(0.86, 0.98))
            target_elapsed_spend = opp["amount_usd"] * min(1.0, elapsed_days / total_days) * pacing_factor
            weekly_spend_base = target_elapsed_spend / n_weeks

            for w in range(n_weeks):
                rep_d = actual_launch + timedelta(days=w * 7)
                spend = round(weekly_spend_base * rng.uniform(0.90, 1.10), 2)
                cpm = seg["benchmark_cpm"] * rng.uniform(0.92, 1.08)
                impr = max(1000, int((spend / cpm) * 1000))
                ctr_mult = 1.24 if is_star_expander else (0.85 if is_underpacer else 1.0)
                clicks = max(10, int(impr * seg["benchmark_ctr"] * ctr_mult * rng.uniform(0.92, 1.08)))
                cvr_mult = 1.32 if is_star_expander else (0.82 if is_underpacer else 1.0)
                convs = max(1, int(clicks * seg["benchmark_cvr"] * cvr_mult * rng.uniform(0.90, 1.12)))
                abv = seg["avg_booking_value"] * (1.18 if is_star_expander else 1.0)
                booking_val = round(convs * abv, 2)
                delivery.append({
                    "delivery_id": f"DLV-{del_seq:05d}",
                    "campaign_id": cid,
                    "segment_id": seg["segment_id"],
                    "report_date": rep_d.isoformat(),
                    "impressions": impr,
                    "clicks": clicks,
                    "conversions": convs,
                    "spend_usd": spend,
                    "attributed_booking_value_usd": booking_val,
                })
                del_seq += 1

    # 15. Revenue Targets (60 rows: 12 months x 5 verticals, calibrated so YTD attainment ~92-98%)
    vertical_monthly_targets = {
        "DMO": 105000.0,
        "Hotel & Resort": 145000.0,
        "Airline": 155000.0,
        "Cruise & Mobility": 100000.0,
        "Travel Fintech": 115000.0,
    }
    targets: list[dict[str, Any]] = []
    t_seq = 1
    for m in range(1, 13):
        m_start = date(2026, m, 1)
        q_str = _quarter(m_start)
        ramp = 0.85 + (m * 0.03)
        for v in VERTICALS:
            t_rev = round(vertical_monthly_targets[v] * ramp, 2)
            targets.append({
                "target_id": f"TGT-{t_seq:03d}",
                "month_start": m_start.isoformat(),
                "quarter": q_str,
                "vertical": v,
                "target_revenue_usd": t_rev,
                "target_pipeline_usd": round(t_rev * 3.2, 2),
            })
            t_seq += 1

    # 16. Product Opportunities (12 RICE-scored roadmap items)
    product_opps = [
        {
            "product_opp_id": "POPP-01",
            "title": "Automated Creative Spec Validator & Pacing Alerts",
            "product_area": "Ad Ops & Trafficking",
            "summary": "Pre-flight creative dimension/format checker at Sales handoff plus automated under-pacing alerts for Account Managers.",
            "reach": 9,
            "impact": 3.0,
            "confidence": 0.90,
            "effort": 2.0,
            "status": "Planned (Q1)",
            "target_release": "2026.12",
        },
        {
            "product_opp_id": "POPP-02",
            "title": "Self-Serve Booking Pixel Diagnostics Sandbox",
            "product_area": "Reporting & Attribution",
            "summary": "Live test tool for advertiser dev teams to validate partner checkout conversion pixels before campaign launch.",
            "reach": 8,
            "impact": 3.0,
            "confidence": 0.85,
            "effort": 2.5,
            "status": "In Discovery",
            "target_release": "2027.01",
        },
        {
            "product_opp_id": "POPP-03",
            "title": "Interactive Advertiser Media Plan Link Export",
            "product_area": "Campaign Buying",
            "summary": "Shareable read-only scenario brief with transparent CPM/CVR assumptions for AE pitches.",
            "reach": 8,
            "impact": 2.5,
            "confidence": 0.90,
            "effort": 2.0,
            "status": "Planned (Q1)",
            "target_release": "2026.12",
        },
        {
            "product_opp_id": "POPP-04",
            "title": "Origin-Destination Route Search Spike Alerts",
            "product_area": "Targeting & Audience Data",
            "summary": "Automated weekly alert when destination search volume rises >25% YoY for target accounts.",
            "reach": 7,
            "impact": 2.5,
            "confidence": 0.85,
            "effort": 1.5,
            "status": "Shipped",
            "target_release": "2026.11",
        },
        {
            "product_opp_id": "POPP-05",
            "title": "Multi-Currency Insertion Order & Co-Op Billing Split",
            "product_area": "Campaign Buying",
            "summary": "Support CAD/EUR billing and split invoicing between DMOs and local hotel co-op partners.",
            "reach": 5,
            "impact": 2.0,
            "confidence": 0.75,
            "effort": 3.5,
            "status": "Backlog",
            "target_release": "2027.02",
        },
        {
            "product_opp_id": "POPP-06",
            "title": "CRM Bi-Directional Signal Sync (Draft-Only)",
            "product_area": "Demand Gen Tools",
            "summary": "Sync approved AI outreach drafts and buying-signal citations into rep CRM views without auto-sending.",
            "reach": 7,
            "impact": 2.0,
            "confidence": 0.80,
            "effort": 2.5,
            "status": "In Discovery",
            "target_release": "2027.01",
        },
        {
            "product_opp_id": "POPP-07",
            "title": "Closed-Loop Incrementality Holdout Templates",
            "product_area": "Reporting & Attribution",
            "summary": "Geo-holdout campaign templates for enterprise airline and hotel advertisers demanding incrementality proof.",
            "reach": 6,
            "impact": 3.0,
            "confidence": 0.70,
            "effort": 4.0,
            "status": "Backlog",
            "target_release": "2027.02",
        },
        {
            "product_opp_id": "POPP-08",
            "title": "Dynamic Flight Price Overlay in Native App Units",
            "product_area": "Campaign Buying",
            "summary": "Inject live route lead-in fares into native search placements to boost CTR.",
            "reach": 6,
            "impact": 2.5,
            "confidence": 0.75,
            "effort": 3.0,
            "status": "Planned (Q1)",
            "target_release": "2027.01",
        },
        {
            "product_opp_id": "POPP-09",
            "title": "Automated Sales-to-Ad-Ops Kickoff Packet",
            "product_area": "Ad Ops & Trafficking",
            "summary": "Auto-assemble IO terms, target segment, and creative checklist the moment an opportunity hits Closed Won.",
            "reach": 9,
            "impact": 2.5,
            "confidence": 0.90,
            "effort": 1.5,
            "status": "Shipped",
            "target_release": "2026.11",
        },
        {
            "product_opp_id": "POPP-10",
            "title": "Audience Frequency Cap Controls by Partner Surface",
            "product_area": "Targeting & Audience Data",
            "summary": "Per-partner impression frequency capping across consumer app and white-label bank portals.",
            "reach": 6,
            "impact": 1.5,
            "confidence": 0.85,
            "effort": 2.0,
            "status": "Backlog",
            "target_release": "2027.02",
        },
        {
            "product_opp_id": "POPP-11",
            "title": "Spanish & French Localized Creative Preview",
            "product_area": "Campaign Buying",
            "summary": "Preview bilingual travel ads for Canadian and Latin American resort advertisers.",
            "reach": 4,
            "impact": 1.5,
            "confidence": 0.80,
            "effort": 2.0,
            "status": "Backlog",
            "target_release": "2027.03",
        },
        {
            "product_opp_id": "POPP-12",
            "title": "Automated Experiment Power Calculator Guardrails",
            "product_area": "Demand Gen Tools",
            "summary": "Require minimum sample size calculation before launching outbound channel tests.",
            "reach": 5,
            "impact": 1.5,
            "confidence": 0.95,
            "effort": 1.0,
            "status": "Planned (Q1)",
            "target_release": "2026.12",
        },
    ]

    # 17. Customer Feedback (35 items — including planted themes, duplicate account check, ESCALATE NOW, vague items)
    feedback_specs = [
        # Theme 1: Creative spec & pacing alert friction (4 distinct accounts + 1 duplicate from ACC-008!)
        ("FB-M001", "ACC-008", "POPP-01", "Ad Ops", "Tessa (Ad Ops)", "bug", "Ad Ops & Trafficking", "high", False, False, "", "Azure Bay Resorts' agency uploaded desktop banners missing the 320x50 mobile app native spec again, adding 5 days to launch."),
        ("FB-M002", "ACC-012", "POPP-01", "Account Mgmt", "Maya (Sales)", "feature_request", "Ad Ops & Trafficking", "high", False, False, "", "Meridian Peak Hospitality asked for automated creative spec checks at handoff and daily under-pacing alerts before mid-flight."),
        ("FB-M003", "ACC-018", "POPP-01", "Ad Ops", "Samir (Ad Ops)", "feature_request", "Ad Ops & Trafficking", "medium", False, False, "", "Pacific Crest Hotels wants instant creative validation on upload instead of 3-day email back-and-forth with Ad Ops."),
        ("FB-M004", "ACC-022", "POPP-01", "Sales", "Devon (Sales)", "feature_request", "Ad Ops & Trafficking", "high", False, False, "", "Golden Dunes Resorts delayed Q4 renewal sign-off until we confirm automated pacing alerts and faster creative QA."),
        ("FB-M005", "ACC-008", "POPP-01", "Sales", "Elena (Sales)", "feature_request", "Ad Ops & Trafficking", "medium", False, False, "", "Azure Bay Resorts raised creative spec validation a second time on their QBR call—manual rework hurts launch timing."),
        # Theme 2: Conversion pixel testing / attribution debugging (3 distinct accounts)
        ("FB-M006", "ACC-007", "POPP-02", "Ad Ops", "Chloe (Ad Ops)", "feature_request", "Reporting & Attribution", "high", False, False, "", "AeroNova Airlines dev team needs a self-serve pixel test sandbox so they don't wait on Ad Ops calls to verify booking events."),
        ("FB-M007", "ACC-013", "POPP-02", "Sales", "Marcus (Sales)", "feature_request", "Reporting & Attribution", "medium", False, False, "", "Vanguard Jetways asked for automated booking-pixel validation during pre-launch QA."),
        ("FB-M008", "ACC-029", "POPP-02", "Sales", "Maya (Sales)", "question", "Reporting & Attribution", "high", False, False, "", "Prospect Coral Reef Resorts (final proposal stage) asks whether their engineering team can self-test conversion pixels."),
        # Theme 3: Shareable media plan brief (3 distinct accounts)
        ("FB-M009", "ACC-010", "POPP-03", "Sales", "Devon (Sales)", "feature_request", "Campaign Buying", "medium", False, False, "", "Harborline Cruises CMO wants a clean shareable media plan PDF/link showing CPM/CVR assumptions for board approval."),
        ("FB-M010", "ACC-011", "POPP-03", "Sales", "Elena (Sales)", "feature_request", "Campaign Buying", "medium", False, False, "", "Visit Emerald Coast DMO requested an advertiser-ready scenario brief they can forward to regional tourism directors."),
        ("FB-M011", "ACC-028", "POPP-03", "Sales", "Marcus (Sales)", "feature_request", "Campaign Buying", "high", False, False, "", "Prospect Summit Valley Tourism wants transparent low/base/high booking scenarios in writing before signing the IO."),
        # Urgent Production Outage -> ESCALATE NOW!
        ("FB-M012", "ACC-009", "POPP-02", "Support", "Riley (Support)", "bug", "Reporting & Attribution", "high", True, False, "", "URGENT: CompassPay Travel Rewards conversion attribution dashboard has returned HTTP 500 errors since 07:30 UTC; live Q4 campaign reporting is completely down."),
        # Vague items -> needs_clarification=True!
        ("FB-M013", "ACC-014", "", "Support", "Jordan (Support)", "other", "Unclear", "low", False, True, "Which reporting metric or campaign screen is affected, and what error or discrepancy did Suncrest Vacation Villas see?", "Suncrest Vacation Villas said the campaign numbers thing looks weird."),
        ("FB-M014", "ACC-026", "", "Sales", "Maya (Sales)", "other", "Unclear", "low", False, True, "Which specific placement, billing term, or workflow does ClearRoute Car Rentals want updated?", "ClearRoute Car Rentals asked if we can change it before next week."),
        # Theme 4: Multi-currency & Co-op billing (2 distinct accounts)
        ("FB-M015", "ACC-019", "POPP-05", "Sales", "Devon (Sales)", "feature_request", "Campaign Buying", "medium", False, False, "", "BlueHorizon Voyages wants EUR invoicing for European Mediterranean cruise campaigns."),
        ("FB-M016", "ACC-040", "POPP-05", "Sales", "Elena (Sales)", "feature_request", "Campaign Buying", "low", False, False, "", "Maple Leaf Inns asked whether CAD billing and regional co-op invoice splits are supported."),
        # Theme 5: Incrementality holdout testing (3 distinct accounts)
        ("FB-M017", "ACC-007", "POPP-07", "Account Mgmt", "Maya (Sales)", "feature_request", "Reporting & Attribution", "medium", False, False, "", "AeroNova Airlines analytics lead requested geo-holdout incrementality tests for 2027 annual upfront negotiations."),
        ("FB-M018", "ACC-024", "POPP-07", "Sales", "Marcus (Sales)", "feature_request", "Reporting & Attribution", "medium", False, False, "", "NorthStar Aviation wants standardized holdout groups to verify incremental bookings above organic search."),
        ("FB-M019", "ACC-030", "POPP-07", "Sales", "Devon (Sales)", "question", "Reporting & Attribution", "high", False, False, "", "Prospect SilverWing Airlines asked how Meridian validates incremental ROAS beyond last-touch clicks."),
        # Theme 6: Dynamic fare overlay (2 distinct accounts)
        ("FB-M020", "ACC-020", "POPP-08", "Sales", "Elena (Sales)", "feature_request", "Campaign Buying", "medium", False, False, "", "SkyBridge Express wants live lead-in nonstop fares displayed inside mobile app native cards."),
        ("FB-M021", "ACC-006", "POPP-08", "Sales", "Marcus (Sales)", "feature_request", "Campaign Buying", "medium", False, False, "", "Cobalt Sky Regional Air asked if seasonal route promo fares can update dynamically in ad creative."),
        # Additional realistic items to reach 35
        ("FB-M022", "ACC-015", "POPP-10", "Ad Ops", "Tessa (Ad Ops)", "feature_request", "Targeting & Audience Data", "low", False, False, "", "MetroDrive Mobility wants stricter 3x/week frequency caps across white-label airline checkout placements."),
        ("FB-M023", "ACC-016", "POPP-10", "Account Mgmt", "Chloe (Ad Ops)", "feature_request", "Targeting & Audience Data", "low", False, False, "", "ShieldTrip Insurance requested partner-specific frequency capping controls in campaign setup."),
        ("FB-M024", "ACC-021", "POPP-06", "Sales", "Maya (Sales)", "feature_request", "Demand Gen Tools", "medium", False, False, "", "Sales team wants approved AI outreach drafts for Travel Fintech prospects pushed cleanly into CRM notes."),
        ("FB-M025", "ACC-032", "POPP-06", "Sales", "Devon (Sales)", "feature_request", "Demand Gen Tools", "low", False, False, "", "Rep requested one-click copy of cited buying signals when prepping JetSet Loyalty Bank discovery calls."),
        ("FB-M026", "ACC-017", "POPP-04", "Account Mgmt", "Elena (Sales)", "question", "Targeting & Audience Data", "low", False, False, "", "Visit Coastal Pines loved the Pacific Northwest search spike alert and asked if they can filter alerts by origin DMA."),
        ("FB-M027", "ACC-023", "POPP-04", "Sales", "Marcus (Sales)", "feature_request", "Targeting & Audience Data", "low", False, False, "", "Visit Canyonlands Collective wants weekly YoY destination search alerts exported to CSV."),
        ("FB-M028", "ACC-025", "POPP-01", "Ad Ops", "Samir (Ad Ops)", "bug", "Ad Ops & Trafficking", "medium", False, False, "", "Driftwood Boutique Inns' campaign under-paced by 24% in week 2 before anyone noticed because no pacing alert fired."),
        ("FB-M029", "ACC-027", "POPP-09", "Ad Ops", "Tessa (Ad Ops)", "question", "Ad Ops & Trafficking", "low", False, False, "", "FlexFare Protection Co. onboarding went smoothly with the new kickoff packet; team asked if legal addenda can attach automatically."),
        ("FB-M030", "ACC-031", "POPP-03", "Sales", "Devon (Sales)", "question", "Campaign Buying", "medium", False, False, "", "Seascape Cruise Lines asked for 90-150 day booking window sensitivity assumptions in their media plan proposal."),
        ("FB-M031", "ACC-034", "POPP-11", "Sales", "Elena (Sales)", "feature_request", "Campaign Buying", "low", False, False, "", "Timberline Lodge Group wants bilingual English/French preview support for Canadian ski travelers."),
        ("FB-M032", "ACC-035", "POPP-01", "Sales", "Maya (Sales)", "bug", "Ad Ops & Trafficking", "medium", False, False, "", "Atlas Urban Stays had trouble finding exact mobile banner file-size limits in our onboarding checklist."),
        ("FB-M033", "ACC-002", "POPP-03", "Sales", "Marcus (Sales)", "question", "Campaign Buying", "medium", False, False, "", "Solstice Resorts Group asked how our Luxury Beachfront benchmark CVR compares to Q4 peak holiday weeks."),
        ("FB-M034", "ACC-012", "POPP-02", "Support", "Riley (Support)", "bug", "Reporting & Attribution", "medium", False, False, "", "Meridian Peak Hospitality reported a 6-hour lag in yesterday's attributed booking count refresh."),
        ("FB-M035", "ACC-009", "POPP-12", "Sales", "Devon (Sales)", "feature_request", "Demand Gen Tools", "low", False, False, "", "RevOps requested automatic sample-size warnings whenever a channel outreach test has fewer than 150 accounts per arm."),
    ]
    feedback_rows: list[dict[str, Any]] = []
    for f_idx, (fid, aid, popp_id, team, sub_by, ftype, area, urg, esc, clar, cq, ftext) in enumerate(feedback_specs):
        f_date = AS_OF_DATE - timedelta(days=rng.randint(1, 28))
        feedback_rows.append({
            "feedback_id": fid,
            "account_id": aid,
            "product_opp_id": popp_id,
            "submitted_by": sub_by,
            "submitted_by_team": team,
            "feedback_type": ftype,
            "product_area": area,
            "urgency": urg,
            "escalate_now": esc,
            "needs_clarification": clar,
            "clarifying_question": cq,
            "feedback_text": ftext,
            "created_date": f_date.isoformat(),
        })

    # Shipped Releases JSON (Meridian Travel Media)
    shipped_releases = [
        {
            "release_id": "REL-2026-11",
            "company": "Meridian Travel Media (fictional B2B travel media network)",
            "release": "2026.11",
            "release_date": "2026-11-20",
            "changes": [
                {
                    "id": "MTM-301",
                    "title": "Automated Sales-to-Ad-Ops Kickoff Packet",
                    "type": "feature",
                    "product_area": "Ad Ops & Trafficking",
                    "description": "When an opportunity transitions to Closed Won, GrowthPilot automatically generates a standardized kickoff packet containing IO budget, flight dates, audience segment, and the 4-item launch readiness checklist.",
                    "customers_affected": "All Sales, Account Management, and Ad Operations teams",
                    "configuration_required": "No. Enabled automatically for all newly closed-won opportunities.",
                    "internal_only": False,
                },
                {
                    "id": "MTM-304",
                    "title": "Origin-Destination Search Spike Alerts",
                    "type": "feature",
                    "product_area": "Targeting & Audience Data",
                    "description": "Account Executives and Growth PMs receive weekly alerts when first-party destination search intent increases by more than 25% YoY for mapped ICP accounts.",
                    "customers_affected": "DMO, Hotel & Resort, and Airline vertical pods",
                    "configuration_required": "Yes. Pod leads select target audience segments in Demand Gen Settings. Default is off.",
                    "internal_only": False,
                },
                {
                    "id": "MTM-309",
                    "title": "Partner Portal Conversion Pixel Diagnostics Beta",
                    "type": "improvement",
                    "product_area": "Reporting & Attribution",
                    "description": "Advertiser technical teams can validate checkout booking pixels in a staging test mode prior to campaign trafficking.",
                    "customers_affected": "",
                    "configuration_required": "",
                    "internal_only": False,
                },
                {
                    "id": "MTM-312",
                    "title": "Fix: Multi-Week Campaign Pacing Rollup Double-Count",
                    "type": "fix",
                    "product_area": "Reporting & Attribution",
                    "description": "Fixed a warehouse aggregation bug that double-counted attributed booking value when a campaign switched audience segments mid-flight.",
                    "customers_affected": "Advertisers with mid-flight audience modifications",
                    "configuration_required": "No",
                    "internal_only": False,
                },
                {
                    "id": "MTM-315",
                    "title": "Warehouse Partition Compaction for Delivery Tables",
                    "type": "improvement",
                    "product_area": "Platform Infrastructure",
                    "description": "Migrated daily delivery ingestion to clustered Parquet partitions to reduce warehouse query scan costs by 35%.",
                    "customers_affected": "None directly",
                    "configuration_required": "No",
                    "internal_only": True,
                },
            ],
        }
    ]

    datasets = {
        "advertiser_accounts": accounts,
        "account_contacts": contacts,
        "buying_signals": signals,
        "growth_experiments": experiments,
        "outreach_activities": outreach_rows,
        "meetings": meetings_rows,
        "sales_opportunities": opps,
        "opportunity_stage_history": stage_history,
        "revenue_targets": targets,
        "audience_segments": segments_rows,
        "search_booking_demand": demand_rows,
        "campaigns": campaigns,
        "creative_asset_requirements": assets,
        "campaign_launch_events": launch_events,
        "campaign_delivery_daily": delivery,
        "product_opportunities": product_opps,
        "customer_feedback": feedback_rows,
    }

    MERIDIAN_DIR.mkdir(parents=True, exist_ok=True)
    for table_name, rows in datasets.items():
        _write_csv(f"{table_name}.csv", rows)

    with open(MERIDIAN_DIR / "shipped_releases.json", "w", encoding="utf-8") as f:
        json.dump(shipped_releases, f, indent=2)

    build_duckdb(datasets)
    return datasets


def build_duckdb(datasets: dict[str, list[dict[str, Any]]] | None = None) -> None:
    import duckdb

    if DUCKDB_PATH.exists():
        DUCKDB_PATH.unlink()

    con = duckdb.connect(str(DUCKDB_PATH))
    table_names = list(datasets.keys()) if datasets else [p.stem for p in sorted(CSV_DIR.glob("*.csv"))]
    for name in table_names:
        csv_path = CSV_DIR / f"{name}.csv"
        con.execute(f"CREATE TABLE {name} AS SELECT * FROM read_csv_auto('{csv_path.as_posix()}', header=true)")

    # BigQuery compatibility helper macro for DuckDB
    con.execute(
        "CREATE OR REPLACE MACRO safe_divide(a, b) AS CASE WHEN b IS NULL OR b = 0 THEN NULL ELSE CAST(a AS DOUBLE) / CAST(b AS DOUBLE) END"
    )
    con.close()


if __name__ == "__main__":
    data = generate_all()
    total = sum(len(v) for v in data.values())
    print(f"Generated Meridian Travel Media dataset: {len(data)} tables, {total} total rows.")
    for k, v in data.items():
        print(f"  - {k}: {len(v)} rows")
    print(f"DuckDB written to: {DUCKDB_PATH}")
