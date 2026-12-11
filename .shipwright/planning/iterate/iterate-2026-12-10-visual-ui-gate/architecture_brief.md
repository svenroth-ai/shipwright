# Architecture brief: visual approval at Iterate delivery

A functional browser test can pass with unreadable text, a covered action or a broken mobile layout. The request is for independent visual judgment on the running web app at two widths before Iterate delivery, and a comparison whenever a design is provided.

**Option 1:** extend the existing screenshot and design-fidelity tools to work on affected route/state pairs with an optional resolved mockup. Start a fresh build of the reviewed worktree and bind the reviewer result to its application tree and to the entire capture and scope bundle. Invalidate evidence if the eligible merge head or integrated application tree differs. Enforce in F11 and in the last check before a commit-pinned merge, independently of complexity. Refuse unguarded host auto-merge for a visually gated change. Keep confidential captures out of Git and outside external review payloads. Require a separate console check for frontend changes and layout approval for visible effects; use independent judgment, not a file-name heuristic, to rule out visible effects where the scope is ambiguous.

**Option 2:** apply the current Brief-package image-distance threshold to every Iterate. Cheap, but only works if there is a mockup and cannot distinguish bad usability from intentional changes.

**Option 3:** add more skill prose without a validator. Cheap, but leaves the reported defect intact: the runner can omit review and still deliver.

Local HTML and Shipwright designs resolve to browser inputs. For a Claude Artifact, use the session's authorized Artifact read and a faithful local rendition or export; never scrape credentials, publish content, or call an unavailable artifact a no-design case. Do not move the existing Brief-package workflow or add a hosted service.
