"""
AI Service: Resume parsing, tailoring, cover letter generation.
Uses Groq API with strict honesty guardrails.
"""
import json
import httpx
import logging
from typing import Optional, Dict, List, Any
from config import settings
from schemas import ParsedResumeData, ExperienceItem, EducationItem, ResumeDiff, DiffSection

logger = logging.getLogger(__name__)


class AIService:
    """
    AI-powered resume processing with honesty constraints.
    """
    
    def __init__(self):
        self.groq_key = settings.GROQ_API_KEY
        self.groq_url = "https://api.groq.com/openai/v1/chat/completions"
        self.model = "llama-3.3-70b-versatile"
    
    # ──────────────────────────────────────────────────────────────
    # RESUME PARSING
    # ──────────────────────────────────────────────────────────────
    
    async def parse_resume(self, resume_text: str) -> ParsedResumeData:
        """
        Extract structured data from resume text using Groq.
        Returns: ParsedResumeData with name, email, skills, experience, etc.
        """
        prompt = """
You are a resume parser. Extract the following information from the CV/Resume below.
Return ONLY a valid JSON object with this structure:
{
    "name": "Full Name",
    "email": "email@example.com",
    "phone": "+1234567890",
    "summary": "Professional summary (max 300 chars)",
    "skills": ["skill1", "skill2", ...],
    "experience": [
        {
            "title": "Job Title",
            "company": "Company Name",
            "duration": "Jan 2020 - Jun 2023",
            "description": "Brief description of responsibilities"
        }
    ],
    "education": [
        {
            "degree": "BS Computer Science",
            "institution": "MIT",
            "year": "2020"
        }
    ],
    "projects": [
        {
            "name": "Project Name",
            "description": "What it does",
            "link": "https://example.com"
        }
    ],
    "certifications": [
        {
            "name": "Certification Name",
            "issuer": "Issuer",
            "date": "2023"
        }
    ]
}

Resume:
---
{}
---

Return ONLY the JSON, no other text.
""".format(resume_text[:4000])
        
        try:
            response = await self._call_groq(prompt)
            
            # Extract JSON from response
            json_str = response.strip()
            if "```json" in json_str:
                json_str = json_str.split("```json")[1].split("```")[0]
            elif "```" in json_str:
                json_str = json_str.split("```")[1].split("```")[0]
            
            data = json.loads(json_str)
            return ParsedResumeData(**data)
        except Exception as e:
            logger.error(f"Resume parsing failed: {e}")
            return self._fallback_parse(resume_text)
    
    def _fallback_parse(self, text: str) -> ParsedResumeData:
        """
        Fallback parsing when AI is unavailable.
        Uses simple regex and keyword extraction.
        """
        import re
        
        lines = text.strip().split('\n')
        name = lines[0].strip() if lines else "Unknown"
        
        # Extract email
        email_match = re.search(r'[\w.+-]+@[\w-]+\.[\w.-]+', text)
        email = email_match.group(0) if email_match else "no-email@example.com"
        
        # Extract phone
        phone_match = re.search(r'[\+]?[(]?[0-9]{1,3}[)]?[-\s\.]?[0-9]{1,4}[-\s\.]?[0-9]{1,4}', text)
        phone = phone_match.group(0) if phone_match else None
        
        # Extract skills (common keywords)
        skill_keywords = [
            "python", "javascript", "java", "sql", "html", "css", "react", "node",
            "machine learning", "deep learning", "tensorflow", "pytorch", "pandas",
            "numpy", "scikit-learn", "nlp", "data analysis", "excel", "tableau",
            "power bi", "aws", "azure", "gcp", "docker", "kubernetes", "git",
            "fastapi", "django", "flask", "mongodb", "postgresql", "mysql"
        ]
        text_lower = text.lower()
        found_skills = [s for s in skill_keywords if s in text_lower]
        
        return ParsedResumeData(
            name=name,
            email=email,
            phone=phone,
            summary=text[:300],
            skills=found_skills,
            experience=[],
            education=[],
            projects=[],
            certifications=[]
        )
    
    # ──────────────────────────────────────────────────────────────
    # RESUME TAILORING (WITH HONESTY CONSTRAINTS)
    # ──────────────────────────────────────────────────────────────
    
    async def tailor_resume(
        self,
        original_resume: ParsedResumeData,
        job_description: str
    ) -> Dict[str, Any]:
        """
        Tailor resume to job with STRICT honesty constraints.
        Returns: {
            "tailored_text": "...",
            "honesty_status": "passed|warning|failed",
            "honesty_notes": "..."
        }
        """
        
        prompt = f"""
You are a professional resume writer. Your job is to tailor a resume to a job description.

CRITICAL HONESTY RULES (MUST FOLLOW):
1. NEVER invent skills not in the original resume
2. NEVER invent job titles or companies
3. NEVER add fake certifications or degrees
4. NEVER inflate numbers or achievements
5. ONLY rephrase, reorder, and emphasize EXISTING information
6. If user is underqualified, flag the skills gaps honestly

Original Resume (TRUTHFUL SOURCE):
name: {original_resume.name}
email: {original_resume.email}
phone: {original_resume.phone}
summary: {original_resume.summary}
skills: {', '.join(original_resume.skills)}
experience:
{json.dumps([e.dict() for e in original_resume.experience], indent=2)}
education:
{json.dumps([e.dict() for e in original_resume.education], indent=2)}

Job Description:
---
{job_description[:2000]}
---

INSTRUCTIONS:
1. Identify key skills and requirements from the job
2. Match them ONLY to skills that exist in the original resume
3. Reorder experience by relevance (keep all facts truthful)
4. Rewrite bullet points to use job language (but keep same facts)
5. If critical skills are missing, DO NOT invent them - instead, flag this as a gap

Return a JSON object:
{{
    "tailored_resume_text": "Full tailored resume text (plain text, formatted nicely)",
    "skills_match": {{"required": [...], "matched": [...], "gaps": [...]}},
    "honesty_check": {{
        "status": "passed|warning|failed",
        "issues": ["issue1", "issue2"] or []
    }}
}}

Return ONLY valid JSON, no other text.
"""
        
        try:
            response = await self._call_groq(prompt)
            result = self._extract_json(response)
            
            honesty_status = result.get("honesty_check", {}).get("status", "warning")
            honesty_notes = "; ".join(result.get("honesty_check", {}).get("issues", []))
            
            return {
                "tailored_text": result.get("tailored_resume_text", ""),
                "honesty_status": honesty_status,
                "honesty_notes": honesty_notes,
                "skills_match": result.get("skills_match", {}),
                "raw_response": result
            }
        except Exception as e:
            logger.error(f"Resume tailoring failed: {e}")
            return {
                "tailored_text": "",
                "honesty_status": "failed",
                "honesty_notes": f"Error during tailoring: {str(e)}",
                "skills_match": {},
                "raw_response": {}
            }
    
    # ──────────────────────────────────────────────────────────────
    # COVER LETTER GENERATION
    # ──────────────────────────────────────────────────────────────
    
    async def generate_cover_letter(
        self,
        resume: ParsedResumeData,
        job_description: str,
        company_name: str,
        tone: str = "professional"
    ) -> Dict[str, Any]:
        """
        Generate personalized cover letter.
        Returns: {
            "cover_letter": "...",
            "honesty_status": "passed|warning"
        }
        """
        
        prompt = f"""
Write a professional cover letter (300-400 words) for this candidate applying to a job at {company_name}.

HONESTY RULE:
- Reference ONLY skills and experience in the resume below
- Do NOT claim experience or skills not listed
- Be genuine and specific, not generic

Candidate Resume:
name: {resume.name}
summary: {resume.summary}
skills: {', '.join(resume.skills)}
experience:
{json.dumps([e.dict() for e in resume.experience], indent=2)}

Job Description:
---
{job_description[:1500]}
---

Tone: {tone}

Return a JSON object:
{{
    "cover_letter": "The full cover letter text (formatted with line breaks)",
    "matching_points": ["point1", "point2", ...],
    "honesty_status": "passed|warning"
}}

Return ONLY valid JSON.
"""
        
        try:
            response = await self._call_groq(prompt)
            result = self._extract_json(response)
            
            return {
                "cover_letter": result.get("cover_letter", ""),
                "matching_points": result.get("matching_points", []),
                "honesty_status": result.get("honesty_status", "passed"),
                "raw_response": result
            }
        except Exception as e:
            logger.error(f"Cover letter generation failed: {e}")
            return {
                "cover_letter": "",
                "matching_points": [],
                "honesty_status": "failed",
                "raw_response": {"error": str(e)}
            }
    
    # ──────────────────────────────────────────────────────────────
    # JOB MATCHING EXPLANATION
    # ──────────────────────────────────────────────────────────────
    
    async def explain_match(
        self,
        resume: ParsedResumeData,
        job: Dict[str, str]
    ) -> str:
        """
        Explain why this job matches the candidate.
        Returns explanation text.
        """
        
        prompt = f"""
Explain briefly (1-2 sentences) why this job is a good match for the candidate.
Consider their skills, experience, and the job requirements.

Candidate:
- Skills: {', '.join(resume.skills)}
- Experience: {', '.join([e.title for e in resume.experience])}

Job:
- Title: {job.get('title')}
- Description: {job.get('description', '')[:500]}

Return a concise explanation (max 100 words).
"""
        
        try:
            response = await self._call_groq(prompt, max_tokens=100)
            return response.strip()
        except Exception as e:
            logger.error(f"Match explanation failed: {e}")
            return "Good skill match for this role."
    
    # ──────────────────────────────────────────────────────────────
    # INTERNAL HELPERS
    # ──────────────────────────────────────────────────────────────
    
    async def _call_groq(self, prompt: str, max_tokens: int = 2000) -> str:
        """
        Call Groq API with streaming support.
        """
        if not self.groq_key or self.groq_key == "your-groq-api-key":
            logger.warning("Groq API key not configured")
            return ""
        
        headers = {
            "Authorization": f"Bearer {self.groq_key}",
            "Content-Type": "application/json"
        }
        
        payload = {
            "model": self.model,
            "messages": [
                {
                    "role": "user",
                    "content": prompt
                }
            ],
            "max_tokens": max_tokens,
            "temperature": 0.7
        }
        
        try:
            async with httpx.AsyncClient(timeout=60) as client:
                response = await client.post(
                    self.groq_url,
                    json=payload,
                    headers=headers
                )
                response.raise_for_status()
                data = response.json()
                return data["choices"][0]["message"]["content"]
        except httpx.HTTPError as e:
            logger.error(f"Groq API error: {e}")
            raise
    
    def _extract_json(self, text: str) -> Dict:
        """
        Extract JSON from Groq response.
        """
        text = text.strip()
        
        # Try to extract from markdown code blocks
        if "```json" in text:
            text = text.split("```json")[1].split("```")[0]
        elif "```" in text:
            text = text.split("```")[1].split("```")[0]
        
        try:
            return json.loads(text)
        except json.JSONDecodeError as e:
            logger.error(f"JSON extraction failed: {e}")
            return {}


# Singleton instance
ai_service = AIService()
