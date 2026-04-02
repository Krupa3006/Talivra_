"""
Job Scraper Service
Fetches jobs from multiple sources:
- RemoteOK API
- Hacker News "Who is Hiring" threads
- We Work Remotely RSS feed
"""
import httpx
import feedparser
import re
import hashlib
import logging
from datetime import datetime
from typing import List, Dict, Optional
from bs4 import BeautifulSoup
from urllib.parse import urlparse

logger = logging.getLogger(__name__)


class JobSource:
    """Base class for job scrapers"""
    
    async def fetch(self, query: Optional[str] = None) -> List[Dict]:
        """Fetch jobs from source. Override in subclasses."""
        raise NotImplementedError


class RemoteOKScraper(JobSource):
    """Scraper for RemoteOK.com API"""
    
    API_URL = "https://remoteok.com/api"
    SOURCE_NAME = "remoteok"
    
    async def fetch(self, query: Optional[str] = None) -> List[Dict]:
        """
        Fetch jobs from RemoteOK API.
        
        Args:
            query: Optional search query (not used, RemoteOK returns all jobs)
        
        Returns:
            List of job objects
        """
        jobs = []
        
        try:
            async with httpx.AsyncClient(timeout=30) as client:
                response = await client.get(
                    self.API_URL,
                    headers={"User-Agent": "Talivra/1.0"}
                )
                response.raise_for_status()
                data = response.json()
            
            for item in data:
                if not isinstance(item, dict) or item.get("type") == "meta":
                    continue
                
                job = self._normalize_job(item)
                if job:
                    jobs.append(job)
            
            logger.info(f"✓ RemoteOK: Fetched {len(jobs)} jobs")
            return jobs
        
        except Exception as e:
            logger.error(f"✗ RemoteOK scraper failed: {e}")
            return []
    
    def _normalize_job(self, item: dict) -> Optional[Dict]:
        """Normalize RemoteOK job to standard schema"""
        try:
            return {
                "title": item.get("position", ""),
                "company": item.get("company", ""),
                "location": item.get("location", "Remote"),
                "description": (item.get("description", "") or "")[:2000],
                "url": item.get("url", ""),
                "job_type": item.get("jobtype", "full-time"),
                "posted_at": self._parse_date(item.get("date_posted")),
                "applicant_count": None,  # Not available from API
                "salary_min": None,
                "salary_max": None,
                "external_id": str(item.get("id", "")),
                "source": self.SOURCE_NAME,
            }
        except Exception as e:
            logger.warning(f"Failed to normalize RemoteOK job: {e}")
            return None
    
    def _parse_date(self, date_str: Optional[str]) -> Optional[datetime]:
        """Parse date from RemoteOK format"""
        if not date_str:
            return None
        try:
            return datetime.fromisoformat(date_str.replace("Z", "+00:00"))
        except:
            return None


class HackerNewsScraper(JobSource):
    """Scraper for Hacker News 'Who is Hiring' threads"""
    
    SOURCE_NAME = "hackernews"
    HN_API = "https://hacker-news.firebaseio.com/v0"
    
    async def fetch(self, query: Optional[str] = None) -> List[Dict]:
        """
        Fetch jobs from HN "Who is Hiring" threads.
        
        Args:
            query: Optional search query to filter jobs
        
        Returns:
            List of job objects
        """
        jobs = []
        query_lower = (query or "").lower()
        
        try:
            async with httpx.AsyncClient(timeout=30) as client:
                # Get top stories
                response = await client.get(f"{self.HN_API}/topstories.json")
                response.raise_for_status()
                top_ids = response.json()[:100]  # Check top 100 stories
                
                for story_id in top_ids:
                    story_response = await client.get(f"{self.HN_API}/item/{story_id}.json")
                    story = story_response.json()
                    
                    if not story or story.get("type") != "story":
                        continue
                    
                    title = (story.get("title") or "").lower()
                    
                    # Look for "Who is hiring?" or similar posts
                    if not any(keyword in title for keyword in ["who is hiring", "hiring", "jobs"]):
                        continue
                    
                    # Get comments (job postings)
                    kids = story.get("kids", [])[:50]  # Check first 50 comments
                    
                    for kid_id in kids:
                        comment_response = await client.get(f"{self.HN_API}/item/{kid_id}.json")
                        comment = comment_response.json()
                        
                        if not comment or not comment.get("text"):
                            continue
                        
                        text = BeautifulSoup(comment["text"], "html.parser").get_text()
                        
                        # Only include if matches query (or include all if no query)
                        if query_lower and query_lower not in text.lower():
                            continue
                        
                        job = self._normalize_job(text, comment, story)
                        if job:
                            jobs.append(job)
                
                logger.info(f"✓ HackerNews: Fetched {len(jobs)} jobs")
                return jobs
        
        except Exception as e:
            logger.error(f"✗ HackerNews scraper failed: {e}")
            return []
    
    def _normalize_job(self, text: str, comment: dict, story: dict) -> Optional[Dict]:
        """Normalize HN comment to job schema"""
        try:
            # Extract company (usually first line or before first pipe)
            lines = text.split('\n')
            first_line = lines[0].strip() if lines else text[:100]
            
            company = first_line.split('|')[0].strip()[:100] if '|' in first_line else first_line[:100]
            
            # HN jobs are typically senior and remote
            location = "See posting"
            job_type = "full-time"
            
            return {
                "title": f"Job Opportunity",  # HN doesn't separate title well
                "company": company or "Unknown",
                "location": location,
                "description": text[:2000],
                "url": f"https://news.ycombinator.com/item?id={comment['id']}",
                "job_type": job_type,
                "posted_at": datetime.fromtimestamp(comment.get("time", 0)),
                "applicant_count": None,
                "salary_min": None,
                "salary_max": None,
                "external_id": str(comment.get("id", "")),
                "source": self.SOURCE_NAME,
            }
        except Exception as e:
            logger.warning(f"Failed to normalize HN job: {e}")
            return None


class WeWorkRemotelyScraper(JobSource):
    """Scraper for We Work Remotely RSS feed"""
    
    SOURCE_NAME = "weworkremotely"
    RSS_FEEDS = [
        "https://weworkremotely.com/categories/remote-back-end-programming-jobs.rss",
        "https://weworkremotely.com/categories/remote-full-stack-programming-jobs.rss",
        "https://weworkremotely.com/categories/remote-frontend-programming-jobs.rss",
        "https://weworkremotely.com/categories/remote-data-science-jobs.rss",
        "https://weworkremotely.com/categories/remote-devops-sysadmin-jobs.rss",
        "https://weworkremotely.com/categories/remote-product-manager-jobs.rss",
    ]
    
    async def fetch(self, query: Optional[str] = None) -> List[Dict]:
        """
        Fetch jobs from We Work Remotely RSS feeds.
        
        Args:
            query: Optional search query to filter jobs
        
        Returns:
            List of job objects
        """
        jobs = []
        query_lower = (query or "").lower()
        
        try:
            async with httpx.AsyncClient(timeout=30) as client:
                for feed_url in self.RSS_FEEDS:
                    try:
                        response = await client.get(feed_url)
                        response.raise_for_status()
                        
                        feed = feedparser.parse(response.text)
                        
                        for entry in feed.entries[:20]:  # Limit to 20 per feed
                            title = (entry.get("title") or "").lower()
                            summary = (entry.get("summary") or "").lower()
                            
                            # Filter by query if provided
                            if query_lower and query_lower not in title and query_lower not in summary:
                                continue
                            
                            job = self._normalize_job(entry)
                            if job:
                                jobs.append(job)
                    
                    except Exception as e:
                        logger.warning(f"Failed to fetch {feed_url}: {e}")
                        continue
            
            logger.info(f"✓ WeWorkRemotely: Fetched {len(jobs)} jobs")
            return jobs
        
        except Exception as e:
            logger.error(f"✗ WeWorkRemotely scraper failed: {e}")
            return []
    
    def _normalize_job(self, entry: dict) -> Optional[Dict]:
        """Normalize RSS entry to job schema"""
        try:
            # Extract company name from title (format: "Position at Company")
            title = entry.get("title", "")
            summary = BeautifulSoup(entry.get("summary", ""), "html.parser").get_text()
            
            # Extract salary if present (common pattern: "$50k - $80k")
            salary_match = re.search(r'\$([0-9]+)k?\s*-\s*\$([0-9]+)k?', summary)
            salary_min, salary_max = None, None
            if salary_match:
                salary_min = int(salary_match.group(1)) * 1000
                salary_max = int(salary_match.group(2)) * 1000
            
            return {
                "title": title,
                "company": "See listing",
                "location": "Remote",
                "description": summary[:2000],
                "url": entry.get("link", ""),
                "job_type": "full-time",
                "posted_at": self._parse_date(entry.get("published")),
                "applicant_count": None,
                "salary_min": salary_min,
                "salary_max": salary_max,
                "external_id": entry.get("id", ""),
                "source": self.SOURCE_NAME,
            }
        except Exception as e:
            logger.warning(f"Failed to normalize WeWorkRemotely job: {e}")
            return None
    
    def _parse_date(self, date_str: Optional[str]) -> Optional[datetime]:
        """Parse RFC 2822 date format"""
        if not date_str:
            return None
        try:
            from email.utils import parsedate_to_datetime
            return parsedate_to_datetime(date_str)
        except:
            return None


class JobScraper:
    """
    Main job scraper that coordinates multiple sources.
    """
    
    def __init__(self):
        self.scrapers = {
            "remoteok": RemoteOKScraper(),
            "hackernews": HackerNewsScraper(),
            "weworkremotely": WeWorkRemotelyScraper(),
        }
    
    async def fetch_all(self, query: Optional[str] = None) -> List[Dict]:
        """
        Fetch jobs from all sources.
        
        Args:
            query: Optional search query
        
        Returns:
            List of deduplicated job objects
        """
        all_jobs = []
        
        # Fetch from all sources in parallel
        import asyncio
        
        tasks = [
            scraper.fetch(query)
            for scraper in self.scrapers.values()
        ]
        
        results = await asyncio.gather(*tasks, return_exceptions=True)
        
        for result in results:
            if isinstance(result, list):
                all_jobs.extend(result)
            elif isinstance(result, Exception):
                logger.error(f"Scraper error: {result}")
        
        # Deduplicate
        unique_jobs = self._deduplicate(all_jobs)
        
        logger.info(f"✓ Total jobs fetched: {len(all_jobs)}, unique: {len(unique_jobs)}")
        return unique_jobs
    
    async def fetch_from_source(self, source_name: str, query: Optional[str] = None) -> List[Dict]:
        """
        Fetch jobs from specific source.
        
        Args:
            source_name: Source identifier ("remoteok", "hackernews", "weworkremotely")
            query: Optional search query
        
        Returns:
            List of jobs from that source
        """
        scraper = self.scrapers.get(source_name.lower())
        
        if not scraper:
            logger.warning(f"Unknown source: {source_name}")
            return []
        
        return await scraper.fetch(query)
    
    def _deduplicate(self, jobs: List[Dict]) -> List[Dict]:
        """
        Remove duplicate jobs using URL and title+company hash.
        
        Args:
            jobs: List of raw jobs from all sources
        
        Returns:
            Deduplicated jobs
        """
        seen = {}
        unique = []
        
        for job in jobs:
            # Primary dedup: by URL
            url = job.get("url", "")
            if url and url in seen:
                continue
            
            # Secondary dedup: by title + company + location hash
            hash_key = hashlib.md5(
                f"{job.get('title', '')}{job.get('company', '')}{job.get('location', '')}".encode()
            ).hexdigest()
            
            if hash_key in seen:
                continue
            
            seen[url] = True
            seen[hash_key] = True
            unique.append(job)
        
        return unique


# Singleton instance
job_scraper = JobScraper()
