# What CodePath would share for Phases 3 and 4

All files use a hashed applicant ID (for example the first 12 characters of a SHA-256 of the
internal ID). No names, emails, phone numbers or other personal data are needed, and the scripts
refuse files that contain them.

Check any file before sharing it:

```bash
python3 validate.py applicants applicants.csv      # or: sent, test_results, touchpoints, holdout
```

| File | Used by | One row per | Required columns | Optional |
|---|---|---|---|---|
| applicants_template.csv | `phase3_nudges.py --applicants` | applicant per term | applicant_id, started_at | submitted_at, assessment_at, admitted_at, enrolled_at (blank if not reached), unsubscribed (0/1), course, school_unitid, source_channel |
| reminders_sent_template.csv | `phase3_nudges.py --sent` | reminder already sent | applicant_id, rule_id, sent_at | |
| test_results_template.csv | `phase3_nudges.py --analyze` | test group (one must be `control`) | group, sent, converted | unsubscribed |
| touchpoints_template.csv | `phase4_attribution.py --touchpoints` | touch (email open/click, social visit with UTM, Tech Fellow contact, career-center referral) | applicant_id, timestamp, channel, enrolled (0/1, same on every row for an applicant) | |
| holdout_template.csv | `phase4_attribution.py --holdout` | school in a holdout test (5+ per arm) | unitid, arm (treat/holdout), enrollments_per_100_cs | size_band (used to shuffle within size groups, matching the stratified split) |

Dates are YYYY-MM-DD. Channel names should be one of: email, instagram, tiktok, youtube, linkedin,
tech_fellow, career_center, edu_kit, partner_school, organic_search, ai_answer, referral, event,
paid_search, other. Other names are kept but flagged.

The example files are made up; they show the format only.

## Extended tools

The main README ("What CodePath would share") lists the templates for the choice survey, reminder pilot,
weekly outreach panel and regional test, website logs, course activity, outcomes, demand history and clip
performance. Check any of them with `python3 validate.py <kind> file.csv`, where kind is one of
uplift_pilot, weekly_outreach, course_activity, outcomes, demand_history, clip_performance.
