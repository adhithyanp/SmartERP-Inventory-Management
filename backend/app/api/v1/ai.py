from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import require_roles
from app.core.permissions import AI_ASK
from app.db.session import get_db
from app.models.user import User
from app.schemas.ai import AskRequest, AskResponse
from app.services import assistant_service

router = APIRouter(prefix="/ai", tags=["ai"])


@router.get("/examples")
def examples(_: User = Depends(require_roles(*AI_ASK))):
    return {"examples": assistant_service.EXAMPLES}


@router.post("/ask", response_model=AskResponse)
def ask(
    data: AskRequest,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(*AI_ASK)),
):
    """Role-checked assistant. Answers only from approved analytics functions; creates nothing."""
    return assistant_service.answer(db, data.question)
