import streamlit as st

st.set_page_config(page_title="CarbonShift", page_icon="🌱", layout="wide")

from frontend.dashboard import render

render()
