"""Industrial editorial visual system for the local operations console."""

import streamlit as st

_CSS = """
<style>
:root {
  --ink: #121714;
  --paper: #f0eadb;
  --oxide: #e9582b;
  --moss: #41604b;
  --rule: rgba(18, 23, 20, .18);
}
.stApp {
  background-color: var(--paper);
  background-image:
    linear-gradient(var(--rule) 1px, transparent 1px),
    linear-gradient(90deg, var(--rule) 1px, transparent 1px);
  background-size: 42px 42px;
  color: var(--ink);
}
[data-testid="stHeader"] { background: rgba(240, 234, 219, .88); }
[data-testid="stSidebar"] { background: #172019; border-right: 1px solid #324238; }
[data-testid="stSidebar"] * { color: #e9e2cf; }
h1, h2, h3 { font-family: Georgia, 'Songti SC', serif; letter-spacing: -.025em; }
h1 { border-bottom: 4px solid var(--oxide); padding-bottom: .35rem; }
p, label, [data-testid="stMetricValue"] { font-family: 'IBM Plex Mono', ui-monospace, monospace; }
[data-testid="stMetric"] {
  background: rgba(255,255,255,.64);
  border: 1px solid var(--ink);
  border-radius: 0;
  box-shadow: 6px 6px 0 var(--moss);
  padding: 1rem;
}
.ops-kicker { color: var(--oxide); font: 700 .75rem ui-monospace, monospace;
  letter-spacing: .18em; margin: 0 0 .4rem; }
.ops-note { border-left: 4px solid var(--oxide); padding: .8rem 1rem;
  background: rgba(255,255,255,.58); }
.stButton button { border-radius: 0; border: 1px solid var(--ink); background: var(--ink);
  color: var(--paper); font-family: ui-monospace, monospace; }
.stButton button:hover { border-color: var(--oxide); color: #fff; background: var(--oxide); }
</style>
"""


def apply_style() -> None:
    st.markdown(_CSS, unsafe_allow_html=True)


def page_intro(kicker: str, title: str, description: str) -> None:
    apply_style()
    st.markdown(f'<p class="ops-kicker">{kicker}</p>', unsafe_allow_html=True)
    st.title(title)
    st.markdown(f'<div class="ops-note">{description}</div>', unsafe_allow_html=True)
