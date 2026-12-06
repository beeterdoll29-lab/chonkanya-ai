"""Import teacher-provided originals as drafts, without modifying or approving them."""
import base64
from pathlib import Path
import app

app.initialize()
source=app.ROOT.parent.parent
for name in ['CHONKANYA_AI_2570_LINE.csv','เรื่องแจ้งผู้ปกครองนักเรียน ม.3 ภาคเรียนที.pdf']:
    path=source/name
    if path.exists():
        try:
            result=app.upload({'name':name,'year':2570,'category':'ทั่วไป',
                               'file':base64.b64encode(path.read_bytes()).decode()})
            print(f"Imported draft: {name} ({len(result['units'])} units)")
        except app.Problem as error:
            if error.status!=409:
                raise
