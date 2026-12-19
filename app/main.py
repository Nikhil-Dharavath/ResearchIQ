
from fastapi import FastAPI

from app.routes.research import (
    router as research_router,
    validation_router,
)
from app.routes.companies import router as companies_router
from app.routes.qualification import router as qualification_router
from app.routes.review import router as review_router

from app.database.init_db import init_db

from app.routes.research_intelligence import router as research_intelligence_router

init_db()

app = FastAPI(
    title="ResearchIQ",
    description="Evidence-driven research intelligence for the Indian defence industry",
    version="0.1.0",
)

app.include_router(companies_router)
app.include_router(research_router)
app.include_router(validation_router)
app.include_router(review_router)
app.include_router(research_intelligence_router)
app.include_router(qualification_router)



@app.get("/health")
def health_check():
    return {"status": "healthy"}
