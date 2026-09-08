from pydantic import BaseModel, ConfigDict, Field


class ServiceRequestCreate(BaseModel):
    student_id: int
    request_type: str = Field(min_length=2, max_length=100)
    details: str | None = None


class ServiceRequestUpdate(BaseModel):
    status: str = Field(pattern="^(pending|in_progress|completed|rejected)$")
    resolved_by: int | None = None


class ServiceRequestRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    student_id: int
    request_type: str
    details: str | None
    status: str
    resolved_by: int | None