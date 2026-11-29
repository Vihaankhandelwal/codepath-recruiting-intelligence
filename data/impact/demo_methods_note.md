# How much does CodePath itself add? Methods note (DEMO DATA: replace with CodePath's export before sharing)

**Question.** Do CodePath students land more technical internships and higher first-year salaries
than similar students who did not take CodePath?

**Comparison group.** 3,272 applicants who did not take CodePath (for example, waitlisted),
compared with 2,728 participants.

**Method.** Propensity score matching. A logistic model estimates each student's chance of taking CodePath
from what was known before they applied (community college, first-generation, gpa band (1-4), year in school, had an internship before, coded before, minority-serving school). Each participant
is compared with its 5 most similar non-participants (nearest neighbors within 0.2 SD of the logit score).
100% of participants found a match. After matching, every covariate's
standardized difference is at most 0.10 (before: up to 0.32; under 0.1 is balanced).

**Results.**
- Internship rate: **+10.9 points** (95% CI 7.7 to 14.2). The raw
  difference was +15.1 points, so about 4.2 points
  of the raw gap came from who signs up, not from CodePath. An inverse-probability-weighted check gives +12.2.
- First-year salary (students employed in tech): **+$10,265** (95% CI $9,302 to $11,228).

**How robust.** E-value 2.16: an unmeasured factor (such as motivation) would need to raise both
the chance of joining CodePath and the chance of an internship by a factor of 2.16 each, beyond everything
measured, to explain the internship effect away.

**Limits.** Matching only removes differences in what was measured. A waitlist comparison is the strongest
available design short of a lottery; if CodePath ever has more qualified applicants than seats, a random
admission lottery among them would give a fully causal answer.
