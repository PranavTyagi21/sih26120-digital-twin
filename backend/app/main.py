from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from app.schemas import OptimizationRequest, SimulationRequest
from app.services.optimization_service import run_optimization
from app.services.simulation_service import run_simulation
from app.services.well_service import get_all_wells, get_well_by_id
app = FastAPI(
    title="SIH26120 Well Optimization API",
    version="0.1.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
def health_check() -> dict[str, str]:
    return {"status": "ok", "service": "sih26120-backend"}

@app.get("/wells")
def get_wells():
    return {"wells": get_all_wells()}

@app.get("/well/{well_id}")
def get_well(well_id: str):
    well = get_well_by_id(well_id)

    if well is None:
        raise HTTPException(
            status_code=404,
            detail=f"Well '{well_id}' was not found.",
        )

    return well


@app.post("/simulate")
def simulate(request: SimulationRequest):
    well = get_well_by_id(request.well_id)

    if well is None:
        raise HTTPException(
            status_code=404,
            detail=f"Well '{request.well_id}' was not found.",
        )

    try:
        return run_simulation(
            well_state=well,
            operation_type=request.operation_type,
            parameter_overrides=request.parameters,
        )
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error

@app.post("/optimize")
def optimize(request: OptimizationRequest):
    well = get_well_by_id(request.well_id)

    if well is None:
        raise HTTPException(
            status_code=404,
            detail=f"Well '{request.well_id}' was not found.",
        )

    try:
        return run_optimization(
            well_state=well,
            operation_type=request.operation_type,
            objective=request.objective,
        )
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error