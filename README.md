# Rijiyar Lemo Ramadan Tafsir | Hybrid archive automation

Cloudflare R2 stores the authorized original MP3s. GitHub hosts the JSON catalog for the Android app. GitHub Actions does the transfer in a temporary cloud workspace, one file at a time. No MP3 files are committed to GitHub, and your computer need not download or hold the collection.

## Findings from the live browser inspection

Source: https://profmsanirijiyarlemo.net/lessons/category/Tafsirin-Ramadan

The site lists 18 year collections including 2026. The requested 17 year collections list 449 lessons with 437 marked as having audio. See reports/catalogue.csv. On the 2025 page, the first 24 lesson cards generally showed about 11–14 MB per recording. The 2025 Day 27 detail page exposed an MP3 via an HTML audio element, and the browser loaded its media metadata. The direct source was /storage/audio/Tafsirin-Ramadan/Ramadan_Tafsir_2025/27.mp3 on the official HTTPS host. This was a sample check, not proof that all 437 files work.

Estimated size at 12.5 MB per recording: 5.46 GB (decimal). At 20 MB: 8.74 GB. Older years may differ. The actual size is unknown until the inventory has verified HTTP headers. The script will not manufacture missing links or substitute recordings.

The 2025 listing had pagination with 24 lessons initially; the visible per-page selector allowed 48 or 96. The detail page exposed an HTML audio element. The scraper uses those observed structures. Site changes, robots.txt, network denial, missing audio or unsupported HEAD requests will require review, not bypass. No source audio files were copied or published in preparing this package.

## Step 1: Obtain permission

The official site displays a rights-reserved notice. Public downloads are not a license to host or monetize them. Obtain written authorization for copying, storing in your own R2 bucket, distribution in Android apps and advertisements if applicable. Confirm bulk automated access with the site operator. The website lists drsaniumaroffice@gmail.com and 08094731554 as office contacts.

Retain the permission yourself. Use a short private reference (such as the authorization email date or internal reference number) as PERMISSION_REFERENCE. No authorization is included with this package.

## Step 2: Set up GitHub

1. Create the suggested repository khdosky/rijiyar-lemo, preferably private while preparing it.
2. Extract this ZIP. Upload its contents to the repository root, including the hidden .github/workflows directory. The README and scripts must be at the root and scripts/ respectively. Git or a desktop client can preserve hidden folders.
3. In Settings > Environments, create an environment named redistribution-approved. Configure required reviewers if your plan supports this feature. Do not add the permission reference or transfer credentials until written authorization is received.
4. In Actions, select Ramadan Tafsir inventory and authorized transfer, then Run workflow. Select dry-run and a storage cap (default 8 GB). This needs no R2 credentials. It discovers all requested years, traverses the year pages, blocks media bodies during browsing and issues HEAD requests to measure source files. It writes reports/inventory.json to the Actions artifact named inventory. No R2 calls are made in the dry run.
5. Open the artifact privately and inspect errors, year counts and total_unique_bytes. A verified inventory requires matches with the inspected catalogue counts and positive file sizes. A discrepancy fails the workflow; review the website and update the expected counts or extraction logic only after verification. The live test of all files is still outstanding.

## Step 3: Configure Cloudflare R2 after permission

Create a Standard storage bucket named rijiyar-lemo. Keep it private until authorized publication. Create an R2 S3 API token with Object Read & Write permission restricted to this dedicated bucket. In the GitHub environment redistribution-approved, add these secrets:

| Secret | Meaning |
| --- | --- |
| R2_ACCOUNT_ID | Cloudflare account ID (not zone ID) |
| R2_ACCESS_KEY_ID | R2 S3 access key ID |
| R2_SECRET_ACCESS_KEY | R2 S3 secret access key |
| PERMISSION_REFERENCE | Private written permission reference |

Never put credentials in JSON, commits, chat, or screenshots. Add these environment **variables**:

| Variable | Value |
| --- | --- |
| R2_BUCKET_NAME | rijiyar-lemo (default) |
| R2_PUBLIC_BASE_URL | your authorized HTTPS audio domain, e.g. https://audio.example.com |

Using a custom hostname you own is preferable for production. A public R2 bucket exposes objects to the internet. Enable its custom-domain access only once the permission covers public distribution and the intended app. Do not use the private S3 API endpoint as the public URL. The script does not configure public access itself.

## Step 4: Run the authorized transfer

After written permission, run the workflow again, select authorized-upload, set the storage cap and enter exactly I_HAVE_WRITTEN_PERMISSION. If configured, approve the environment deployment. The upload job uses a fresh full inventory from the preceding job. It refuses incomplete results or a missing permission reference.

The bucket size calculation includes existing objects in the entire destination bucket, and estimates new objects before transferring anything. The default 8 decimal GB cap is a self-imposed safety margin, not an R2 quota. It does not monitor other buckets in the account, monthly average billing, other writers or request charges. Use a dedicated bucket and do not run other writers while this workflow runs. Account-wide storage could exceed the Cloudflare free tier even when this bucket fits.

Each file is downloaded into temporary storage on the GitHub runner, checked for an MP3 signature and exact inventory size, then uploaded to R2. Retries cover transient downloads and SDK errors. The source URL is hashed in R2 metadata. Already uploaded objects at the deterministic key are rechecked and skipped, without overwriting mismatches. Duplicate identical source URLs share a single R2 key. Content hashes are stored for validation, but separate URLs with identical content are not automatically deduplicated. Failed transfers leave existing successful objects in place, and a rerun resumes by checking them. A failure prevents publication of new data JSON. Reconcile existing objects if a response was lost after upload. No automatic deletion occurs.

Review transfer-report (private Actions artifact), then inspect your R2 objects. Keep secret values and permission reference private.

## App catalogue

The resulting data/collections.json contains all completed years and relative paths to data/ramadan-tafsir/YEAR.json. Each yearly file contains tracks with id, title, year, day, audio_url, source_page and size_bytes. The audio URL is constructed using your configured domain and the confirmed R2 key. Original basenames are preserved under unique lesson folders. Example layout, with no audio in this ZIP:

    R2: ramadan-tafsir/2025/ramadan-tafsir-2025-day-27-2025-27/27.mp3
    GitHub: data/collections.json
    GitHub: data/ramadan-tafsir/2025.json

If the repository is public after permission, a client can load its JSON via raw.githubusercontent.com/khdosky/rijiyar-lemo/main/data/collections.json. Use your actual default branch. If the repo stays private, publish authorized JSON through a separate approved public endpoint. Do not embed GitHub tokens in the app. Test a few public audio URLs from a device before releasing.

## Local metadata-only test (optional)

    python -m pip install -r requirements.txt
    python -m playwright install chromium
    python scripts/scrape.py --year 2025
    python scripts/transfer.py --max-storage-gb 8

A single-year inventory is intentionally ineligible for upload. Run the complete inventory using python scripts/scrape.py. Run tests using python -m unittest discover -s tests. The workflow is manual, with no scheduled trigger. This project was syntax-checked and tested locally with fixtures. Full-site crawling and R2 integration have not been executed here, and the operator should review the inventory before enabling publication.

Reference: https://developers.cloudflare.com/r2/examples/aws/boto3/
Reference: https://developers.cloudflare.com/r2/buckets/public-buckets/
Reference: https://docs.github.com/en/actions/how-tos/write-workflows/choose-what-workflows-do/use-secrets
