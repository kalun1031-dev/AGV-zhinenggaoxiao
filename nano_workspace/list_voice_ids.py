from openpyxl import load_workbook
from pathlib import Path
p=next(x for x in Path(r'C:\Users\kalun\Desktop').glob('AGV*官方*.xlsx') if not x.name.startswith('~$'))
wb=load_workbook(p, data_only=True)
ws=wb.worksheets[0]
for r in range(2, ws.max_row+1):
    vals=[ws.cell(r,c).value for c in range(1,8)]
    send=str(vals[5] or '')
    if send.startswith('AA 55 00'):
        print(r, vals[1], send)
