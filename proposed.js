"use strict";
// Shared by index.html (Past Elections) and studio.html (Make Your Own): states that could have been.
// County lists follow each proposal's usual description; most are approximate, with whole counties.
const PROPOSED = [   // county lists follow each proposal's usual description; most are approximate, with whole counties
  {id: "sequoyah", n: "Sequoyah", ab: "SQ", yr: 1905, about: "Proposed in 1905 for the Indian Territory, to be run by the Five Tribes. Congress refused and merged it into Oklahoma in 1907. Shown here as the counties of the old Indian Territory.",
    parts: {Oklahoma: ["Adair", "Atoka", "Bryan", "Carter", "Cherokee", "Choctaw", "Coal", "Craig", "Creek", "Delaware", "Haskell", "Hughes", "Jefferson", "Johnston", "Latimer", "Le Flore", "Love", "Marshall", "Mayes", "McCurtain", "McIntosh", "Murray", "Muskogee", "Nowata", "Okfuskee", "Okmulgee", "Ottawa", "Pittsburg", "Pontotoc", "Pushmataha", "Rogers", "Seminole", "Sequoyah", "Stephens", "Tulsa", "Wagoner", "Washington"]}},
  {id: "nickajack", n: "Nickajack", ab: "NK", yr: 1861, about: "Proposed in 1861 by Unionist hill counties of East Tennessee and north Alabama that did not want to secede. Neither state agreed.",
    parts: {Tennessee: ["Anderson", "Bledsoe", "Blount", "Bradley", "Campbell", "Carter", "Claiborne", "Cocke", "Cumberland", "Grainger", "Greene", "Hamblen", "Hamilton", "Hancock", "Hawkins", "Jefferson", "Johnson", "Knox", "Loudon", "Marion", "McMinn", "Meigs", "Monroe", "Morgan", "Polk", "Rhea", "Roane", "Scott", "Sequatchie", "Sevier", "Sullivan", "Unicoi", "Union", "Washington"],
      Alabama: ["Lauderdale", "Limestone", "Madison", "Jackson", "Colbert", "Franklin", "Lawrence", "Morgan", "Marshall", "DeKalb", "Winston", "Cullman", "Blount", "Etowah", "Cherokee"]}},
  {id: "deseret", n: "Deseret", ab: "DS", yr: 1849, about: "The Mormon settlers' 1849 proposal: all of Utah and Nevada and much of the land around them, down to San Diego. Congress made Utah Territory instead. Roughly drawn with whole counties.",
    parts: {Utah: "*", Nevada: "*", Arizona: ["Apache", "Coconino", "Gila", "Graham", "Greenlee", "La Paz", "Maricopa", "Mohave", "Navajo", "Pinal", "Yavapai", "Yuma"],
      California: ["Imperial", "Inyo", "Mono", "Riverside", "San Bernardino", "San Diego"], Idaho: ["Bear Lake", "Cassia", "Franklin", "Oneida", "Owyhee", "Twin Falls"],
      Wyoming: ["Lincoln", "Sweetwater", "Uinta"], Colorado: ["Delta", "Dolores", "Garfield", "La Plata", "Mesa", "Moffat", "Montezuma", "Montrose", "Ouray", "Rio Blanco", "San Juan", "San Miguel"],
      Oregon: ["Harney", "Malheur"], "New Mexico": ["San Juan", "McKinley"]}},
  {id: "franklin", n: "Franklin", ab: "FK", yr: 1784, about: "East Tennessee counties broke away from North Carolina in 1784 and ran their own government for four years. Congress never admitted it.",
    parts: {Tennessee: ["Blount", "Carter", "Cocke", "Greene", "Hamblen", "Hawkins", "Jefferson", "Johnson", "Knox", "Sevier", "Sullivan", "Unicoi", "Washington"]}},
  {id: "jefferson", n: "Jefferson", ab: "JF", yr: 1941, about: "In 1941 southern Oregon and northern California counties declared the State of Jefferson, in protest over bad roads. The movement ended after Pearl Harbor and came back in the 2010s.",
    parts: {Oregon: ["Curry", "Josephine", "Jackson", "Klamath"], California: ["Del Norte", "Siskiyou", "Modoc", "Trinity", "Lassen"]}},
  {id: "superior", n: "Superior", ab: "SU", yr: 1858, about: "Michigan's Upper Peninsula, proposed as its own state many times since 1858.",
    parts: {Michigan: ["Alger", "Baraga", "Chippewa", "Delta", "Dickinson", "Gogebic", "Houghton", "Iron", "Keweenaw", "Luce", "Mackinac", "Marquette", "Menominee", "Ontonagon", "Schoolcraft"]}},
  {id: "absaroka", n: "Absaroka", ab: "AB", yr: 1939, about: "A 1939 movement around Sheridan, Wyoming, for a state of northeast Wyoming, southeast Montana and western South Dakota. Roughly drawn.",
    parts: {Wyoming: ["Campbell", "Crook", "Johnson", "Sheridan", "Weston"], Montana: ["Big Horn", "Carter", "Custer", "Fallon", "Powder River", "Prairie", "Rosebud", "Treasure", "Wibaux"],
      "South Dakota": ["Bennett", "Butte", "Corson", "Custer", "Dewey", "Fall River", "Haakon", "Harding", "Jackson", "Jones", "Lawrence", "Lyman", "Meade", "Mellette", "Oglala Lakota", "Shannon", "Pennington", "Perkins", "Stanley", "Todd", "Ziebach"]}},
  {id: "lincoln", n: "Lincoln", ab: "LN", yr: 1864, about: "Eastern Washington and the Idaho panhandle, proposed again and again from the 1860s to the 2000s.",
    parts: {Washington: ["Adams", "Asotin", "Benton", "Chelan", "Columbia", "Douglas", "Ferry", "Franklin", "Garfield", "Grant", "Kittitas", "Klickitat", "Lincoln", "Okanogan", "Pend Oreille", "Spokane", "Stevens", "Walla Walla", "Whitman", "Yakima"],
      Idaho: ["Benewah", "Bonner", "Boundary", "Clearwater", "Idaho", "Kootenai", "Latah", "Lewis", "Nez Perce", "Shoshone"]}},
  {id: "nyc", n: "New York City", ab: "NYC", yr: 1969, about: "Norman Mailer ran for mayor in 1969 on making the five boroughs the 51st state.",
    parts: {"New York": ["New York", "Kings", "Queens", "Bronx", "Richmond"]}},
  {id: "longisland", n: "Long Island", ab: "LI", yr: 2008, about: "In 2008 the Suffolk County comptroller proposed that Nassau and Suffolk counties leave New York, over state taxes.",
    parts: {"New York": ["Nassau", "Suffolk"]}},
  {id: "baja", n: "Baja Arizona", ab: "BA", yr: 2011, about: "A 2011 petition drive in Tucson for southern Arizona to split off after the state's immigration law.",
    parts: {Arizona: ["Pima", "Santa Cruz", "Cochise"]}},
  {id: "westflorida", n: "West Florida", ab: "WF", yr: 1810, about: "In 1810 settlers around Baton Rouge declared the Republic of West Florida, on the old Spanish Gulf Coast between the Mississippi and the Apalachicola. The U.S. took it within weeks and split it among Louisiana, Mississippi, Alabama and Florida.",
    parts: {Louisiana: ["East Baton Rouge", "East Feliciana", "West Feliciana", "St. Helena", "Livingston", "Tangipahoa", "Washington", "St. Tammany"], Mississippi: ["Hancock", "Harrison", "Jackson", "Pearl River", "Stone", "George"],
      Alabama: ["Mobile", "Baldwin"], Florida: ["Escambia", "Santa Rosa", "Okaloosa", "Walton", "Holmes", "Washington", "Bay", "Jackson", "Calhoun", "Gulf", "Liberty"]}},
  {id: "westsylvania", n: "Westsylvania", ab: "WS", yr: 1776, about: "Settlers west of the Alleghenies petitioned Congress in 1776 for a 14th state around Pittsburgh. Pennsylvania and Virginia made it treason to support it. Roughly drawn.",
    parts: {Pennsylvania: ["Allegheny", "Armstrong", "Beaver", "Bedford", "Butler", "Cambria", "Fayette", "Greene", "Indiana", "Lawrence", "Somerset", "Washington", "Westmoreland"],
      "West Virginia": ["Barbour", "Brooke", "Doddridge", "Hancock", "Harrison", "Lewis", "Marion", "Marshall", "Monongalia", "Ohio", "Preston", "Randolph", "Taylor", "Tucker", "Tyler", "Upshur", "Wetzel"],
      Maryland: ["Garrett", "Allegany"]}},
  {id: "dakota", n: "Dakota", ab: "DK", yr: 1889, merge: true, about: "Dakota Territory was split in two when it was admitted in 1889, partly so Republicans would get four senators instead of two. This joins North and South Dakota back into one state.",
    parts: {"North Dakota": "*", "South Dakota": "*"}},
  {id: "cascadia", n: "Cascadia", ab: "CS", yr: 1970, merge: true, about: "The Cascadia movement wants the Pacific Northwest as one country (with British Columbia). Here the U.S. part, Washington and Oregon, becomes one state.",
    parts: {Washington: "*", Oregon: "*"}},
  // Texas's 1845 annexation terms let it divide itself into as many as five states. One way to cut it, by county:
  {id: "tx-west", group: "texas5", n: "West Texas", ab: "WT", yr: 1845, about: "One of five states that Texas's 1845 annexation terms allow: El Paso, the Big Bend and the Permian Basin. The lines are one possible split, by county.",
    parts: {Texas: {at: ([x, y]) => x < -101 && y < 33}}},
  {id: "tx-north", group: "texas5", n: "North Texas", ab: "NT", yr: 1845, about: "One of five states that Texas's 1845 annexation terms allow: the Panhandle, Dallas–Fort Worth and the Red River. The lines are one possible split, by county.",
    parts: {Texas: {at: ([x, y]) => y >= 33 || (y >= 32 && x >= -99.5 && x < -96)}}},
  {id: "tx-east", group: "texas5", n: "East Texas", ab: "ET", yr: 1845, about: "One of five states that Texas's 1845 annexation terms allow: the Piney Woods, from Tyler to Beaumont. The lines are one possible split, by county.",
    parts: {Texas: {at: ([x, y]) => x >= -96 && y >= 29.9 && y < 33}}},
  {id: "tx-south", group: "texas5", n: "South Texas", ab: "ST", yr: 1845, about: "One of five states that Texas's 1845 annexation terms allow: the Rio Grande Valley, Laredo and Corpus Christi. The lines are one possible split, by county.",
    parts: {Texas: {at: ([x, y]) => y < 28.6}}}
];
// Places with no presidential vote. Census populations (U.S. Census Bureau); Cuba and Baja California from their own
// censuses (ONEI, INEGI) and only roughly for early years.
const ISLANDS = [
  {id: "PR", n: "Puerto Rico", ab: "PR", from: 1900, pop: {1890: 953243, 1900: 953243},
    about: "A U.S. territory since 1898. Its voters have backed statehood in several referendums, but Congress has not acted."},
  {id: "GU", n: "Guam", ab: "GU", from: 1900, about: "A U.S. territory since 1898. Guam holds a straw poll for president, but it does not count."},
  {id: "VI", n: "U.S. Virgin Islands", ab: "VI", from: 1920, about: "Bought from Denmark in 1917."},
  {id: "AS", n: "American Samoa", ab: "AS", from: 1900, about: "A U.S. territory since 1900."},
  {id: "MP", n: "Northern Mariana Islands", ab: "MP", from: 1980, about: "A U.S. commonwealth since 1978."},
  {id: "CU", n: "Cuba", ab: "CU", from: 1852, annex: true, pop: {1850: 1300000, 1860: 1400000, 1870: 1400000, 1880: 1500000, 1890: 1600000, 1900: 1572797, 1910: 2048980, 1920: 2889004, 1930: 3962344, 1940: 4778583, 1950: 5829029, 1960: 7000000, 1970: 8569121, 1980: 9723605, 1990: 10600000, 2000: 11177743, 2010: 11167325, 2020: 11167325},
    about: "Never a U.S. territory, but slave-state politicians tried to buy or take it in the 1850s (the Ostend Manifesto), and the U.S. occupied it 1898–1902 and 1906–09. What if it had been annexed?"},
  {id: "BC", n: "Baja California", ab: "BJ", from: 1852, annex: true, pop: {1850: 8000, 1900: 7583, 1910: 9760, 1920: 23537, 1930: 48327, 1940: 78907, 1950: 226965, 1960: 520165, 1970: 870421, 1980: 1177886, 1990: 1660855, 2000: 2487367, 2010: 3155070, 2020: 3769020},
    about: "The northern half of Mexico's Baja California peninsula. The U.S. asked for it in the 1848 treaty that ended the Mexican War, and William Walker briefly claimed it in 1853. What if it had been annexed?"}
];

const normC = s => String(s).toLowerCase().replace(/\b(county|parish|census area|borough|city and borough|municipality)\b/g, "").replace(/\bsaint\b/g, "st").replace(/[^a-z]/g, "");
// counties of a proposal, from a list of {s: state, n: county name, g: topojson geometry} in topology `topo`
function proposalCounties(def, list, topo) {
  return list.filter(x => {
    const w = def.parts[x.s] || (x.s === "Virginia" && def.parts["West Virginia"]) || (x.s === "Massachusetts" && def.parts.Maine);   // before 1863 and 1820
    if (!w) return false;
    if (w === "*") return true;
    if (Array.isArray(w)) return w.some(n => normC(n) === normC(x.n));
    if (w.at) { if (!x.cen) x.cen = d3.geoCentroid(x.feat || topojson.feature(topo, x.g)); return w.at(x.cen); }
    return false;
  });
}
// Huntington-Hill (the House's method since 1941, as the Census Bureau computes it): every state gets one seat, then each
// next seat goes to the highest priority value, population / sqrt(n (n + 1)).
function huntingtonHill(pops, house) {
  const names = Object.keys(pops).filter(n => pops[n] > 0), seats = Object.fromEntries(names.map(n => [n, 1]));
  for (let k = names.length; k < house; k++) {
    let best = null, bp = -1;
    for (const n of names) { const p = pops[n] / Math.sqrt(seats[n] * (seats[n] + 1)); if (p > bp) { bp = p; best = n; } }
    if (!best) break; seats[best]++;
  }
  return seats;
}
function censusFor(y) { return y >= 1912 && y < 1932 ? 1910 : Math.floor((y - 2) / 10) * 10; }
