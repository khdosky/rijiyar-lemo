import json
import os
import re
import time
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import Request, urlopen, HTTPRedirectHandler, build_opener
from urllib.error import HTTPError
from urllib.robotparser import RobotFileParser

BASE = "https://profmsanirijiyarlemo.net"
CATEGORY = BASE + "/lessons/category/Tafsirin-Ramadan"
HOST = urlsplit(BASE).hostname
AGENT = "RamadanTafsirArchive/1.0"
YEAR_COUNTS = {2025:(27,27),2024:(27,27),2023:(27,27),2022:(27,21),2021:(27,27),2020:(17,15),2019:(27,27),2018:(27,27),2017:(27,27),2016:(27,26),2015:(27,26),2014:(27,27),2013:(27,27),2012:(27,27),2010:(27,27),2008:(27,27),2007:(27,25)}
ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "reports"
MANIFEST = REPORTS / "inventory.json"

def safe_source(url):
    parsed = urlsplit(url)
    if parsed.scheme != "https" or parsed.hostname != HOST or parsed.username or parsed.password or parsed.port not in (None,443):
        raise ValueError("Source is not the approved HTTPS website")
    return url

class SameHostRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        safe_source(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)

def request(url, method="GET", headers=None):
    return build_opener(SameHostRedirect()).open(Request(safe_source(url), method=method, headers={"User-Agent":AGENT, "Accept-Encoding":"identity", **(headers or {})}), timeout=60)

def retry(fn, attempts=3):
    for i in range(attempts):
        try:
            return fn()
        except Exception as e:
            if isinstance(e, HTTPError) and e.code not in (408,429,500,502,503,504):
                raise
            if i == attempts-1:
                raise
            delay = min(60, 2**(i+1))
            if isinstance(e, HTTPError):
                value = e.headers.get("Retry-After","")
                if value.isdigit(): delay = max(delay, int(value))
                elif value: raise
            time.sleep(delay)

def robots():
    rp = RobotFileParser()
    url = BASE + "/robots.txt"
    try:
        with retry(lambda: request(url)) as response:
            rp.parse(response.read(1000000).decode("utf-8", errors="replace").splitlines())
    except HTTPError as e:
        if e.code in (404,410):
            rp.parse([])
        else: raise
    return rp

def allowed(rp,url):
    safe_source(url)
    if not rp.can_fetch(AGENT,url):
        raise RuntimeError("robots.txt prohibits this URL: " + url)

def delay(rp):
    time.sleep(max(1, rp.crawl_delay(AGENT) or rp.crawl_delay("*") or 0))

def write_json(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix+".tmp")
    tmp.write_text(json.dumps(obj, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
    tmp.replace(path)

def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))

def audio_type(content_type):
    return content_type.split(";")[0].lower().strip() in ("audio/mpeg","audio/mp3","audio/x-mpeg","application/octet-stream","binary/octet-stream")

def require_permission():
    if os.environ.get("REDISTRIBUTION_CONFIRMATION") != "I_HAVE_WRITTEN_PERMISSION":
        raise SystemExit("Upload blocked: explicit redistribution confirmation required.")
    if not os.environ.get("PERMISSION_REFERENCE","").strip():
        raise SystemExit("Upload blocked: written permission reference required.")
