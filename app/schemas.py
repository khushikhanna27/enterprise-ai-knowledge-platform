from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel, EmailStr, Field


# ---------- Auth ----------
class UserRegister(BaseModel):
    email: EmailStr
    full_name: str
    password: str = Field(min_length=8)


class UserLogin(BaseModel):
    email: EmailStr
    password: str


class UserOut(BaseModel):
    model_config = {"from_attributes": True}
    id: int
    email: str
    full_name: str
    is_active: bool


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


# ---------- Workspaces ----------
class WorkspaceCreate(BaseModel):
    name: str
    description: Optional[str] = None


class WorkspaceOut(BaseModel):
    model_config = {"from_attributes": True}
    id: int
    name: str
    description: Optional[str]
    created_at: datetime
    my_role: Optional[str] = None
    document_count: Optional[int] = 0


class MemberAdd(BaseModel):
    email: EmailStr
    role: str = Field(pattern="^(admin|editor|viewer)$")


class MemberOut(BaseModel):
    model_config = {"from_attributes": True}
    user_id: int
    email: str
    full_name: str
    role: str


# ---------- Documents ----------
class DocumentCreate(BaseModel):
    title: str
    content: str


class DocumentUpdate(BaseModel):
    title: Optional[str] = None
    content: Optional[str] = None
    change_summary: Optional[str] = None


class DocumentOut(BaseModel):
    model_config = {"from_attributes": True}
    id: int
    workspace_id: int
    title: str
    current_content: str
    current_version: int
    created_at: datetime
    updated_at: datetime


class DocumentSummaryOut(BaseModel):
    model_config = {"from_attributes": True}
    id: int
    workspace_id: int
    title: str
    current_version: int
    updated_at: datetime


class DocumentVersionOut(BaseModel):
    model_config = {"from_attributes": True}
    version_number: int
    content: str
    change_summary: Optional[str]
    edited_by: Optional[int]
    created_at: datetime


# ---------- Search & RAG ----------
class SearchResult(BaseModel):
    document_id: int
    document_title: str
    workspace_id: int
    chunk_content: str
    similarity: float


class AskRequest(BaseModel):
    question: str
    workspace_id: Optional[int] = None
    document_id: Optional[int] = None


class AskResponse(BaseModel):
    answer: str
    sources: List[SearchResult]


class SummarizeRequest(BaseModel):
    document_id: int


class SummarizeResponse(BaseModel):
    document_id: int
    summary: str


class FAQItem(BaseModel):
    question: str
    answer: str


class FAQResponse(BaseModel):
    document_id: int
    faqs: List[FAQItem]
