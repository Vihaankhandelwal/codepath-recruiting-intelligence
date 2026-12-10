"""Funder prospects: parsing real 990-PF / Schedule I XML layouts and the link-prediction ranking."""
import io
import zipfile

import pandas as pd

import funders as fu

NS = 'xmlns="http://www.irs.gov/efile"'


def pf(ein, name, state, grants, year="2024"):
    g = "".join(f"<GrantOrContributionPdDurYrGrp><RecipientBusinessName><BusinessNameLine1Txt>{r}</BusinessNameLine1Txt>"
                f"</RecipientBusinessName><GrantOrContributionPurposeTxt>General support</GrantOrContributionPurposeTxt>"
                f"<Amt>{a}</Amt></GrantOrContributionPdDurYrGrp>" for r, a in grants)
    return (f'<Return {NS}><ReturnHeader><TaxYr>{year}</TaxYr><Filer><EIN>{ein}</EIN><BusinessName><BusinessNameLine1Txt>{name}'
            f'</BusinessNameLine1Txt></BusinessName><USAddress><StateAbbreviationCd>{state}</StateAbbreviationCd></USAddress></Filer>'
            f'</ReturnHeader><ReturnData><IRS990PF><SupplementaryInformationGrp>{g}<TotalGrantOrContriPdDurYrAmt>5000000'
            f'</TotalGrantOrContriPdDurYrAmt></SupplementaryInformationGrp></IRS990PF></ReturnData></Return>').encode()


def sched_i(ein, name, grants):
    rows = "".join(f"<RecipientTable><RecipientEIN>{e}</RecipientEIN><RecipientBusinessName><BusinessNameLine1Txt>{r}"
                   f"</BusinessNameLine1Txt></RecipientBusinessName><CashGrantAmt>{a}</CashGrantAmt>"
                   f"<PurposeOfGrantTxt>Scholarships</PurposeOfGrantTxt></RecipientTable>" for r, e, a in grants)
    return (f'<Return {NS}><ReturnHeader><TaxYr>2024</TaxYr><Filer><EIN>{ein}</EIN><BusinessName><BusinessNameLine1Txt>{name}'
            f'</BusinessNameLine1Txt></BusinessName><USAddress><StateAbbreviationCd>CA</StateAbbreviationCd></USAddress></Filer>'
            f'</ReturnHeader><ReturnData><IRS990/><IRS990ScheduleI>{rows}</IRS990ScheduleI></ReturnData></Return>').encode()


def test_parse_pf_and_schedule_i():
    g = fu.parse_return(pf("111", "Example Fdn", "NY", [("CODEPATH ORG", "250,000"), ("Girls Who Code Inc", "50000"), ("City Museum", "9")]))
    assert {(x["grantee"], x["amount"]) for x in g} == {("CodePath", 250000.0), ("Girls Who Code", 50000.0)}
    assert g[0]["funder"] == "Example Fdn" and g[0]["form"] == "990-PF" and g[0]["total_giving"] == 5000000
    s = fu.parse_return(sched_i("222", "Tech Charity", [("Some Org", "815338932", "1000"), ("YEAR UP INC", "", "2000")]))
    assert {x["grantee"] for x in s} == {"CodePath", "Year Up"}          # EIN match and name match
    assert fu.parse_return(b"<Return><ReturnHeader/></Return>") == []    # no tracked names: skipped fast


def test_own_return_is_not_a_grant():
    assert fu.parse_return(pf("815338932", "CodePath.org", "CA", [("CodePath", "10")])) == []


def test_scan_zip_skips_bad_files():
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("a.xml", pf("1", "A", "CA", [("ColorStack", "100")]))
        z.writestr("b.xml", b"<not xml codepath")
        z.writestr("c.txt", b"codepath")
    assert len(fu.scan_zip(buf.getvalue())) == 1


def grants_table():
    rows = []
    def add(f, peers):
        for p, amt in peers:
            rows.append({"funder_ein": f, "funder": f"F{f}", "funder_state": "CA", "tax_year": "2024", "form": "990-PF",
                         "total_giving": 1e6, "grantee": p, "recipient_name": p, "amount": amt, "purpose": "", "recipient_state": ""})
    # three current CodePath funders who also fund Code2040: Code2040 becomes the closest peer
    for f in ("1", "2", "3"):
        add(f, [("CodePath", 100000), ("Code2040", 50000)])
    add("4", [("Code2040", 50000)])                       # funds the closest peer only
    add("5", [("Per Scholas", 50000)])                    # funds a peer no CodePath funder supports
    add("6", [("Code2040", 20000), ("Per Scholas", 20000)])
    return pd.DataFrame(rows)


def test_rank_uses_funder_overlap_and_excludes_current_funders():
    pros, cur, method = fu.rank(grants_table())
    assert "funder overlap" in method and len(cur) == 3
    assert set(pros.funder_ein) == {"4", "5", "6"}                  # current funders listed separately
    order = list(pros.funder_ein)
    assert order.index("4") < order.index("5")                     # closer peer outranks equal dollars to a distant one
    assert order[0] == "6"                                          # funding two peers adds the breadth bonus


def test_rank_falls_back_to_prior_without_codepath_funders():
    g = grants_table()
    pros, cur, method = fu.rank(g[g.grantee != "CodePath"])
    assert method.startswith("prior") and cur.empty and len(pros) == 6


def test_pass_through_funders_are_not_prospects_but_still_count_as_codepath_funders():
    g = grants_table()
    extra = g[g.funder_ein == "4"].assign(funder_ein="7", funder="FIDELITY INVESTMENTS CHARITABLE GIFT FUND")
    gift = extra.assign(grantee="CodePath", amount=5000.0)
    pros, cur, _ = fu.rank(pd.concat([g, extra, gift], ignore_index=True))
    assert "7" not in set(pros.funder_ein)                                  # nobody to pitch at a donor-advised fund
    assert "FIDELITY INVESTMENTS CHARITABLE GIFT FUND" in set(cur.funder)    # but its gift to CodePath is still listed
    assert fu.is_pass_through("AMAZONSMILE FOUNDATION") and not fu.is_pass_through("FIDELITY FOUNDATION")
