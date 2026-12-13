import urllib.request
for u in ["https://apiweb.owgr.com/api/owgr/rankings/getRankings?pageSize=10&pageNumber=1&regionId=0&countryId=0",
          "https://site.api.espn.com/apis/site/v2/sports/golf/pga/rankings",
          "https://www.wagr.com/mens-ranking","https://www.wagr.com/womens-ranking",
          "https://www.rolexrankings.com/rankings"]:
    try:
        r=urllib.request.urlopen(urllib.request.Request(u,headers={"User-Agent":"golf-briefing/1.0"}),timeout=20)
        x=r.read().decode("utf-8","replace")
        print("PROBE",u,r.status,len(x),x[:700].replace("\n"," "))
    except Exception as e:
        print("PROBE",u,"error",e)
