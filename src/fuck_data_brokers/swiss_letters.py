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
    'suppression': {
        'de': ('Werbesperre gemäss Art. 30 DSG',
               'Gemäss Art. 30 Abs. 2 Bst. b des Schweizer DSG widerspreche ich der Nutzung '
               'und Weitergabe meiner Personendaten zu Werbezwecken. Bitte richten Sie eine '
               'dauerhafte Werbesperre ein. Speichern Sie dafür nur die nötigen Angaben. '
               'Bitte bestätigen Sie die Sperre.'),
        'fr': ('Opposition à la prospection selon l’art. 30 LPD',
               'Selon l’art. 30, al. 2, let. b de la LPD suisse, je m’oppose à l’utilisation '
               'et à la communication de mes données personnelles à des fins publicitaires. '
               'Veuillez inscrire durablement mes coordonnées sur votre liste d’opposition, '
               'en conservant uniquement les données nécessaires à cette fin. Merci de confirmer cette mesure.'),
        'it': ('Opposizione alla pubblicità ai sensi dell’art. 30 LPD',
               'Ai sensi dell’art. 30 cpv. 2 lett. b della LPD svizzera, mi oppongo all’uso '
               'e alla comunicazione dei miei dati personali a fini pubblicitari. '
               'Vi chiedo di confermare il blocco permanente della pubblicità e di conservare '
               'a tale scopo solo i dati necessari.'),
    },
    'deletion': {
        'de': ('Löschgesuch gemäss Art. 32 DSG',
               'Gestützt auf Art. 32 Abs. 2 Bst. c des Schweizer DSG bitte ich Sie, meine '
               'Personendaten zu löschen und mir die Löschung zu bestätigen. Falls Sie Daten '
               'behalten, teilen Sie mir bitte mit, welche Daten Sie aus welchem Grund und wie lange aufbewahren.'),
        'fr': ('Demande d’effacement selon l’art. 32 LPD',
               'En vertu de l’art. 32, al. 2, let. c de la LPD suisse, je vous prie d’effacer '
               'mes données personnelles et de me confirmer cet effacement. Si vous conservez '
               'certaines données, veuillez préciser lesquelles, pour quel motif et pour quelle durée.'),
        'it': ('Richiesta di cancellazione ai sensi dell’art. 32 LPD',
               'Ai sensi dell’art. 32 cpv. 2 lett. c della LPD svizzera, vi chiedo di cancellare '
               'i miei dati personali e di confermarmi la cancellazione. Se conservate alcuni dati, '
               'vi prego di specificare quali, per quale motivo e per quanto tempo.'),
    },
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
