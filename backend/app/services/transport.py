"""Transport layer for email and SMS providers."""

from dataclasses import dataclass
from typing import Any, Dict, Optional

from app.core.config import settings


@dataclass
class EmailMessage:
    to: str
    subject: str
    body_text: str
    from_email: Optional[str] = None


@dataclass
class SMSMessage:
    to: str
    body_text: str


class EmailProvider:
    async def send(self, message: EmailMessage, dry_run: bool = True) -> Dict[str, Any]:
        raise NotImplementedError


class SMSProvider:
    async def send(self, message: SMSMessage, dry_run: bool = True) -> Dict[str, Any]:
        raise NotImplementedError


class MockEmailProvider(EmailProvider):
    async def send(self, message: EmailMessage, dry_run: bool = True) -> Dict[str, Any]:
        return {
            "provider": "mock-email",
            "dry_run": dry_run,
            "message": message.__dict__,
        }


class MockSMSProvider(SMSProvider):
    async def send(self, message: SMSMessage, dry_run: bool = True) -> Dict[str, Any]:
        return {"provider": "mock-sms", "dry_run": dry_run, "message": message.__dict__}


class SendGridEmailProvider(EmailProvider):
    async def send(self, message: EmailMessage, dry_run: bool = True) -> Dict[str, Any]:
        # For now, return payload; later integrate sendgrid SDK
        payload = {
            "personalizations": [{"to": [{"email": message.to}]}],
            "from": {
                "email": message.from_email or settings.aws_region + "@example.com"
            },
            "subject": message.subject,
            "content": [{"type": "text/plain", "value": message.body_text}],
        }
        return {"provider": "sendgrid", "dry_run": dry_run, "payload": payload}


class SNSSMSProvider(SMSProvider):
    async def send(self, message: SMSMessage, dry_run: bool = True) -> Dict[str, Any]:
        # For now, return payload; later integrate boto3 SNS
        payload = {
            "PhoneNumber": message.to,
            "Message": message.body_text,
            "Region": settings.aws_region,
        }
        return {"provider": "aws-sns", "dry_run": dry_run, "payload": payload}


def get_email_provider() -> EmailProvider:
    if settings.email_provider == "sendgrid":
        return SendGridEmailProvider()
    if settings.email_provider == "ses":
        # Placeholder: reuse SendGrid structure for now
        return SendGridEmailProvider()
    return MockEmailProvider()


def get_sms_provider() -> SMSProvider:
    if settings.sms_provider == "sns":
        return SNSSMSProvider()
    return MockSMSProvider()
