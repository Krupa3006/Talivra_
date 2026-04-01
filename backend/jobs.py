import httpx
import feedparser
import re
from bs4 import BeautifulSoup
from datetime import datetime


class JobScraper:

    async def search(self, query: str, source: str = "all") -> list:
        jobs = []

        sources = {
            "hn": [self._scrape_hn],
            "remoteok": [self._scrape_remoteok],
            "weworkremotely": [self._scrape_wwr],
            "all": [self._scrape_hn, self._scrape_remoteok, self._scrape_wwr]
        }

        scrapers = sources.get(source, sources["all"])

        for scraper in scrapers:
            try:
                result = await scraper(query)
                jobs.extend(result)
            except Exception as e:
                print(f"Scraper error: {e}")

        return jobs

    # ─── Hacker News "Who's Hiring" ───
    async def _scrape_hn(self, query: str) -> list:
        jobs = []
        query_lower = query.lower()

        async with httpx.AsyncClient(timeout=30) as client:
            # Get latest "Who is hiring?" post
            resp = await client.get("https://hacker-news.firebaseio.com/v0/topstories.json")
            top_ids = resp.json()[:50]

            for story_id in top_ids:
                story_resp = await client.get(f"https://hacker-news.firebaseio.com/v0/item/{story_id}.json")
                story = story_resp.json()
                if not story or story.get("type") != "story":
                    continue
                title = story.get("title", "").lower()
                if "who is hiring" in title and story.get("descendants", 0) > 100:
                    # Get comments (job postings)
                    kids = story.get("kids", [])[:30]
                    for kid_id in kids:
                        comment_resp = await client.get(f"https://hacker-news.firebaseio.com/v0/item/{kid_id}.json")
                        comment = comment_resp.json()
                        if comment and comment.get("text"):
                            text = BeautifulSoup(comment["text"], "html.parser").get_text()
                            if query_lower in text.lower():
                                # Extract company name (usually first line before |)
                                parts = text.split("|")
                                company = parts[0].strip()[:80] if parts else "Unknown"
                                jobs.append({
                                    "title": f"{query} role",
                                    "company": company,
                                    "location": "See description",
                                    "description": text[:500],
                                    "url": f"https://news.ycombinator.com/item?id={kid_id}",
                                    "source": "hackernews",
                                    "date_found": datetime.utcnow().isoformat()
                                })
                    break  # Only check latest hiring thread
        return jobs[:10]

    # ─── RemoteOK ───
    async def _scrape_remoteok(self, query: str) -> list:
        jobs = []
        query_lower = query.lower()

        async with httpx.AsyncClient(timeout=30) as client:
            resp = await client.get(
                "https://remoteok.com/api",
                headers={"User-Agent": "Talivra/1.0"}
            )
            data = resp.json()

            for item in data:
                if not isinstance(item, dict):
                    continue
                title = item.get("position", "").lower()
                tags = [t.lower() for t in item.get("tags", [])]
                desc = item.get("description", "").lower()

                if query_lower in title or query_lower in desc or any(query_lower in t for t in tags):
                    jobs.append({
                        "title": item.get("position", "Unknown"),
                        "company": item.get("company", "Unknown"),
                        "location": item.get("location", "Remote"),
                        "description": item.get("description", "")[:500],
                        "url": item.get("url", ""),
                        "source": "remoteok",
                        "date_found": datetime.utcnow().isoformat()
                    })

        return jobs[:10]

    # ─── We Work Remotely ───
    async def _scrape_wwr(self, query: str) -> list:
        jobs = []
        query_lower = query.lower()

        feeds = [
            "https://weworkremotely.com/categories/remote-back-end-programming-jobs.rss",
            "https://weworkremotely.com/categories/remote-full-stack-programming-jobs.rss",
            "https://weworkremotely.com/categories/remote-data-science-jobs.rss",
        ]

        async with httpx.AsyncClient(timeout=30) as client:
            for feed_url in feeds:
                try:
                    resp = await client.get(feed_url)
                    feed = feedparser.parse(resp.text)
                    for entry in feed.entries:
                        title = entry.get("title", "").lower()
                        summary = entry.get("summary", "").lower()
                        if query_lower in title or query_lower in summary:
                            jobs.append({
                                "title": entry.get("title", "Unknown"),
                                "company": "See listing",
                                "location": "Remote",
                                "description": BeautifulSoup(entry.get("summary", ""), "html.parser").get_text()[:500],
                                "url": entry.get("link", ""),
                                "source": "weworkremotely",
                                "date_found": datetime.utcnow().isoformat()
                            })
                except Exception:
                    continue

        return jobs[:10]


job_scraper = JobScraper()