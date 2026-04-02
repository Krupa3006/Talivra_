"""
Honesty Checker: Detect fabrications and exaggerations in tailored CVs.
Compares original resume with tailored version.
"""
import logging
from typing import List, Dict, Any
from schemas import ParsedResumeData

logger = logging.getLogger(__name__)


class HonestyChecker:
    """
    Verify that tailored CVs don't contain fabrications.
    """
    
    # Patterns that might indicate dishonesty
    FABRICATION_PATTERNS = {
        "invented_skills": "Skills not in original resume",
        "invented_experience": "Work experience not in original resume",
        "changed_titles": "Job title changed dishonestly",
        "invented_education": "Education/degree not in original",
        "invented_certifications": "Certification not in original",
        "inflated_achievements": "Achievements appear exaggerated",
        "hidden_gaps": "Employment gaps hidden dishonestly"
    }
    
    def __init__(self):
        self.issues = []
    
    def check_tailored_cv(
        self,
        original: ParsedResumeData,
        tailored_text: str,
        job_description: str = ""
    ) -> Dict[str, Any]:
        """
        Full honesty check on tailored CV.
        Returns: {
            "status": "passed|warning|failed",
            "issues": ["issue1", "issue2"],
            "severity": "low|medium|high"
        }
        """
        self.issues = []
        severity = "low"
        
        # Check 1: Invented skills
        skill_issues = self._check_invented_skills(original, tailored_text)
        if skill_issues:
            self.issues.extend(skill_issues)
            severity = "high"
        
        # Check 2: Invented experience
        exp_issues = self._check_invented_experience(original, tailored_text)
        if exp_issues:
            self.issues.extend(exp_issues)
            severity = "high"
        
        # Check 3: Changed job titles
        title_issues = self._check_changed_titles(original, tailored_text)
        if title_issues:
            self.issues.extend(title_issues)
            severity = "medium"
        
        # Check 4: Invented education
        edu_issues = self._check_invented_education(original, tailored_text)
        if edu_issues:
            self.issues.extend(edu_issues)
            severity = "high"
        
        # Check 5: Suspicious language patterns
        lang_issues = self._check_generic_language(tailored_text)
        if lang_issues:
            self.issues.extend(lang_issues)
            severity = "low"  # Just a warning
        
        # Determine final status
        if severity == "high":
            status = "failed"
        elif severity == "medium" and len(self.issues) > 1:
            status = "warning"
        else:
            status = "passed"
        
        return {
            "status": status,
            "issues": list(set(self.issues)),  # De-duplicate
            "severity": severity,
            "issue_count": len(self.issues)
        }
    
    # ──────────────────────────────────────────────────────────────
    # CHECK FUNCTIONS
    # ──────────────────────────────────────────────────────────────
    
    def _check_invented_skills(
        self,
        original: ParsedResumeData,
        tailored_text: str
    ) -> List[str]:
        """
        Detect skills in tailored CV that don't exist in original.
        """
        issues = []
        
        original_skills = set(s.lower() for s in original.skills)
        
        # Common technical skills to check for
        tech_skills = [
            "python", "javascript", "java", "c++", "rust", "go", "kotlin",
            "typescript", "scala", "ruby", "php", "swift", "objectivec",
            "sql", "nosql", "mongodb", "postgresql", "mysql", "cassandra",
            "react", "vue", "angular", "svelte", "nextjs", "gatsby",
            "node", "express", "django", "flask", "fastapi", "spring",
            "tensorflow", "pytorch", "keras", "scikit-learn", "pandas", "numpy",
            "aws", "azure", "gcp", "docker", "kubernetes", "jenkins",
            "git", "gitlab", "github", "bitbucket",
            "agile", "scrum", "kanban", "jira",
            "machine learning", "deep learning", "nlp", "computer vision",
            "data science", "data engineering", "analytics", "bi"
        ]
        
        tailored_lower = tailored_text.lower()
        
        for skill in tech_skills:
            if skill in tailored_lower and skill not in original_skills:
                # Only flag if explicitly mentioned as a skill
                if f"skill" in tailored_text.lower() or f"{skill}," in tailored_text.lower():
                    issues.append(f"Potential invented skill: '{skill}'")
        
        return issues
    
    def _check_invented_experience(
        self,
        original: ParsedResumeData,
        tailored_text: str
    ) -> List[str]:
        """
        Detect companies/work experience in tailored CV not in original.
        """
        issues = []
        
        if not original.experience:
            return issues
        
        original_companies = set(e.company.lower() for e in original.experience)
        
        # Check for common companies that might be fabricated
        common_companies = {
            "google", "amazon", "microsoft", "apple", "meta", "netflix",
            "tesla", "spacex", "openai", "anthropic", "mistral",
            "uber", "airbnb", "stripe", "databricks", "figma"
        }
        
        tailored_lower = tailored_text.lower()
        
        for company in common_companies:
            if company in tailored_lower and company not in original_companies:
                # Check if it's mentioned as a company (not just in context)
                if f"at {company}" in tailored_lower or f"for {company}" in tailored_lower:
                    issues.append(f"Potential invented company: '{company}'")
        
        return issues
    
    def _check_changed_titles(
        self,
        original: ParsedResumeData,
        tailored_text: str
    ) -> List[str]:
        """
        Detect if job titles were changed dishonestly.
        Example: "Software Engineer" → "Senior Lead Architect" at same company/period.
        """
        issues = []
        
        if not original.experience:
            return issues
        
        # Track original titles by company
        orig_titles_by_company = {
            e.company.lower(): e.title.lower()
            for e in original.experience
        }
        
        # Check for obvious inflations
        inflation_patterns = {
            "intern": ["engineer", "senior", "lead"],
            "junior": ["senior", "lead", "principal"],
            "engineer": ["architect", "principal", "director"],
            "manager": ["director", "vp", "cto"],
        }
        
        for company, orig_title in orig_titles_by_company.items():
            if orig_title in inflation_patterns:
                for inflated in inflation_patterns[orig_title]:
                    if company in tailored_text.lower() and inflated in tailored_text.lower():
                        # Potential title inflation
                        issues.append(
                            f"Potential title inflation at {company}: "
                            f"'{orig_title}' → potentially inflated"
                        )
        
        return issues
    
    def _check_invented_education(
        self,
        original: ParsedResumeData,
        tailored_text: str
    ) -> List[str]:
        """
        Detect education/degrees not in original resume.
        """
        issues = []
        
        if not original.education:
            return issues
        
        original_degrees = set(e.degree.lower() for e in original.education)
        original_institutions = set(e.institution.lower() for e in original.education)
        
        # Common degree/institution patterns
        prestigious_degrees = [
            "phd", "doctorate", "master's", "masters", "ms", "mba",
            "bs computer science", "ba computer science",
        ]
        
        prestigious_schools = [
            "mit", "stanford", "harvard", "berkeley", "carnegie mellon",
            "cambridge", "oxford", "caltech", "yale", "princeton"
        ]
        
        tailored_lower = tailored_text.lower()
        
        for degree in prestigious_degrees:
            if degree not in original_degrees and degree in tailored_lower:
                issues.append(f"Potential invented degree: '{degree}'")
        
        for school in prestigious_schools:
            if school not in original_institutions and school in tailored_lower:
                issues.append(f"Potential invented institution: '{school}'")
        
        return issues
    
    def _check_generic_language(self, tailored_text: str) -> List[str]:
        """
        Detect generic AI-generated language patterns.
        """
        issues = []
        
        # Generic patterns often used by AI
        generic_patterns = [
            "passionate about",
            "proven track record",
            "synergistic approach",
            "leverage best practices",
            "cross-functional collaboration",
            "paradigm shift",
            "circle back",
            "move the needle",
            "low-hanging fruit",
        ]
        
        tailored_lower = tailored_text.lower()
        count = sum(1 for pattern in generic_patterns if pattern in tailored_lower)
        
        if count >= 3:
            issues.append(
                f"Resume contains {count} generic AI-generated phrases. "
                "Review for authenticity."
            )
        
        return issues
    
    # ──────────────────────────────────────────────────────────────
    # HELPER: Generate diff sections
    # ──────────────────────────────────────────────────────────────
    
    @staticmethod
    def generate_diff_summary(
        original_text: str,
        tailored_text: str
    ) -> List[Dict[str, str]]:
        """
        Generate a summary of what changed.
        Returns list of {section, before, after} dicts.
        """
        # Simple diff: split by sections and compare
        original_lines = set(original_text.split('\n'))
        tailored_lines = set(tailored_text.split('\n'))
        
        removed = original_lines - tailored_lines
        added = tailored_lines - original_lines
        
        diffs = []
        
        if removed or added:
            diffs.append({
                "section": "Modified Content",
                "before": "\n".join(list(removed)[:3]),  # Show first 3 removed lines
                "after": "\n".join(list(added)[:3])      # Show first 3 added lines
            })
        
        return diffs


# Singleton instance
honesty_checker = HonestyChecker()
