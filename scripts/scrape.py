"""Discover live years; verify new/changed collections without downloading MP3s."""
import argparse
import re
from datetime import datetime, timezone
from urllib.error import HTTPError
from urllib.parse import urljoin, urlsplit
from common import *
from generate_json import DATA, STATE, build_year, publish

def parse_year_cards(cards):
    years={}
    for card in cards:
        url=card["url"]
        m=re.fullmatch(re.escape(CATEGORY)+r"/year/(\d{4})/?",url)
        if not m: continue
        year=int(m[1])
        if year<1000: continue
        text=card["text"]
        # Observed Hausa card labels; English equivalents supported if localized.
        lc=re.search(r"([\d,]+)\s+(?:Darussa|Lessons?)\b",text,re.I)
        ac=re.search(r"([\d,]+)\s+(?:da\s+Sauti|with\s+Audio|Audio)\b",text,re.I)
        if not lc or not ac:
            raise ValueError(f"Year {year}: lesson/audio counts missing; review site layout")
        lessons=int(lc[1].replace(",","")); audio=int(ac[1].replace(",",""))
        if lessons<audio or audio<0:
            raise ValueError(f"Year {year}: invalid counts")
        item={"url":url,"lessons":lessons,"audio":audio}
        if year in years and years[year]!=item:
            raise ValueError(f"Conflicting year cards: {year}")
        years[year]=item
    if not years: raise ValueError("No year cards found")
    return years

def plan_years(current,previous,full=False):
    if set(previous)-set(current):
        raise ValueError("Previously listed years disappeared; refusing to remove them automatically")
    return [y for y in sorted(current,reverse=True) if full or y==max(current) or previous.get(y)!={"lessons":current[y]["lessons"],"audio":current[y]["audio"]}]

def head_audio(url,rp):
    allowed(rp,url); delay(rp)
    with retry(lambda:request(url,"HEAD")) as response:
        size=int(response.headers.get("Content-Length") or 0)
        if response.status!=200 or size<=0 or not audio_type(response.headers.get("Content-Type","")):
            raise ValueError("Audio HEAD verification failed")
        return size

def main():
    from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeout
    parser=argparse.ArgumentParser()
    parser.add_argument("--full",action="store_true",help="Recheck all years")
    parser.add_argument("--preview",action="store_true",help="Do not update data files")
    args=parser.parse_args()
    previous={int(y):v for y,v in read_json(DATA/STATE)["years"].items()} if (DATA/STATE).exists() else {}
    full=args.full or datetime.now(timezone.utc).weekday()==6
    report={"started_utc":datetime.now(timezone.utc).isoformat(),"full_rescan":full,"complete":False,"checked_years":[]}
    try:
        rp=robots()
        with sync_playwright() as pw:
            browser=pw.chromium.launch(headless=True)
            ctx=browser.new_context(user_agent=AGENT,locale="en-US")
            def route_handler(route):
                req=route.request
                if req.resource_type in ("media","image","font") or re.search(r"\.(mp3|m4a|wav|ogg)(?:[?#]|$)",req.url,re.I):
                    route.abort()
                else: route.continue_()
            ctx.route("**/*",route_handler)
            page=ctx.new_page()
            def visit(url,selector):
                allowed(rp,url); delay(rp)
                response=page.goto(url,wait_until="domcontentloaded",timeout=60000)
                if not response or response.status>=400:
                    raise RuntimeError(f"Page unavailable: {url} ({response.status if response else 'unknown'})")
                safe_source(page.url)
                page.locator(selector).first.wait_for(state="attached",timeout=30000)
            visit(CATEGORY,'main a[href*="/year/"]')
            cards=page.locator('main a[href*="/year/"]').evaluate_all("(els)=>els.map(e=>({url:e.href,text:e.innerText}))")
            current=parse_year_cards(cards)
            counts={y:{"lessons":v["lessons"],"audio":v["audio"]} for y,v in current.items()}
            selected=plan_years(current,previous,full)
            print("DISCOVERED", sorted(current,reverse=True),"CHECKING",selected,flush=True)
            report["discovered_years"]=sorted(current,reverse=True)
            documents={}
            for year in sorted(current,reverse=True):
                expected=current[year]["lessons"]; audio_count=current[year]["audio"]
                if year not in selected:
                    documents[year]=read_json(DATA/f"ramadan-tafsir/{year}.json")
                    continue
                print(f"YEAR {year}: {expected} lessons, {audio_count} audio",flush=True)
                rows=[]
                if expected:
                    prefix=f"/lessons/ramadan-tafsir-{year}-"
                    selector=f'main a[href*="{prefix}"]'
                    visit(current[year]["url"],selector)
                    def lesson_links():
                        found=page.locator(selector).evaluate_all("(els)=>Array.from(new Set(els.map(e=>e.href)))")
                        return [safe_source(u) for u in found if urlsplit(u).path.startswith(prefix)]
                    lessons=set(lesson_links())
                    per_page=page.locator("#per-page")
                    if len(lessons)<expected and per_page.count():
                        largest=per_page.locator("option").evaluate_all("(els)=>els.map(e=>({value:e.value,label:e.textContent.trim()})).filter(o=>/^\\d+$/.test(o.label)).sort((a,b)=>Number(b.label)-Number(a.label))[0]")
                        if largest and int(largest["label"])>len(lessons):
                            target=min(expected,int(largest["label"]))
                            delay(rp)
                            per_page.select_option(value=largest["value"])
                            page.wait_for_function("""({prefix,target})=>new Set(Array.from(document.querySelectorAll('main a[href]')).map(a=>a.href).filter(x=>x.includes(prefix))).size>=target""",arg={"prefix":prefix,"target":target},timeout=30000)
                            lessons=set(lesson_links())
                    while len(lessons)<expected:
                        next_button=page.get_by_role("button",name=re.compile(r"^(Next|Na gaba)$",re.I))
                        if next_button.count()!=1 or not next_button.is_enabled():
                            raise ValueError(f"{year}: pagination incomplete, found {len(lessons)} of {expected}")
                        before=lesson_links()
                        delay(rp); next_button.click()
                        page.wait_for_function("""({prefix,before})=>Array.from(document.querySelectorAll('main a[href]')).some(a=>a.href.includes(prefix)&&!before.includes(a.href))""",arg={"prefix":prefix,"before":before},timeout=30000)
                        new=set(lesson_links())-lessons
                        if not new: raise ValueError("Pagination did not advance")
                        lessons.update(new)
                    if len(lessons)!=expected:
                        raise ValueError(f"{year}: lesson count mismatch")
                    for lesson in sorted(lessons):
                        visit(lesson,"main h1")
                        row={"year":year,"lesson_url":lesson,"title":page.locator("main h1").first.inner_text().strip()}
                        audio=page.locator("main audio")
                        try:
                            audio.first.wait_for(state="attached",timeout=4000)
                        except PlaywrightTimeout:
                            row["status"]="no_audio";rows.append(row);continue
                        src=audio.first.evaluate("(e)=>e.getAttribute('src') || e.querySelector('source')?.getAttribute('src') || e.currentSrc")
                        if not src: raise ValueError(f"Audio has no public source: {lesson}")
                        url=safe_source(urljoin(lesson,src))
                        if not urlsplit(url).path.lower().endswith(".mp3"):
                            raise ValueError("Expected MP3 source")
                        row.update(status="verified",source_url=url,size_bytes=head_audio(url,rp))
                        rows.append(row)
                        print(year,"verified",row["title"],flush=True)
                documents[year]=build_year(year,rows,expected,audio_count)
                report["checked_years"].append(year)
            browser.close()
        if not args.preview:
            publish(documents,counts)
        report.update(complete=True,preview=args.preview,years=len(documents),tracks=sum(len(d["tracks"]) for d in documents.values()))
        print("RESULT",report,flush=True)
    except Exception as e:
        report["error"]=str(e)[:1000]
        raise
    finally:
        write_json(REPORTS/"sync-report.json",report)

if __name__=="__main__": main()
