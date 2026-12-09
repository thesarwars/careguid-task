import logging

from celery import shared_task
from django.utils import timezone

from .choices import CrossVerificationStatus
from .django_rest.helpers.cross_verify import run_cross_verification
from .models import CrossVerification

logger = logging.getLogger(__name__)


@shared_task(name="validationio.tasks.cross_verify")
def cross_verify(verification_id: int) -> None:
    verification = CrossVerification.objects.filter(pk=verification_id).first()
    if verification is None:
        return
    CrossVerification.objects.filter(pk=verification_id).update(status=CrossVerificationStatus.RUNNING)
    try:
        run_cross_verification(verification)
    except Exception as exc:
        logger.exception("cross verification %s failed", verification_id)
        CrossVerification.objects.filter(pk=verification_id).update(
            status=CrossVerificationStatus.FAILED, error_message=str(exc)[:500], completed_at=timezone.now()
        )
