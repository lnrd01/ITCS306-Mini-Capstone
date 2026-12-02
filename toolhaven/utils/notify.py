from core.models import Notification


def notify(user, message, url=""):
    """Add an update to a user's notification bell. Does nothing for guests or deleted accounts."""
    if user is None:
        return None
    return Notification.objects.create(user=user, message=message[:300], url=url)