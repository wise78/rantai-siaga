import asyncio
import time

from fastapi import APIRouter, Depends, Request
from fastapi.responses import StreamingResponse
from sqlmodel import Session, select

from app.api.security import current_user, require_drill_access
from app.models import AdminUser, EventsSeq

router = APIRouter()


def events_after(session: Session, last_id: int, drill_run_id: int) -> list[EventsSeq]:
    return list(session.exec(select(EventsSeq).where(EventsSeq.seq > last_id, EventsSeq.drill_run_id == drill_run_id)
                             .order_by(EventsSeq.seq).limit(200)).all())


@router.get("/api/stream")
async def stream(request: Request, drill_run_id: int = 0, user: AdminUser = Depends(current_user)):
    ctx = request.app.state.ctx
    with Session(ctx.engine) as session:
        require_drill_access(session, user, drill_run_id)
    header = request.headers.get("last-event-id", "0")
    last = int(header) if header.isdigit() else 0

    async def generate():
        nonlocal last
        started = time.monotonic()
        while True:
            with Session(ctx.engine) as session:
                rows = events_after(session, last, drill_run_id)
            for row in rows:
                last = row.seq
                yield f"id: {row.seq}\nevent: {row.topic}\ndata: {row.payload}\n\n"
            if ctx.stream_max_seconds is not None and time.monotonic() - started >= ctx.stream_max_seconds:
                break
            if await request.is_disconnected():
                break
            yield ": keep-alive\n\n"
            await asyncio.sleep(1)

    return StreamingResponse(generate(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})
