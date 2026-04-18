"""
DMH Marketing Dashboard — main entry point / Upload page.

This is the home page. Users upload their Google Ads and Meta Ads reports here.
All dashboard pages read from the shared SQLite database.
"""

import streamlit as st

from config import APP_TITLE, APP_ICON, SAMPLE_DIR
from src.storage.store import init_db, load_data, get_date_range, get_upload_log, clear_all_data, delete_platform_data
from components.upload_widget import upload_section, sample_download_buttons

st.set_page_config(
    page_title=APP_TITLE,
    page_icon=APP_ICON,
    layout="wide",
    initial_sidebar_state="expanded",
)

# Global CSS
st.markdown("""
<style>
[data-testid="stMetricValue"] { font-size: 1.6rem !important; font-weight: 700; }
[data-testid="stMetricLabel"] { font-size: 0.8rem !important; color: #8B949E; }
[data-testid="stSidebar"] { background: #161B22; }
.upload-hint { color: #8B949E; font-size: 0.85rem; }
h1 { margin-bottom: 0.1rem; }
</style>
""", unsafe_allow_html=True)

# Init DB on every cold start
init_db()

# ── Header ────────────────────────────────────────────────────────────────────
col_title, col_status = st.columns([6, 4])

with col_title:
    st.markdown(f"# {APP_ICON} {APP_TITLE}")
    st.caption("Upload daily ad reports → get instant performance analysis")

with col_status:
    df = load_data()
    earliest, latest = get_date_range()
    if not df.empty:
        platforms = df["platform"].unique().tolist()
        platform_str = " + ".join(p.title() for p in sorted(platforms))
        st.success(
            f"**{len(df):,} rows** loaded | "
            f"{platform_str} | "
            f"{earliest.strftime('%b %d')} → {latest.strftime('%b %d, %Y')}"
        )
        st.page_link("pages/1_Overview.py", label="Go to Overview →", icon="📊")
    else:
        st.warning("No data yet. Upload reports below to get started.")

st.divider()

# ── Upload section ────────────────────────────────────────────────────────────
st.subheader("Upload Today's Reports")
st.markdown(
    '<p class="upload-hint">Upload one or both platforms. '
    "Data is stored locally — uploading the same date again will overwrite it.</p>",
    unsafe_allow_html=True,
)

upload_col1, upload_col2 = st.columns(2)

with upload_col1:
    google_uploaded = upload_section(
        platform="google",
        label="Google Ads Report",
        help_text=(
            "Export from Google Ads → Reports → Schedule or Download. "
            "Include: Campaign, Day, Clicks, Impressions, Cost, Conversions, Conv. value."
        ),
    )

with upload_col2:
    meta_uploaded = upload_section(
        platform="meta",
        label="Meta Ads Report",
        help_text=(
            "Export from Meta Ads Manager → Columns: Performance + Clicks + Reach. "
            "Breakdown by Day. Include: Campaign, Ad Set, Amount Spent, Impressions, "
            "Link Clicks, Reach, Frequency, Results."
        ),
    )

if google_uploaded or meta_uploaded:
    st.rerun()

st.divider()

# ── Sample data ───────────────────────────────────────────────────────────────
with st.expander("📂 Sample Data — Test the dashboard immediately"):
    st.markdown(
        "Download the sample files below, then upload them above to see a "
        "fully-populated dashboard with 35 days of simulated data."
    )
    sample_download_buttons(SAMPLE_DIR)
    st.markdown("")
    st.markdown(
        "Or load them directly:",
    )
    if st.button("⚡ Load Sample Data Automatically", type="primary"):
        from src.parsers import google_ads_parser, meta_ads_parser
        from src.normalizer.schema import to_normalized, validate
        from src.storage.store import save_data

        google_path = SAMPLE_DIR / "google_ads_sample.csv"
        meta_path = SAMPLE_DIR / "meta_ads_sample.csv"
        loaded = []

        if google_path.exists():
            try:
                raw = google_ads_parser.parse_file(str(google_path), "google_ads_sample.csv")
                norm = to_normalized(raw)
                ok, _ = validate(norm)
                if ok:
                    save_data(norm, "google", "google_ads_sample.csv")
                    loaded.append("Google Ads")
            except Exception as e:
                st.error(f"Google sample load error: {e}")

        if meta_path.exists():
            try:
                raw = meta_ads_parser.parse_file(str(meta_path), "meta_ads_sample.csv")
                norm = to_normalized(raw)
                ok, _ = validate(norm)
                if ok:
                    save_data(norm, "meta", "meta_ads_sample.csv")
                    loaded.append("Meta Ads")
            except Exception as e:
                st.error(f"Meta sample load error: {e}")

        if loaded:
            st.success(f"Loaded sample data for: {', '.join(loaded)}")
            st.rerun()
        else:
            st.error("Sample files not found. Run `python generate_sample_data.py` first.")

st.divider()

# ── Data management ───────────────────────────────────────────────────────────
with st.expander("🗄️ Data Management"):
    df_current = load_data()
    if not df_current.empty:
        st.markdown(f"**{len(df_current):,} total rows** in database")

        tab_log, tab_delete = st.tabs(["Upload Log", "Clear Data"])

        with tab_log:
            log_df = get_upload_log()
            if not log_df.empty:
                st.dataframe(log_df, use_container_width=True, hide_index=True)
            else:
                st.write("No upload history.")

        with tab_delete:
            del_col1, del_col2 = st.columns(2)
            with del_col1:
                if st.button("🗑️ Delete Google Ads Data", type="secondary"):
                    n = delete_platform_data("google")
                    st.warning(f"Deleted {n} Google Ads rows.")
                    st.rerun()
            with del_col2:
                if st.button("🗑️ Delete Meta Ads Data", type="secondary"):
                    n = delete_platform_data("meta")
                    st.warning(f"Deleted {n} Meta Ads rows.")
                    st.rerun()
            st.markdown("")
            if st.button("💥 Clear All Data", type="secondary"):
                clear_all_data()
                st.success("All data cleared.")
                st.rerun()
    else:
        st.info("No data in the database yet.")

# ── Sidebar quick nav ─────────────────────────────────────────────────────────
with st.sidebar:
    st.markdown("### Navigation")
    st.page_link("app.py",                    label="📤 Upload Data",         icon="📤")
    st.page_link("pages/1_Overview.py",        label="Overview",              icon="📊")
    st.page_link("pages/2_Google_Ads.py",      label="Google Ads",            icon="🔵")
    st.page_link("pages/3_Meta_Ads.py",        label="Meta Ads",              icon="🟣")
    st.page_link("pages/4_Action_Center.py",   label="Action Center",         icon="⚡")
    st.page_link("pages/5_AI_Recommendations.py", label="AI Recommendations", icon="🤖")

    st.divider()
    st.markdown("### Format Guide")
    with st.expander("Google Ads columns"):
        st.code(
            "Day, Campaign, Campaign ID, Ad group,\n"
            "Ad group ID, Clicks, Impr., Cost,\n"
            "Conversions, Conv. value",
            language=None,
        )
    with st.expander("Meta Ads columns"):
        st.code(
            "Day, Campaign name, Campaign ID,\n"
            "Ad Set Name, Ad Set ID, Amount Spent,\n"
            "Impressions, Link Clicks, Reach,\n"
            "Frequency, Results",
            language=None,
        )
