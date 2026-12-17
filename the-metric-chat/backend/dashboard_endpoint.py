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
