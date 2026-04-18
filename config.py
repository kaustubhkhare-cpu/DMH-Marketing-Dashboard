from pathlib import Path

BASE_DIR = Path(__file__).parent
DATA_DIR = BASE_DIR / "data"
UPLOAD_DIR = DATA_DIR / "uploads"
PROCESSED_DIR = DATA_DIR / "processed"
SAMPLE_DIR = DATA_DIR / "sample"
DB_PATH = DATA_DIR / "dashboard.db"

APP_TITLE = "DMH Marketing Dashboard"
APP_ICON = "📊"

THRESHOLDS = {
    "cpa_spike_multiplier": 1.5,
    "spend_spike_multiplier": 2.0,
    "ctr_drop_multiplier": 0.5,
    "meta_frequency_fatigue": 3.5,
    "low_roas": 1.0,
    "high_roas_scaling": 4.0,
    "min_spend_for_alerts": 10.0,
    "low_cvr": 1.0,
    "high_cpa_vs_target": 1.5,
}

PLATFORMS = ["google", "meta"]

COLORS = {
    "google": "#4285F4",
    "meta": "#0866FF",
    "positive": "#3FB950",
    "negative": "#F85149",
    "warning": "#D29922",
    "neutral": "#58A6FF",
    "card_bg": "#161B22",
    "border": "#30363D",
}

METRIC_DIRECTION = {
    "spend": "neutral",
    "impressions": "positive_higher",
    "clicks": "positive_higher",
    "ctr": "positive_higher",
    "cpc": "positive_lower",
    "conversions": "positive_higher",
    "cpa": "positive_lower",
    "conversion_value": "positive_higher",
    "roas": "positive_higher",
    "cpm": "positive_lower",
    "frequency": "neutral",
    "cvr": "positive_higher",
    "reach": "positive_higher",
}
