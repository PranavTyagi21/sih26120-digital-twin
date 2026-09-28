from typing import Literal

from pydantic import BaseModel, Field


class SimulationRequest(BaseModel):
    well_id: str = Field(min_length=1)
    operation_type: Literal["CSS", "SRP"]
    parameters: dict[str, float] = Field(default_factory=dict)

class OptimizationRequest(BaseModel):
    well_id: str = Field(min_length=1)
    operation_type: Literal["CSS", "SRP"]
    objective: Literal["net_value", "min_sor"] = "net_value"