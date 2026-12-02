# Fixture (dev, not held-out): a clean FR with a terse name and description; every criterion is on topic

## Functional Requirements

| ID | Area | Name | Priority | Description | Basis | Layers |
|---|---|---|---|---|---|---|
| FR-08.01 | Group 08 | Alerts | Must | Alerts. | BRD | - |
| FR-08.02 | Group 08 | Invoice numbering | Must | Every invoice gets a unique number from a gapless series. | BRD | - |
| FR-08.03 | Group 08 | Timesheet approval | Must | A manager approves or returns the weekly timesheet of each employee. | BRD | - |

## Acceptance Criteria

### FR-08.01 — Alerts

- (E) Given a failed nightly import, when the run ends, then the on-call
  recipient receives a notification within one minute.
- (E) Given a notification that nobody acknowledges within ten minutes, when
  the timer expires, then it escalates to the next recipient on the rota.
- (E) Given a recipient who is on holiday, when a notification is routed,
  then it goes to the deputy named on the rota instead.
- (E) Given the same failure repeating every minute, when notifications are
  sent, then repeats within an hour are grouped into one notification.
- (E) Given a notification, when the recipient acknowledges it, then the
  escalation timer stops and the acknowledgement time is recorded.
- (E) Given a recipient with no phone number, when a notification is routed,
  then it is delivered by email and the missing number is reported.
- (E) Given a quiet-hours window for a recipient, when a low-priority
  notification arrives, then it waits until the window ends.
- (E) Given a high-priority notification during quiet hours, when it is
  routed, then it is delivered at once and the override is recorded.
- (E) Given the rota is empty, when a notification is routed, then it goes to
  the administrator and the empty rota is reported.
- (E) Given a delivered notification, when an administrator opens the history,
  then the recipient, channel and acknowledgement time are shown.

### FR-08.02 — Invoice numbering

- (E) Given a new invoice, when it is saved, then it receives the next number
  of the series and the number is shown on the invoice.
- (E) Given two invoices saved at the same moment, when numbers are assigned,
  then the numbers differ and neither is skipped.
- (E) Given a draft invoice that is deleted, when the series is checked, then
  its number is reused by the next invoice, leaving no gap.
- (E) Given an issued invoice, when someone tries to delete it, then the
  deletion is refused and a credit note is offered instead.
- (E) Given a new financial year, when the first invoice is saved, then the
  series restarts at one with the year as prefix.
- (E) Given a credit note, when it is saved, then it receives a number from its
  own series that points back to the invoice.
- (E) Given the series is read by the auditor, when the export runs, then every
  number appears exactly once with its issue date.

### FR-08.03 — Timesheet approval

- (E) Given a submitted timesheet, when the manager opens it, then the hours
  per day and project are shown with the weekly total.
- (E) Given a timesheet with more than sixty hours, when it is submitted, then
  the employee is asked to confirm the total first.
- (E) Given a manager who returns a timesheet, when the reason is saved, then
  the employee sees the reason and can edit the week again.
- (E) Given an approved timesheet, when the employee tries to change it, then
  the change is refused until the manager reopens the week.
- (E) Given a manager on leave, when a timesheet is submitted, then it is
  routed to the deputy manager for approval.
- (E) Given a week without any entries, when the employee submits it, then an
  empty week is accepted only with a reason.
- (E) Given the payroll export, when it runs, then only approved timesheets are
  included and each is listed once.
