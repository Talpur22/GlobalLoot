import html, json, time, urllib.request
from datetime import datetime, timezone

COUNTRIES = {"US": "USA", "GB": "UK", "IN": "India", "PK": "Pakistan", "TR": "Turkey", "BR": "Brazil"}

def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "GlobalLootBot/1.0"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)

def safe(fn, default):
    try:
        return fn()
    except Exception as e:
        print("Skipped:", e)
        return default

def verdict(rating, off):
    if not rating: return "Not enough reviews"
    if rating >= 80 and off >= 50: return "Worth it"
    if rating >= 70: return "Good if you like the genre"
    return "Check reviews first"

def steam_extra(app, rates):
    base = f"https://store.steampowered.com/api/appdetails?appids={app}"
    info = get(base + "&l=english")[app]["data"]
    prices = {}
    for cc, name in COUNTRIES.items():
        time.sleep(1.5)  # stay under Steam's rate limit
        def price():
            p = get(f"{base}&cc={cc}&filters=price_overview")[app]["data"]["price_overview"]
            return round(p["final"] / 100 / rates[p["currency"]], 2)
        usd = safe(price, None)
        if usd is not None:
            prices[name] = usd
    return {"text": html.unescape(info.get("short_description", "")),
            "image": info.get("header_image"), "prices": prices}

def cheapshark():
    api = "https://www.cheapshark.com/api/1.0/"
    stores = {s["storeID"]: s["storeName"] for s in get(api + "stores")}
    rates = safe(lambda: get("https://open.er-api.com/v6/latest/USD")["rates"], {"USD": 1})
    out, seen = [], set()
    for d in get(api + "deals?onSale=1&sortBy=Deal%20Rating&pageSize=40"):
        if d["title"] in seen or len(out) == 20: continue
        seen.add(d["title"])
        off = round(float(d["savings"]))
        game = {"title": d["title"], "store": stores.get(d["storeID"], "Store"),
                "price": float(d["salePrice"]), "off": off, "image": d["thumb"], "text": "",
                "verdict": verdict(int(d["steamRatingPercent"] or 0), off),
                "url": "https://www.cheapshark.com/redirect?dealID=" + d["dealID"], "prices": {}}
        if d.get("steamAppID"):
            extra = safe(lambda: steam_extra(d["steamAppID"], rates), {})
            game.update({k: v for k, v in extra.items() if v})
        out.append(game)
    return out

def epic():
    data = get("https://store-site-backend-static.ak.epicgames.com/freeGamesPromotions?locale=en-US&country=US&allowCountries=US")
    out = []
    for g in data["data"]["Catalog"]["searchStore"]["elements"]:
        offers = (g.get("promotions") or {}).get("promotionalOffers") or []
        if not offers or g["price"]["totalPrice"]["discountPrice"] != 0: continue
        maps = (g.get("catalogNs") or {}).get("mappings") or g.get("offerMappings") or []
        slug = maps[0]["pageSlug"] if maps else g.get("productSlug")
        out.append({"title": g["title"], "store": "Epic Games", "price": 0, "off": 100,
                    "image": g["keyImages"][0]["url"] if g["keyImages"] else "",
                    "text": g.get("description", ""), "verdict": "Free: claim it", "prices": {},
                    "url": "https://store.epicgames.com/en-US/" + (f"p/{slug}" if slug else "free-games")})
    return out

games = safe(epic, []) + safe(cheapshark, [])
if not games:
    raise SystemExit("No data fetched; keeping the last published site.")
with open("deals.json", "w") as f:
    json.dump({"updated": datetime.now(timezone.utc).isoformat(), "games": games}, f)
print(len(games), "games saved")
