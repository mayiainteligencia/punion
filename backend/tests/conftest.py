import os

# Aislar los tests del .env real del desarrollador: siempre simulado, sin SMTP y sin auth por defecto.
os.environ['DRY_RUN'] = 'true'
os.environ['SMTP_USER'] = ''
os.environ['TEST_RECIPIENT'] = ''
os.environ['DISABLE_AUTH'] = 'true'
