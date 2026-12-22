"""Synthetic-only assessment entry point. It cannot fall back to a client DB."""
import os
import runpy
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))

import streamlit as st
from civicpulse.demo import create_demo, assert_demo_database


@st.cache_resource(show_spinner=False)
def demonstration_database(directory: str) -> str:
    database = create_demo(Path(directory))
    assert_demo_database(database)
    return str(database)


try:
    directory = os.environ.get('CIVICPULSE_DEMO_DIR',str(ROOT/'data'/'demo'))
    database = demonstration_database(directory)
except Exception:
    st.error('Synthetic demo unavailable. This entry point refuses client or unverified databases; no client records are displayed.')
    st.stop()

os.environ['CIVICPULSE_DB'] = database
runpy.run_path(str(ROOT/'dashboard'/'app.py'),run_name='__main__')
