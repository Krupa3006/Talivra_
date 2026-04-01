import os
import json
import httpx
import pdfplumber
from dotenv import load_dotenv

load_dotenv()

BYTEZ_KEY = os.getenv("BYTEZ_KEY", "")
GROQ_KEY = os.getenv("GROQ_KEY", "")


class AIService:

    # ─── Parse CV with Bytez ───
    async def parse_cv(self, filepath: str, filename: str) -> dict:
        text = self._extract_text(filepath)

        if not BYTEZ_KEY or BYTEZ_KEY == "your_bytez_key_here":
            return self._fallback_parse(text, filename)

        try:
            async with httpx.AsyncClient(timeout=60) as client:
                resp = await client.post(
                    "https://api.bytez.com/models/v1/chat/completions",
                    headers={
                        "Authorization": f"Bearer {BYTEZ_KEY}",
                        "Content-Type": "application/json"
                    },
                    json={
                        "model": "bytez/default",
                        "messages": [
                            {
                                "role": "system",
                                "content": "Extract structured data from this CV. Return JSON with: name, email, phone, summary, skills (list), experience (list of {title, company, duration, description}), education (list of {degree, institution, year}). Return ONLY valid JSON."
                            },
                            {
                                "role": "user",
                                "content": text[:4000]
                            }
                        ]
                    }
                )
                data = resp.json()
                content = data["choices"][0]["message"]["content"]

                # Try to parse JSON from response
                if "```json" in content:
                    content = content.split("```json")[1].split("```")[0]
                elif "```" in content:
                    content = content.split("```")[1].split("```")[0]

                return json.loads(content.strip())
        except Exception as e:
            print(f"Bytez parsing failed: {e}")
            return self._fallback_parse(text, filename)

    # ─── Tailor Resume with Groq ───
    async def tailor_resume(self, cv_parsed: dict, job_description: str) -> str:
        if not GROQ_KEY or GROQ_KEY == "your_groq_key_here":
            return "⚠️ Groq API key not configured. Add your key in backend/.env"

        try:
            async with httpx.AsyncClient(timeout=60) as client:
                resp = await client.post(
                    "https://api.groq.com/openai/v1/chat/completions",
                    headers={
                        "Authorization": f"Bearer {GROQ_KEY}",
                        "Content-Type": "application/json"
                    },
                    json={
                        "model": "llama-3.3-70b-versatile",
                        "messages": [
                            {
                                "role": "system",
                                "content": "You are a professional resume writer. Tailor the given resume to match the job description. Highlight relevant skills, rewrite bullet points to match keywords, and add a tailored summary. Return the tailored resume in plain text format."
                            },
                            {
                                "role": "user",
                                "content": f"My CV:\n{json.dumps(cv_parsed, indent=2)}\n\n---\n\nJob Description:\n{job_description}"
                            }
                        ]
                    }
                )
                data = resp.json()
                return data["choices"][0]["message"]["content"]
        except Exception as e:
            return f"Error tailoring resume: {e}"

    # ─── Generate Cover Letter with Groq ───
    async def generate_cover_letter(self, cv_parsed: dict, job_description: str, company: str) -> str:
        if not GROQ_KEY or GROQ_KEY == "your_groq_key_here":
            return "⚠️ Groq API key not configured. Add your key in backend/.env"

        try:
            async with httpx.AsyncClient(timeout=60) as client:
                resp = await client.post(
                    "https://api.groq.com/openai/v1/chat/completions",
                    headers={
                        "Authorization": f"Bearer {GROQ_KEY}",
                        "Content-Type": "application/json"
                    },
                    json={
                        "model": "llama-3.3-70b-versatile",
                        "messages": [
                            {
                                "role": "system",
                                "content": "Write a professional, concise cover letter (max 300 words). Be enthusiastic but not generic. Reference specific skills from the CV that match the job. Return plain text."
                            },
                            {
                                "role": "user",
                                "content": f"My CV:\n{json.dumps(cv_parsed, indent=2)}\n\n---\n\nJob at {company}:\n{job_description}"
                            }
                        ]
                    }
                )
                data = resp.json()
                return data["choices"][0]["message"]["content"]
        except Exception as e:
            return f"Error generating cover letter: {e}"

    # ─── Helpers ───
    def _extract_text(self, filepath: str) -> str:
        if filepath.endswith('.pdf'):
            try:
                text = ""
                with pdfplumber.open(filepath) as pdf:
                    for page in pdf.pages:
                        text += page.extract_text() or ""
                return text
            except Exception:
                return ""
        elif filepath.endswith('.txt'):
            with open(filepath, 'r', encoding='utf-8', errors='ignore') as f:
                return f.read()
        return ""

    def _fallback_parse(self, text: str, filename: str) -> dict:
        """Simple keyword extraction when AI isn't available"""
        import re
        lines = text.strip().split('\n')

        # Try to find name (first non-empty line)
        name = lines[0].strip() if lines else "Unknown"

        # Find email
        email_match = re.search(r'[\w.+-]+@[\w-]+\.[\w.-]+', text)
        email = email_match.group(0) if email_match else ""

        # Find phone
        phone_match = re.search(r'[\+]?[(]?[0-9]{1,3}[)]?[-\s\.]?[0-9]{1,4}[-\s\.]?[0-9]{1,4}', text)
        phone = phone_match.group(0) if phone_match else ""

        # Common skills to look for
        skill_keywords = [
            "python", "java", "javascript", "sql", "html", "css", "react", "node",
            "machine learning", "deep learning", "tensorflow", "pytorch", "pandas",
            "numpy", "scikit-learn", "nlp", "data analysis", "excel", "tableau",
            "power bi", "aws", "azure", "gcp", "docker", "kubernetes", "git",
            "fastapi", "django", "flask", "mongodb", "postgresql", "mysql"
        ]
        text_lower = text.lower()
        found_skills = [s for s in skill_keywords if s in text_lower]

        return {
            "name": name,
            "email": email,
            "phone": phone,
            "summary": text[:300] if text else "",
            "skills": found_skills,
            "experience": [],
            "education": []
        }


ai_service = AIService()