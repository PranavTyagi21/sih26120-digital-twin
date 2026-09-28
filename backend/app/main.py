from fastapi import FastAPI


app = FastAPI(
    title="SIH26120 Well Optimization API",
    version="0.1.0",
)


@app.get("/health")
def health_check() -> dict[str, str]:
    return {"status": "ok", "service": "sih26120-backend"}

