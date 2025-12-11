import streamlit as st
from datetime import datetime
from pathlib import Path
from finalprogram import generate_national_parks_context

# -----------------------------#
#      PAGE CONFIG + THEME
# -----------------------------#
st.set_page_config(
    page_title="National Parks Monitor – Daily Briefing Generator",
    layout="centered",
)

# Global CSS theme
st.markdown(
    """
    <style>
    .stApp {
        background-color: #0B3D2E;
        color: white;
    }
    .main-title {
        font-size: 34px !important;
        font-weight: 700 !important;
        text-align: center !important;
        color: white !important;
    }
    .subtitle {
        font-size: 18px !important;
        text-align: center !important;
        color: #cce6cc !important;
        margin-top: -10px !important;
        margin-bottom: 20px !important;
    }
    hr {
        border: none;
        border-top: 1px solid #FFFFFF55;
        margin-top: 5px;
        margin-bottom: 25px;
    }
    .footer {
        font-size: 13px;
        text-align: center;
        color: #cccccc;
        margin-top: 40px;
        padding-top: 10px;
        border-top: 1px solid #ffffff33;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

# -----------------------------#
#        LOAD LOGO
# -----------------------------#
APP_DIR = Path(__file__).parent
logo_path = APP_DIR / "assets" / "logo.png"

st.image(str(logo_path), width=120)

# -----------------------------#
#           HEADER
# -----------------------------#
st.markdown(
    '<div class="main-title">National Parks Monitor – Daily Briefing Generator</div>',
    unsafe_allow_html=True,
)

st.markdown(
    '<div class="subtitle">Automated daily situational awareness for all U.S. National Parks</div>',
    unsafe_allow_html=True,
)

st.markdown("<hr>", unsafe_allow_html=True)

# -----------------------------#
#        BODY CONTENT
# -----------------------------#
today = datetime.utcnow().date()
st.markdown(f"**Report date (UTC):** {today}")

st.write(
    "Generate today’s complete National Parks Situational Context document. "
    "This includes alerts, closures, webcams, weather and severity indicators "
    "for all 63 official U.S. National Parks."
)

if st.button("Generate briefing file"):
    output_path = generate_national_parks_context()
    st.success(f"Briefing generated: `{output_path}`")

    with open(output_path, "rb") as f:
        data = f.read()

    st.download_button(
        label="Download briefing document",
        data=data,
        file_name="national_parks_context.md",
        mime="text/markdown",
    )

# -----------------------------#
#             FOOTER
# -----------------------------#
st.markdown(
    """
    <div class="footer">
        ParkPulse – Local AI Ranger • Powered by GB10 + National Park Service Open Data
    </div>
    """,
    unsafe_allow_html=True,
)
