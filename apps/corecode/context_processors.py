from .models import AcademicSession, AcademicTerm, SiteConfig


def site_defaults(request):
    """
    Adds current session, term, and site configs to template context.
    Safe: returns None if no session/term exists.
    """
    current_session = AcademicSession.objects.filter(current=True).first()
    current_term = AcademicTerm.objects.filter(current=True).first()
    configs = {conf.key: conf.value for conf in SiteConfig.objects.all()}

    context = {
        "current_session": current_session.name if current_session else "N/A",
        "current_term": current_term.name if current_term else "N/A",
    }
    context.update(configs)
    return context
