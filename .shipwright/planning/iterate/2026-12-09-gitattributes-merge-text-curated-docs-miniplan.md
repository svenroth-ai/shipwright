# Mini-plan: curated agent docs merge as text

1. `gitattributes_union.py`: `CURATED_DOC_UNION_PATHS` -> `CURATED_DOC_TEXT_PATHS`; drop `ALL_UNION_PATHS`; add `_effective_merge` (last `merge=` value wins) and `missing_text_paths` (absent or `union` = missing, any other driver = the project's own, untouched); `merge_into` appends `merge=text` lines (later line wins), never rewrites.
2. Template declares `merge=text` for both docs; this repository's `.gitattributes` drops the now needless union lines.
3. Tests: template, merge_into, self-heal commit path, real-git conflict, negative control, healed old project; adopt scaffold test.
4. Docs: hooks-and-pipeline section, adopt reference, guide, scaffolder docstring; spec AC147.

Alternative considered: delete the union lines in existing projects instead of appending text lines. Rejected: rewriting user-owned `.gitattributes` lines breaks the never-clobber contract, and a later line wins in git anyway.
