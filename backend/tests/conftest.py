import os

# Aislar los tests del .env real del desarrollador: siempre simulado y sin SMTP.
os.environ['DRY_RUN'] = 'true'
os.environ['SMTP_USER'] = ''
os.environ['TEST_RECIPIENT'] = ''
