"""Run spec and pricing checks in a separate database."""
from uuid import uuid4
from unittest.mock import patch

from fastapi.testclient import TestClient

import app


def run(client):
    def post(*lines, **kwargs):
        return client.post('/api/orders', json={'items': list(lines), **kwargs})

    assert post({'dish_id': 1, 'qty': 1}).json()['total_cents'] == 1800
    egg = dict(name='卤蛋', cents=250)
    a = dict(id=2, qty=1, options=['少麻酱', '特辣', '多放葱花'],
             addons=[egg, dict(name='加面', cents=300)], note='卤蛋切半')
    b = dict(id=2, qty=1, options=['多麻酱', '免辣', '不要葱花'])
    order = post(a, b, order_note='一起上').json()
    assert order['total_cents'] == 2150 and order['note'] == '一起上'
    assert order['items'][0].items() >= a.items()
    assert order['items'][1].items() >= b.items()
    assert client.get('/api/receipt/' + order['token']).json()['items'] == order['items']
    assert client.get('/api/orders').json()['orders'][0]['items'] == order['items']
    assert post(dict(a, qty=3)).json()['total_cents'] == 4050
    assert post(a, dict(a, note='单放')).status_code == 201
    assert post(a, dict(a, options=a['options'][::-1])).status_code == 422
    for changes in [
        dict(addons=[dict(egg, cents=1)]), dict(addons=[egg, egg]),
        dict(addons=[dict(name='未知', cents=1)]), dict(options=['免辣', '特辣']),
        dict(options=['多炸酱']), dict(note='字'*41), dict(note='最正宗'),
        dict(id=9, options=[]), dict(id=5, options=[]),
    ]:
        assert post({**a, **changes}).status_code == 422, changes
    assert post(dict(id=9, qty=1, options=['少冰', '少糖'])).status_code == 201
    assert post(dict(id=5, qty=1, options=['切小块', '撒辣椒粉'])).status_code == 201


if __name__ == '__main__':
    db = app.ROOT / f'specs-{uuid4().hex}.sqlite3'
    try:
        with patch.object(app, 'DB', db), patch.object(app, 'PIN', ''), TestClient(app.app) as client:
            run(client)
    finally:
        for suffix in ('', '-shm', '-wal', '-journal'):
            db.with_name(db.name + suffix).unlink(missing_ok=True)
    print('Specs ALL PASS')
