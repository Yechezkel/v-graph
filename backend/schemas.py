from typing import Optional

from pydantic import BaseModel, ConfigDict, Field


class NodeCreate(BaseModel):
    model_config = ConfigDict(extra="allow")
    has_geography: bool


class NodeUpdate(BaseModel):
    model_config = ConfigDict(extra="allow")
    has_geography: Optional[bool] = None


class EdgeCreate(BaseModel):
    model_config = ConfigDict(extra="allow")
    source_id: str
    target_id: str
    type: str
    weight: int = Field(ge=0, le=100)


class EdgeUpdate(BaseModel):
    model_config = ConfigDict(extra="allow")
    weight: Optional[int] = Field(default=None, ge=0, le=100)
