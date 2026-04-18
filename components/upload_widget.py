"""File upload UI component — handles parse + normalize + save pipeline."""

import io
import streamlit as st

from src.parsers import google_ads_parser, meta_ads_parser
from src.normalizer.schema import to_normalized, validate
from src.storage.store import save_data


def _parse_and_save(uploaded_file, platform: str) -> dict | None:
    """Internal: parse → normalize → validate → save. Returns summary or None on failure."""
    filename = uploaded_file.name
    ext = filename.rsplit(".", 1)[-1].lower()

    if ext not in ("csv", "xlsx", "xls"):
        st.error(f"Unsupported file type: .{ext}. Upload CSV or Excel.")
        return None

    raw_bytes = io.BytesIO(uploaded_file.read())

    try:
        if platform == "google":
            raw_df = google_ads_parser.parse_file(raw_bytes, filename)
        else:
            raw_df = meta_ads_parser.parse_file(raw_bytes, filename)
    except Exception as e:
        st.error(f"Parse error: {e}")
        return None

    norm_df = to_normalized(raw_df)
    is_valid, errors = validate(norm_df)

    if not is_valid:
        for err in errors:
            st.error(f"Validation: {err}")
        return None

    summary = save_data(norm_df, platform, filename)
    return summary


def upload_section(platform: str, label: str, help_text: str = "") -> bool:
    """
    Render an upload widget for one platform.
    Returns True if a file was successfully uploaded and saved.
    """
    icon = "🔵" if platform == "google" else "🟣"
    st.markdown(f"### {icon} {label}")
    if help_text:
        st.caption(help_text)

    uploaded = st.file_uploader(
        f"Upload {label} CSV or Excel",
        type=["csv", "xlsx", "xls"],
        key=f"upload_{platform}",
        label_visibility="collapsed",
    )

    if uploaded:
        with st.spinner(f"Processing {uploaded.name}..."):
            summary = _parse_and_save(uploaded, platform)

        if summary:
            rows = summary["rows_written"]
            d_start = summary.get("date_start", "?")
            d_end = summary.get("date_end", "?")
            st.success(
                f"✓ {rows:,} rows saved  |  {d_start} → {d_end}"
            )
            return True

    return False


def sample_download_buttons(sample_dir) -> None:
    """Provide download buttons for sample data files."""
    st.markdown("#### Download sample files to test the dashboard:")
    col1, col2 = st.columns(2)

    google_path = sample_dir / "google_ads_sample.csv"
    meta_path = sample_dir / "meta_ads_sample.csv"

    if google_path.exists():
        with col1:
            with open(google_path, "rb") as f:
                st.download_button(
                    label="⬇ Google Ads Sample",
                    data=f,
                    file_name="google_ads_sample.csv",
                    mime="text/csv",
                )

    if meta_path.exists():
        with col2:
            with open(meta_path, "rb") as f:
                st.download_button(
                    label="⬇ Meta Ads Sample",
                    data=f,
                    file_name="meta_ads_sample.csv",
                    mime="text/csv",
                )
