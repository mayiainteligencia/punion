from io import BytesIO

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill


class XlsxWriter:
    def write(self, sheets: dict[str, tuple[list[str], list[list]]], active: str) -> bytes:
        wb = Workbook()
        wb.remove(wb.active)
        for name, (headers, rows) in sheets.items():
            ws = wb.create_sheet(name)
            ws.append(headers)
            for c in ws[1]:
                c.font, c.fill = Font(bold=True, color='FFFFFF'), PatternFill('solid', fgColor='0A1F44')
                c.alignment = Alignment(vertical='center')
            for r in rows:
                ws.append(r)
                for c in ws[ws.max_row]:
                    if isinstance(c.value, str): c.data_type = 's'  # texto SIEMPRE: «=…» de un correo no se ejecuta como fórmula
            ws.freeze_panes = 'A2'
            if rows: ws.auto_filter.ref = ws.dimensions
            for i, h in enumerate(headers, 1):
                ancho = max([len(h)] + [len(str(r[i - 1])) for r in rows])
                ws.column_dimensions[ws.cell(1, i).column_letter].width = min(ancho + 2, 60)
        wb.active = wb.sheetnames.index(active)
        out = BytesIO(); wb.save(out)
        return out.getvalue()
