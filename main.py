from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from database import engine
from routes import router

# Create FastAPI application
app = FastAPI(
    title="stockflow API",
    version="1.0.0"
)

# Allow React frontend to access backend
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://localhost:3000"
    ],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"]
)

app.include_router(router)

# Basic welcome API
@app.get("/")
def home():
    return {"message": "Backend is running"}

# Database health check API
@app.get("/api/health")
def health():

    try:
        with engine.connect() as connection:
            result = connection.execute(
                text("SELECT current_database()")
            ).scalar()

        return {
            "status": "healthy",
            "database": result
        }

    except SQLAlchemyError:
        raise HTTPException(
            status_code=503,
            detail="Database connection failed"
        )