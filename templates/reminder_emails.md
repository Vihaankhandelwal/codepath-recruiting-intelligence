# Reminder emails

One email per reminder rule in `phase3_nudges.py`, plus a test variant for `finish_app` that answers the top doubt (time). `{first_name}`, `{course}`, `{link}`, `{faq_link}` and `{deadline}` are filled in by CodePath's email tool; the scripts never see names or emails.

Facts used: courses are free for U.S. college students, virtual, 10 weeks, about 4–9 hours a week, with a placement assessment (CodePath course pages and FAQ, checked Nov 2026). Check wording with CodePath Marketing before sending.

## `finish_app` (control)

**Subject:** Finish your CodePath application

```
Hi {first_name},

You started an application for {course} but haven't submitted it yet. It takes about 10 more minutes to finish.

CodePath courses are free for college students in the U.S., virtual, and taught by industry engineers.

Finish your application: {link}

The CodePath team
```

## `finish_app` (variant)

**Subject:** {first_name}, your spot in {course} is 10 minutes away

```
Hi {first_name},

Most students worry they don't have time. {course} runs 10 weeks and takes about 4–9 hours a week, and it's free for U.S. college students.

Your application is saved. Finish it in about 10 minutes: {link}

The CodePath team
```

## `finish_app_2` (control)

**Subject:** Your saved CodePath application is waiting

```
Hi {first_name},

Your application for {course} is still saved. Pick up where you left off: {link}

Questions about time, cost or who can apply? See the answers here: {faq_link}

The CodePath team
```

## `do_assessment` (control)

**Subject:** Next step: the placement assessment

```
Hi {first_name},

Thanks for applying to {course}! The next step is the placement assessment. It helps us place you in the right course.

Start it here: {link}

The CodePath team
```

## `do_assessment_2` (control)

**Subject:** Only applications with the assessment are reviewed

```
Hi {first_name},

We can only review your application for {course} once the placement assessment is done.

Finish it here: {link}

The CodePath team
```

## `confirm_spot` (control)

**Subject:** You're in! Confirm your spot in {course}

```
Hi {first_name},

Congratulations, you've been admitted to {course}. Please confirm your spot so we can save it for you: {link}

The CodePath team
```

## `deadline_7` (control)

**Subject:** One week left to apply to {course}

```
Hi {first_name},

Applications for {course} close on {deadline}. Your saved application takes about 10 minutes to finish: {link}

The CodePath team
```

## `deadline_2` (control)

**Subject:** Applications close in 2 days

```
Hi {first_name},

This is the last reminder: applications for {course} close on {deadline}. Finish yours here: {link}

The CodePath team
```
