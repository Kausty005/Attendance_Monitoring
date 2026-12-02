from pydantic import BaseModel


class CaptureUploadResponse(BaseModel):
    session_id: str
    processing_status: str
    message: str
