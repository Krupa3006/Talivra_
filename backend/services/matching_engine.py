"""
Matching Engine
Scores jobs against user profiles for relevance and timing.
"""
import logging
from datetime import datetime, timedelta
from typing import Dict, Tuple, Optional, List
from schemas import ParsedResumeData

logger = logging.getLogger(__name__)


class MatchingEngine:
    """
    Intelligent job matching with:
    - Skill-based matching (40%)
    - Location matching (20%)
    - Seniority matching (20%)
    - Freshness scoring (0-1)
    - Early opportunity detection
    """
    
    # Matching thresholds
    MIN_MATCH_SCORE = 4.0  # Only create matches >= 4.0
    MIN_FRESHNESS_FOR_ALERT = 0.6  # Alert if fresh (>= 0.6)
    EARLY_SIGNAL_THRESHOLD = 0.8  # "Early opportunity" if > 0.8
    
    def calculate_match(
        self,
        user_resume: ParsedResumeData,
        job: Dict,
        user_preferences: Dict = None
    ) -> Tuple[float, str, Dict]:
        """
        Calculate match score between candidate and job.
        
        Args:
            user_resume: Candidate's parsed resume
            job: Job posting data
            user_preferences: User preferences (roles, locations, etc)
        
        Returns:
            (match_score, match_reason, details)
        """
        user_preferences = user_preferences or {}
        
        score = 0.0
        scoring_details = {}
        
        # 1. SKILLS MATCH (40%)
        skill_score, skill_details = self._score_skills(
            user_resume.skills,
            job.get("description", ""),
            job.get("title", "")
        )
        score += skill_score * 0.4
        scoring_details["skills"] = skill_details
        
        # 2. LOCATION MATCH (20%)
        location_score = self._score_location(
            user_preferences.get("preferred_locations", []),
            job.get("location", ""),
            job.get("job_type", "")
        )
        score += location_score * 0.2
        scoring_details["location"] = location_score
        
        # 3. SENIORITY MATCH (20%)
        seniority_score = self._score_seniority(
            user_resume.experience,
            job.get("description", "")
        )
        score += seniority_score * 0.2
        scoring_details["seniority"] = seniority_score
        
        # 4. ROLE PREFERENCE MATCH (20%)
        role_score = self._score_role(
            user_preferences.get("preferred_roles", []),
            job.get("title", ""),
            job.get("description", "")
        )
        score += role_score * 0.2
        scoring_details["role"] = role_score
        
        # Cap at 10
        score = min(score, 10.0)
        
        # Generate reason
        reason = self._generate_match_reason(scoring_details, score)
        
        return score, reason, scoring_details
    
    def calculate_freshness(self, job: Dict) -> Tuple[float, str, bool]:
        """
        Calculate job freshness score (0-1) and categorize.
        
        Args:
            job: Job data with posted_at and first_detected_at
        
        Returns:
            (freshness_score, freshness_label, early_signal)
        """
        if not job.get("posted_at"):
            return 0.3, "Recent", False
        
        try:
            posted_at = job["posted_at"]
            if isinstance(posted_at, str):
                from dateutil import parser
                posted_at = parser.parse(posted_at)
            
            hours_since_posting = (datetime.utcnow() - posted_at).total_seconds() / 3600
            
            if hours_since_posting <= 3:
                return 0.95, "Very Fresh", True
            elif hours_since_posting <= 24:
                return 0.75, "Fresh", True
            elif hours_since_posting <= 72:
                return 0.45, "Recent", False
            elif hours_since_posting <= 7 * 24:
                return 0.2, "Standard", False
            else:
                return 0.05, "Older", False
        
        except Exception as e:
            logger.warning(f"Freshness calculation failed: {e}")
            return 0.3, "Recent", False
    
    def calculate_priority(self, match_score: float, freshness_score: float) -> float:
        """
        Calculate final priority score.
        
        Formula: 0.7 * match_score + 0.3 * freshness_score (on 0-10 scale)
        
        Args:
            match_score: Match score (0-10)
            freshness_score: Freshness score (0-1, converted to 0-10)
        
        Returns:
            Priority score (0-10)
        """
        return (match_score * 0.7) + (freshness_score * 10.0 * 0.3)
    
    # ──────────────────────────────────────────────────────────────
    # SCORING COMPONENTS
    # ──────────────────────────────────────────────────────────────
    
    def _score_skills(
        self,
        user_skills: List[str],
        job_description: str,
        job_title: str
    ) -> Tuple[float, Dict]:
        """
        Score skills match (40% of total).
        
        Looks for overlap between user's skills and job requirements.
        """
        if not user_skills:
            return 0.0, {"matched": 0, "required": 0, "overlap": 0.0}
        
        user_skills_lower = [s.lower() for s in user_skills]
        job_text = f"{job_title} {job_description}".lower()
        
        # Find exact matches
        matched = sum(1 for skill in user_skills_lower if skill in job_text)
        
        # Also check for variations
        skill_variations = {
            "python": ["python", "py"],
            "javascript": ["javascript", "js", "node"],
            "java": ["java"],
            "sql": ["sql", "database", "postgresql", "mysql"],
            "react": ["react", "reactjs"],
            "machine learning": ["machine learning", "ml", "ai", "sklearn"],
            "deep learning": ["deep learning", "neural", "tensorflow", "pytorch"],
        }
        
        for base_skill, variations in skill_variations.items():
            if base_skill in user_skills_lower and any(v in job_text for v in variations):
                matched += 1
        
        # Remove duplicates by converting to set
        overlap_ratio = min(matched / len(user_skills_lower), 1.0)
        
        # Score: 0-10
        score = overlap_ratio * 10.0
        
        return score, {
            "matched": matched,
            "required": len(user_skills_lower),
            "overlap": overlap_ratio
        }
    
    def _score_location(
        self,
        preferred_locations: List[str],
        job_location: str,
        job_type: str
    ) -> float:
        """
        Score location match (20% of total).
        """
        job_location_lower = job_location.lower()
        job_type_lower = job_type.lower()
        
        # Remote jobs get high score
        if "remote" in job_location_lower or "remote" in job_type_lower:
            return 10.0
        
        # Check preferred locations
        preferred_lower = [loc.lower() for loc in preferred_locations]
        
        for pref in preferred_lower:
            if pref in job_location_lower:
                return 10.0
            
            # Partial match (e.g., "Europe" matches "Berlin")
            if pref in ["europe", "eu", "uk"] and any(
                city in job_location_lower 
                for city in ["london", "paris", "berlin", "amsterdam", "zurich", "dublin"]
            ):
                return 8.0
        
        # No location preference specified
        if not preferred_locations:
            return 5.0  # Neutral score
        
        return 0.0  # No match
    
    def _score_seniority(self, experience: List, job_description: str) -> float:
        """
        Score experience level match (20% of total).
        """
        if not experience:
            # No experience = likely junior/entry-level
            seniority_keywords = ["senior", "lead", "principal", "staff", "manager", "director"]
            if any(keyword in job_description.lower() for keyword in seniority_keywords):
                return 2.0  # Poor match for senior roles
            return 8.0  # Good match for junior roles
        
        years_of_experience = len(experience)  # Rough approximation
        job_description_lower = job_description.lower()
        
        # Detect seniority level from job description
        is_senior = any(
            keyword in job_description_lower
            for keyword in ["senior", "principal", "staff", "lead", "10+ years", "8+ years"]
        )
        is_junior = any(
            keyword in job_description_lower
            for keyword in ["junior", "entry", "graduate", "intern", "0-2 years", "1-3 years"]
        )
        
        if is_senior and years_of_experience >= 5:
            return 10.0
        elif is_junior and years_of_experience <= 3:
            return 10.0
        elif is_senior and years_of_experience < 5:
            return 4.0  # Underqualified for senior role
        elif is_junior and years_of_experience > 3:
            return 6.0  # Overqualified for junior role
        else:
            return 7.0  # Mid-level, decent match
    
    def _score_role(
        self,
        preferred_roles: List[str],
        job_title: str,
        job_description: str
    ) -> float:
        """
        Score job role match (20% of total).
        """
        if not preferred_roles:
            return 5.0  # Neutral if no preferences
        
        job_text = f"{job_title} {job_description}".lower()
        preferred_lower = [role.lower() for role in preferred_roles]
        
        # Exact or partial matches
        exact_matches = sum(
            1 for pref in preferred_lower if pref in job_text
        )
        
        if exact_matches == len(preferred_lower):
            return 10.0  # Perfect match
        elif exact_matches > 0:
            return 7.5  # Partial match
        
        # Try keyword variations
        role_keywords = {
            "data scientist": ["data scientist", "ml engineer", "analytics engineer"],
            "software engineer": ["software engineer", "backend", "frontend", "fullstack"],
            "product manager": ["product manager", "pm", "product"],
            "devops": ["devops", "sre", "infra", "infrastructure"],
        }
        
        for base_role, variations in role_keywords.items():
            if base_role in preferred_lower:
                if any(v in job_text for v in variations):
                    return 8.0
        
        return 2.0  # No match
    
    def _generate_match_reason(self, scoring_details: Dict, score: float) -> str:
        """
        Generate human-readable match reason.
        """
        skills = scoring_details.get("skills", {})
        location = scoring_details.get("location", 0)
        
        matched_skills = skills.get("matched", 0)
        
        if score >= 8:
            return f"Excellent match. Strong skill overlap ({matched_skills} matched skills)."
        elif score >= 6:
            return f"Good match. Relevant skills and experience."
        elif score >= 4:
            return f"Potential fit. {matched_skills} matching skills."
        else:
            return "Limited match. Consider for stretch opportunity."


# Singleton instance
matching_engine = MatchingEngine()
