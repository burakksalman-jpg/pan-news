import urllib.request, json
UA={"User-Agent":"Mozilla/5.0"}
for u in ["https://site.api.espn.com/apis/site/v2/sports/soccer/tur.1/scoreboard",
          "https://site.api.espn.com/apis/site/v2/sports/soccer/tur.1/scoreboard?dates=20261219"]:
    try:
        d=json.loads(urllib.request.urlopen(urllib.request.Request(u,headers=UA),timeout=20).read())
        for e in d.get("events",[]):
            c=e["competitions"][0]; t=c["competitors"]
            print("EV",e["date"],e["status"]["type"]["name"],e["status"].get("displayClock"),[(x["homeAway"],x["team"]["displayName"],x.get("score")) for x in t])
    except Exception as ex: print("ERR",u,ex)
