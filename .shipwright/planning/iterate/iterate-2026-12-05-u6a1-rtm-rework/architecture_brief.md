# Architecture Brief — U6a1 RTM rework

Problem: the requirements traceability matrix prints 11 columns with whole requirement paragraphs in the cells, a "covered" status next to a "missing" layer mark, and a 1000-line timeline; it must read in one sitting, grouped by the product's capabilities, and the machine-readable traceability file must carry the capability and scenarios so other tools (the WebUI) can group the same way.

Options:
1. Keep the 11-column table, shorten the title cell, add a capability column.
2. Re-group the existing table by capability with fewer columns (status, tests passing, last verified, scenario) and fold the per-requirement history into collapsible blocks; add two optional keys to the traceability JSON and publish a new frozen contract fixture.
3. Leave the JSON alone and let each reader (WebUI, RTM) derive capability and scenarios from the spec itself.
4. Do nothing now and rework only the dashboard (a later unit).

Permanent addition: three small leaf modules, two optional JSON keys, one frozen contract fixture.
