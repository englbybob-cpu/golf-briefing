import urllib.request, re
for u in ["https://feeds.bbci.co.uk/sport/golf/rss.xml","https://www.theguardian.com/sport/golf/rss","https://www.golfmonthly.com/feeds.xml","https://golf.com/feed/","https://www.skysports.com/rss/12176","https://www.golfdigest.com/feed/rss","https://golftoday.co.uk/feed/","https://www.amateurgolf.com/rss","https://nationalclubgolfer.com/feed/"]:
    try:
        x=urllib.request.urlopen(urllib.request.Request(u,headers={"User-Agent":"golf-briefing/1.0"}),timeout=20).read().decode("utf-8","replace")
        items=re.findall(r"<item[ >].*?</item>",x,re.S)
        print("PROBE",u,len(items))
        if items:
            i=items[0]
            print("PROBE  title",re.findall(r"<title>(.*?)</title>",i,re.S)[:1])
            print("PROBE  img",re.findall(r"<(?:media:content|media:thumbnail|enclosure)[^>]*>|<img[^>]*>",i)[:2])
    except Exception as e:
        print("PROBE",u,"error",e)
