Goal: The intent confirmation hook reads its payload as UTF-8 so German confirmation questions verify on Windows.
Reason: On Windows json.load(sys.stdin) decoded Claude Code's UTF-8 payload as cp1252, garbling German question text, so the recompute gate marked every record unverified.
Reference: campaign intent-pyramid unit U2b-4
Affected ACs: FR-01.11.AC98, FR-01.11.AC99
