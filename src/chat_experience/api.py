import secrets

from fastapi import Depends, FastAPI, HTTPException, status
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from pydantic import BaseModel

from chat_experience.chat_service import ExperienceChatService
from chat_experience.config import settings

app = FastAPI(title="Chat With My Professional Experience API")
security = HTTPBasic()
service = ExperienceChatService()


class ChatRequest(BaseModel):
    question: str


class ChatResponse(BaseModel):
    answer: str


def authorize(credentials: HTTPBasicCredentials = Depends(security)) -> None:
    valid_user = secrets.compare_digest(credentials.username, settings.basic_auth_username)
    valid_password = secrets.compare_digest(credentials.password, settings.basic_auth_password)
    if not (valid_user and valid_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Unauthorized",
            headers={"WWW-Authenticate": "Basic"},
        )


@app.get("/health")
def health_check():
    return {"status": "ok"}


@app.post("/chat", response_model=ChatResponse, dependencies=[Depends(authorize)])
def chat(request: ChatRequest) -> ChatResponse:
    return ChatResponse(answer=service.answer(request.question))

