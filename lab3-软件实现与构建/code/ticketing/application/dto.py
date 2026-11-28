"""服务层返回给界面的数据结构。"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime

from ticketing.domain.activity import Activity
from ticketing.domain.enums import RegistrationStatus
from ticketing.domain.registration import Registration, WaitlistEntry
from ticketing.domain.session import Session, TicketType
from ticketing.domain.user import User


@dataclass
class TicketView:
    """票种及其当前剩余名额。"""

    ticket: TicketType
    remaining: int


@dataclass
class SessionView:
    """场次及其票种、报名概况。"""

    session: Session
    tickets: list[TicketView] = field(default_factory=list)
    confirmed: int = 0
    remaining: int = 0


@dataclass
class ActivityDetail:
    """活动详情页所需的数据。"""

    activity: Activity
    sessions: list[SessionView] = field(default_factory=list)


@dataclass
class RegistrationView:
    """我的报名列表中的一行。"""

    registration: Registration
    session: Session
    activity: Activity
    ticket: TicketType


@dataclass
class WaitlistView:
    """我的候补列表中的一行。"""

    entry: WaitlistEntry
    session: Session
    activity: Activity
    ticket: TicketType
    position: int


@dataclass
class SessionOption:
    """检票人员可核销的场次，附带活动名称用于下拉框展示。"""

    session: Session
    activity: Activity


@dataclass
class RosterEntry:
    """检票人员看到的本场名单一行。"""

    user_name: str
    phone: str
    ticket_name: str
    status: RegistrationStatus
    checked_in_at: datetime | None


@dataclass
class CheckInResult:
    """核销结果。"""

    user_name: str
    ticket_name: str
    checked_in_at: datetime | None
    duplicate: bool


@dataclass
class SessionSummary:
    """分场次统计。"""

    session: Session
    confirmed: int
    checked_in: int
    absent: int
    promoted: int
    check_in_rate: float


@dataclass
class UserView:
    """参与者视角的用户信息。"""

    user: User


@dataclass
class SessionSpec:
    """创建或修改场次时提交的参数。"""

    start_time: datetime
    end_time: datetime
    venue: str
    capacity: int
    reg_start_time: datetime
    reg_deadline: datetime


@dataclass
class TicketSpec:
    """创建票种时提交的参数。"""

    name: str
    price_cents: int
    quota: int
    required_fields: str = ""
