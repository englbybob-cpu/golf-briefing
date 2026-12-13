import json, urllib.request
for tour in ["pga","eur","lpga","champions-tour","liv","ntw"]:
    url=f"https://site.api.espn.com/apis/site/v2/sports/golf/{tour}/scoreboard"
    try:
        r=urllib.request.urlopen(urllib.request.Request(url,headers={"Origin":"https://englbybob-cpu.github.io"}),timeout=20)
        d=json.load(r)
        print("PROBE",tour,r.status,r.headers.get("Access-Control-Allow-Origin"),len(d.get("events",[])))
        for e in d.get("events",[]):
            c=e["competitions"][0]
            print("PROBE ",e.get("name"),e.get("date"),e.get("endDate"),json.dumps(e.get("status",{}).get("type",{}))[:200])
            print("PROBE ",json.dumps(c.get("competitors",[])[:2])[:900])
    except Exception as x:
        print("PROBE",tour,"error",x)
