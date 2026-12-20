from fastapi import FastAPI
from backend.api.catalog import router as catalog_router
from backend.api.matching import router as matching_router
from backend.api.intent import router as intent_router

app = FastAPI(
    title="Creator Match API",
    description="AI-powered creator matching and brand partnership management.",
    version="0.1.0"
)

app.include_router(catalog_router)
app.include_router(matching_router)
app.include_router(intent_router)


@app.get("/")
def root():
    return {
        "message": "Creator Match API is running"
    }


@app.get("/api/health")
def health_check():
    return {
        "status": "healthy",
        "service": "creator-match-api",
        "version": "0.1.0"
    }