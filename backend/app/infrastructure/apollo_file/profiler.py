import re

from app.domain.prospect import Prospect, ProspectStatus

_TRUE = {'true', 'yes', 'si', 'sí', '1'}


def fix_mojibake(s: str) -> str:
    """'DiagnÃ³sticos' -> 'Diagnósticos'; si no es mojibake, queda igual."""
    try:
        return s.encode('latin1').decode('utf-8')
    except (UnicodeEncodeError, UnicodeDecodeError):
        return s


def _domain(url: str) -> str:
    return re.sub(r'^https?://(www\.)?|/.*$', '', url.lower())


def to_prospect(row: dict[str, str], source_file: str) -> Prospect:
    """Mapea por NOMBRE de columna (el XLSX trae columnas extra que los CSV no)."""
    g = lambda k: fix_mojibake(row.get(k, '').strip())  # noqa: E731
    email, email_status = g('Email').lower(), g('Email Status')
    secondary = g('Secondary Email').lower()
    if not email and secondary and g('Secondary Email Status') == 'Verified':
        email, email_status = secondary, 'Verified'

    reason = ''
    if not email:
        reason = 'sin_email'
    elif email_status != 'Verified':
        reason = 'email_no_verificado'
    elif g('Qualify Contact') == 'Disqualified':
        reason = 'descalificado'

    if reason:
        status = ProspectStatus.DESCARTADO
    elif g('Replied').lower() in _TRUE:
        status = ProspectStatus.RESPONDIO
    elif g('Email Bounced').lower() in _TRUE:
        status = ProspectStatus.REBOTADO
    elif g('Email Sent') and g('Email Sent').lower() not in ('false', '0'):
        status = ProspectStatus.ENVIADO
    else:
        status = ProspectStatus.NUEVO

    phones = [g(k).lstrip("'") for k in ('Mobile Phone', 'Work Direct Phone', 'Corporate Phone', 'Other Phone', 'Home Phone')]
    return Prospect(
        email=email or None, apollo_contact_id=g('Apollo Contact Id') or None,
        first_name=g('First Name'), last_name=g('Last Name'), title=g('Title'), company=g('Company Name'),
        company_domain=_domain(g('Website')), country=g('Country'), city=g('City'), industry=g('Industry'),
        seniority=g('Seniority'), department=g('Departments'), phone=next((p for p in phones if p), ''),
        linkedin_url=g('Person Linkedin Url'), list_name=g('Lists'), email_status_apollo=email_status,
        catch_all=g('Primary Email Catch-all Status') == 'Catch-all', secondary_email=secondary if secondary != email else '',
        status=status, discard_reason=reason, source_file=source_file,
    )
