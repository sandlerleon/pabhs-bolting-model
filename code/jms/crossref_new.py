"""Fetch Crossref metadata for references added in the JMS revision (generic client name, no contact)."""
import json, urllib.request, time, io
NEW = {
 "lee1958": "10.1109/TIT.1958.1057446",
 "heldkarp1962": "10.1137/0110015",
 "motosh1976": "10.1115/1.3439041",
 "bickford2007": "10.1201/9780849381874",
 "hopcroft1971": "10.1016/B978-0-12-417750-5.50022-1",
 "moore1956": "10.1515/9781400882618-006",
 "beater2007": "10.1007/978-3-540-69471-7",
 "metropolis1949": "10.1080/01621459.1949.10483310",
 "efron1979": "10.1214/aos/1176344552",
 "mckay1979": "10.1080/00401706.1979.10489755",
 "mourtzis2014": "10.1016/j.procir.2014.10.032",
}
out = {}
for k, doi in NEW.items():
    req = urllib.request.Request("https://api.crossref.org/works/" + doi, headers={"User-Agent": "ref-check/1.0"})
    try:
        m = json.load(urllib.request.urlopen(req, timeout=30))["message"]
    except Exception as e:
        print(k, "FAIL", e); continue
    au = ["%s %s" % (a.get("family", ""), "".join(w[0] for w in a.get("given", "").replace("-", " ").split())) for a in m.get("author", [])]
    yr = (m.get("published-print") or m.get("published-online") or m.get("issued"))["date-parts"][0][0]
    out[k] = {"doi": doi, "authors": au, "title": (m.get("title") or [""])[0], "container": (m.get("container-title") or [""])[0],
              "year": yr, "volume": m.get("volume", ""), "issue": m.get("issue", ""), "page": m.get("page", ""),
              "type": m.get("type"), "publisher": m.get("publisher", ""), "event": ""}
    print(k, "|", ", ".join(au[:4]), "|", yr, "|", out[k]["title"][:90], "|", out[k]["container"][:50], out[k]["volume"], out[k]["page"], m.get("type"))
    time.sleep(0.3)
json.dump(out, io.open("refs_new.json", "w", encoding="utf-8"), indent=1, ensure_ascii=False)
