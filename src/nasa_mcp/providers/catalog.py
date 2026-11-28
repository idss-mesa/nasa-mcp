# SPDX-FileCopyrightText: 2026 Tyson Lee Swetnam
# SPDX-License-Identifier: MIT
"""The service catalog: hosts, key use, docs, citations and caveats (DESIGN.md §5, RESEARCH.md).

This is the HTTP allow-list: the client refuses any host not listed for the calling service.
"""

from __future__ import annotations

from typing import Any

from nasa_mcp.providers.base import API_GATEWAY_HOST, PROVIDER_IDS, Service

GW = frozenset({API_GATEWAY_HOST})
NASA_MEDIA = (
    "NASA content is generally not copyrighted; credit NASA (and the named mission or "
    "photographer) and do not imply NASA endorsement. See "
    "https://www.nasa.gov/nasa-brand-center/images-and-media/."
)

_SERVICES: tuple[Service, ...] = (
    Service(
        id="apod",
        name="Astronomy Picture of the Day (APOD)",
        summary="A daily image or video of the cosmos with an astronomer's explanation, since 1995-06-16.",
        operator="NASA",
        hosts=frozenset({"science.nasa.gov"}),
        docs_url="https://api.nasa.gov/#apod",
        citation="Astronomy Picture of the Day, NASA / Michigan Technological University "
        "(https://apod.nasa.gov/). Credit the image author named in the copyright field.",
        ping_url="https://science.nasa.gov/wp-json/wp/v2/apod-basic/240101",
        result_notes=("APOD images may be copyrighted by their authors (see copyright).",),
    ),
    Service(
        id="neows",
        name="Asteroids NeoWs (Near Earth Object Web Service)",
        summary="Near-Earth asteroids: close-approach feed by date, lookup by SPK-ID, browse the catalog.",
        operator="NASA/JPL",
        hosts=frozenset({"api.nasa.gov"}),
        key_hosts=GW,
        docs_url="https://api.nasa.gov/#asteroids-neows",
        citation="NASA Asteroids NeoWs, data from the JPL Center for Near-Earth Object Studies "
        "(CNEOS), https://cneos.jpl.nasa.gov/.",
        ping_url="https://api.nasa.gov/neo/rest/v1/neo/3542519",
    ),
    Service(
        id="donki",
        name="DONKI space weather database",
        summary="Space Weather Database Of Notifications, Knowledge, Information: flares, CMEs, storms, SEPs.",
        operator="NASA",
        hosts=frozenset({"ccmc.gsfc.nasa.gov"}),
        docs_url="https://ccmc.gsfc.nasa.gov/DONKI/api/",
        citation="NASA Community Coordinated Modeling Center (CCMC), DONKI "
        "(https://ccmc.gsfc.nasa.gov/DONKI/).",
        ping_url="https://ccmc.gsfc.nasa.gov/DONKI-API/get/notifications",
        ping_params=(("startDate", "2024-05-10"), ("endDate", "2024-05-10"), ("type", "FLR")),
    ),
    Service(
        id="epic",
        name="EPIC (DSCOVR Earth Polychromatic Imaging Camera)",
        summary="Full-disc Earth images from DSCOVR at L1, natural and enhanced color, since 2015.",
        operator="NASA",
        hosts=frozenset({"epic.gsfc.nasa.gov"}),
        docs_url="https://epic.gsfc.nasa.gov/about/api",
        citation="NASA EPIC Team, DSCOVR Earth Polychromatic Imaging Camera "
        "(https://epic.gsfc.nasa.gov/).",
        ping_url="https://epic.gsfc.nasa.gov/api/natural/available",
    ),
    Service(
        id="insight",
        name="InSight Mars weather",
        summary="Per-sol temperature, wind and pressure from the InSight lander at Elysium Planitia.",
        operator="NASA/JPL",
        hosts=frozenset({"api.nasa.gov"}),
        key_hosts=GW,
        docs_url="https://api.nasa.gov/assets/insight/InSight%20Weather%20API%20Documentation.pdf",
        citation="NASA/JPL-Caltech/Cornell/CAB, InSight Mars Weather Service.",
        ping_url="https://api.nasa.gov/insight_weather/",
        ping_params=(("feedtype", "json"), ("ver", "1.0")),
        result_notes=(
            "Frozen archive: the feed has not updated since sols 675-681 (October 2020); the "
            "InSight mission ended in December 2022.",
        ),
    ),
    Service(
        id="mars",
        name="Mars rover weather, positions and imagery (mars.nasa.gov, USGS STAC)",
        summary="Per-sol weather from Curiosity (REMS) and Perseverance (MEDA), the rovers' "
        "current positions and Curiosity's traverse, HiRISE/CTX orthoimage lookup, and a "
        "GeoLibre web map built from them.",
        operator="NASA/JPL",
        hosts=frozenset({"mars.nasa.gov", "stac.astrogeology.usgs.gov"}),
        docs_url="https://science.nasa.gov/mission/msl-curiosity/science-instruments/",
        citation="NASA/JPL-Caltech; REMS weather courtesy of Centro de Astrobiologia "
        "(CSIC-INTA); MEDA weather from the Mars 2020 MEDA team; rover positions from NASA/JPL "
        "MMGIS (https://mars.nasa.gov/maps/). Imagery: HiRISE NASA/JPL/University of Arizona, "
        "CTX NASA/JPL/MSSS, as USGS Astrogeology analysis-ready data "
        "(https://doi.org/10.5066/P944DLP8, https://doi.org/10.5066/P9JKVWR3; CC0-1.0).",
        ping_url="https://mars.nasa.gov/mmgis-maps/MSL/Layers/json/MSL_waypoints_current.json",
        result_notes=(
            "Weather feeds are outreach products: Centro de Astrobiologia says the REMS feed is "
            "'intended for outreach purposes only'; for science use the PDS archives.",
        ),
    ),
    Service(
        id="techtransfer",
        name="NASA TechTransfer",
        summary="NASA patents available for licensing, free software and Spinoff stories.",
        operator="NASA",
        hosts=frozenset({"technology.nasa.gov"}),
        docs_url="https://technology.nasa.gov/api/",
        citation="NASA Technology Transfer Program (https://technology.nasa.gov/).",
        ping_url="https://technology.nasa.gov/api/query/software/orbit",
    ),
    Service(
        id="trek",
        name="Solar System Treks (Moon, Mars, Vesta WMTS)",
        summary="WMTS map-tile layers of the Moon, Mars and Vesta from NASA's Solar System Treks.",
        operator="NASA/JPL",
        hosts=frozenset({"trek.nasa.gov"}),
        docs_url="https://trek.nasa.gov/tiles/apidoc/trekAPI.html",
        citation="NASA Solar System Treks Project, JPL/Caltech (https://trek.nasa.gov/).",
        ping_url="https://trek.nasa.gov/tiles/Moon/EQ/LRO_WAC_Mosaic_Global_303ppd_v02/1.0.0/WMTSCapabilities.xml",
    ),
    Service(
        id="gibs",
        name="GIBS (Global Imagery Browse Services)",
        summary="Near-real-time and historical Earth imagery layers (MODIS, VIIRS, HLS...) as WMTS/WMS.",
        operator="NASA",
        hosts=frozenset({"gibs.earthdata.nasa.gov"}),
        docs_url="https://nasa-gibs.github.io/gibs-api-docs/",
        citation="We acknowledge the use of imagery provided by services from NASA's Global "
        "Imagery Browse Services (GIBS), part of NASA's Earth Science Data and Information "
        "System (ESDIS).",
        ping_url="https://gibs.earthdata.nasa.gov/layer-metadata/v1.0/MODIS_Terra_CorrectedReflectance_TrueColor.json",
    ),
    Service(
        id="eonet",
        name="EONET (Earth Observatory Natural Event Tracker)",
        summary="Curated natural events (wildfires, storms, volcanoes, sea ice...) with geometry and sources.",
        operator="NASA",
        hosts=frozenset({"eonet.gsfc.nasa.gov"}),
        docs_url="https://eonet.gsfc.nasa.gov/docs/v3",
        citation="NASA Earth Observatory Natural Event Tracker (EONET) v3 "
        "(https://eonet.gsfc.nasa.gov/).",
        ping_url="https://eonet.gsfc.nasa.gov/api/v3/categories",
    ),
    Service(
        id="images",
        name="NASA Image and Video Library",
        summary="Search NASA's image, video and audio archive (images.nasa.gov) and resolve asset files.",
        operator="NASA",
        hosts=frozenset({"images-api.nasa.gov", "images-assets.nasa.gov"}),
        docs_url="https://images.nasa.gov/docs/images.nasa.gov_api_docs.pdf",
        citation="NASA Image and Video Library (https://images.nasa.gov/). " + NASA_MEDIA,
        ping_url="https://images-api.nasa.gov/search",
        ping_params=(("q", "apollo 11"), ("page_size", "1")),
    ),
    Service(
        id="ssd",
        name="JPL Solar System Dynamics / CNEOS APIs",
        summary="Close approaches, fireballs, Sentry impact risk, Scout, NHATS and the small-body database.",
        operator="NASA/JPL",
        hosts=frozenset({"ssd-api.jpl.nasa.gov"}),
        docs_url="https://ssd-api.jpl.nasa.gov/",
        citation="NASA/JPL Solar System Dynamics Group and Center for Near-Earth Object Studies "
        "(https://ssd.jpl.nasa.gov/, https://cneos.jpl.nasa.gov/).",
        rps=1.0,
        concurrency=1,
        ping_url="https://ssd-api.jpl.nasa.gov/fireball.api",
        ping_params=(("limit", "1"),),
    ),
    Service(
        id="exoplanet",
        name="NASA Exoplanet Archive",
        summary="Confirmed exoplanets and host stars (Planetary Systems Composite Parameters) via TAP/ADQL.",
        operator="NASA/Caltech-IPAC",
        hosts=frozenset({"exoplanetarchive.ipac.caltech.edu"}),
        docs_url="https://exoplanetarchive.ipac.caltech.edu/docs/TAP/usingTAP.html",
        citation="This research has made use of the NASA Exoplanet Archive, which is operated by "
        "the California Institute of Technology, under contract with NASA under the Exoplanet "
        "Exploration Program. DOI: 10.26133/NEA13 (Planetary Systems Composite Parameters).",
        rps=1.0,
        concurrency=1,
        ping_url="https://exoplanetarchive.ipac.caltech.edu/TAP/sync",
        ping_params=(("query", "select top 1 pl_name from pscomppars"), ("format", "json")),
    ),
    Service(
        id="osdr",
        name="NASA Open Science Data Repository (OSDR / GeneLab)",
        summary="Space biology and GeneLab studies: search, study metadata and data files.",
        operator="NASA",
        hosts=frozenset({"osdr.nasa.gov"}),
        docs_url="https://www.nasa.gov/osdr-public-api-page/",
        citation="NASA Open Science Data Repository (https://osdr.nasa.gov/); cite each study "
        "by its OSD accession and DOI.",
        ping_url="https://osdr.nasa.gov/osdr/data/osd/meta/87",
    ),
    Service(
        id="sscweb",
        name="Satellite Situation Center (SSCWeb)",
        summary="Spacecraft locations in GEO, GSE, GSM, SM, GEI or GM coordinates for hundreds of observatories.",
        operator="NASA",
        hosts=frozenset({"sscweb.gsfc.nasa.gov"}),
        docs_url="https://sscweb.gsfc.nasa.gov/WebServices/REST/",
        citation="NASA Satellite Situation Center (SSCWeb), Space Physics Data Facility, "
        "Goddard Space Flight Center (https://sscweb.gsfc.nasa.gov/).",
        rps=1.0,
        concurrency=1,
        ping_url="https://sscweb.gsfc.nasa.gov/WS/sscr/2/groundStations",
    ),
    Service(
        id="techport",
        name="NASA TechPort",
        summary="NASA-funded technology projects: status, organizations, taxonomy and outcomes.",
        operator="NASA",
        hosts=frozenset({"techport.nasa.gov"}),
        docs_url="https://techport.nasa.gov/help/api",
        citation="NASA TechPort (https://techport.nasa.gov/).",
        ping_url="https://techport.nasa.gov/api/projects/10567",
    ),
    Service(
        id="tle",
        name="TLE API (two-line element sets)",
        summary="Current two-line orbital element sets for Earth satellites, mirrored from CelesTrak.",
        operator="third-party",
        hosts=frozenset({"tle.ivanstanojevic.me"}),
        docs_url="https://tle.ivanstanojevic.me/",
        citation="TLE API by Ivan Stanojević (https://tle.ivanstanojevic.me/), data from "
        "CelesTrak (https://celestrak.org/).",
        ping_url="https://tle.ivanstanojevic.me/api/tle/25544",
        result_notes=(
            "Third-party service listed on api.nasa.gov but not operated by NASA; data is "
            "mirrored from CelesTrak about daily.",
        ),
    ),
)

SERVICES: dict[str, Service] = {s.id: s for s in _SERVICES}
assert tuple(SERVICES) == PROVIDER_IDS  # noqa: S101 - import-time guard


def services_reference() -> list[dict[str, Any]]:
    """``nasa://reference/services``."""
    return [
        {
            "id": s.id,
            "name": s.name,
            "summary": s.summary,
            "operator": s.operator,
            "hosts": sorted(s.hosts),
            "usesApiKey": s.uses_api_key,
            "docsUrl": s.docs_url,
            "citation": s.citation,
            "caveats": list(s.result_notes),
        }
        for s in SERVICES.values()
    ]
