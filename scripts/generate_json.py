"""Only confirmed R2 objects become app-visible entries."""
from collections import defaultdict
from urllib.parse import quote, urlsplit
from common import *

def generate(uploaded, public_base, root=ROOT/"data"):
    p=urlsplit(public_base)
    if p.scheme!="https" or not p.hostname or p.username or p.password or p.query or p.fragment:
        raise ValueError("R2_PUBLIC_BASE_URL must be an HTTPS public base URL")
    groups=defaultdict(list)
    for row in uploaded:
        key=row["key"]
        title=row["title"]
        day=re.search(r"day-(\d+)",row["lesson_url"])
        groups[row["year"]].append({"id":urlsplit(row["lesson_url"]).path.rsplit("/",1)[-1],"title":title,"year":row["year"],"day":int(day[1]) if day else None,"audio_url":public_base.rstrip("/")+"/"+quote(key,safe="/"),"source_page":row["lesson_url"],"size_bytes":row["size_bytes"]})
    collections=[]
    for year,items in sorted(groups.items(),reverse=True):
        items.sort(key=lambda a:(a["day"] is None,a["day"] or 0,a["title"]))
        path=f"ramadan-tafsir/{year}.json"
        write_json(root/path,{"year":year,"title":f"Tafsirin Ramadan {year}","tracks":items})
        collections.append({"id":str(year),"title":f"Tafsirin Ramadan {year}","year":year,"count":len(items),"file":path})
    write_json(root/"collections.json",{"schema_version":1,"collections":collections})

if __name__=="__main__":
    require_permission()
    result=read_json(REPORTS/"transfer.json")
    if not result.get("complete"): raise SystemExit("Transfer is incomplete")
    generate(result["uploaded"],os.environ["R2_PUBLIC_BASE_URL"])
