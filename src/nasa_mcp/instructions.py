# SPDX-FileCopyrightText: 2026 Tyson Lee Swetnam
# SPDX-License-Identifier: MIT
"""Server instructions (<= 1 200 characters; DESIGN.md §10)."""

SERVER_INSTRUCTIONS = (
    "nasa-mcp reaches NASA open data APIs. Tools are named nasa_<service>_<action>; "
    "nasa_list_services lists every service with its tools, docs and caveats. Services: apod "
    "(Astronomy Picture of the Day), neo (near-Earth objects), donki (space weather: flares, "
    "CMEs, storms), epic (DSCOVR full-disc Earth images), insight (Mars weather, frozen 2020), mars "
    "(rover weather, positions, HiRISE/CTX imagery and a GeoLibre web-map project), "
    "techtransfer (patents, software, spinoffs), trek and gibs (map tile URLs for the Moon, "
    "Mars, Vesta and Earth), eonet (natural events), images (Image and Video Library), ssd "
    "(JPL close approaches, fireballs, Sentry, Scout, NHATS, small-body lookup), exoplanet "
    "(NASA Exoplanet Archive), osdr (space biology studies), ssc (spacecraft locations), "
    "techport (NASA technology projects) and tle (satellite orbital elements, third-party). "
    "Dates are YYYY-MM-DD (UTC). Image and tile tools return URLs, never bytes. Only the neo "
    "and insight tools spend the api.nasa.gov key quota (DEMO_KEY: about 10 requests/hour); "
    "the other services are keyless. Results carry source.citation; credit NASA as it says."
)

assert len(SERVER_INSTRUCTIONS) <= 1200  # noqa: S101 - import-time guard
