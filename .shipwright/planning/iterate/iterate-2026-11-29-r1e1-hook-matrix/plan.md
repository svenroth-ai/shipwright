Goal: every registered hook is proven to survive the migrated layout (stub at the root run config, configs in .shipwright/config/) at HEAD, and a tool runs the same matrix with an older plugin version's hooks
Reason: R3 may not create any stub until no hook blocks the session, rewrites the stub or recreates a root copy (BRIEF 14.6)
Reference: campaign root-files-into-config, R1e-1 (BRIEF 14.6)
Catalog gap: FR-01.11
