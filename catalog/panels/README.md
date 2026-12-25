# GM-SEUS: solar panel-rows

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/gm-seus-solar/panels/collection.json) · [Source repository](https://github.com/portolan-mirrors/gm-seus-solar) · [Report a problem](https://github.com/portolan-mirrors/gm-seus-solar/issues) · [Hosting repository](https://source.coop/portolan-mirrors/gm-seus-solar)

The README's description of the layer: "Final panel-row dataset containing boundaries from existing datasets and newly delineated GM-SEUS panel-rows containing all panel-row-level attributes". The GeoPackage `GMSEUS_Panels_Final_2025_v2_0.gpkg` of [GM-SEUS v2.1](https://zenodo.org/records/21445384) (Stid et al., Michigan State University) as GeoParquet with PMTiles. Every attribute is kept as published, including the -9999 missing code; the geometry is reprojected from EPSG:6350 to OGC:CRS84. CC BY 4.0. Read the [agent guide](AGENTS.md) before you query.

## What the data shows

This version has **3,429,157 panel-rows** (`table:row_count`) in 12,734 values of `arrayID`, with a total `rowArea` of 527 km².

- Outline source (`pnlSource`): `GMSEUS_NAIP_v2_0` (1,918,219); `OSM` (1,175,115); `CCVPV` (200,008); `GMSEUS_NAIP_v1_0` (112,669); `GMSEUSdigArraysPanels_v2_0` (23,146).
- Mount technology (`rowMount`): `single_axis` (1,828,314); `fixed_axis` (1,416,206); `dual_axis` (184,637).
- Array source (`Source`): `USPVDB` (1,249,430); `OSM` (1,236,054); `GMSEUSgeoref_v2_0` (516,388); `CCVPV` (200,008); `CECSFC` (107,149); `TZSAM` (51,515); `GRW` (25,067); `GMSEUSdigArraysPanels_v2_0` (23,149); and 3 more values (20,397 rows).
- `version` (the GM-SEUS version that derived each row): `v2_0` (3,429,157). The v2.1 archive pairs the `v2_1` arrays file with the `v2_0` panel-rows file.

## Quickstart

DuckDB, straight from the bucket. More recipes, and the quirks a query will hit, are in the
[agent guide](AGENTS.md).

Panel-rows and panel area by mount type:

```sql
SELECT rowMount, count(*) AS panel_rows, round(sum(rowArea) / 1e6, 1) AS row_area_km2
FROM read_parquet('https://data.source.coop/portolan-mirrors/gm-seus-solar/panels/panels.parquet')
GROUP BY rowMount
ORDER BY panel_rows DESC;
```

## Known limitations

- 6 geometries are not valid (OGC).
- The v2.1 archive pairs the `v2_1` arrays file with the `v2_0` panel-rows file.
- 76,775 panel-rows carry an `arrayID` that is not in the arrays layer, and 1,044 have none.
- `rowAzimuth` runs past 360.
- `Source` holds array-source names; the panel-row outline source is the undocumented `pnlSource`.
- Not every array has panel-rows: of the v2.1 README's 18,502 arrays, "12,446 arrays (95 GW<sub>DC</sub>) include detailed panel-row geometries".

The [agent guide](AGENTS.md) has the counts, checks and workarounds.

## Files

| Asset | File |
|---|---|
| GeoParquet | [`panels.parquet`](https://data.source.coop/portolan-mirrors/gm-seus-solar/panels/panels.parquet) |
| PMTiles | [`panels.pmtiles`](https://data.source.coop/portolan-mirrors/gm-seus-solar/panels/panels.pmtiles) |
| Source archive (every layer) | [`GMSEUS.zip`](https://zenodo.org/api/records/21445384/files/GMSEUS.zip/content) |
| The authors' README | [README.txt](https://zenodo.org/api/records/21445384/files/README.txt/content) |

## Styles

| Style | What it shows |
|---|---|
| Solar panel-rows by mount technology (default) | Panel-rows coloured by `rowMount` (fixed, single-axis or dual-axis tracking). |
| Solar panel-rows by outline source | Panel-rows coloured by `pnlSource`, the outline source: GM-SEUS's NAIP panel-rows (v1.0 or v2.0), `GMSEUSdigArraysPanels_v2_0`, OpenStreetMap, or the CCVPV dataset. |

## Schema

| Column | Type | Description |
|---|---|---|
| `panelID` | int64 | README: "unique numeric ID of the panel-row in GM-SEUS, unitless" |
| `Source` | string | README: "panel-row boundary source from OSM, CCVPV, or GM-SEUS, unitless". Measured: the values are array-source names (`USPVDB`, `OSM`, `GMSEUSgeoref_v2_0`, `CCVPV`, `CECSFC`, `TZSAM`, ...); the panel-row source the README describes is in `pnlSource`. |
| `pnlSource` | string | Not in the README. Measured: the source of the panel-row outline, which is what the README's description of `Source` says. Values: `OSM`, `CCVPV` (datasets the README names), `GMSEUS_NAIP_v2_0` and `GMSEUS_NAIP_v1_0` (named like the README's `GMSEUS_NAIP_Panels` files), and `GMSEUSdigArraysPanels_v2_0` (not defined; the README documents digitizing new panel-rows in `GMSEUS_DigGeoref_WorkflowDoc_v2_0`). |
| `arrayID` | float64 | README: "unique numeric ID of each solar array in GM-SEUS that the panel-row is associated with, unitless". Measured: a float in the GeoPackage (whole numbers); null in some rows, and some ids are not in the arrays layer (see the agent guide). |
| `rowArea` | float64 | README: "top-down or apparent panel-row area directly from the output of image classification, m²" |
| `rowWidth` | float64 | README: "length of the short edge of the panel-row, meters" |
| `rowLength` | float64 | README: "length of the long edge of the panel-row, meters" |
| `rowAzimuth` | float64 | README: "azimuth of the panel-row, with 0 at North, degrees". Measured: values run from 90 to 540 and about a third are 360 or more; subtract 360 for a compass bearing (see the agent guide). |
| `rowMount` | string | README: "mount technology (fixed-axis, single-axis, or dual-axis) of the panel-row, unitless" |
| `rowSpace` | float64 | README: "the inter-row spacing between the panel-row and the nearest panel-row in the azimuthal direction (fixed- and single-axis) or any direction (dual-axis), meters" -9999 marks a missing value (43,508 rows). |
| `version` | string | README: "GM-SEUS version in which the panel-row geometry and attributes are derived. Each subsequent version will re-derive new geometries and the best delineation from each version will be selected, unitless" |
| `geometry` | binary | README: "top-down or perceived geometry". MultiPolygon, Polygon, WKB, reprojected by this mirror from the published EPSG:6350 (NAD83(2011) / Conus Albers) to OGC:CRS84 (longitude, latitude). |
| `bbox` | struct | Added by this mirror. The feature's bounding box (GeoParquet 1.1 covering), for fast spatial filters. |

## Provenance

- Source: member `GMSEUS/GPKG/GMSEUS_Panels_Final_2025_v2_0.gpkg` of [`GMSEUS.zip`](https://zenodo.org/api/records/21445384/files/GMSEUS.zip/content), [GM-SEUS v2.1 on Zenodo](https://zenodo.org/records/21445384) (DOI [10.5281/zenodo.21445384](https://doi.org/10.5281/zenodo.21445384), published 2026-07-19). Zenodo MD5 of the archive `af7803f20c3eeeabd32b85486932572e`; the member's CRC-32 `d4875dc7`. The GeoPackage's `last_change` is 2026-02-03T17:25:38.927Z.
- Conversion: [`tools/build_data.py`](https://github.com/portolan-mirrors/gm-seus-solar/blob/main/tools/build_data.py), with DuckDB's GDAL reader; only the two GeoPackages are read out of the archive, with HTTP Range requests. Values copied unchanged; the GeoPackage row id `fid` dropped (`panelID` is the key); geometry reprojected from EPSG:6350 to OGC:CRS84; rows in Hilbert order; PMTiles by tippecanoe.
- Metadata last regenerated: 2026-12-25T14:14:35Z. A weekly job asks Zenodo for a newer GM-SEUS version ([`tools/sync.py`](https://github.com/portolan-mirrors/gm-seus-solar/blob/main/tools/sync.py)).

## License and citation

CC BY 4.0, like the whole catalog: see the root README's
[license and citation](../README.md#license-and-citation).
