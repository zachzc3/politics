# 2024 presidential election results

An interactive map of the 2024 U.S. presidential election, from the whole country down to single precincts.
Live page: https://zachzc3.github.io/politics/

- **Front page** (`index.html`): the 2026 midterms at a glance (seats, Senate and governor maps, closest races, what stands
  out), a county lookup, and links to every page. Its numbers come from `data/home.json` and `data/home_cty.json`, built by
  `scripts/build_home.py`; only the headline is written by hand. The presidential maps below are in `elections.html`;
  their old addresses (`politics/#/county/06037`) are sent there.
- **National:** a state map (or every county) with the electoral-vote count, the popular vote and a sortable state table.
  Switch the colors between the 2024 margin, the shift since 2020 and turnout; the States map writes each state's
  electoral votes on it (split states as R·D).
- **Turnout** (2024 and Past Elections): votes cast per 100 residents of all ages, from census populations (straight
  lines between censuses). It is not the share of eligible voters, which isn't known for most years and counties, so
  places with many children or non-citizens (and, before 1920, every state without women's suffrage) read lower.
  Counties from 1900 on (earlier county populations are estimates within today's county lines); states every year.
- **State:** click a state to see its counties (Alaska: its 40 state house districts, which is how it counts votes),
  with a county table and links to the state's metro areas.
- **County:** click a county to see its precincts on the map and every reporting unit in the table, plus its story:
  how it voted in every election since it existed (the winner each year and the Republican-minus-Democratic margin),
  turnout over time, its population at every census with the growth or loss since the census before, race and Hispanic origin in 2000 and 2024, and median age,
  household income and schooling (ACS 2020–24). Clicking a county in Past Elections shows the same panel.
  On the 2024 map it also shows how the counties its newcomers left, or its leavers went to, voted in 2024 (IRS moves,
  2023–24, weighted by people). That is how those places voted, not how the movers did. The IRS names a county pair only
  from 20 tax returns up, so the average appears only where the named counties cover at least 40% of the movers
  (`MOVE_MIN` in `elections.html`; about 2,050 counties with 95% of the votes). Alaska is left out: its results are by house
  district, with codes that collide with its boroughs'.
- **Precinct:** click a precinct (on the map or in the table) for its result, with the rest of the county dimmed around it.
- **Metro:** every metropolitan (and, if you like, micropolitan) area, built from its counties, with a table and a
  county map of each.
- **Play** (`play.html`, `play.js`): a daily five-question challenge, the same for everyone on a given date (questions are
  drawn by a random generator seeded with the date), plus endless practice for each question type: a county's margin,
  which of two counties was more Republican, the mystery state, and the year of an unlabeled electoral map. Scores and
  streaks are kept in the browser only. Changing the question code or the data changes the day's questions.
- **Menu** (`nav.js`, on every page): the pages in four groups, as drop-down menus on wide screens and one button on phones. To add a
  page, add its link to each page's `<nav class="sections">` and its name to a group in `nav.js`.
- **Past Elections** (its own section, switched from the header): a county map of every presidential election from
  1788 to 2020, with each county drawn as it stood
  on that Election Day. Before 1868 county returns exist only for some states (5–14 a year until 1852, 21 in 1856,
  31 in 1860); the other states show their statewide result, faded, or their electoral votes where the legislature
  chose the electors. Step through the years with ◀ ▶, the slider or the arrow keys; color by margin or by the
  shift from the previous election; counties carried by a third party (Weaver 1892, Roosevelt 1912, La Follette 1924,
  Thurmond 1948, Wallace 1968) show in purple; before 1868 each year lists its own candidates and colors.
  Switch between counties, states and metros (today's 387 metro areas, each added up from its counties by county code,
  with a chart of how it voted in every election), and add "what if" changes (proposed states that never happened, bigger states, a
  smaller country) to see how their counties voted and how the electoral college would have come out, with the House
  re-apportioned by the Census Bureau's Huntington–Hill method. The States view labels each state's electoral votes. Alaska, which has no counties, shows its statewide result.
  Click a state for its county table (`#/history/1932/Iowa`). Each year (and 2024) names its tipping-point state and
  the fewest voters who, switching sides in the right states, would have elected the runner-up (from 1804 on).
  "Rank all elections" (`#/history/rank`) orders every election from closest to biggest landslide by voters needed
  to flip it (as a share of the vote or a count), by tipping-point margin, or by electoral-vote margin.
- Vote leads and swing counts carry a "≈" chip: click it to cycle the comparison. By size: a planeload (full Boeing 747s)
  under 1,000; aircraft carrier crews (about 5,000 aboard a deployed Nimitz-class carrier) up to 12,000; the nearest NBA
  arena up to about 22,500; the nearest U.S. stadium above that. Other choices: always carriers, always 747s, the county
  closest in population, or a line of people 2 feet apart. The share of all votes cast is always shown beside the count.
- **Swingometer** (`swing.html`, 2024, 2020 or 2016; `swing.html#2020` opens a year): five groups of voters (white without a degree, white with one, Black,
  Hispanic, Asian and other), each split into men and women, with vote and turnout sliders for each group and for men and women, and "make … vote like …" to give any groups another state's (or the nation's) vote, for one state or all, redrawing the electoral map, the popular
  vote and a state table, by state or by county. It starts at the real result of the chosen year in every state and county; see
  "How this works" on the page. A switch swaps in projected 2030 electoral votes (`swing.html?ev=2030#2020`).
  Every group is also split into five religious groups (white evangelical, other Christian, Catholic, other faith, none)
  with their own sliders: each state's religious makeup by race comes from the PRRI American Values Atlas, and each
  religious group's lean from the exit poll. The Trend layer shows how any group moved between 2016, 2020 and 2024, by
  state or by county (each county's group estimate starts from its state's and its own real result).
- **Presidents** (`presidents.html`): where all 45 presidents were born and died on a map (by party or era), births and deaths by
  state, and a timeline of their lives and terms; hover a year to see who was alive, in office, former or future.
  A toggle switches to the 50 vice presidents. Each person's religion, education, schools and dated offices and military
  service (from their Wikipedia infobox) appear in the tooltip and as stripes on the timeline, with years in school
  (approximate, `scripts/school_years.json`); the map can be colored by religion or education, and a Backgrounds panel
  counts the jobs they held before taking office. Built by `scripts/build_pres_extra.py`.
- **Winners & Losers** (`records.html`): records from presidential elections (`Presidential only`) plus an **All elections**
  mode combining President (1788–2024), Senate (1914–2026), Governor (1914–2026), House (1788–2026) and
  statewide offices such as attorney general (to 2026): lifetime votes,
  lifetime vote share, most career wins, closest elections by %, biggest single-election totals, and the most popular
  person by total votes cast in every state (with and without President). Built by `scripts/build_records.py` and
  `scripts/build_records_all.py` from the site's own data. Candidates are matched by name and state.
  The same name with 30 or more years between races (20 or more if the middle initials differ) is split into separate
  people. `scripts/same_person.json` holds the hand-reviewed joins (`same`), one-race splits (`different`), fathers, sons and
  other namesakes closer together (`eras`), and people who really did run again after a long gap (`long_gap`). Namesakes with
  smaller gaps that nobody has reviewed can still be joined.
- **Congress, Court & Governors** (`power.html`): party control of the presidency, Senate and House for every Congress
  since 1789, the Supreme Court by the appointing president's party, and governorships, legislatures and trifectas.
  Built by `scripts/build_power.py` from Wikipedia tables (CC BY-SA 4.0). **Who represents Americans**
  (`power.html#people`): the share of the population, 1790 to January 2027, with a governor, senators or a House member of
  each party. Snapshots are December 31 of each year; a state's people are divided equally among its House members (an
  estimate). **Your state through time** (`power.html#state/OH`): every governor, both Senate seats and the House
  delegation of a state by party, with names and dates. **Senate seats vs. people** (`power.html#seats`): each party's share of Senate seats against the
  share of people its senators represent, 1871 on, with independents counted on the side they sat with. All built by
  `scripts/build_represent.py`. **Living under one party** (`power.html#control`): the share of Americans under each
  party's state trifectas and legislatures, with the states, 1939 on, built by `scripts/build_legislatures.py`, which also
  feeds the legislature and trifecta counts in the chart of governors and state legislatures.
- **Senate & House** (`congress.html`): every Senate and governor race since 1914 on a state map (regular and special
  elections, runoffs), by county with exact vote counts for nearly every race since 1914 (MEDSL precinct files for
  2018, 2022 and 2024 Senate and 2022 MA governor, Algara & Amlani's Harvard Dataverse county returns for 1914–2020
  Senate and governors, and Wikipedia's "By county" / "By parish" tables for the rest, with SVG map bands retained only
  for the remaining unparsed historical Senate races), and every U.S. House election in American history from 1788 to
  2024 (119 elections, 1st–119th Congresses) with historical congressional district maps (drag to pan, zoom with
  Ctrl+scroll, pinch or +/−, or jump to one of 23 big cities; click a district for its winning margin in every election,
  its shape on every map, and the state's district numbers that no longer exist), historical party colors
  (Federalist/Pro-Administration, Democratic-Republican/Anti-Administration, Whig/National Republican, Democratic,
  Republican, Opposition, Populist/Progressive, Unionist), multi-member at-large districts, and seats/votes by state;
  clicking a state zooms in and switches to county mode, and clicking any county opens a trend and comparison panel
  (shift vs. last race and same Senate seat, ticket split vs. President and Governor/Senate, relative lean vs. state,
  an interactive multi-series 1912–2026 margin chart, and a jumpable race table). Built by `scripts/build_congress.py`,
  `scripts/build_racewiki.py` (parser in `scripts/racewiki.py`), `scripts/fill_exact_counties.py`,
  `scripts/fill_missing_senate.py`, `scripts/build_county_trends.py`, `scripts/build_house_history.py`, and
  `scripts/build_house_all_history.py`.
- **American Shifts** (`shifts.html`): how groups voted for president (1848–2024), Senate and governor (1914–2026; 2026 provisional):
  Black, Hispanic and Asian American voters; Irish, German, Italian, Polish, Scandinavian, Eastern European and
  British-origin Americans (immigrants and their US-born children to 1970, self-reported ancestry from 1980), Mexican Americans, Puerto Ricans, Cuban Americans, Dominican, Central and South Americans and all immigrants; white and all Catholics, Jews, Lutherans, white
  Baptists and Methodists, the old mainline churches, Latter-day Saints, Pentecostals, Orthodox Christians, Muslims and
  people in no congregation (1904 on); and, from the exit polls alone, married, unmarried, LGBT and white evangelical voters. One small chart per group with the country for reference, a "relative to
  the country" switch, and a table of the biggest shifts between any two elections. The numbers are ecological
  estimates from county results and county populations (a regression within each state, weighted by votes, with a
  city-size control and ridge shrinkage; ranges from resampling states), matched to national exit polls and surveys where those exist
  (Black and Hispanic voters from 1976, Asian American from 1992, white Catholics from 2008, all Catholics from 2012,
  Jewish voters from 1916; poll sources in the page's notes).
- **Connections** (`connections.html`): every president linked to every other through 302 people and their real ties:
  vice presidents, cabinet members (11 offices), running mates, general-election opponents, major primary rivals,
  predecessors and successors in other offices, and family. Pick any two people for the shortest chain (each step
  says what the tie was), switch kinds of tie on and off, explore the force-directed web, and read a grid of the
  steps between every pair of presidents (4.9 on average; 12 at most, James Madison to Joe Biden).
- **Primaries** (`primaries.html`): every Democratic and Republican presidential primary race from 1912 to 2024,
  with each candidate's primary vote, delegates and contests won, the nominee marked, and flags when the nominee did
  not lead the primary vote, had no majority before the convention or never ran in the primaries; plus a chart of the
  nominee's share of the primary vote over time. **Timeline** (`#2024_R/timeline`; 2008 D, 2008 R, 2012 R, 2016 D, 2016 R, 2020 D and 2024 R) plays
  the race date by date: the map fills in, pledged delegates add up, and withdrawals are marked. **Senate & Governor
  primaries** (`#senate/2026`, `#governor/2026`; 2020–2026 including odd-year governor races in 2021, 2023 and 2025, in `data/prim_races/`): switch offices at the top
  of the page to browse statewide primary results (Democratic, Republican, and top-two/blanket primaries) and click any
  state to zoom into its county primary map, sortable county table (including primary votes as a share of November general-election votes where county counts exist), and direct link to the matching general election on `congress.html`.
  In 2024, 76 of the 79 races have exact county votes (72 from official state files or OpenElections via
  `scripts/add_county_primaries_2024.py` and 4 from Wikipedia tables); 2020–2023 and 2025–2026 combine Wikipedia county tables with Wikimedia Commons vote-share band maps. Tap any county to pin its breakdown. Built by
  `scripts/fetch_downballot_primaries.py`, `scripts/build_downballot_primaries.py`, `scripts/add_county_primaries_2024.py`,
  `scripts/fetch_pres_primaries_states.py` and `scripts/upgrade_pres_counties.py`.
- **Dark mode** (`theme.js`): a light/dark theme toggle in the top navigation bar shared across all pages, saved in the browser.
- **Make Your Own** (`studio.html`, built from the site owner's Electoral Map Studio): pick any election from 1788 to
  2024 and start from its real map, with that year's states and territories, electoral votes and House seats. Click
  states to cycle their winner (Safe, Likely, Lean or Tilt), add up to six parties, move electoral votes between
  states by dragging marbles (one marble per vote, Shift moves 5, a spare jar takes votes out), split them by district (Maine and Nebraska are set up for real), add new states (Puerto Rico and the other territories, that year's territories, Cuba or Baja California, or proposed states that never happened, such as Sequoyah, Nickajack, Deseret, West Florida, Westsylvania, Dakota or Cascadia, with their counties' real votes; states that could have been bigger (Greater Texas, Massachusetts and Maine, Connecticut and the Western Reserve); or a smaller country (Confederate victory, Mexico taking back the Mexican Cession, the 13 states with their 1783 borders, or only the 13 states with today's borders); the House keeps its size and is re-apportioned with the Census Bureau's Huntington–Hill method), get a warning when a state falls below 3 electoral votes, leave states out, see a Wikipedia-style
  summary, and play out a contingent election: the House by state delegation and the Senate seat by seat. Edits are
  kept in the browser, one map per year (`studio.html#/1860/house`). From 1964 on, a switch swaps in projected 2030
  electoral votes and House seats.
- Hover anything for vote counts, shares and the margin; the search box jumps to any state, county or metro.
  Each view has its own URL (`#/state/PA`, `#/county/42101`, `#/metro/35620`, `#/precinct/PA/123`).

## Data sources and licenses

| What | Source | License |
| --- | --- | --- |
| State totals | MIT Election Data + Science Lab (MEDSL), `2024-president-state.csv` from [MEDSL/2024-elections-official](https://github.com/MEDSL/2024-elections-official); the same data are published on Harvard Dataverse, [U.S. President Precinct-Level Returns 2024](https://doi.org/10.7910/DVN/XDJYKC) | CC0 1.0 |
| County results 2024 and 2020 | Tony McGovern, [US_County_Level_Election_Results_08-24](https://github.com/tonmcg/US_County_Level_Election_Results_08-24) | MIT |
| Precinct results and shapes (every state) | [Redistricting Data Hub](https://redistrictingdatahub.org/), 2024 general election precinct boundaries and results per state (from state and county election offices and OpenElections; sources listed per county in each file's README) | **No open license**; downloaded under RDH's terms of use and used at the site owner's decision, with credit |
| Precinct results (D.C.; earlier builds everywhere) | MEDSL 2024 precinct returns, per-state files from [MEDSL/2024-elections-official](https://github.com/MEDSL/2024-elections-official) (Dataverse: [doi:10.7910/DVN/XDJYKC](https://doi.org/10.7910/DVN/XDJYKC)) | CC0 1.0 |
| Precinct shapes (D.C.; earlier builds) | U.S. Census Bureau, 2020 TIGER/Line voting districts (`tl_2020_SS_vtd20`) | Public domain (U.S. government work) |
| Michigan precinct shapes (earlier builds; the state layers below are still read by `build_precincts.py` but RDH replaces their output) | State of Michigan, [2024 Voting Precincts](https://gis-michigan.opendata.arcgis.com/) (Bureau of Elections) | Public record: "no restrictions on the use, reproduction, or distribution" |
| New York City precinct shapes | NYC Department of City Planning, Election Districts (Board of Elections boundaries), [NYC Open Data h2n3-98hq](https://data.cityofnewyork.us/d/h2n3-98hq), downloaded from DCP's ArcGIS service | NYC Open Data terms of use (free to use) |
| Utah precinct shapes | Utah Geospatial Resource Center (UGRC), [Utah Vista Ballot Areas](https://opendata.gis.utah.gov/) (county clerks via the Lt. Governor's VISTA system) | CC BY 4.0 |
| New York State precinct shapes (outside NYC) | NYS Office of Information Technology Services GIS, [NYS Elections Districts and Polling Locations](https://services6.arcgis.com/EbVsqZ18sv1kVJ3k/arcgis/rest/services/NYS_Elections_Districts_and_Polling_Locations/FeatureServer/4), layer "Election Districts" | **No license stated**; used at the site owner's decision |
| Iowa precinct shapes | Iowa Secretary of State and Legislative Services Agency, [State of Iowa Precinct Boundaries](https://services.arcgis.com/vPD5PVLI6sfkZ5E4/arcgis/rest/services/Iowa_Precincts/FeatureServer/0) (January 2024 release) | **No license stated**; used at the site owner's decision |
| Tennessee precinct shapes | Tennessee Comptroller, Office of Local Government, [Tennessee Historical Voting Precincts](https://services2.arcgis.com/63Ka7QbNqm4NLbeo/arcgis/rest/services/Tennessee_Historical_Voting_Precincts/FeatureServer/19), November 2024 State General layer | **No license stated**; used at the site owner's decision |
| California precinct shapes | Statewide Database (UC Berkeley Law), [2024 General SR precincts](https://statewidedatabase.org/d20/g24_geo_conv.html) (`srprec_<county>_g24_v01`) | No license stated (public redistricting database of the State of California) |
| Places California precincts are named for (`scripts/build_ca_places.py`; the state's file has only codes) | Los Angeles County, Community Boundaries (CSA), from [public.gis.lacounty.gov](https://public.gis.lacounty.gov/public/rest/services/LACounty_Dynamic/Political_Boundaries/MapServer/23); elsewhere Census Bureau `cb_2024_06_place_500k` | Public records of Los Angeles County; Census public domain |
| Washington precinct shapes | Washington Secretary of State, [2024 General statewide precincts](https://www.sos.wa.gov/elections/data-research/election-data-and-maps/reports-data-and-statistics/precinct-shapefiles) | No license stated (public records) |
| Hawaii precinct shapes | Hawaii Office of Elections via Hawaii Statewide GIS Program, [Election Precincts – 2024](https://geodata.hawaii.gov/arcgis/rest/services/AdminBnd/MapServer/13) | Public domain (State of Hawaii terms) |
| Idaho precinct shapes | Idaho Secretary of State and Idaho ITS, [Idaho Voting Precincts](https://services1.arcgis.com/CNPdEkvnGl65jCX8/arcgis/rest/services/Idaho_Voting_Precincts_Precinct_Boundaries_-_Master_Data_-_DO_NOT_SHARE_view/FeatureServer/0) | Public record (Idaho Public Records Act); disclaimer only |
| Indiana precinct shapes | Indiana General Assembly and Indiana Election Division via IndianaMap, [Voting District Boundaries 2024](https://gisdata.in.gov/server/rest/services/Hosted/Voting_District_Boundaries_2024/FeatureServer/1) | No license stated (warranty disclaimer only) |
| Arkansas precinct shapes | Arkansas GIS Office, [Election Precincts](https://gis.arkansas.gov/arcgis/rest/services/FEATURESERVICES/Boundaries/FeatureServer/11) (current release, from county election commissions) | No license stated |
| Montana precinct shapes | Montana State Library, [Montana Administrative Boundaries Framework](https://services.arcgis.com/qnjIrwR8z5Izc0ij/arcgis/rest/services/Montana_Administrative_Boundaries_Framework/FeatureServer/19), layer "Montana Voting Precincts" (from county election offices) | No license stated (disclaimer only) |
| Oregon precinct shapes (Multnomah, Washington, Clackamas, Marion, Jackson, Deschutes counties) | [Oregon Metro RLIS Voter Precincts](https://services2.arcgis.com/McQ0OlIABe29rJJy/arcgis/rest/services/Voter_Precincts/FeatureServer/0); Marion County GIS and Elections, [Election Precincts](https://services1.arcgis.com/sYGZnQPdJ0azuLyn/arcgis/rest/services/ElectionPrecincts/FeatureServer/0); Jackson County GIS, [Voting Precincts](https://jcportal.jacksoncountyor.gov/server/rest/services/AdministrativeBoundary/Voting_Precincts/MapServer/0); Deschutes County Clerk/IT GIS, [Voting Precinct](https://maps.deschutes.org/arcgis/rest/services/OpenData/BoundaryFD/MapServer/15) | No license stated (county open-data services) |
| County results 1788–1864 (Past Elections) | [A New Nation Votes](https://elections.lib.tufts.edu/) (Tufts University; elector returns by county, mirrored at [github.com/mapping-elections/nnv-xml](https://github.com/mapping-elections/nnv-xml)), preferred through 1824; the "Results by county" tables of Wikipedia's state-by-state election pages after | CC0 1.0 (NNV); CC BY-SA 4.0 (Wikipedia) |
| Statewide results and electoral votes 1788–1864 | Infoboxes of Wikipedia's "<year> United States presidential election in <state>" pages, with a few electoral votes they omit taken from the national pages (`EV_FIX` in `scripts/build_early.py`) | CC BY-SA 4.0 |
| Electoral votes by state 1868–2020, House seats by census (Make Your Own) | Wikipedia's national election pages ("Results by state") and "United States congressional apportionment" | CC BY-SA 4.0 |
| Stadium capacities, Boeing 747 seating (the "≈" chips) | Wikipedia, "List of U.S. stadiums by capacity", "List of indoor arenas in the United States" and "Boeing 747" (747-400 typical load, 416) | CC BY-SA 4.0 |
| County results 1868–2020 (Past Elections) | Javier Algara and Isaac Amlani, county-level presidential returns 1868–2020 (St. Louis County, MO, whose "other" column repeats the two-party total in 1888–2016, has it set to zero, and Bennington, Grand Isle and Lamoille counties, VT, 1920, which filed Harding's votes as "other", use Robinson's *Presidential Vote 1896–1932* as listed on Wikipedia; [Harvard Dataverse, doi:10.7910/DVN/DGUMFI](https://doi.org/10.7910/DVN/DGUMFI)); Democratic, Republican and total votes per county, so third parties are one "other" column. No Alaska county returns. | CC0 1.0 |
| Historical county and state boundaries to 2000 (Past Elections) | Newberry Library, [Atlas of Historical County Boundaries](https://digital.newberry.org/ahcb/) (`US_AtlasHCB_Counties_Gen001`, `US_AtlasHCB_StateTerr_Gen001`); 2004–2020 use the Census Bureau 2024 county file, with Connecticut's old counties and Bedford city, VA from the atlas | Free to reuse for any lawful purpose (Newberry); CC0 via the Library of Congress |
| King County, WA precinct results | King County Elections, [November 2024 General Election Final Precinct Results](https://data.kingcounty.gov/d/uuda-pmuy) (MEDSL files the whole county as one row) | Public domain |
| Alaska precinct shapes | Alaska Division of Elections via Department of Commerce (DCCED/DCRA), [Alaska Election Precincts](https://maps.commerce.alaska.gov/server/rest/services/Govt_Related/Govt_House_and_Senate_Districts/MapServer/4) (2022 redistricting precincts) | No license stated |
| North Dakota precinct shapes | North Dakota Secretary of State via NDGISHub, [Voter Precincts](https://services1.arcgis.com/GOcSXpzwBHyk2nog/arcgis/rest/services/NDGISHUB_Voter_Precincts/FeatureServer/0) (precinct parts merged into precincts) | No license stated (disclaimer only) |
| Town shapes and names (for the fill and for Michigan) | Census Bureau `cb_2024_SS_cousub_500k` (CT, MA, ME, NH, RI, VT, WI) and `national_cousub2020.txt` | Public domain |
| State, county and Alaska house-district shapes | U.S. Census Bureau cartographic boundary files: `cb_2024_us_state_500k`, `cb_2024_us_county_500k`, `cb_2024_02_sldl_500k` | Public domain |
| Metro areas | Census Bureau 2023 CBSA delineation file (`list1_2023.xlsx`) and `cb_2023_us_cbsa_5m` shapes | Public domain |
| Populations (metros, counties, states) | Census Bureau Vintage 2024 population estimates, `cbsa-est2024-alldata.csv` and `co-est2024-alldata.csv` (July 1, 2024; 2023 CBSA delineations), added by `scripts/add_metro_pop.py` | Public domain |
| County populations 1790–2024, race and Hispanic origin 2000–2024, ACS 2020–24 sex, age, schooling and income (county panel, turnout) | Built in the site owner's [state-migration](https://github.com/zachzc3/state-migration) repo (`history.json`, `demog.json`, `social_cty.json`) from Census Bureau tables and Jonathan P. Schroeder, *Historical Population Estimates for 2010 U.S. States, Counties and Metro/Micro Areas, 1790–2010* (doi:10.13020/D6XW2H) | Census tables public domain; Schroeder CC BY 4.0 |
| County-to-county moves, 2023–24 (`data/moves/`, county panel) | [IRS Statistics of Income migration data](https://www.irs.gov/statistics/soi-tax-stats-migration-data), from `countyflows/` in the [state-migration](https://github.com/zachzc3/state-migration) repo; `scripts/build_moves.py` | Public domain |
| Projected 2030 electoral votes (`data/ev2030.json`) | State populations, July 2020 and 2025 (Census Bureau via BEA), from `econ.json` in the [state-migration](https://github.com/zachzc3/state-migration) repo; `scripts/build_ev2030.py` checks them against its projection | Public domain |
| Swingometer: group votes | National exit polls (National Election Pool / Edison Research). 2024: as published by [NBC News](https://www.nbcnews.com/politics/2024-elections/exit-polls), CNN and CBS News; [Roper Center summary](https://ropercenter.cornell.edu/how-groups-voted-2024). 2020: NBC News and [Roper Center](https://ropercenter.cornell.edu/how-groups-voted-2020). 2016: [Roper Center](https://ropercenter.cornell.edu/how-groups-voted-2016) by race, Pew Research Center for white voters by education | Published percentages only |
| American Shifts: county population by race, birthplace, parents' birthplace, ancestry and Hispanic origin, 1830–2024 | Jonathan Schroeder, David Van Riper, Steven Manson, Grace Cooper, Zachary Krause, Tracy Kugler, Tsu Zhu and Steven Ruggles, IPUMS National Historical Geographic Information System: Version 21.0 [dataset], Minneapolis, MN: IPUMS, 2026, http://doi.org/10.18128/D050.V21.0 (three extracts: county source tables 1830–1960 and time series A00, B18, A35, AT5; and the origin tables 1910 NT44, 1970 NT22, 1980 STF 4Pa NTPA15, 1990 STF 3 NP33–34, 2000 SF 3a NPCT018B, ACS 5-year B04006 for 2008–12, 2012–16, 2016–20 and 2020–24; and time series AT5 and A36 for 1970–2000 and the ACS 5-year periods 2008–12 to 2020–24) | Free with citation under the [IPUMS NHGIS terms](https://www.nhgis.org/ipums-nhgis-terms-use); the extract itself is not in the repository, only the estimates built from it |
| Connections: presidents, vice presidents, cabinets, tickets and family | Wikipedia (CC BY-SA 4.0): each president's and vice president's article (infobox), the "List of ..." articles for 11 cabinet-level offices (Secretaries of State, Treasury, War, Defense, Navy, Interior, Commerce, Attorney General, Postmaster General, UN Ambassador, White House Chief of Staff), and the presidential election articles (tickets); family ties typed into the script | Wikitext via action=raw; only the derived ties are in the repository (`data/connections.json`) |
| Primary timelines (2008 D/R, 2012 R, 2016 D/R, 2020 D, 2024 R): contest dates, vote shares, pledged delegates, withdrawals, postponements | Wikipedia (CC BY-SA 4.0), each race's "Party presidential primaries" article and its "Results of the ..." article (`scripts/build_primary_timelines.py`) | `data/prim_time/*.json` |
| Primaries: candidates, primary votes, delegates and contests, 1912–2024 | Wikipedia (CC BY-SA 4.0): each "<year> Democratic/Republican Party presidential primaries" article (election infobox); nominees from the national conventions; 2020 and 2024 D/R county vote upgrades from Wikipedia state primary tables (`scripts/upgrade_pres_counties.py`); 2024 county votes for [Michigan](https://mvic.sos.state.mi.us/votehistory/Index?type=C&electionDate=2-27-2024), [Wisconsin](https://elections.wi.gov/sites/default/files/documents/County%20by%20County%20Report_all%20contests.pdf), [North Carolina](https://www.ncsbe.gov/results-data/election-results/historical-election-results-data) and [Pennsylvania](https://www.electionreturns.pa.gov/) from the states, and [Georgia](https://github.com/openelections/openelections-data-ga) compiled by OpenElections (`scripts/add_pres_counties_2024.py`) | `data/primaries.json`, `data/prim_cty/*.json` |
| Primaries: U.S. Senate and Governor races & counties, 2020–2026 (`data/prim_races/`) | [Wikipedia](https://en.wikipedia.org/wiki/2026_United_States_elections) state Senate and gubernatorial election articles (primary `Election box` tables and "By county" tables) and [Wikimedia Commons](https://commons.wikimedia.org/) county primary results SVG maps (winner & vote-share bands); built by `scripts/build_downballot_primaries.py` | CC BY-SA 4.0 |
| Primaries: 2024 Senate and Governor county votes (`data/prim_races/`) | State election offices: [AZ](https://azsos.gov/elections/election-information/2024-election-info) (county canvasses: Maricopa, Cochise, Graham), [CA](https://www.sos.ca.gov/elections/prior-elections/statewide-election-results/pres-prim-march-2024/statement-vote), [CT](https://ctemspublic.tgstg.net/), [FL](https://results.elections.myflorida.com/), [HI](https://elections.hawaii.gov/election-results/), [IN](https://enr.indianavoters.in.gov/archive/2024Primary/index.html), [MA](https://electionstats.state.ma.us/), [ME](https://www.maine.gov/sos/node/2479), [MN](https://electionresultsfiles.sos.mn.gov/20240813/allracesbycounty.txt), [MO](https://www.sos.mo.gov/elections/results), [NC](https://www.ncsbe.gov/results-data/election-results/historical-election-results-data), [NE](https://sos.nebraska.gov/elections/previous-elections), [NH](https://www.sos.nh.gov/2024-state-primary-election-results), [NJ](https://www.nj.gov/state/elections/election-information-2024.shtml), [NM](https://electionstats.sos.nm.gov/), [NV](https://www.nvsos.gov/SOSelectionPages/results/2024StatewidePrimary/ElectionSummary.aspx), [OH](https://www.ohiosos.gov/data), [UT](https://vote.utah.gov/wp-content/uploads/2024/07/2024-Primary-Election-State-Canvass-Final-Signed.pdf), [VA](https://historical.elections.virginia.gov/), [VT](https://electionarchive.vermont.gov/), [WA](https://results.vote.wa.gov/results/20240806/), [WI](https://elections.wi.gov/elections/election-results/results-all); [Texas Legislative Council](https://data.capitol.texas.gov/dataset/comprehensive-election-datasets-compressed-format); [OpenElections](https://github.com/openelections) for the rest of AZ and for MD, MI, MS, ND, PA (53 of 67 counties), RI, TN, WV, WY. Town-to-county list: [Census Gazetteer](https://www.census.gov/geographies/reference-files/time-series/geo/gazetteer-files.html) | `scripts/add_county_primaries_2024.py` replaces a race only if its counties agree with the statewide result |
| American Shifts: national exit polls and surveys by group | Roper Center for Public Opinion Research, "How Groups Voted" 1976–2024 (CBS News, CBS News/New York Times, VRS, VNS, National Election Pool); Pew Research Center ("How the Faithful Voted" 2012 and 2016; validated-voter studies 2020 and 2024); NBC News 2024 exit poll; Voter Poll by SSRS, 2026 House vote, as published by [ABC News](https://abcnews.com/Elections/exit-polls-2026-us-house-election-results-analysis) (typed into `scripts/add_shifts_2026.py`); Jewish Virtual Library, "U.S. Presidential Elections: Jewish Voting Record"; UnidosUS 2026 national Latino voter poll and 2024 American Electorate Voter Poll of Latino voters (vote by national origin); Pew Research Center on Cuban voters in Florida (2012, 2016); network exit polls by marital status, LGBT identity and religion (no religion, Muslim, Latter-day Saint, white evangelical), 2004–2024, as tabulated on Wikipedia's presidential election pages, and Roper Center LGBT figures 1992–2008 | Published figures, typed into `scripts/build_shifts.py` (POLLS) |
| American Shifts: county church membership, 1906–2020 | The Association of Religion Data Archives ([thearda.com](https://www.thearda.com/)): U.S. Census of Religious Bodies county files 1906–1936; Churches and Church Membership in the United States 1952, 1971, 1980, 1990; U.S. Religion Census (Religious Congregations and Membership Study) 2000, 2010, 2020 | Free for research with citation (ARDA terms); only the estimates are in the repository |
| Swingometer: how each group in a state differs from the same group nationally | Brian Schaffner, Stephen Ansolabehere, Marissa Shih and others, Cooperative Election Study; the cumulative file by Shiro Kuriwaki, [Cumulative CES Common Content](https://doi.org/10.7910/DVN/II2DB6) (Harvard Dataverse, V12, CC0 1.0): validated voters' presidential vote by state, race and (for white voters) education, 2016, 2020 and 2024, pooled toward the census division (white voters) or the nation (others) where samples are small; `data/ces.json` |
| Swingometer: men and women | Exit poll men/women rows from the Roper Center pages above (CBS News exit poll 2024 and 2020, Edison Research / NEP 2016); men's share of citizens and women's turnout relative to men's per state from CPS Table 4b. Every group gets the overall gap | Published percentages only; CPS public domain |
| Swingometer: religion | Share of adults in each religious group by state (white evangelical, white mainline, Black and Hispanic Protestant, white and Hispanic Catholic, other Christian, other faiths, unaffiliated): [PRRI American Values Atlas](https://ava.prri.org/), average of 2020, 2024 and 2025, in `data/religion.json`. Vote by religion: NBC News exit polls ([2024](https://www.nbcnews.com/politics/2024-elections/exit-polls), [2020](https://www.nbcnews.com/politics/2020-elections/exit-polls)) and Pew Research Center's [2016 analysis](https://www.pewresearch.org/short-reads/2016/11/09/how-the-faithful-voted-a-preliminary-2016-analysis/) | PRRI: all rights reserved, used with credit; exit polls: published percentages only |
| Swingometer: citizens and turnout by group and state | Census Bureau, [Voting and Registration in the Election of November 2024](https://www.census.gov/data/tables/time-series/demo/voting-and-registration/p20-590.html) (CPS Tables 4b and 5), and CPS Table 4b for [November 2020](https://www.census.gov/data/tables/time-series/demo/voting-and-registration/p20-585.html) and [November 2016](https://www.census.gov/data/tables/time-series/demo/voting-and-registration/p20-580.html); ACS 2020–24 5-year table C15002H (white non-Hispanic adults by education) | Public domain |
| Swingometer: citizens by race for each county | Census Bureau, CVAP special tabulations, [ACS 2020–24](https://www2.census.gov/programs-surveys/decennial/rdo/datasets/2024/2024-cvap/), [2016–20](https://www2.census.gov/programs-surveys/decennial/rdo/datasets/2020/2020-cvap/) and [2012–16](https://www2.census.gov/programs-surveys/decennial/rdo/datasets/2016/2016-cvap/) (`County.csv`) | Public domain |
| Swingometer: Maine and Nebraska districts | Wikipedia's "2024/2020 United States presidential election in Maine/Nebraska" (from the Secretaries of State); 2016 from Maine's [certificate of ascertainment](https://www.archives.gov/files/electoral-college/2016/ascertainment-maine.pdf) and the [Nebraska 2016 canvass book](https://sos.nebraska.gov/sites/sos.nebraska.gov/files/doc/elections/2016/2016-canvass-book.pdf) | Public facts / public records |
| Who represents Americans: members of Congress and governors by date | [unitedstates/congress-legislators](https://github.com/unitedstates/congress-legislators) (every member's terms and party); Wikipedia, "List of governors of <state>" for all 50 states (read December 21, 2026), checked against this site's 1,700 governor races since 1914. Population: `data/cty/pop.json` (see County populations above), straight lines between censuses | CC0 1.0 (legislators); CC BY-SA 4.0 (Wikipedia) |
| Party control of state legislatures by year | 1939–2011: Carl Klarner, [State Partisan Balance Data, 1937–2011](https://doi.org/10.7910/DVN/LZHMG3) (Harvard Dataverse); 2012–2026: [Ballotpedia, State government trifectas](https://ballotpedia.org/State_government_trifectas), with tied and coalition chambers settled from Wikipedia, "Political party strength in <state>"; January 2027: Wikipedia, [Political party strength in U.S. states](https://en.wikipedia.org/wiki/Political_party_strength_in_U.S._states) (all read December 21, 2026) | CC0 1.0 (Klarner); facts only (Ballotpedia); CC BY-SA 4.0 (Wikipedia) |
| Presidents' birth and death dates and places (`data/presidents.json`, hand-entered) | Wikipedia, "List of presidents of the United States by date of death" and each president's article; coordinates approximate | Public facts |
| NBA arena capacities, aircraft carrier crew ("≈" chips) | Wikipedia, "List of National Basketball Association arenas" (CC BY-SA 4.0); [militarymachine.com](https://militarymachine.com/aircraft-carrier-crew-size) (about 5,000 aboard a deployed Nimitz-class carrier, from the Navy fact file) | Public facts |
| Senate and House results (`data/cong/`) | MEDSL, [U.S. Senate statewide 1976–2024](https://doi.org/10.7910/DVN/PEJ5QU); precinct returns added up by county and district: 2018 Senate and House from [MEDSL/2018-elections-official](https://github.com/MEDSL/2018-elections-official), 2022 [Senate](https://doi.org/10.7910/DVN/IAD3XR) and [House](https://doi.org/10.7910/DVN/EOKNGW), 2024 per-state files ([doi:10.7910/DVN/NYTPDU](https://doi.org/10.7910/DVN/NYTPDU)). Connecticut's 2022 Senate race, missing from the statewide file, is added up from the county file. MEDSL's 2016 and 2020 Senate/House precinct files and its 1976–2024 House file sit behind a download form and are not used | CC0 1.0 |
| Candidate names in House results (`scripts/fix_names.py`, list in `scripts/house_names.json`) | Full names for Texas in 2018, 2022 and 2024, where MEDSL has surnames only: Wikipedia, "2018/2022/2024 United States House of Representatives elections in Texas", matched by district, surname and votes ([Ballotpedia](https://ballotpedia.org/Texas%27_10th_Congressional_District_election,_2024) for one). One spelling per person since 1940, fathers and sons checked by hand and kept apart; garbled letters repaired. Many names before 1940 are still surname-only | CC BY-SA 4.0 |
| House districts missing or incomplete in MEDSL; check of every district's winner | Wikipedia, "2018/2022/2024 United States House of Representatives elections" (results tables; percentages only) | CC BY-SA 4.0 |
| Statewide offices, 1801–2026 (attorney general, secretary of state, treasurer and others; `scripts/build_statewide.py`) | [Wikipedia](https://en.wikipedia.org/wiki/2026_United_States_elections): each race's page or the state's election page for that year, listed in `scripts/statewide_titles.json`. Races whose page has no usable general-election result are left out (`DROP_RACES` in the script) | CC BY-SA 4.0 |
| 2026 midterms (`scripts/build_2026_midterms.py`) | Vote counts: Wikipedia's 2026 House, Senate and governor pages per state (read December 21, 2026). County figures those pages lack: [pushbuild/us-2026-election-results](https://github.com/pushbuild/us-2026-election-results), unofficial as of November 6, only where they hold at least 98.5% of the final vote. 28 more races (`scripts/add_county_votes_2026.py`): [Call the Map](https://www.callthemap.com/results/data), whose counts for MA, OK and TN (governor) come from [civicAPI](https://civicapi.org) (read December 21, 2026), under the same 98.5% rule; they replace the November 6 counts everywhere but Florida, because those missed whole batches in some counties. Kansas (`scripts/add_kansas_2026.py`): official precinct files of the [Kansas Secretary of State](https://sos.ks.gov/elections/election-results.html), added up by county. New York governor (`scripts/add_new_york_2026.py`): certified results of December 9, 2026, from the [New York State Board of Elections](https://elections.ny.gov/). Alaska (`scripts/add_alaska_2026.py`): the [Division of Elections](https://www.elections.alaska.gov/) precinct file, added up by state house district, which is how the map draws Alaska. Illinois (Senate, governor) and Michigan (governor) (`scripts/add_illinois_michigan_2026.py`): official canvass of the [Illinois State Board of Elections](https://www.elections.il.gov/ElectionOperations/DownloadVoteTotals.aspx) and official results of the [Michigan Department of State](https://mvic.sos.state.mi.us/votehistory/). Maine and Ohio (Senate, governor), Kentucky and Tennessee (Senate) (`scripts/add_official_2026.py`): official results of the [Maine](https://www.maine.gov/sos/elections-voting/election-results-data) and [Ohio](https://data.ohiosos.gov/portal/past-election-results?election=2026) Secretaries of State, the [Kentucky State Board of Elections](https://elect.ky.gov/results/2020-2029/Pages/2026.aspx) and the [Tennessee Secretary of State](https://sos.tn.gov/elections/results). Maine counts overseas and military ballots only statewide. Tennessee certifies its governor results in January 2027; until then those counts are unofficial and Overton County looks incomplete. District lines: Census TIGER/Line 2026 `cd120` for the nine redrawn states, last map's lines elsewhere | CC BY-SA 4.0; CC0 1.0; CC BY 4.0 (Call the Map); public domain |
| Senate and governor county results 1914–2020 (`scripts/fill_exact_counties.py`) | Carlos Algara and Sharif Amlani, *Partisanship & Nationalization in American Elections: Evidence from Presidential, Senatorial, & Gubernatorial Elections in the U.S. Counties, 1872–2020* ([Harvard Dataverse, doi:10.7910/DVN/DGUMFI](https://doi.org/10.7910/DVN/DGUMFI)): raw county vote counts for Senate (`1908–2020`) and Governor (`1865–2020`), strictly validated against statewide totals and nominee surnames, with historical merged/renamed counties mapped to modern FIPS and early MD/MO Baltimore & St. Louis city double-counts reconciled; plus MEDSL 2022 Massachusetts Governor (`MEDSL/2022-elections-official`) | CC0 1.0 |
| Senate races before 1976, all governor races, and county results MEDSL/Algara-Amlani lack | Wikipedia's page for each race ("<year> United States Senate election in <state>", "<year> <state> gubernatorial election"): infobox for statewide totals, "By county" / "By parish" table for counties (including balanced-table extraction for 2020 CO/GA Senate, 2023 LA/MS Governor, 2012 UT Governor, and 1967 MS Governor); New England town tables are added up into counties with the Census town list (`national_cousub2020.txt`). Each county table is checked against the statewide result (same leader, leader's votes 85–105% of statewide) and dropped if it disagrees | CC BY-SA 4.0 |
| Senate counties where a race's page has no county table, only a map | The county results map in the race page's infobox (SVG on Wikimedia Commons; `scripts/racemaps.py`): the legend ties each fill color to a candidate and a vote-share band, so these counties show who carried them and the band, with no vote counts. A map is used only if at least 85% of the state's counties are found in it and the statewide winner carries at least one | Each file's own Commons license (mostly CC BY-SA or public domain) |
| Senate counties for the remaining races, 1913–2016 | The site owner's own county maps of Senate results (one national map per year, plus special and off-year elections), made with an interactive map tool: party (or candidate) and vote-share band per county (60% or more, 50–60, 40–50, under 40). Counties are placed by position against the Census county map; checked against the counties with real vote counts (2000–2004: every one agrees). Races the maps' notes list as missing or filled in by assumption are left out | The site owner's own work |
| Historical U.S. House results 1976–2016 and 2020 (`scripts/build_house_history.py`) | MEDSL [U.S. House 1976–2018](https://github.com/MEDSL/constituency-returns) (`1976-2018-house.csv`, fusion lines summed per candidate, court-ordered 1996 and 2006 Texas open elections included); Federal Election Commission, *Federal Elections 2020* (`federalelections2020.xlsx`) | CC0 1.0 (MEDSL); public domain (FEC) |
| Congressional district shapes (95th–119th Congresses, 1976–2024) | Lewis, DeVine, Pitcher & Martis (UCLA), [Digital Boundary Definitions of U.S. Congressional Districts](https://github.com/JeffreyBLewis/congressional-district-boundaries) for 95th–112th Congresses (1976–2010, with missing NY-33 in 98th–102nd reconstructed from state outline) and NC's 117th Congress redraw (2020); U.S. Census Bureau cartographic boundary files `cb_2013_us_cd113_500k` through `cb_2024_us_cd119_500k` (1:500,000; the 2020 map is the 116th Congress file with NC from Lewis et al.) | Academic open data (Lewis et al.); public domain (Census) |
| Electoral votes | 2024 apportionment, with Maine's and Nebraska's split votes as cast | Public facts |

Maps are drawn with [D3](https://d3js.org) and [topojson-client](https://github.com/topojson/topojson-client) (both ISC).
VoteHub's 2024 map was a design reference only; no VoteHub data or code is used.

## How the precinct map is made (and its limits)

Every state is drawn from the [Redistricting Data Hub](https://redistrictingdatahub.org/)'s
2024 general-election precinct file for that state (`<st>_2024_gen_all_prec`, Texas `tx_2024_gen_tx_vtd`,
California `ca_2024_gen_prec`). Each file joins the 2024 presidential vote to the 2024 precinct shapes, so every
shape on the map carries its own result: no name matching and no estimated fill. The Hub builds them from state and
county election offices and OpenElections and checks the totals against the certified results; each zip's
`README.txt` lists its sources per county. Limits:

- Where a county reports some ballots (absentee, early, provisional) only countywide, the Hub spreads them over that
  county's precincts (Alabama, for example, by election-day share), so those precinct numbers are estimates. Small
  write-in differences mean a state's precinct sum can differ from its certified total by a fraction of a percent; the
  county page notes any county more than 2% off.
- Alaska's file is by house district and precinct, with district-level absentee and early votes spread to precincts.
- Some counties' shapes are 2020 Census voting districts or georeferenced maps where no 2024 file existed (see each
  README, e.g. La Paz County, Arizona).
- The files carry no open license: they are downloaded with an RDH account under the Hub's terms of use and used
  here at the site owner's decision, with credit.
- Map projections: the files come in Web Mercator, UTM/Transverse Mercator, Lambert conformal conic, Michigan's
  oblique Mercator or plain longitude/latitude; `scripts/proj.py` converts them (NAD83 is treated as WGS84).

D.C. still uses the older method: MEDSL 2024 precinct returns (CC0) matched by name and code to the Census
Bureau's 2020 voting districts (`scripts/build_precincts.py` and `scripts/match_vtd.py`).

The Charts tab works for states, counties and metro areas. For states, bar depth and spectrum width are the
electoral votes, and the spectrum marks where the 270th electoral vote falls (the tipping-point state, Pennsylvania in
2024). Counties and metros use 2024 population estimates (Census `co-est2024-alldata.csv` and
`cbsa-est2024-alldata.csv`; Alaska's house districts use votes instead). For metros, it lines up the largest metropolitan areas (top 10, 25, 50 or 100, over 1 million people, or all) as bars
whose depth is proportional to population, split at 50% of the two-party vote, with a tick for 2020; it sorts by
population, margin or shift since 2020. Connecticut metros have no 2020 comparison, because 2020 results are by
the old counties and 2024 by planning region. Each metro page can also show its precincts (Counties / Precincts). A "Spectrum" style draws every metro as one line on a
dark strip, ordered from most Harris to most Trump (or by shift), line height growing with population. Data files
are requested with a version query (`DV` in `elections.html`); bump it whenever `data/` changes.

The national precinct map (National → Precincts, or the Precinct tab from the national view) uses
`data/p/us.json`, built from the per-state files by `scripts/build_national.py`: every outline simplified to about
400 m and snapped to a 0.0005° grid (about 5 MB gzipped for 179,000 precincts). The page draws it on a canvas, one
fill per 1-point margin band, and loads a state's own file for a precinct's name and votes on hover. Exact
boundaries are on the county and precinct pages.

County and state numbers come from the county and state files (tonmcg, MEDSL), not from the precincts.
Connecticut's county level is its nine planning regions.

## Rebuilding

Downloads go in their own folders outside the repo; every script reads them with `python -I` and takes paths as
arguments. Needs Python 3.11 with `shapely`, `pyshp`, `topojson` and `openpyxl`.

```
python -I scripts/extract_medsl.py <dl>/dl_medsl <dl>/pres_rows.json          # unzipped MEDSL files in <dl>/dl_medsl/x/<st>/
python -I scripts/build_base.py <dl> <dl>/pres_rows.json .                   # data/geo.json, data/results.json
python -I scripts/build_precincts.py --cousub <dl>/dl_cousub/national_cousub2020.txt --cousub-shp <dl>/dl_cousub/shp     --mi2024 <dl>/dl_mi2024 --nyc-ed <dl>/dl_nyc --ut-vista <dl>/dl_ut --nys-ed <dl>/dl_nys --ia-prec <dl>/dl_ia --tn-prec <dl>/dl_tn --layer CA=<dl>/dl_ca --layer WA=<dl>/dl_wa/wa2024.zip --layer HI=<dl>/dl_hi --layer ID=<dl>/dl_id --layer IN=<dl>/dl_in --layer AR=<dl>/dl_ar --layer MT=<dl>/dl_mt --layer OR=<dl>/dl_or --layer AK=<dl>/dl_ak --layer ND=<dl>/dl_nd --king <dl>/dl_king/uuda-pmuy.csv <dl>/pres_rows.json <dl>/dl_tiger/vtd <dl>/dl_tiger/county500.zip . [ST ...]   # data/p/<ST>.json
# <dl>/dl_mi2024/p*.json: the Michigan layer's REST query (MapServer/9, outSR=4326, f=geojson) in pages of 1000;
# dl_nyc, dl_ut, dl_nys, dl_ia, dl_tn, dl_hi, dl_id, dl_in, dl_ar, dl_mt, dl_or are the same kind of pages from the layers in
# the sources table (dl_or: one file per Oregon layer; Deschutes only answers f=json, converted to GeoJSON);
# dl_ca: the Statewide Database srprec_<county>_g24_v01.geojson.zip files; dl_wa: the SoS 2024 statewide zip
python -I scripts/build_rdh.py <dl>/dl_rdh <dl>/dl_tiger/county500.zip <dl>/pres_rows.json . [ST ...]   # RDH states; run after build_precincts.py (it overwrites those states)
# <dl>/dl_rdh: the Redistricting Data Hub's 2024 general precinct zips, one per state, as downloaded (sign-in needed)
python -I scripts/add_metro_pop.py <dl>/dl_pop/cbsa-est2024-alldata.csv . <dl>/dl_pop/co-est2024-alldata.csv   # populations, metro 2020 totals; after build_base.py
python -I scripts/build_national.py .                                             # data/p/us.json, after the state files
python -I scripts/build_history.py <dl>/dl_hist/dataverse_shareable_presidential_county_returns_1868_2020.Rdata <ahcb counties .shp> <ahcb states .shp> <dl>/dl_tiger .   # data/h/<year>.json (1868-2020), data/h/index.json
python -I scripts/wikifetch.py <titles.txt> <dl>/dl_wiki/stw   # wikitext of each "<year> United States presidential election in <state>" page, 1788-1864
python -I scripts/early_sources.py <dl>/dl_wiki/html <dl>/dl_wiki/stw <dl>/dl_nnv <dl>/early.json   # html/st/*.html: the same pages as HTML; dl_nnv: NNV elector XML files
python -I scripts/build_early.py <dl>/early.json <ahcb counties .shp> <ahcb states .shp> .   # data/h/<year>.json (1788-1864), merged into data/h/index.json
python -I scripts/parse_apportionment.py <dl>/dl_wiki/apportionment.html <dl>/apport.json
python -I scripts/parse_natev.py data/h/index.json <dl>/dl_wiki/natr <dl>/natev.json   # natr: nat_<year>.html national pages, 1868-2020
python -I scripts/build_studio.py <dl>/apport.json . <dl>/natev.json   # data/studio/<year>.json and index.json; after the data/h files
python -I scripts/build_fun.py <dl>/dl_fun/stadiums.html . <dl>/dl_fun/arenas.html <dl>/dl_nba/nba.html   # data/fun.json: stadium and arena capacities (Wikipedia lists), 747 seating
python -I scripts/build_tipping.py .                                      # data/h/tipping.json: tipping-point states and swing voters; after build_studio
python -I scripts/add_alaska.py <dl>/United_States_presidential_elections_in_Alaska.wiki .   # Alaska statewide 1960-2020 (no county returns); then build_tipping
python -I scripts/build_pop.py <dl>/historical_population.wiki <dl>/apportionment.csv .   # data/studio/pop.json: census populations for Huntington-Hill
python -I scripts/build_cty.py . <state-migration checkout>   # data/cty/: county and metro vote histories, populations, demographics; after the data/h files
python -I scripts/build_moves.py . <state-migration checkout>   # data/moves/: who moved between counties (IRS); after data/results.json
python -I scripts/build_ev2030.py . <state-migration checkout>   # data/ev2030.json: projected 2030 electoral votes
python -I scripts/build_ca_places.py . <folder>   # data/p/CA_places.json: the city or neighborhood of each California precinct; after anything that rewrites data/p/CA.json
python -I scripts/build_home.py . <states-albers-10m.json>   # data/home.json, data/home_cty.json: the front page; after the 2026 scripts and build_power
python -I scripts/build_records.py .   # data/records.json (after the election data)
python -I -X utf8 scripts/build_statewide.py <dl>/statewide_pages.json   # data/statewide_races.json from the Wikipedia pages in scripts/statewide_titles.json (pages missing from the cache are fetched); run before build_records_all
python -I -X utf8 scripts/build_records_all.py .   # data/records_all.json (all-elections lifetime, closest & per-state records)
python -I scripts/build_pres_extra.py <wiki dir> .   # religion, schools, offices and the vice presidents into data/presidents.json
python -I scripts/build_congress.py <dl>/dl_sen <dl>/dl_medsl <dl>/dl_cd <dl>/dl_hwiki .   # data/cong/: Senate by state and county, House by district, district shapes
python -I -X utf8 scripts/build_racewiki.py <dl>/dl_racewiki . <dl>/dl_cousub/national_cousub2020.txt <dl>/dl_racemaps <dl>/Senate   # then: Senate before 1976, governors, Wikipedia county tables and maps, the owner's Senate maps
python -I -X utf8 scripts/fill_missing_senate.py <hunt_dir> <algara_senate.Rdata> .   # fix 7 statewide Senate entries, add 4 Algara exact-vote races & 38 Wikimedia Commons SVG county maps
python -I -X utf8 scripts/build_2026_midterms.py <pages> <county feed> <cd120 zips> .   # 2026 midterms; then add_county_votes_2026.py, add_kansas_2026.py, add_new_york_2026.py, add_alaska_2026.py, add_illinois_michigan_2026.py, add_official_2026.py, build_county_trends.py and build_dhist.py
python -I -X utf8 scripts/add_county_votes_2026.py <counties.csv from callthemap.com/results/data> .   # county votes for races the line above finds none for
python -I -X utf8 scripts/add_kansas_2026.py <folder with the two Kansas .xlsx files> .   # Kansas county votes, from official precinct results
python -I -X utf8 scripts/add_new_york_2026.py <certified results .xlsx> .   # New York governor by county; download the file in a browser
python -I -X utf8 scripts/add_alaska_2026.py <GA_ENR_Precinct_State_of_Alaska.csv> .   # Alaska Senate and governor by state house district
python -I -X utf8 scripts/add_illinois_michigan_2026.py <2026GEOfficialVote.pdf> <2026STATE_GENERAL_MI_CENR_BY_COUNTY.txt> .   # final Illinois and Michigan counties
python -I -X utf8 scripts/add_official_2026.py <folder with the state files> .   # official Maine, Ohio, Kentucky and Tennessee counties (file names in the script)
python -I scripts/fill_exact_counties.py <dl>/politics_counties .   # upgrade map-band & missing Senate/Governor counties (1914-2025) to exact vote counts from Algara-Amlani (doi:10.7910/DVN/DGUMFI), enhanced Wikipedia tables, and MEDSL 2022 MA
python -I scripts/build_county_trends.py .   # data/cong/st/<sfips>.json: per-state Senate & Governor county histories for the county trend panel in congress.html
python -I scripts/build_house_history.py <dl>/house .   # data/cong/cd95..cd117.json & house1976..house2020.json (435/435 districts across 1976-2024)
python -I -X utf8 scripts/build_house_all_history.py <dl>/house_all .   # data/cong/cd1..cd94.json & house1788..house1974.json (Tamas 1840-1974 exact votes doi:10.7910/DVN/WAWZWZ, MEAE 1788-1825, Wikipedia & Voteview)
python -I scripts/build_cd_detail.py <dl>/dl_cd500 . --lewis <dl>/dl_lewis/GeoJson   # every data/cong/cd*.json at full detail (Lewis et al. GeoJson for 1789-2010, Census 1:500,000 for 2012-2024), borders simplified by the size of the districts beside them; after build_congress, build_house_history and build_house_all_history, which write coarser versions
python -I -X utf8 scripts/fix_names.py .   # one spelling per person; after anything that rewrites the house, sen or gov files, and before build_dhist, build_county_trends and build_records_all
python -I scripts/build_dhist.py .   # data/cong/dh/<ST>.json: each district's results and shapes over time; after the house and cd files
python -I scripts/build_relig_cty.py <dl>/dl_arda . <dl>/relig_cty.json   # county church-family shares 1906-2020 from the ARDA Stata files named by year (1906.dta ... 2020.dta)
python -I scripts/build_shifts.py <dl>/dl_nhgis/nhgis0002_csv <dl>/relig_cty.json . <dl>/dl_nhgis3/nhgis0003_csv <dl>/dl_nhgis4/nhgis0004_csv   # data/shifts.json (American Shifts); after build_relig_cty, the data/h files and the Senate/governor files
python -X utf8 scripts/add_shifts_2026.py <dl>/dl_nhgis/nhgis0002_csv <dl>/relig_cty.json <dl>/acs .   # adds the 2026 midterms to data/shifts.json; run after build_shifts.py. <dl>/acs: Census ACS 2020-24 table files b04006, b03001, b05002 (.dat) and shells.txt; relig_cty.json needs only the 2000 and 2020 ARDA files
python -I scripts/build_primaries.py <dl>/dl_prim .   # data/primaries.json from the 1912-2024 primaries articles (wikitext via action=raw)
python -X utf8 scripts/add_county_primaries_2024.py <county source folder> .   # county votes for the 2024 Senate and governor primaries; after build_downballot_primaries.py; needs openpyxl and pymupdf
python -I -X utf8 scripts/build_primary_timelines.py <dl>/primaries .   # data/prim_time/*.json from two articles per race (action=render)
python -I scripts/build_connections.py <dl>/dl_pres2 <dl>/dl_conn . data/primaries.json   # data/connections.json: president/VP articles, cabinet lists and election articles; after build_primaries
python -I scripts/build_power.py Party_divisions_of_United_States_Congresses.wiki List_of_justices_of_the_Supreme_Court_of_the_United_States.wiki Political_party_strength_in_U.S._states.wiki .   # data/power.json (wikitext via action=raw; presidents.json first)
python -I -X utf8 scripts/build_represent.py <folder> .   # data/represent.json and represent_states.json: share of Americans by the party of their governor, senators and House member; the folder's contents are listed in the script; after build_power, build_cty and the 2026 Congress files
python -I -X utf8 scripts/build_legislatures.py <folder> .   # data/legislatures.json: share of Americans under each party's legislatures and trifectas; run after build_represent.py; needs openpyxl; the folder's files are listed at the top of the script
python -I -X utf8 scripts/build_ces.py <dl>/dl_ces/cumulative_2006-2025.dta .   # data/ces.json; before build_swing
python -I scripts/build_swing.py 2024 <dl>/dl_cps/vote04b_2024.xlsx <dl>/dl_acs/acsdt5y2024-c15002h.dat . <dl>/dl_cvap/County.csv   # data/swing.json
python -I scripts/build_swing.py 2020 <dl>/dl_cps/p20_585_table04b.xlsx <dl>/dl_acs/acsdt5y2024-c15002h.dat . <dl>/dl_cvap/x2020/County.csv   # data/swing_2020.json
python -I scripts/build_swing.py 2016 <dl>/dl_cps/p20_580_table04b.xlsx <dl>/dl_acs/acsdt5y2024-c15002h.dat . <dl>/dl_cvap/x2016/County.csv   # data/swing_2016.json
python -I scripts/build_islands.py <dl>/ne_10m_admin_0_countries.geojson <dl>/ne_10m_admin_1_states_provinces.geojson .   # data/studio/islands.json
# scripts/rdata.py reads the .Rdata file (no R needed); the AHCB zips have a few junk bytes, so unzip them with `unzip` (it recovers) rather than Python
python -I scripts/match_vtd.py <dl>/pres_rows.json <dl>/dl_tiger/vtd <dl>/dl_cousub/national_cousub2020.txt   # match rates only
```
