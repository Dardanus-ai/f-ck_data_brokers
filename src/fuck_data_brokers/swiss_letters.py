"""Swiss requests to private controllers. Rendering has no side effects."""
import re

_FRAME = {
    'de': ('Sehr geehrte Damen und Herren',
           'Verwenden Sie diese Angaben ausschliesslich zur Bearbeitung meines Gesuchs. '
           'Bitte antworten Sie mir schriftlich.', 'Freundliche Grüsse'),
    'fr': ('Madame, Monsieur,',
           'Veuillez utiliser ces informations uniquement pour traiter ma demande. '
           'Merci de me répondre par écrit.', 'Meilleures salutations,'),
    'it': ('Gentili signore e signori,',
           'Vi prego di usare questi dati esclusivamente per trattare la mia richiesta '
           'e di rispondermi per iscritto.', 'Cordiali saluti,'),
}

_REQUESTS = {
    'access': {
        'de': ('Auskunftsgesuch gemäss Art. 25 DSG',
               'Bitte teilen Sie mir gemäss Art. 25 des Schweizer Datenschutzgesetzes mit, ob Sie '
               'Personendaten über mich bearbeiten. Falls ja, senden Sie mir bitte diese Daten '
               'und informieren Sie mich über deren Herkunft, die Zwecke der Bearbeitung, '
               'die Empfänger und die Aufbewahrungsdauer.'),
        'fr': ('Demande d’accès selon l’art. 25 LPD',
               'Conformément à l’art. 25 de la loi suisse sur la protection des données, '
               'veuillez m’indiquer si vous traitez des données personnelles me concernant. '
               'Dans l’affirmative, veuillez me communiquer ces données, leur origine, '
               'les finalités du traitement, les destinataires et la durée de conservation.'),
        'it': ('Richiesta di accesso ai sensi dell’art. 25 LPD',
               'Ai sensi dell’art. 25 della legge svizzera sulla protezione dei dati, '
               'vi chiedo di indicarmi se trattate dati personali che mi riguardano. '
               'In caso affermativo, vi chiedo di comunicarmi tali dati, la loro origine, '
               'le finalità del trattamento, i destinatari e la durata di conservazione.'),
    },
}


def _line(value):
    if not isinstance(value, str) or not value.strip() or not value.isprintable():
        raise ValueError('Expected a nonempty single line of text.')
    return value.strip()


def render(name, email, broker, language, kind='access'):
    """Return a subject and plain text body for one named organisation."""
    if language not in _FRAME or kind not in _REQUESTS:
        raise ValueError('Unsupported Swiss language or request type.')
    name, email, broker = map(_line, (name, email, broker))
    if not re.fullmatch(r'[^@,;<>\s]+@[^@,;<>\s]+\.[^@,;<>\s]+', email):
        raise ValueError('Supply one email address.')
    greeting, note, closing = _FRAME[language]
    subject, request = _REQUESTS[kind][language]
    return subject, f'{broker}\n\n{greeting}\n\n{request}\n\n{note}\n\n{closing}\n{name}\n{email}\n'
