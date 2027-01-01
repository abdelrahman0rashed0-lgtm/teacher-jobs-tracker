"""Chemistry / physics / science teaching jobs: Riyadh on-site, KSA + Gulf online.
Public pages only. Writes docs/jobs.json and alert.md (body of the alert issue)."""
import html, json, os, re, sys, time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import quote, urljoin
import requests
from bs4 import BeautifulSoup

DATA = Path("docs/jobs.json")
KEEP_DAYS, MAX_AGE_DAYS = 45, 21
NOW = datetime.now(timezone.utc)
S = requests.Session()
S.headers.update({"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/130 Safari/537.36",
                  "Accept-Language": "en-US,en;q=0.9,ar;q=0.8"})

SUBJECTS = {
    "كيمياء": r"chemis|كيمياء|كيميا\b",
    "فيزياء": r"physics|فيزياء|فيزيا\b",
    "علوم": r"(?<!computer )(?<!social )\bscience (?:teacher|tutor|instructor)|(?:teacher|tutor)s?\W+(?:of )?science\b|(?:معلم|مدرس)\S*\s+(?:ال)?علوم(?!\s+(?:شرعية|الشرعية|حاسب|الحاسب))",
}
TEACH = r"teach|tutor|instructor|lecturer|faculty|معلم|مدرس|مدرّس|محاضر|دروس|تدريس"
RIYADH = r"riyadh|الرياض|بالرياض"
ONLINE = r"\bonline\b|\bremote\b|virtual|عن بعد|عن بُعد|أونلاين|اونلاين|أون لاين|اون لاين"
GULF = r"saudi|ksa|riyadh|jeddah|dammam|emirates|\buae\b|dubai|abu dhabi|sharjah|qatar|doha|kuwait|bahrain|oman|muscat|gulf|gcc|السعودي|الرياض|جدة|الدمام|الإمارات|الامارات|دبي|قطر|الكويت|البحرين|عمان|عُمان|الخليج"


def clean(s, n=300):
    return re.sub(r"\s+", " ", html.unescape(s or "")).strip()[:n]


def job(source, title, url, company="", location="", posted="", text=""):
    return dict(source=source, title=clean(title, 160), url=url.split("?")[0] if "linkedin" in url else url,
                company=clean(company, 90), location=clean(location, 90), posted=posted[:10], text=clean(text, 1500))


def classify(j):
    """Return the job enriched with subject/mode/gender, or None when it does not fit."""
    head, full = f"{j['title']} {j['company']}".lower(), " ".join([j["title"], j["company"], j["location"], j["text"]]).lower()
    subj_src = full if j["source"].startswith("Telegram") else head
    subjects = [k for k, rx in SUBJECTS.items() if re.search(rx, subj_src)]
    if not subjects or not re.search(TEACH, full):
        return None
    where = " ".join([j["title"], j["location"], j["text"] if j["source"].startswith("Telegram") else ""]).lower()
    if re.search(ONLINE, where) and re.search(GULF, where):
        mode = "أونلاين"
    elif re.search(RIYADH, where):
        mode = "حضوري"
    else:
        return None
    if j["posted"]:
        try:
            if NOW - datetime.fromisoformat(j["posted"]).replace(tzinfo=timezone.utc) > timedelta(days=MAX_AGE_DAYS):
                return None
        except ValueError:
            pass
    g = full
    fem = re.search(r"\bfemale|معلمة|معلمات|مدرسة (?:كيمياء|فيزياء|علوم)|للنساء", g)
    male = re.search(r"(?<!fe)\bmale|معلم(?!ة|ات)|معلمين|مدرس (?:كيمياء|فيزياء|علوم)|للجنسين|رجال|both gender", g)
    gender = "للسيدات فقط" if fem and not male else ("رجال أو للجنسين" if male else "غير محدد")
    out = {k: v for k, v in j.items() if k != "text"}
    out.update(subjects=subjects, mode=mode, gender=gender, summary=j["text"][:260])
    return out


def get(url):
    r = S.get(url, timeout=25)
    r.raise_for_status()
    return BeautifulSoup(r.text, "lxml")


def linkedin():
    res = []
    q = [(k, "Riyadh, Saudi Arabia", "") for k in ("chemistry teacher", "physics teacher", "science teacher", "معلم كيمياء", "معلم فيزياء")]
    q += [(k, c, "&f_WT=2") for k in ("chemistry tutor", "physics tutor") for c in ("Saudi Arabia", "United Arab Emirates", "Kuwait", "Qatar")]
    bad = 0
    for kw, loc, extra in q:
        try:
            d = get(f"https://www.linkedin.com/jobs-guest/jobs/api/seeMoreJobPostings/search?keywords={quote(kw)}&location={quote(loc)}&f_TPR=r1209600&sortBy=DD&start=0{extra}")
        except requests.RequestException:
            bad += 1
            time.sleep(4)
            continue
        for c in d.select("li"):
            a, t = c.select_one("a[href*='/jobs/view/']"), c.select_one(".base-search-card__title")
            if not (a and t):
                continue
            g = lambda s: (c.select_one(s).get_text() if c.select_one(s) else "")
            tm = c.select_one("time")
            l = g(".job-search-card__location") + (" (Remote)" if extra else "")
            res.append(job("LinkedIn", t.get_text(), a["href"], g(".base-search-card__subtitle"), l, tm.get("datetime", "") if tm else ""))
        time.sleep(2)
    print("LinkedIn refused", bad, "of", len(q), "queries")
    if bad == len(q):
        raise RuntimeError("all queries refused")
    return res


def bayt():
    res = []
    for slug in ("chemistry-teacher", "physics-teacher", "science-teacher"):
        u = f"https://www.bayt.com/en/saudi-arabia/jobs/{slug}-jobs-in-riyadh/"
        for li in get(u).select("li[data-js-job]"):
            a = li.select_one("h2 a")
            if a:
                txt = li.get_text(" ")
                res.append(job("Bayt", a.get_text(), urljoin(u, a["href"]), location="Riyadh", text=txt))
        time.sleep(2)
    return res


def tes():
    res, u = [], "https://www.tes.com/jobs/browse/{}-teaching-and-lecturing-saudi-arabia"
    print("TES links", [a.get("href", "")[:80] for a in get(u.format("chemistry")).select("a[href]")][-45:])
    for s in ("chemistry", "physics", "science"):
        for a in get(u.format(s)).select("a[href*='/jobs/vacancy/']"):
            box = a.find_parent(["article", "li"]) or a.parent
            txt = box.get_text(" ")
            loc = "Riyadh" if re.search("riyadh", txt, re.I) else "Saudi Arabia"
            res.append(job("TES", a.get_text() or a.get("aria-label", ""), urljoin("https://www.tes.com", a["href"]), location=loc, text=txt))
        time.sleep(1)
    return res


def teachaway():
    res, u = [], "https://www.teachaway.com/teaching-jobs-abroad/saudi-arabia/all-positions/any-subject/any-level"
    for a in get(u).select("a[href*='/teaching-jobs-abroad/']"):
        if re.search(r"/all-positions|/saudi-arabia", a["href"]) or len(a.get_text(strip=True)) < 8:
            continue
        txt = (a.find_parent(["article", "li"]) or a.parent.parent or a.parent).get_text(" ")
        loc = "Riyadh" if re.search(RIYADH, txt, re.I) else "Saudi Arabia"
        res.append(job("Teach Away", a.get_text(" "), urljoin(u, a["href"]), location=loc, text=txt))
    return res


def telegram():
    res, ok = [], 0
    for ch in ("cd4cd", "wdeftksa", "jobzaty", "Saudi_Jobs_SA", "teachers_jobs_ksa"):
        try:
            d = get(f"https://t.me/s/{ch}")
        except requests.RequestException:
            continue
        msgs = d.select("div.tgme_widget_message")
        ok += bool(msgs)
        for m in msgs:
            t, l = m.select_one(".tgme_widget_message_text"), m.select_one("a.tgme_widget_message_date")
            if t and l:
                body, tm = t.get_text("\n"), l.select_one("time")
                first = next((x for x in body.split("\n") if len(x.strip()) > 8), body)
                res.append(job(f"Telegram @{ch}", first, l["href"], posted=tm.get("datetime", "") if tm else "", text=body))
        time.sleep(1)
    if not ok:
        raise RuntimeError("no public channel answered")
    return res


SOURCES = {"LinkedIn": linkedin, "TES": tes, "Teach Away": teachaway, "Telegram": telegram}


def md(s):  # untrusted text going into an issue: no mentions, links or markup
    return re.sub(r"([\\`*_\[\]<>|#])", r"\\\1", s).replace("@", "@\u200b")


def main():
    old = json.loads(DATA.read_text("utf8")) if DATA.exists() else {"jobs": [], "sources": {}}
    known = {j["url"]: j for j in old["jobs"]}
    sig = lambda j: (j["title"].lower(), j["company"].lower(), j["mode"])
    sigs, new, status = {sig(j) for j in old["jobs"]}, [], {}
    stamp = NOW.strftime("%Y-%m-%dT%H:%M:%SZ")
    for name, fn in SOURCES.items():
        try:
            raw = fn()
            fit = [c for c in map(classify, raw) if c and c["url"].startswith("https://")]
            status[name] = dict(ok=True, seen=len(raw), fit=len({c["url"] for c in fit}), at=stamp)
        except Exception as e:
            status[name] = dict(ok=False, error=f"{type(e).__name__}: {str(e)[:110]}", at=stamp)
            fit = []
        print(name, status[name])
        if status[name]["ok"]:
            print("  ", [r["title"][:60] + " / " + r["location"] for r in raw][:45])
        for c in fit:
            if c["url"] in known or sig(c) in sigs:
                continue
            c["found"] = stamp
            known[c["url"]] = c
            sigs.add(sig(c))
            new.append(c)
    cut = (NOW - timedelta(days=KEEP_DAYS)).strftime("%Y-%m-%d")
    jobs = sorted((j for j in known.values() if j["found"] >= cut), key=lambda j: (j["posted"] or j["found"][:10], j["found"]), reverse=True)
    DATA.parent.mkdir(exist_ok=True)
    DATA.write_text(json.dumps(dict(updated=stamp, sources=status, jobs=jobs), ensure_ascii=False, indent=1), "utf8")
    alert = [j for j in new if j["gender"] != "للسيدات فقط"]
    if alert:
        L = [f"- **{md(j['title'])}** · {md(j['company'] or j['source'])} · {md(j['location'] or j['mode'])}\n  {' و'.join(j['subjects'])} · {j['mode']} · {j['gender']} · {j['source']}\n  {j['url']}" for j in alert[:40]]
        Path("alert.md").write_text("\n".join(L), "utf8")
        Path("alert_title.txt").write_text(f"🔔 وظائف جديدة ({len(alert)}): كيمياء / فيزياء / علوم", "utf8")
    print("new", len(new), "alert", len(alert), "total", len(jobs))


if __name__ == "__main__":
    main()
