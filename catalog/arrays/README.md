# GM-SEUS: solar arrays

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/gm-seus-solar/arrays/collection.json) · [Source repository](https://github.com/portolan-mirrors/gm-seus-solar) · [Report a problem](https://github.com/portolan-mirrors/gm-seus-solar/issues) · [Hosting repository](https://source.coop/portolan-mirrors/gm-seus-solar)

The README's description of the layer: "Final array dataset containing boundaries from existing datasets and enhanced by buffer-dissolve-erode technique with GM-SEUS panel-rows containing all array-level attributes". The GeoPackage `GMSEUS_Arrays_Final_2025_v2_1.gpkg` of [GM-SEUS v2.1](https://zenodo.org/records/21445384) (Stid et al., Michigan State University) as GeoParquet with PMTiles. Every attribute is kept as published, including the -9999 missing code; the geometry is reprojected from EPSG:6350 to OGC:CRS84. CC BY 4.0. Read the [agent guide](AGENTS.md) before you query.

## What the data shows

This version has **18,502 arrays** (`table:row_count`) with a total `totArea` of 3,686 km² and a total `capMWDC` of 228 GW (reported or estimated). 12,446 arrays have panel-rows (`numRow` > 0), 3,428,289 in all. Installation years (`instYr`) run from 1985 to 2025. All of them lie in the conterminous United States (the bbox).

- Mount technology (`mount`): `fixed_axis` (8,727); `unknown` (4,015); `single_axis` (3,533); `dual_axis` (794); `mixed_fs` (591); `mixed_df` (394); `mixed` (282); `mixed_dfs` (122); `mixed_ds` (44).
- Module technology (`modType`): `c-si` (17,861); `cdte` (527); `cigs` (35); `thin-film-other` (30); `thin-film` (27); `csp` (13); `a-si` (9).
- Geometry confidence (`sourceConf`): `high` (15,451); `low` (2,667); `medium` (384).

## Quickstart

DuckDB, straight from the bucket. More recipes, and the quirks a query will hit, are in the
[agent guide](AGENTS.md).

Array area and capacity by state (the answer to "how much land does solar
use where"):

```sql
SELECT STATEFP, count(*) AS arrays,
       round(sum(totArea) / 1e6, 1) AS area_km2,
       round(sum(capMWDC)) AS capacity_mw_dc
FROM read_parquet('https://data.source.coop/portolan-mirrors/gm-seus-solar/arrays/arrays.parquet')
GROUP BY STATEFP
ORDER BY area_km2 DESC
LIMIT 10;
```

The root [README](../README.md#array-area-by-state) has its result for the ten states with the most array area.

## Boundary sources

The dataset each array is attributed to, counted at build time. 5,594 arrays have `newBound = 1`: their outline is GM-SEUS's own buffer-dissolve-erode of panel-rows, whatever the `Source`. The v2.1 README: the `Source` attribution records "the original spatial source and the georeferencing or digitization method for arrays derived from v1.0 point data"; it does not define each compound code.

| `Source` | Arrays | Source dataset (README) |
|---|---|---|
| `USPVDB` | 6,170 | [United States Solar Photovoltaic Database (USPVDB)](https://eerscmap.usgs.gov/uspvdb/data/) |
| `OSM` | 5,024 | [OpenStreetMap Solar Panels and Arrays (OSM)](https://www.openstreetmap.org/) |
| `TZSAM` | 2,654 | [TransitionZero Global Solar Asset Mapper (TZSAM)](https://www.transitionzero.org/products/solar-asset-mapper/download) |
| `CECSFC` | 2,234 | [California Energy Commission (CEC) Solar Footprints in California (SFC)](https://lab.data.ca.gov/dataset/solar-footprints-in-california) |
| `GMSEUSdigArraysPanels_v2_0` | 1,150 | GM-SEUS's own digitizing or georeferencing (code not defined) |
| `GRW` | 906 | [The Nature Conservancy, Microsoft, and Planet Labs Global Renewables Watch (GRW)](https://github.com/microsoft/global-renewables-watch/releases/tag/v1.0) |
| `CCVPV` | 154 | [California's Central Valley Photovoltaic Dataset (CCVPV) Arrays and Panels](https://doi.org/10.6084/m9.figshare.23629326.v1) |
| `CWSD` | 68 | [Chesapeake Watershed Solar Data (CWSD) Arrays](https://osf.io/vq7mt/) |
| `OSM_metaGeoref_v2_1` | 65 | OSM, with GM-SEUS georeferencing or digitizing (suffix not defined) |
| `digMeta_v2_1` | 49 | GM-SEUS's own digitizing or georeferencing (code not defined) |
| `OSM_digMetaGeoref_v2_1` | 10 | OSM, with GM-SEUS georeferencing or digitizing (suffix not defined) |
| `TZSAM_digMetaGeoref_v2_1` | 10 | TZSAM, with GM-SEUS georeferencing or digitizing (suffix not defined) |
| `TZSAM_metaGeoref_v2_1` | 5 | TZSAM, with GM-SEUS georeferencing or digitizing (suffix not defined) |
| `CWSD_metaGeoref_v2_1` | 2 | CWSD, with GM-SEUS georeferencing or digitizing (suffix not defined) |
| `CCVPV_metaGeoref_v2_1` | 1 | CCVPV, with GM-SEUS georeferencing or digitizing (suffix not defined) |

## Known limitations

- 11 outlines are not valid (OGC) geometries.
- Numeric columns use -9999 for missing values; the README does not name the code.
- `capMWDC`, `capMWAC`, `instYr` and `tilt` mix reported values with the authors' estimates (the README: "gaps filled in by" the `...Est` column).
- `avgAzimuth` runs past 360.
- The battery storage values (`storMW`, `storMWh`, `storInstYr`) are -9999 in every row.

The [agent guide](AGENTS.md) has the counts, checks and workarounds.

## Files

| Asset | File |
|---|---|
| GeoParquet | [`arrays.parquet`](https://data.source.coop/portolan-mirrors/gm-seus-solar/arrays/arrays.parquet) |
| PMTiles | [`arrays.pmtiles`](https://data.source.coop/portolan-mirrors/gm-seus-solar/arrays/arrays.pmtiles) |
| Source archive (every layer) | [`GMSEUS.zip`](https://zenodo.org/api/records/21445384/files/GMSEUS.zip/content) |
| The authors' README | [README.txt](https://zenodo.org/api/records/21445384/files/README.txt/content) |

## Styles

| Style | What it shows |
|---|---|
| Solar arrays by mount technology (default) | Arrays coloured by `mount` (fixed, single-axis or dual-axis tracking, or mixed), grey where unknown. |
| Solar arrays by installation year | Arrays coloured by installation year (`instYr`, reported or estimated). |
| Solar arrays by DC capacity | Arrays coloured by installed DC capacity (`capMWDC`, reported or estimated). |

## Schema

| Column | Type | Description |
|---|---|---|
| `nativeID` | string | README: "numeric ID of each solar array from the source spatial dataset if an indexing system existed, unitless" |
| `name` | string | README: "project name from source datasets where available, unitless" |
| `instYr` | int64 | README: "installation year from existing sources, with gaps filled in by **instYrEst**, year" |
| `capMWDC` | float64 | README: "installed peak DC capacity from existing sources, with gaps filled in by **capMWDCest**, MWDC or MWth" |
| `capMWAC` | float64 | README: "installed AC capacity from existing sources, with gaps filled using **capMWACest**, MWAC" |
| `storage` | string | README: "whether the array is co-located with battery storage (`Yes`, `No`, or `Unknown`), from USPVDB and LBNL USS, unitless" |
| `storTech` | string | README: "storage technology type (e.g., lithium-ion), from LBNL USS, unitless" |
| `storMW` | float64 | README: "storage power capacity, from LBNL USS, MW" -9999 marks a missing value (18,502 rows). |
| `storMWh` | float64 | README: "storage energy capacity, from LBNL USS, MWh" -9999 marks a missing value (18,502 rows). |
| `storInstYr` | float64 | README: "storage installation year, from LBNL USS, year" -9999 marks a missing value (18,502 rows). |
| `modType` | string | README: "reported panel-row (module) technology at the array level (`c-si`, `mono-c-si`, `multi-c-si`, `csp`, and `thin-film` separated into `cdte`, `cigs`, `a-si`, and `thin-film-other` using EIA Form 860 data where available). If unreported, assumed to be `c-si`, unitless" |
| `grndCvr` | string | README: "ground cover management classification derived from external datasets, with agrivoltaic arrays labeled as `vegetation` (from NREL InSPIRE) and parking-lot arrays labeled as `impervious` (from California Energy Commission). Else, `unknown`, unitless" |
| `tilt` | float64 | README: "panel-row tilt for fixed-axis arrays (including arrays with mixed-mounting) from existing sources and filled in by **tiltEst**, degrees from zenith" -9999 marks a missing value (6,188 rows). |
| `mount` | string | README: "mount technology derived from the azimuth and geometry of each panel-row within the array or from existing sources, with preference given to newly derived mount technology. Either `fixed_axis`, `single_axis`, `dual_axis`, `mixed`, or `mixed_` with a lower-case letter denoting the mixed mounts (e.g., `mixed_fs`). Else, `unknown`, unitless" |
| `Source` | string | README: "array boundary source from existing datasets, unitless" |
| `latitude` | float64 | README: "latitude of the array boundary centroid (NAD83), decimal degrees" |
| `longitude` | float64 | README: "longitude of the array boundary centroid (NAD83), decimal degrees" |
| `newBound` | int64 | README: "binary, whether the array boundary was derived from the existing data sources (0) or from a buffer-dissolve-erode of panel-rows following our definition of an array boundary (1), unitless" |
| `totArea` | int64 | README: "total land footprint of panel-rows and the space between them, m²" |
| `totRowArea` | float64 | README: "If **numRow** is greater than 0, sum of `rowArea` within an array. Otherwise, estimated based on **totArea** and **GCR1** estimation where no panel-rows were detected, m²" |
| `numRow` | int64 | README: "number of panel-rows within an array, unitless" |
| `GCR1` | float64 | README: "0-1, the ratio of **totRowArea** to the total area of panel-rows and the space between them. [...] This is also called packing factor. If **numRow** is greater than 0, **GCR1** is an actual **GCR1** for the array. Otherwise, **GCR1** is estimated by linear regression of latitude and longitude by mount and module type, unitless" |
| `GCR2` | float64 | README: "0-1, the ratio of the average width of the panel-row short edge (**rowWidth**) to the horizontal ground distance between identical panel-row points, defined as the sum of **avgWidth** and **rowSpace**. If **numRow** is greater than 0, **GCR2** is an actual **GCR2** for the array. Otherwise, **GCR2** is estimated by linear regression of latitude and longitude by mount and module type, unitless" |
| `effInit` | float64 | README: "initial panel-row efficiency from existing sources with gaps filled in based on efficiency estimation from **modType** and **instYr** taken from the annual Tracking the Sun report, %" -9999 marks a missing value (9 rows). |
| `STATEFP` | string | README: "unique geographic identifier for the U.S. Census Bureau state entity, unitless" |
| `COUNTYFP` | string | README: "unique geographic identifier for the U.S. Census Bureau county entity, unitless" |
| `instYrEst` | float64 | README: "reverse temporal segmentation-derived installation year independent of any data source other than Landsat spectral trajectory, year" -9999 marks a missing value (243 rows). |
| `capMWDCest` | float64 | README: "estimated installed peak DC capacity derived from capacity-to-panel-row area relationships independent of any data source, MWDC or MWth" -9999 marks a missing value (193 rows). |
| `capMWACest` | float64 | README: "estimated AC capacity derived from DC capacity (reported or estimated) using DC-to-AC conversion assumptions, independent of any external AC data source, MWAC" -9999 marks a missing value (193 rows). |
| `avgAzimuth` | float64 | README: "median estimated azimuth of panel-rows within array bounds or reported azimuth from existing sources, with preference given to newly estimated azimuth. For single-axis tracking arrays, this is the cardinal direction of the long edge. For all other mount types, this is the cardinal direction of the panel-row face, degrees from north" -9999 marks a missing value (6,007 rows). |
| `avgLength` | float64 | README: "median length of the long edge of panel-rows within an array, meters" -9999 marks a missing value (6,007 rows). |
| `avgWidth` | float64 | README: "median length of the short edge of panel-rows within an array, meters" -9999 marks a missing value (6,007 rows). |
| `avgSpace` | float64 | README: "median spacing between the solar array rows, in meters, between edges of the panel-row projected onto the ground, meters" -9999 marks a missing value (6,007 rows). |
| `tiltEst` | float64 | README: "estimated panel-row tilt for fixed-axis arrays (including arrays with mixed-mounting) estimated using pvlib, degrees above horizontal" -9999 marks a missing value (8,448 rows). |
| `version` | string | README: "GM-SEUS version in which the array geometry and attributes are derived. Each subsequent version will re-derive new geometries and the best delineation from each version will be selected, unitless" |
| `arrayID` | int64 | README: "unique numeric ID of each solar array in GM-SEUS, unitless" |
| `sourceConf` | string | README: "geometry confidence rating (`high`, `medium`, or `low`) derived from the array **Source** and panel-row presence." |
| `geometry` | binary | README: "best new or available geometry matching the array definition which contains panel-rows and the space between them, derived from existing sources (**newBound = 0**) or from a buffer-dissolve-erode of newly delineated panel-rows (**newBound = 1**)". MultiPolygon, Polygon, WKB, reprojected by this mirror from the published EPSG:6350 (NAD83(2011) / Conus Albers) to OGC:CRS84 (longitude, latitude). |
| `bbox` | struct | Added by this mirror. The feature's bounding box (GeoParquet 1.1 covering), for fast spatial filters. |

## Provenance

- Source: member `GMSEUS/GPKG/GMSEUS_Arrays_Final_2025_v2_1.gpkg` of [`GMSEUS.zip`](https://zenodo.org/api/records/21445384/files/GMSEUS.zip/content), [GM-SEUS v2.1 on Zenodo](https://zenodo.org/records/21445384) (DOI [10.5281/zenodo.21445384](https://doi.org/10.5281/zenodo.21445384), published 2026-07-19). Zenodo MD5 of the archive `af7803f20c3eeeabd32b85486932572e`; the member's CRC-32 `9a3195c1`. The GeoPackage's `last_change` is 2026-07-20T02:36:30.939Z.
- Conversion: [`tools/build_data.py`](https://github.com/portolan-mirrors/gm-seus-solar/blob/main/tools/build_data.py), with DuckDB's GDAL reader; only the two GeoPackages are read out of the archive, with HTTP Range requests. Values copied unchanged; the GeoPackage row id `fid` dropped (`arrayID` is the key); geometry reprojected from EPSG:6350 to OGC:CRS84; rows in Hilbert order; PMTiles by tippecanoe.
- Metadata last regenerated: 2026-12-25T14:14:35Z. A weekly job asks Zenodo for a newer GM-SEUS version ([`tools/sync.py`](https://github.com/portolan-mirrors/gm-seus-solar/blob/main/tools/sync.py)).

## License and citation

CC BY 4.0, like the whole catalog: see the root README's
[license and citation](../README.md#license-and-citation).
