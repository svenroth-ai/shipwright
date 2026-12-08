Goal: Shipped migration rules and the constitution hook table state what is actually required and blocked
Reason: Template contradicted the constitution rollback location; table omitted two blocks
Reference: FR-01.05
Affected ACs: FR-01.05.AC16
AC item: {"ac": "FR-01.05.AC16", "confirmed": false, "decided_by": "code", "files": ["shared/constitution.md", "shared/templates/rules/migrations.md.template"], "kind": "add", "new_text": "Given a project that Shipwright sets up with its database migration rules, when an assistant follows those rules to write the file that undoes a Supabase migration, then the rules put that file in the separate rollback folder inside the migrations folder, never beside the forward migrations that get applied.", "owner_fr": "FR-01.05"}
AC decisions: [{"ac": "FR-01.05.AC16", "mode": "auto", "answer": "auto", "kind": "add", "answered_via": "none", "decided_by": "code", "confirmed": false}]
