"""租户邀请模型。"""
import enum
from datetime import datetime, timedelta

from sqlalchemy import Column, Integer, String, DateTime, ForeignKey, Enum as SAEnum, Boolean
from sqlalchemy.orm import relationship

from ..database import Base


class InviteStatus(str, enum.Enum):
    PENDING = "pending"       # 待接受
    ACCEPTED = "accepted"     # 已接受
    EXPIRED = "expired"       # 已过期
    REVOKED = "revoked"       # 已撤销


class TenantInvite(Base):
    """租户邀请 — 管理员生成邀请链接，用户通过链接加入已有租户。"""
    __tablename__ = "tenant_invites"

    id = Column(Integer, primary_key=True, index=True)
    tenant_id = Column(Integer, ForeignKey("tenants.id"), nullable=False, index=True)

    # 邀请令牌（随机生成，用于 URL）
    token = Column(String(64), unique=True, nullable=False, index=True)

    # 目标邮箱（可选，限制只有该邮箱能接受邀请）
    email = Column(String(200))

    # 被邀请用户的角色（存储为字符串，避免跨表枚举引用问题）
    role = Column(String(30), default="viewer", nullable=False)

    # 状态
    status = Column(SAEnum(InviteStatus), default=InviteStatus.PENDING, index=True)

    # 过期时间（默认 7 天）
    expires_at = Column(DateTime, nullable=False)

    # 谁创建的邀请
    created_by = Column(Integer, ForeignKey("users.id"), nullable=False)

    # 谁接受了邀请（accept 时填充）
    accepted_by = Column(Integer, ForeignKey("users.id"), nullable=True)
    accepted_at = Column(DateTime, nullable=True)

    # 时间戳
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    # 关系
    tenant = relationship("Tenant", backref="invites")
    creator = relationship("User", foreign_keys=[created_by])
    acceptor = relationship("User", foreign_keys=[accepted_by])

    def is_valid(self) -> bool:
        """检查邀请是否仍然有效。"""
        if self.status != InviteStatus.PENDING:
            return False
        return datetime.utcnow() < self.expires_at

    @staticmethod
    def generate_token() -> str:
        """生成随机邀请令牌。"""
        import secrets
        return secrets.token_urlsafe(32)

    @classmethod
    def create_invite(
        cls,
        tenant_id: int,
        email: str,
        role: str = "viewer",
        created_by: int = None,
        expires_days: int = 7,
    ) -> "TenantInvite":
        """工厂方法：创建邀请。"""
        return cls(
            tenant_id=tenant_id,
            token=cls.generate_token(),
            email=email,
            role=role,
            status=InviteStatus.PENDING,
            expires_at=datetime.utcnow() + timedelta(days=expires_days),
            created_by=created_by,
        )
