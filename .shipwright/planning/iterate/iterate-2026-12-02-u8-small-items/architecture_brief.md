# Architecture brief U8

Problem: the release aggregation step writes three derived decision indexes even when a project has no decisions, so a release commit adds empty "none yet" files (D113(3)). The upgrade-note bullet written from a migration page's own answer reads badly in a changelog (D113(6)). The frozen golden trace of the release-page scenario equals another scenario's byte for byte (D69). The conversion check mishandles bad registry input (D71).

Options:
- A. Skip writing an index when its source has no entries and the index does not exist (rule in one small shared library function used by the aggregator).
- B. Change each index writer's own rebuild function to skip empty output.
- C. Leave the files, and filter them out of the release commit.
- D. Do nothing.

For the upgrade note: (a) rewrite the page's wording in code, (b) require pages to write a bullet-shaped answer, (c) leave.
For D69: (a) give S12a its own page fixture, (b) delete S12a's trace, (c) leave.
For D71: validate the registry when it is loaded.
