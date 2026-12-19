"""Metadata-only crawl. Browsers block audio bodies. HEAD checks audio headers."""
import argparse
import re
from datetime import datetime, timezone
from urllib.parse import urljoin, urlsplit
from collections import Counter
from playwright.sync_api import sync_playwright
from common import *

def head_audio(url, rp):
    allowed(rp,url)
    delay(rp)
    with retry(lambda: request(url,"HEAD")) as response:
        size = int(response.headers.get("Content-Length") or 0)
        mime = response.headers.get("Content-Type","")
        if response.status != 200 or size <= 0 or not audio_type(mime):
            raise ValueError(f"Unverified media: status={response.status}, size={size}, type={mime}")
        return size

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--year",type=int, action="append",help="Optional test year(s)")
    args = ap.parse_args()
    rp=robots()
    allowed(rp,CATEGORY)
    selected=set(args.year or YEAR_COUNTS)
    if not selected.issubset(YEAR_COUNTS):
        raise SystemExit("Choose a requested catalogue year.")
    rows, summaries, errors = [], [], []
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        context = browser.new_context(user_agent=AGENT, locale="en-US")
        def route_handler(route):
            req=route.request
            if req.resource_type in ("media","image","font") or re.search(r"\.(mp3|m4a|wav|ogg)(?:[?#]|$)",req.url,re.I):
                route.abort()
            else:
                route.continue_()
        context.route("**/*",route_handler)
        page=context.new_page()
        def visit(url, selector):
            allowed(rp,url)
            delay(rp)
            def load():
                response=page.goto(url,wait_until="domcontentloaded",timeout=60000)
                if not response or response.status >= 400:
                    raise RuntimeError(f"Page unavailable: {url}, status {response.status if response else 'unknown'}")
                page.locator(selector).first.wait_for(state="attached",timeout=30000)
            # Fail closed on access denial, no circumventing site protections.
            load()
        visit(CATEGORY,'main a[href*="/year/"]')
        links=page.locator('main a[href*="/year/"]').evaluate_all("(els)=>els.map(e=>e.href)")
        year_urls={}
        for url in links:
            m=re.fullmatch(re.escape(CATEGORY)+r"/year/(\d{4})",url)
            if m and int(m[1])<=2025:
                year_urls[int(m[1])]=url
        if set(year_urls)!=set(YEAR_COUNTS):
            errors.append({"error":"Catalogue year set changed", "found":sorted(year_urls)})
        seen_urls=set()
        seen_audio=set()
        for year in sorted(selected,reverse=True):
            expected, expected_audio=YEAR_COUNTS[year]
            summary={"year":year,"catalogue_lessons":expected,"catalogue_audio":expected_audio}
            summaries.append(summary)
            if year not in year_urls:
                errors.append({"year":year,"error":"Year not found"}); continue
            try:
                prefix=f"/lessons/ramadan-tafsir-{year}-"
                selector=f'main a[href*="{prefix}"]'
                visit(year_urls[year], selector)
                per_page=page.locator("#per-page")
                if per_page.count() and expected>24:
                    per_page.select_option(label="48")
                    page.wait_for_function("""({prefix,expected})=>new Set(Array.from(document.querySelectorAll('main a[href]')).map(a=>a.href).filter(x=>x.includes(prefix))).size>=expected""",arg={"prefix":prefix,"expected":expected},timeout=30000)
                lessons=page.locator(selector).evaluate_all("(els)=>Array.from(new Set(els.map(e=>e.href)))")
                lessons=[u for u in lessons if urlsplit(u).path.startswith(prefix)]
                summary["discovered_lessons"]=len(lessons)
                if len(lessons)!=expected:
                    errors.append({"year":year,"error":f"Expected {expected} lessons, found {len(lessons)}"})
                for lesson in lessons:
                    if lesson in seen_urls: continue
                    seen_urls.add(lesson)
                    row={"year":year,"lesson_url":lesson,"status":"unverified"}
                    rows.append(row)
                    try:
                        visit(lesson,"main h1")
                        row["title"]=page.locator("main h1").first.inner_text().strip()
                        audio=page.locator("main audio")
                        try:
                            audio.first.wait_for(state="attached",timeout=4000)
                        except Exception:
                            row["status"]="no_audio"; continue
                        src=audio.first.evaluate("(e)=>e.getAttribute('src') || e.querySelector('source')?.getAttribute('src') || e.currentSrc")
                        if not src:
                            raise RuntimeError("Audio element has no public source")
                        url=safe_source(urljoin(lesson,src))
                        if not urlsplit(url).path.lower().endswith(".mp3"):
                            raise ValueError("Expected MP3, review source")
                        row["source_url"]=url
                        row["size_bytes"]=head_audio(url,rp)
                        if url in seen_audio:
                            row["status"]="duplicate_source"
                        else:
                            row["status"]="verified"; seen_audio.add(url)
                    except Exception as e:
                        row["error"]=str(e)[:500]
                    print(year,row["status"],row.get("title",lesson),flush=True)
            except Exception as e:
                errors.append({"year":year,"error":str(e)[:500]})
            yearrows=[r for r in rows if r["year"]==year]
            verified=sum(r["status"] in ("verified","duplicate_source") for r in yearrows)
            summary.update(verified_audio=verified,missing_audio=sum(r["status"]=="no_audio" for r in yearrows),verified_bytes=sum(r.get("size_bytes",0) for r in yearrows if r["status"]=="verified"))
            if verified!=expected_audio:
                errors.append({"year":year,"error":f"Expected {expected_audio} audio entries, verified {verified}"})
            write_json(MANIFEST, {"complete":False,"rows":rows,"years":summaries,"errors":errors})
        browser.close()
    complete=not errors and all(r["status"] in ("verified","duplicate_source","no_audio") for r in rows) and len(rows)==sum(YEAR_COUNTS[y][0] for y in selected)
    doc={"source":CATEGORY,"created_utc":datetime.now(timezone.utc).isoformat(),"complete":complete,"full_scope":selected==set(YEAR_COUNTS),"years":summaries,"rows":rows,"errors":errors,"total_unique_bytes":sum(r.get("size_bytes",0) for r in rows if r["status"]=="verified"),"statuses":dict(Counter(r["status"] for r in rows))}
    write_json(MANIFEST,doc)
    print("RESULT",doc["statuses"], "bytes:",doc["total_unique_bytes"],"complete:",complete)
    if not complete: raise SystemExit("Inventory incomplete. Review reports/inventory.json. No uploads performed.")

if __name__=="__main__": main()
