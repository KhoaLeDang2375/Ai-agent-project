import json
from typing import List

from fastapi import APIRouter, status
from fastapi.responses import StreamingResponse

from backend.api.dependencies import WorkspaceServiceDep
from backend.api.schemas import (
    ChatTurnRequest,
    ChatTurnResponse,
    CreateSessionRequest,
    DeleteResponse,
    ResumeTurnRequest,
    SessionMessagesResponse,
)
from backend.core.exceptions import DocumentNotFoundError
from backend.core.models import ChatSession

router = APIRouter(prefix="/api/v1", tags=["Sessions & Chat"])


@router.get(
    "/sessions",
    response_model=List[ChatSession],
    summary="List conversation sessions ordered by latest update",
)
async def list_sessions(workspace: WorkspaceServiceDep) -> List[ChatSession]:
    return await workspace.alist_sessions()


@router.post(
    "/sessions",
    response_model=ChatSession,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new conversation session",
)
async def create_session(
    body: CreateSessionRequest,
    workspace: WorkspaceServiceDep,
) -> ChatSession:
    return await workspace.acreate_session(title=body.title)


@router.get(
    "/sessions/{session_id}/messages",
    response_model=SessionMessagesResponse,
    summary="Get full message history and interactive artifact metadata for a session",
)
async def get_session_messages(
    session_id: str,
    workspace: WorkspaceServiceDep,
) -> SessionMessagesResponse:
    messages = await workspace.aget_session_messages(session_id)
    return SessionMessagesResponse(session_id=session_id, messages=messages)


@router.delete(
    "/sessions/{session_id}",
    response_model=DeleteResponse,
    summary="Delete a conversation session and its persisted messages",
)
async def delete_session(
    session_id: str,
    workspace: WorkspaceServiceDep,
) -> DeleteResponse:
    deleted = await workspace.adelete_session(session_id)
    if not deleted:
        raise DocumentNotFoundError(f"Không tìm thấy phiên trò chuyện: {session_id}")
    return DeleteResponse(deleted=True, id=session_id)


@router.post(
    "/chat",
    response_model=ChatTurnResponse,
    summary="Run a single non-streaming agent turn",
)
async def chat_turn(
    body: ChatTurnRequest,
    workspace: WorkspaceServiceDep,
) -> ChatTurnResponse:
    result = await workspace.achat_turn(
        message=body.message,
        session_id=body.session_id,
    )
    return ChatTurnResponse(**result)


@router.post(
    "/chat/stream",
    summary="Stream agent steps, tokens, and completion/HITL payloads via SSE",
)
async def chat_stream(
    body: ChatTurnRequest,
    workspace: WorkspaceServiceDep,
) -> StreamingResponse:
    async def _event_generator():
        async for evt in workspace.astream_chat_turn(
            message=body.message,
            session_id=body.session_id,
        ):
            payload = json.dumps(evt["data"], ensure_ascii=False)
            yield f"event: {evt['event']}\ndata: {payload}\n\n"

    return StreamingResponse(
        _event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.post(
    "/chat/resume",
    response_model=ChatTurnResponse,
    summary="Resume a paused Human-in-the-Loop report generation turn",
)
async def resume_turn(
    body: ResumeTurnRequest,
    workspace: WorkspaceServiceDep,
) -> ChatTurnResponse:
    result = await workspace.aresume_turn(
        session_id=body.session_id,
        approved=body.approved,
        outline=body.outline,
        feedback=body.feedback,
    )
    return ChatTurnResponse(**result)
