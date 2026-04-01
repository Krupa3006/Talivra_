import os
import uuid
import shutil
from pathlib import Path
from fastapi import FastAPI, UploadFile, File, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from dotenv import load_dotenv

load_dotenv()

from database import db
from ai import ai_service
from jobs import job_scraper

app = FastAPI(title="Talivra — AI Career Agent", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

UPLOAD_DIR = Path(__file__).parent.parent / "uploads"
UPLOAD_DIR.mkdir(exist_ok=True)

FRONTEND_DIR = Path(__file__).parent.parent / "frontend"


# ─── Health Check ───
@app.get("/api/health")
async def health():
    return {"status": "ok", "app": "Talivra"}


# ─── Upload CV ───
@app.post("/api/upload")
async def upload_cv(file: UploadFile = File(...)):
    if not file.filename.endswith(('.pdf', '.docx', '.txt')):
        raise HTTPException(400, "Only PDF, DOCX, and TXT files allowed")

    file_id = str(uuid.uuid4())[:8]
    ext = Path(file.filename).suffix
    save_name = f"{file_id}{ext}"
    save_path = UPLOAD_DIR / save_name

    with open(save_path, "wb") as f:
        shutil.copyfileobj(file.file, f)

    # Parse CV with AI
    parsed = await ai_service.parse_cv(str(save_path), file.filename)

    # Save to DB
    cv_id = db.save_cv(file.filename, str(save_path), parsed)

    return {
        "cv_id": cv_id,
        "filename": file.filename,
        "parsed": parsed
    }


# ─── Get All CVs ───
@app.get("/api/cvs")
async def list_cvs():
    return db.get_all_cvs()


# ─── Get Single CV ───
@app.get("/api/cvs/{cv_id}")
async def get_cv(cv_id: int):
    cv = db.get_cv(cv_id)
    if not cv:
        raise HTTPException(404, "CV not found")
    return cv


# ─── Search Jobs ───
@app.get("/api/jobs/search")
async def search_jobs(
    query: str = Query("data science", description="Search query"),
    source: str = Query("all", description="Source: all, hn, remoteok, weworkremotely")
):
    jobs = await job_scraper.search(query, source)
    return {"query": query, "count": len(jobs), "jobs": jobs}


# ─── Get Tracked Jobs ───
@app.get("/api/jobs")
async def list_jobs(status: str = Query(None)):
    return db.get_jobs(status=status)


# ─── Save Job ───
@app.post("/api/jobs")
async def save_job(job: dict):
    job_id = db.save_job(job)
    return {"job_id": job_id, "message": "Job saved"}


# ─── Update Job Status ───
@app.put("/api/jobs/{job_id}/status")
async def update_job_status(job_id: int, body: dict):
    status = body.get("status")
    if status not in ["saved", "applied", "interviewing", "rejected", "offered"]:
        raise HTTPException(400, "Invalid status")
    db.update_job_status(job_id, status)
    return {"message": "Status updated"}


# ─── Delete Job ───
@app.delete("/api/jobs/{job_id}")
async def delete_job(job_id: int):
    db.delete_job(job_id)
    return {"message": "Job deleted"}


# ─── Tailor Resume ───
@app.post("/api/tailor")
async def tailor_resume(body: dict):
    cv_id = body.get("cv_id")
    job_desc = body.get("job_description", "")

    if not cv_id or not job_desc:
        raise HTTPException(400, "cv_id and job_description required")

    cv = db.get_cv(cv_id)
    if not cv:
        raise HTTPException(404, "CV not found")

    tailored = await ai_service.tailor_resume(cv["parsed"], job_desc)
    return {"tailored_resume": tailored}


# ─── Generate Cover Letter ───
@app.post("/api/cover-letter")
async def generate_cover_letter(body: dict):
    cv_id = body.get("cv_id")
    job_desc = body.get("job_description", "")
    company = body.get("company", "the company")

    if not cv_id or not job_desc:
        raise HTTPException(400, "cv_id and job_description required")

    cv = db.get_cv(cv_id)
    if not cv:
        raise HTTPException(404, "CV not found")

    letter = await ai_service.generate_cover_letter(cv["parsed"], job_desc, company)
    return {"cover_letter": letter}


# ─── Stats ───
@app.get("/api/stats")
async def get_stats():
    return db.get_stats()


# ─── Serve Frontend ───
app.mount("/static", StaticFiles(directory=str(FRONTEND_DIR)), name="static")


@app.get("/")
async def serve_index():
    return FileResponse(str(FRONTEND_DIR / "index.html"))


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "main:app",
        host=os.getenv("APP_HOST", "0.0.0.0"),
        port=int(os.getenv("APP_PORT", 8000)),
        reload=os.getenv("DEBUG", "True").lower() == "true"
    )