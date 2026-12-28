#!/usr/bin/env python3
"""Build playlists from config/sources.json, keeping only broadcaster-hosted streams."""
import argparse, collections, concurrent.futures as cf, datetime, json, pathlib, re, sys, urllib.parse, urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
ATTR = re.compile(r'([\w-]+)="([^"]*)"')
UA = "Mozilla/5.0 (playlist-builder)"
SECRET = re.compile(r'[?&](username|password|user|pass|token|auth|key|sig|signature|hdnts|hdnea)=', re.I)
CATEGORIES = [("News", r"news|noticias|info\b|24h|al ?jazeera|arabiya|hadath|france 24|cgtn|إخبار"),
              ("Sports", r"sport|deporte|teledeporte"), ("Kids", r"kids|kika|junior|cocuk|çocuk"),
              ("Music", r"music|musik|müzik"), ("Documentary", r"documentar|belgesel")]
LANGS = {"arabic": "Arabic", "arabi": "Arabic", "عربي": "Arabic", "english": "English", "français": "French",
         "french": "French", "español": "Spanish", "espanol": "Spanish"}

def parse(text):
    """Return (entries, errors). Each entry: extinf, extra (#EXTVLCOPT etc.), url."""
    lines = text.lstrip("\ufeff").splitlines()
    if not lines or not lines[0].startswith("#EXTM3U"):
        raise ValueError("missing #EXTM3U header")
    out, bad, info, extra = [], 0, None, []
    for line in (l.strip() for l in lines[1:]):
        if line.startswith("#EXTINF"):
            bad += info is not None
            info, extra = line, []
        elif line.startswith("#"):
            if info: extra.append(line)
        elif line:
            if info and re.match(r"https?://[^\s]+$", line):
                out.append({"extinf": info, "extra": extra, "url": line})
            else:
                bad += 1
            info, extra = None, []
    return out, bad

def parse_any(text):
    """Accept M3U, or plain lines holding a URL or "name | url"."""
    text = text.lstrip("\ufeff \r\n")
    if text.startswith("#EXTM3U"):
        return parse(text)
    if "#EXTINF" in text:
        return parse("#EXTM3U\n" + text)
    out = []
    for line in text.splitlines():
        m = re.search(r"https?://[^\s|]+", line)
        if m:
            name = line[:m.start()].strip(" |,-:\t") or urllib.parse.urlsplit(m.group()).hostname or "Unknown"
            out.append({"extinf": "#EXTINF:-1," + name, "extra": [], "url": m.group()})
    return out, 0

def official(url, domains):
    p = urllib.parse.urlsplit(url)
    if p.username or p.password or SECRET.search(url):
        return None
    host = p.hostname or ""
    return next((d for d in domains if host == d["domain"] or host.endswith("." + d["domain"])), None)

def key(url):
    p = urllib.parse.urlsplit(url)
    return urllib.parse.urlunsplit((p.scheme.lower(), p.netloc.lower(), p.path, p.query, ""))

def describe(entry, dom):
    attrs = dict(ATTR.findall(entry["extinf"]))
    name = ATTR.sub("", entry["extinf"]).split(",", 1)[-1].strip() or attrs.get("tvg-name", "Unknown")
    m = re.search(r"\.([a-z]{2})(@|$)", attrs.get("tvg-id", ""))
    country = (attrs.get("tvg-country") or (m.group(1) if m else "") or dom["country"]).split(";")[0].upper()
    country = "GB" if country == "UK" else country
    language = attrs.get("tvg-language") or dom["language"] or next(
        (v for k, v in LANGS.items() if k in name.lower()), "Unspecified")
    category = next((c for c, rx in CATEGORIES if re.search(rx, name, re.I)), "General")
    return dict(name=name, country=country, language=language, category=category, broadcaster=dom["broadcaster"])

def merge(found, previous, failed):
    """Keep channels of failed sources from the previous run."""
    for k, ch in previous.items():
        if set(ch["sources"]) & failed:
            found[k] = ch
    return found

def fetch(src, override):
    if "path" in src:
        return src["path"].read_text(encoding="utf-8-sig", errors="replace")
    if src["name"] in override:
        return pathlib.Path(override[src["name"]]).read_text(encoding="utf-8", errors="replace")
    req = urllib.request.Request(src["url"], headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=90) as r:
        return r.read().decode("utf-8", errors="replace")

def probe(ch):
    headers = {"User-Agent": UA}
    for line in ch["extra"]:
        for opt, h in (("http-user-agent=", "User-Agent"), ("http-referrer=", "Referer")):
            if opt in line: headers[h] = line.split(opt, 1)[1]
    try:
        with urllib.request.urlopen(urllib.request.Request(ch["url"], headers=headers), timeout=15) as r:
            head = r.read(4096)
        return None if b"#EXTM3U" in head or ".m3u8" not in ch["url"] else "not an HLS playlist"
    except Exception as e:
        return str(e)[:120]

def write(path, text):
    p = ROOT / path
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text.rstrip() + "\n", encoding="utf-8")

def md(s):
    return s.replace("|", "\\|").replace("[", "(").replace("]", ")")

def grouped(title, chans, field):
    g = collections.defaultdict(list)
    for c in chans: g[c[field]].append(c)
    out = [f"# {title}", ""]
    for k in sorted(g):
        out += [f"## {k} ({len(g[k])})", ""] + [f"- [{md(c['name'])}]({c['url']})" for c in g[k]] + [""]
    return "\n".join(out)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true", help="probe each stream (never removes channels)")
    ap.add_argument("--source-file", action="append", default=[], metavar="NAME=PATH")
    args = ap.parse_args()
    override = dict(s.split("=", 1) for s in args.source_file)
    load = lambda p: json.loads((ROOT / p).read_text(encoding="utf-8"))
    sources, domains = load("config/sources.json"), load("config/official_domains.json")
    sources += [{"name": "upload:" + f.name, "path": f} for f in sorted((ROOT / "uploads").glob("*"))
                if f.suffix.lower() in (".txt", ".m3u", ".m3u8")]
    old = ROOT / "data/channels.json"
    previous = {key(c["url"]): c for c in load("data/channels.json")} if old.exists() else {}

    found, failed, status, rejected = {}, set(), [], {}
    for src in sources:
        try:
            entries, bad = (parse_any if "path" in src else parse)(fetch(src, override))
            if not entries: raise ValueError("no channels")
        except Exception as e:
            failed.add(src["name"])
            status.append({"name": src["name"], "ok": False, "error": str(e)[:200]})
            continue
        status.append({"name": src["name"], "ok": True, "entries": len(entries), "malformed": bad,
                       "local_copy": src["name"] in override})
        for e in entries:
            dom = official(e["url"], domains)
            k = key(e["url"])
            if not dom:
                rejected.setdefault(k, src["name"])
            elif k in found:
                ch = found[k]
                if src["name"] not in ch["sources"]: ch["sources"].append(src["name"])
                logo = re.search(r'tvg-logo="[^"]+"', e["extinf"])
                if logo and not re.search(r'tvg-logo="[^"]+"', ch["extinf"]):
                    base = re.sub(r'\s*tvg-logo=""', "", ch["extinf"])
                    ch["extinf"] = base.replace("#EXTINF:-1", "#EXTINF:-1 " + logo.group(0), 1)
            else:
                found[k] = {**e, **describe(e, dom), "sources": [src["name"]]}

    merge(found, previous, failed)
    chans = sorted(found.values(), key=lambda c: (c["country"], c["name"].lower(), c["url"]))
    if not chans or len(chans) < 0.7 * len(previous):
        sys.exit(f"refusing to publish: {len(chans)} channels vs {len(previous)} before; {status}")

    playlist = "#EXTM3U\n" + "\n".join("\n".join([c["extinf"], *c["extra"], c["url"]]) for c in chans) + "\n"
    assert len(parse(playlist)[0]) == len(chans), "generated playlist is invalid"
    write("ALL_CHANNELS.m3u", playlist)
    write("ALL_CHANNELS.txt", "\n".join(f"{c['name']} | {c['url']}" for c in chans))
    write("data/channels.json", json.dumps(chans, ensure_ascii=False, indent=1))
    write("COUNTRIES.md", grouped("القنوات حسب الدولة (رمز ISO)", chans, "country"))
    write("LANGUAGES.md", grouped("القنوات حسب اللغة", chans, "language"))
    write("CATEGORIES.md", grouped("القنوات حسب التصنيف (تصنيف تقريبي من اسم القناة)", chans, "category"))

    hosts = collections.Counter(urllib.parse.urlsplit(k).hostname for k in rejected)
    write("reports/unverified.md", "\n".join(
        ["# روابط غير متحقق من ترخيصها (غير منشورة)", "",
         f"العدد: {len(rejected)}. لا تُنشر الروابط نفسها. عدم إدراجها لا يعني أنها غير قانونية.",
         "", "## أكثر 100 مضيف", "", "| المضيف | العدد |", "|---|---|"]
        + [f"| {h} | {n} |" for h, n in sorted(hosts.items(), key=lambda x: (-x[1], x[0]))[:100]]))
    down = []
    if args.check:
        with cf.ThreadPoolExecutor(16) as ex:
            down = [(c, err) for c, err in zip(chans, ex.map(probe, chans)) if err]
        head = f"فُحص {len(chans)} رابطاً، وتعذر التحقق من {len(down)}. لم تُحذف أي قناة. قد يكون السبب حجباً جغرافياً."
    else:
        head = "لم يُجرَ فحص البث في هذا التشغيل."
    write("reports/unreachable.md", "\n".join(["# قنوات تعذر التحقق من عملها", "", head, ""] +
          [f"- {md(c['name'])} — {c['url']} — `{err.replace('`', '')}`" for c, err in down]))
    write("reports/sources_status.json", json.dumps(status, ensure_ascii=False, indent=1))
    count = lambda f: dict(sorted(collections.Counter(c[f] for c in chans).items()))
    write("STATS.json", json.dumps({
        "updated_utc": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%MZ"),
        "channels": len(chans), "unverified_excluded": len(rejected),
        "sources_ok": len(sources) - len(failed), "sources_failed": sorted(failed),
        "streams_checked": bool(args.check), "streams_failed_check": len(down) if args.check else None,
        "by_country": count("country"), "by_language": count("language"), "by_category": count("category"),
    }, ensure_ascii=False, indent=1))
    print(len(chans), "channels;", len(rejected), "excluded;", status)

if __name__ == "__main__":
    main()
