"""Render the House Rules panel and cards with mock data and save the README screenshots, light and dark.

Usage: python scripts/screenshots.py  (needs `pip install playwright pillow`, `playwright install chromium` and ffmpeg)
CHROMIUM_PATH=/path/to/chrome to use another browser. The clock is frozen and the time zone is UTC, so the times stay
the same. The panel and the cards run in a page that mimics Home Assistant: the theme variables, and stand-ins for
<ha-icon> (Material Design Icons and the integration's own icon set) and <ha-card>. The frontend modules are served
from the repository as Home Assistant serves them (/house_rules_static/...), so the panel loads the cards module next
to it. The WebSocket commands (subscribe, rule/yaml, yaml/get, import/analyze) answer with the neutral mock data below.
A screenshot is only written when its pixels changed (not its bytes: PNG encoding may differ), so a render that looks
the same leaves the file, and the pull request, untouched. Each animation of the illustrated header (leak and lock
alerts blinking, a lit lamp glowing, the robot vacuum rolling; the Activity and Load shedding scenes of the panel) is recorded as its own GIF: the animations are paused and
stepped frame by frame, so they loop cleanly.
"""

import io
import json
import os
import subprocess
from datetime import datetime
from itertools import pairwise
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
# The frontend files are assembled from their ES modules in src/ (build output, not committed).
subprocess.run(["node", "scripts/build-frontend.mjs"], cwd=ROOT, check=True)
FRONTEND = ROOT / "custom_components/house_rules/frontend"
STATIC = "http://homeassistant.local/house_rules_static"
URL = "http://homeassistant.local/house-rules"
NOW = "2026-11-20T14:30:00Z"
NOW_TS = datetime.fromisoformat(NOW).timestamp()
# The panel alone, edge to edge as in the other ha-* repos: the page less Home Assistant's sidebar (256 px)
PANEL_WIDTH = 1280 - 256

THEMES = {
    "light": {
        "--primary-background-color": "#fafafa",
        "--secondary-background-color": "#e5e5e5",
        "--card-background-color": "#ffffff",
        "--primary-text-color": "#212121",
        "--secondary-text-color": "#727272",
        "--disabled-text-color": "#bdbdbd",
        "--divider-color": "rgba(0,0,0,.12)",
        "--rgb-primary-text-color": "33,33,33",
    },
    "dark": {
        "--primary-background-color": "#111111",
        "--secondary-background-color": "#282828",
        "--card-background-color": "#1c1c1c",
        "--primary-text-color": "#e1e1e1",
        "--secondary-text-color": "#9b9b9b",
        "--disabled-text-color": "#6f6f6f",
        "--divider-color": "rgba(225,225,225,.12)",
        "--rgb-primary-text-color": "225,225,225",
    },
}
COMMON = {
    "--primary-color": "#03a9f4",
    "--rgb-primary-color": "3,169,244",
    "--text-primary-color": "#ffffff",
    "--error-color": "#db4437",
}

# Material Design Icons paths used by the panel and the cards (from @mdi/js 7.4.47).
ICONS = {
    "heat-pump": "M19 3H5C3.9 3 3 3.9 3 5V19C3 20.1 3.9 21 5 21H19C20.1 21 21 20.1 21 19V5C21 3.9 20.1 3 19 3M12.75 7.08C13.57 7.2 14.32 7.5 14.95 8L12.75 10.19V7.08M11.25 7.08V10.19L9.05 8C9.68 7.5 10.43 7.2 11.25 7.08M8 9.05L10.19 11.25H7.08C7.2 10.43 7.5 9.68 8 9.05M7.08 12.75H10.19L8 14.95C7.5 14.32 7.2 13.57 7.08 12.75M11.25 16.92C10.43 16.8 9.68 16.5 9.05 16L11.25 13.81V16.92M12 13C11.45 13 11 12.55 11 12S11.45 11 12 11 13 11.45 13 12 12.55 13 12 13M12.75 16.92V13.81L14.95 16C14.32 16.5 13.57 16.8 12.75 16.92M16 14.95L13.81 12.75H16.92C16.8 13.57 16.5 14.32 16 14.95M13.81 11.25L16 9.05C16.5 9.69 16.8 10.44 16.92 11.25H13.81Z",
    "home-battery": "M12 20L5 20V12H2L12 3L14.78 5.5H14V7.17C12.84 7.58 12 8.7 12 10V20M15 9H16V7.5H20V9H21C21.55 9 22 9.45 22 10V21C22 21.55 21.55 22 21 22H15C14.45 22 14 21.55 14 21V10C14 9.45 14.45 9 15 9M16 11V14H20V11H16Z",
    "shield-check-outline": "M21,11C21,16.55 17.16,21.74 12,23C6.84,21.74 3,16.55 3,11V5L12,1L21,5V11M12,21C15.75,20 19,15.54 19,11.22V6.3L12,3.18L5,6.3V11.22C5,15.54 8.25,20 12,21M10,17L6,13L7.41,11.59L10,14.17L16.59,7.58L18,9",
    "history": "M13.5,8H12V13L16.28,15.54L17,14.33L13.5,12.25V8M13,3A9,9 0 0,0 4,12H1L4.96,16.03L9,12H6A7,7 0 0,1 13,5A7,7 0 0,1 20,12A7,7 0 0,1 13,19C11.07,19 9.32,18.21 8.06,16.94L6.64,18.36C8.27,20 10.5,21 13,21A9,9 0 0,0 22,12A9,9 0 0,0 13,3",
    "transmission-tower-export": "M5.18 5.45L3.4 4.55L4.66 2H13.13L14.4 4.55L12.62 5.44L11.9 4H5.9L5.18 5.45M15.5 8H11L10.2 5H7.6L6.81 8H2.28L1 10.55L2.79 11.44L3.5 10H14.28L15 11.45L16.79 10.56L15.5 8M14.67 22H12.6L12.36 21.1L8.9 15.9L5.43 21.1L5.2 22H3.13L6 11H8.09L7.73 12.35L8.9 14.1L10.06 12.35L9.71 11H11.78L14.67 22M8.3 15L7.4 13.65L6.22 18.13L8.3 15M11.58 18.12L10.4 13.64L9.5 15L11.58 18.12M23 16L19 12V15H15V17H19V20L23 16Z",
    "gesture-tap-button": "M13 5C15.21 5 17 6.79 17 9C17 10.5 16.2 11.77 15 12.46V11.24C15.61 10.69 16 9.89 16 9C16 7.34 14.66 6 13 6S10 7.34 10 9C10 9.89 10.39 10.69 11 11.24V12.46C9.8 11.77 9 10.5 9 9C9 6.79 10.79 5 13 5M20 20.5C19.97 21.32 19.32 21.97 18.5 22H13C12.62 22 12.26 21.85 12 21.57L8 17.37L8.74 16.6C8.93 16.39 9.2 16.28 9.5 16.28H9.7L12 18V9C12 8.45 12.45 8 13 8S14 8.45 14 9V13.47L15.21 13.6L19.15 15.79C19.68 16.03 20 16.56 20 17.14V20.5M20 2H4C2.9 2 2 2.9 2 4V12C2 13.11 2.9 14 4 14H8V12L4 12L4 4H20L20 12H18V14H20V13.96L20.04 14C21.13 14 22 13.09 22 12V4C22 2.9 21.11 2 20 2Z",
    "code-tags": "M14.6,16.6L19.2,12L14.6,7.4L16,6L22,12L16,18L14.6,16.6M9.4,16.6L4.8,12L9.4,7.4L8,6L2,12L8,18L9.4,16.6Z",
    "eye-outline": "M12,9A3,3 0 0,1 15,12A3,3 0 0,1 12,15A3,3 0 0,1 9,12A3,3 0 0,1 12,9M12,4.5C17,4.5 21.27,7.61 23,12C21.27,16.39 17,19.5 12,19.5C7,19.5 2.73,16.39 1,12C2.73,7.61 7,4.5 12,4.5M3.18,12C4.83,15.36 8.24,17.5 12,17.5C15.76,17.5 19.17,15.36 20.82,12C19.17,8.64 15.76,6.5 12,6.5C8.24,6.5 4.83,8.64 3.18,12Z",
    "dice-multiple-outline": "M14 8C13.45 8 13 7.55 13 7S13.45 6 14 6C14.55 6 15 6.45 15 7C15 7.55 14.55 8 14 8M12 12V19H5V12H12M12.78 10H4.22C3.55 10 3 10.55 3 11.22V19.78C3 20.45 3.55 21 4.22 21H12.78C13.45 21 14 20.45 14 19.78V11.22C14 10.55 13.45 10 12.78 10M19.78 3H11.22C10.55 3 10 3.55 10 4.22V8H12V5H19V12H16V14H19.78C20.45 14 21 13.45 21 12.78V4.22C21 3.55 20.45 3 19.78 3M17 8C16.45 8 16 7.55 16 7S16.45 6 17 6C17.55 6 18 6.45 18 7C18 7.55 17.55 8 17 8M17 11C16.45 11 16 10.55 16 10S16.45 9 17 9C17.55 9 18 9.45 18 10C18 10.55 17.55 11 17 11M7 15C6.45 15 6 14.55 6 14S6.45 13 7 13C7.55 13 8 13.45 8 14C8 14.55 7.55 15 7 15M10 18C9.45 18 9 17.55 9 17S9.45 16 10 16C10.55 16 11 16.45 11 17C11 17.55 10.55 18 10 18",
    "check": "M21,7L9,19L3.5,13.5L4.91,12.09L9,16.17L19.59,5.59L21,7Z",
    "air-conditioner": "M6.59,0.66C8.93,-1.15 11.47,1.06 12.04,4.5C12.47,4.5 12.89,4.62 13.27,4.84C13.79,4.24 14.25,3.42 14.07,2.5C13.65,0.35 16.06,-1.39 18.35,1.58C20.16,3.92 17.95,6.46 14.5,7.03C14.5,7.46 14.39,7.89 14.16,8.27C14.76,8.78 15.58,9.24 16.5,9.06C18.63,8.64 20.38,11.04 17.41,13.34C15.07,15.15 12.53,12.94 11.96,9.5C11.53,9.5 11.11,9.37 10.74,9.15C10.22,9.75 9.75,10.58 9.93,11.5C10.35,13.64 7.94,15.39 5.65,12.42C3.83,10.07 6.05,7.53 9.5,6.97C9.5,6.54 9.63,6.12 9.85,5.74C9.25,5.23 8.43,4.76 7.5,4.94C5.37,5.36 3.62,2.96 6.59,0.66M5,16H7A2,2 0 0,1 9,18V24H7V22H5V24H3V18A2,2 0 0,1 5,16M5,18V20H7V18H5M12.93,16H15L12.07,24H10L12.93,16M18,16H21V18H18V22H21V24H18A2,2 0 0,1 16,22V18A2,2 0 0,1 18,16Z",
    "alarm-light-outline": "M7,15V13A5,5 0 0,1 12,8A5,5 0 0,1 17,13V15H18A2,2 0 0,1 20,17V20H4V17A2,2 0 0,1 6,15H7M9,15H15V13A3,3 0 0,0 12,10A3,3 0 0,0 9,13V15M11,1H13V4H11V1M17.12,2.46L18.54,3.88L16.41,6L15,4.59L17.12,2.46M4.12,3.88L5.54,2.46L7.66,4.59L6.25,6L4.12,3.88M6,17V18H18V17H6Z",
    "alert-circle-outline": "M11,15H13V17H11V15M11,7H13V13H11V7M12,2C6.47,2 2,6.5 2,12A10,10 0 0,0 12,22A10,10 0 0,0 22,12A10,10 0 0,0 12,2M12,20A8,8 0 0,1 4,12A8,8 0 0,1 12,4A8,8 0 0,1 20,12A8,8 0 0,1 12,20Z",
    "arrow-collapse": "M19.5,3.09L15,7.59V4H13V11H20V9H16.41L20.91,4.5L19.5,3.09M4,13V15H7.59L3.09,19.5L4.5,20.91L9,16.41V20H11V13H4Z",
    "arrow-down": "M11,4H13V16L18.5,10.5L19.92,11.92L12,19.84L4.08,11.92L5.5,10.5L11,16V4Z",
    "open-in-new": "M14,3V5H17.59L7.76,14.83L9.17,16.24L19,6.41V10H21V3M19,19H5V5H12V3H5C3.89,3 3,3.9 3,5V19A2,2 0 0,0 5,21H19A2,2 0 0,0 21,19V12H19V19Z",
    "arrow-expand": "M10,21V19H6.41L10.91,14.5L9.5,13.09L5,17.59V14H3V21H10M14.5,10.91L19,6.41V10H21V3H14V5H17.59L13.09,9.5L14.5,10.91Z",
    "arrow-up": "M13,20H11V8L5.5,13.5L4.08,12.08L12,4.16L19.92,12.08L18.5,13.5L13,8V20Z",
    "bed": "M19,7H11V14H3V5H1V20H3V17H21V20H23V11A4,4 0 0,0 19,7M7,13A3,3 0 0,0 10,10A3,3 0 0,0 7,7A3,3 0 0,0 4,10A3,3 0 0,0 7,13Z",
    "bell-ring-outline": "M10,21H14A2,2 0 0,1 12,23A2,2 0 0,1 10,21M21,19V20H3V19L5,17V11C5,7.9 7.03,5.17 10,4.29C10,4.19 10,4.1 10,4A2,2 0 0,1 12,2A2,2 0 0,1 14,4C14,4.1 14,4.19 14,4.29C16.97,5.17 19,7.9 19,11V17L21,19M17,11A5,5 0 0,0 12,6A5,5 0 0,0 7,11V18H17V11M19.75,3.19L18.33,4.61C20.04,6.3 21,8.6 21,11H23C23,8.07 21.84,5.25 19.75,3.19M1,11H3C3,8.6 3.96,6.3 5.67,4.61L4.25,3.19C2.16,5.25 1,8.07 1,11Z",
    "check-circle-outline": "M12 2C6.5 2 2 6.5 2 12S6.5 22 12 22 22 17.5 22 12 17.5 2 12 2M12 20C7.59 20 4 16.41 4 12S7.59 4 12 4 20 7.59 20 12 16.41 20 12 20M16.59 7.58L10 14.17L7.41 11.59L6 13L10 17L18 9L16.59 7.58Z",
    "check-decagram-outline": "M23 12L20.6 9.2L20.9 5.5L17.3 4.7L15.4 1.5L12 3L8.6 1.5L6.7 4.7L3.1 5.5L3.4 9.2L1 12L3.4 14.8L3.1 18.5L6.7 19.3L8.6 22.5L12 21L15.4 22.5L17.3 19.3L20.9 18.5L20.6 14.8L23 12M18.7 16.9L16 17.5L14.6 19.9L12 18.8L9.4 19.9L8 17.5L5.3 16.9L5.5 14.1L3.7 12L5.5 9.9L5.3 7.1L8 6.5L9.4 4.1L12 5.2L14.6 4.1L16 6.5L18.7 7.1L18.5 9.9L20.3 12L18.5 14.1L18.7 16.9M16.6 7.6L18 9L10 17L6 13L7.4 11.6L10 14.2L16.6 7.6Z",
    "chevron-down": "M7.41,8.58L12,13.17L16.59,8.58L18,10L12,16L6,10L7.41,8.58Z",
    "chevron-right": "M8.59,16.58L13.17,12L8.59,7.41L10,6L16,12L10,18L8.59,16.58Z",
    "chevron-up": "M7.41,15.41L12,10.83L16.59,15.41L18,14L12,8L6,14L7.41,15.41Z",
    "clipboard-check-outline": "M19,3H14.82C14.4,1.84 13.3,1 12,1C10.7,1 9.6,1.84 9.18,3H5A2,2 0 0,0 3,5V19A2,2 0 0,0 5,21H19A2,2 0 0,0 21,19V5A2,2 0 0,0 19,3M12,3A1,1 0 0,1 13,4A1,1 0 0,1 12,5A1,1 0 0,1 11,4A1,1 0 0,1 12,3M7,7H17V5H19V19H5V5H7V7M7.5,13.5L9,12L11,14L15.5,9.5L17,11L11,17L7.5,13.5Z",
    "close": "M19,6.41L17.59,5L12,10.59L6.41,5L5,6.41L10.59,12L5,17.59L6.41,19L12,13.41L17.59,19L19,17.59L13.41,12L19,6.41Z",
    "close-circle-outline": "M12,20C7.59,20 4,16.41 4,12C4,7.59 7.59,4 12,4C16.41,4 20,7.59 20,12C20,16.41 16.41,20 12,20M12,2C6.47,2 2,6.47 2,12C2,17.53 6.47,22 12,22C17.53,22 22,17.53 22,12C22,6.47 17.53,2 12,2M14.59,8L12,10.59L9.41,8L8,9.41L10.59,12L8,14.59L9.41,16L12,13.41L14.59,16L16,14.59L13.41,12L16,9.41L14.59,8Z",
    "content-copy": "M19,21H8V7H19M19,5H8A2,2 0 0,0 6,7V21A2,2 0 0,0 8,23H19A2,2 0 0,0 21,21V7A2,2 0 0,0 19,5M16,1H4A2,2 0 0,0 2,3V17H4V3H16V1Z",
    "content-save-outline": "M17 3H5C3.89 3 3 3.9 3 5V19C3 20.1 3.89 21 5 21H19C20.1 21 21 20.1 21 19V7L17 3M19 19H5V5H16.17L19 7.83V19M12 12C10.34 12 9 13.34 9 15S10.34 18 12 18 15 16.66 15 15 13.66 12 12 12M6 6H15V10H6V6Z",
    "counter": "M4,4H20A2,2 0 0,1 22,6V18A2,2 0 0,1 20,20H4A2,2 0 0,1 2,18V6A2,2 0 0,1 4,4M4,6V18H11V6H4M20,18V6H18.76C19,6.54 18.95,7.07 18.95,7.13C18.88,7.8 18.41,8.5 18.24,8.75L15.91,11.3L19.23,11.28L19.24,12.5L14.04,12.47L14,11.47C14,11.47 17.05,8.24 17.2,7.95C17.34,7.67 17.91,6 16.5,6C15.27,6.05 15.41,7.3 15.41,7.3L13.87,7.31C13.87,7.31 13.88,6.65 14.25,6H13V18H15.58L15.57,17.14L16.54,17.13C16.54,17.13 17.45,16.97 17.46,16.08C17.5,15.08 16.65,15.08 16.5,15.08C16.37,15.08 15.43,15.13 15.43,15.95H13.91C13.91,15.95 13.95,13.89 16.5,13.89C19.1,13.89 18.96,15.91 18.96,15.91C18.96,15.91 19,17.16 17.85,17.63L18.37,18H20M8.92,16H7.42V10.2L5.62,10.76V9.53L8.76,8.41H8.92V16Z",
    "delete-outline": "M6,19A2,2 0 0,0 8,21H16A2,2 0 0,0 18,19V7H6V19M8,9H16V19H8V9M15.5,4L14.5,3H9.5L8.5,4H5V6H19V4H15.5Z",
    "desk": "M3 6H21C21.55 6 22 6.45 22 7C22 7.55 21.55 8 21 8V19H19V17H15V19H13V8H5V19H3V8C2.45 8 2 7.55 2 7C2 6.45 2.45 6 3 6M16 10.5V11H18V10.5C18 10.22 17.78 10 17.5 10H16.5C16.22 10 16 10.22 16 10.5M16 14.5V15H18V14.5C18 14.22 17.78 14 17.5 14H16.5C16.22 14 16 14.22 16 14.5Z",
    "dishwasher": "M5 2H19A2 2 0 0 1 21 4V20A2 2 0 0 1 19 22H5A2 2 0 0 1 3 20V4A2 2 0 0 1 5 2M5 4V8H19V4H5M5 20H19V10H5V20M6 5H8V7H6V5M9 5H17V7H9V5M18 11V13C18 14.39 17.05 15.56 15.77 15.9L15.5 18H13.5L13.23 15.9C11.95 15.56 11 14.39 11 13V11H18M16 12H13V13A1.5 1.5 0 0 0 14.5 14.5A1.5 1.5 0 0 0 16 13V12Z",
    "door": "M8,3C6.89,3 6,3.89 6,5V21H18V5C18,3.89 17.11,3 16,3H8M8,5H16V19H8V5M13,11V13H15V11H13Z",
    "doorbell": "M12 10C10.9 10 10 10.9 10 12S10.9 14 12 14 14 13.1 14 12 13.1 10 12 10M16 2H8C6.9 2 6 2.9 6 4V20C6 21.1 6.9 22 8 22H16C17.1 22 18 21.1 18 20V4C18 2.9 17.1 2 16 2M16 20H8V4H16V20Z",
    "download": "M5,20H19V18H5M19,9H15V3H9V9H5L12,16L19,9Z",
    "ev-station": "M19.77,7.23L19.78,7.22L16.06,3.5L15,4.56L17.11,6.67C16.17,7.03 15.5,7.93 15.5,9A2.5,2.5 0 0,0 18,11.5C18.36,11.5 18.69,11.42 19,11.29V18.5A1,1 0 0,1 18,19.5A1,1 0 0,1 17,18.5V14A2,2 0 0,0 15,12H14V5A2,2 0 0,0 12,3H6A2,2 0 0,0 4,5V21H14V13.5H15.5V18.5A2.5,2.5 0 0,0 18,21A2.5,2.5 0 0,0 20.5,18.5V9C20.5,8.31 20.22,7.68 19.77,7.23M18,10A1,1 0 0,1 17,9A1,1 0 0,1 18,8A1,1 0 0,1 19,9A1,1 0 0,1 18,10M8,18V13.5H6L10,6V11H12L8,18Z",
    "file-alert-outline": "M14 2H6C4.89 2 4 2.9 4 4V20C4 21.11 4.89 22 6 22H18C19.11 22 20 21.11 20 20V8L14 2M18 20H6V4H13V9H18V20M11 18H13V16H11V18M11 14H13V10H11V14Z",
    "file-code-outline": "M14 2H6C4.89 2 4 2.9 4 4V20C4 21.11 4.89 22 6 22H18C19.11 22 20 21.11 20 20V8L14 2M18 20H6V4H13V9H18V20M9.54 15.65L11.63 17.74L10.35 19L7 15.65L10.35 12.3L11.63 13.56L9.54 15.65M17 15.65L13.65 19L12.38 17.74L14.47 15.65L12.38 13.56L13.65 12.3L17 15.65Z",
    "file-tree-outline": "M12 13H7V18H12V20H5V10H7V11H12V13M8 4V6H4V4H8M10 2H2V8H10V2M20 11V13H16V11H20M22 9H14V15H22V9M20 18V20H16V18H20M22 16H14V22H22V16Z",
    "filter-outline": "M15,19.88C15.04,20.18 14.94,20.5 14.71,20.71C14.32,21.1 13.69,21.1 13.3,20.71L9.29,16.7C9.06,16.47 8.96,16.16 9,15.87V10.75L4.21,4.62C3.87,4.19 3.95,3.56 4.38,3.22C4.57,3.08 4.78,3 5,3V3H19V3C19.22,3 19.43,3.08 19.62,3.22C20.05,3.56 20.13,4.19 19.79,4.62L15,10.75V19.88M7.04,5L11,10.06V15.58L13,17.58V10.05L16.96,5H7.04Z",
    "floor-plan": "M10,5V10H9V5H5V13H9V12H10V17H9V14H5V19H12V17H13V19H19V17H21V21H3V3H21V15H19V10H13V15H12V9H19V5H10Z",
    "fridge-alert-outline": "M7 21V22H5V21C3.9 21 3 20.11 3 19V4C3 2.9 3.9 2 5 2H15C16.11 2 17 2.9 17 4V19C17 20.11 16.11 21 15 21V22H13V21H7M5 4V9H15V4H5M5 19H15V11H5V19M6 12H8V15H6V12M6 6H8V8H6V6M19 15H21V17H19V15M19 7H21V13H19V7Z",
    "home-export-outline": "M24 13L20 17V14H11V12H20V9L24 13M4 20V12H1L11 3L18 9.3V10H15.79L11 5.69L6 10.19V18H16V16H18V20H4Z",
    "home-lightbulb-outline": "M5 20V12H2L12 3L22 12H19V20H5M12 5.69L7 10.19V18H17V10.19L12 5.69M11 17V16H13V17H11M11 15C10.72 15 10.5 14.78 10.5 14.5V13.6C9.6 13.08 9 12.11 9 11C9 9.34 10.34 8 12 8C13.66 8 15 9.34 15 11C15 12.11 14.4 13.08 13.5 13.6V14.5C13.5 14.78 13.28 15 13 15H11Z",
    "import": "M14,12L10,8V11H2V13H10V16M20,18V6C20,4.89 19.1,4 18,4H6A2,2 0 0,0 4,6V9H6V6H18V18H6V15H4V18A2,2 0 0,0 6,20H18A2,2 0 0,0 20,18Z",
    "information-outline": "M11,9H13V7H11M12,20C7.59,20 4,16.41 4,12C4,7.59 7.59,4 12,4C16.41,4 20,7.59 20,12C20,16.41 16.41,20 12,20M12,2A10,10 0 0,0 2,12A10,10 0 0,0 12,22A10,10 0 0,0 22,12A10,10 0 0,0 12,2M11,17H13V11H11V17Z",
    "lightbulb-outline": "M12,2A7,7 0 0,1 19,9C19,11.38 17.81,13.47 16,14.74V17A1,1 0 0,1 15,18H9A1,1 0 0,1 8,17V14.74C6.19,13.47 5,11.38 5,9A7,7 0 0,1 12,2M9,21V20H15V21A1,1 0 0,1 14,22H10A1,1 0 0,1 9,21M12,4A5,5 0 0,0 7,9C7,11.05 8.23,12.81 10,13.58V16H14V13.58C15.77,12.81 17,11.05 17,9A5,5 0 0,0 12,4Z",
    "lightning-bolt-outline": "M11 9.47V11H14.76L13 14.53V13H9.24L11 9.47M13 1L6 15H11V23L18 9H13V1Z",
    "lock-outline": "M12,17C10.89,17 10,16.1 10,15C10,13.89 10.89,13 12,13A2,2 0 0,1 14,15A2,2 0 0,1 12,17M18,20V10H6V20H18M18,8A2,2 0 0,1 20,10V20A2,2 0 0,1 18,22H6C4.89,22 4,21.1 4,20V10C4,8.89 4.89,8 6,8H7V6A5,5 0 0,1 12,1A5,5 0 0,1 17,6V8H18M12,3A3,3 0 0,0 9,6V8H15V6A3,3 0 0,0 12,3Z",
    "menu": "M3,6H21V8H3V6M3,11H21V13H3V11M3,16H21V18H3V16Z",
    "microphone": "M12,2A3,3 0 0,1 15,5V11A3,3 0 0,1 12,14A3,3 0 0,1 9,11V5A3,3 0 0,1 12,2M19,11C19,14.53 16.39,17.44 13,17.93V21H11V17.93C7.61,17.44 5,14.53 5,11H7A5,5 0 0,0 12,16A5,5 0 0,0 17,11H19Z",
    "motion-sensor": "M10,0.2C9,0.2 8.2,1 8.2,2C8.2,3 9,3.8 10,3.8C11,3.8 11.8,3 11.8,2C11.8,1 11,0.2 10,0.2M15.67,1A7.33,7.33 0 0,0 23,8.33V7A6,6 0 0,1 17,1H15.67M18.33,1C18.33,3.58 20.42,5.67 23,5.67V4.33C21.16,4.33 19.67,2.84 19.67,1H18.33M21,1A2,2 0 0,0 23,3V1H21M7.92,4.03C7.75,4.03 7.58,4.06 7.42,4.11L2,5.8V11H3.8V7.33L5.91,6.67L2,22H3.8L6.67,13.89L9,17V22H10.8V15.59L8.31,11.05L9.04,8.18L10.12,10H15V8.2H11.38L9.38,4.87C9.08,4.37 8.54,4.03 7.92,4.03Z",
    "pencil-outline": "M14.06,9L15,9.94L5.92,19H5V18.08L14.06,9M17.66,3C17.41,3 17.15,3.1 16.96,3.29L15.13,5.12L18.88,8.87L20.71,7.04C21.1,6.65 21.1,6 20.71,5.63L18.37,3.29C18.17,3.09 17.92,3 17.66,3M14.06,6.19L3,17.25V21H6.75L17.81,9.94L14.06,6.19Z",
    "pause": "M14,19H18V5H14M6,19H10V5H6V19Z",
    "play": "M8,5.14V19.14L19,12.14L8,5.14Z",
    "plus": "M19,13H13V19H11V13H5V11H11V5H13V11H19V13Z",
    "power": "M16.56,5.44L15.11,6.89C16.84,7.94 18,9.83 18,12A6,6 0 0,1 12,18A6,6 0 0,1 6,12C6,9.83 7.16,7.94 8.88,6.88L7.44,5.44C5.36,6.88 4,9.28 4,12A8,8 0 0,0 12,20A8,8 0 0,0 20,12C20,9.28 18.64,6.88 16.56,5.44M13,3H11V13H13",
    "power-plug": "M16,7V3H14V7H10V3H8V7H8C7,7 6,8 6,9V14.5L9.5,18V21H14.5V18L18,14.5V9C18,8 17,7 16,7Z",
    "power-plug-off": "M20.84 22.73L15.31 17.2L14.5 18V21H9.5V18L6 14.5V9C6 8.7 6.1 8.41 6.25 8.14L1.11 3L2.39 1.73L22.11 21.46L20.84 22.73M18 14.5V9C18 8 17 7 16 7V3H14V7H10.2L17.85 14.65L18 14.5M10 3H8V4.8L10 6.8V3Z",
    "power-plug-off-outline": "M22.11 21.46L2.39 1.73L1.11 3L6.25 8.14C6.1 8.41 6 8.7 6 9V14.5L9.5 18V21H14.5V18L15.31 17.2L20.84 22.73L22.11 21.46M13.09 16.59L12.67 17H11.33L10.92 16.59L8 13.67V9.89L13.89 15.78L13.09 16.59M12.2 9L10.2 7H14V3H16V7C17 7 18 8 18 9V14.5L17.85 14.65L16 12.8V9.09C16 9.06 15.95 9 15.92 9H12.2M10 6.8L8 4.8V3H10V6.8Z",
    "power-plug-outline": "M8 3C7.45 3 7 3.45 7 4V8H5.97C5.42 8 4.97 8.45 4.97 9V15C4.97 15.55 5.42 16 5.97 16H8V18H5V20H11V18H8V16H10V18H14V16H16V18H13V20H19V18H16V16H18.03C18.58 16 19.03 15.55 19.03 15V9C19.03 8.45 18.58 8 18.03 8H17V4C17 3.45 16.55 3 16 3S15 3.45 15 4V8H9V4C9 3.45 8.55 3 8 3M7 10H17V14H7V10Z",
    "power-sleep": "M18.73,18C15.4,21.69 9.71,22 6,18.64C2.33,15.31 2.04,9.62 5.37,5.93C6.9,4.25 9,3.2 11.27,3C7.96,6.7 8.27,12.39 12,15.71C13.63,17.19 15.78,18 18,18C18.25,18 18.5,18 18.73,18Z",
    "refresh": "M17.65,6.35C16.2,4.9 14.21,4 12,4A8,8 0 0,0 4,12A8,8 0 0,0 12,20C15.73,20 18.84,17.45 19.73,14H17.65C16.83,16.33 14.61,18 12,18A6,6 0 0,1 6,12A6,6 0 0,1 12,6C13.66,6 15.14,6.69 16.22,7.78L13,11H20V4L17.65,6.35Z",
    "robot-vacuum": "M12,2C14.65,2 17.19,3.06 19.07,4.93C20.94,6.81 22,9.35 22,12C22,14.65 20.94,17.19 19.07,19.07C17.19,20.94 14.65,22 12,22C9.35,22 6.81,20.94 4.93,19.07C3.06,17.19 2,14.65 2,12C2,9.35 3.06,6.81 4.93,4.93C6.81,3.06 9.35,2 12,2M12,4C9.88,4 7.84,4.84 6.34,6.34C4.84,7.84 4,9.88 4,12C4,14.12 4.84,16.16 6.34,17.66C7.84,19.16 9.88,20 12,20C14.12,20 16.16,19.16 17.66,17.66C19.16,16.16 20,14.12 20,12C20,9.88 19.16,7.84 17.66,6.34C16.16,4.84 14.12,4 12,4M12,6C13.59,6 15.12,6.63 16.24,7.76C17.37,8.88 18,10.41 18,12H6C6,10.41 6.63,8.88 7.76,7.76C8.88,6.63 10.41,6 12,6Z",
    "shield-home-outline": "M12 1L3 5V11C3 16.5 6.8 21.7 12 23C17.2 21.7 21 16.5 21 11V5L12 1M19 11C19 15.5 16 19.7 12 20.9C8 19.7 5 15.6 5 11V6.3L12 3.2L19 6.3V11M12 6.5L7 11H8.5V15H15.5V11H17L12 6.5Z",
    "shower": "M21,14V15C21,16.91 19.93,18.57 18.35,19.41L19,22H17L16.5,20C16.33,20 16.17,20 16,20H8C7.83,20 7.67,20 7.5,20L7,22H5L5.65,19.41C4.07,18.57 3,16.91 3,15V14H2V12H20V5A1,1 0 0,0 19,4C18.5,4 18.12,4.34 18,4.79C18.63,5.33 19,6.13 19,7H13A3,3 0 0,1 16,4C16.06,4 16.11,4 16.17,4C16.58,2.84 17.69,2 19,2A3,3 0 0,1 22,5V14H21V14M19,14H5V15A3,3 0 0,0 8,18H16A3,3 0 0,0 19,15V14Z",
    "silverware-fork-knife": "M11,9H9V2H7V9H5V2H3V9C3,11.12 4.66,12.84 6.75,12.97V22H9.25V12.97C11.34,12.84 13,11.12 13,9V2H11V9M16,6V14H18.5V22H21V2C18.24,2 16,4.24 16,6Z",
    "sofa": "M12.5 7C12.5 5.89 13.39 5 14.5 5H18C19.1 5 20 5.9 20 7V9.16C18.84 9.57 18 10.67 18 11.97V14H12.5V7M6 11.96V14H11.5V7C11.5 5.89 10.61 5 9.5 5H6C4.9 5 4 5.9 4 7V9.15C5.16 9.56 6 10.67 6 11.96M20.66 10.03C19.68 10.19 19 11.12 19 12.12V15H5V12C5 10.9 4.11 10 3 10S1 10.9 1 12V17C1 18.1 1.9 19 3 19V21H5V19H19V21H21V19C22.1 19 23 18.1 23 17V12C23 10.79 21.91 9.82 20.66 10.03Z",
    "sort-variant": "M3,13H15V11H3M3,6V8H21V6M3,18H9V16H3V18Z",
    "timer-outline": "M12,20A7,7 0 0,1 5,13A7,7 0 0,1 12,6A7,7 0 0,1 19,13A7,7 0 0,1 12,20M19.03,7.39L20.45,5.97C20,5.46 19.55,5 19.04,4.56L17.62,6C16.07,4.74 14.12,4 12,4A9,9 0 0,0 3,13A9,9 0 0,0 12,22C17,22 21,17.97 21,13C21,10.88 20.26,8.93 19.03,7.39M11,14H13V8H11M15,1H9V3H15V1Z",
    "transmission-tower": "M8.28,5.45L6.5,4.55L7.76,2H16.23L17.5,4.55L15.72,5.44L15,4H9L8.28,5.45M18.62,8H14.09L13.3,5H10.7L9.91,8H5.38L4.1,10.55L5.89,11.44L6.62,10H17.38L18.1,11.45L19.89,10.56L18.62,8M17.77,22H15.7L15.46,21.1L12,15.9L8.53,21.1L8.3,22H6.23L9.12,11H11.19L10.83,12.35L12,14.1L13.16,12.35L12.81,11H14.88L17.77,22M11.4,15L10.5,13.65L9.32,18.13L11.4,15M14.68,18.12L13.5,13.64L12.6,15L14.68,18.12Z",
    "transmission-tower-off": "M22.1 21.5L2.4 1.7L1.1 3L6.1 8H5.4L4.1 10.5L5.9 11.4L6.6 10H8.1L9.1 11L6.2 22H8.3L8.5 21.1L12 15.9L15.5 21.1L15.7 22H17.8L17 18.8L20.9 22.7L22.1 21.5M9.3 18.1L10.5 13.6L11.4 14.9L9.3 18.1M14.7 18.1L12.6 15L12.8 14.7L14.1 16L14.7 18.1M14.2 11H14.9L15.1 11.9L14.2 11M14.1 8H18.6L19.9 10.6L18.1 11.5L17.4 10H13.2L10.2 7L10.7 5H13.3L14.1 8M8.4 5.2L6.9 3.7L7.8 2H16.3L17.6 4.5L15.8 5.4L15 4H9L8.4 5.2Z",
    "tumble-dryer": "M6,2H18A2,2 0 0,1 20,4V20A2,2 0 0,1 18,22H6A2,2 0 0,1 4,20V4A2,2 0 0,1 6,2M7,4A1,1 0 0,0 6,5A1,1 0 0,0 7,6A1,1 0 0,0 8,5A1,1 0 0,0 7,4M10,4A1,1 0 0,0 9,5A1,1 0 0,0 10,6A1,1 0 0,0 11,5A1,1 0 0,0 10,4M12,8A6,6 0 0,0 6,14A6,6 0 0,0 12,20A6,6 0 0,0 18,14A6,6 0 0,0 12,8M8.11,10.5H10C9.76,11.88 10,12.67 10.58,13.29C11.68,14.36 12.16,15.71 11.89,17.5H10C10.24,16.12 10,15.33 9.42,14.71C8.32,13.64 7.85,12.29 8.11,10.5M12.11,10.5H14C13.76,11.88 14,12.67 14.58,13.29C15.68,14.36 16.16,15.71 15.89,17.5H14C14.24,16.12 14,15.33 13.42,14.71C12.32,13.64 11.85,12.29 12.11,10.5Z",
    "undo": "M12.5,8C9.85,8 7.45,9 5.6,10.6L2,7V16H11L7.38,12.38C8.77,11.22 10.54,10.5 12.5,10.5C16.04,10.5 19.05,12.81 20.1,16L22.47,15.22C21.08,11.03 17.15,8 12.5,8Z",
    "upload": "M9,16V10H5L12,3L19,10H15V16H9M5,20V18H19V20H5Z",
    "water-alert-outline": "M12 3.25C12 3.25 6 10 6 14C6 17.32 8.69 20 12 20C15.31 20 18 17.32 18 14C18 10 12 3.25 12 3.25M12 18C9.79 18 8 16.21 8 14C8 11.96 10.04 8.96 12 6.43C13.96 8.96 16 11.96 16 14C16 16.21 14.21 18 12 18M20 7H22V13H20V7M20 15H22V17H20V15Z",
    "water-boiler": "M8 2C6.89 2 6 2.89 6 4V16C6 17.11 6.89 18 8 18H9V20H6V22H9C10.11 22 11 21.11 11 20V18H13V20C13 21.11 13.89 22 15 22H18V20H15V18H16C17.11 18 18 17.11 18 16V4C18 2.89 17.11 2 16 2H8M12 4.97A2 2 0 0 1 14 6.97A2 2 0 0 1 12 8.97A2 2 0 0 1 10 6.97A2 2 0 0 1 12 4.97M10 14.5H14V16H10V14.5Z",
    "weather-night": "M17.75,4.09L15.22,6.03L16.13,9.09L13.5,7.28L10.87,9.09L11.78,6.03L9.25,4.09L12.44,4L13.5,1L14.56,4L17.75,4.09M21.25,11L19.61,12.25L20.2,14.23L18.5,13.06L16.8,14.23L17.39,12.25L15.75,11L17.81,10.95L18.5,9L19.19,10.95L21.25,11M18.97,15.95C19.8,15.87 20.69,17.05 20.16,17.8C19.84,18.25 19.5,18.67 19.08,19.07C15.17,23 8.84,23 4.94,19.07C1.03,15.17 1.03,8.83 4.94,4.93C5.34,4.53 5.76,4.17 6.21,3.85C6.96,3.32 8.14,4.21 8.06,5.04C7.79,7.9 8.75,10.87 10.95,13.06C13.14,15.26 16.1,16.22 18.97,15.95M17.33,17.97C14.5,17.81 11.7,16.64 9.53,14.5C7.36,12.31 6.2,9.5 6.04,6.68C3.23,9.82 3.34,14.64 6.35,17.66C9.37,20.67 14.19,20.78 17.33,17.97Z",
    "window-closed-variant": "M21 20V2H3V20H1V23H23V20M19 4V11H13V4M5 4H11V11H5M5 20V13H11V20M13 20V13H19V20Z",
    "window-shutter": "M3 4H21V8H19V20H17V8H7V20H5V8H3V4M8 9H16V11H8V9M8 12H16V14H8V12M8 15H16V17H8V15M8 18H16V20H8V18Z",
}

# Stand-ins for Home Assistant's <ha-icon> (MDI paths above, the "house-rules" icon set through window.customIcons
# as Home Assistant resolves it) and <ha-card>.
HA_ELEMENTS = (
    "const ICONS = "
    + json.dumps(ICONS)
    + ";"
    + r"""
customElements.define("ha-icon", class extends HTMLElement {
  static get observedAttributes() { return ["icon"]; }
  set icon(value) { this._icon = value; this._draw(); }
  get icon() { return this._icon; }
  connectedCallback() { this._icon ??= this.getAttribute("icon"); this._draw(); }
  attributeChangedCallback(_, __, value) { this._icon = value; this._draw(); }
  async _draw() {
    const name = this._icon || "";
    const [set, icon] = name.includes(":") ? name.split(":") : ["mdi", name];
    let path = ICONS[icon] || "";
    if (set !== "mdi" && window.customIcons?.[set]) path = (await window.customIcons[set].getIcon(icon)).path;
    // As Home Assistant draws it: <ha-icon> left inline, its icon an inline-flex box on the line's middle
    this.innerHTML = '<span style="display:inline-flex;vertical-align:middle;width:var(--mdc-icon-size,24px);height:var(--mdc-icon-size,24px)"><svg viewBox="0 0 24 24" style="width:100%;height:100%;display:block;fill:currentColor"><path d="' + path + '"/></svg></span>';
  }
});
// Home Assistant's entity picker, as drawn when filled: the entity's icon, name and area.
customElements.define("ha-selector", class extends HTMLElement {
  set value(v) { this._value = v; this._draw(); }
  get value() { return this._value; }
  connectedCallback() { this._draw(); }
  _draw() {
    const many = Array.isArray(this._value) ? this._value : [this._value];
    Object.assign(this.style, { display: "block", borderRadius: "10px 10px 0 0", background: "var(--secondary-background-color, #f3f3f3)",
      borderBottom: "1px solid var(--secondary-text-color)", padding: "8px 14px", minHeight: "40px", boxSizing: "border-box" });
    this.innerHTML = many.filter(Boolean).map((id) => {
      const area = this.hass?.areas?.[this.hass?.entities?.[id]?.area_id]?.name || "";
      return '<div style="font-size:15px;color:var(--primary-text-color)">' + (this.hass?.states?.[id]?.attributes?.friendly_name || id) + '</div><div style="font-size:12px;color:var(--secondary-text-color)">' + area + '</div>';
    }).join("") || '<div style="font-size:15px;line-height:24px;color:var(--secondary-text-color)">Entity</div>';
  }
});
customElements.define("ha-card", class extends HTMLElement {
  connectedCallback() {
    Object.assign(this.style, {
      display: "block", borderRadius: "12px", boxSizing: "border-box", color: "var(--primary-text-color)",
      background: "var(--ha-card-background, var(--card-background-color))",
      border: "1px solid var(--divider-color)",
    });
  }
});
"""
)


def ago(minutes: float) -> float:
    return NOW_TS - minutes * 60


# ---------- mock house: neutral names only ----------
ENTITIES = {
    "light.kitchen": ("Kitchen ceiling", "on"),
    "light.living_room": ("Living room lamp", "off"),
    "light.bedroom": ("Bedroom light", "off"),
    "light.office": ("Office desk lamp", "off"),
    "light.hallway": ("Hallway light", "off"),
    "binary_sensor.kitchen_window": ("Kitchen window", "off"),
    "binary_sensor.living_room_window": ("Living room window", "off"),
    "binary_sensor.bedroom_window": ("Bedroom window", "on"),
    "binary_sensor.hallway_motion": ("Hallway motion", "off"),
    "binary_sensor.office_motion": ("Office motion", "off"),
    "climate.living_room": ("Living room AC", "off"),
    "climate.bedroom": ("Bedroom AC", "off"),
    "cover.bedroom_shutter": ("Bedroom shutter", "open"),
    "sensor.hallway_illuminance": ("Hallway illuminance", "12"),
    "sensor.office_illuminance": ("Office illuminance", "240"),
    "switch.tv": ("TV plug", "on"),
    "switch.iron": ("Iron", "off"),
    "switch.office_strip": ("Office power strip", "on"),
    # The load shedding rule's loads (the power card and the panel's Load shedding tab).
    "switch.water_heater": ("Water heater", "off"),
    "switch.tumble_dryer": ("Tumble dryer", "off"),
    "switch.ev_charger": ("EV charger", "on"),
    # The kitchen_leak rule's sheet.
    "binary_sensor.sink_leak": ("Under the sink", "on"),
    "switch.dishwasher": ("Dishwasher", "off"),
}
# Entity icons, as Home Assistant puts them in the state's attributes.
ENTITY_ICONS = {
    "switch.water_heater": "mdi:water-boiler",
    "switch.tumble_dryer": "mdi:tumble-dryer",
    "switch.ev_charger": "mdi:ev-station",
}
UNITS = {"sensor.hallway_illuminance": "lx", "sensor.office_illuminance": "lx"}
DEVICE_CLASSES = {
    "binary_sensor.kitchen_window": "window",
    "binary_sensor.living_room_window": "window",
    "binary_sensor.bedroom_window": "window",
    "binary_sensor.hallway_motion": "motion",
    "binary_sensor.office_motion": "motion",
    "cover.bedroom_shutter": "shutter",
    "sensor.hallway_illuminance": "illuminance",
    "sensor.office_illuminance": "illuminance",
}
# Home Assistant areas (the Rooms tab's Discover and area pickers); the bathroom has no room yet.
AREAS = {
    "kitchen": {"area_id": "kitchen", "name": "Kitchen", "icon": "mdi:silverware-fork-knife"},
    "living_room": {"area_id": "living_room", "name": "Living room", "icon": "mdi:sofa"},
    "bedroom": {"area_id": "bedroom", "name": "Bedroom", "icon": "mdi:bed"},
    "office": {"area_id": "office", "name": "Office", "icon": "mdi:desk"},
    "hallway": {"area_id": "hallway", "name": "Hallway", "icon": "mdi:door"},
    "bathroom": {"area_id": "bathroom", "name": "Bathroom", "icon": "mdi:shower"},
}

ROOMS = {
    "Kitchen": {"light": "light.kitchen", "opening": "binary_sensor.kitchen_window"},
    "Living room": {
        "light": "light.living_room",
        "opening": "binary_sensor.living_room_window",
        "climate": "climate.living_room",
    },
    "Bedroom": {
        "light": "light.bedroom",
        "opening": "binary_sensor.bedroom_window",
        "climate": "climate.bedroom",
        "covers": ["cover.bedroom_shutter"],
        "naps": [{"start": "13:30", "end": "15:00"}],
    },
    "Office": {
        "light": "light.office",
        "presence": "binary_sensor.office_motion",
        "illuminance": "sensor.office_illuminance",
    },
    "Hallway": {
        "light": "light.hallway",
        "presence": "binary_sensor.hallway_motion",
        "illuminance": "sensor.hallway_illuminance",
        "area": "hallway",
    },
}
# The rules' configuration the Rooms tab reads (which rules use a room).
RAW_RULES = [
    {"id": "vacuum_lights", "type": "vacuum_follow", "name": "Vacuum lights"},
    {"id": "vacuum_guard", "type": "vacuum_guard", "name": "Vacuum guard"},
    {"id": "hallway_presence", "type": "presence_light", "name": "Hallway presence", "room": "Hallway"},
    {"id": "office_presence", "type": "presence_light", "name": "Office presence", "room": "Office"},
    {"id": "garage_chime", "type": "sensor_chime", "name": "Garage door chime", "respect": ["nap"]},
    {"id": "bedroom_covers", "type": "cover_schedule", "name": "Bedroom shutters", "room": "Bedroom"},
    {"id": "front_doorbell", "type": "doorbell", "name": "Front doorbell", "rooms": ["Office"]},
    {
        "id": "kitchen_leak",
        "type": "leak_guard",
        "name": "Kitchen leak",
        "sensors": ["binary_sensor.sink_leak"],
        "cut": ["switch.dishwasher"],
        "lights": ["light.kitchen", "light.hallway"],
        "chime": "media_player.living_room",
        "notify": "critical",
    },
]


def rule(rid, rtype, name, state, detail="", last_run=None, stats=None, dry_run=False, **attributes):
    return {
        "id": rid,
        "type": rtype,
        "name": name,
        "state": state,
        "detail": detail,
        "blocked": None,
        "snoozed_until": None,
        "last_run": last_run,
        "dry_run": dry_run,
        "stats": {"count": 0, "kwh": 0.0, **(stats or {})},
        "attributes": attributes,
    }


def timer(entity_id, name, total_minutes, left_minutes):
    total = total_minutes * 60
    ends = NOW_TS + left_minutes * 60
    return {
        "rule": "timed_plugs",
        "entity_id": entity_id,
        "name": name,
        "started": ends - total,
        "ends": ends,
        "total": total,
    }


# A signal of the grid operator on three of four groups (the Load shedding tab, with a grid_dimming rule).
def dimmed(name, slug, state, power, limit, since=None, again_at=None):
    return {
        "name": name,
        "signal": since is not None,
        "since": since,
        "state": state,
        "power": power,
        "limit": limit,
        "command": f"switch.{slug}_dimming",
        "power_entity": f"sensor.{slug}_power",
        "ends": None,
        "again_at": again_at,
    }


def signal(name, start, lasted, before, limit, under_after, status="complied"):
    return {
        "name": name,
        "start": start,
        "end": None if lasted is None else start + lasted * 60,
        "before": before,
        "limit": limit,
        "under_after": under_after,
        "status": status,
    }


DIMMING = rule(
    "grid_dimming",
    "grid_dimming",
    "Grid dimming",
    "active",
    groups=[
        dimmed("Heat pump", "heat_pump", "dimmed", 3600, 4800, ago(34)),
        dimmed("Wallbox", "wallbox", "dimmed", 4100, 4200, ago(34)),
        dimmed("Battery", "battery", "above", 5200, 4200, ago(0.5), NOW_TS + 20),
        dimmed("Air conditioning", "air_conditioning", "idle", 900, 4200),
    ],
    signals_from=ago(90 * 1440),
    proof={"signals": 23, "complied": 19, "late": 1, "unknown": 0, "years": [2026]},
    signals=[
        signal("Battery", ago(0.5), None, 6800, 4200, None, "running"),
        signal("Wallbox", ago(34), None, 11000, 4200, 20, "running"),
        signal("Heat pump", ago(34), None, 5900, 4800, 15, "running"),
        signal("Wallbox", ago(3 * 1440 - 215), 108, 11000, 4200, 15),
        signal("Heat pump", ago(3 * 1440 - 215), 108, 2100, 4800, 0),
        signal("Battery", ago(7 * 1440 - 190), 52, 7400, 4200, 250, "late"),
    ],
)

# The rooms lit by presence (the Activity tab's tiles): the room empty, its lights go off in 75 s.
PRESENCE = [
    {
        "rule": "hallway_presence",
        "room": "Hallway",
        "name": "Hallway presence",
        "lights": ["light.hallway_ceiling"],
        "names": ["Hallway ceiling"],
        "present": False,
        "ends": NOW_TS + 75,
        "total": 120,
    },
]

TIMERS = [
    timer("switch.coffee_machine", "Coffee machine", 30, 12.7),
    timer("switch.iron", "Iron", 60, 41),
    timer("switch.towel_rail", "Towel rail", 120, 95),
]

# The house's power today (VA), every 5 min since midnight: a quiet night, the EV charger at dawn, the oven at noon.
POWER_KEYS = [
    (0, 3200),
    (6, 2900),
    (6.3, 8600),
    (7.2, 6900),
    (8, 4200),
    (11, 4600),
    (12.6, 9400),
    (12.8, 7600),
    (14.5, 7400),
]


def power_at(hour: float) -> float:
    for (h0, w0), (h1, w1) in pairwise(POWER_KEYS):
        if h0 <= hour <= h1:
            return w0 + (w1 - w0) * (hour - h0) / (h1 - h0)
    return POWER_KEYS[-1][1]


MIDNIGHT = NOW_TS - 14.5 * 3600
SHEDDING = rule(
    "load_shedding",
    "load_shedding",
    "Load shedding",
    "active",
    "Water heater, Tumble dryer",
    ago(105),
    {"count": 5},
    power=7400,
    max_power=9000,
    restore_below=7000,
    unit="VA",
    margin=1600,
    loads=["switch.water_heater", "switch.tumble_dryer", "switch.ev_charger"],
    consumers=[
        {"entity_id": "sensor.oven_power", "name": "Oven", "power": 2600},
        {"entity_id": "sensor.heat_pump_power", "name": "Heat pump", "power": 2100},
        {"entity_id": "sensor.dishwasher_power", "name": "Dishwasher", "power": 1900},
    ],
    shed=["switch.water_heater", "switch.tumble_dryer"],
    shed_info={
        "switch.water_heater": {"at": ago(108), "power": 2200},
        "switch.tumble_dryer": {"at": ago(105), "power": 2400, "mode": "pause"},
    },
    today={
        "shed": 3,
        "avoided": 1,
        "peak": 9400,
        "peak_at": ago(108),
        "points": [[MIDNIGHT + i * 300, round(power_at(i / 12))] for i in range(175)],
        "events": [
            {
                "ts": MIDNIGHT + 6.3 * 3600,
                "action": "shed",
                "entity_id": "switch.ev_charger",
                "name": "EV charger",
                "power": 3700,
                "house": 9200,
                "off_for": None,
            },
            {
                "ts": MIDNIGHT + 7 * 3600 + 600,
                "action": "restored",
                "entity_id": "switch.ev_charger",
                "name": "EV charger",
                "power": 3700,
                "house": 6900,
                "off_for": 3120,
            },
            {
                "ts": ago(108),
                "action": "shed",
                "entity_id": "switch.water_heater",
                "name": "Water heater",
                "power": 2200,
                "house": 9400,
                "off_for": None,
            },
            {
                "ts": ago(105),
                "action": "paused",
                "entity_id": "switch.tumble_dryer",
                "name": "Tumble dryer",
                "power": 2400,
                "house": 9100,
                "off_for": None,
            },
        ],
    },
    forced=False,
)
LEAK = rule(
    "kitchen_leak",
    "leak_guard",
    "Kitchen leak",
    "alert",
    "Under the sink · dishwasher cut off",
    ago(4),
    sensors=["binary_sensor.sink_leak"],
    wet=["binary_sensor.sink_leak"],
    cut=["switch.dishwasher"],
)
RULES = [
    rule("fridge_plugs", "keep_on", "Fridge & freezer", "armed", "2/2 on", ago(180), {"count": 3}, on=2),
    rule("timed_plugs", "auto_off", "Timed plugs", "active", "", ago(18), {"count": 87, "kwh": 1.4}, timers=TIMERS),
    rule("tv_standby", "standby_cut", "TV standby", "armed", "", ago(600), {"count": 41, "kwh": 6.2}),
    SHEDDING,
    rule("doorbell_flash", "sensor_flash", "Doorbell flash", "armed", "", ago(95)),
    rule("garage_chime", "sensor_chime", "Garage door chime", "armed", "", ago(240), {"count": 9}),
    rule("front_doorbell", "doorbell", "Front doorbell", "armed", "", ago(1440), {"count": 2}),
    rule("dishwasher_resume", "appliance_resume", "Dishwasher resume", "waiting", "Programme at 62 %", ago(4)),
    rule("washer_done", "cycle_done", "Washing machine", "active", "Cycle running · 38 min", ago(52), {"count": 14}),
    rule("freezer_guard", "cold_guard", "Freezer", "armed", "", None),
    rule("vacuum_lights", "vacuum_follow", "Vacuum lights", "active", "Kitchen", ago(6)),
    rule("vacuum_guard", "vacuum_guard", "Vacuum guard", "armed", "", ago(300)),
    rule("hallway_presence", "presence_light", "Hallway presence", "active", "Hallway", ago(4)),
    rule("office_presence", "presence_light", "Office presence", "disabled"),
    rule("away_lights", "presence_sim", "Away lights", "idle"),
    rule("front_lock", "lock_guard", "Front door lock", "armed", "Locked", ago(70), {"count": 22}),
    rule("leaving_home", "departure_check", "Leaving home", "armed", "", ago(130), dry_run=True),
    rule("bedroom_covers", "cover_schedule", "Bedroom shutters", "armed", "close 21:42", ago(290)),
    LEAK,
]
# A rule paused from the Rules tab, one stepping back after its plug was switched by hand (2.0.0).
for _r in RULES:
    if _r["id"] == "garage_chime":
        _r.update(state="snoozed", snoozed_until=NOW_TS + 90 * 60)
    if _r["id"] == "tv_standby":
        _r.update(state="backoff", backoff_until=NOW_TS + 25 * 60, backoff_entity="switch.tv")

# The appliance running a cycle (Activity tab): its end estimated from the past cycles.
CYCLES = [
    {
        "rule": "washer_done",
        "name": "Washing machine",
        "entity_id": "sensor.washer_power",
        "phase": "running",
        "started": ago(52),
        "ends": NOW_TS + 41 * 60,
        "total": 93 * 60,
        "accuracy": 240,
        "learnt": 14,
        "energy_kwh": 0.62,
        "cost": 0.13,
        "cycles": 412,
        "maintenance_in": 8,
        "done_at": None,
        "progress": 56,
    }
]

# Rules suggested from the habits of the house (Suggestions tab).
SUGGESTIONS = [
    {
        "id": "auto_off_iron",
        "type": "auto_off",
        "entity_id": "switch.iron",
        "count": 23,
        "minutes": 58,
        "rule": {"id": "auto_off_iron", "type": "auto_off", "entity_id": ["switch.iron"], "duration": "01:00:00"},
        "yaml": "id: auto_off_iron\ntype: auto_off\nentity_id:\n  - switch.iron\nduration: 01:00:00\n",
    },
    {
        "id": "standby_cut_office_strip",
        "type": "standby_cut",
        "entity_id": "switch.office_strip",
        "count": 18,
        "watts": 6.0,
        "kwh_year": 17.5,
        "rule": {"id": "standby_cut_office_strip", "type": "standby_cut"},
        "yaml": "id: standby_cut_office_strip\ntype: standby_cut\nplugs:\n  - entity_id: switch.office_strip\n    power: sensor.office_strip_power\nbelow: 8\n",
    },
]

JOURNAL_LINES = [
    (310, "vacuum_guard", "Vacuum guard", "vacuum_guard", "return to base", "Bedroom window open", "ok"),
    (290, "bedroom_covers", "Bedroom shutters", "cover_schedule", "opened", "Bedroom shutter · on wake-up", "ok"),
    (240, "garage_chime", "Garage door chime", "sensor_chime", "chime", "Garage door opened", "ok"),
    (180, "fridge_plugs", "Fridge & freezer", "keep_on", "turn on", "Freezer plug back on (attempt 1)", "ok"),
    (150, "hallway_presence", "Hallway presence", "presence_light", "turn on", "Presence · 8 lx", "ok"),
    (146, "hallway_presence", "Hallway presence", "presence_light", "turn off", "No presence for 30 s", "ok"),
    (95, "doorbell_flash", "Doorbell flash", "sensor_flash", "flash", "Living room lamp · 6 s", "ok"),
    (70, "front_lock", "Front door lock", "lock_guard", "lock", "Door closed for 30 s", "ok"),
    (66, "front_lock", "Front door lock", "lock_guard", "lock", "Lock jammed", "failed"),
    (52, "washer_done", "Washing machine", "cycle_done", "cycle start", "Power above 10 W", "ok"),
    (130, "leaving_home", "Leaving home", "departure_check", "would_call", "switch.turn_off · Iron", "dry"),
    (120, "tv_standby", "TV standby", "standby_cut", "standby_off", "TV plug · 7 W", "ok"),
    (35, "hallway_presence", "Hallway presence", "presence_light", "skip", "Bright enough (240 lx)", "skipped"),
    (18, "timed_plugs", "Timed plugs", "auto_off", "timer", "Coffee machine · 30 min", "ok"),
    (9, "vacuum_lights", "Vacuum lights", "vacuum_follow", "turn on", "Living room", "ok"),
    (6, "vacuum_lights", "Vacuum lights", "vacuum_follow", "turn on", "Kitchen (living room off)", "ok"),
    (4, "kitchen_leak", "Kitchen leak", "leak_guard", "alert", "Under the sink · dishwasher cut off", "active"),
    (4, "dishwasher_resume", "Dishwasher resume", "appliance_resume", "blocked", "Kept off by Kitchen leak", "skipped"),
    (20, "timed_plugs", "Timed plugs", "auto_off", "restored", "Iron · 52 min", "ok"),
    (30, "garage_chime", "Garage door chime", "sensor_chime", "snoozed", "16:00", "ok"),
    (35, "tv_standby", "TV standby", "standby_cut", "backoff", "TV plug · 14:55", "ok"),
    (28, "garage_chime", "Garage door chime", "sensor_chime", "skipped", "Garage door · snoozed", "skipped"),
]
JOURNAL = [
    {"ts": ago(m), "rule": rid, "name": name, "type": rtype, "action": action, "detail": detail, "result": result}
    for m, rid, name, rtype, action, detail, result in JOURNAL_LINES
]
# Yesterday too, so the journal shows two days.
JOURNAL[:0] = [
    {
        "ts": ago(60 * 20),
        "rule": "washer_done",
        "name": "Washing machine",
        "type": "cycle_done",
        "action": "notify",
        "detail": "Cycle done · 1 h 12",
        "result": "ok",
    },
    {
        "ts": ago(60 * 19),
        "rule": "timed_plugs",
        "name": "Timed plugs",
        "type": "auto_off",
        "action": "turn off",
        "detail": "Towel rail after 2 h",
        "result": "ok",
    },
]

SETTINGS = {
    "quiet_hours": {"start": "22:30", "end": "07:00"},
    "notify": "notify.mobile_app_phone",
    "alarm": "alarm_control_panel.home",
    "repairs": True,
    "notify_actions": True,
    "calendar": ["calendar.bank_holidays"],
    "calendar_match": None,
}
SOURCE = {
    "mode": "yaml",
    "path": "/config/house_rules.yaml",
    "files": ["/config/house_rules.yaml"],
    "modified": ago(2),
    "error": None,
    "last_reload": {"ts": ago(2), "rules": ["kitchen_leak", "dishwasher_resume"]},
}

RULE_YAML = {
    "kitchen_leak": """id: kitchen_leak
name: Kitchen leak
type: leak_guard
sensors:
  - binary_sensor.sink_leak
cut:
  - switch.dishwasher
lights:
  - light.kitchen
  - light.hallway
chime: media_player.living_room
notify: critical
""",
}
YAML_FILE = """# House Rules — edited here, in the panel, or both.
settings:
  quiet_hours: {start: "22:30", end: "07:00"}
  notify: notify.mobile_app_phone
  alarm: alarm_control_panel.home

rooms:
  Kitchen: {light: light.kitchen, opening: binary_sensor.kitchen_window}
  Living room:
    light: light.living_room
    opening: binary_sensor.living_room_window
    climate: climate.living_room
  Hallway:
    light: light.hallway
    presence: binary_sensor.hallway_motion
    illuminance: sensor.hallway_illuminance

rules:
  - id: fridge_plugs
    name: Fridge & freezer
    type: keep_on
    entity_id: [switch.fridge_plug, switch.freezer_plug]
    delay: "00:00:10"

  - id: timed_plugs
    name: Timed plugs
    type: auto_off
    label: auto_off        # duree_30min, duree_1h... on each plug

  - id: vacuum_lights
    name: Vacuum lights
    type: vacuum_follow
    vacuum: vacuum.robot
    room_sensor: sensor.robot_current_room

  - id: hallway_presence
    name: Hallway presence
    type: presence_light
    room: Hallway
    dark_below: 30
    off_delay: "00:00:30"

  - id: kitchen_leak
    name: Kitchen leak
    type: leak_guard
    sensors: [binary_sensor.sink_leak]
    cut: [switch.dishwasher]
    lights: [light.kitchen, light.hallway]
    notify: critical
"""
PROPOSALS = [
    {
        "source": "label",
        "label": "keep_on",
        "rule": {"id": "aquarium_plugs", "type": "keep_on", "name": "Aquarium plugs"},
    },
    {
        "source": "automation",
        "automation_entity": "automation.garage_light_alert",
        "alias": "Garage light alert",
        "rule": {"id": "garage_light_alert", "type": "sensor_flash", "name": "Garage light alert"},
    },
    {
        "source": "automation",
        "automation_entity": "automation.dryer_finished",
        "alias": "Dryer finished",
        "rule": {"id": "dryer_done", "type": "cycle_done", "name": "Dryer finished"},
    },
]


def snapshot(rules=None):
    rules = RULES if rules is None else rules
    alerts = [r for r in rules if r["state"] == "alert"]
    timers = [t for r in rules if r["type"] == "auto_off" and r["state"] == "active" for t in TIMERS]
    return {
        "rules": rules,
        "errors": {},
        "rooms": ROOMS,
        "raw": {"rooms": ROOMS, "rules": RAW_RULES},
        "settings": SETTINGS,
        "timers": timers,
        "restored": {"ts": ago(20), "count": 3},
        "cycles": CYCLES,
        "master": True,
        "suggestions": SUGGESTIONS,
        "presence": [
            p
            for r in rules
            if r["type"] == "presence_light" and r["state"] == "active"
            for p in PRESENCE
            if p["rule"] == r["id"]
        ],
        "alerts": alerts,
        "journal": JOURNAL,
        "conditions": {
            "quiet": False,
            "away": False,
            "alarm": False,
            "vacation": False,
            "calendar": None,
            "people_home": 2,
        },
        "source": SOURCE,
        "claims": {},
        "stats": {
            "count": sum(r["stats"]["count"] for r in rules),
            "kwh": round(sum(r["stats"]["kwh"] for r in rules), 2),
        },
    }


# An evening on vacation, at 20:42 (the presence simulation runs, the office lamp does not answer).
EVENING = "2026-11-20T20:42:00Z"
EVENING_TS = datetime.fromisoformat(EVENING).timestamp()
MIDNIGHT = datetime.fromisoformat("2026-11-20T00:00:00Z").timestamp()


def hm(hour, minute=0):
    return hour * 3600 + minute * 60


def lit(light, start, end, spans, reason=None, tries=1, **more):
    return {
        "light": f"light.{light}",
        "start": start,
        "end": end,
        "spans": spans,
        "reason": reason,
        "tries": tries,
    }, more


def night(day, done, start, end, failed=()):
    missed = [{"light": f"light.{x}", "start": a, "end": b, "reason": reason} for x, a, b, reason in failed]
    return {"day": day, "total": done + len(missed), "done": done, "from": start, "to": end, "failed": missed}


SIMULATION = {
    **rule("away_lights", "presence_sim", "Away lights", "active", "", EVENING_TS - 97 * 60, {"count": 31}),
    "attributes": {"running": True, "source": "habits", "mode": "learned", "failing": ["light.office"]},
    "simulation": {
        "day": "2026-11-20",
        "midnight": MIDNIGHT,
        "when": "vacation",
        "away": True,
        "rooms": {
            "light.living_room": "Living room",
            "light.kitchen": "Kitchen",
            "light.office": "Office",
            "light.bedroom": "Bedroom",
        },
        "plan": {
            "light.living_room": [[hm(18, 45), hm(22, 50)]],
            "light.kitchen": [[hm(19, 10), hm(20, 5)], [hm(22), hm(22, 20)]],
            "light.office": [[hm(20, 28), hm(21, 30)]],
            "light.bedroom": [[hm(22, 30), hm(23, 20)]],
        },
        "today": [
            {**r, **more}
            for r, more in (
                lit("living_room", hm(18, 45), hm(22, 50), [[hm(18, 45), None]]),
                lit("kitchen", hm(19, 10), hm(20, 5), [[hm(19, 10), hm(20, 5)]], closed=hm(20, 5)),
                lit("office", hm(20, 28), hm(21, 30), [], "no_answer", 3),
            )
        ],
        "past": [
            night("2026-11-19", 5, hm(18, 41), hm(23, 25), [("office", hm(21, 10), hm(21, 25), "unavailable")]),
            night("2026-11-18", 6, hm(18, 41), hm(23, 25)),
            night("2026-11-17", 4, hm(18, 52), hm(23, 10)),
        ],
    },
}
EVENING_JOURNAL = [
    (118, "tv_standby", "TV standby", "standby_cut", "standby_off", "TV plug · 6 W", "ok"),
    (117, "away_lights", "Away lights", "presence_sim", "sim_on", "Living room lamp", "ok"),
    (92, "away_lights", "Away lights", "presence_sim", "sim_on", "Kitchen ceiling", "ok"),
    (37, "away_lights", "Away lights", "presence_sim", "sim_off", "Kitchen ceiling", "ok"),
    (13, "away_lights", "Away lights", "presence_sim", "sim_failed", "Office desk lamp · no answer", "failed"),
]


# What the wizard previews: the evening of a presence simulation not saved yet (the office lamp has no history).
PREVIEW = {k: SIMULATION["simulation"][k] for k in ("plan", "rooms")} | {"random": ["light.office"]}


def evening_snapshot():
    calm = {"leak_guard": "armed", "presence_sim": None, "auto_off": "armed", "presence_light": "armed"}
    rules = [{**r, "state": calm.get(r["type"], r["state"])} for r in RULES if calm.get(r["type"], "") is not None]
    keep = ("fridge_plugs", "timed_plugs", "tv_standby", "front_lock", "bedroom_covers", "kitchen_leak")
    rules = [{**r, "state": "armed", "detail": ""} for r in rules if r["id"] in keep]
    keys = ("rule", "name", "type", "action", "detail", "result")
    journal = [{"ts": EVENING_TS - m * 60, **dict(zip(keys, line, strict=True))} for m, *line in EVENING_JOURNAL]
    return {
        **snapshot([*rules, SIMULATION]),
        "cycles": [],
        "restored": None,
        "journal": journal,
        "lamps": {"light.living_room": "on", "light.kitchen": "off"},
    }


def hass_data(snap):
    states = {
        entity_id: {
            "entity_id": entity_id,
            "state": snap.get("lamps", {}).get(entity_id, state),
            "attributes": {
                "friendly_name": name,
                **({"unit_of_measurement": UNITS[entity_id]} if entity_id in UNITS else {}),
                **({"device_class": DEVICE_CLASSES[entity_id]} if entity_id in DEVICE_CLASSES else {}),
                **({"icon": ENTITY_ICONS[entity_id]} if entity_id in ENTITY_ICONS else {}),
            },
        }
        for entity_id, (name, state) in ENTITIES.items()
    }
    entities = {e: {"entity_id": e, "area_id": e.split(".")[1].rsplit("_", 1)[0]} for e in ENTITIES}
    for e in entities.values():
        if e["area_id"] not in AREAS:
            e["area_id"] = e["entity_id"].split(".")[1]
    return {
        "states": states,
        "areas": AREAS,
        "entities": entities,
        "snapshot": snap,
        "rule_yaml": RULE_YAML,
        "yaml": {
            "mode": "yaml",
            "path": "/config/house_rules.yaml",
            "text": YAML_FILE,
            "hash": "mock",
            "includes": False,
        },
        "proposals": PROPOSALS,
        "preview": PREVIEW,
    }


# A hass object as Home Assistant gives it: states, locale, dark mode, and a connection whose commands answer with the
# mock data (the panel and the cards share one subscription).
HASS = """(data, dark) => ({
    states: data.states, areas: data.areas, entities: data.entities, devices: {}, language: "en", locale: { language: "en", time_format: "24" }, themes: { darkMode: dark },
    panels: { "house-rules": {} }, callService: async () => {},
    connection: {
        subscribeMessage: (callback) => {
            setTimeout(() => callback(structuredClone(data.snapshot)), 0);
            return Promise.resolve(() => {});
        },
        sendMessagePromise: async (msg) => {
            if (msg.type === "house_rules/rule/yaml") return { yaml: data.rule_yaml[msg.rule_id] || "" };
            if (msg.type === "house_rules/simulation/preview") return structuredClone(data.preview);
            if (msg.type === "house_rules/yaml/get") return structuredClone(data.yaml);
            if (msg.type === "house_rules/import/analyze") return { proposals: structuredClone(data.proposals) };
            return {};
        },
    },
})"""

PANEL_MOUNT = (
    """async ([data, tab, dark]) => {
    await customElements.whenDefined("house-rules-panel");
    const el = document.createElement("house-rules-panel");
    el.panel = { url_path: "house-rules" };
    el.narrow = false;
    el.route = { path: `/${tab}` };
    el.hass = ("""
    + HASS
    + """)(data, dark);
    document.getElementById("root").appendChild(el);
    for (let i = 0; i < 100; i++) {
        await new Promise((r) => setTimeout(r, 20));
        const main = el.shadowRoot.querySelector("main");
        if (main && main.textContent.trim() !== "…") break;
    }
    await new Promise((r) => setTimeout(r, 100));
}"""
)

# Clicks an element of the panel (and waits for what it starts to render).
CLICK = """async (selector) => {
    const target = document.querySelector("house-rules-panel").shadowRoot.querySelector(selector);
    if (!target) throw new Error(`no ${selector}`);
    target.click();
    await new Promise((r) => setTimeout(r, 200));
}"""

# Each panel state of the README: the tab and the clicks after loading.
SHOTS = [
    {"file": "panel-activity", "tab": "activity"},
    {"file": "panel-simulation", "tab": "activity", "evening": True},
    {"file": "panel-rules", "tab": "rules"},
    # Tall enough for the bar that sticks to the bottom of the screen to come after the page
    {"file": "panel-rule-edit", "tab": "rules", "clicks": ['[data-edit="kitchen_leak"]'], "height": 1100},
    {"file": "panel-wizard", "tab": "rules", "clicks": ['[data-action="new"]']},
    {
        "file": "panel-wizard-simulation",
        "tab": "rules",
        "clicks": [
            '[data-action="new"]',
            '[data-wz-type="presence_sim"]',
            '[data-wz-all="lights"]',
            '[data-wz-toggle="lights|light.hallway"]',
        ],
        "height": 1000,
    },
    {"file": "panel-rooms", "tab": "rooms", "clicks": ['[data-pick-room="4"]']},
    {"file": "panel-power", "tab": "power"},
    {"file": "panel-dimming", "tab": "power", "dimming": True},
    {"file": "panel-journal", "tab": "journal"},
    {"file": "panel-suggestions", "tab": "suggestions"},
    {"file": "panel-yaml", "tab": "yaml"},
    {"file": "panel-settings", "tab": "settings", "clicks": ['[data-action="analyze"]']},
    # On a phone, with the normal header and the tall one (Settings > Header on phones)
    {"file": "phone", "tab": "activity", "phone": "normal"},
    {"file": "phone-tall", "tab": "activity", "phone": "tall"},
]

CARD_MOUNT = (
    """async ([data, tag, config, toggle, dark]) => {
    await customElements.whenDefined(tag);
    const card = document.createElement(tag);
    card.setConfig(config);
    card.hass = ("""
    + HASS
    + """)(data, dark);
    document.getElementById("root").appendChild(card);
    await new Promise((r) => setTimeout(r, 100));
    if (toggle) card.shadowRoot.getElementById("toggle").click();
    await new Promise((r) => setTimeout(r, 200));
}"""
)

# The cards at the other ha-* cards' size (a 460 px card, a 380 px mini card), at twice the pixel density.
CARD_SHOTS = [
    {"file": "card", "tag": "house-rules-card", "width": 492, "config": {}},
    {"file": "card-mini", "tag": "house-rules-mini-card", "width": 412, "config": {}},
    {"file": "card-mini-full", "tag": "house-rules-mini-card", "width": 492, "config": {}, "toggle": True},
    {"file": "card-timers", "tag": "house-rules-timers-card", "width": 492, "config": {}},
    {"file": "card-activity", "tag": "house-rules-activity-card", "width": 492, "config": {"limit": 8}},
    {"file": "card-simulation", "tag": "house-rules-simulation-card", "width": 492, "config": {}, "evening": True},
    {"file": "card-power", "tag": "house-rules-power-card", "width": 412, "config": {}},
]

# The animated header states: the rules that draw them, and the length of one loop of their animation (seconds).
CALM = [r for r in RULES if r["type"] == "keep_on"]
GIFS = [
    ("leak", [*CALM, LEAK], 1),
    ("lock", [*CALM, rule("front_lock", "lock_guard", "Front door lock", "alert", "Door unlocked for 10 min")], 1),
    ("light", [*CALM, rule("hallway_presence", "presence_light", "Hallway presence", "active", "Presence")], 3),
    ("vacuum", [*CALM, rule("vacuum_lights", "vacuum_follow", "Vacuum lights", "active", "Kitchen")], 12),
]
# The panel's own header scenes whose animations no card shows: the file, the tab, and the length of one loop.
PANEL_GIFS = [("header-panel-activity", "activity", 12), ("header-panel-power", "power", 1.5)]
GIF_FPS = 12
SEEK = """(t) => new Promise((done) => {
    const roots = [document];
    for (let i = 0; i < roots.length; i++) for (const el of roots[i].querySelectorAll("*")) if (el.shadowRoot) roots.push(el.shadowRoot);
    const all = roots.flatMap((r) => r.getAnimations());
    for (const a of all) { a.pause(); a.currentTime = t; }
    requestAnimationFrame(() => requestAnimationFrame(() => done(all.length)));
})"""
HEADER = """() => {
    const r = document.querySelector("#root > *").shadowRoot.querySelector(".hdr").getBoundingClientRect();
    return { x: r.x, y: r.y, width: r.width, height: r.height };
}"""


def page_html(theme, padding):
    variables = "".join(f"{k}:{v};" for k, v in {**THEMES[theme], **COMMON}.items())
    return f"""<!doctype html><html><head><meta charset="utf-8"><style>
:root {{ {variables} color-scheme: {theme}; }}
html, body {{ margin: 0; background: var(--primary-background-color); color: var(--primary-text-color);
             font-family: Roboto, "Segoe UI", Helvetica, Arial, sans-serif; }}
body {{ padding: {padding}px; }}
</style></head><body><div id="root"></div></body></html>"""


def open_page(browser, name, theme, width, scale, padding, now=NOW):
    """A page that mimics Home Assistant, with the frontend modules served from the repository."""
    context = browser.new_context(
        viewport={"width": width, "height": 200},
        device_scale_factor=scale,
        timezone_id="UTC",
        locale="en-US",
        color_scheme=theme,
    )
    page = context.new_page()
    page.on("pageerror", lambda err: print(f"{name}: page error: {err}"))
    page.clock.set_fixed_time(now)
    html = page_html(theme, padding)

    def serve(route):
        path = route.request.url.split("?")[0]
        if path.startswith(STATIC + "/"):
            file = FRONTEND / path.rsplit("/", 1)[-1]
            route.fulfill(content_type="text/javascript", body=file.read_text())
        else:
            route.fulfill(content_type="text/html", body=html)

    page.route("http://homeassistant.local/**", serve)
    page.goto(URL)
    page.add_script_tag(content=HA_ELEMENTS)
    page.add_script_tag(url=f"{STATIC}/house-rules-icons.js?v=1")
    return context, page


def render_panel(browser, shot, theme):
    name = shot["file"] + ("-dark" if theme == "dark" else "")
    context, page = open_page(
        browser,
        name,
        theme,
        390 if shot.get("phone") else PANEL_WIDTH,
        2 if shot.get("phone") else 1,
        0,
        EVENING if shot.get("evening") else NOW,
    )
    page.add_script_tag(url=f"{STATIC}/house-rules-panel.js?v=1", type="module")
    snap = evening_snapshot() if shot.get("evening") else snapshot()
    if shot.get("dimming"):
        snap = snapshot([DIMMING if r is SHEDDING else r for r in RULES])
    if shot.get("phone"):
        page.set_viewport_size({"width": 390, "height": 520})
        snap["settings"] = {**snap["settings"], "phone_header": shot["phone"]}
    if shot.get("height"):
        page.set_viewport_size({"width": PANEL_WIDTH, "height": shot["height"]})
    page.evaluate(PANEL_MOUNT, [hass_data(snap), shot["tab"], theme == "dark"])
    for selector in shot.get("clicks", []):
        page.evaluate(CLICK, selector)
    page.wait_for_timeout(200)
    save(name, page.screenshot(full_page=not shot.get("phone"), animations="disabled"))
    context.close()


def open_card(browser, name, theme, width, snap, tag, config, toggle=False, scale=2, now=NOW):
    context, page = open_page(browser, name, theme, width, scale, 16, now)
    page.add_script_tag(url=f"{STATIC}/house-rules-cards.js?v=1", type="module")
    page.evaluate(CARD_MOUNT, [hass_data(snap), tag, config, toggle, theme == "dark"])
    page.wait_for_timeout(200)
    return context, page


def render_card(browser, shot, theme):
    name = shot["file"] + ("-dark" if theme == "dark" else "")
    context, page = open_card(
        browser,
        name,
        theme,
        shot["width"],
        evening_snapshot() if shot.get("evening") else snapshot(),
        shot["tag"],
        shot["config"],
        shot.get("toggle", False),
        now=EVENING if shot.get("evening") else NOW,
    )
    save(name, page.locator("#root").screenshot(animations="disabled"))
    context.close()


def render_gif(browser, scene, rules, seconds, theme):
    """The mini card's header in one animated state."""
    name = f"header-{scene}" + ("-dark" if theme == "dark" else "")
    context, page = open_card(browser, name, theme, 412, snapshot(rules), "house-rules-mini-card", {}, scale=1)
    record_gif(page, name, page.evaluate(HEADER), seconds)
    context.close()


def render_panel_gif(browser, file, tab, seconds, theme):
    """The scene of a tab's header in the panel (its right end, without the title and the buttons)."""
    name = file + ("-dark" if theme == "dark" else "")
    context, page = open_page(browser, name, theme, PANEL_WIDTH, 1, 0)
    page.add_script_tag(url=f"{STATIC}/house-rules-panel.js?v=1", type="module")
    page.evaluate(PANEL_MOUNT, [hass_data(snapshot()), tab, theme == "dark"])
    page.wait_for_timeout(200)
    clip = page.evaluate(HEADER)
    record_gif(page, name, {**clip, "x": clip["x"] + clip["width"] - 332, "width": 332}, seconds)
    context.close()


def record_gif(page, name, clip, seconds):
    """One loop of the page's animations in `clip`, paused and stepped frame by frame (ffmpeg)."""
    import tempfile

    with tempfile.TemporaryDirectory() as tmp:
        for i in range(round(GIF_FPS * seconds)):
            if not page.evaluate(SEEK, 6000 + i * 1000 / GIF_FPS):
                raise RuntimeError(f"{name}: no animation to step")
            page.screenshot(path=f"{tmp}/f{i:03d}.png", clip=clip)
        palette = "split[a][b];[a]palettegen=max_colors=96[p];[b][p]paletteuse=dither=bayer:bayer_scale=4"
        out = f"{tmp}/out.gif"
        cmd = ["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(GIF_FPS), "-i", f"{tmp}/f%03d.png"]
        subprocess.run([*cmd, "-vf", palette, "-loop", "0", out], check=True)
        gif = Path(out).read_bytes()
    path = ROOT / "screenshots" / f"{name}.gif"
    written = not path.exists() or path.read_bytes() != gif
    if written:
        path.write_bytes(gif)
    print(path.relative_to(ROOT), "" if written else "(unchanged)")


def save(name, png):
    path = ROOT / "screenshots" / f"{name}.png"
    written = save_if_changed(path, png)
    print(path.relative_to(ROOT), "" if written else "(unchanged)")


def save_if_changed(path: Path, png: bytes) -> bool:
    """Write `png` to `path` unless the file there already has the same pixels. True when written."""
    from PIL import Image, UnidentifiedImageError

    if path.exists():
        try:
            with Image.open(path) as old_image, Image.open(io.BytesIO(png)) as new_image:
                old, new = old_image.convert("RGBA"), new_image.convert("RGBA")
                if old.size == new.size and old.tobytes() == new.tobytes():
                    return False
        except (OSError, UnidentifiedImageError):
            pass
    path.write_bytes(png)
    return True


def expected_files() -> set[str]:
    """Every file this script writes in screenshots/ (the test flags any other file there)."""
    names = [s["file"] for s in SHOTS] + [s["file"] for s in CARD_SHOTS]
    files = {f"{n}{dark}.png" for n in names for dark in ("", "-dark")}
    files |= {f"header-{scene}{dark}.gif" for scene, _, _ in GIFS for dark in ("", "-dark")}
    files |= {f"{file}{dark}.gif" for file, _, _ in PANEL_GIFS for dark in ("", "-dark")}
    return files


def main():
    from playwright.sync_api import sync_playwright

    (ROOT / "screenshots").mkdir(exist_ok=True)
    with sync_playwright() as p:
        # --disable-partial-raster: repaints redraw whole tiles, so anti-aliased edges never depend on earlier frames.
        browser = p.chromium.launch(
            executable_path=os.environ.get("CHROMIUM_PATH") or None, args=["--disable-partial-raster"]
        )
        for shot in SHOTS:
            for theme in THEMES:
                render_panel(browser, shot, theme)
        for shot in CARD_SHOTS:
            for theme in THEMES:
                render_card(browser, shot, theme)
        for scene, rules, seconds in GIFS:
            for theme in THEMES:
                render_gif(browser, scene, rules, seconds, theme)
        for file, tab, seconds in PANEL_GIFS:
            for theme in THEMES:
                render_panel_gif(browser, file, tab, seconds, theme)
        browser.close()


if __name__ == "__main__":
    main()
