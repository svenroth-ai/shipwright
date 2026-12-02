# Fixture: invented harbour excerpt, drift seeded into FR-07.02 (themed block)

## Functional Requirements

| ID | Area | Name | Priority | Description | Basis | Layers |
|---|---|---|---|---|---|---|
| FR-07.02 | Group 07 | Berth allocation | Must | The planner proposes a quay and a time window for every confirmed vessel call. | BRD | - |
| FR-07.19 | Group 07 | Refrigerated cargo alarms | Must | Refrigerated containers raise alarms when their temperature or power is wrong. | BRD | - |
| FR-07.01 | Group 07 | Vessel arrival notice | Must | Vessel arrival notice for the harbour operations desk. | BRD | - |
| FR-07.05 | Group 07 | Pilot booking | Must | Pilot booking for the harbour operations desk. | BRD | - |
| FR-07.08 | Group 07 | Tide window calculation | Must | Tide window calculation for the harbour operations desk. | BRD | - |
| FR-07.09 | Group 07 | Gate pass issuing | Must | Gate pass issuing for the harbour operations desk. | BRD | - |
| FR-07.11 | Group 07 | Yard stacking rules | Must | Yard stacking rules for the harbour operations desk. | BRD | - |

## Acceptance Criteria

### FR-07.02 — Berth allocation

- (E) Given a vessel whose draught exceeds the depth of a quay at low
  tide, when a berth is proposed, then that quay is excluded and the
  next fitting quay is offered.
- (E) Given two vessels asking for the same quay in overlapping
  windows, when the planner runs, then the vessel with the earlier
  confirmed arrival keeps the slot and the other gets the next free
  window.
- (E) Given a refrigerated container whose temperature rises two
  degrees above its setpoint, when the reading arrives, then a warning
  alarm is raised for the reefer technician.
- (E) Given a berth request for a vessel longer than every free quay,
  when it is evaluated, then the request is parked as unplaceable and
  the harbour master is told which length is missing.
- (E) Given a quay closed for dredging, when a request names it, then
  the planner skips it for the closure dates and says so in the
  proposal.
- (E) Given a reefer plug that loses power, when the loss lasts more
  than ten minutes, then a critical alarm is raised and the technician
  is paged.
- (E) Given a vessel placed on a quay, when its arrival moves by more
  than two hours, then the placement is recomputed and the old window
  is released at once.
- (E) Given a quay with a crane limit, when a heavy-lift vessel is
  proposed for it, then the proposal states the crane limit and
  requires a manual approval.
- (E) Given an alarm for a reefer container, when the technician
  acknowledges it, then the alarm stops repeating and the
  acknowledgement time is stored.
- (E) Given a vessel marked as tidal-restricted, when it is proposed
  for a quay, then only windows around high water are considered.
- (E) Given a confirmed berth, when the harbour master cancels it,
  then the quay window returns to the free pool and waiting requests
  are re-planned in arrival order.
- (E) Given a reefer with a compressor fault code, when the code is
  read, then the alarm text names the fault and the nearest free spare
  plug.
- (E) Given a request that fits no quay in the next seven days, when
  the planner finishes, then the report lists the earliest date that
  would fit.
- (E) Given a berth plan with an unused gap longer than a day, when
  the plan is shown, then the gap is marked so a shorter vessel can be
  slotted in.
- (E) Given a setpoint changed during storage, when the change is
  saved, then the old and new setpoint are kept with the name of the
  person who made it.
- (E) Given a vessel that overstays its window, when the next vessel
  is waiting for the quay, then the overstay is flagged to the duty
  officer with the minutes lost.
- (E) Given a plan edited by hand, when it is saved, then every
  changed placement is checked against draught, length and closures
  before the save is accepted.
- (E) Given a reefer stack row with more than four alarms at once,
  when the dashboard refreshes, then the row is highlighted as a cold-
  chain risk.
- (E) Given the planner is run twice on unchanged input, when both
  results are compared, then they are identical.
- (E) Given a reading that is missing for more than fifteen minutes,
  when the next sweep runs, then the container is alarmed as
  unmonitored.
- (E) Given a cleared alarm, when the same reefer alarms again within
  an hour, then the new alarm is linked to the earlier one instead of
  opening a separate case.

### FR-07.19 — Refrigerated cargo alarms

- (E) Given a refrigerated container whose temperature rises two
  degrees above its setpoint, when the reading arrives, then a warning
  alarm is raised for the reefer technician.
- (E) Given a reefer plug that loses power, when the loss lasts more
  than ten minutes, then a critical alarm is raised and the technician
  is paged.
- (E) Given an alarm for a reefer container, when the technician
  acknowledges it, then the alarm stops repeating and the
  acknowledgement time is stored.
- (E) Given a reefer with a compressor fault code, when the code is
  read, then the alarm text names the fault and the nearest free spare
  plug.
- (E) Given a setpoint changed during storage, when the change is
  saved, then the old and new setpoint are kept with the name of the
  person who made it.
- (E) Given a reefer stack row with more than four alarms at once,
  when the dashboard refreshes, then the row is highlighted as a cold-
  chain risk.
- (E) Given a reading that is missing for more than fifteen minutes,
  when the next sweep runs, then the container is alarmed as
  unmonitored.
- (E) Given a cleared alarm, when the same reefer alarms again within
  an hour, then the new alarm is linked to the earlier one instead of
  opening a separate case.
- (E) Given a reefer scheduled for discharge, when its temperature log
  has a gap, then the log gap is attached to the discharge order.
- (E) Given the alarm thresholds, when an administrator edits them,
  then the new values apply from the next reading and the edit is
  recorded.

### FR-07.01 — Vessel arrival notice

- (E) Given an agent submitting an arrival notice, when the vessel
  call sign is missing, then the notice is rejected with the missing
  field named.
- (E) Given an arrival notice with an estimated time in the past, when
  it is submitted, then the agent is asked to correct the time.
- (E) Given an accepted notice, when the vessel position shows a delay
  of more than an hour, then the notice time is updated and the agent
  is informed.
- (E) Given a notice listing dangerous goods, when it is accepted,
  then the duty officer receives a copy the same minute.
- (E) Given two notices for one vessel, when the second arrives, then
  it replaces the first and the replaced notice is kept in the
  history.
- (E) Given a notice older than thirty days without a berth, when the
  nightly sweep runs, then it is archived.
- (E) Given a notice submitted by an unknown agent, when it is
  received, then it is held until the harbour office approves the
  agent.

### FR-07.05 — Pilot booking

- (E) Given a vessel above the pilotage length, when its berth is
  confirmed, then a pilot booking is created for the inbound passage.
- (E) Given a pilot already booked for an overlapping passage, when a
  new booking is requested, then the next available pilot is assigned.
- (E) Given a pilot cancelling a booking, when the cancellation is
  saved, then a replacement is searched and the agent is told the new
  name.
- (E) Given a passage in fog, when visibility drops below the limit,
  then bookings in that window are postponed and the agents are
  informed.
- (E) Given a booking without a boarding point, when it is checked,
  then the default boarding point of the channel is filled in.
- (E) Given a pilot over the maximum hours in a week, when a booking
  is proposed, then that pilot is not offered.
- (E) Given a finished passage, when the pilot signs off, then the
  duration is stored for the invoice.

### FR-07.08 — Tide window calculation

- (E) Given a tide table, when a window is requested for a draught,
  then the window starts when the water covers the draught plus the
  safety margin.
- (E) Given a storm surge warning, when the table is refreshed, then
  windows are recalculated with the surge height added.
- (E) Given a missing tide table for a date, when a window is
  requested, then the request fails with the date named rather than
  guessing.
- (E) Given a window shorter than the passage time, when it is
  returned, then it is marked too short for that vessel.
- (E) Given a table update, when windows already promised change, then
  the affected agents are listed in the update report.
- (E) Given two channels with different depths, when a vessel passes
  both, then the shallower channel decides the window.
- (E) Given a safety margin set per vessel class, when the class is
  unknown, then the largest margin is used.

### FR-07.09 — Gate pass issuing

- (E) Given a truck driver with a booking, when the driver reaches the
  gate, then a pass is printed with the container number and the stack
  row.
- (E) Given a booking made for another day, when the driver arrives,
  then the pass is refused and the driver is sent to the office.
- (E) Given a driver whose licence check fails, when the pass is
  requested, then no pass is issued and the failure is logged.
- (E) Given a pass not used within two hours, when the time is over,
  then it expires and the slot is returned.
- (E) Given a lane closed by the gate officer, when a pass is
  requested, then the driver is directed to an open lane.
- (E) Given a pass reprint, when it is requested twice, then the older
  pass is voided.
- (E) Given a gate queue longer than twenty trucks, when the count is
  reached, then the duty officer is alerted.

### FR-07.11 — Yard stacking rules

- (E) Given a container for early loading, when a stack row is chosen,
  then it is placed on top of its row so it can leave first.
- (E) Given a stack already five containers high, when another is
  assigned to it, then the row is refused and the next row is tried.
- (E) Given an empty container, when it is stored, then it goes to the
  empty depot area and not into a loaded row.
- (E) Given a container needing removal from the middle of a stack,
  when the move is planned, then the blocking containers are listed
  with their new rows.
- (E) Given a yard block closed for maintenance, when stacking is
  planned, then no new container is assigned to it.
- (E) Given a heavier container, when it is placed in a row, then it
  is never placed above a lighter one.
- (E) Given a yard map change, when it is published, then open
  assignments are re-checked against the new map.
