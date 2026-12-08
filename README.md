# 2024 presidential election results

An interactive map of the 2024 U.S. presidential election, from the whole country down to single precincts.
Live page: https://zachzc3.github.io/politics/

- **National:** a state map (or every county) with the electoral-vote count, the popular vote and a sortable state table.
  Switch the colors between the 2024 margin and the shift since 2020.
- **State:** click a state to see its counties (Alaska: its 40 state house districts, which is how it counts votes),
  with a county table and links to the state's metro areas.
- **County:** click a county to see its precincts on the map and every reporting unit in the table.
- **Precinct:** click a precinct (on the map or in the table) for its result, with the rest of the county dimmed around it.
- **Metro:** every metropolitan (and, if you like, micropolitan) area, built from its counties, with a table and a
  county map of each.
- Hover anything for vote counts, shares and the margin; the search box jumps to any state, county or metro.
  Each view has its own URL (`#/state/PA`, `#/county/42101`, `#/metro/35620`, `#/precinct/PA/123`).

## Data sources and licenses

| What | Source | License |
| --- | --- | --- |
| State totals | MIT Election Data + Science Lab (MEDSL), `2024-president-state.csv` from [MEDSL/2024-elections-official](https://github.com/MEDSL/2024-elections-official); the same data are published on Harvard Dataverse, [U.S. President Precinct-Level Returns 2024](https://doi.org/10.7910/DVN/XDJYKC) | CC0 1.0 |
| County results 2024 and 2020 | Tony McGovern, [US_County_Level_Election_Results_08-24](https://github.com/tonmcg/US_County_Level_Election_Results_08-24) | MIT |
| Precinct results | MEDSL 2024 precinct returns, per-state files from [MEDSL/2024-elections-official](https://github.com/MEDSL/2024-elections-official) (Dataverse: [doi:10.7910/DVN/XDJYKC](https://doi.org/10.7910/DVN/XDJYKC)) | CC0 1.0 |
| Precinct shapes | U.S. Census Bureau, 2020 TIGER/Line voting districts (`tl_2020_SS_vtd20`) | Public domain (U.S. government work) |
| Michigan precinct shapes | State of Michigan, [2024 Voting Precincts](https://gis-michigan.opendata.arcgis.com/) (Bureau of Elections) | Public record: "no restrictions on the use, reproduction, or distribution" |
| New York City precinct shapes | NYC Department of City Planning, Election Districts (Board of Elections boundaries), [NYC Open Data h2n3-98hq](https://data.cityofnewyork.us/d/h2n3-98hq), downloaded from DCP's ArcGIS service | NYC Open Data terms of use (free to use) |
| Utah precinct shapes | Utah Geospatial Resource Center (UGRC), [Utah Vista Ballot Areas](https://opendata.gis.utah.gov/) (county clerks via the Lt. Governor's VISTA system) | CC BY 4.0 |
| New York State precinct shapes (outside NYC) | NYS Office of Information Technology Services GIS, [NYS Elections Districts and Polling Locations](https://services6.arcgis.com/EbVsqZ18sv1kVJ3k/arcgis/rest/services/NYS_Elections_Districts_and_Polling_Locations/FeatureServer/4), layer "Election Districts" | **No license stated**; used at the site owner's decision |
| Iowa precinct shapes | Iowa Secretary of State and Legislative Services Agency, [State of Iowa Precinct Boundaries](https://services.arcgis.com/vPD5PVLI6sfkZ5E4/arcgis/rest/services/Iowa_Precincts/FeatureServer/0) (January 2024 release) | **No license stated**; used at the site owner's decision |
| Tennessee precinct shapes | Tennessee Comptroller, Office of Local Government, [Tennessee Historical Voting Precincts](https://services2.arcgis.com/63Ka7QbNqm4NLbeo/arcgis/rest/services/Tennessee_Historical_Voting_Precincts/FeatureServer/19), November 2024 State General layer | **No license stated**; used at the site owner's decision |
| Town shapes and names (for the fill and for Michigan) | Census Bureau `cb_2024_SS_cousub_500k` (CT, MA, ME, NH, RI, VT, WI) and `national_cousub2020.txt` | Public domain |
| State, county and Alaska house-district shapes | U.S. Census Bureau cartographic boundary files: `cb_2024_us_state_500k`, `cb_2024_us_county_500k`, `cb_2024_02_sldl_500k` | Public domain |
| Metro areas | Census Bureau 2023 CBSA delineation file (`list1_2023.xlsx`) and `cb_2023_us_cbsa_5m` shapes | Public domain |
| Electoral votes | 2024 apportionment, with Maine's and Nebraska's split votes as cast | Public facts |

Maps are drawn with [D3](https://d3js.org) and [topojson-client](https://github.com/topojson/topojson-client) (both ISC).
VoteHub's 2024 map was a design reference only; no VoteHub data or code is used.

## How the precinct map is made (and its limits)

Michigan is drawn on the state's own 2024 precinct boundaries, matched by township or city, ward and precinct
number: 97% of its votes are on the map, and the rest are absentee counting boards (mostly Detroit's), which have
no area. New York City uses the Board of Elections' election districts (matched exactly: "001/23" is election district
1 of Assembly District 23), and Utah its VISTA ballot areas (precinct and subprecinct codes; a precinct reported whole
takes all its subprecincts). Both are the current releases, which may differ in places from 2024. The rest of New
York uses the State's election districts, Iowa the State's precinct boundaries (January 2024) and Tennessee the
Comptroller's November 2024 precincts; these are matched by the same name and code keys as below, plus leading
precinct codes ("06 Green School" = "06"), Assembly and election district numbers (Nassau "220067" = "AD 20 ED 67")
and abbreviated town names ("ALDN 001" = "Alden 1"). These three layers state no license; the site owner chose to
use them. Coverage: New York 89%, Tennessee 84%, Iowa 79% of votes. Everywhere else:

No openly licensed 2024 precinct boundary file covers the country (VEST has not released 2024; the NYT precinct map
is not licensed for reuse). So precinct returns (2024) are drawn on the Census Bureau's 2020 voting districts:

- Precinct names and codes are matched to voting districts county by county (town by town in New England,
  Wisconsin and Alaska), one to one, strongest key first: exact name, compact code, loose name + number,
  numeric code. Michigan's 2020 districts are named by code (county, township or city, ward, precinct), so their
  names are rebuilt from the Census list of county subdivisions (`national_cousub2020.txt`, public domain).
  A 2024 precinct that combines several 2020 districts ("100_LANCASTER/GLENWOOD" in Missouri, "TOWN OF BARABOO
  WARDS 1-5" in Wisconsin) is drawn on all of them. Precincts that do not match are still in the county's precinct table (shown in gray text).
- A voting district without a 2024 match is hatched and shaded with the combined result of the unmatched precincts
  in the same town (Michigan, Wisconsin and New England, where towns come from Census county-subdivision shapes) or
  else the same county; its tooltip says so. It is gray only where nothing nearby is unmatched. The county page shows how much of the vote is on the map.
- How well this works depends on how much a state renumbered its precincts since 2020: from about 95% of votes
  mapped (Maryland, Minnesota, South Carolina, New Hampshire, D.C.) and 78–90% (Michigan, Wisconsin, Texas, Ohio,
  Virginia) down to under 40% in states that renumbered or merged precincts (Alabama, Missouri, New Mexico).
  `data/p/index.json` lists the share for every state.
- California, Hawaii and Oregon have no voting-district file on this site (Hawaii and Oregon have none in the 2020
  release; the Census server refused California's), so their precincts are listed but not mapped.
- MEDSL notes: Louisiana reports early votes only by parish, so its precinct numbers leave them out; some
  Indiana and New Jersey county files double-report batches. County and state numbers come from the county and
  state files, not from the precincts, so they are not affected.
- Connecticut's county level is its nine planning regions. Precincts are placed in a region by the location of
  their voting district (or their town).

## Rebuilding

Downloads go in their own folders outside the repo; every script reads them with `python -I` and takes paths as
arguments. Needs Python 3.11 with `shapely`, `pyshp`, `topojson` and `openpyxl`.

```
python -I scripts/extract_medsl.py <dl>/dl_medsl <dl>/pres_rows.json          # unzipped MEDSL files in <dl>/dl_medsl/x/<st>/
python -I scripts/build_base.py <dl> <dl>/pres_rows.json .                   # data/geo.json, data/results.json
python -I scripts/build_precincts.py --cousub <dl>/dl_cousub/national_cousub2020.txt --cousub-shp <dl>/dl_cousub/shp     --mi2024 <dl>/dl_mi2024 --nyc-ed <dl>/dl_nyc --ut-vista <dl>/dl_ut --nys-ed <dl>/dl_nys --ia-prec <dl>/dl_ia --tn-prec <dl>/dl_tn <dl>/pres_rows.json <dl>/dl_tiger/vtd <dl>/dl_tiger/county500.zip . [ST ...]   # data/p/<ST>.json
# <dl>/dl_mi2024/p*.json: the Michigan layer's REST query (MapServer/9, outSR=4326, f=geojson) in pages of 1000;
# dl_nyc, dl_ut, dl_nys, dl_ia, dl_tn are the same kind of pages from the layers in the sources table
python -I scripts/match_vtd.py <dl>/pres_rows.json <dl>/dl_tiger/vtd <dl>/dl_cousub/national_cousub2020.txt   # match rates only
```
