"""Methods and limitations (renders docs/methodology.md)."""

from __future__ import annotations

import streamlit as st
from common import ROOT, page

page("Methodik", "📐")
st.markdown((ROOT / "docs" / "methodology.md").read_text(encoding="utf-8"))
