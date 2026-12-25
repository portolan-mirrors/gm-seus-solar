# Agent guide: GM-SEUS: solar panel-rows

Data: `https://data.source.coop/portolan-mirrors/gm-seus-solar/panels/panels.parquet`. MultiPolygon, Polygon in OGC:CRS84. `panelID` is the key (the build checks that it is unique). The [catalog guide](../AGENTS.md) has the shared recipes and the traps that apply to both layers.

## Recipe

Panel-rows with the attributes of their array (inner join: rows whose `arrayID` is not in the arrays layer drop out, see the traps):

```sql
SELECT a.STATEFP, count(*) AS panel_rows, round(sum(p.rowArea) / 1e6, 2) AS row_area_km2
FROM read_parquet('https://data.source.coop/portolan-mirrors/gm-seus-solar/panels/panels.parquet') p
JOIN read_parquet('https://data.source.coop/portolan-mirrors/gm-seus-solar/arrays/arrays.parquet') a ON a.arrayID = p.arrayID
GROUP BY a.STATEFP
ORDER BY row_area_km2 DESC
LIMIT 10;
```

## Traps

- `arrayID` is a float here (whole numbers) and null in 1,044 rows. 76,775 rows carry one of 314 `arrayID` values that are not in the v2.1 arrays layer. The v2.1 archive pairs the `v2_1` arrays file with the `v2_0` panel-rows file.
- `rowAzimuth` runs from 90 to 540; 1,148,100 rows are 360 or more. Use `rowAzimuth % 360` for a compass bearing.
<!-- claim-check: SELECT 1 FROM read_parquet('https://data.source.coop/portolan-mirrors/gm-seus-solar/panels/panels.parquet') WHERE rowAzimuth < 0 OR rowAzimuth > 540 LIMIT 1 -->
- 6 geometries are not valid (OGC); `ST_MakeValid` them before overlays.
- `Source` names the array's source, not the panel-row's; use `pnlSource` for where the outline came from.
- `rowSpace` is -9999 in 43,508 rows.
- `rowMount` can disagree with the array's `mount`: Catalina Solar (`arrayID` 3568, Kern County, California) is `fixed_axis` in the arrays layer and every one of its panel-rows is `dual_axis`. Decide which you trust before you count trackers.
<!-- claim-check: /* pinned: zenodo.21445384 */ SELECT 1 FROM (SELECT count(*) FILTER (WHERE rowMount <> 'dual_axis') AS other, count(*) AS n FROM read_parquet('https://data.source.coop/portolan-mirrors/gm-seus-solar/panels/panels.parquet') WHERE arrayID = 3568) WHERE other > 0 OR n = 0 UNION ALL SELECT 1 FROM read_parquet('https://data.source.coop/portolan-mirrors/gm-seus-solar/arrays/arrays.parquet') WHERE arrayID = 3568 AND mount <> 'fixed_axis' -->
- 3.4 million rows: filter on the `bbox` column first (see the catalog guide) so DuckDB reads only the row groups it needs.

## What is filled in

Rows with no value, counted at build time: null, or the -9999 code. Columns not listed are filled in every row.

| Column | Null | -9999 | Share missing |
|---|---|---|---|
| `arrayID` | 1,044 | 0 | 0% |
| `rowSpace` | 0 | 43,508 | 1% |
