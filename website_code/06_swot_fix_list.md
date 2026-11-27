# 06. SWOT fix list (text edits in HubSpot, no code)
Rechecked on codepath.org on November 27, 2026.

1. Broken login link (the 404 on our SWOT list)
   Status: the old login link now redirects to the application portal (applications.codepath.org).
   Action: CodePath opens it in a normal browser once to confirm it loads, then closes the item.

2. Mixed calls to action
   BEFORE: homepage hero button "Apply Now"; courses page button "Apply for Spring 2027"
   AFTER:  use one label everywhere: "Apply for Spring 2027"
   Link every Apply button to: https://applications.codepath.org/
   (Some buttons use http://applications.codepath.org/. Switch them to https.)

3. iOS and Android pathways
   Still listed in the homepage Pathways section and the courses page footer with no status.
   Action: in each place, mark it as one of "Offered", "Paused" or "Retired", taken from the fact template.

4. Cybersecurity eligibility
   BEFORE: "at no-cost to CS students"
   AFTER:  "Free for all majors, no prerequisites." (Full change in folder 01.)

5. Outdated school listings
   Colorado School of Mines still shows the August 2025 deadline. Fixed each term by the .edu kit.
