"""
Employer sponsors for each regional hub: who hires early-career tech talent near the colleges CodePath should sign?

CodePath's regional model pairs colleges with local employers (its E3 program and 2026 roadmap). For each hub the
portfolio optimizer picks, this lists the employers with open internship and new-grad tech postings within the hub
radius, using the live job boards the skills radar already pulls, plus the size of the metro's software job market
(BLS). The result is a pitch package per hub: the colleges, the employers who could sponsor, and the local pipeline.

Posting locations are free text ("San Francisco, CA, US; Remote, US"); they are split, cleaned and placed with a
lookup of U.S. college cities (from College Scorecard) plus major tech cities. Postings outside the U.S. are dropped,
and remote U.S. postings are counted separately because they can sponsor any hub.

Usage: python3 sponsors.py --out data/sponsors     (after portfolio.py and skills_radar.py)
"""
import argparse
import re
from pathlib import Path

import pandas as pd

from portfolio import miles_matrix

TECH_CITIES = {  # cities that host tech offices but few or no colleges in the Scorecard file
    ("mountain view", "CA"): (37.386, -122.084), ("foster city", "CA"): (37.559, -122.271), ("san mateo", "CA"): (37.563, -122.326),
    ("palo alto", "CA"): (37.442, -122.143), ("menlo park", "CA"): (37.453, -122.182), ("sunnyvale", "CA"): (37.369, -122.036),
    ("redwood city", "CA"): (37.485, -122.236), ("san francisco", "CA"): (37.775, -122.419), ("san jose", "CA"): (37.338, -121.886),
    ("new york", "NY"): (40.713, -74.006), ("brooklyn", "NY"): (40.678, -73.944), ("seattle", "WA"): (47.606, -122.332),
    ("bellevue", "WA"): (47.610, -122.201), ("washington", "DC"): (38.907, -77.037), ("denver", "CO"): (39.739, -104.990),
    ("austin", "TX"): (30.267, -97.743), ("dallas", "TX"): (32.777, -96.797), ("houston", "TX"): (29.760, -95.370),
    ("boston", "MA"): (42.360, -71.059), ("cambridge", "MA"): (42.373, -71.110), ("chicago", "IL"): (41.878, -87.630),
    ("los angeles", "CA"): (34.052, -118.244), ("san diego", "CA"): (32.716, -117.161), ("irvine", "CA"): (33.684, -117.826),
    ("pittsburgh", "PA"): (40.440, -79.996), ("philadelphia", "PA"): (39.952, -75.165), ("atlanta", "GA"): (33.749, -84.388),
    ("miami", "FL"): (25.762, -80.192), ("raleigh", "NC"): (35.780, -78.639), ("charlotte", "NC"): (35.227, -80.843),
    ("salt lake city", "UT"): (40.761, -111.891), ("phoenix", "AZ"): (33.448, -112.074), ("tempe", "AZ"): (33.426, -111.940),
    ("scottsdale", "AZ"): (33.494, -111.926), ("portland", "OR"): (45.515, -122.679), ("madison", "WI"): (43.073, -89.401),
    ("arlington", "VA"): (38.880, -77.107), ("reston", "VA"): (38.958, -77.357), ("mclean", "VA"): (38.934, -77.177),
    ("south san francisco", "CA"): (37.654, -122.408), ("cary", "NC"): (35.792, -78.781), ("durham", "NC"): (35.994, -78.899),
    ("santa monica", "CA"): (34.019, -118.491), ("santa clara", "CA"): (37.354, -121.955), ("oakland", "CA"): (37.804, -122.271),
    ("jersey city", "NJ"): (40.718, -74.043), ("nashville", "TN"): (36.163, -86.781), ("columbus", "OH"): (39.961, -82.999),
    ("minneapolis", "MN"): (44.978, -93.265), ("detroit", "MI"): (42.331, -83.046), ("ann arbor", "MI"): (42.281, -83.743),
    ("san antonio", "TX"): (29.424, -98.494), ("orlando", "FL"): (28.538, -81.379), ("tampa", "FL"): (27.951, -82.457),
    ("las vegas", "NV"): (36.170, -115.140), ("baltimore", "MD"): (39.290, -76.612), ("st. louis", "MO"): (38.627, -90.199),
}
ALIASES = {"new york city": "new york", "nyc": "new york", "sf": "san francisco", "sf bay area": "san francisco",
           "bay area": "san francisco", "d.c.": "washington", "dc": "washington", "la": "los angeles"}
STATES = {"alabama": "AL", "alaska": "AK", "arizona": "AZ", "arkansas": "AR", "california": "CA", "colorado": "CO",
          "connecticut": "CT", "delaware": "DE", "florida": "FL", "georgia": "GA", "hawaii": "HI", "idaho": "ID",
          "illinois": "IL", "indiana": "IN", "iowa": "IA", "kansas": "KS", "kentucky": "KY", "louisiana": "LA",
          "maine": "ME", "maryland": "MD", "massachusetts": "MA", "michigan": "MI", "minnesota": "MN", "mississippi": "MS",
          "missouri": "MO", "montana": "MT", "nebraska": "NE", "nevada": "NV", "new hampshire": "NH", "new jersey": "NJ",
          "new mexico": "NM", "new york": "NY", "north carolina": "NC", "north dakota": "ND", "ohio": "OH", "oklahoma": "OK",
          "oregon": "OR", "pennsylvania": "PA", "rhode island": "RI", "south carolina": "SC", "south dakota": "SD",
          "tennessee": "TN", "texas": "TX", "utah": "UT", "vermont": "VT", "virginia": "VA", "washington": "WA",
          "west virginia": "WV", "wisconsin": "WI", "wyoming": "WY", "district of columbia": "DC"}
ABBR = set(STATES.values())
FOREIGN = re.compile(r"\b(united kingdom|uk|london|dublin|ireland|toronto|canada|vancouver|singapore|india|bangalore|"
                     r"bengaluru|germany|berlin|paris|france|amsterdam|netherlands|tokyo|japan|sydney|australia|"
                     r"mexico|brazil|poland|warsaw|tel aviv|israel|spain|madrid|barcelona|zurich|switzerland)\b", re.I)


def lookup_table(scored: pd.DataFrame) -> dict:
    t = scored.dropna(subset=["lat", "lon"]).groupby([scored.city.str.lower().str.strip(), "state"])[["lat", "lon"]].mean()
    table = {k: (float(v.lat), float(v.lon)) for k, v in t.iterrows()}
    table.update(TECH_CITIES)
    return table


def parse_location(text: str, table: dict) -> list:
    """Free-text posting location -> list of ('remote', None) or (city, state, lat, lon)."""
    out = []
    for part in re.split(r";|•|\||\s/\s|\bor\b|\band\b", str(text or "")):
        p = re.sub(r"\((hq|remote|hybrid)[^)]*\)|\b(hybrid|in-office|onsite|on-site)\b\s*[-:]?", "", part, flags=re.I).strip(" -,")
        p = re.sub(r",?\s*(usa|us|united states( of america)?)\.?$", "", p, flags=re.I).strip(" ,")
        if not p:
            continue
        if re.search(r"\bremote\b", p, re.I):
            if not FOREIGN.search(p):
                out.append(("remote", None))
            continue
        if FOREIGN.search(p):
            continue
        p = re.sub(r"^washington,?\s*d\.?c\.?$", "washington, DC", p, flags=re.I)
        p = re.sub(r"\s*-\s*\w*\d+\w*$", "", p)  # "San Francisco - SF9" -> office code dropped
        m = re.match(r"^([A-Za-z .'-]+?),\s*([A-Za-z .]+)$", p)
        city, st = (m.group(1), m.group(2).strip()) if m else (p, "")
        st = st.upper() if st.upper() in ABBR else STATES.get(st.lower(), "")
        city = city.lower().strip()
        if st and (city, st) in table:
            out.append((city, st, *table[(city, st)]))
        else:
            # "San Francisco, New York City, Seattle" or "Cary,North Carolina,United States": try each comma token
            toks = [ALIASES.get(t.strip().lower(), t.strip().lower()) for t in re.split(r",", p) if t.strip()]
            toks = [re.sub(r"\s+hq$", "", t) for t in toks]
            if len(toks) >= 2 and toks[1].upper() in ABBR | set(STATES.values()) or (len(toks) >= 2 and toks[1] in STATES):
                key = (toks[0], toks[1].upper() if toks[1].upper() in ABBR else STATES[toks[1]])
                if key in table:
                    out.append((key[0], key[1], *table[key])); continue
            for t in toks:
                hits = [k for k in TECH_CITIES if k[0] == t]
                if len(hits) == 1:
                    out.append((t, hits[0][1], *TECH_CITIES[hits[0]]))
    return out


# Job-board slugs (greenhouse/lever account names) -> company names people recognize
DISPLAY_NAMES = {
    "affirm": "Affirm", "appian": "Appian", "axon": "Axon", "braze": "Braze", "brex": "Brex", "cloudflare": "Cloudflare",
    "coinbase": "Coinbase", "databricks": "Databricks", "datadog": "Datadog", "doordashusa": "DoorDash", "duolingo": "Duolingo",
    "epicgames": "Epic Games", "figma": "Figma", "imc": "IMC Trading", "jumptrading": "Jump Trading", "lyft": "Lyft",
    "matchgroup": "Match Group", "mongodb": "MongoDB", "palantir": "Palantir", "pinterest": "Pinterest",
    "purestorage": "Pure Storage", "redventures": "Red Ventures", "robinhood": "Robinhood", "roblox": "Roblox",
    "rubrik": "Rubrik", "samsara": "Samsara", "scaleai": "Scale AI", "spotify": "Spotify", "stripe": "Stripe",
    "verkada": "Verkada", "waymo": "Waymo", "zoox": "Zoox",
}


def display_name(slug) -> str:
    s = str(slug)
    return DISPLAY_NAMES.get(s.lower(), s if any(c.isupper() for c in s) else s.title())


def hubs_from_portfolio(scen: pd.DataFrame, scored: pd.DataFrame, k=10, radius=50, weight=1.0) -> pd.DataFrame:
    r = scen[(scen.k == k) & (scen.radius_mi == radius) & (scen.mission_weight == weight)].iloc[0]
    names = r.colleges.split(" | ")
    h = scored[scored.name.isin(names)][["name", "city", "state", "lat", "lon"]].drop_duplicates("name")
    return h.set_index("name").loc[names].reset_index()


def match(postings: pd.DataFrame, hubs: pd.DataFrame, table: dict, radius=50):
    rows, remote = [], []
    for _, p in postings.iterrows():
        for loc in parse_location(p.location, table):
            if loc[0] == "remote":
                remote.append(display_name(p.company))
            else:
                rows.append({**p.to_dict(), "city": loc[0].title(), "state": loc[1], "lat": loc[2], "lon": loc[3]})
    pl = pd.DataFrame(rows)
    out = []
    if len(pl):
        d = miles_matrix(hubs.lat.to_numpy(), hubs.lon.to_numpy(), pl.lat.to_numpy(), pl.lon.to_numpy())
        for i, h in hubs.iterrows():
            near = pl[d[i] <= radius].copy()
            near["miles"] = d[i][d[i] <= radius]
            for co, g in near.groupby("company"):
                out.append({"hub": h["name"], "company": display_name(co), "postings": g.drop_duplicates(["title"]).shape[0],
                            "roles": "; ".join(sorted(g.role.unique())), "example_title": g.title.iloc[0],
                            "where": f"{g.sort_values('miles').city.iloc[0]}, {g.sort_values('miles').state.iloc[0]}",
                            "miles": round(float(g.miles.min()))})
    emp = pd.DataFrame(out, columns=["hub", "company", "postings", "roles", "example_title", "where", "miles"])
    return emp.sort_values(["hub", "postings"], ascending=[True, False]), sorted(set(remote)), len(pl)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[1])
    ap.add_argument("--scored", default="data/all_scored.csv")
    ap.add_argument("--postings", default="data/skills_postings.csv")
    ap.add_argument("--portfolio", default="data/portfolio/scenarios.csv")
    ap.add_argument("--jobs", default="data/job_market.csv")
    ap.add_argument("--out", default="data/sponsors")
    a = ap.parse_args()
    scored, postings = pd.read_csv(a.scored), pd.read_csv(a.postings)
    table = lookup_table(scored)
    hubs = hubs_from_portfolio(pd.read_csv(a.portfolio), scored)
    emp, remote, placed = match(postings, hubs, table)
    summ = hubs.copy()
    summ["employers_nearby"] = summ.name.map(emp.groupby("hub").company.nunique()).fillna(0).astype(int)
    summ["postings_nearby"] = summ.name.map(emp.groupby("hub").postings.sum()).fillna(0).astype(int)
    if Path(a.jobs).exists():
        j = pd.read_csv(a.jobs)[["name", "metro", "tech_jobs"]]
        summ = summ.merge(j, on="name", how="left")
    summ["remote_employers"] = len(remote)
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    emp.to_csv(out / "hub_employers.csv", index=False)
    summ.to_csv(out / "hub_summary.csv", index=False)
    pd.DataFrame({"company": remote}).to_csv(out / "remote_employers.csv", index=False)
    print(f"{placed} U.S. posting locations placed; {len(emp)} hub-employer pairs; {len(remote)} employers with remote U.S. roles")


if __name__ == "__main__":
    main()
