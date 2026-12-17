from uuid import uuid4
from datetime import datetime, timezone

from fastapi.staticfiles import StaticFiles
from fastapi import FastAPI, Depends, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy import func

from .database import Base, engine, get_db
from . import models, schemas


Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="THE METRIC CHAT API",
    description="Unified Messaging Platform",
    version="0.1.0"
)


@app.get("/")
def root():
    return {
        "name": "THE METRIC CHAT",
        "version": "0.1.0",
        "status": "online"
    }


@app.get("/health")
def health():
    return {"status": "healthy"}


@app.post("/workspaces")
def create_workspace(
    data: schemas.WorkspaceCreate,
    db: Session = Depends(get_db)
):
    item = models.Workspace(
        id=str(uuid4()),
        **data.model_dump()
    )

    db.add(item)
    db.commit()
    db.refresh(item)

    return {
        "id": item.id,
        "name": item.name,
        "type": item.type
    }


@app.get("/workspaces")
def list_workspaces(
    db: Session = Depends(get_db)
):
    items = db.query(models.Workspace).all()

    return [
        {
            "id": item.id,
            "name": item.name,
            "type": item.type
        }
        for item in items
    ]


@app.post("/conversations")
def create_conversation(
    data: schemas.ConversationCreate,
    db: Session = Depends(get_db)
):
    workspace = db.get(
        models.Workspace,
        data.workspace_id
    )

    if not workspace:
        raise HTTPException(
            status_code=404,
            detail="Workspace not found"
        )

    item = models.Conversation(
        id=str(uuid4()),
        **data.model_dump()
    )

    db.add(item)
    db.commit()
    db.refresh(item)

    return {
        "id": item.id,
        "title": item.title,
        "platform": item.platform,
        "workspace_id": item.workspace_id
    }

@app.patch("/conversations/{conversation_id}")
def update_conversation(
    conversation_id: str,
    data: schemas.ConversationUpdate,
    db: Session = Depends(get_db)
):
    item = db.get(models.Conversation, conversation_id)

    if not item:
        raise HTTPException(status_code=404, detail="Conversation not found")

    title = data.title.strip()
    if not title:
        raise HTTPException(status_code=422, detail="Title cannot be empty")

    item.title = title
    db.commit()
    db.refresh(item)

    return {
        "id": item.id,
        "title": item.title,
        "status": "updated"
    }


@app.patch("/conversations/{conversation_id}/pin")
def toggle_pin(
    conversation_id: str,
    data: schemas.ConversationPinUpdate,
    db: Session = Depends(get_db)
):
    item = db.get(models.Conversation, conversation_id)

    if not item:
        raise HTTPException(status_code=404, detail="Conversation not found")

    item.is_pinned = data.is_pinned
    db.commit()
    db.refresh(item)

    return {
        "id": item.id,
        "title": item.title,
        "is_pinned": item.is_pinned,
        "status": "pinned" if item.is_pinned else "unpinned"
    }


@app.delete("/conversations/{conversation_id}")
def delete_conversation(
    conversation_id: str,
    db: Session = Depends(get_db)
):
    item = db.get(models.Conversation, conversation_id)

    if not item:
        raise HTTPException(status_code=404, detail="Conversation not found")

    try:
        db.query(models.Message).filter(
            models.Message.conversation_id == conversation_id
        ).delete(synchronize_session=False)

        db.delete(item)
        db.commit()

        return {
            "id": conversation_id,
            "status": "deleted"
        }

    except Exception:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Failed to delete conversation"
        )


@app.get("/conversations")
def list_conversations(
    workspace_id: str,
    unread_only: bool = False,
    db: Session = Depends(get_db)
):
    workspace = db.get(
        models.Workspace,
        workspace_id
    )

    if not workspace:
        raise HTTPException(
            status_code=404,
            detail="Workspace not found"
        )

    conversations = (
        db.query(models.Conversation)
        .filter(
            models.Conversation.workspace_id == workspace_id
        )
        .all()
    )
    unread_counts = dict(
        db.query(
            models.Message.conversation_id,
            func.count(models.Message.id)
        )
        .filter(
            models.Message.direction == "inbound",
            models.Message.is_read == False
        )
        .group_by(models.Message.conversation_id)
        .all()
    )

    if unread_only:
        conversations = [
            conversation
            for conversation in conversations
            if unread_counts.get(conversation.id, 0) > 0
        ]

    result = []

    for conversation in conversations:
        messages = (
            db.query(models.Message)
            .filter(
                models.Message.conversation_id == conversation.id
            )
            .order_by(
                models.Message.created_at.desc()
            )
            .all()
        )

        latest = messages[0] if messages else None

        result.append({
            "id": conversation.id,
            "title": conversation.title,
            "platform": conversation.platform,
            "last_message": latest.content if latest else None,
            "last_sender": latest.sender if latest else None,
            "last_message_at": (
                latest.created_at.isoformat()
                if latest and latest.created_at
                else None
            ),
            "message_count": len(messages),
            "is_pinned": bool(conversation.is_pinned),
            "unread_count": unread_counts.get(conversation.id, 0)
        })

    result.sort(
        key=lambda item: (bool(item["is_pinned"]), item["last_message_at"] or ""),
        reverse=True
    )

    return {
        "status": "success",
        "workspace_id": workspace_id,
        "total": len(result),
        "conversations": result
    }

@app.patch("/conversations/{conversation_id}/read")
def mark_conversation_as_read(
    conversation_id: str,
    db: Session = Depends(get_db)
):
    conversation = db.get(
        models.Conversation,
        conversation_id
    )

    if not conversation:
        raise HTTPException(
            status_code=404,
            detail="Conversation not found"
        )

    now = datetime.now(timezone.utc)

    updated = (
        db.query(models.Message)
        .filter(
            models.Message.conversation_id == conversation_id,
            models.Message.direction == "inbound",
            models.Message.is_read == False
        )
        .update(
            {
                models.Message.is_read: True,
                models.Message.read_at: now
            },
            synchronize_session=False
        )
    )

    db.commit()

    return {
        "status": "success",
        "conversation_id": conversation_id,
        "marked_as_read": updated,
        "read_at": now.isoformat()
    }
@app.post("/messages")
def create_message(
    data: schemas.MessageCreate,
    conversation_id: str,
    db: Session = Depends(get_db)
):
    conversation = db.get(
        models.Conversation,
        conversation_id
    )

    if not conversation:
        raise HTTPException(
            status_code=404,
            detail="Conversation not found"
        )

    item = models.Message(
        id=str(uuid4()),
        conversation_id=conversation_id,
        **data.model_dump()
    )

    db.add(item)
    db.commit()
    db.refresh(item)

    return {
        "id": item.id,
        "status": "saved"
    }


@app.get("/conversations/{conversation_id}/messages")
def list_messages(
    conversation_id: str,
    db: Session = Depends(get_db)
):
    conversation = db.get(
        models.Conversation,
        conversation_id
    )

    if not conversation:
        raise HTTPException(
            status_code=404,
            detail="Conversation not found"
        )

    items = (
        db.query(models.Message)
        .filter(
            models.Message.conversation_id == conversation_id
        )
        .order_by(models.Message.created_at.asc())
        .all()
    )

    return [
        {
            "id": item.id,
            "sender": item.sender,
            "content": item.content,
            "direction": item.direction,
            "source_type": item.source_type,
            "created_at": item.created_at
        }
        for item in items
    ]


from pydantic import BaseModel, Field
from typing import Literal
from .ai.providers import provider_manager


class AIGenerateRequest(BaseModel):
    task: Literal[
        "reply",
        "summary",
        "translation",
        "priority"
    ]

    content: str = Field(min_length=1)
    language: str = "th"


@app.get("/ai/status")
def ai_status():
    return {
        "name": "THE METRIC AI ENGINE",
        "version": "0.1.0",
        "provider": "local",
        "status": "online"
    }


@app.post("/ai/generate")
def ai_generate(data: AIGenerateRequest):
    try:
        return provider_manager.generate(
            task=data.task,
            content=data.content,
            language=data.language
        )

    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error)
        )


# AI Conversation Context API

from .ai.engine import ai_engine


class AIConversationRequest(BaseModel):
    task: Literal[
        "reply",
        "summary",
        "translation",
        "priority"
    ]

    language: str = "th"


@app.post("/ai/conversations/{conversation_id}/generate")
def ai_generate_from_conversation(
    conversation_id: str,
    data: AIConversationRequest,
    db: Session = Depends(get_db)
):
    conversation = db.get(
        models.Conversation,
        conversation_id
    )

    if not conversation:
        raise HTTPException(
            status_code=404,
            detail="Conversation not found"
        )

    items = (
        db.query(models.Message)
        .filter(
            models.Message.conversation_id == conversation_id
        )
        .order_by(models.Message.created_at.desc())
        .limit(50)
        .all()
    )

    items.reverse()

    messages = [
        {
            "sender": item.sender,
            "content": item.content
        }
        for item in items
    ]

    try:
        return ai_engine.process_conversation(
            task=data.task,
            messages=messages,
            language=data.language
        )

    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error)
        )
@app.post("/inbox/ingest")
def ingest_message(
    data: schemas.UnifiedMessageRequest,
    db: Session = Depends(get_db)
):
    from .adapters.base import UnifiedMessage
    from .services.conversation_service import ConversationService

    try:
        message_data = data.model_dump(
            exclude={
                "workspace_id",
                "conversation_title",
                "timestamp"
            }
        )

        if data.timestamp is not None:
            message_data["timestamp"] = data.timestamp

        unified = UnifiedMessage(**message_data)

        service = ConversationService()

        return service.save_message(
            db=db,
            workspace_id=data.workspace_id,
            unified=unified,
            conversation_title=data.conversation_title
        )

    except ValueError as error:
        db.rollback()

        if str(error) == "Workspace not found":
            raise HTTPException(
                status_code=404,
                detail=str(error)
            )

        raise HTTPException(
            status_code=400,
            detail=str(error)
        )
@app.get("/inbox")
def get_unified_inbox(
    workspace_id: str,
    platform: str | None = None,
    limit: int = 50,
    db: Session = Depends(get_db)
):
    import json
    from .models import Workspace, Conversation, Message

    workspace = db.get(Workspace, workspace_id)

    if not workspace:
        raise HTTPException(
            status_code=404,
            detail="Workspace not found"
        )

    if limit < 1 or limit > 100:
        raise HTTPException(
            status_code=400,
            detail="Limit must be between 1 and 100"
        )

    query = (
        db.query(Message, Conversation)
        .join(
            Conversation,
            Message.conversation_id == Conversation.id
        )
        .filter(
            Conversation.workspace_id == workspace_id
        )
    )

    if platform:
        query = query.filter(
            Conversation.platform == platform
        )

    results = (
        query
        .order_by(Message.created_at.desc())
        .limit(limit)
        .all()
    )

    inbox = []

    for message, conversation in results:
        try:
            metadata = json.loads(
                message.raw_metadata or "{}"
            )
        except (ValueError, TypeError):
            metadata = {}

        inbox.append({
            "message_id": message.id,
            "conversation_id": conversation.id,
            "conversation_title": conversation.title,
            "platform": conversation.platform,
            "platform_message_id": message.platform_message_id,
            "sender": message.sender,
            "sender_id": message.sender_id,
            "content": message.content,
            "direction": message.direction,
            "source_type": message.source_type,
            "message_type": message.message_type,
            "reply_supported": message.reply_supported,
            "raw_metadata": metadata,
            "created_at": message.created_at
        })

    return {
        "status": "success",
        "workspace_id": workspace_id,
        "total": len(inbox),
        "messages": inbox
    }

@app.get("/inbox/summary")
def get_inbox_summary(
    workspace_id: str,
    db: Session = Depends(get_db)
):
    workspace = db.get(
        models.Workspace,
        workspace_id
    )

    if not workspace:
        raise HTTPException(
            status_code=404,
            detail="Workspace not found"
        )

    total_conversations = (
        db.query(func.count(models.Conversation.id))
        .filter(
            models.Conversation.workspace_id == workspace_id
        )
        .scalar()
    )

    total_messages = (
        db.query(func.count(models.Message.id))
        .join(
            models.Conversation,
            models.Message.conversation_id == models.Conversation.id
        )
        .filter(
            models.Conversation.workspace_id == workspace_id
        )
        .scalar()
    )

    unread_messages = (
        db.query(func.count(models.Message.id))
        .join(
            models.Conversation,
            models.Message.conversation_id == models.Conversation.id
        )
        .filter(
            models.Conversation.workspace_id == workspace_id,
            models.Message.direction == "inbound",
            models.Message.is_read == False
        )
        .scalar()
    )

    unread_conversations = (
        db.query(
            func.count(func.distinct(models.Message.conversation_id))
        )
        .join(
            models.Conversation,
            models.Message.conversation_id == models.Conversation.id
        )
        .filter(
            models.Conversation.workspace_id == workspace_id,
            models.Message.direction == "inbound",
            models.Message.is_read == False
        )
        .scalar()
    )

    platform_rows = (
        db.query(
            models.Conversation.platform,
            func.count(models.Conversation.id)
        )
        .filter(
            models.Conversation.workspace_id == workspace_id
        )
        .group_by(models.Conversation.platform)
        .all()
    )

    platforms = {
        platform: count
        for platform, count in platform_rows
    }

    return {
        "status": "success",
        "workspace_id": workspace_id,
        "summary": {
            "total_conversations": total_conversations or 0,
            "unread_conversations": unread_conversations or 0,
            "total_messages": total_messages or 0,
            "unread_messages": unread_messages or 0
        },
        "platforms": platforms
    }

@app.get("/dashboard")
def get_dashboard(
    workspace_id: str,
    db: Session = Depends(get_db)
):
    workspace = db.get(models.Workspace, workspace_id)

    if not workspace:
        raise HTTPException(
            status_code=404,
            detail="Workspace not found"
        )

    base_query = (
        db.query(models.Message)
        .join(
            models.Conversation,
            models.Message.conversation_id == models.Conversation.id
        )
        .filter(
            models.Conversation.workspace_id == workspace_id
        )
    )

    total_conversations = (
        db.query(func.count(models.Conversation.id))
        .filter(
            models.Conversation.workspace_id == workspace_id
        )
        .scalar()
    ) or 0

    total_messages = base_query.count()

    inbound_messages = base_query.filter(
        models.Message.direction == "inbound"
    ).count()

    outbound_messages = base_query.filter(
        models.Message.direction == "outbound"
    ).count()

    unread_messages = base_query.filter(
        models.Message.direction == "inbound",
        models.Message.is_read.is_(False)
    ).count()

    unread_conversations = (
        db.query(
            func.count(
                func.distinct(models.Message.conversation_id)
            )
        )
        .join(
            models.Conversation,
            models.Message.conversation_id == models.Conversation.id
        )
        .filter(
            models.Conversation.workspace_id == workspace_id,
            models.Message.direction == "inbound",
            models.Message.is_read.is_(False)
        )
        .scalar()
    ) or 0

    platform_rows = (
        db.query(
            models.Conversation.platform,
            func.count(func.distinct(models.Conversation.id)),
            func.count(models.Message.id)
        )
        .outerjoin(
            models.Message,
            models.Message.conversation_id == models.Conversation.id
        )
        .filter(
            models.Conversation.workspace_id == workspace_id
        )
        .group_by(models.Conversation.platform)
        .all()
    )

    platforms = {
        platform: {
            "conversations": conversation_count,
            "messages": message_count
        }
        for platform, conversation_count, message_count in platform_rows
    }

    recent_rows = (
        base_query
        .order_by(models.Message.created_at.desc())
        .limit(10)
        .all()
    )

    recent_activity = []

    for message in recent_rows:
        conversation = db.get(
            models.Conversation,
            message.conversation_id
        )

        recent_activity.append({
            "message_id": message.id,
            "conversation_id": conversation.id,
            "conversation_title": conversation.title,
            "platform": conversation.platform,
            "sender": message.sender,
            "content": message.content,
            "direction": message.direction,
            "message_type": message.message_type,
            "created_at": message.created_at
        })

    return {
        "status": "success",
        "workspace_id": workspace_id,
        "workspace_name": workspace.name,
        "summary": {
            "total_conversations": total_conversations,
            "total_messages": total_messages,
            "inbound_messages": inbound_messages,
            "outbound_messages": outbound_messages,
            "unread_messages": unread_messages,
            "unread_conversations": unread_conversations
        },
        "platforms": platforms,
        "recent_activity": recent_activity
    }


# THE METRIC CHAT - Dashboard UI
app.mount(
    "/ui",
    StaticFiles(directory="static", html=True),
    name="dashboard_ui"
)
