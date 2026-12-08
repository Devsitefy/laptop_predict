from pydantic import BaseModel, Field


class Laptop(BaseModel):
    brand: str = Field(default="", max_length=100)
    cpu: str = Field(max_length=100)
    gpu: str = Field(max_length=100)
    ram_gb: int = Field(ge=2, le=256)
    ssd_gb: int = Field(ge=64, le=16000)
    screen_in: float = Field(ge=9, le=21)
    budget: int | None = Field(default=None, ge=5000, le=2_000_000)
