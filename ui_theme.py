"""Central visual theme for the Forma Streamlit interface."""

import streamlit as st

COLORS = {
    "ivory": "#F8F6F1",
    "cream": "#EDE8DF",
    "sage": "#8B9B83",
    "terracotta": "#B77D65",
    "charcoal": "#343630",
    "sand": "#D9D0C2",
}


def apply_theme() -> None:
    st.markdown(f"""
    <style>
    :root {{
      --forma-ivory: {COLORS['ivory']};
      --forma-cream: {COLORS['cream']};
      --forma-sage: {COLORS['sage']};
      --forma-terracotta: {COLORS['terracotta']};
      --forma-charcoal: {COLORS['charcoal']};
      --forma-sand: {COLORS['sand']};
    }}

    .stApp {{ background: var(--forma-ivory); color: var(--forma-charcoal); }}
    [data-testid="stHeader"] {{ background: transparent; }}
    [data-testid="stSidebar"] {{ background: var(--forma-cream); border-right: 1px solid var(--forma-sand); }}
    [data-testid="stSidebar"] [data-testid="stMarkdownContainer"] {{ color: var(--forma-charcoal); }}

    h1, h2, h3 {{ color: var(--forma-charcoal) !important; font-family: Georgia, "Times New Roman", serif; letter-spacing: 0; }}
    [data-testid="stMarkdownContainer"] p,
    [data-testid="stCaptionContainer"],
    [data-testid="stWidgetLabel"] p,
    [data-testid="stRadio"] label,
    [data-testid="stCheckbox"] label {{ color: var(--forma-charcoal) !important; }}
    [data-testid="stCaptionContainer"] {{ opacity: 1; }}
    [data-testid="stCaptionContainer"] p {{ color: #61645B !important; }}
    [data-testid="stSidebar"] [data-testid="stCaptionContainer"] p {{ color: #55584F !important; }}
    h1 {{ font-size: 2.35rem; font-weight: 500; }}
    h2 {{ font-size: 1.55rem; font-weight: 500; }}
    h3 {{ font-size: 1.18rem; font-weight: 500; }}
    p, label, button, input, textarea {{ letter-spacing: 0; }}

    [data-testid="stButton"] > button,
    [data-testid="stDownloadButton"] > button {{
      border-radius: 6px;
      min-height: 44px;
      border: 1px solid #697961;
      background: #697961;
      color: white;
      font-weight: 600;
    }}
    [data-testid="stButton"] > button span,
    [data-testid="stDownloadButton"] > button span,
    [data-testid="stButton"] > button p,
    [data-testid="stDownloadButton"] > button p {{
      color: white !important;
    }}
    [data-testid="stButton"] > button:hover,
    [data-testid="stDownloadButton"] > button:hover {{
      border-color: var(--forma-charcoal);
      background: var(--forma-charcoal);
      color: white;
    }}

    [data-testid="stTextInput"] input,
    [data-testid="stNumberInput"] input,
    [data-testid="stTextInput"] input::placeholder,
    [data-testid="stTextArea"] textarea {{ color: var(--forma-charcoal); }}
    [data-testid="stTextInput"] input,
    [data-testid="stNumberInput"] input,
    [data-testid="stSelectbox"] div[data-baseweb="select"] {{
      border-radius: 6px;
      background: white;
      border-color: var(--forma-sand);
    }}
    [data-testid="stSelectbox"] div[data-baseweb="select"] * {{
      color: var(--forma-charcoal) !important;
    }}
    [role="listbox"],
    [role="option"] {{
      background: var(--forma-cream) !important;
      color: var(--forma-charcoal) !important;
    }}
    [role="option"] * {{ color: var(--forma-charcoal) !important; }}

    [data-testid="stMetric"] label,
    [data-testid="stMetric"] [data-testid="stMetricLabel"] {{ color: var(--forma-charcoal) !important; }}
    [data-testid="stMetric"] [data-testid="stMetricValue"] {{ color: var(--forma-charcoal) !important; }}
    [data-testid="stMetric"] {{
      background: var(--forma-cream);
      border: 1px solid var(--forma-sand);
      border-radius: 6px;
      padding: 14px 16px;
    }}

    [data-testid="stForm"] {{
      border: 1px solid var(--forma-sand);
      border-radius: 8px;
      background: var(--forma-cream);
      padding: 18px;
    }}

    [data-testid="stFileUploader"] section {{
      background: var(--forma-cream);
      border: 1px dashed #A99E8E;
      border-radius: 8px;
    }}
    [data-testid="stFileUploader"] section * {{
      color: var(--forma-charcoal) !important;
    }}
    [data-testid="stFileUploader"] button {{
      background: var(--forma-cream) !important;
      border: 1px solid #A99E8E !important;
      color: var(--forma-charcoal) !important;
    }}
    [data-testid="stFileUploader"] button * {{
      color: var(--forma-charcoal) !important;
    }}

    [data-testid="stDataFrame"] {{ border: 1px solid var(--forma-sand); border-radius: 6px; overflow: hidden; color: var(--forma-charcoal); }}
    [data-testid="stDataFrame"] * {{ color: var(--forma-charcoal) !important; }}

    [data-testid="stAlert"] {{
      background: var(--forma-cream);
      border: 1px solid var(--forma-sand);
      color: var(--forma-charcoal) !important;
    }}
    [data-testid="stAlert"] * {{ color: var(--forma-charcoal) !important; }}

    [data-testid="stNotification"] {{
      background: var(--forma-cream) !important;
      color: var(--forma-charcoal) !important;
    }}
    [data-testid="stNotification"] * {{ color: var(--forma-charcoal) !important; }}

    [data-testid="stFileUploaderFile"] {{
      background: var(--forma-cream) !important;
      color: var(--forma-charcoal) !important;
    }}
    [data-testid="stFileUploaderFile"] * {{
      color: var(--forma-charcoal) !important;
    }}

    [data-testid="stStatusWidget"] {{
      background: var(--forma-cream) !important;
      color: var(--forma-charcoal) !important;
    }}
    [data-testid="stStatusWidget"] * {{
      color: var(--forma-charcoal) !important;
    }}

    [data-baseweb="menu"] {{ background: var(--forma-cream) !important; }}
    [data-baseweb="menu"] * {{ color: var(--forma-charcoal) !important; }}

    [data-testid="stSidebar"] [data-testid="stAlert"] {{
      background: var(--forma-cream) !important;
      border: 1px solid var(--forma-sand);
      color: var(--forma-charcoal) !important;
    }}
    [data-testid="stSidebar"] [data-testid="stAlert"] * {{
      color: var(--forma-charcoal) !important;
    }}
    [data-testid="stSidebar"] [data-testid="stMarkdownContainer"] p,
    [data-testid="stSidebar"] [data-testid="stMarkdownContainer"] span,
    [data-testid="stSidebar"] [data-testid="stMarkdownContainer"] div {{
      color: var(--forma-charcoal) !important;
    }}

    .forma-eyebrow {{
      color: #965943;
      font-size: 0.78rem;
      font-weight: 700;
      text-transform: uppercase;
      margin-bottom: 4px;
    }}
    .forma-preview {{
      min-height: 230px;
      border: 1px solid var(--forma-sand);
      border-radius: 8px;
      background: var(--forma-cream);
      padding: 24px;
      display: flex;
      flex-direction: column;
      justify-content: center;
    }}
    .forma-preview-title {{ font-family: Georgia, "Times New Roman", serif; font-size: 1.6rem; }}
    .forma-preview-detail {{ color: #55584F; line-height: 1.7; }}
    .forma-status {{
      background: var(--forma-cream);
      border: 1px solid var(--forma-sand);
      border-radius: 6px;
      color: var(--forma-charcoal);
      padding: 10px 12px;
      line-height: 1.45;
    }}
    .forma-status-error {{
      border-color: #B77D65;
    }}
    </style>
    """, unsafe_allow_html=True)


def page_header(eyebrow: str, title: str, caption: str) -> None:
    st.markdown(f'<div class="forma-eyebrow">{eyebrow}</div>', unsafe_allow_html=True)
    st.title(title)
    st.caption(caption)


def preview_panel(spec: dict, parameters: dict | None = None) -> None:
    parameters = parameters or {}
    title = spec.get("label", "Product")
    description = spec.get("description", "Configure this product for your order.")
    details = []
    for key, definition in spec.get("fields", {}).items():
        value = parameters.get(key, definition.get("default", ""))
        if value not in (None, ""):
            details.append(f"{definition.get('label', key)}: {value}")
    detail_text = "<br>".join(details) if details else "Choose your options"
    st.markdown(f"""
    <div class="forma-preview">
      <div class="forma-preview-title">{title}</div>
      <div class="forma-preview-detail">{description}<br><br>{detail_text}</div>
    </div>
    """, unsafe_allow_html=True)
