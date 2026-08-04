"""
Seeds a default admin user and workspace on first boot so there's something
to log into immediately. Safe to run repeatedly (no-ops if data exists).

Run: python -m app.services.seed
"""
from app.database import SessionLocal, init_db
from app import models
from app.auth.security import hash_password

DEFAULT_ADMIN_EMAIL = "admin@example.com"
DEFAULT_ADMIN_PASSWORD = "admin1234"


def seed():
    init_db()
    db = SessionLocal()
    try:
        admin = db.query(models.User).filter_by(email=DEFAULT_ADMIN_EMAIL).first()
        if admin is None:
            admin = models.User(
                email=DEFAULT_ADMIN_EMAIL,
                full_name="Platform Admin",
                hashed_password=hash_password(DEFAULT_ADMIN_PASSWORD),
            )
            db.add(admin)
            db.commit()
            db.refresh(admin)
            print(f"[seed] created default admin user: {DEFAULT_ADMIN_EMAIL} / {DEFAULT_ADMIN_PASSWORD}")
        else:
            print(f"[seed] admin user already exists: {DEFAULT_ADMIN_EMAIL}")

        workspace = db.query(models.Workspace).filter_by(name="Getting Started").first()
        if workspace is None:
            workspace = models.Workspace(
                name="Getting Started",
                description="Default workspace with a sample document to try search and RAG features.",
                created_by=admin.id,
            )
            db.add(workspace)
            db.commit()
            db.refresh(workspace)

            db.add(models.WorkspaceMember(workspace_id=workspace.id, user_id=admin.id, role="admin"))
            db.commit()

            from app.services.document_service import create_document
            create_document(
                db, workspace.id,
                title="Welcome to the Knowledge Platform",
                content=(
                    "This platform lets your team create shared document workspaces with "
                    "role-based access control. Every edit is versioned, so you can always "
                    "see who changed what and roll back if needed. Documents are automatically "
                    "indexed for semantic search, and you can ask natural-language questions "
                    "across your workspace using the AI chat panel, which retrieves the most "
                    "relevant passages before answering so responses stay grounded in your "
                    "own content. You can also generate an executive summary or a set of FAQs "
                    "for any document with one click."
                ),
                user_id=admin.id,
            )
            print(f"[seed] created default workspace '{workspace.name}' with a sample document")
        else:
            print("[seed] default workspace already exists")
    finally:
        db.close()


if __name__ == "__main__":
    seed()
