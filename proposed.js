"use strict";
// Shared by elections.html (Past Elections) and studio.html (Make Your Own): states that could have been.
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
  // states that grow by taking back land they once held or claimed
  {id: "greatertexas", grow: true, n: "Greater Texas", ab: "GT", yr: 1836, about: "The Republic of Texas claimed everything east of the Rio Grande, up to its source and north to Wyoming. Texas gave the claim up in the Compromise of 1850 for $10 million. Roughly drawn with whole counties.",
    parts: {Texas: "*", "New Mexico": {at: ([x, y]) => x > -106.4}, Oklahoma: ["Cimarron", "Texas", "Beaver"], Kansas: {at: ([x, y]) => x < -100 && y < 38},
      Colorado: {at: ([x, y]) => (x > -107 && x < -102 && y < 38.9) || (x > -106.9 && x < -105.9 && y >= 38.9)}, Wyoming: ["Carbon"]}},
  {id: "massmaine", grow: true, n: "Massachusetts and Maine", ab: "MM", yr: 1820, about: "Maine was part of Massachusetts until 1820, when it split off as a free state to balance Missouri. This puts them back together.",
    parts: {Massachusetts: "*", Maine: "*"}},
  {id: "ctreserve", grow: true, n: "Connecticut and the Western Reserve", ab: "CW", yr: 1800, about: "Connecticut kept a strip of northeast Ohio, the Western Reserve (Cleveland, Akron, Youngstown), until 1800. This gives it back.",
    parts: {Connecticut: "*", Ohio: ["Ashtabula", "Trumbull", "Mahoning", "Portage", "Summit", "Geauga", "Lake", "Cuyahoga", "Medina", "Lorain", "Huron", "Erie"]}},
  // a smaller country: these states are gone, and the same-size House is shared among the rest
  {id: "confederacy", remove: true, n: "Confederate victory", yr: 1861, about: "What if the South had won the Civil War? The 13 states on the Confederate flag (the 11 that seceded, plus Kentucky and Missouri, which it claimed) leave the Union.",
    parts: Object.fromEntries(["South Carolina", "Mississippi", "Florida", "Alabama", "Georgia", "Louisiana", "Texas", "Virginia", "Arkansas", "North Carolina", "Tennessee", "Kentucky", "Missouri"].map(s => [s, "*"]))},
  {id: "mexico", remove: true, n: "Mexico takes back the Mexican Cession", yr: 1848, about: "What if Mexico got back what it lost in the Mexican–American War (and the Gadsden Purchase)? California, Nevada, Utah, Arizona, New Mexico and parts of Colorado and Wyoming leave. Texas, annexed before the war, stays.",
    parts: {California: "*", Nevada: "*", Utah: "*", Arizona: "*", "New Mexico": "*", Colorado: {at: ([x, y]) => x < -105.8 || (y < 38.4 && x < -104)}, Wyoming: ["Sweetwater", "Uinta", "Lincoln", "Carbon"]}},
  {id: "colonies1783", bundle: ["c-va", "c-nc", "c-ga", "c-ma", "c-rest"], n: "The 13 states, 1783 borders", yr: 1783,
    about: "The country as the 1783 peace treaty left it, with each state's own land: Virginia still held Kentucky and West Virginia, North Carolina held Tennessee, Georgia ran to the Mississippi (above the 31st parallel), and Maine was part of Massachusetts. Vermont, an independent republic until 1791, and the western land that states gave to Congress for the Northwest Territory are left out."},
  {id: "c-va", sub: true, n: "Virginia (1783)", ab: "VA", parts: {Virginia: "*", "West Virginia": "*", Kentucky: "*"}},
  {id: "c-nc", sub: true, n: "North Carolina (1783)", ab: "NC", parts: {"North Carolina": "*", Tennessee: "*"}},
  {id: "c-ga", sub: true, n: "Georgia (1783)", ab: "GA", parts: {Georgia: "*", Alabama: {at: ([x, y]) => y >= 31.05}, Mississippi: {at: ([x, y]) => y >= 31.05}}},
  {id: "c-ma", sub: true, n: "Massachusetts (1783)", ab: "MA", parts: {Massachusetts: "*", Maine: "*"}},
  {id: "c-rest", sub: true, remove: true, n: "Outside the 1783 states", keep: ["New Hampshire", "Massachusetts", "Rhode Island", "Connecticut", "New York", "New Jersey", "Pennsylvania", "Delaware", "Maryland", "Virginia", "North Carolina", "South Carolina", "Georgia", "District of Columbia", "West Virginia", "Kentucky", "Tennessee", "Maine"]},
  {id: "colonies", remove: true, keep: ["New Hampshire", "Massachusetts", "Rhode Island", "Connecticut", "New York", "New Jersey", "Pennsylvania", "Delaware", "Maryland", "Virginia", "North Carolina", "South Carolina", "Georgia", "District of Columbia"],
    n: "Only the 13 states, today's borders", yr: 1776, about: "What if the country had never grown past the original 13 states? Every other state is gone (Maine, Vermont and West Virginia too), and the House is shared among the 13."}
];
const ALL_STATES = ["Alabama", "Alaska", "Arizona", "Arkansas", "California", "Colorado", "Connecticut", "Delaware", "Florida", "Georgia", "Hawaii", "Idaho", "Illinois", "Indiana", "Iowa", "Kansas", "Kentucky", "Louisiana", "Maine", "Maryland", "Massachusetts", "Michigan", "Minnesota", "Mississippi", "Missouri", "Montana", "Nebraska", "Nevada", "New Hampshire", "New Jersey", "New Mexico", "New York", "North Carolina", "North Dakota", "Ohio", "Oklahoma", "Oregon", "Pennsylvania", "Rhode Island", "South Carolina", "South Dakota", "Tennessee", "Texas", "Utah", "Vermont", "Virginia", "Washington", "West Virginia", "Wisconsin", "Wyoming", "District of Columbia"];
PROPOSED.forEach(p => { if (p.keep) p.parts = Object.fromEntries(ALL_STATES.filter(s => !p.keep.includes(s)).map(s => [s, "*"])); });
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
  const hasWV = !!def.keep || list.some(x => x.s === "West Virginia"), hasME = !!def.keep || list.some(x => x.s === "Maine");   // before 1863 and 1820 they were part of Virginia and Massachusetts
  return list.filter(x => {
    const w = def.parts[x.s] || (!hasWV && x.s === "Virginia" && def.parts["West Virginia"]) || (!hasME && x.s === "Massachusetts" && def.parts.Maine);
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
function censusFor(y) { return y >= 1912 && y < 1932 ? 1910 : Math.max(1790, Math.floor((y - 2) / 10) * 10); }   // 1788 uses the first census, 1790
