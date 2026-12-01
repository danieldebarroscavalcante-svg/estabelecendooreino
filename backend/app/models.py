"""Imports every model so Alembic and the tests see the full metadata.

This is the only place allowed to import the models of every module (see tests/test_architecture.py).
"""

from app.core.db import Base
from app.modules.access.models import Role, RoleAssignment
from app.modules.audit.models import AuditLog
from app.modules.care.models import AbsenceAlert, FollowUpTask, JourneyEnrollment, JourneyStep, JourneyStepProgress, JourneyTrack
from app.modules.cells.models import Cell, CellJoinRequest, CellMeeting, CellMembership, CellNetwork, CellSupervision
from app.modules.church.models import Church, Site
from app.modules.content.models import Devotional, Message, MessageNote, ReadingEnrollment, ReadingPlan, ReadingPlanDay, ReadingProgress, Series
from app.modules.events.models import (
    Event,
    EventBroadcast,
    EventCheckin,
    EventMessageTemplate,
    EventOrder,
    EventSession,
    EventTeamMember,
    Ticket,
    TicketType,
    WaitlistEntry,
)
from app.modules.giving.models import Donation, GivingFund, ReceiptCounter, ServiceOffering
from app.modules.identity.models import AuthIdentity, LoginCode, RecoveryCode, RefreshToken, UserAccount
from app.modules.ministries.models import Ministry, MinistryFunction, MinistryMemberFunction, MinistryMembership
from app.modules.notifications.models import Announcement, EmailBounce, Notification, NotificationPreference, PushSubscription
from app.modules.outbox.models import OutboxMessage
from app.modules.people.models import CustomFieldDefinition, Household, HouseholdMember, Person, PersonStatus, RegistrationReview, TimelineEntry
from app.modules.privacy.models import Consent, DataSubjectRequest, LegalAcceptance, LegalDocument
from app.modules.schedules.models import AvailabilityBlock, Schedule, ScheduleAssignment, ScheduleTemplate, SwapRequest
from app.modules.services.models import Attendance, Headcount, MemberCard, Service, ServiceTemplate

__all__ = [
    "AbsenceAlert",
    "Announcement",
    "Attendance",
    "AuditLog",
    "AuthIdentity",
    "AvailabilityBlock",
    "Base",
    "Cell",
    "CellJoinRequest",
    "CellMeeting",
    "CellMembership",
    "CellNetwork",
    "CellSupervision",
    "Church",
    "Consent",
    "CustomFieldDefinition",
    "DataSubjectRequest",
    "Devotional",
    "Donation",
    "EmailBounce",
    "Event",
    "EventBroadcast",
    "EventCheckin",
    "EventMessageTemplate",
    "EventOrder",
    "EventSession",
    "EventTeamMember",
    "FollowUpTask",
    "GivingFund",
    "Headcount",
    "Household",
    "HouseholdMember",
    "JourneyEnrollment",
    "JourneyStep",
    "JourneyStepProgress",
    "JourneyTrack",
    "LegalAcceptance",
    "LegalDocument",
    "LoginCode",
    "MemberCard",
    "Message",
    "MessageNote",
    "Ministry",
    "MinistryFunction",
    "MinistryMemberFunction",
    "MinistryMembership",
    "Notification",
    "NotificationPreference",
    "OutboxMessage",
    "Person",
    "PersonStatus",
    "PushSubscription",
    "ReadingEnrollment",
    "ReadingPlan",
    "ReadingPlanDay",
    "ReadingProgress",
    "ReceiptCounter",
    "RecoveryCode",
    "RefreshToken",
    "RegistrationReview",
    "Role",
    "RoleAssignment",
    "Schedule",
    "ScheduleAssignment",
    "ScheduleTemplate",
    "Series",
    "Service",
    "ServiceOffering",
    "ServiceTemplate",
    "Site",
    "SwapRequest",
    "Ticket",
    "TicketType",
    "TimelineEntry",
    "UserAccount",
    "WaitlistEntry",
]
