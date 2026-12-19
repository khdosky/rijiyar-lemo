# Rijiyar Lemo • direct streaming catalogue

This package replaces the earlier R2 transfer pipeline. It contains the 437 direct streaming links verified by the supplied completed inventory (19 December 2026), across 17 year collections from 2007 to 2025. No audio files are downloaded, copied, hosted or uploaded by this workflow. The app streams from the official website under your partnership agreement.

## Install into the existing repository

1. Extract the ZIP and open the inner rijiyar-lemo-direct folder.
2. In your existing khdosky/rijiyar-lemo repository, upload the contents at the root and overwrite files named .github/workflows/transfer.yml, scripts/scrape.py, scripts/common.py, scripts/generate_json.py, requirements.txt, .gitignore, README.md, tests/test_core.py and the data directory as provided. Include hidden .github and .gitignore. Do not upload the outer directory or the ZIP itself. Keep Git history.
3. Remove the obsolete scripts/transfer.py (R2 upload script) and reports/catalogue.csv (historical counts), and the old data/README.md if desired. Neither is used by the new workflow. Do not retain or run the previous workflow under a different filename.
4. Commit to your default branch (normally main). Keep any permission documents and secrets private. This new workflow needs no R2 credentials. You may remove unused R2 secrets scoped to this project if they are no longer in use.
5. Before exposing the app catalog, confirm the signed MOU covers direct streaming and any advertising or other intended use. The automation sends metadata requests only and respects robots.txt; agree with the site operator on the refresh frequency.
6. On GitHub, select Actions > Ramadan Tafsir direct streaming sync > Run workflow. Leave full_rescan and preview unchecked for the usual sync. For a test with no JSON publication, check preview. Check full_rescan if you want to reverify all collections. The first run should discover the 2026 collection if it is still listed and valid; it is not included in the original inventory.
7. Make the repository public when ready for the app to fetch its JSON anonymously, or serve only data/ from a separate public repository/endpoint (requires additional publishing configuration). Never ship a private GitHub token in an Android app. If repo policies prevent the workflow's GITHUB_TOKEN from pushing, review Settings > Actions > General > Workflow permissions and any branch protection rules. Permit only the intended repository writes; no personal access token is required for a normal unprotected default branch.

## How updates work

- GitHub Actions checks the official catalogue daily at 03:17 UTC (04:17 Nigeria time). Scheduling is best effort, not an instant webhook.
- It discovers year links from the official category page and reads the site's listed lesson/audio counts. There is no list of approved years or 2025 cutoff. Any four-digit year 1000–9999 is supported, including 2026, 2027, 3000, provided the site retains its observed URL and card structure.
- Every run rechecks the newest year and any new year or changed lesson/audio counts. Every Sunday UTC, and on manual full-rescan requests, it revalidates every year to catch replacements that did not change counts. Large catalogues may eventually need sharding or a different API.
- Audio bodies are blocked in Chromium, and public audio URLs are checked using HEAD. Source files are not downloaded. If a new card has no lessons, its year is included with an empty list. A lesson without audio is not listed as playable.
- All changed collections and the index are committed together after successful validation. Duplicate lesson-page links are deduplicated; each track has a stable lesson slug. If a year disappears unexpectedly or any required scan fails, the workflow fails without publishing a partial catalog; the existing files remain available. Inspect the sync-report artifact and logs, then retry after the underlying issue is resolved.
- No changes means no commit. GitHub may delay a schedule and may disable scheduled workflows on inactive public repositories after 60 days. Check the Actions tab periodically and re-enable a disabled schedule. This is not a guarantee of perpetual unattended operation.

## App integration

This package is a catalogue and workflow, not an APK or Android Studio project. There is no change to the original app unless it already loads this schema and URL.

Public catalog URL (assuming main is your default branch):
https://raw.githubusercontent.com/khdosky/rijiyar-lemo/main/data/collections.json

1. Load collections.json at app startup and on refresh, using HTTP cache validation/last-known-good local cache for offline fallback.
2. Render every item in the collections array. Sort by integer year descending if needed. Do not hardcode a list of years, a current-year ceiling, a list size, or an end date.
3. Resolve each item's relative file path against the directory containing collections.json. E.g. ramadan-tafsir/2025.json is relative to data/, not the repository root.
4. Each year document contains tracks. Use title, id, day, audio_url, source_page and size_bytes; use audio_url directly in your existing Media3/ExoPlayer or audio player. Show a friendly playback error if the source is unavailable. Test seeking/range support on actual Android devices; HEAD validation is not full playback verification.
5. Reload lists on refresh and preserve favorites and last-played positions by stable track id. Handle an empty track list. A new year appears after the next successful sync and the next app catalogue refresh, without an APK update.
6. The app must not predownload all MP3s when refreshing the catalogue. It requests metadata JSON only and streams the selected audio from the original host. Keep visible source attribution as required by the partnership.

Schema example:
- data/collections.json: object with schema_version and collections; each collection has id, title, year, count, file.
- data/ramadan-tafsir/YEAR.json: object with year, title, tracks; each track has id, title, year, day, audio_url, source_page, size_bytes.
- data/catalogue-state.json: machine-readable year counts used for incremental syncing; not required by the app.

## Testing

Run python -m unittest discover -s tests from this directory. To regenerate from an existing completed inventory: python scripts/generate_json.py path/to/inventory.json. For a local crawl install requirements, run python -m playwright install chromium, then python scripts/scrape.py --preview.

The included catalogue is generated from the supplied successful live inventory, with title and direct source URLs unchanged. This revised workflow is tested offline for catalogue generation, year discovery and change planning, including fictional 2027 and 3000 fixtures. Its new dynamic crawl has not yet been executed against the live website. Verify the first GitHub Actions run. The website may change structure or throttle traffic, and its streaming server must be able to handle your audience.

GitHub schedule documentation: https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#schedule
