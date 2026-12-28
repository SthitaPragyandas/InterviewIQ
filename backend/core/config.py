import os
from pathlib import Path

import streamlit as st
from dotenv import load_dotenv
from streamlit.errors import StreamlitSecretNotFoundError

PROJECT_ROOT = Path(__file__).resolve().parents[2]
load_dotenv(PROJECT_ROOT / ".env")

_SECRET_ALIASES = {
    "BEY_API_KEY": ("BEYOND_PRESENCE_API_KEY", "BEY_API_KEY"),
    "BEYOND_PRESENCE_API_KEY": ("BEYOND_PRESENCE_API_KEY", "BEY_API_KEY"),
}


# This returns the supported setting names in their preferred order.
def _secret_names(name):
    return _SECRET_ALIASES.get(name, (name,))


# This reads one optional secret from Streamlit Cloud without hiding other errors.
def _streamlit_secret(name):
    try:
        return st.secrets[name]
    except (KeyError, StreamlitSecretNotFoundError):
        return None


# This reads a provider secret from the environment, then Streamlit secrets.
def get_secret(name):
    names = _secret_names(name)
    for key in names:
        value = os.getenv(key)
        if value:
            return value
    for key in names:
        value = _streamlit_secret(key)
        if value:
            return str(value)
    return None


# This reads a non-secret setting while preserving explicit empty values.
def get_setting(name, default=None):
    value = os.getenv(name)
    if value is not None:
        return value
    value = _streamlit_secret(name)
    if value is None:
        return default
    return str(value)
