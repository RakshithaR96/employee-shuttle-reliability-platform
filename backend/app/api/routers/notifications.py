from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status

from app.api.deps import DbSession
from app.core.clock import utc_now
from app.models.employee import Employee
from app.models.enums import Audience
from app.models.notification import Notification
from app.schemas.notification import NotificationResponse
from app.services import notifications as service

router = APIRouter(prefix="/notifications", tags=["Notifications"])

Now = Annotated[datetime, Depends(utc_now)]


@router.get(
    "/hr", response_model=list[NotificationResponse], summary="HR inbox, newest first"
)
def hr_inbox(db: DbSession, unread: bool = False) -> list[Notification]:
    return service.list_notifications(db, Audience.HR, unread_only=unread)


@router.get(
    "/employees/{employee_id}",
    response_model=list[NotificationResponse],
    summary="One employee's inbox, newest first",
)
def employee_inbox(
    employee_id: int, db: DbSession, unread: bool = False
) -> list[Notification]:
    if db.get(Employee, employee_id) is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Employee not found.",
        )
    return service.list_notifications(
        db, Audience.EMPLOYEE, employee_id=employee_id, unread_only=unread
    )


@router.post(
    "/{notification_id}/read",
    response_model=NotificationResponse,
    summary="Mark a notification as read (repeat calls keep the first read time)",
)
def mark_read(notification_id: int, db: DbSession, now: Now) -> Notification:
    notification = db.get(Notification, notification_id)
    if notification is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Notification not found.",
        )
    service.mark_read(db, notification, now)
    db.refresh(notification)
    return notification
