import requests

NEWS_CACHE = {}

SAMPLE_NEWS = [
    {"id":"demo-1","title_en":"Technology is reshaping the way people work","title_ar":"التكنولوجيا تعيد تشكيل طريقة العمل","description_en":"A look at the digital tools changing modern workplaces and everyday life.","description_ar":"نظرة على الأدوات الرقمية التي تغير بيئات العمل والحياة اليومية.","category":"technology","image_url":"https://images.unsplash.com/photo-1519389950473-47ba0277781c?w=1200","source":"NEWS HUB Demo","url":"https://www.reuters.com/","published_at":"2026-12-10"},
    {"id":"demo-2","title_en":"Global markets watch the latest economic signals","title_ar":"الأسواق العالمية تتابع أحدث المؤشرات الاقتصادية","description_en":"Investors are assessing new economic data and its possible impact on markets.","description_ar":"يتابع المستثمرون البيانات الاقتصادية الجديدة وتأثيراتها المحتملة على الأسواق.","category":"business","image_url":"https://images.unsplash.com/photo-1611974789855-9c2a0a7236a3?w=1200","source":"NEWS HUB Demo","url":"https://www.bloomberg.com/","published_at":"2026-12-10"},
    {"id":"demo-3","title_en":"New science projects explore a changing world","title_ar":"مشروعات علمية جديدة تستكشف عالمًا متغيرًا","description_en":"Researchers are developing practical ideas to address major global challenges.","description_ar":"يطور الباحثون أفكارًا عملية للتعامل مع التحديات العالمية الكبرى.","category":"science","image_url":"https://images.unsplash.com/photo-1532094349884-543bc11b234d?w=1200","source":"NEWS HUB Demo","url":"https://www.nature.com/","published_at":"2026-12-09"},
    {"id":"demo-4","title_en":"Sports teams prepare for a busy season","title_ar":"الفرق الرياضية تستعد لموسم مزدحم","description_en":"Clubs are preparing their squads and strategies for upcoming competitions.","description_ar":"تستعد الأندية للمنافسات المقبلة من خلال تجهيز اللاعبين والخطط.","category":"sports","image_url":"https://images.unsplash.com/photo-1469601307141-6c6b3f3c5b1f?w=1200","source":"NEWS HUB Demo","url":"https://www.espn.com/","published_at":"2026-12-09"},
    {"id":"demo-5","title_en":"Health experts highlight the value of prevention","title_ar":"خبراء الصحة يؤكدون أهمية الوقاية","description_en":"Simple healthy habits can support long-term wellbeing and quality of life.","description_ar":"يمكن للعادات الصحية البسيطة أن تدعم الصحة وجودة الحياة على المدى الطويل.","category":"health","image_url":"https://images.unsplash.com/photo-1505751172876-fa1923c5c528?w=1200","source":"NEWS HUB Demo","url":"https://www.who.int/","published_at":"2026-12-08"},
    {"id":"demo-6","title_en":"Cities invest in smarter public services","title_ar":"مدن تستثمر في خدمات عامة أكثر ذكاءً","description_en":"Digital services and data are helping cities improve public experiences.","description_ar":"تساعد الخدمات الرقمية والبيانات المدن على تحسين الخدمات المقدمة للجمهور.","category":"world","image_url":"https://images.unsplash.com/photo-1519501025264-65ba15a82390?w=1200","source":"NEWS HUB Demo","url":"https://news.un.org/","published_at":"2026-12-08"}
]

def fetch_news(api_key, query=None, category=None, language="en"):
    endpoint = "https://api.currentsapi.services/v1/latest-news"
    params = {"language": language, "page_size": 20}
    if query:
        endpoint = "https://api.currentsapi.services/v1/search"
        params["keywords"] = query
    if category and category != "general":
        params["category"] = category
    response = requests.get(endpoint, headers={"Authorization": api_key},
                            params=params, timeout=15)
    response.raise_for_status()
    payload = response.json()
    articles = payload.get("news", [])
    normalized = []
    for item in articles:
        normalized.append({
            "id": "api-" + str(item.get("id", "")),
            "title": item.get("title", ""),
            "title_en": item.get("title", "") if language == "en" else "",
            "title_ar": item.get("title", "") if language == "ar" else "",
            "description": item.get("description", ""),
            "description_en": item.get("description", "") if language == "en" else "",
            "description_ar": item.get("description", "") if language == "ar" else "",
            "category": (item.get("category") or ["general"])[0],
            "image_url": item.get("image") or "",
            "source": item.get("author") or "News source",
            "url": item.get("url", "#"),
            "published_at": item.get("published", "")
        })
    for story in normalized:
        NEWS_CACHE[story["id"]] = story
    return normalized


def get_cached_article(article_id):
    return NEWS_CACHE.get(article_id)
