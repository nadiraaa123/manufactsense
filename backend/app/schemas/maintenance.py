from typing import Literal

from pydantic import BaseModel, Field


class PredictRequest(BaseModel):
    """Manual what-if scoring using the AI4I process variables."""
    product_type: Literal["L", "M", "H"] = "M"
    air_temperature_k: float = Field(ge=250, le=350)
    process_temperature_k: float = Field(ge=250, le=360)
    rotational_speed_rpm: int = Field(ge=500, le=4000)
    torque_nm: float = Field(ge=0, le=150)
    tool_wear_min: int = Field(ge=0, le=400)


class AnomalyStatusUpdate(BaseModel):
    status: Literal["open", "acknowledged", "resolved", "dismissed"]
