"""Permission-gated copy to R2. No credentials used in dry-run."""
import argparse
import hashlib
import tempfile
from pathlib import PurePosixPath
from urllib.parse import urlsplit, unquote
from common import *

def object_key(row):
    year=int(row["year"])
    if year not in YEAR_COUNTS: raise ValueError("Year outside scope")
    url=safe_source(row["source_url"])
    name=PurePosixPath(unquote(urlsplit(url).path)).name
    if not name.lower().endswith(".mp3") or name in (".","..") or "\\" in name or any(ord(c)<32 for c in name):
        raise ValueError("Unsafe audio filename")
    slug=urlsplit(row["lesson_url"]).path.rsplit("/",1)[-1]
    if not re.fullmatch(r"ramadan-tafsir-"+str(year)+r"-[a-zA-Z0-9-]+",slug):
        raise ValueError("Unexpected lesson slug")
    return f"ramadan-tafsir/{year}/{slug}/{name}"

def source_id(row):
    return hashlib.sha256(row["source_url"].encode()).hexdigest()

def download(row,file,remaining,rp):
    url=row["source_url"]
    allowed(rp,url)
    delay(rp)
    with request(url) as res:
        if res.status!=200 or not audio_type(res.headers.get("Content-Type","")):
            raise ValueError("Unexpected audio response")
        expected=int(row["size_bytes"])
        count=0; digest=hashlib.sha256()
        with open(file,"wb") as out:
            first=res.read(8192)
            if not (first.startswith(b"ID3") or (len(first)>1 and first[0]==255 and first[1]&224==224)):
                raise ValueError("File does not start with an MP3 signature")
            for chunk in iter(lambda: res.read(1024*1024),b""):
                if first:
                    chunk=first+chunk; first=b""
                count+=len(chunk)
                if count>remaining or count>expected:
                    raise ValueError("Storage cap or reported size exceeded")
                out.write(chunk); digest.update(chunk)
            if first:
                count+=len(first)
                if count>remaining or count>expected: raise ValueError("Size exceeded")
                out.write(first);digest.update(first)
        if count!=expected: raise ValueError(f"Actual size {count} differs from verified {expected}")
        return count,digest.hexdigest()

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--upload",action="store_true")
    ap.add_argument("--max-storage-gb",type=float,default=8)
    args=ap.parse_args()
    if args.max_storage_gb<=0: raise SystemExit("Storage cap must be positive")
    cap=int(args.max_storage_gb*1_000_000_000)
    doc=read_json(MANIFEST)
    rows=[r for r in doc["rows"] if r["status"] in ("verified","duplicate_source")]
    required=sum(int(r["size_bytes"]) for r in rows if r["status"]=="verified")
    print(f"Verified unique audio bytes: {required:,}. Bucket cap: {cap:,}.")
    if not args.upload:
        print("Dry run only. No R2 access or writes.")
        return
    require_permission()
    if not doc.get("complete") or not doc.get("full_scope"): raise SystemExit("Upload blocked: full verified inventory required")
    import boto3
    from botocore.config import Config
    from botocore.exceptions import ClientError
    account=os.environ["R2_ACCOUNT_ID"]
    if not re.fullmatch(r"[0-9a-fA-F]{32}",account): raise SystemExit("Invalid R2 account ID")
    bucket=os.environ.get("R2_BUCKET_NAME","rijiyar-lemo")
    client=boto3.client("s3", endpoint_url=f"https://{account}.r2.cloudflarestorage.com",aws_access_key_id=os.environ["R2_ACCESS_KEY_ID"],aws_secret_access_key=os.environ["R2_SECRET_ACCESS_KEY"],region_name="auto",config=Config(retries={"mode":"standard","max_attempts":5},signature_version="s3v4"))
    existing={}
    for page in client.get_paginator("list_objects_v2").paginate(Bucket=bucket):
        existing.update({o["Key"]:o["Size"] for o in page.get("Contents",[])})
    used=sum(existing.values())
    if used>cap: raise SystemExit("Bucket already exceeds cap")
    keys_by_source={}
    for row in rows:
        keys_by_source.setdefault(row["source_url"],object_key(row))
    projected=used+sum(int(r["size_bytes"]) for r in rows if r["status"]=="verified" and keys_by_source[r["source_url"]] not in existing)
    if projected>cap: raise SystemExit(f"Preflight storage cap exceeded: {projected:,} bytes")
    rp=robots()
    uploaded=[]; errors=[]; objects={}
    for row in rows:
        key=keys_by_source[row["source_url"]]
        try:
            expected=int(row["size_bytes"])
            sid=source_id(row)
            if key not in objects:
                if key in existing:
                    meta=client.head_object(Bucket=bucket,Key=key)
                    if meta["ContentLength"]!=expected or meta["Metadata"].get("source-sha256")!=sid:
                        raise ValueError("Existing object differs; refusing overwrite")
                    print("SKIP verified existing",key,flush=True)
                else:
                    if used+expected>cap: raise ValueError("Storage cap reached")
                    with tempfile.TemporaryDirectory() as tmp:
                        file=Path(tmp)/"audio.mp3"
                        count,digest=retry(lambda:download(row,file,cap-used,rp))
                        client.upload_file(str(file),bucket,key,ExtraArgs={"ContentType":"audio/mpeg","Metadata":{"source-sha256":sid,"audio-sha256":digest}})
                        meta=client.head_object(Bucket=bucket,Key=key)
                        if meta["ContentLength"]!=count or meta["Metadata"].get("audio-sha256")!=digest:
                            raise RuntimeError("R2 verification failed; inspect object before retry")
                        used+=count
                        existing[key]=count
                        print("COPIED",key,flush=True)
                objects[key]=True
            uploaded.append({**row,"key":key})
        except Exception as e:
            errors.append({"lesson_url":row["lesson_url"],"error":str(e)[:500]})
            # Stop after an uncertain upload so the size estimate cannot drift.
            break
        write_json(REPORTS/"transfer.json",{"complete":False,"uploaded":uploaded,"errors":errors,"bucket_bytes":used})
    result={"complete":not errors and len(uploaded)==len(rows),"uploaded":uploaded,"errors":errors,"bucket_bytes":used}
    write_json(REPORTS/"transfer.json",result)
    if not result["complete"]: raise SystemExit("Incomplete transfer; fix errors and rerun. No app JSON published.")

if __name__=="__main__": main()
