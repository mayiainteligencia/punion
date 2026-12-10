from io import BytesIO

import pandas as pd

from app.domain.prospect import Prospect
from .profiler import to_prospect


class PandasApolloReader:
    def read(self, filename: str, data: bytes) -> list[Prospect]:
        name = filename.lower()
        if name.endswith(('.xlsx', '.xls')):
            df = pd.read_excel(BytesIO(data), dtype=str)
        elif name.endswith('.csv'):
            df = pd.read_csv(BytesIO(data), dtype=str, encoding='utf-8-sig')
        else:
            raise ValueError('Formato no soportado: usa .csv o .xlsx')
        return [to_prospect(r, filename) for r in df.fillna('').to_dict('records')]
