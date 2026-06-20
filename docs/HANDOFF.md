# Handoff

> Updated 2026-06-20. For the next Claude Code session.

---

## 2026-06-20 — Portal registry completion + dimension-based dataset matching

### What was done

**1. Filled `dataset_url` for all 10 portal registry entries**
(`apps/api/app/config/portal_registry.py`) — previously only 2/10 entries (`mol_salary`,
`moi_population`) had a working direct-download URL; the other 8 pointed `base_url` at
HTML landing pages, so Level 1 fetch always failed. All 10 now verified to return
parseable non-HTML data:

| Key | Format | Source |
|---|---|---|
| `dgbas_gdp` | XLSX | DGBAS quarterly release (`ws.dgbas.gov.tw`) |
| `motc_tourism` | CSV | `stat.taiwan.net.tw/data/opendata/7` |
| `mof_trade` | CSV | `web02.mof.gov.tw` trade statistics query |
| `moea_industry` | CSV | `service.moea.gov.tw` open data |
| `doi_election` | CSV | **kiang's GitHub mirror** of `db.cec.gov.tw` — the official CEC site has no direct CSV download |
| `cbc_rates` | CSV | `cbc.gov.tw/Public/Data/opendata/webF1.csv` |
| `fsc_market` | CSV | **TWSE** open data endpoint, not FSC's own site — FSC itself publishes no machine-readable files |
| `rsf_press_freedom` | CSV | **Our World in Data** mirror — `rsf.org` itself has no API/CSV; OWID re-publishes the RSF index annually |

**2. Implemented `story-dimension-matching`** (Spectra change, `done`, not yet archived):
- `DatasetEntry` dataclass nested inside `PortalEntry.datasets` — each dataset carries
  `metric`/`scope`/`geo`/`time_period` keyword fields for semantic matching
- `apps/api/app/agents/dimension_matcher.py` — `best_match(story_dims, registry)` scores
  every `DatasetEntry`, returns the best match above `MIN_SCORE=0.15`
- Intake LLM (`intake_agent.py`) now extracts `story_dimensions` per candidate
- `story_cards.story_dimensions` JSONB column added; exposed on `StoryCardRead`
- `data_validation_agent.validate_story_data` tries `best_match` first, falls back to
  the old `lookup_by_text` when no dimension match clears the threshold

**3. Implemented `tune-dimension-matcher-containment-scoring`** (Spectra change, `done`,
not yet archived) — fixed a real mismatch found during live testing: a GDP-growth story
matched `mol_salary` (salary data) instead of `dgbas_gdp`, because symmetric Jaccard
diluted a real metric hit while a coincidental geo+time_period match won. Fix:
substring-containment recall (against the story's own keyword count, not the entry's
synonym-list size) + a hard gate that zeroes the score when metric overlap is `0`,
regardless of how well other dimensions align.

### Key learnings

1. **Docker `init.sql` only runs on first volume creation** — adding `ALTER TABLE`
   statements to `init.sql` does nothing for an already-running container. Three
   migrations from this and the prior session (`data_status`, `data_source_url`,
   `dataset_signals`, `story_dimensions`) had silently never been applied to the live
   DB. Always apply pending `apps/api/alembic/versions/*.sql` by hand against a running
   container:
   ```bash
   cat apps/api/alembic/versions/00N_*.sql | docker compose -f infrastructure/docker/docker-compose.yml exec -T postgres psql -U chartable -d chartable_newsroom
   ```

2. **Exact-set keyword matching breaks on Traditional Chinese variant characters.**
   `台` and `臺` are different Unicode codepoints for the same word. LLM-extracted
   `story_dimensions` used `台`; hand-curated registry keywords used `臺`. A plain
   `set_a & set_b` Jaccard silently scores these as zero overlap. Fix: normalize via
   `str.translate` before any comparison, applied at the comparison boundary (not by
   mutating stored data) so it covers both sides.

3. **Symmetric Jaccard penalizes verbose synonym lists.** A dataset with 5 metric
   synonyms that exactly matches 1 story keyword scores `1/5=0.2` — diluted below a
   dataset with zero overlap that wins on other dimensions instead. Recall against the
   *story's* keyword count (not the union) fixes this: a dataset can list as many
   synonyms as useful without being penalized for it.

4. **A Spectra change marked `done` but not `archived` blocks future deltas.**
   `spectra analyze` can't find `openspec/specs/<capability>/spec.md` for a capability
   whose only spec lives inside an unarchived change's directory — flags `GAP-1`. Archive
   changes promptly after apply, especially before proposing follow-up changes against
   the same capability.

5. **Several Taiwan government agencies don't publish their own machine-readable
   data** — `doi_election` (中選會), `fsc_market` (金管會), and `rsf_press_freedom`
   (RSF, not a TW agency) all required going through a third-party mirror (civic-tech
   GitHub repo, TWSE, Our World in Data respectively) rather than the agency's own site.

### Pending / Not done

- **Archive both changes**: `spectra archive story-dimension-matching` and
  `spectra archive tune-dimension-matcher-containment-scoring` — resolves the `GAP-1`
  warning and moves their specs to the canonical `openspec/specs/` location
- **Live end-to-end verification of the scoring fix**: confirmed at the unit/registry
  level (`best_match` picks `dgbas_gdp` correctly against the full `PORTAL_REGISTRY`),
  but not yet re-run through an actual `intake/run` → `intake/shortlist` cycle against
  Docker since the fix landed
- **Third-party mirror risk**: `doi_election` depends on an unofficial GitHub mirror
  (`kiang/db.cec.gov.tw`) that could go stale or disappear — no monitoring on this yet
- Large backlog of uncommitted work predates this session (full `intake-data-verification-pipeline`
  implementation — portal registry, data validation agent, portal monitor, shortlist
  auditor, dashboard data-status UI) — see this commit for the full diff
