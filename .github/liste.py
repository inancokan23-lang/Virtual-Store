"""Ana klasordeki, apks/ klasorundeki ve Releases'teki APK'lardan store.json uretir."""
import glob, hashlib, json, os, re, subprocess, tempfile, zipfile
from urllib.parse import quote

def oku(path, url):
    t = subprocess.run(["aapt", "dump", "badging", path], capture_output=True, text=True).stdout
    p = re.search(r"package: name='([^']+)' versionCode='(\d+)' versionName='([^']*)'", t)
    if not p:
        print("ATLANDI (okunamadi):", url); return None
    ad = re.search(r"^application-label:'(.*)'$", t, re.M)
    sdk = re.search(r"sdkVersion:'(\d+)'", t)
    a = dict(package=p[1], name=ad[1] if ad else p[1], versionCode=int(p[2]), versionName=p[3], apk=url,
             sha256=hashlib.sha256(open(path, "rb").read()).hexdigest(), size=os.path.getsize(path),
             minSdk=int(sdk[1]) if sdk else 1)
    ikon = [(int(d), f) for d, f in re.findall(r"application-icon-(\d+):'([^']+)'", t) if f.endswith((".png", ".webp"))]
    if not ikon:  # sadece uyarlanabilir ikon varsa klasik ikonu ara
        with zipfile.ZipFile(path) as z:
            ikon = [(z.getinfo(n).file_size, n) for n in z.namelist() if re.search(r"/ic_launcher\.(png|webp)$", n)]
    if ikon:
        f = max(ikon)[1]; os.makedirs("icons", exist_ok=True)
        a["icon"] = "icons/" + p[1] + os.path.splitext(f)[1]
        with zipfile.ZipFile(path) as z: a["_ikon"] = z.read(f)
    return a

def hepsi(tmp):
    for f in sorted(glob.glob("*.apk") + glob.glob("apks/*.apk")):
        yield f, quote(f)
    repo = os.environ.get("GITHUB_REPOSITORY")
    if repo:
        r = subprocess.run(["gh", "api", "--paginate", f"repos/{repo}/releases", "--jq",
            '.[]|select(.draft|not)|.assets[]|select(.name|endswith(".apk"))|.browser_download_url'], capture_output=True, text=True, check=True)
        for i, u in enumerate(r.stdout.split()):
            f = f"{tmp}/{i}.apk"; subprocess.run(["curl", "-fsSL", "-o", f, u], check=True); yield f, u

apps = {}
with tempfile.TemporaryDirectory() as tmp:
    for f, u in hepsi(tmp):
        a = oku(f, u)
        if a and (a["package"] not in apps or a["versionCode"] > apps[a["package"]]["versionCode"]): apps[a["package"]] = a
os.makedirs("icons", exist_ok=True)
open("icons/.gitkeep", "w").close()
for k, a in apps.items():
    if "_ikon" in a: open(a["icon"], "wb").write(a.pop("_ikon"))
    b = f"bilgi/{k}.json"
    if os.path.exists(b): a.update({x: y for x, y in json.load(open(b, encoding="utf-8")).items() if x in ("name", "summary", "description", "changes", "screenshots")})
json.dump({"name": "Virtual Store", "apps": sorted(apps.values(), key=lambda a: a["name"])}, open("store.json", "w", encoding="utf-8"), ensure_ascii=False, indent=2)
print("\n".join(f"{a['name']} {a['versionName']} ({a['versionCode']})" for a in apps.values()) or "APK yok")
