from fastapi import APIRouter
from pydantic import BaseModel, Field

from app.api.dependencies import CurrentUser, DbSession
from app.services.ai_assistant import llm
from app.services.ai_assistant.context import SUGGESTED_QUESTIONS
from app.services.ai_assistant.service import answer

router = APIRouter(prefix="/assistant", tags=["AI assistant"])


class AskRequest(BaseModel):
    question: str = Field(min_length=3, max_length=500)
    use_llm: bool = True


@router.get("/status")
def assistant_status(user: CurrentUser, refresh: bool = False) -> dict:
    st = llm.status(force=refresh)
    return {**st, "mode": "llm" if st["available"] else "rule_based", "suggestions": SUGGESTED_QUESTIONS}


@router.post("/ask")
def ask(body: AskRequest, db: DbSession, user: CurrentUser) -> dict:
    return answer(db, body.question.strip(), use_llm=body.use_llm)
