"""Generate the app catalogue from verified metadata only; no media is copied."""
import re
from collections import defaultdict
from urllib.parse import urlsplit
from common import CATEGORY, ROOT, safe_source, read_json, write_json

DATA=ROOT/"data"
STATE="catalogue-state.json"

def as_track(row):
    year=int(row["year"])
    lesson=safe_source(row["lesson_url"])
    source=safe_source(row["source_url"])
    slug=urlsplit(lesson).path.rsplit("/",1)[-1]
    if not re.fullmatch(r"ramadan-tafsir-"+str(year)+r"-[a-zA-Z0-9-]+",slug):
        raise ValueError(f"Unexpected lesson slug {slug}")
    parsed=urlsplit(source)
    if not parsed.path.lower().endswith(".mp3") or parsed.query or parsed.fragment:
        raise ValueError("Expected stable public MP3 URL")
    size=int(row["size_bytes"])
    if size<=0 or not row["title"].strip():
        raise ValueError("Missing title or size")
    day=re.search(r"day-(\d+)",slug)
    return {"id":slug,"title":row["title"],"year":year,"day":int(day[1]) if day else None,"audio_url":source,"source_page":lesson,"size_bytes":size}

def build_year(year,rows,expected,audio_count):
    if len(rows)!=expected or len({r["lesson_url"] for r in rows})!=expected:
        raise ValueError(f"{year}: expected {expected} unique lessons")
    if any(int(r["year"])!=year or r["status"] not in ("verified","duplicate_source","no_audio") for r in rows):
        raise ValueError(f"{year}: incomplete inventory")
    tracks=[as_track(r) for r in rows if r["status"] in ("verified","duplicate_source")]
    if len(tracks)!=audio_count:
        raise ValueError(f"{year}: expected {audio_count} audio entries, found {len(tracks)}")
    tracks.sort(key=lambda t:(t["day"] is None,t["day"] or 0,t["title"],t["id"]))
    return {"year":year,"title":f"Tafsirin Ramadan {year}","tracks":tracks}

def publish(documents,counts,root=DATA):
    if set(documents)!=set(counts) or not documents:
        raise ValueError("Incomplete catalogue")
    index=[]
    for year,doc in sorted(documents.items(),reverse=True):
        if doc["year"]!=year or len(doc["tracks"])!=counts[year]["audio"]:
            raise ValueError(f"Invalid document {year}")
        for t in doc["tracks"]:
            safe_source(t["audio_url"])
        path=f"ramadan-tafsir/{year}.json"
        index.append({"id":str(year),"title":doc["title"],"year":year,"count":len(doc["tracks"]),"file":path})
    for year,doc in documents.items():
        write_json(root/f"ramadan-tafsir/{year}.json",doc)
    write_json(root/"collections.json",{"schema_version":1,"collections":index})
    write_json(root/STATE,{"schema_version":1,"source":CATEGORY,"years":{str(y):counts[y] for y in sorted(counts,reverse=True)}})

def from_inventory(inventory, root=DATA):
    if inventory.get("source")!=CATEGORY or not inventory.get("complete") or not inventory.get("full_scope") or inventory.get("errors"):
        raise ValueError("Need a completed source inventory")
    rows=defaultdict(list)
    for row in inventory["rows"]:
        rows[int(row["year"])].append(row)
    docs={}; counts={}
    for summary in inventory["years"]:
        year=int(summary["year"])
        expected=int(summary["catalogue_lessons"])
        audio=int(summary["catalogue_audio"])
        docs[year]=build_year(year,rows[year],expected,audio)
        counts[year]={"lessons":expected,"audio":audio}
    if set(rows)!=set(docs):
        raise ValueError("Unlisted year in inventory")
    publish(docs,counts,root)

if __name__=="__main__":
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument("inventory",type=__import__("pathlib").Path)
    args=parser.parse_args()
    from_inventory(read_json(args.inventory))
