import requests, base64
from PIL import Image
from io import BytesIO

img = Image.new('RGB', (52, 52), (123, 222, 64))
buf = BytesIO()
img.save(buf, format='PNG')
image_base64 = 'data:image/png;base64,' + base64.b64encode(buf.getvalue()).decode('ascii')

try:
    r = requests.post('http://127.0.0.1:8000/api/classify-medical-image', json={
        'image_base64': image_base64,
        'width': 52,
        'height': 52,
    })
    print('status', r.status_code)
    print(r.text)
except Exception as e:
    import traceback
    traceback.print_exc()
