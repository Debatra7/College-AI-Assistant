from pydantic import BaseModel, ConfigDict


class DocumentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    title: str
    filename: str
    content_type: str
    size_bytes: int
    uploader_id: int | None
    status: str
    error_message: str | None
    meta_data: str | None


class SourceRead(BaseModel):
    document_id: int
    filename: str
    page_number: int | None
    chunk_id: int


class ChatRequest(BaseModel):
    message: str
    session_id: int | None = None


class ChatResponse(BaseModel):
    answer: str
    sources: list[SourceRead]
    session_id: int | None = None
    message_id: int | None = None


class ChatSessionCreate(BaseModel):
    title: str = "New conversation"


class ChatMessageRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    session_id: int
    question: str
    answer: str
    source_references: list[SourceRead]


class ChatSessionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    user_id: int
    title: str
    created_at: object
