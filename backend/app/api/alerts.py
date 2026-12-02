from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.models.alert import Alert
from app.models.file import File
from app.models.user import User
from app.middleware.auth_middleware import get_current_user, require_roles
from app.core.roles import UserRole


router = APIRouter(
    prefix="/alerts",
    tags=["Alerts"]
)

def restrict_alert_access(query, current_user: User):
    """
    Analysts can access alerts associated with their own files.
    Security Analysts and Admins retain workspace access.
    """

    if current_user.role == UserRole.ANALYST.value:
        query = query.join(
            File,
            Alert.file_id == File.id
        ).filter(
            File.uploaded_by == current_user.id
        )

    return query

# ==============================================================
# GET ALERTS
# ==============================================================

@router.get(
    "",
    dependencies=[
        Depends(
            require_roles(
                UserRole.ANALYST,
                UserRole.SECURITY_ANALYST,
                UserRole.ADMIN
            )
        )
    ]
)
def get_alerts(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Return all cybersecurity alerts, newest first.
    """

    alerts = (
    restrict_alert_access(
        db.query(Alert),
        current_user
    )
    .order_by(Alert.created_at.desc())
    .all()
)

    result = []

    for alert in alerts:
        result.append(
            {
                "id": alert.id,
                "file_id": alert.file_id,
                "severity": alert.severity,
                "message": alert.message,
                "created_at": alert.created_at,
                "acknowledged": alert.acknowledged,
                "source": (
                    alert.file.original_filename
                    if alert.file
                    else "Unknown file"
                ),
            }
        )

    return result


# ==============================================================
# ACKNOWLEDGE ALERT
# ==============================================================

@router.patch(
    "/{alert_id}/acknowledge",
    dependencies=[
        Depends(
            require_roles(
                UserRole.ANALYST,
                UserRole.SECURITY_ANALYST,
                UserRole.ADMIN
            )
        )
    ]
)
def acknowledge_alert(
    alert_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Mark an alert as acknowledged.
    """

    alert = restrict_alert_access(
        db.query(Alert).filter(Alert.id == alert_id),
        current_user
    ).first()

    if not alert:
        raise HTTPException(
            status_code=404,
            detail="Alert not found."
        )

    alert.acknowledged = True

    db.commit()
    db.refresh(alert)

    return {
        "message": "Alert acknowledged successfully.",
        "id": alert.id,
        "acknowledged": alert.acknowledged
    }