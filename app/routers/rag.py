from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database import get_db
from app import models, schemas
from app.auth.dependencies import get_current_user, get_membership
from app.services.rbac_service import get_user_workspace_ids
from app.rag.vector_store import similarity_search
from app.rag import chains

router = APIRouter(prefix="/api/rag", tags=["rag"])


@router.post("/ask", response_model=schemas.AskResponse)
def ask(
    payload: schemas.AskRequest,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    accessible = get_user_workspace_ids(db, current_user.id)
    if payload.workspace_id is not None and payload.workspace_id not in accessible:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not a member of this workspace")

    retrieved = similarity_search(
        db, payload.question,
        accessible_workspace_ids=accessible,
        workspace_id=payload.workspace_id,
        document_id=payload.document_id,
    )
    answer = chains.answer_question(payload.question, retrieved)

    return schemas.AskResponse(
        answer=answer,
        sources=[schemas.SearchResult(**r) for r in retrieved],
    )


@router.post("/summarize", response_model=schemas.SummarizeResponse)
def summarize(
    payload: schemas.SummarizeRequest,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    doc = db.query(models.Document).filter_by(id=payload.document_id).first()
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found")
    if not get_membership(db, current_user.id, doc.workspace_id):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not a member of this workspace")

    summary = chains.summarize_document(doc.current_content)
    return schemas.SummarizeResponse(document_id=doc.id, summary=summary)


@router.post("/generate-faqs", response_model=schemas.FAQResponse)
def generate_faqs(
    payload: schemas.SummarizeRequest,  # reuses {document_id} shape
    regenerate: bool = False,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    doc = db.query(models.Document).filter_by(id=payload.document_id).first()
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found")
    if not get_membership(db, current_user.id, doc.workspace_id):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not a member of this workspace")

    existing = db.query(models.DocumentFAQ).filter_by(document_id=doc.id).all()
    if existing and not regenerate:
        return schemas.FAQResponse(
            document_id=doc.id,
            faqs=[schemas.FAQItem(question=f.question, answer=f.answer) for f in existing],
        )

    faqs = chains.generate_faqs(doc.current_content)

    db.query(models.DocumentFAQ).filter_by(document_id=doc.id).delete()
    for item in faqs:
        db.add(models.DocumentFAQ(document_id=doc.id, question=item["question"], answer=item["answer"]))
    db.commit()

    return schemas.FAQResponse(document_id=doc.id, faqs=[schemas.FAQItem(**f) for f in faqs])
