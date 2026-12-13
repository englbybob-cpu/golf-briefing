import urllib.request, re
def get(u): return urllib.request.urlopen(urllib.request.Request(u,headers={"User-Agent":"golf-briefing/1.0"}),timeout=20).read().decode("utf-8","replace")
x=get("https://www.wagr.com/mens-ranking")
m=re.search(r'__NEXT_DATA__[^>]*>(.*?)</script>',x,re.S)
print("PROBE next",len(m.group(1)) if m else None,(m.group(1)[:600] if m else ""))
for s in re.findall(r'src="(/_next/static/chunks/[^"]+\.js)"',x):
    j=get("https://www.wagr.com"+s)
    for a in set(re.findall(r'.{0,80}(?:https://[a-z0-9.-]*(?:api|wagr)[a-z0-9.-]*[^"\'` ]*|/api/[A-Za-z/]+).{0,100}',j)):
        print("PROBE",s[-30:],a)
