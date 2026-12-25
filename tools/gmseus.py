"""Shared facts about GM-SEUS, used by the build, the catalog generator, the
sync job and the tests.

Every description here is quoted from the README.txt of the Zenodo version
mirrored (`README` below), the Zenodo record, or the Scientific Data article,
and says which. Measured facts live in tools/build_report.json, not here.
"""
from __future__ import annotations

ZENODO = "https://zenodo.org"
ZENODO_API = f"{ZENODO}/api/records"
# The concept record: every GM-SEUS version on Zenodo is a version of it, and
# /api/records/<concept>/versions/latest answers with the newest one.
CONCEPT_ID = "14827818"
CONCEPT_DOI = "10.5281/zenodo.14827818"
USER_AGENT = "portolan-mirror-sync/1.0 (+https://github.com/portolan-mirrors/gm-seus-solar)"

# The archive this mirror reads, and the two members it converts. Member
# names carry the version (`..._2025_v2_1.gpkg`; v2.1 still ships the v2.0
# panel-rows file), so they are matched by pattern.
ZIP_KEY = "GMSEUS.zip"
LICENSE_ID = "CC-BY-4.0"
LICENSE_ZENODO = "cc-by-4.0"
LICENSE_URL = "https://creativecommons.org/licenses/by/4.0/"
LICENSE_NAME = "Creative Commons Attribution 4.0 International (CC BY 4.0)"

PAPER_DOI = "10.1038/s41597-025-05862-4"
PAPER_URL = f"https://doi.org/{PAPER_DOI}"
# The article, exactly as the Zenodo record's "references" field gives it.
CITATION_PAPER = ("Stid, J.T., Kendall, A.D., Anctil, A., Rapp, J., Bingaman, J.C., Hyndman, "
                  "D.W. A harmonized dataset of ground-mounted solar energy in the US with "
                  "enhanced metadata. Sci Data 12, 1586 (2025). "
                  "https://doi.org/10.1038/s41597-025-05862-4")


def citation_dataset(up: dict) -> str:
    """The dataset citation in the form Zenodo's APA export gives for the
    version mirrored (creators as the record lists them)."""
    year = str(up["published"])[:4]
    return (f"Stid, J., Kendall, A., Rapp, J., James Bingaman, Anctil, A., & Hyndman, D. "
            f"({year}). {up['title']} (Version {up['version']}) [Dataset]. Zenodo. "
            f"https://doi.org/{up['doi']}")


ATTRIBUTION = "GM-SEUS, Stid et al., Michigan State University"
MSU_URL = "https://www.canr.msu.edu/"
CODE_URL = "https://github.com/stidjaco/GMSEUS"
MISSING = -9999  # README: none; measured in the numeric columns (see build_report.json)

# The two layers mirrored, in catalog order. `member` is a glob over the ZIP
# member names; exactly one must match.
LAYERS: dict[str, dict] = {
    "arrays": {
        "member": "GMSEUS/GPKG/GMSEUS_Arrays_Final_*.gpkg",
        "title": "Solar arrays",
        "key": "arrayID",
        "geometry_types": ["MultiPolygon", "Polygon"],
        "what": ("Final array dataset containing boundaries from existing datasets and "
                 "enhanced by buffer-dissolve-erode technique with GM-SEUS panel-rows "
                 "containing all array-level attributes"),
        "styles": ["mount", "install-year", "capacity"], "default": "mount",
        "profile": ["Source", "mount", "modType", "grndCvr", "storage", "storTech",
                    "sourceConf", "version", "newBound", "STATEFP"],
    },
    "panels": {
        "member": "GMSEUS/GPKG/GMSEUS_Panels_Final_*.gpkg",
        "title": "Solar panel-rows",
        "key": "panelID",
        "geometry_types": ["MultiPolygon", "Polygon"],
        "what": ("Final panel-row dataset containing boundaries from existing datasets and "
                 "newly delineated GM-SEUS panel-rows containing all panel-row-level "
                 "attributes"),
        "styles": ["row-mount", "panel-source"], "default": "row-mount",
        "profile": ["Source", "pnlSource", "rowMount", "version"],
    },
}
COLLECTION_IDS = list(LAYERS)

# Column descriptions, quoted from the README's attribute lists ("We provide
# the following attribute fields in GM-SEUS Final Arrays / Panel-Rows"),
# with the unit the README gives after the last comma.
ARRAY_COLUMNS = {
    "arrayID": "unique numeric ID of each solar array in GM-SEUS, unitless",
    "Source": "array boundary source from existing datasets, unitless",
    "sourceConf": ("geometry confidence rating (`high`, `medium`, or `low`) derived from the "
                   "array **Source** and panel-row presence."),
    "nativeID": ("numeric ID of each solar array from the source spatial dataset if an "
                 "indexing system existed, unitless"),
    "name": "project name from source datasets where available, unitless",
    "latitude": "latitude of the array boundary centroid (NAD83), decimal degrees",
    "longitude": "longitude of the array boundary centroid (NAD83), decimal degrees",
    "newBound": ("binary, whether the array boundary was derived from the existing data "
                 "sources (0) or from a buffer-dissolve-erode of panel-rows following our "
                 "definition of an array boundary (1), unitless"),
    "totArea": "total land footprint of panel-rows and the space between them, m²",
    "totRowArea": ("If **numRow** is greater than 0, sum of `rowArea` within an array. "
                   "Otherwise, estimated based on **totArea** and **GCR1** estimation where no "
                   "panel-rows were detected, m²"),
    "numRow": "number of panel-rows within an array, unitless",
    "instYr": ("installation year from existing sources, with gaps filled in by "
               "**instYrEst**, year"),
    "instYrEst": ("reverse temporal segmentation-derived installation year independent of any "
                  "data source other than Landsat spectral trajectory, year"),
    "capMWDC": ("installed peak DC capacity from existing sources, with gaps filled in by "
                "**capMWDCest**, MWDC or MWth"),
    "capMWDCest": ("estimated installed peak DC capacity derived from capacity-to-panel-row "
                   "area relationships independent of any data source, MWDC or MWth"),
    "capMWAC": ("installed AC capacity from existing sources, with gaps filled using "
                "**capMWACest**, MWAC"),
    "capMWACest": ("estimated AC capacity derived from DC capacity (reported or estimated) "
                   "using DC-to-AC conversion assumptions, independent of any external AC data "
                   "source, MWAC"),
    "modType": ("reported panel-row (module) technology at the array level (`c-si`, "
                "`mono-c-si`, `multi-c-si`, `csp`, and `thin-film` separated into `cdte`, "
                "`cigs`, `a-si`, and `thin-film-other` using EIA Form 860 data where "
                "available). If unreported, assumed to be `c-si`, unitless"),
    "effInit": ("initial panel-row efficiency from existing sources with gaps filled in based "
                "on efficiency estimation from **modType** and **instYr** taken from the "
                "annual Tracking the Sun report, %"),
    "GCR1": ("0-1, the ratio of **totRowArea** to the total area of panel-rows and the space "
             "between them. [...] This is also called packing factor. If **numRow** is "
             "greater than 0, **GCR1** is an actual **GCR1** for the array. Otherwise, "
             "**GCR1** is estimated by linear regression of latitude and longitude by mount "
             "and module type, unitless"),
    "GCR2": ("0-1, the ratio of the average width of the panel-row short edge (**rowWidth**) "
             "to the horizontal ground distance between identical panel-row points, defined "
             "as the sum of **avgWidth** and **rowSpace**. If **numRow** is greater than 0, "
             "**GCR2** is an actual **GCR2** for the array. Otherwise, **GCR2** is estimated "
             "by linear regression of latitude and longitude by mount and module type, "
             "unitless"),
    "mount": ("mount technology derived from the azimuth and geometry of each panel-row "
              "within the array or from existing sources, with preference given to newly "
              "derived mount technology. Either `fixed_axis`, `single_axis`, `dual_axis`, "
              "`mixed`, or `mixed_` with a lower-case letter denoting the mixed mounts (e.g., "
              "`mixed_fs`). Else, `unknown`, unitless"),
    "tilt": ("panel-row tilt for fixed-axis arrays (including arrays with mixed-mounting) "
             "from existing sources and filled in by **tiltEst**, degrees from zenith"),
    "tiltEst": ("estimated panel-row tilt for fixed-axis arrays (including arrays with "
                "mixed-mounting) estimated using pvlib, degrees above horizontal"),
    "avgAzimuth": ("median estimated azimuth of panel-rows within array bounds or reported "
                   "azimuth from existing sources, with preference given to newly estimated "
                   "azimuth. For single-axis tracking arrays, this is the cardinal direction "
                   "of the long edge. For all other mount types, this is the cardinal "
                   "direction of the panel-row face, degrees from north"),
    "avgLength": "median length of the long edge of panel-rows within an array, meters",
    "avgWidth": "median length of the short edge of panel-rows within an array, meters",
    "avgSpace": ("median spacing between the solar array rows, in meters, between edges of "
                 "the panel-row projected onto the ground, meters"),
    "grndCvr": ("ground cover management classification derived from external datasets, with "
                "agrivoltaic arrays labeled as `vegetation` (from NREL InSPIRE) and "
                "parking-lot arrays labeled as `impervious` (from California Energy "
                "Commission). Else, `unknown`, unitless"),
    "storage": ("whether the array is co-located with battery storage (`Yes`, `No`, or "
                "`Unknown`), from USPVDB and LBNL USS, unitless"),
    "storTech": "storage technology type (e.g., lithium-ion), from LBNL USS, unitless",
    "storMW": "storage power capacity, from LBNL USS, MW",
    "storMWh": "storage energy capacity, from LBNL USS, MWh",
    "storInstYr": "storage installation year, from LBNL USS, year",
    "STATEFP": ("unique geographic identifier for the U.S. Census Bureau state entity, "
                "unitless"),
    "COUNTYFP": ("unique geographic identifier for the U.S. Census Bureau county entity, "
                 "unitless"),
    "version": ("GM-SEUS version in which the array geometry and attributes are derived. "
                "Each subsequent version will re-derive new geometries and the best "
                "delineation from each version will be selected, unitless"),
}
PANEL_COLUMNS = {
    "panelID": "unique numeric ID of the panel-row in GM-SEUS, unitless",
    "arrayID": ("README: \"unique numeric ID of each solar array in GM-SEUS that the panel-row "
                "is associated with, unitless\". Measured: a float in the GeoPackage (whole "
                "numbers); null in some rows, and some ids are not in the arrays layer (see "
                "the agent guide)."),
    "Source": ("README: \"panel-row boundary source from OSM, CCVPV, or GM-SEUS, "
               "unitless\". Measured: the values are array-source names (`USPVDB`, `OSM`, "
               "`GMSEUSgeoref_v2_0`, `CCVPV`, `CECSFC`, `TZSAM`, ...); the panel-row source "
               "the README describes is in `pnlSource`."),
    "pnlSource": ("Not in the README. Measured: the source of the panel-row outline, which "
                  "is what the README's description of `Source` says. Values: `OSM`, `CCVPV` "
                  "(datasets the README names), `GMSEUS_NAIP_v2_0` and `GMSEUS_NAIP_v1_0` "
                  "(named like the README's `GMSEUS_NAIP_Panels` files), and "
                  "`GMSEUSdigArraysPanels_v2_0` (not defined; the README documents digitizing "
                  "new panel-rows in `GMSEUS_DigGeoref_WorkflowDoc_v2_0`)."),
    "rowArea": ("top-down or apparent panel-row area directly from the output of image "
                "classification, m²"),
    "rowWidth": "length of the short edge of the panel-row, meters",
    "rowLength": "length of the long edge of the panel-row, meters",
    "rowAzimuth": ("README: \"azimuth of the panel-row, with 0 at North, degrees\". Measured: values run "
                   "from 90 to 540 and about a third are 360 or more; subtract 360 for a "
                   "compass bearing (see the agent guide)."),
    "rowMount": ("mount technology (fixed-axis, single-axis, or dual-axis) of the panel-row, "
                 "unitless"),
    "rowSpace": ("the inter-row spacing between the panel-row and the nearest panel-row in "
                 "the azimuthal direction (fixed- and single-axis) or any direction "
                 "(dual-axis), meters"),
    "version": ("GM-SEUS version in which the panel-row geometry and attributes are derived. "
                "Each subsequent version will re-derive new geometries and the best "
                "delineation from each version will be selected, unitless"),
}
COLUMNS = {"arrays": ARRAY_COLUMNS, "panels": PANEL_COLUMNS}
GEOMETRY_TEXT = {
    "arrays": ("best new or available geometry matching the array definition which contains "
               "panel-rows and the space between them, derived from existing sources "
               "(**newBound = 0**) or from a buffer-dissolve-erode of newly delineated "
               "panel-rows (**newBound = 1**)"),
    "panels": "top-down or perceived geometry",
}

# Columns carried into the PMTiles (what the styles and a click popup need).
TILE_COLUMNS = {
    "arrays": ["arrayID", "name", "Source", "mount", "modType", "instYr", "capMWDC",
               "capMWAC", "totArea", "numRow", "grndCvr", "storage", "sourceConf",
               "STATEFP"],
    "panels": ["panelID", "arrayID", "pnlSource", "rowMount", "rowAzimuth", "rowArea"],
}

GREY = "#9e9e9e"
# Mount technology colours. The README names the values; the colours are
# this mirror's (GM-SEUS publishes no palette). Mixed mounts share a hue.
MOUNT_COLOURS = {
    "fixed_axis": "#1f78b4", "single_axis": "#e31a1c", "dual_axis": "#ff7f00",
    "mixed": "#6a3d9a", "mixed_fs": "#8e6bbf", "mixed_df": "#b294d6", "mixed_ds": "#cab2d6",
    "mixed_dfs": "#7b52ab", "unknown": GREY,
}
PALETTES: dict[str, dict] = {
    "mount": MOUNT_COLOURS,
    # Its own palette, so the two layers' default maps are told apart.
    "rowMount": {"fixed_axis": "#1b7837", "single_axis": "#c51b7d", "dual_axis": "#e6ab02",
                 "_other": GREY},
    "pnlSource": {"GMSEUS_NAIP_v2_0": "#1b9e77", "GMSEUS_NAIP_v1_0": "#66c2a5",
                  "OSM": "#d95f02", "CCVPV": "#7570b3", "GMSEUSdigArraysPanels_v2_0": "#e7298a",
                  "_other": GREY},
}


def colour_for(column: str, value, cid: str | None = None) -> str | None:
    pal = PALETTES.get(f"{column}@{cid}") or PALETTES.get(column) or {}
    if value in pal:
        return pal[value]
    return pal.get("_other")


# Categorical styles: style id -> column, title and description.
MATCHES = {
    "mount": {"column": "mount", "title": "by mount technology",
              "text": "Arrays coloured by `mount` (fixed, single-axis or dual-axis tracking, "
                      "or mixed), grey where unknown."},
    "row-mount": {"column": "rowMount", "title": "by mount technology",
                  "text": "Panel-rows coloured by `rowMount` (fixed, single-axis or dual-axis "
                          "tracking)."},
    "panel-source": {"column": "pnlSource", "title": "by outline source",
                     "text": "Panel-rows coloured by `pnlSource`, the outline source: GM-SEUS's "
                             "NAIP panel-rows (v1.0 or v2.0), `GMSEUSdigArraysPanels_v2_0`, "
                             "OpenStreetMap, or the CCVPV dataset."},
}
# Classed numeric styles: SQL for the build's class counts, the MapLibre
# expression, breaks and colours. -9999 is the missing code.
STEPS = {
    "install-year": {
        "column": "instYr", "title": "by installation year",
        "text": "Arrays coloured by installation year (`instYr`, reported or estimated).",
        "sql": "instYr", "missing": "instYr IS NULL OR instYr < 0",
        "expr": ["to-number", ["get", "instYr"], -9999],
        "breaks": [2010, 2015, 2018, 2021, 2023],
        "colours": ["#fde725", "#7ad151", "#22a884", "#2a788e", "#414487", "#440154"],
        "labels": ["before 2010", "2010-2014", "2015-2017", "2018-2020", "2021-2022",
                   "2023 and later"],
    },
    "capacity": {
        "column": "capMWDC", "title": "by DC capacity",
        "text": "Arrays coloured by installed DC capacity (`capMWDC`, reported or estimated).",
        "sql": "capMWDC", "missing": "capMWDC IS NULL OR capMWDC < 0",
        "expr": ["to-number", ["get", "capMWDC"], -9999],
        "breaks": [1, 5, 20, 100],
        "colours": ["#ffffb2", "#fecc5c", "#fd8d3c", "#f03b20", "#bd0026"],
        "labels": ["under 1 MW", "1-5 MW", "5-20 MW", "20-100 MW", "100 MW and more"],
    },
}

# Census state FIPS codes (STATEFP) to postal abbreviations, for the
# README's table of array area by state. Census Bureau ANSI codes.
STATE_FIPS = {
    "01": "AL", "02": "AK", "04": "AZ", "05": "AR", "06": "CA", "08": "CO", "09": "CT",
    "10": "DE", "11": "DC", "12": "FL", "13": "GA", "15": "HI", "16": "ID", "17": "IL",
    "18": "IN", "19": "IA", "20": "KS", "21": "KY", "22": "LA", "23": "ME", "24": "MD",
    "25": "MA", "26": "MI", "27": "MN", "28": "MS", "29": "MO", "30": "MT", "31": "NE",
    "32": "NV", "33": "NH", "34": "NJ", "35": "NM", "36": "NY", "37": "NC", "38": "ND",
    "39": "OH", "40": "OK", "41": "OR", "42": "PA", "44": "RI", "45": "SC", "46": "SD",
    "47": "TN", "48": "TX", "49": "UT", "50": "VT", "51": "VA", "53": "WA", "54": "WV",
    "55": "WI", "56": "WY", "72": "PR",
}

# Thumbnail frames other than the collection's extent. At a national view
# the 3.4 million panel-rows are thinned to a few dots, so the panel-rows
# thumbnail shows one farm.
THUMB_FRAMES = {
    # An array whose panel-rows mix all three mounts (arrayID 7100, mount
    # mixed_dfs), so the default style shows its classes.
    "panels": {"bbox": [-115.4600, 33.1610, -115.4400, 33.1775],
               "label": "Solar Gen 2, Imperial County, California"},
}

# The array boundary sources (`Source`), named as the README's "Downloaded
# Data Files" section names them. Compound codes are GM-SEUS's own work on
# top of a source; the v2.1 README: "Updated array **Source** attribution to
# record the original spatial source and the georeferencing or digitization
# method for arrays derived from v1.0 point data". It does not spell out
# each suffix.
SOURCE_NAMES = {
    "USPVDB": ("United States Solar Photovoltaic Database (USPVDB)",
               "https://eerscmap.usgs.gov/uspvdb/data/"),
    "OSM": ("OpenStreetMap Solar Panels and Arrays (OSM)", "https://www.openstreetmap.org/"),
    "TZSAM": ("TransitionZero Global Solar Asset Mapper (TZSAM)",
              "https://www.transitionzero.org/products/solar-asset-mapper/download"),
    "CECSFC": ("California Energy Commission (CEC) Solar Footprints in California (SFC)",
               "https://lab.data.ca.gov/dataset/solar-footprints-in-california"),
    "GRW": ("The Nature Conservancy, Microsoft, and Planet Labs Global Renewables Watch (GRW)",
            "https://github.com/microsoft/global-renewables-watch/releases/tag/v1.0"),
    "CCVPV": ("California's Central Valley Photovoltaic Dataset (CCVPV) Arrays and Panels",
              "https://doi.org/10.6084/m9.figshare.23629326.v1"),
    "CWSD": ("Chesapeake Watershed Solar Data (CWSD) Arrays", "https://osf.io/vq7mt/"),
}
