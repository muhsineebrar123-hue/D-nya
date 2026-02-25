from __future__ import annotations

from typing import Annotated, Literal

from pydantic import BaseModel, Field, model_validator


class RoiBBox(BaseModel):
    type: Literal["bbox"] = "bbox"
    crs: str = Field(default="EPSG:4326")
    bounds: tuple[float, float, float, float] = Field(
        ...,
        description="(min_lon, min_lat, max_lon, max_lat)",
    )
    z_bounds: tuple[float, float] | None = None
    t_bounds: tuple[float, float] | None = None

    @model_validator(mode="after")
    def validate_bounds(self) -> "RoiBBox":
        min_lon, min_lat, max_lon, max_lat = self.bounds
        if max_lon <= min_lon or max_lat <= min_lat:
            raise ValueError("ROI bbox must have positive area.")
        if self.z_bounds is not None and self.z_bounds[1] <= self.z_bounds[0]:
            raise ValueError("ROI z_bounds must be increasing.")
        if self.t_bounds is not None and self.t_bounds[1] <= self.t_bounds[0]:
            raise ValueError("ROI t_bounds must be increasing.")
        return self


class RoiPolygon(BaseModel):
    type: Literal["polygon"] = "polygon"
    crs: str = Field(default="EPSG:4326")
    ring: list[tuple[float, float]]
    z_bounds: tuple[float, float] | None = None
    t_bounds: tuple[float, float] | None = None

    @model_validator(mode="after")
    def validate_ring(self) -> "RoiPolygon":
        if len(self.ring) < 3:
            raise ValueError("ROI polygon ring must have at least 3 points.")
        if self.z_bounds is not None and self.z_bounds[1] <= self.z_bounds[0]:
            raise ValueError("ROI z_bounds must be increasing.")
        if self.t_bounds is not None and self.t_bounds[1] <= self.t_bounds[0]:
            raise ValueError("ROI t_bounds must be increasing.")
        return self


ROI = Annotated[RoiBBox | RoiPolygon, Field(discriminator="type")]

