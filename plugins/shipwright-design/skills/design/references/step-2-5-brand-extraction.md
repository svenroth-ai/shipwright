# Step 2.5 — Brand Extraction

**Goal:** Auto-extract design tokens from the user's existing website before asking design questions.

**Trigger:** If the user has an existing website (mentioned in project interview, requirements, or `.shipwright/config/shipwright_project_config.json`).

**Brand source on claude.ai:** if the Artifact tool is available, first ask whether the user keeps a Design System on claude.ai (e.g. their own brand) and offer to use it. If yes, follow [brand-from-design-system.md](brand-from-design-system.md) instead of the WebFetch flow below; its result carries into Step 3 the same way.

**Skip if:** No existing website and no Design System are known. Proceed directly to Step 3.

```
1. WebFetch the URL
2. Extract from HTML/CSS:
   - Fonts: <link> tags (Google Fonts), CSS font-family declarations
   - Colors: CSS custom properties, most frequent bg/text/accent colors
   - Background style: white vs. cream/beige vs. dark
   - Card style: border-based vs. shadow-based
   - Border radius patterns
3. Present findings:
   "I found these design tokens from your website:
    - Font: {font} ({weights})
    - Background: {hex} ({description})
    - Text: {hex}
    - Accent: {hex} ({description})
    - Cards: {style}, {radius} radius
    Shall I use these as the foundation?"
4. User confirms or adjusts
```

Confirmed tokens carry forward into Step 3 as defaults — the user can still override them.
