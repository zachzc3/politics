"""Build all-elections records (President + Senate + Governor + House) for records.html.

Outputs data/records_all.json:
  - lifetime_votes: top candidates by total lifetime votes across all offices (and non-pres)
  - lifetime_pct: top candidates by aggregate lifetime vote share (with total_runs, contested_runs, etc.)
  - closest: closest elections by percentage margin across Pres, Sen, Gov, House
  - single_votes: biggest single-election vote totals across offices
  - most_wins: most career wins / runs across all offices
  - most_lost_votes: most lifetime votes without winning any tracked race
  - state_top: for all 50 states + DC, top 5 most popular people by total votes cast IN that state
    (both "all" including President and "local" for Gov + Sen + House only)

Usage:
  python scripts/build_records_all.py <site_dir>
"""
import collections
import glob
import json
import os
import re
import sys
import unicodedata

SITE = sys.argv[1] if len(sys.argv) > 1 else "."
J = lambda *p: json.load(open(os.path.join(SITE, *p), encoding="utf-8"))

STATES = {
    "AL": "Alabama", "AK": "Alaska", "AZ": "Arizona", "AR": "Arkansas", "CA": "California",
    "CO": "Colorado", "CT": "Connecticut", "DE": "Delaware", "DC": "District of Columbia",
    "FL": "Florida", "GA": "Georgia", "HI": "Hawaii", "ID": "Idaho", "IL": "Illinois",
    "IN": "Indiana", "IA": "Iowa", "KS": "Kansas", "KY": "Kentucky", "LA": "Louisiana",
    "ME": "Maine", "MD": "Maryland", "MA": "Massachusetts", "MI": "Michigan", "MN": "Minnesota",
    "MS": "Mississippi", "MO": "Missouri", "MT": "Montana", "NE": "Nebraska", "NV": "Nevada",
    "NH": "New Hampshire", "NJ": "New Jersey", "NM": "New Mexico", "NY": "New York",
    "NC": "North Carolina", "ND": "North Dakota", "OH": "Ohio", "OK": "Oklahoma", "OR": "Oregon",
    "PA": "Pennsylvania", "RI": "Rhode Island", "SC": "South Carolina", "SD": "South Dakota",
    "TN": "Tennessee", "TX": "Texas", "UT": "Utah", "VT": "Vermont", "VA": "Virginia",
    "WA": "Washington", "WV": "West Virginia", "WI": "Wisconsin", "WY": "Wyoming",
}
NAME_TO_PO = {v: k for k, v in STATES.items()}

# Canonical Presidential & multi-office person aliases
PRES_ALIAS = {
    "Barack H. Obama": "Barack Obama",
    "Franklin Delano Roosevelt": "Franklin D. Roosevelt",
    "George H.W. Bush": "George H. W. Bush",
    "George Herbert Walker Bush": "George H. W. Bush",
    "Richard M. Nixon": "Richard Nixon",
    "Richard Milhous Nixon": "Richard Nixon",
    "Hillary Rodham Clinton": "Hillary Clinton",
    "George S. McGovern": "George McGovern",
    "John F. Kerry": "John Kerry",
    "John Forbes Kerry": "John Kerry",
    "Hubert H. Humphrey": "Hubert Humphrey",
    "Hubert H. Humphrey Jr.": "Hubert Humphrey",
    "Adlai Stevenson II": "Adlai Stevenson II",
    "Adlai E. Stevenson II": "Adlai Stevenson II",
    "Adlai E. Stevenson": "Adlai Stevenson II",
    "Donald J. Trump": "Donald Trump",
    "Joseph R. Biden": "Joe Biden",
    "Joseph R. Biden Jr.": "Joe Biden",
    "Joseph Robinette Biden Jr.": "Joe Biden",
    "Kamala D. Harris": "Kamala Harris",
    "William J. Clinton": "Bill Clinton",
    "William Jefferson Clinton": "Bill Clinton",
    "James Earl Carter": "Jimmy Carter",
    "James E. Carter": "Jimmy Carter",
    "Lyndon Baines Johnson": "Lyndon B. Johnson",
    "John Fitzgerald Kennedy": "John F. Kennedy",
    "John McCain III": "John McCain",
    "John S. McCain": "John McCain",
    "John Sidney McCain III": "John McCain",
    "W. Mitt Romney": "Mitt Romney",
    "Willard Mitt Romney": "Mitt Romney",
    "Robert J. Dole": "Bob Dole",
    "Robert Joseph Dole": "Bob Dole",
    "Albert Gore Jr.": "Al Gore",
    "Albert A. Gore Jr.": "Al Gore",
    "Walter F. Mondale": "Walter Mondale",
    "Michael S. Dukakis": "Michael Dukakis",
    "Gerald R. Ford": "Gerald Ford",
    "Barry M. Goldwater": "Barry Goldwater",
    "Thomas E. Dewey": "Thomas E. Dewey",
    "Alfred M. Landon": "Alf Landon",
    "Charles E. Hughes": "Charles Evans Hughes",
    "William H. Taft": "William Howard Taft",
    "William J. Bryan": "William Jennings Bryan",
    "Dwight D. Eisenhower": "Dwight D. Eisenhower",
    "Ronald W. Reagan": "Ronald Reagan",
    "George C. Wallace": "George Wallace",
    "J. Strom Thurmond": "Strom Thurmond",
    "Robert M. La Follette Sr.": "Robert M. La Follette",
}

# Famous nickname -> formal or canonical cross-office politician mappings (state-scoped or national)
FAMOUS_MAP = {
    # (normalized_key, state_or_ANY) -> Canonical Name
    ("bernard", "sanders", ""): "Bernie Sanders",
    ("bernie", "sanders", ""): "Bernie Sanders",
    ("charles", "schumer", ""): "Chuck Schumer",
    ("chuck", "schumer", ""): "Chuck Schumer",
    ("edward", "kennedy", ""): "Ted Kennedy",
    ("ted", "kennedy", ""): "Ted Kennedy",
    ("charles", "grassley", ""): "Chuck Grassley",
    ("chuck", "grassley", ""): "Chuck Grassley",
    ("richard", "durbin", ""): "Dick Durbin",
    ("dick", "durbin", ""): "Dick Durbin",
    ("robert", "byrd", ""): "Robert C. Byrd",
    ("daniel", "inouye", ""): "Daniel Inouye",
    ("ernest", "hollings", ""): "Fritz Hollings",
    ("fritz", "hollings", ""): "Fritz Hollings",
    ("addison", "mcconnell", ""): "Mitch McConnell",
    ("mitch", "mcconnell", ""): "Mitch McConnell",
    ("rafael", "cruz", ""): "Ted Cruz",
    ("ted", "cruz", ""): "Ted Cruz",
    ("christopher", "dodd", ""): "Chris Dodd",
    ("chris", "dodd", ""): "Chris Dodd",
    ("christopher", "murphy", ""): "Chris Murphy",
    ("chris", "murphy", ""): "Chris Murphy",
    ("christopher", "coons", ""): "Chris Coons",
    ("chris", "coons", ""): "Chris Coons",
    ("joseph", "lieberman", ""): "Joe Lieberman",
    ("joe", "lieberman", ""): "Joe Lieberman",
    ("robert", "menendez", ""): "Bob Menendez",
    ("bob", "menendez", ""): "Bob Menendez",
    ("robert", "graham", ""): "Bob Graham",
    ("bob", "graham", ""): "Bob Graham",
    ("william", "nelson", ""): "Bill Nelson",
    ("bill", "nelson", ""): "Bill Nelson",
    ("thomas", "carper", ""): "Tom Carper",
    ("tom", "carper", ""): "Tom Carper",
    ("timothy", "kaine", ""): "Tim Kaine",
    ("tim", "kaine", ""): "Tim Kaine",
    ("benjamin", "cardin", ""): "Ben Cardin",
    ("ben", "cardin", ""): "Ben Cardin",
    ("robert", "portman", ""): "Rob Portman",
    ("rob", "portman", ""): "Rob Portman",
    ("michael", "dewine", ""): "Mike DeWine",
    ("mike", "dewine", ""): "Mike DeWine",
    ("richard", "blumenthal", ""): "Richard Blumenthal",
    ("james", "hunt", "jr"): "Jim Hunt",
    ("jim", "hunt", "jr"): "Jim Hunt",
    ("james", "hunt", ""): "Jim Hunt",
    ("jim", "hunt", ""): "Jim Hunt",
    ("terry", "branstad", ""): "Terry Branstad",
    ("edmund", "brown", "jr"): "Jerry Brown",
    ("jerry", "brown", ""): "Jerry Brown",
    ("edmund", "brown", ""): "Pat Brown",
    ("pat", "brown", ""): "Pat Brown",
    ("thomas", "daschle", ""): "Tom Daschle",
    ("tom", "daschle", ""): "Tom Daschle",
    ("thomas", "harkin", ""): "Tom Harkin",
    ("tom", "harkin", ""): "Tom Harkin",
    ("christopher", "bond", ""): "Kit Bond",
    ("kit", "bond", ""): "Kit Bond",
    ("michael", "crapo", ""): "Mike Crapo",
    ("mike", "crapo", ""): "Mike Crapo",
    ("james", "risch", ""): "Jim Risch",
    ("jim", "risch", ""): "Jim Risch",
    ("james", "inhofe", ""): "Jim Inhofe",
    ("jim", "inhofe", ""): "Jim Inhofe",
    ("donald", "nickles", ""): "Don Nickles",
    ("don", "nickles", ""): "Don Nickles",
    ("richard", "shelby", ""): "Richard Shelby",
    ("jefferson", "sessions", ""): "Jeff Sessions",
    ("jeff", "sessions", ""): "Jeff Sessions",
    ("william", "cohen", ""): "William Cohen",
    ("joseph", "manchin", ""): "Joe Manchin",
    ("joe", "manchin", ""): "Joe Manchin",
    ("angus", "king", "jr"): "Angus King",
    ("angus", "king", ""): "Angus King",
    ("donald", "young", ""): "Don Young",
    ("don", "young", ""): "Don Young",
    ("edward", "markey", ""): "Ed Markey",
    ("ed", "markey", ""): "Ed Markey",
    ("ronald", "wyden", ""): "Ron Wyden",
    ("ron", "wyden", ""): "Ron Wyden",
    ("peter", "defazio", ""): "Peter DeFazio",
    ("david", "obey", ""): "Dave Obey",
    ("dave", "obey", ""): "Dave Obey",
    ("james", "sensenbrenner", "jr"): "Jim Sensenbrenner",
    ("jim", "sensenbrenner", ""): "Jim Sensenbrenner",
    ("f", "sensenbrenner", "jr"): "Jim Sensenbrenner",
    ("harold", "rogers", ""): "Hal Rogers",
    ("hal", "rogers", ""): "Hal Rogers",
    ("christopher", "smith", ""): "Chris Smith",
    ("chris", "smith", ""): "Chris Smith",
    ("richard", "neal", ""): "Richard Neal",
    ("steny", "hoyer", ""): "Steny Hoyer",
    ("james", "clyburn", ""): "Jim Clyburn",
    ("jim", "clyburn", ""): "Jim Clyburn",
    ("charles", "rangel", ""): "Charles Rangel",
    ("john", "dingell", "jr"): "John Dingell",
    ("john", "dingell", ""): "John Dingell",
    ("john", "conyers", "jr"): "John Conyers",
    ("john", "conyers", ""): "John Conyers",
    ("nancy", "pelosi", ""): "Nancy Pelosi",
    ("maxine", "waters", ""): "Maxine Waters",
    ("barbara", "boxer", ""): "Barbara Boxer",
    ("dianne", "feinstein", ""): "Dianne Feinstein",
    ("adam", "schiff", ""): "Adam Schiff",
    ("alex", "padilla", ""): "Alex Padilla",
    ("gavin", "newsom", ""): "Gavin Newsom",
    ("arnold", "schwarzenegger", ""): "Arnold Schwarzenegger",
    ("george", "pataki", ""): "George Pataki",
    ("mario", "cuomo", ""): "Mario Cuomo",
    ("andrew", "cuomo", ""): "Andrew Cuomo",
    ("nelson", "rockefeller", ""): "Nelson Rockefeller",
    ("daniel", "moynihan", ""): "Daniel Patrick Moynihan",
    ("alfonse", "damato", ""): "Alfonse D'Amato",
    ("robert", "casey", "jr"): "Bob Casey Jr.",
    ("bob", "casey", "jr"): "Bob Casey Jr.",
    ("robert", "casey", ""): "Bob Casey Sr.",
    ("bob", "casey", ""): "Bob Casey Sr.",
    ("william", "clinton", ""): "Bill Clinton",
    ("bill", "clinton", ""): "Bill Clinton",
    ("richard", "perry", ""): "Rick Perry",
    ("rick", "perry", ""): "Rick Perry",
    ("gregory", "abbott", ""): "Greg Abbott",
    ("greg", "abbott", ""): "Greg Abbott",
    ("ronald", "desantis", ""): "Ron DeSantis",
    ("ron", "desantis", ""): "Ron DeSantis",
    ("richard", "scott", ""): "Rick Scott",
    ("rick", "scott", ""): "Rick Scott",
    ("john", "bush", ""): "Jeb Bush",
    ("jeb", "bush", ""): "Jeb Bush",
    ("james", "thompson", ""): "Jim Thompson",
    ("james", "edgar", ""): "Jim Edgar",
    ("jim", "edgar", ""): "Jim Edgar",
    ("jay", "pritzker", ""): "J. B. Pritzker",
    ("j", "pritzker", ""): "J. B. Pritzker",
    ("thomas", "ridge", ""): "Tom Ridge",
    ("tom", "ridge", ""): "Tom Ridge",
    ("edward", "rendell", ""): "Ed Rendell",
    ("ed", "rendell", ""): "Ed Rendell",
    ("thomas", "wolf", ""): "Tom Wolf",
    ("tom", "wolf", ""): "Tom Wolf",
    ("joshua", "shapiro", ""): "Josh Shapiro",
    ("josh", "shapiro", ""): "Josh Shapiro",
    ("gretchen", "whitmer", ""): "Gretchen Whitmer",
    ("jennifer", "granholm", ""): "Jennifer Granholm",
    ("richard", "snyder", ""): "Rick Snyder",
    ("rick", "snyder", ""): "Rick Snyder",
    ("john", "engler", ""): "John Engler",
    ("william", "milliken", ""): "William Milliken",
    ("scott", "walker", ""): "Scott Walker",
    ("thomas", "thompson", ""): "Tommy Thompson",
    ("tommy", "thompson", ""): "Tommy Thompson",
    ("anthony", "evers", ""): "Tony Evers",
    ("tony", "evers", ""): "Tony Evers",
    ("russell", "feingold", ""): "Russ Feingold",
    ("russ", "feingold", ""): "Russ Feingold",
    ("herbert", "kohl", ""): "Herb Kohl",
    ("herb", "kohl", ""): "Herb Kohl",
    ("ronald", "johnson", ""): "Ron Johnson",
    ("ron", "johnson", ""): "Ron Johnson",
    ("timothy", "walz", ""): "Tim Walz",
    ("tim", "walz", ""): "Tim Walz",
    ("mark", "dayton", ""): "Mark Dayton",
    ("timothy", "pawlenty", ""): "Tim Pawlenty",
    ("tim", "pawlenty", ""): "Tim Pawlenty",
    ("jesse", "ventura", ""): "Jesse Ventura",
    ("rudy", "perpich", ""): "Rudy Perpich",
    ("rudolph", "perpich", ""): "Rudy Perpich",
    ("robert", "taft", "jr"): "Robert Taft Jr.",
    ("robert", "taft", ""): "Robert A. Taft",
    ("james", "rhodes", ""): "Jim Rhodes",
    ("jim", "rhodes", ""): "Jim Rhodes",
    ("george", "voinovich", ""): "George Voinovich",
    ("john", "kasich", ""): "John Kasich",
    ("frank", "lausche", ""): "Frank Lausche",
    ("richard", "lugar", ""): "Richard Lugar",
    ("evan", "bayh", ""): "Evan Bayh",
    ("birch", "bayh", ""): "Birch Bayh",
    ("mitchell", "daniels", ""): "Mitch Daniels",
    ("mitch", "daniels", ""): "Mitch Daniels",
    ("michael", "pence", ""): "Mike Pence",
    ("mike", "pence", ""): "Mike Pence",
    ("michael", "braun", ""): "Mike Braun",
    ("mike", "braun", ""): "Mike Braun",
    ("philip", "gramm", ""): "Phil Gramm",
    ("phil", "gramm", ""): "Phil Gramm",
    ("william", "clements", ""): "Bill Clements",
    ("bill", "clements", ""): "Bill Clements",
    ("ann", "richards", ""): "Ann Richards",
    ("dolph", "briscoe", ""): "Dolph Briscoe",
    ("allan", "shivers", ""): "Allan Shivers",
    ("john", "connally", ""): "John Connally",
    ("lloyd", "bentsen", ""): "Lloyd Bentsen",
    ("john", "cornyn", ""): "John Cornyn",
    ("kay", "hutchison", ""): "Kay Bailey Hutchison",
    ("ralph", "yarborough", ""): "Ralph Yarborough",
    ("john", "tower", ""): "John Tower",
    ("sam", "nunn", ""): "Sam Nunn",
    ("zell", "miller", ""): "Zell Miller",
    ("brian", "kemp", ""): "Brian Kemp",
    ("nathan", "deal", ""): "Nathan Deal",
    ("sonny", "perdue", ""): "Sonny Perdue",
    ("george", "perdue", ""): "Sonny Perdue",
    ("raphael", "warnock", ""): "Raphael Warnock",
    ("jon", "ossoff", ""): "Jon Ossoff",
    ("thomas", "ossoff", ""): "Jon Ossoff",
    ("herman", "talmadge", ""): "Herman Talmadge",
    ("richard", "russell", "jr"): "Richard Russell Jr.",
    ("walter", "george", ""): "Walter F. George",
    ("roy", "cooper", ""): "Roy Cooper",
    ("josh", "stein", ""): "Josh Stein",
    ("patrick", "mccrory", ""): "Pat McCrory",
    ("pat", "mccrory", ""): "Pat McCrory",
    ("terry", "sanford", ""): "Terry Sanford",
    ("jesse", "helms", ""): "Jesse Helms",
    ("thom", "tillis", ""): "Thom Tillis",
    ("thomas", "tillis", ""): "Thom Tillis",
    ("william", "haslam", ""): "Bill Haslam",
    ("bill", "haslam", ""): "Bill Haslam",
    ("william", "lee", ""): "Bill Lee",
    ("bill", "lee", ""): "Bill Lee",
    ("philip", "bredesen", ""): "Phil Bredesen",
    ("phil", "bredesen", ""): "Phil Bredesen",
    ("lamar", "alexander", ""): "Lamar Alexander",
    ("william", "frist", ""): "Bill Frist",
    ("bill", "frist", ""): "Bill Frist",
    ("howard", "baker", "jr"): "Howard Baker",
    ("howard", "baker", ""): "Howard Baker",
    ("albert", "gore", "sr"): "Albert Gore Sr.",
    ("albert", "gore", "jr"): "Al Gore",
    ("al", "gore", ""): "Al Gore",
    ("james", "sasser", ""): "Jim Sasser",
    ("jim", "sasser", ""): "Jim Sasser",
    ("marsha", "blackburn", ""): "Marsha Blackburn",
    ("bob", "corker", ""): "Bob Corker",
    ("robert", "corker", ""): "Bob Corker",
    ("andy", "beshear", ""): "Andy Beshear",
    ("andrew", "beshear", ""): "Andy Beshear",
    ("steven", "beshear", ""): "Steve Beshear",
    ("steve", "beshear", ""): "Steve Beshear",
    ("wendell", "ford", ""): "Wendell Ford",
    ("randal", "paul", ""): "Rand Paul",
    ("rand", "paul", ""): "Rand Paul",
    ("ronald", "paul", ""): "Ron Paul",
    ("ron", "paul", ""): "Ron Paul",
    ("john", "bel", ""): "John Bel Edwards",
    ("edwin", "edwards", ""): "Edwin Edwards",
    ("bobby", "jindal", ""): "Bobby Jindal",
    ("piyush", "jindal", ""): "Bobby Jindal",
    ("russell", "long", ""): "Russell B. Long",
    ("john", "breaux", ""): "John Breaux",
    ("mary", "landrieu", ""): "Mary Landrieu",
    ("william", "cassidy", ""): "Bill Cassidy",
    ("bill", "cassidy", ""): "Bill Cassidy",
    ("james", "foster", "jr"): "Mike Foster",
    ("mike", "foster", ""): "Mike Foster",
    ("michael", "huckabee", ""): "Mike Huckabee",
    ("mike", "huckabee", ""): "Mike Huckabee",
    ("dale", "bumpers", ""): "Dale Bumpers",
    ("david", "pryor", ""): "David Pryor",
    ("mark", "pryor", ""): "Mark Pryor",
    ("john", "boozman", ""): "John Boozman",
    ("thomas", "cotton", ""): "Tom Cotton",
    ("tom", "cotton", ""): "Tom Cotton",
    ("asa", "hutchinson", ""): "Asa Hutchinson",
    ("sarah", "sanders", ""): "Sarah Huckabee Sanders",
    ("blanche", "lincoln", ""): "Blanche Lincoln",
    ("orval", "faubus", ""): "Orval Faubus",
    ("j", "fulbright", ""): "J. William Fulbright",
    ("william", "fulbright", ""): "J. William Fulbright",
    ("john", "mcclellan", ""): "John L. McClellan",
    ("michael", "beebe", ""): "Mike Beebe",
    ("mike", "beebe", ""): "Mike Beebe",
    ("jay", "inslee", ""): "Jay Inslee",
    ("christine", "gregoire", ""): "Christine Gregoire",
    ("gary", "locke", ""): "Gary Locke",
    ("daniel", "evans", ""): "Daniel J. Evans",
    ("dan", "evans", ""): "Daniel J. Evans",
    ("warren", "magnuson", ""): "Warren Magnuson",
    ("henry", "jackson", ""): "Henry M. Jackson",
    ("patty", "murray", ""): "Patty Murray",
    ("maria", "cantwell", ""): "Maria Cantwell",
    ("slade", "gorton", ""): "Slade Gorton",
    ("john", "kitzhaber", ""): "John Kitzhaber",
    ("kate", "brown", ""): "Kate Brown",
    ("mark", "hatfield", ""): "Mark Hatfield",
    ("robert", "packwood", ""): "Bob Packwood",
    ("bob", "packwood", ""): "Bob Packwood",
    ("jeffrey", "merkley", ""): "Jeff Merkley",
    ("jeff", "merkley", ""): "Jeff Merkley",
    ("jared", "polis", ""): "Jared Polis",
    ("john", "hickenlooper", ""): "John Hickenlooper",
    ("michael", "bennet", ""): "Michael Bennet",
    ("richard", "lamm", ""): "Richard Lamm",
    ("roy", "romer", ""): "Roy Romer",
    ("william", "owens", ""): "Bill Owens",
    ("bill", "owens", ""): "Bill Owens",
    ("gary", "hart", ""): "Gary Hart",
    ("wayne", "allard", ""): "Wayne Allard",
    ("ben", "campbell", ""): "Ben Nighthorse Campbell",
    ("orrin", "hatch", ""): "Orrin Hatch",
    ("robert", "bennett", ""): "Bob Bennett",
    ("bob", "bennett", ""): "Bob Bennett",
    ("michael", "leavitt", ""): "Mike Leavitt",
    ("mike", "leavitt", ""): "Mike Leavitt",
    ("gary", "herbert", ""): "Gary Herbert",
    ("spencer", "cox", ""): "Spencer Cox",
    ("michael", "lee", ""): "Mike Lee",
    ("mike", "lee", ""): "Mike Lee",
    ("harry", "reid", ""): "Harry Reid",
    ("catherine", "masto", ""): "Catherine Cortez Masto",
    ("jacky", "rosen", ""): "Jacky Rosen",
    ("jaclyn", "rosen", ""): "Jacky Rosen",
    ("brian", "sandoval", ""): "Brian Sandoval",
    ("kenny", "guinn", ""): "Kenny Guinn",
    ("robert", "miller", ""): "Bob Miller",
    ("bob", "miller", ""): "Bob Miller",
    ("richard", "bryan", ""): "Richard Bryan",
    ("paul", "laxalt", ""): "Paul Laxalt",
    ("howard", "cannon", ""): "Howard Cannon",
    ("janet", "napolitano", ""): "Janet Napolitano",
    ("janice", "brewer", ""): "Jan Brewer",
    ("jan", "brewer", ""): "Jan Brewer",
    ("douglas", "ducey", ""): "Doug Ducey",
    ("doug", "ducey", ""): "Doug Ducey",
    ("katie", "hobbs", ""): "Katie Hobbs",
    ("mark", "kelly", ""): "Mark Kelly",
    ("kyrsten", "sinema", ""): "Kyrsten Sinema",
    ("jon", "kyl", ""): "Jon Kyl",
    ("dennis", "deconcini", ""): "Dennis DeConcini",
    ("carl", "hayden", ""): "Carl Hayden",
    ("pete", "domenici", ""): "Pete Domenici",
    ("jeff", "bingaman", ""): "Jeff Bingaman",
    ("tom", "udall", ""): "Tom Udall",
    ("thomas", "udall", ""): "Tom Udall",
    ("martin", "heinrich", ""): "Martin Heinrich",
    ("ben", "lujan", ""): "Ben Ray Luján",
    ("michelle", "grisham", ""): "Michelle Lujan Grisham",
    ("bruce", "king", ""): "Bruce King",
    ("william", "richardson", ""): "Bill Richardson",
    ("bill", "richardson", ""): "Bill Richardson",
    ("gary", "johnson", ""): "Gary Johnson",
    ("susana", "martinez", ""): "Susana Martinez",
    ("charlie", "baker", ""): "Charlie Baker",
    ("charles", "baker", ""): "Charlie Baker",
    ("deval", "patrick", ""): "Deval Patrick",
    ("william", "weld", ""): "Bill Weld",
    ("bill", "weld", ""): "Bill Weld",
    ("maura", "healey", ""): "Maura Healey",
    ("elizabeth", "warren", ""): "Elizabeth Warren",
    ("leverett", "saltonstall", ""): "Leverett Saltonstall",
    ("henry", "lodge", "jr"): "Henry Cabot Lodge Jr.",
    ("larry", "hogan", ""): "Larry Hogan",
    ("lawrence", "hogan", ""): "Larry Hogan",
    ("martin", "omalley", ""): "Martin O'Malley",
    ("parris", "glendening", ""): "Parris Glendening",
    ("william", "schaefer", ""): "William Donald Schaefer",
    ("harry", "hughes", ""): "Harry Hughes",
    ("barbara", "mikulski", ""): "Barbara Mikulski",
    ("paul", "sarbanes", ""): "Paul Sarbanes",
    ("charles", "mathias", "jr"): "Charles Mathias",
    ("charles", "mathias", ""): "Charles Mathias",
    ("chris", "van", ""): "Chris Van Hollen",
    ("christopher", "hollen", ""): "Chris Van Hollen",
    ("chris", "hollen", ""): "Chris Van Hollen",
    ("christine", "whitman", ""): "Christine Todd Whitman",
    ("chris", "christie", ""): "Chris Christie",
    ("christopher", "christie", ""): "Chris Christie",
    ("philip", "murphy", ""): "Phil Murphy",
    ("phil", "murphy", ""): "Phil Murphy",
    ("thomas", "kean", ""): "Tom Kean",
    ("tom", "kean", ""): "Tom Kean",
    ("brendan", "byrne", ""): "Brendan Byrne",
    ("frank", "lautenberg", ""): "Frank Lautenberg",
    ("william", "bradley", ""): "Bill Bradley",
    ("bill", "bradley", ""): "Bill Bradley",
    ("cory", "booker", ""): "Cory Booker",
    ("clifford", "case", ""): "Clifford P. Case",
    ("harrison", "williams", "jr"): "Harrison A. Williams",
    ("harrison", "williams", ""): "Harrison A. Williams",
    ("john", "rowland", ""): "John G. Rowland",
    ("lowell", "weicker", "jr"): "Lowell Weicker",
    ("lowell", "weicker", ""): "Lowell Weicker",
    ("ned", "lamont", ""): "Ned Lamont",
    ("edward", "lamont", ""): "Ned Lamont",
    ("dannel", "malloy", ""): "Dannel Malloy",
    ("dan", "malloy", ""): "Dannel Malloy",
    ("abraham", "ribicoff", ""): "Abraham Ribicoff",
    ("thomas", "dodd", ""): "Thomas J. Dodd",
    ("john", "chafee", ""): "John Chafee",
    ("lincoln", "chafee", ""): "Lincoln Chafee",
    ("claiborne", "pell", ""): "Claiborne Pell",
    ("jack", "reed", ""): "Jack Reed",
    ("john", "reed", ""): "Jack Reed",
    ("sheldon", "whitehouse", ""): "Sheldon Whitehouse",
    ("gina", "raimondo", ""): "Gina Raimondo",
    ("donald", "carcieri", ""): "Donald Carcieri",
    ("patrick", "leahy", ""): "Patrick Leahy",
    ("george", "aiken", ""): "George Aiken",
    ("james", "jeffords", ""): "Jim Jeffords",
    ("jim", "jeffords", ""): "Jim Jeffords",
    ("howard", "dean", ""): "Howard Dean",
    ("philip", "scott", ""): "Phil Scott",
    ("phil", "scott", ""): "Phil Scott",
    ("peter", "shumlin", ""): "Peter Shumlin",
    ("james", "douglas", ""): "Jim Douglas",
    ("jim", "douglas", ""): "Jim Douglas",
    ("peter", "welch", ""): "Peter Welch",
    ("susan", "collins", ""): "Susan Collins",
    ("olympia", "snowe", ""): "Olympia Snowe",
    ("george", "mitchell", ""): "George J. Mitchell",
    ("edmund", "muskie", ""): "Edmund Muskie",
    ("margaret", "smith", ""): "Margaret Chase Smith",
    ("paul", "lepage", ""): "Paul LePage",
    ("janet", "mills", ""): "Janet Mills",
    ("john", "baldacci", ""): "John Baldacci",
    ("jeanne", "shaheen", ""): "Jeanne Shaheen",
    ("maggie", "hassan", ""): "Maggie Hassan",
    ("margaret", "hassan", ""): "Maggie Hassan",
    ("john", "lynch", ""): "John Lynch",
    ("chris", "sununu", ""): "Chris Sununu",
    ("christopher", "sununu", ""): "Chris Sununu",
    ("judd", "gregg", ""): "Judd Gregg",
    ("styles", "bridges", ""): "Styles Bridges",
    ("norris", "cotton", ""): "Norris Cotton",
    ("thomas", "mcintyre", ""): "Thomas J. McIntyre",
    ("daniel", "akaka", ""): "Daniel Akaka",
    ("mazie", "hirono", ""): "Mazie Hirono",
    ("brian", "schatz", ""): "Brian Schatz",
    ("george", "ariyoshi", ""): "George Ariyoshi",
    ("john", "burns", ""): "John A. Burns",
    ("john", "waihee", ""): "John Waihee",
    ("benjamin", "cayetano", ""): "Ben Cayetano",
    ("ben", "cayetano", ""): "Ben Cayetano",
    ("linda", "lingle", ""): "Linda Lingle",
    ("david", "ige", ""): "David Ige",
    ("josh", "green", ""): "Josh Green",
    ("theodore", "stevens", ""): "Ted Stevens",
    ("ted", "stevens", ""): "Ted Stevens",
    ("lisa", "murkowski", ""): "Lisa Murkowski",
    ("frank", "murkowski", ""): "Frank Murkowski",
    ("daniel", "sullivan", ""): "Dan Sullivan",
    ("dan", "sullivan", ""): "Dan Sullivan",
    ("tony", "knowles", ""): "Tony Knowles",
    ("anthony", "knowles", ""): "Tony Knowles",
    ("michael", "dunleavy", ""): "Mike Dunleavy",
    ("mike", "dunleavy", ""): "Mike Dunleavy",
    ("bill", "egan", ""): "William A. Egan",
    ("william", "egan", ""): "William A. Egan",
    ("jay", "hammond", ""): "Jay Hammond",
    ("max", "baucus", ""): "Max Baucus",
    ("jon", "tester", ""): "Jon Tester",
    ("steve", "daines", ""): "Steve Daines",
    ("steven", "daines", ""): "Steve Daines",
    ("mike", "mansfield", ""): "Mike Mansfield",
    ("michael", "mansfield", ""): "Mike Mansfield",
    ("conrad", "burns", ""): "Conrad Burns",
    ("brian", "schweitzer", ""): "Brian Schweitzer",
    ("steve", "bullock", ""): "Steve Bullock",
    ("steven", "bullock", ""): "Steve Bullock",
    ("greg", "gianforte", ""): "Greg Gianforte",
    ("gregory", "gianforte", ""): "Greg Gianforte",
    ("marc", "racicot", ""): "Marc Racicot",
    ("john", "thune", ""): "John Thune",
    ("tim", "johnson", ""): "Tim Johnson",
    ("timothy", "johnson", ""): "Tim Johnson",
    ("michael", "rounds", ""): "Mike Rounds",
    ("mike", "rounds", ""): "Mike Rounds",
    ("kristi", "noem", ""): "Kristi Noem",
    ("william", "janklow", ""): "Bill Janklow",
    ("bill", "janklow", ""): "Bill Janklow",
    ("karl", "mundt", ""): "Karl E. Mundt",
    ("kent", "conrad", ""): "Kent Conrad",
    ("byron", "dorgan", ""): "Byron Dorgan",
    ("john", "hoeven", ""): "John Hoeven",
    ("kevin", "cramer", ""): "Kevin Cramer",
    ("doug", "burgum", ""): "Doug Burgum",
    ("douglas", "burgum", ""): "Doug Burgum",
    ("edward", "schafer", ""): "Ed Schafer",
    ("ed", "schafer", ""): "Ed Schafer",
    ("quentin", "burdick", ""): "Quentin Burdick",
    ("milton", "young", ""): "Milton Young",
    ("william", "langer", ""): "William Langer",
    ("ben", "nelson", ""): "Ben Nelson",
    ("e", "nelson", ""): "Ben Nelson",
    ("j", "exon", ""): "J. James Exon",
    ("james", "exon", ""): "J. James Exon",
    ("bob", "kerrey", ""): "Bob Kerrey",
    ("robert", "kerrey", ""): "Bob Kerrey",
    ("chuck", "hagel", ""): "Chuck Hagel",
    ("charles", "hagel", ""): "Chuck Hagel",
    ("deb", "fischer", ""): "Deb Fischer",
    ("debra", "fischer", ""): "Deb Fischer",
    ("pete", "ricketts", ""): "Pete Ricketts",
    ("john", "ricketts", ""): "Pete Ricketts",
    ("david", "heineman", ""): "Dave Heineman",
    ("dave", "heineman", ""): "Dave Heineman",
    ("roman", "hruska", ""): "Roman Hruska",
    ("carl", "curtis", ""): "Carl Curtis",
    ("pat", "roberts", ""): "Pat Roberts",
    ("charles", "roberts", ""): "Pat Roberts",
    ("jerry", "moran", ""): "Jerry Moran",
    ("samuel", "brownback", ""): "Sam Brownback",
    ("sam", "brownback", ""): "Sam Brownback",
    ("kathleen", "sebelius", ""): "Kathleen Sebelius",
    ("laura", "kelly", ""): "Laura Kelly",
    ("nancy", "kassebaum", ""): "Nancy Kassebaum",
    ("bill", "graves", ""): "Bill Graves",
    ("william", "graves", ""): "Bill Graves",
    ("arthur", "capper", ""): "Arthur Capper",
    ("john", "danforth", ""): "John Danforth",
    ("roy", "blunt", ""): "Roy Blunt",
    ("claire", "mccaskill", ""): "Claire McCaskill",
    ("josh", "hawley", ""): "Josh Hawley",
    ("joshua", "hawley", ""): "Josh Hawley",
    ("thomas", "eagleton", ""): "Thomas Eagleton",
    ("stuart", "symington", ""): "Stuart Symington",
    ("jay", "nixon", ""): "Jay Nixon",
    ("jeremiah", "nixon", ""): "Jay Nixon",
    ("mel", "carnahan", ""): "Mel Carnahan",
    ("john", "ashcroft", ""): "John Ashcroft",
    ("mike", "parson", ""): "Mike Parson",
    ("michael", "parson", ""): "Mike Parson",
    ("david", "boren", ""): "David Boren",
    ("james", "lankford", ""): "James Lankford",
    ("tom", "coburn", ""): "Tom Coburn",
    ("thomas", "coburn", ""): "Tom Coburn",
    ("frank", "keating", ""): "Frank Keating",
    ("brad", "henry", ""): "Brad Henry",
    ("mary", "fallin", ""): "Mary Fallin",
    ("kevin", "stitt", ""): "Kevin Stitt",
    ("george", "nigh", ""): "George Nigh",
    ("henry", "bellmon", ""): "Henry Bellmon",
    ("craig", "thomas", ""): "Craig L. Thomas",
    ("john", "barrasso", ""): "John Barrasso",
    ("michael", "enzi", ""): "Mike Enzi",
    ("mike", "enzi", ""): "Mike Enzi",
    ("alan", "simpson", ""): "Alan K. Simpson",
    ("malcolm", "wallop", ""): "Malcolm Wallop",
    ("cynthia", "lummis", ""): "Cynthia Lummis",
    ("dave", "freudenthal", ""): "Dave Freudenthal",
    ("david", "freudenthal", ""): "Dave Freudenthal",
    ("matthew", "mead", ""): "Matt Mead",
    ("matt", "mead", ""): "Matt Mead",
    ("mark", "gordon", ""): "Mark Gordon",
    ("edgar", "herschler", ""): "Ed Herschler",
    ("ed", "herschler", ""): "Ed Herschler",
    ("jim", "justice", ""): "Jim Justice",
    ("james", "justice", ""): "Jim Justice",
    ("shelley", "capito", ""): "Shelley Moore Capito",
    ("john", "rockefeller", "iv"): "Jay Rockefeller",
    ("jay", "rockefeller", ""): "Jay Rockefeller",
    ("arch", "moore", "jr"): "Arch A. Moore Jr.",
    ("jennings", "randolph", ""): "Jennings Randolph",
    ("john", "warner", ""): "John Warner",
    ("mark", "warner", ""): "Mark Warner",
    ("george", "allen", ""): "George Allen",
    ("charles", "robb", ""): "Chuck Robb",
    ("chuck", "robb", ""): "Chuck Robb",
    ("harry", "byrd", "jr"): "Harry F. Byrd Jr.",
    ("harry", "byrd", "sr"): "Harry F. Byrd",
    ("harry", "byrd", ""): "Harry F. Byrd",
    ("glenn", "youngkin", ""): "Glenn Youngkin",
    ("terry", "mcauliffe", ""): "Terry McAuliffe",
    ("ralph", "northam", ""): "Ralph Northam",
    ("robert", "mcdonnell", ""): "Bob McDonnell",
    ("bob", "mcdonnell", ""): "Bob McDonnell",
    ("james", "gilmore", ""): "Jim Gilmore",
    ("jim", "gilmore", ""): "Jim Gilmore",
    ("henry", "mcmaster", ""): "Henry McMaster",
    ("nikki", "haley", ""): "Nikki Haley",
    ("mark", "sanford", ""): "Mark Sanford",
    ("carroll", "campbell", "jr"): "Carroll A. Campbell Jr.",
    ("tim", "scott", ""): "Tim Scott",
    ("timothy", "scott", ""): "Tim Scott",
    ("lindsey", "graham", ""): "Lindsey Graham",
    ("james", "demint", ""): "Jim DeMint",
    ("jim", "demint", ""): "Jim DeMint",
    ("kay", "ivey", ""): "Kay Ivey",
    ("robert", "bentley", ""): "Robert Bentley",
    ("bob", "riley", ""): "Bob Riley",
    ("robert", "riley", ""): "Bob Riley",
    ("tommy", "tuberville", ""): "Tommy Tuberville",
    ("thomas", "tuberville", ""): "Tommy Tuberville",
    ("katie", "britt", ""): "Katie Britt",
    ("john", "sparkman", ""): "John Sparkman",
    ("lister", "hill", ""): "Lister Hill",
    ("howell", "heflin", ""): "Howell Heflin",
    ("thad", "cochran", ""): "Thad Cochran",
    ("trent", "lott", ""): "Trent Lott",
    ("roger", "wicker", ""): "Roger Wicker",
    ("cindy", "hydesmith", ""): "Cindy Hyde-Smith",
    ("haley", "barbour", ""): "Haley Barbour",
    ("phil", "bryant", ""): "Phil Bryant",
    ("tate", "reeves", ""): "Tate Reeves",
    ("john", "stennis", ""): "John C. Stennis",
    ("james", "eastland", ""): "James Eastland",
    ("kirk", "fordice", ""): "Kirk Fordice",
    ("william", "roth", "jr"): "William V. Roth Jr.",
    ("william", "roth", ""): "William V. Roth Jr.",
    ("michael", "castle", ""): "Mike Castle",
    ("mike", "castle", ""): "Mike Castle",
    ("jack", "markell", ""): "Jack Markell",
    ("john", "carney", ""): "John Carney",
    ("lisa", "rochester", ""): "Lisa Blunt Rochester",
    ("ruth", "minner", ""): "Ruth Ann Minner",
    ("pierre", "dupont", "iv"): "Pete du Pont",
    ("pete", "dupont", ""): "Pete du Pont",
    ("cecil", "andrus", ""): "Cecil Andrus",
    ("butch", "otter", ""): "Butch Otter",
    ("c", "otter", ""): "Butch Otter",
    ("brad", "little", ""): "Brad Little",
    ("dirk", "kempthorne", ""): "Dirk Kempthorne",
    ("larry", "craig", ""): "Larry Craig",
    ("frank", "church", ""): "Frank Church",
    ("james", "mcclure", ""): "James A. McClure",
    ("william", "borah", ""): "William Borah",
    ("robert", "ray", ""): "Robert D. Ray",
    ("thomas", "vilsack", ""): "Tom Vilsack",
    ("tom", "vilsack", ""): "Tom Vilsack",
    ("kim", "reynolds", ""): "Kim Reynolds",
    ("kimberly", "reynolds", ""): "Kim Reynolds",
    ("joni", "ernst", ""): "Joni Ernst",
    ("charles", "percy", ""): "Charles H. Percy",
    ("alan", "dixon", ""): "Alan J. Dixon",
    ("paul", "simon", ""): "Paul Simon",
    ("tammy", "duckworth", ""): "Tammy Duckworth",
    ("everett", "dirksen", ""): "Everett Dirksen",
    ("paul", "douglas", ""): "Paul Douglas",
    ("rod", "blagojevich", ""): "Rod Blagojevich",
    ("pat", "quinn", ""): "Pat Quinn",
    ("patrick", "quinn", ""): "Pat Quinn",
    ("bruce", "rauner", ""): "Bruce Rauner",
    ("carl", "levin", ""): "Carl Levin",
    ("debbie", "stabenow", ""): "Debbie Stabenow",
    ("deborah", "stabenow", ""): "Debbie Stabenow",
    ("gary", "peters", ""): "Gary Peters",
    ("donald", "riegle", "jr"): "Donald Riegle",
    ("donald", "riegle", ""): "Donald Riegle",
    ("philip", "hart", ""): "Philip Hart",
    ("arthur", "vandenberg", ""): "Arthur Vandenberg",
    ("g", "williams", ""): "G. Mennen Williams",
    ("george", "romney", ""): "George W. Romney",
    ("james", "blanchard", ""): "James Blanchard",
    ("amy", "klobuchar", ""): "Amy Klobuchar",
    ("tina", "smith", ""): "Tina Smith",
    ("paul", "wellstone", ""): "Paul Wellstone",
    ("david", "durenberger", ""): "Dave Durenberger",
    ("dave", "durenberger", ""): "Dave Durenberger",
    ("rudy", "boschwitz", ""): "Rudy Boschwitz",
    ("al", "franken", ""): "Al Franken",
    ("alan", "franken", ""): "Al Franken",
    ("norm", "coleman", ""): "Norm Coleman",
    ("arlen", "specter", ""): "Arlen Specter",
    ("john", "heinz", "iii"): "John Heinz",
    ("h", "heinz", "iii"): "John Heinz",
    ("h", "heinz", ""): "John Heinz",
    ("patrick", "toomey", ""): "Pat Toomey",
    ("pat", "toomey", ""): "Pat Toomey",
    ("rick", "santorum", ""): "Rick Santorum",
    ("richard", "santorum", ""): "Rick Santorum",
    ("richard", "schweiker", ""): "Richard Schweiker",
    ("hugh", "scott", ""): "Hugh Scott",
    ("richard", "thornburgh", ""): "Dick Thornburgh",
    ("dick", "thornburgh", ""): "Dick Thornburgh",
    ("milton", "shapp", ""): "Milton Shapp",
    ("kirsten", "gillibrand", ""): "Kirsten Gillibrand",
    ("jacob", "javits", ""): "Jacob Javits",
    ("robert", "wagner", ""): "Robert F. Wagner",
    ("herbert", "lehman", ""): "Herbert H. Lehman",
    ("hugh", "carey", ""): "Hugh Carey",
    ("kathy", "hochul", ""): "Kathy Hochul",
    ("kathleen", "hochul", ""): "Kathy Hochul",
    ("sherrod", "brown", ""): "Sherrod Brown",
    ("john", "glenn", ""): "John Glenn",
    ("howard", "metzenbaum", ""): "Howard Metzenbaum",
    ("ted", "strickland", ""): "Ted Strickland",
    ("richard", "celeste", ""): "Richard Celeste",
    ("marco", "rubio", ""): "Marco Rubio",
    ("connie", "mack", "iii"): "Connie Mack III",
    ("connie", "mack", ""): "Connie Mack III",
    ("lawton", "chiles", ""): "Lawton Chiles",
    ("reubin", "askew", ""): "Reubin Askew",
    ("charlie", "crist", ""): "Charlie Crist",
    ("charles", "crist", ""): "Charlie Crist",
    ("claude", "pepper", ""): "Claude Pepper",
    ("spessard", "holland", ""): "Spessard Holland",
    ("george", "smathers", ""): "George Smathers",
    ("paula", "hawkins", ""): "Paula Hawkins",
    ("alan", "cranston", ""): "Alan Cranston",
    ("pete", "wilson", ""): "Pete Wilson",
    ("peter", "wilson", ""): "Pete Wilson",
    ("george", "deukmejian", ""): "George Deukmejian",
    ("gray", "davis", ""): "Gray Davis",
    ("joseph", "davis", ""): "Gray Davis",
    ("earl", "warren", ""): "Earl Warren",
    ("hiram", "johnson", ""): "Hiram Johnson",
    ("thomas", "kuchel", ""): "Thomas Kuchel",
    ("john", "tunney", ""): "John V. Tunney",
    ("s", "hayakawa", ""): "S. I. Hayakawa",
    ("goodwin", "knight", ""): "Goodwin Knight",
}

SURNAME_PRES = {
    (1912, "Roosevelt"): "Theodore Roosevelt", (1992, "Perot"): "Ross Perot", (1996, "Perot"): "Ross Perot",
    (1948, "Wallace"): "Henry A. Wallace", (1968, "Wallace"): "George Wallace", (1948, "Thurmond"): "Strom Thurmond",
    (1980, "Anderson"): "John B. Anderson", (1924, "La Follette"): "Robert M. La Follette", (1892, "Weaver"): "James B. Weaver",
}
TICKETS = {"Anti-Federalist electors", "Federalist electors", "Other"}
PRES_WINNER = {1824: "John Quincy Adams"}

# Known distinct people sharing a common first+last name across different states/eras:
# Disambiguate by state or year before applying FAMOUS_MAP!
def canonicalize_person(raw_name, state_po, year, office, party):
    s = re.sub(r"\s*\([^)]*\)", "", str(raw_name or "")).replace("†", "")
    s = re.sub(r"\s*[#*]+\s*", " ", s).strip()
    s = re.sub(r"\s+", " ", s)
    if not s or s in TICKETS:
        return None, None
    # Disambiguate famous same-name pairs BEFORE PRES_ALIAS / generic normalization
    low = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    low_clean = re.sub(r"[^a-z0-9 ]", " ", low)
    toks = low_clean.split()
    if not toks:
        return None, None

    # Franklin D. Roosevelt (<=1944) vs Franklin D. Roosevelt Jr. (>=1946)
    if toks[0] == "franklin" and "roosevelt" in toks:
        if "jr" in toks or year >= 1946:
            return "ST:NY:Franklin D. Roosevelt Jr.", "Franklin D. Roosevelt Jr."
        return "NAT:Franklin D. Roosevelt", "Franklin D. Roosevelt"

    # George H. W. Bush (TX Sen 1964/1970 + Pres 1988/1992) vs George W. Bush (TX Gov 1994/1998 + Pres 2000/2004)
    if toks[0] == "george" and toks[-1] == "bush":
        if office == "H" and year >= 1976:
            return f"ST:{state_po}:{s}", s  # unrelated namesake
        if "h" in toks[1:-1] or "herbert" in toks[1:-1] or year <= 1992:
            if office == "P" or (state_po == "TX" and office == "S"):
                return "NAT:George H. W. Bush", "George H. W. Bush"
            return f"ST:{state_po}:{s}", s
        if office == "P" or (state_po == "TX" and office == "G"):
            return "NAT:George W. Bush", "George W. Bush"
        return f"ST:{state_po}:{s}", s

    # Explicit Presidential aliases
    if s in PRES_ALIAS and not (toks[0] == "adlai" and year <= 1900):
        can = PRES_ALIAS[s]
        return f"NAT:{can}", can

    # John F. Kennedy (MA/Pres, <=1960) vs John Kennedy (LA Senate, >=2016)
    if toks[0] == "john" and toks[-1] == "kennedy":
        if state_po == "LA":
            return "ST:LA:John Kennedy", "John Kennedy (LA)"
        if office == "P" or (state_po == "MA" and 1946 <= year <= 1962):
            return "NAT:John F. Kennedy", "John F. Kennedy"

    # John Adams vs John Quincy Adams
    if toks[0] == "john" and toks[-1] == "adams" and "quincy" in toks and year <= 1848:
        return "NAT:John Quincy Adams", "John Quincy Adams"
    if toks == ["john", "adams"] and (office == "P" or year < 1830):
        return "NAT:John Adams", "John Adams"

    # The La Follettes: Robert Sr. (<=1924) and Jr. (>=1925) of Wisconsin; Philip, Bronson, Doug and others go by their own names
    fam = [x for x in toks if x not in ("jr", "sr")]
    if fam[-1] == "lafollette" or fam[-2:] == ["la", "follette"]:
        if fam[0] == "robert" and state_po in ("WI", "US"):
            if "jr" in toks or year >= 1925:
                return "ST:WI:Robert M. La Follette Jr.", "Robert M. La Follette Jr."
            return "NAT:Robert M. La Follette", "Robert M. La Follette"
        return f"ST:{state_po}:{fam[0]}_lafollette_", s

    # Al Gore Sr. (<=1970) vs Al Gore Jr. (>=1976)
    if toks[0] in ("al", "albert") and "gore" in toks:
        if state_po not in ("TN", "US"):
            return f"ST:{state_po}:albert_gore_", s
        if "sr" in toks or year <= 1972:
            return "ST:TN:Albert Gore Sr.", "Albert Gore Sr."
        return "NAT:Al Gore", "Al Gore"

    # Edmund G. "Pat" Brown (<=1966) vs Edmund G. "Jerry" Brown Jr. (>=1974)
    if state_po == "CA" and "brown" in toks and toks[0] in ("edmund", "pat", "jerry"):
        if toks[0] == "jerry" or "jr" in toks or year >= 1970:
            return "ST:CA:Jerry Brown", "Jerry Brown"
        return "ST:CA:Pat Brown", "Pat Brown"

    # Harry F. Byrd Sr. (<=1964) vs Jr. (>=1966)
    if state_po == "VA" and toks[0] == "harry" and "byrd" in toks:
        if "jr" in toks or year >= 1966:
            return "ST:VA:Harry F. Byrd Jr.", "Harry F. Byrd Jr."
        return "ST:VA:Harry F. Byrd", "Harry F. Byrd"

    # Bob Casey Sr. (<=1994) vs Jr. (>=2006)
    if state_po == "PA" and toks[0] in ("bob", "robert") and "casey" in toks:
        if "jr" in toks or year >= 2000:
            return "ST:PA:Bob Casey Jr.", "Bob Casey Jr."
        return "ST:PA:Bob Casey Sr.", "Bob Casey Sr."

    # Richard Russell Sr. vs Jr.
    if state_po == "GA" and toks[0] == "richard" and "russell" in toks:
        if "sr" in toks:
            return "ST:GA:Richard Russell Sr.", "Richard Russell Sr."
        return "ST:GA:Richard Russell Jr.", "Richard Russell Jr."

    # Adlai Stevenson I (IL House <=1882), II (Pres/IL Gov <=1956) and III (IL Sen/Gov >=1970)
    if toks[0] == "adlai" and "stevenson" in toks:
        if year <= 1900:
            return "ST:IL:Adlai Stevenson I", "Adlai Stevenson I"
        if "iii" in toks or year >= 1968:
            return "ST:IL:Adlai Stevenson III", "Adlai Stevenson III"
        return "NAT:Adlai Stevenson II", "Adlai Stevenson II"

    # Fathers, sons and grandsons whose names map to one national figure
    if state_po == "NY" and toks[0] == "theodore" and "roosevelt" in toks and year >= 1920:
        return "ST:NY:Theodore Roosevelt Jr.", "Theodore Roosevelt Jr."
    if state_po == "MA" and toks[0] == "henry" and "lodge" in toks and year <= 1924:
        return "ST:MA:Henry Cabot Lodge", "Henry Cabot Lodge"
    if state_po == "MN" and toks[0] == "hubert" and "humphrey" in toks and year >= 1980:
        if "iv" in toks:
            return "ST:MN:Hubert H. Humphrey IV", "Hubert H. Humphrey IV"
        return "ST:MN:skip_humphrey_", "Hubert \"Skip\" Humphrey III"
    if state_po == "AL" and toks[0] == "george" and "wallace" in toks and year >= 1990:
        return "ST:AL:George Wallace Jr.", "George Wallace Jr."

    # Robert A. Taft (<=1952) vs Robert Taft Jr. (1964-1976) vs Bob Taft (OH Gov 1998-2002)
    if state_po == "OH" and toks[0] in ("robert", "bob") and "taft" in toks:
        if year >= 1994:
            return "ST:OH:Bob Taft", "Bob Taft"
        if "jr" in toks or year >= 1960:
            return "ST:OH:Robert Taft Jr.", "Robert Taft Jr."
        return "ST:OH:Robert A. Taft", "Robert A. Taft"

    # Multi-state national figures (link their state races to their national Presidential ID!)
    MULTI_NAT = {
        ("donald", "trump"): "Donald Trump",
        ("joe", "biden"): "Joe Biden", ("joseph", "biden"): "Joe Biden",
        ("kamala", "harris"): "Kamala Harris",
        ("barack", "obama"): "Barack Obama",
        ("hillary", "clinton"): "Hillary Clinton",
        ("bill", "clinton"): "Bill Clinton", ("william", "clinton"): "Bill Clinton",
        ("mitt", "romney"): "Mitt Romney", ("willard", "romney"): "Mitt Romney", ("w", "romney"): "Mitt Romney",
        ("john", "mccain"): "John McCain",
        ("john", "kerry"): "John Kerry",
        ("bob", "dole"): "Bob Dole", ("robert", "dole"): "Bob Dole",
        ("michael", "dukakis"): "Michael Dukakis",
        ("walter", "mondale"): "Walter Mondale",
        ("ronald", "reagan"): "Ronald Reagan",
        ("jimmy", "carter"): "Jimmy Carter", ("james", "carter"): "Jimmy Carter",
        ("richard", "nixon"): "Richard Nixon",
        ("george", "mcgovern"): "George McGovern",
        ("hubert", "humphrey"): "Hubert Humphrey",
        ("barry", "goldwater"): "Barry Goldwater",
        ("lyndon", "johnson"): "Lyndon B. Johnson",
        ("thomas", "dewey"): "Thomas E. Dewey",
        ("franklin", "roosevelt"): "Franklin D. Roosevelt",
        ("alf", "landon"): "Alf Landon", ("alfred", "landon"): "Alf Landon",
        ("al", "smith"): "Al Smith", ("alfred", "smith"): "Al Smith",
        ("calvin", "coolidge"): "Calvin Coolidge",
        ("james", "cox"): "James M. Cox",
        ("warren", "harding"): "Warren G. Harding",
        ("charles", "hughes"): "Charles Evans Hughes",
        ("woodrow", "wilson"): "Woodrow Wilson",
        ("theodore", "roosevelt"): "Theodore Roosevelt",
        ("george", "wallace"): "George Wallace",
        ("strom", "thurmond"): "Strom Thurmond",
        ("j", "thurmond"): "Strom Thurmond",
        ("john", "anderson"): "John B. Anderson",
        ("gerald", "ford"): "Gerald Ford",
        ("gary", "johnson"): "Gary Johnson",
        ("bernie", "sanders"): "Bernie Sanders", ("bernard", "sanders"): "Bernie Sanders",
        ("tim", "walz"): "Tim Walz", ("timothy", "walz"): "Tim Walz",
        ("tim", "kaine"): "Tim Kaine", ("timothy", "kaine"): "Tim Kaine",
        ("mike", "pence"): "Mike Pence", ("michael", "pence"): "Mike Pence",
        ("paul", "ryan"): "Paul Ryan",
        ("sarah", "palin"): "Sarah Palin",
        ("john", "edwards"): "John Edwards",
        ("joe", "lieberman"): "Joe Lieberman", ("joseph", "lieberman"): "Joe Lieberman",
        ("jack", "kemp"): "Jack Kemp",
        ("dan", "quayle"): "Dan Quayle",
        ("lloyd", "bentsen"): "Lloyd Bentsen",
        ("geraldine", "ferraro"): "Geraldine Ferraro",
        ("spiro", "agnew"): "Spiro Agnew",
        ("edmund", "muskie"): "Edmund Muskie",
        ("henry", "lodge"): "Henry Cabot Lodge Jr.",
        ("estes", "kefauver"): "Estes Kefauver",
        ("john", "sparkman"): "John Sparkman",
        ("earl", "warren"): "Earl Warren",
        ("john", "bricker"): "John W. Bricker",
        ("harry", "truman"): "Harry S. Truman",
        ("charles", "curtis"): "Charles Curtis",
        ("hiram", "johnson"): "Hiram Johnson",
        ("ron", "paul"): "Ron Paul", ("ronald", "paul"): "Ron Paul",
    }

    # Parse suffix
    suffix = ""
    if toks[-1] in ("jr", "sr", "ii", "iii", "iv"):
        suffix = toks.pop()
    if len(toks) < 2:
        if office == "P":
            return f"NAT:{s}", s
        return f"ST:{state_po}:{s}", s

    first, last = toks[0], toks[-1]
    # Check national multi-state lookup (with guard for common names like James Carter / John Edwards / Paul Ryan!)
    if (first, last) in MULTI_NAT:
        nat_name = MULTI_NAT[(first, last)]
        # Guard against unrelated namesakes in wrong state/era
        ok_nat = True
        if nat_name == "Charles Evans Hughes" and office != "P" and (state_po != "NY" or year < 1900 or year > 1920):
            ok_nat = False
        if nat_name == "Jimmy Carter" and office != "P" and (state_po != "GA" or year < 1966 or year > 1982):
            ok_nat = False
        if nat_name == "Al Smith" and office != "P" and (state_po != "NY" or year > 1936):
            ok_nat = False
        if nat_name == "John Edwards" and office != "P" and (state_po != "NC" or year < 1996 or year > 2008):
            ok_nat = False
        if nat_name == "John B. Anderson" and office != "P" and (state_po != "IL" or year > 1982 or "t" in toks):
            ok_nat = False
        if nat_name == "Michael Dukakis" and office != "P" and state_po != "MA":
            ok_nat = False
        if nat_name == "Bill Clinton" and office != "P" and state_po != "AR":
            ok_nat = False
        if nat_name == "Ronald Reagan" and office != "P" and state_po != "CA":
            ok_nat = False
        if nat_name == "Richard Nixon" and office != "P" and state_po != "CA":
            ok_nat = False
        if nat_name == "Lyndon B. Johnson" and office != "P" and state_po != "TX":
            ok_nat = False
        if nat_name == "Barack Obama" and office != "P" and state_po != "IL":
            ok_nat = False
        if nat_name == "Joe Biden" and office != "P" and state_po != "DE":
            ok_nat = False
        if nat_name == "Kamala Harris" and office != "P" and state_po != "CA":
            ok_nat = False
        if nat_name == "Hillary Clinton" and office != "P" and state_po != "NY":
            ok_nat = False
        if nat_name == "George Wallace" and office != "P" and state_po != "AL":
            ok_nat = False
        if nat_name == "Strom Thurmond" and office != "P" and state_po != "SC":
            ok_nat = False
        if nat_name == "Gary Johnson" and office != "P" and state_po != "NM":
            ok_nat = False
        if nat_name == "John McCain" and office != "P" and state_po != "AZ":
            ok_nat = False
        if nat_name == "John Kerry" and office != "P" and state_po != "MA":
            ok_nat = False
        if nat_name == "Bob Dole" and office != "P" and state_po != "KS":
            ok_nat = False
        if nat_name == "Walter Mondale" and office != "P" and state_po != "MN":
            ok_nat = False
        if nat_name == "George McGovern" and office != "P" and state_po != "SD":
            ok_nat = False
        if nat_name == "Hubert Humphrey" and office != "P" and state_po != "MN":
            ok_nat = False
        if nat_name == "Barry Goldwater" and office != "P" and state_po != "AZ":
            ok_nat = False
        if nat_name == "Franklin D. Roosevelt" and office != "P" and state_po != "NY":
            ok_nat = False
        if nat_name == "Thomas E. Dewey" and office != "P" and state_po != "NY":
            ok_nat = False
        if nat_name == "Mitt Romney" and office != "P" and state_po not in ("MA", "UT"):
            ok_nat = False
        if nat_name == "Gerald Ford" and office != "P" and state_po != "MI":
            ok_nat = False
        if nat_name == "Ron Paul" and office != "P" and state_po != "TX":
            ok_nat = False
        if nat_name == "Paul Ryan" and office != "P" and state_po != "WI":
            ok_nat = False
        if nat_name == "James M. Cox" and office != "P" and state_po != "OH":
            ok_nat = False
        if nat_name == "Warren G. Harding" and office != "P" and state_po != "OH":
            ok_nat = False
        if nat_name == "Calvin Coolidge" and office != "P" and state_po != "MA":
            ok_nat = False
        if nat_name == "Alf Landon" and office != "P" and state_po != "KS":
            ok_nat = False
        if nat_name == "Harry S. Truman" and office != "P" and state_po != "MO":
            ok_nat = False
        if nat_name == "Charles Curtis" and office != "P" and state_po != "KS":
            ok_nat = False
        if nat_name == "Hiram Johnson" and office != "P" and state_po != "CA":
            ok_nat = False
        if nat_name == "John W. Bricker" and office != "P" and state_po != "OH":
            ok_nat = False
        if nat_name == "Earl Warren" and office != "P" and state_po != "CA":
            ok_nat = False
        if nat_name == "Estes Kefauver" and office != "P" and state_po != "TN":
            ok_nat = False
        if nat_name == "John Sparkman" and office != "P" and state_po != "AL":
            ok_nat = False
        if nat_name == "Henry Cabot Lodge Jr." and office != "P" and state_po != "MA":
            ok_nat = False
        if nat_name == "Edmund Muskie" and office != "P" and state_po != "ME":
            ok_nat = False
        if nat_name == "Spiro Agnew" and office != "P" and state_po != "MD":
            ok_nat = False
        if nat_name == "Lloyd Bentsen" and office != "P" and state_po != "TX":
            ok_nat = False
        if nat_name == "Dan Quayle" and office != "P" and state_po != "IN":
            ok_nat = False
        if nat_name == "Jack Kemp" and office != "P" and state_po != "NY":
            ok_nat = False
        if nat_name == "Geraldine Ferraro" and office != "P" and state_po != "NY":
            ok_nat = False
        if nat_name == "Sarah Palin" and office != "P" and state_po != "AK":
            ok_nat = False
        if nat_name == "Tim Kaine" and office != "P" and state_po != "VA":
            ok_nat = False
        if nat_name == "Mike Pence" and office != "P" and state_po != "IN":
            ok_nat = False
        if nat_name == "Tim Walz" and office != "P" and state_po != "MN":
            ok_nat = False
        if nat_name == "Bernie Sanders" and office != "P" and state_po != "VT":
            ok_nat = False
        if nat_name == "Joe Lieberman" and office != "P" and state_po != "CT":
            ok_nat = False
        if nat_name == "Adlai Stevenson II" and year < 1940:
            ok_nat = False
        if nat_name == "John F. Kennedy" and (year < 1946 or year > 1962 or (office != "P" and state_po != "MA")):
            ok_nat = False
        if ok_nat:
            return f"NAT:{nat_name}", nat_name

    # Father/son and cross-era state-scoped splits
    if state_po == "MI" and first == "john" and last == "dingell":
        return ("ST:MI:John Dingell Sr.", "John Dingell Sr.") if year <= 1954 else ("ST:MI:John Dingell Jr.", "John Dingell Jr.")
    if state_po == "IL" and first == "richard" and last == "yates":
        return ("ST:IL:Richard Yates Sr.", "Richard Yates Sr.") if year <= 1870 else ("ST:IL:Richard Yates Jr.", "Richard Yates Jr.")
    if state_po == "MA" and first == "leverett" and last == "saltonstall":
        if 1861 <= year <= 1900:
            return "ST:MA:leverett_saltonstall_", "Leverett Saltonstall"
        return ("ST:MA:Leverett Saltonstall I", "Leverett Saltonstall I") if year <= 1860 else ("ST:MA:Leverett Saltonstall", "Leverett Saltonstall")
    if state_po == "CA" and first == "george" and last == "miller":
        return ("ST:CA:George P. Miller", "George P. Miller") if year <= 1972 else ("ST:CA:George Miller", "George Miller")
    if state_po == "NC" and first == "walter" and last == "jones":
        return ("ST:NC:Walter B. Jones Sr.", "Walter B. Jones Sr.") if year <= 1992 else ("ST:NC:Walter B. Jones Jr.", "Walter B. Jones Jr.")
    if state_po == "NY" and first == "hamilton" and last == "fish":
        if year <= 1850:
            return "ST:NY:Hamilton Fish", "Hamilton Fish"
        if year <= 1910:
            return "ST:NY:Hamilton Fish II", "Hamilton Fish II"
        return ("ST:NY:Hamilton Fish III", "Hamilton Fish III") if year <= 1950 else ("ST:NY:Hamilton Fish IV", "Hamilton Fish IV")
    if state_po == "IL" and first == "william" and last == "springer":
        return ("ST:IL:William M. Springer", "William M. Springer") if year <= 1900 else ("ST:IL:William L. Springer", "William L. Springer")
    if state_po == "MS" and first == "john" and last == "williams":
        return ("ST:MS:John Sharp Williams", "John Sharp Williams") if year <= 1930 else ("ST:MS:John Bell Williams", "John Bell Williams")
    if state_po == "NY" and first == "james" and last == "wadsworth" and year <= 1864:
        return "ST:NY:James S. Wadsworth", "James S. Wadsworth"
    if state_po == "NY" and first == "james" and last == "wadsworth":
        return ("ST:NY:James W. Wadsworth Sr.", "James W. Wadsworth Sr.") if year <= 1908 else ("ST:NY:James W. Wadsworth Jr.", "James W. Wadsworth Jr.")
    if state_po == "TX" and first == "martin" and last == "dies":
        return ("ST:TX:Martin Dies Sr.", "Martin Dies Sr.") if year <= 1920 else ("ST:TX:Martin Dies Jr.", "Martin Dies Jr.")

    # Presidential candidate without multi-state override
    if office == "P":
        return f"NAT:{s}", s

    # State-scoped famous politician map
    for k3 in ((first, last, suffix), (first, last, "")):
        if k3 in FAMOUS_MAP:
            can = FAMOUS_MAP[k3]
            return f"ST:{state_po}:{can}", can

    # Default state-scoped canonical key: (state, first, last, suffix)
    key = f"ST:{state_po}:{first}_{last}_{suffix}"
    # Clean display name
    disp = s
    return key, disp


# Collect ALL election records + per-person + per-state totals
# person_rec[pid] = {n, p_cnt, pv, tv, c_pv, c_tv, runs, wins, c_runs, offices: Counter, yrs: list, states: Counter, best_single: [v, y, off, st]}
persons = {}
# state_person[st_po][pid] = {all_v, loc_v, offs: Counter, yrs: set}
state_person = collections.defaultdict(lambda: collections.defaultdict(lambda: {"all_v": 0, "loc_v": 0, "offs": collections.Counter(), "yrs": []}))
# closest races list & biggest single-race candidacies
closest_races = []
single_cands = []

# Hand-reviewed fixes to the name matching (see the note inside the file)
_sp = json.load(open(os.path.join(SITE, "scripts", "same_person.json"), encoding="utf-8"))
SAME = collections.defaultdict(list)
for _r in _sp["same"]:
    SAME[_r["from"]].append(_r)
SHOW = _sp["show"]   # name to print for each joined person
DIFFERENT = collections.defaultdict(list)
for _r in _sp["different"]:
    DIFFERENT[_r["race"]].append(_r)
ERAS = collections.defaultdict(list)   # namesakes in different eras: races up to "until" belong to "as"
for _r in sorted(_sp["eras"], key=lambda r: r["until"]):
    ERAS[_r["id"]].append(_r)
    SHOW[_r["as"]] = _r["show"]
    if "later" in _r:
        SHOW[_r["id"]] = _r["later"]
LONG_GAP = {r["id"] for r in _sp["long_gap"]}   # one person who really did come back after 20-30+ years
RAW_NAME = {}   # (pid, race) -> the name as the source prints it

def person_for(raw_name, state_po, year, office, party, race_label):
    """canonicalize_person, plus the hand-reviewed joins and splits."""
    pid, disp = canonicalize_person(raw_name, state_po, year, office, party)
    for r in DIFFERENT.get(race_label, ()):
        if r["name"] in (disp or "") and r.get("party", party) == party:
            return r["to"], r.get("show", disp)
    for r in SAME.get(pid, ()):
        if year >= r.get("since", 0) and ("district" not in r or f" {r['district']} " in race_label):
            pid, disp = r["to"], SHOW.get(r["to"], disp)
            break
    for r in ERAS.get(pid, ()):
        if year <= r["until"]:
            pid, disp = r["as"], r["show"]
            break
    RAW_NAME[(pid, race_label)] = raw_name
    return pid, disp

entries = []   # every add_entry call, held until split_eras() has seen all of a name's races
def add_entry(*a, **k):
    entries.append((a, k))

def record_entry(pid, disp, party, votes, total, won, year, office, state_po, race_label, is_unopp=False, is_pres_state=False, opp=""):
    if not pid or votes <= 0:
        return
    # Per-state vote credit
    if state_po in STATES:
        sp = state_person[state_po][pid]
        sp["all_v"] += votes
        if office != "P":
            sp["loc_v"] += votes
        sp["offs"][office] += 1
        sp["yrs"].append(year)
    if is_pres_state:
        # Don't double-count national presidential totals in person career
        return
    p = persons.get(pid)
    if not p:
        p = {
            "id": pid, "n": disp, "p_cnt": collections.Counter(),
            "pv": 0, "tv": 0, "c_pv": 0, "c_tv": 0,
            "runs": 0, "wins": 0, "c_runs": 0,
            "offs": collections.Counter(), "yrs": [], "states": collections.Counter(),
            "races": [],
        }
        persons[pid] = p
    # Prefer cleaner / fuller display name without middle initial clutter if famous, else longest clean name
    if pid in SHOW:
        p["n"] = SHOW[pid]
    elif pid.startswith("NAT:") or pid.startswith("ST:") and " " in pid.split(":", 2)[2]:
        p["n"] = disp
    elif len(disp) > len(p["n"]) and len(disp) < 30:
        p["n"] = disp
    p["p_cnt"][party] += max(votes, 1)
    p["pv"] += votes
    p["tv"] += total
    p["runs"] += 1
    if won:
        p["wins"] += 1
    if not is_unopp and total > 0 and (votes / total) < 0.95:
        p["c_pv"] += votes
        p["c_tv"] += total
        p["c_runs"] += 1
    p["offs"][office] += 1
    p["yrs"].append(year)
    if state_po in STATES:
        p["states"][state_po] += 1
    p["races"].append([year, office, state_po, race_label, party, int(votes), int(total), 1 if won else 0, opp])

    single_cands.append({
        "n": p["n"], "pid": pid, "y": year, "o": office, "st": state_po, "rl": race_label,
        "p": party, "v": votes, "t": total, "sh": round(votes / total, 5) if total else 0, "won": won,
    })


def pnorm(p):
    p = (p or "").strip()
    if p in ("D", "R", "I", "L"):
        return p
    if "Democrat" in p and "Republican" not in p:
        return "D"
    if "Republican" in p and "Democratic-Republican" not in p:
        return "R"
    if "Libertarian" in p:
        return "L"
    return "I"


# ---------------- 1. PRESIDENT (1788-2024) ----------------
res24 = J("data", "results.json")["states"]
pres_list = J("data", "presidents.json")["p"]
pres_names_set = {p["n"] for p in pres_list}

for f in sorted(glob.glob(os.path.join(SITE, "data", "studio", "[0-9]*.json"))):
    S = json.load(open(f, encoding="utf-8"))
    y = S["y"]
    H = J("data", "h", f"{y}.json") if y < 2024 else None
    C = S["c"]
    tpv = sum(c["pv"] for c in C)
    lead = max(C, key=lambda c: c["evr"])
    win_name = PRES_WINNER.get(y) or PRES_ALIAS.get(lead["n"], lead["n"])
    named = []
    full_cands = []
    for c in C:
        raw_n = PRES_ALIAS.get(c["n"], c["n"])
        raw_n = SURNAME_PRES.get((y, raw_n), raw_n)
        named.append(raw_n)
        if raw_n in TICKETS:
            continue
        partial = c["k"] == "O" or (c["n"] != raw_n and (y, c["n"]) in SURNAME_PRES)
        if partial or tpv <= 0 or c["pv"] <= 0:
            continue
        pid, disp = canonicalize_person(raw_n, "US", y, "P", pnorm(c["p"]))
        won = (raw_n == win_name)
        full_cands.append((disp, pnorm(c["p"]), c["pv"], won, pid))

    for disp, cp, cv, won, pid in full_cands:
        top_opp = next((x[0] for x in sorted(full_cands, key=lambda z: -z[2]) if x[4] != pid), "")
        add_entry(pid, disp, cp, cv, tpv, won, y, "P", "US", f"{y} President", opp=top_opp)

    # Closest Presidential popular vote (1824+)
    if y >= 1824 and len(full_cands) >= 2 and tpv > 0:
        w = next((x for x in full_cands if x[3]), None)
        others = sorted([x for x in full_cands if x != w], key=lambda x: -x[2])
        if w and others:
            ru = others[0]
            gap_v = w[2] - ru[2]
            closest_races.append({
                "y": y, "o": "P", "st": "US", "rl": f"{y} President",
                "w": w[0], "wp": w[1], "wv": w[2], "wpid": w[4],
                "r": ru[0], "rp": ru[1], "rv": ru[2], "rpid": ru[4],
                "t": tpv, "gv": gap_v, "gp": round(gap_v / tpv, 6),
            })

    # Per-state Presidential votes (for "Most popular person in each state")
    hst = H["st"] if H else None
    kk = [c["k"] for c in C]
    for st_row in S["st"]:
        sname, ab, kind, ev, _, wi = st_row[:6]
        if kind not in ("S", "D") or ab not in STATES:
            continue
        cand_pairs = []
        if y == 2024:
            x = next((v for v in res24.values() if v["n"] == sname), None)
            if x:
                cand_pairs = [(x["R"], "Donald Trump", "R"), (x["D"], "Kamala Harris", "D")]
        elif hst and sname in hst:
            x = hst[sname]
            if isinstance(x, dict):
                vv = x.get("v") or []
                if vv and not x.get("leg"):
                    for idx in range(min(len(vv), len(named))):
                        if named[idx] not in TICKETS and C[idx]["k"] != "O" and vv[idx] > 0:
                            cand_pairs.append((vv[idx], named[idx], pnorm(C[idx]["p"])))
            else:
                if "R" in kk and x[0] > 0:
                    ri = kk.index("R")
                    cand_pairs.append((x[0], named[ri], "R"))
                if "D" in kk and x[1] > 0:
                    di = kk.index("D")
                    cand_pairs.append((x[1], named[di], "D"))
        for cv, cn, cp in cand_pairs:
            pid, disp = canonicalize_person(cn, "US", y, "P", cp)
            if pid and cv > 0:
                add_entry(pid, disp, cp, int(cv), 0, False, y, "P", ab, f"{y} Pres ({ab})", is_pres_state=True)


# ---------------- 2. SENATE (1914-2026) & 3. GOVERNOR (1914-2026) ----------------
for off_code, fname, off_label in [("S", "senate.json", "Senate"), ("G", "gov.json", "Governor")]:
    hist = J("data", "cong", fname)["hist"]
    for y_str, races in sorted(hist.items(), key=lambda kv: int(kv[0])):
        y = int(y_str)
        # Group by (s, sp) and pick final round (ro=1 if present, else ro=0) so runoffs don't double-count lifetime votes
        by_slot = collections.defaultdict(list)
        for r in races:
            by_slot[(r["s"], r["sp"])].append(r)
        for (st, sp), rlist in sorted(by_slot.items()):
            fin = next((x for x in rlist if x["ro"] == 1), rlist[0])
            cands = fin.get("c", [])
            if not cands:
                continue
            tot = fin.get("t") or (sum(x[2] for x in cands) + fin.get("o", 0))
            if tot <= 1:
                continue
            sc = sorted(cands, key=lambda x: -x[2])
            win_c = sc[0]
            is_unopp = (len(sc) == 1) or (sc[1][2] == 0)
            rl = f"{y} {st} {off_label}{' (special)' if sp else ''}{' runoff' if fin['ro'] else ''}"
            sc_pids = []
            for idx, (nm, pt, v) in enumerate(sc):
                if v <= 0:
                    sc_pids.append((None, nm))
                    continue
                pid, disp = person_for(nm, st, y, off_code, pnorm(pt), rl)
                sc_pids.append((pid, disp))
                top_opp = sc[1][0] if idx == 0 and len(sc) > 1 else (sc[0][0] if idx > 0 else "")
                if pid:
                    add_entry(pid, disp, pnorm(pt), int(v), int(tot), idx == 0, y, off_code, st, rl, is_unopp=is_unopp, opp=top_opp)
            # Closest race (require >=2 candidates and non-trivial total votes)
            if len(sc) >= 2 and sc[1][2] > 0 and tot >= 1000:
                gap_v = sc[0][2] - sc[1][2]
                closest_races.append({
                    "y": y, "o": off_code, "st": st, "rl": rl,
                    "w": sc[0][0], "wp": pnorm(sc[0][1]), "wv": int(sc[0][2]), "wpid": sc_pids[0][0] or "",
                    "r": sc[1][0], "rp": pnorm(sc[1][1]), "rv": int(sc[1][2]), "rpid": sc_pids[1][0] or "",
                    "t": int(tot), "gv": int(gap_v), "gp": round(gap_v / tot, 6),
                })


# ---------------- 4. HOUSE OF REPRESENTATIVES (1788-2026 exact-vote districts) ----------------
for y in range(1788, 2027, 2):
    hp = os.path.join(SITE, "data", "cong", f"house{y}.json")
    if not os.path.exists(hp):
        continue
    hd = json.load(open(hp, encoding="utf-8"))["d"]
    for dk, v in sorted(hd.items()):
        if dk.startswith("DC"):
            continue
        st = dk.split("-")[0]
        dist_n = dk.split("-")[1]
        d_label = f"{st}-AL" if dist_n == "0" else dk
        cands = v.get("c", [])
        if not cands:
            continue
        # Skip percentage-only rows (v.get("w") >= 1) for vote totals & closest-by-votes
        if v.get("w"):
            continue
        tot = sum(x[2] for x in cands) + v.get("o", 0)
        if tot <= 1:
            continue
        n_seats = v.get("n", 1)
        win_idx = v.get("win", 0)
        is_unopp = (n_seats > 1) or (len(cands) == 1) or (cands[0][2] / tot >= 0.95)
        rl = f"{y} {d_label} House"
        c_pids = []
        for idx, (nm, pt, cv) in enumerate(cands):
            if cv <= 0:
                c_pids.append(None)
                continue
            pid, disp = person_for(nm, st, y, "H", pnorm(pt), rl)
            c_pids.append(pid)
            if pid:
                is_w = (idx < n_seats) if n_seats > 1 else (idx == win_idx)
                top_opp = cands[1][0] if idx == 0 and len(cands) > 1 else (cands[0][0] if idx > 0 else "")
                top_opp = re.sub(r"\s*[#*]+\s*", " ", top_opp).strip()
                add_entry(pid, disp, pnorm(pt), int(cv), int(tot), is_w, y, "H", st, rl, is_unopp=is_unopp, opp=top_opp)
        if n_seats == 1 and len(cands) >= 2 and tot >= 5000:
            w = cands[win_idx]
            others = sorted([(i, c) for i, c in enumerate(cands) if i != win_idx], key=lambda x: -x[1][2])
            if others and others[0][1][2] > 0:
                ru_i, ru = others[0]
                gap_v = w[2] - ru[2]
                if gap_v == 0 and y == 1944 and st == "MN" and dist_n == "6":
                    continue  # Known Tamas source typo (Knutson won MN-6 by >25k votes)
                closest_races.append({
                    "y": y, "o": "H", "st": st, "rl": rl,
                    "w": re.sub(r"\s*[#*]+\s*", " ", w[0]).strip(), "wp": pnorm(w[1]), "wv": int(w[2]), "wpid": c_pids[win_idx] or "",
                    "r": re.sub(r"\s*[#*]+\s*", " ", ru[0]).strip(), "rp": pnorm(ru[1]), "rv": int(ru[2]), "rpid": c_pids[ru_i] or "",
                    "t": int(tot), "gv": int(gap_v), "gp": round(gap_v / tot, 6),
                })


# ---------------- 5. STATEWIDE EXECUTIVE RACES (AG, SoS, Treasurer, Lt Gov, Auditor, etc.) ----------------
SW_LABELS = {
    "AG": "AG", "SOS": "SoS", "TR": "Treas", "LG": "Lt Gov", "AUD": "Auditor",
    "AGC": "Ag Comm", "INS": "Ins Comm", "LAB": "Labor", "SUP": "Supt",
}
sw_path = os.path.join(SITE, "data", "statewide_races.json")
sw_count = 0
if os.path.exists(sw_path):
    sw_data = json.load(open(sw_path, encoding="utf-8"))
    for r in sw_data.get("races", []):
        y, st, oc = r["y"], r["st"], r["o"]
        cands = r.get("c", [])
        if not cands:
            continue
        tot = r.get("t") or sum(x[2] for x in cands)
        if tot <= 100:
            continue
        sc = sorted(cands, key=lambda x: -x[2])
        is_unopp = (len(sc) == 1) or (sc[1][2] == 0) or (sc[0][2] / tot >= 0.95)
        olbl = SW_LABELS.get(oc, oc)
        rl = f"{y} {st} {olbl}{' (special)' if r.get('sp') else ''}"
        sc_pids = []
        for idx, (nm, pt, v) in enumerate(sc):
            if v <= 0:
                sc_pids.append(None)
                continue
            pid, disp = person_for(nm, st, y, oc, pnorm(pt), rl)
            sc_pids.append(pid)
            top_opp = sc[1][0] if idx == 0 and len(sc) > 1 else (sc[0][0] if idx > 0 else "")
            if pid:
                add_entry(pid, disp, pnorm(pt), int(v), int(tot), idx == 0, y, oc, st, rl, is_unopp=is_unopp, opp=top_opp)
        if len(sc) >= 2 and sc[1][2] > 0 and tot >= 1000:
            gap_v = sc[0][2] - sc[1][2]
            closest_races.append({
                "y": y, "o": oc, "st": st, "rl": rl,
                "w": sc[0][0], "wp": pnorm(sc[0][1]), "wv": int(sc[0][2]), "wpid": sc_pids[0] or "",
                "r": sc[1][0], "rp": pnorm(sc[1][1]), "rv": int(sc[1][2]), "rpid": sc_pids[1] or "",
                "t": int(tot), "gv": int(gap_v), "gp": round(gap_v / tot, 6),
            })
        sw_count += 1
print(f"Loaded {sw_count:,} statewide executive races into build_records_all.py")


# ---------------- Split namesakes by gap, then record every race ----------------
MAX_GAP = 30       # this many years between races means two people...
MAX_GAP_MID = 20   # ...or this many, when the middle initials also disagree

def middles(name):
    n = re.sub(r"\([^)]*\)|\"[^\"]*\"", " ", str(name)).replace("'", "")
    n = unicodedata.normalize("NFKD", n).encode("ascii", "ignore").decode().lower()
    ts = [x for x in re.sub(r"[^a-z ]", " ", n).split() if x not in ("jr", "sr", "ii", "iii", "iv")]
    return {x[0] for x in ts[1:-1]}

def split_eras():
    """{(pid, year): new pid} for state-scoped names whose races are too far apart to be one person.
    The stretch with the most votes keeps the plain id; the others get '~<first year>'."""
    runs = collections.defaultdict(list)
    for a, k in entries:
        if a[0] and a[3] > 0 and a[7] != "P" and not a[0].startswith("NAT:"):
            runs[a[0]].append((a[6], a[3], RAW_NAME.get((a[0], a[9]), a[1])))
    out = {}
    for pid, rs in runs.items():
        if pid in LONG_GAP:
            continue
        rs.sort(key=lambda r: r[0])
        eras = [[rs[0]]]
        for i in range(1, len(rs)):
            y0, y1 = rs[i - 1][0], rs[i][0]
            cut = y1 - y0 >= MAX_GAP
            if not cut and y1 - y0 >= MAX_GAP_MID:
                m0 = set().union(*(middles(r[2]) for r in rs[:i] if y0 - r[0] <= 10))
                m1 = set().union(*(middles(r[2]) for r in rs[i:] if r[0] - y1 <= 10))
                cut = bool(m0 and m1 and not m0 & m1)
            if cut:
                eras.append([])
            eras[-1].append(rs[i])
        if len(eras) > 1:
            main = max(eras, key=lambda e: sum(r[1] for r in e))
            for e in eras:
                if e is not main:
                    for r in e:
                        out[(pid, r[0])] = f"{pid}~{e[0][0]}"
    return out

ERA_OF = split_eras()
for a, k in entries:
    npid = ERA_OF.get((a[0], a[6]))
    if npid and a[7] != "P":
        if " " in a[0].split(":", 2)[2]:   # a famous person's name was put on this namesake: go back to the source's
            a = (a[0], re.sub(r"\s*[#*]+\s*", " ", str(RAW_NAME.get((a[0], a[9]), a[1]))).strip()) + a[2:]
        a = (npid,) + a[1:]
    record_entry(*a, **k)
for x in closest_races:
    if x["o"] != "P":
        for f in ("wpid", "rpid"):
            x[f] = ERA_OF.get((x[f], x["y"]), x[f])
print(f"Split {len({p.split('~')[0] for p in ERA_OF.values()}):,} shared names into separate people by era")


# ---------------- Build Final Compact Output ----------------
ALL_OFF_NAMES = {
    "P": "Pres", "S": "Sen", "G": "Gov", "H": "House",
    "AG": "AG", "SOS": "SoS", "LG": "Lt Gov", "TR": "Treas",
    "AUD": "Auditor", "AGC": "Ag Comm", "INS": "Ins Comm", "LAB": "Labor", "SUP": "Supt",
}
ALL_OFF_ORDER = ("P", "S", "G", "H", "AG", "SOS", "LG", "TR", "AUD", "AGC", "INS", "LAB", "SUP")
SW_CODES = {"AG", "SOS", "LG", "TR", "AUD", "AGC", "INS", "LAB", "SUP"}

def career_ladder(races):
    """Chronological distinct office progression, e.g. 'AG → Gov' or 'SoS → Gov → AG → Gov'."""
    sr = sorted(races, key=lambda x: (x[0], 0 if x[1] in SW_CODES else 1))
    seq = []
    for r in sr:
        lbl = ALL_OFF_NAMES.get(r[1], r[1])
        if not seq or seq[-1] != lbl:
            seq.append(lbl)
    return " → ".join(seq)

def summarize_person(p):
    pty = p["p_cnt"].most_common(1)[0][0] if p["p_cnt"] else "I"
    yrs = sorted(set(p["yrs"]))
    yr_str = f"{yrs[0]}–{yrs[-1]}" if len(yrs) > 1 else str(yrs[0])
    off_parts = [f"{ALL_OFF_NAMES[k]} ({p['offs'][k]})" for k in ALL_OFF_ORDER if p["offs"][k]]
    st_top = p["states"].most_common(1)[0][0] if p["states"] else "US"
    if p["offs"]["P"]:
        st_top = "US"
    distinct_offs = len([k for k in ALL_OFF_ORDER if p["offs"][k]])
    has_sw = 1 if any(p["offs"][k] for k in SW_CODES) else 0
    races_sorted = sorted(p["races"], key=lambda r: (r[0], 0 if r[1] in SW_CODES else (1 if r[1] == "H" else 2)))
    return {
        "pid": p["id"],
        "n": p["n"],
        "p": pty,
        "st": st_top,
        "pv": p["pv"],
        "tv": p["tv"],
        "sh": round(p["pv"] / p["tv"], 5) if p["tv"] else 0,
        "cpv": p["c_pv"],
        "ctv": p["c_tv"],
        "csh": round(p["c_pv"] / p["c_tv"], 5) if p["c_tv"] else 0,
        "runs": p["runs"],
        "wins": p["wins"],
        "cruns": p["c_runs"],
        "hasP": 1 if p["offs"]["P"] else 0,
        "hasSW": has_sw,
        "doffs": distinct_offs,
        "ladder": career_ladder(races_sorted),
        "offs": ", ".join(off_parts),
        "span": yr_str,
        "tl": [[r[0], r[5], r[1], r[7]] for r in races_sorted],
    }

all_p = [summarize_person(p) for p in persons.values()]

# 1. Lifetime total votes: top 120 overall + top 120 non-presidential + top 80 with statewide office
top_life_all = sorted(all_p, key=lambda x: -x["pv"])[:120]
top_life_nonp = sorted([x for x in all_p if not x["hasP"]], key=lambda x: -x["pv"])[:120]
top_life_sw = sorted([x for x in all_p if x["hasSW"]], key=lambda x: -x["pv"])[:80]
seen_n = set()
life_votes = []
for x in top_life_all + top_life_nonp + top_life_sw:
    k = (x["n"], x["st"], x["pv"])
    if k not in seen_n:
        seen_n.add(k)
        life_votes.append(x)
life_votes.sort(key=lambda x: -x["pv"])
# Strip tl from non-leaderboard lists to keep records_all.json lean
for x in all_p:
    if x not in life_votes:
        x.pop("tl", None)

# 2. Lifetime %: top candidates with >=3 runs (both all-races share and contested-only share!)
pct_pool_all = sorted([x for x in all_p if x["runs"] >= 3 and x["tv"] >= 50000], key=lambda x: -x["sh"])[:80]
pct_pool_con = sorted([x for x in all_p if x["cruns"] >= 3 and x["ctv"] >= 100000], key=lambda x: -x["csh"])[:80]
pct_pool_6 = sorted([x for x in all_p if x["cruns"] >= 6 and x["ctv"] >= 200000], key=lambda x: -x["csh"])[:60]
seen_p = set()
life_pct = []
for x in pct_pool_all + pct_pool_con + pct_pool_6:
    k = (x["n"], x["st"], x["pv"])
    if k not in seen_p:
        seen_p.add(k)
        life_pct.append(x)

# 3. Most career wins / runs (top 60)
most_wins = sorted(all_p, key=lambda x: (-x["wins"], -x["pv"]))[:60]

# 4. Most lifetime votes without ever winning (top 60 overall + top 40 non-pres)
never_won = [x for x in all_p if x["wins"] == 0]
most_lost = sorted(never_won, key=lambda x: -x["pv"])[:60]

# 5. Closest elections by % (top 60 overall + top 40 per office so every filter tab is rich!)
closest_sorted = sorted(closest_races, key=lambda x: (abs(x["gp"]), abs(x["gv"])))
closest_keep = []
seen_cl = set()
for grp in [
    closest_sorted[:60],
    [x for x in closest_sorted if x["o"] == "P"][:40],
    [x for x in closest_sorted if x["o"] == "S"][:50],
    [x for x in closest_sorted if x["o"] == "G"][:50],
    [x for x in closest_sorted if x["o"] == "H"][:50],
    [x for x in closest_sorted if x["o"] in SW_CODES][:50],
]:
    for x in grp:
        k = (x["y"], x["o"], x["rl"])
        if k not in seen_cl:
            seen_cl.add(k)
            closest_keep.append(x)
closest_keep.sort(key=lambda x: (abs(x["gp"]), abs(x["gv"])))

# 6. Biggest single-election vote totals (top 50 per office)
single_sorted = sorted(single_cands, key=lambda x: -x["v"])
single_keep = []
seen_sg = set()
for grp in [
    single_sorted[:50],
    [x for x in single_sorted if x["o"] == "S"][:50],
    [x for x in single_sorted if x["o"] == "G"][:50],
    [x for x in single_sorted if x["o"] == "H"][:50],
    [x for x in single_sorted if x["o"] in SW_CODES][:50],
]:
    for x in grp:
        k = (x["y"], x["o"], x["rl"], x["n"])
        if k not in seen_sg:
            seen_sg.add(k)
            single_keep.append(dict(x))
single_keep.sort(key=lambda x: -x["v"])

# 6b. Biggest Career Climbers (politicians who ran across 2+ distinct offices, prioritizing 3+ or statewide->higher!)
climbers_pool = [x for x in all_p if x["doffs"] >= 2 and x["wins"] >= 1]
climbers_top = sorted(climbers_pool, key=lambda x: (-x["doffs"], -x["hasSW"], -x["pv"]))[:80]
climbers_sw = sorted([x for x in climbers_pool if x["hasSW"]], key=lambda x: (-x["doffs"], -x["pv"]))[:80]
climbers_keep = []
seen_cb = set()
for x in climbers_top + climbers_sw:
    if x["pid"] not in seen_cb:
        seen_cb.add(x["pid"])
        climbers_keep.append(x)
climbers_keep.sort(key=lambda x: (-x["doffs"], -x["pv"]))

# 7. Most popular person by total votes in EACH state (all 50 states + DC)
state_top = []
for st_po, st_name in sorted(STATES.items(), key=lambda kv: kv[1]):
    sp_map = state_person.get(st_po, {})
    def top_list(field):
        ranked = sorted([(v[field], pid, v) for pid, v in sp_map.items() if v[field] > 0], key=lambda x: -x[0])[:5]
        out = []
        for votes, pid, rec in ranked:
            p = persons.get(pid)
            nm = p["n"] if p else pid.split(":")[-1]
            pty = p["p_cnt"].most_common(1)[0][0] if p and p["p_cnt"] else "I"
            offs = ", ".join(f"{ALL_OFF_NAMES[k]} ({rec['offs'][k]})" for k in ALL_OFF_ORDER if rec["offs"][k] and (field == "all_v" or k != "P"))
            yrs = sorted(set(rec["yrs"]))
            span = f"{yrs[0]}–{yrs[-1]}" if len(yrs) > 1 else str(yrs[0])
            out.append({"pid": pid, "n": nm, "p": pty, "v": votes, "offs": offs, "span": span})
        return out
    state_top.append({
        "ab": st_po,
        "n": st_name,
        "all": top_list("all_v"),
        "loc": top_list("loc_v"),
    })

out_obj = {
    "life_votes": life_votes,
    "life_pct": life_pct,
    "most_wins": most_wins,
    "most_lost": most_lost,
    "closest": closest_keep,
    "single": single_keep,
    "climbers": climbers_keep,
    "state_top": state_top,
    "sw_count": sw_count,
}
out_path = os.path.join(SITE, "data", "records_all.json")
json.dump(out_obj, open(out_path, "w", encoding="utf-8"), separators=(",", ":"), ensure_ascii=False)
print(f"Wrote {out_path} ({os.path.getsize(out_path) / 1024:.1f} KB)")

# 8. Build searchable Politician Career & Advancement Index (data/politicians.json)
# Include every pid referenced in records_all.json PLUS every politician who ran in 2+ races,
# won any statewide/federal executive/Senate/Governor race, or received >= 200,000 lifetime votes.
ref_pids = set()
for lst in (life_votes, life_pct, most_wins, most_lost, climbers_keep):
    for x in lst: ref_pids.add(x["pid"])
for x in single_keep:
    if x.get("pid"): ref_pids.add(x["pid"])
for x in closest_keep:
    if x.get("wpid"): ref_pids.add(x["wpid"])
    if x.get("rpid"): ref_pids.add(x["rpid"])
for s in state_top:
    for c in s["all"] + s["loc"]:
        if c.get("pid"): ref_pids.add(c["pid"])

pol_index = {}
for pid, p in persons.items():
    has_big_win = p["wins"] >= 1 and any(p["offs"][k] for k in {"P", "S", "G"} | SW_CODES)
    distinct_offs = len([k for k in ALL_OFF_ORDER if p["offs"][k]])
    if pid in ref_pids or has_big_win or distinct_offs >= 2 or (p["runs"] >= 2 and p["pv"] >= 100000) or p["pv"] >= 250000:
        pty = p["p_cnt"].most_common(1)[0][0] if p["p_cnt"] else "I"
        st_top = "US" if p["offs"]["P"] else (p["states"].most_common(1)[0][0] if p["states"] else "US")
        races_sorted = sorted(p["races"], key=lambda r: (r[0], 0 if r[1] in SW_CODES else (1 if r[1] == "H" else 2)))
        pol_index[pid] = {
            "n": p["n"],
            "p": pty,
            "st": st_top,
            "pv": p["pv"],
            "tv": p["tv"],
            "w": p["wins"],
            "r": p["runs"],
            "l": career_ladder(races_sorted),
            "g": races_sorted,
        }
pol_path = os.path.join(SITE, "data", "politicians.json")
json.dump(pol_index, open(pol_path, "w", encoding="utf-8"), separators=(",", ":"), ensure_ascii=False)
print(f"Wrote {pol_path} ({len(pol_index):,} politicians, {os.path.getsize(pol_path) / 1024:.1f} KB)")

print("\n=== TOP 15 LIFETIME VOTES (ALL OFFICES) ===")
for i, x in enumerate(life_votes[:15], 1):
    print(f"  {i:2d}. {x['n']:24s} ({x['p']}) {x['pv']:>13,} | {x['offs']} ({x['span']})")

print("\n=== TOP 15 LIFETIME VOTES (NON-PRESIDENTIAL) ===")
for i, x in enumerate([x for x in life_votes if not x["hasP"]][:15], 1):
    print(f"  {i:2d}. {x['n']:24s} ({x['p']}, {x['st']}) {x['pv']:>12,} | {x['offs']} ({x['span']})")

print("\n=== TOP 12 LIFETIME % (CONTESTED 4+ RACES) ===")
for i, x in enumerate(sorted([x for x in life_pct if x["cruns"] >= 4], key=lambda x: -x["csh"])[:12], 1):
    print(f"  {i:2d}. {x['n']:24s} ({x['p']}, {x['st']}) {x['csh']*100:5.1f}% | {x['cruns']} contested ({x['offs']}, {x['span']})")

print("\n=== TOP 15 CLOSEST ELECTIONS BY % (ALL OFFICES) ===")
for i, x in enumerate(closest_keep[:15], 1):
    print(f"  {i:2d}. {x['rl']:26s} {x['w']} ({x['wp']}) over {x['r']} ({x['rp']}): {x['gp']*100:+.4f}% ({x['gv']:+,} / {x['t']:,})")

print("\n=== SAMPLE STATE #1 MOST POPULAR PERSON (ALL vs STATE-ONLY) ===")
for s in state_top:
    if s["ab"] in ("CA", "TX", "NY", "FL", "MA", "VT", "WV", "HI", "IA", "OH", "PA", "NC", "AZ", "VA", "IL"):
        a = s["all"][0] if s["all"] else {}
        l = s["loc"][0] if s["loc"] else {}
        print(f"  {s['ab']}: ALL={a.get('n')} ({a.get('v',0):,}, {a.get('offs')})  |  LOCAL={l.get('n')} ({l.get('v',0):,}, {l.get('offs')})")
