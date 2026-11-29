"""
네이버 쇼핑 검색 API로 상품별 '모델명 일치 매물 평균가'를 구해 prices.json에 저장.
GitHub Actions에서 매일 실행. 키는 저장소 Secrets(NAVER_CLIENT_ID / NAVER_CLIENT_SECRET)에만 둔다.

평균 계산 규칙
  1) 검색어: "브랜드 모델명", 최대 100건
  2) 상품명에 모델명이 포함되고(모델명 없는 상품은 상품명 단어가 모두 포함되고)(공백·하이픈·대소문자 무시) 브랜드가 맞는 매물만
  3) 그중 중간값의 0.5배 미만, 2배 초과는 제외 (부품·세트 매물 방지)
  4) 남은 매물 lprice 평균 → 100원 단위 반올림
"""
import json, os, re, statistics, time, urllib.parse, urllib.request
from datetime import datetime, timezone, timedelta

ID, SECRET = os.environ["NAVER_CLIENT_ID"], os.environ["NAVER_CLIENT_SECRET"]
BRAND_ALIAS = {"아메리칸스탠다드": ["아메리칸스탠다드", "아메리칸 스탠다드", "americanstandard", "american standard"],
               "크린스": ["크린스", "clins"], "대림바스": ["대림바스", "대림", "daelim"], "대림통상": ["대림통상", "대림", "daelim"],
               "디오티": ["디오티", "dot"], "라우체": ["라우체", "lauche"], "비반트": ["비반트", "vivant"], "인토": ["인토", "into"]}
norm = lambda s: re.sub(r"[\s\-_/()\[\]]", "", s).lower()
strip_tags = lambda s: re.sub(r"<[^>]+>", "", s)


def search(q):
    url = "https://openapi.naver.com/v1/search/shop.json?" + urllib.parse.urlencode({"query": q, "display": 100})
    req = urllib.request.Request(url, headers={"X-Naver-Client-Id": ID, "X-Naver-Client-Secret": SECRET})
    with urllib.request.urlopen(req, timeout=15) as r:
        return json.load(r).get("items", [])


def main():
    queries = json.load(open("naver_queries.json", encoding="utf-8"))
    out, ok = {}, 0
    for q in queries:
        code = norm(q.get("code", ""))
        words = [norm(w) for w in q.get("words", [])]
        aliases = [norm(a) for a in BRAND_ALIAS.get(q["brand"], [q["brand"]])]
        try:
            items = search(q["q"])
        except Exception as e:
            print("ERR", q["q"], e); time.sleep(1); continue
        prices = []
        for it in items:
            title = norm(strip_tags(it.get("title", "")))
            meta = norm(it.get("brand", "") + it.get("maker", "") + strip_tags(it.get("title", "")))
            hit = (code in title) if code else all(w in title for w in words)
            if hit and any(a in meta for a in aliases) and it.get("lprice"):
                prices.append(int(it["lprice"]))
        if prices:
            med = statistics.median(prices)
            kept = [p for p in prices if med * 0.5 <= p <= med * 2]
            avg = round(sum(kept) / len(kept), -2)
            out[str(q["id"])] = {"avg": int(avg), "n": len(kept), "min": min(kept), "max": max(kept)}
            ok += 1
        time.sleep(0.12)   # 초당 10회 이하
    kst = timezone(timedelta(hours=9))
    json.dump({"updated": datetime.now(kst).strftime("%Y-%m-%d %H:%M"), "prices": out},
              open("prices.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print(f"가격 찾음 {ok} / {len(queries)}")


if __name__ == "__main__":
    main()
