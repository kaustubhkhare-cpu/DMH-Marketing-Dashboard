"""
Generate realistic 35-day sample data for Google Ads and Meta Ads.

Run: python generate_sample_data.py

Creates:
  data/sample/google_ads_sample.csv
  data/sample/meta_ads_sample.csv

Uses stdlib only (csv, random, datetime) — no external dependencies.

The data is designed to trigger several alerts and recommendations so
you can see the full dashboard in action immediately after loading.
"""

import csv
import random
from datetime import date, timedelta
from pathlib import Path

random.seed(42)

SAMPLE_DIR = Path(__file__).parent / "data" / "sample"
SAMPLE_DIR.mkdir(parents=True, exist_ok=True)

END_DATE = date(2026, 4, 18)
START_DATE = END_DATE - timedelta(days=34)
DATES = [START_DATE + timedelta(days=i) for i in range(35)]


def noisy(base: float, pct: float = 0.2) -> float:
    return max(0.0, base * (1 + random.uniform(-pct, pct)))


# ── Google Ads ────────────────────────────────────────────────────────────────

GOOGLE_CAMPAIGNS = [
    {
        "campaign_id": "111111111",
        "campaign_name": "Brand Search",
        "ad_group_id": "211111111",
        "ad_group": "Brand Keywords",
        "base_spend": 180,
        "base_impressions": 4500,
        "base_ctr": 4.8,
        "base_conv_rate": 8.5,
        "base_avg_order": 120,
        "objective": "Search",
    },
    {
        "campaign_id": "222222222",
        "campaign_name": "Non-Brand Search",
        "ad_group_id": "222211111",
        "ad_group": "General Keywords",
        "base_spend": 420,
        "base_impressions": 18000,
        "base_ctr": 2.3,
        "base_conv_rate": 3.8,
        "base_avg_order": 95,
        "objective": "Search",
    },
    {
        "campaign_id": "333333333",
        "campaign_name": "Performance Max",
        "ad_group_id": "333311111",
        "ad_group": "All Products",
        "base_spend": 310,
        "base_impressions": 25000,
        "base_ctr": 1.2,
        "base_conv_rate": 2.5,
        "base_avg_order": 85,
        "objective": "Performance Max",
    },
    {
        "campaign_id": "444444444",
        "campaign_name": "Competitor Keywords",
        "ad_group_id": "444411111",
        "ad_group": "Competitor Terms",
        "base_spend": 95,
        "base_impressions": 6000,
        "base_ctr": 1.8,
        "base_conv_rate": 1.2,
        "base_avg_order": 75,
        "objective": "Search",
    },
]


def generate_google_rows():
    rows = []
    headers = [
        "Day", "Campaign", "Campaign ID", "Ad group", "Ad group ID",
        "Campaign type", "Clicks", "Impr.", "Cost", "Conversions", "Conv. value",
    ]
    rows.append(headers)

    for camp in GOOGLE_CAMPAIGNS:
        for day_idx, d in enumerate(DATES):
            # CPA spike in last 5 days for Non-Brand Search
            spike = 1.8 if (camp["campaign_name"] == "Non-Brand Search" and day_idx >= 30) else 1.0
            # Upward trend for Brand Search
            trend = 1 + day_idx * 0.005 if camp["campaign_name"] == "Brand Search" else 1.0

            impressions = max(1, int(noisy(camp["base_impressions"] * trend)))
            ctr = noisy(camp["base_ctr"], 0.15) / 100
            clicks = max(1, int(impressions * ctr))

            # Derive CPC from base values
            base_cpc = camp["base_spend"] / max(1, camp["base_impressions"] * camp["base_ctr"] / 100)
            spend = round(clicks * noisy(base_cpc, 0.1) * spike, 2)

            conv_rate = noisy(camp["base_conv_rate"], 0.2) / 100 / spike
            conversions = round(clicks * conv_rate, 2)
            conv_value = round(conversions * noisy(camp["base_avg_order"], 0.15), 2)

            rows.append([
                d.strftime("%Y-%m-%d"),
                camp["campaign_name"],
                camp["campaign_id"],
                camp["ad_group"],
                camp["ad_group_id"],
                camp["objective"],
                int(clicks),
                impressions,
                spend,
                round(conversions, 2),
                conv_value,
            ])
    return rows


# ── Meta Ads ──────────────────────────────────────────────────────────────────

META_CAMPAIGNS = [
    {
        "campaign_id": "555555555",
        "campaign_name": "Retargeting - Website Visitors",
        "ad_set_id": "655555555",
        "ad_set_name": "30-Day Visitors",
        "objective": "CONVERSIONS",
        "base_spend": 160,
        "base_impressions": 8000,
        "base_reach": 2500,
        "base_frequency": 3.2,
        "base_ctr": 2.5,
        "base_conv_rate": 5.0,
        "base_avg_order": 110,
    },
    {
        "campaign_id": "666666666",
        "campaign_name": "LAL Prospecting 1-3%",
        "ad_set_id": "766666666",
        "ad_set_name": "Lookalike 1-3% - US",
        "objective": "CONVERSIONS",
        "base_spend": 280,
        "base_impressions": 35000,
        "base_reach": 18000,
        "base_frequency": 1.9,
        "base_ctr": 1.2,
        "base_conv_rate": 2.2,
        "base_avg_order": 95,
    },
    {
        "campaign_id": "777777777",
        "campaign_name": "Broad Awareness - US",
        "ad_set_id": "877777777",
        "ad_set_name": "Interest Targeting",
        "objective": "REACH",
        "base_spend": 180,
        "base_impressions": 55000,
        "base_reach": 35000,
        "base_frequency": 1.6,
        "base_ctr": 0.6,
        "base_conv_rate": 0.8,
        "base_avg_order": 70,
    },
    {
        "campaign_id": "888888888",
        "campaign_name": "Lead Gen - Download",
        "ad_set_id": "988888888",
        "ad_set_name": "Lead Form - All Audiences",
        "objective": "LEAD_GENERATION",
        "base_spend": 220,
        "base_impressions": 20000,
        "base_reach": 12000,
        "base_frequency": 1.8,
        "base_ctr": 1.5,
        "base_conv_rate": 3.5,
        "base_avg_order": 0,
    },
]


def generate_meta_rows():
    rows = []
    headers = [
        "Day", "Campaign name", "Campaign ID", "Ad Set Name", "Ad Set ID",
        "Campaign objective", "Amount Spent (USD)", "Impressions", "Reach",
        "Frequency", "Link Clicks", "Results", "Purchases conversion value",
    ]
    rows.append(headers)

    for camp in META_CAMPAIGNS:
        for day_idx, d in enumerate(DATES):
            # Retargeting: frequency climbs in last 10 days (fatigue)
            freq_factor = 1.0
            if camp["campaign_name"] == "Retargeting - Website Visitors" and day_idx >= 25:
                freq_factor = 1 + (day_idx - 25) * 0.06

            # LAL Prospecting: scaling, spend + conversions grow together
            scale = 1.0
            if camp["campaign_name"] == "LAL Prospecting 1-3%" and day_idx >= 20:
                scale = 1.0 + (day_idx - 20) * 0.015

            impressions = max(1, int(noisy(camp["base_impressions"] * scale)))
            reach = max(1, int(noisy(camp["base_reach"] * scale)))
            frequency = round(noisy(camp["base_frequency"] * freq_factor, 0.1), 2)

            ctr = noisy(camp["base_ctr"], 0.2) / 100
            if frequency > 3.0:
                ctr = ctr * (3.0 / frequency) * 0.85

            clicks = max(1, int(impressions * ctr))
            spend = round(noisy(camp["base_spend"] * scale, 0.15), 2)

            conv_rate = noisy(camp["base_conv_rate"], 0.2) / 100
            conversions = round(clicks * conv_rate, 2)
            conv_value = round(
                conversions * noisy(camp["base_avg_order"], 0.15), 2
            ) if camp["base_avg_order"] > 0 else 0.0

            rows.append([
                d.strftime("%Y-%m-%d"),
                camp["campaign_name"],
                camp["campaign_id"],
                camp["ad_set_name"],
                camp["ad_set_id"],
                camp["objective"],
                spend,
                impressions,
                reach,
                frequency,
                int(clicks),
                round(conversions, 2),
                conv_value,
            ])
    return rows


def write_csv(path: Path, rows: list) -> None:
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerows(rows)


def main():
    google_rows = generate_google_rows()
    google_path = SAMPLE_DIR / "google_ads_sample.csv"
    write_csv(google_path, google_rows)
    print(f"✓ Google Ads sample: {len(google_rows) - 1} rows → {google_path}")

    meta_rows = generate_meta_rows()
    meta_path = SAMPLE_DIR / "meta_ads_sample.csv"
    write_csv(meta_path, meta_rows)
    print(f"✓ Meta Ads sample: {len(meta_rows) - 1} rows → {meta_path}")

    print(f"\nDate range: {DATES[0]} → {DATES[-1]} ({len(DATES)} days)")
    print(f"Google campaigns: {len(GOOGLE_CAMPAIGNS)}")
    print(f"Meta campaigns: {len(META_CAMPAIGNS)}")
    print("\nDesigned alerts in the data:")
    print("  [CRITICAL] Non-Brand Search: CPA spike in last 5 days (spike_factor=1.8x)")
    print("  [WARNING]  Retargeting - Website Visitors: Frequency fatigue (>3.5x in last 7 days)")
    print("  [WARNING]  Competitor Keywords: Low ROAS (high spend, very low conv_rate)")
    print("  [INFO]     LAL Prospecting 1-3%: Scaling opportunity (ROAS holds as spend scales)")


if __name__ == "__main__":
    main()
