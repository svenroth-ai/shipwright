Goal: moved or new Shipwright config files in .shipwright/config/ stay trackable by git; the inline-suppression baseline is a sensitive path; A4 fails an unreadable config
Reason: the canonical ignore block and basename rules would silently drop config files from git add after the move; two gates would stay silent
Reference: campaign root-files-into-config, R1d-2 (BRIEF 4.1, 4.7.5, 11.7.4)
Catalog gap: FR-01.11
