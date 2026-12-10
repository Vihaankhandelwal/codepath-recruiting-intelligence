"""Employer sponsors: location parsing and hub matching."""
import pandas as pd

import sponsors as sp

SCORED = pd.DataFrame({"name": ["Hub A", "Hub B"], "city": ["Austin", "Kennesaw"], "state": ["TX", "GA"],
                       "lat": [30.27, 34.02], "lon": [-97.74, -84.62]})


def test_parse_common_formats():
    t = sp.lookup_table(SCORED)
    p = lambda s: [x[:2] for x in sp.parse_location(s, t)]
    assert p("Hybrid - New York, NY") == [("new york", "NY")]
    assert p("San Francisco, CA, US; Remote, US") == [("san francisco", "CA"), ("remote", None)]
    assert p("San Francisco, New York City, Seattle") == [("san francisco", "CA"), ("new york", "NY"), ("seattle", "WA")]
    assert p("Cary,North Carolina,United States") == [("cary", "NC")]
    assert p("Austin, Texas") == [("austin", "TX")]
    assert p("London, United Kingdom") == [] and p("Remote - Canada") == []
    assert p("Kennesaw, GA") == [("kennesaw", "GA")]          # a college city from the Scorecard table


def test_match_counts_employers_within_radius_and_remote_separately():
    t = sp.lookup_table(SCORED)
    hubs = SCORED[["name", "city", "state", "lat", "lon"]]
    posts = pd.DataFrame({"company": ["acme", "acme", "beta", "gamma"], "role": ["Web"] * 4,
                          "title": ["Intern", "New grad", "Intern", "Intern"],
                          "location": ["Austin, TX", "Round Rock, TX; Remote, US", "Atlanta, GA", "Seattle, WA"]})
    t[("round rock", "TX")] = (30.51, -97.68)
    emp, remote, placed = sp.match(posts, hubs, t, radius=50)
    assert set(zip(emp.hub, emp.company)) == {("Hub A", "Acme"), ("Hub B", "Beta")}   # board slugs shown as names
    assert emp[emp.company == "Acme"].postings.iloc[0] == 2
    assert remote == ["Acme"] and placed == 4


def test_display_names_for_board_slugs():
    assert sp.display_name("doordashusa") == "DoorDash" and sp.display_name("scaleai") == "Scale AI"
    assert sp.display_name("newco") == "Newco" and sp.display_name("OpenAI") == "OpenAI"
