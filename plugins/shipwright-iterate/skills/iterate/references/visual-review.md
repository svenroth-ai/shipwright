# Visual delivery review

Run this alongside F0.5 at **every** complexity, before F6. It is a different gate from executing functional browser tests. One independent reviewer confirms scope and usability; an image distance is not approval.

```bash
uv run "{shared_root}/scripts/tools/iterate_visual.py" --project-root "{project_root}" --run-id "{run_id}" scope
```

Code derives candidate scope from the application diff; `review_required: false` means no review unless the change's requirements, campaign or card describe a visible effect. For ambiguous changes the reviewer decides no visible effect from the diff. When `frontend: true`, capture the running UI and browser console even if layout did not change. Otherwise a genuinely non-visual change can use an empty `screens` list; it needs no layout judgment.

1. Make a manifest in `.shipwright/runtime/`. Include each affected screen or meaningful state and a visible selector that proves the intended state is reached. The capture command starts a fresh test server from this worktree using the existing dev-server profile and refuses to reuse a running server. Prepare its local synthetic test environment before calling it. Set up authentication and seed the local test data before capture; use existing project setup and only synthetic credentials/data. For an in-browser setup flow, set `entry_route` to the local start page, use `steps` to reach `route`, and prove the target state with `ready`. The browser checks the target URL around the screenshot. Stop rather than approve a login wall.

   ```json
   {"screens":[{"id":"board","route":"/board","state":"populated queue","ready":"[data-testid=queue]","steps":[{"click":"#tab-queue"}],"mockup":"design-assets/board.html"}]}
   ```

2. Use the design references in the spec, campaign or card, not a similarly named file. Resolve a relative Markdown link against the file that contains it and keep the original reference as `mockup`. For HTML outside the worktree, import an authorized copy and its needed assets into a dedicated directory under ignored `.shipwright/runtime/`, then set `mockup_html` to that copy. The browser never reads the external original directly. If none is specified, the tool looks for a unique matching Shipwright screen route. For an Artifact, put its Claude URL in `mockup`; read it through the authorized Artifact tool and use a faithful, authorized local HTML rendition as `artifact_html` (same file layout for any local assets). If the tool cannot return runnable HTML, use an operator-provided HTML export; never publish the Artifact, scrape credentials, or treat an unreadable reference as absent. Design captures have no network access. A design that needs remote assets must first be exported with those approved assets locally.

   ```bash
   uv run "{shared_root}/scripts/tools/iterate_visual.py" --project-root "{project_root}" --run-id "{run_id}" declare --manifest "{manifest}"
   ```

   This binds the screen inventory and explicit references before capture. Do not declare anything for a PR outside visual scope. When the checker needs a scope judgment but not a browser capture, an empty manifest is valid. If the design is unavailable, preserve the declaration and stop; do not remove the reference to pass the check. Include the states that expose actions below the initial viewport, using existing in-page interactions to bring them into view.

   For a non-empty manifest, prepare Playwright and Chromium before the capture, including in a fresh trivial or small worktree. If setup fails, stop; no review can replace a missing browser capture. If the setup reports an updated `e2e/browser-verify.ts`, commit that file with the change.

   ```bash
   uv run "{shared_root}/scripts/playwright_setup.py" --cwd "{project_root}"
   uv run "{shared_root}/scripts/tools/iterate_visual.py" --project-root "{project_root}" --run-id "{run_id}" capture --test-plugin-root "{test_plugin_root}" --manifest "{manifest}"
   ```

3. Send the diff scope, the original spec/campaign/card sources with any design references, the capture bundle path and the exact screenshot paths to `shipwright-iterate:visual-reviewer` at the resolved review tier. The reviewer confirms the declared screen and design inventory against those original sources. Use only the already authorized image-capable review session and synthetic content; no screenshots, Artifact exports or raw console output in external plan/code review calls, handoffs or Git. Save the reviewer's JSON in `.shipwright/runtime/`. A missing, malformed, unavailable or rejecting verdict stops the run. Fix and recapture against the revised app, then review again. Do not let the implementer write a substitute approval.

   ```bash
   uv run "{shared_root}/scripts/tools/iterate_visual.py" --project-root "{project_root}" --run-id "{run_id}" record --bundle "{bundle}" --review "{review_json}"
   ```

F6 stages the run's `visual-scope.json` and `visual-review.json`, not raw screenshots or capture bundles. Surface the differences in finalization. F11 verifies the committed receipt and application tree. If hooks change a relevant file or the tested tree changes during base integration, repeat capture, review and record before pushing the refreshed head. Campaign delivery checks its pinned head against the current base; refresh that head and its evidence before retrying a stale candidate. The host expects one iterate receipt per PR. Standalone Auto-Merge stays unchanged. The GitHub pilot checks receipt structure and freshness, not the reviewer's identity. Keep that pilot advisory. Before a repository makes visual approval a required check, it needs both a live pilot and a trusted reviewer channel that can vouch for the decision on the exact candidate independently of the PR author. Enable the required status and up-to-date heads only in the separate rollout.
