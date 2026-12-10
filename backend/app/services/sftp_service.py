from datetime import datetime, timezone
from typing import Any, Dict, Optional
from uuid import UUID

import paramiko
from sqlalchemy.orm import Session

from app.core.security import decrypt_value
from app.models.operations import Notification, SFTPConnection


def test_sftp_connection(conn: SFTPConnection) -> Dict[str, Any]:
    """Attempt a real SSH/SFTP connection test with strict timeout and encrypted credential decryption."""
    password = decrypt_value(conn.password_encrypted)
    transport = None
    try:
        transport = paramiko.Transport((conn.host, conn.port))
        transport.banner_timeout = 5
        transport.connect(username=conn.username, password=password)
        sftp = paramiko.SFTPClient.from_transport(transport)
        files = sftp.listdir(conn.remote_directory or ".")
        sftp.close()
        conn.last_tested_at = datetime.now(timezone.utc)
        conn.last_test_status = "connected"
        return {"status": "connected", "files_found": len(files), "sample_files": files[:5]}
    except Exception as exc:
        conn.last_tested_at = datetime.now(timezone.utc)
        conn.last_test_status = "failed"
        return {"status": "failed", "error": str(exc)[:200]}
    finally:
        if transport:
            try:
                transport.close()
            except Exception:
                pass


def create_notification(
    db: Session,
    organization_id: UUID,
    category: str,
    title: str,
    message: str,
    severity: str = "info",
    user_id: Optional[UUID] = None,
    channel: str = "in_app",
) -> Notification:
    notif = Notification(
        organization_id=organization_id,
        user_id=user_id,
        category=category,
        severity=severity,
        title=title,
        message=message,
        channel=channel,
        delivery_status="delivered",
    )
    db.add(notif)
    db.flush()
    return notif
