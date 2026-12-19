from fastapi import FastAPI

app = FastAPI(
    title="Creator Match API",
    description="AI-powered creator matching and brand partnership management.",
    version="0.1.0"
)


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