"""Manage one-time avatar invitations. Never pass secrets on the command line."""
import argparse
import datetime
import hashlib
import http.client
import json
from pathlib import Path
import re
import secrets
import sys

PRIVATE = Path.home() / 'AppData/Local/MuseGadget/AnimationSync'


def require(condition):
    if not condition:
        raise ValueError('Unexpected settings or server response')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['create', 'list', 'revoke', 'check'])
    parser.add_argument('id', nargs='?')
    args = parser.parse_args()
    if bool(args.id) != (args.action == 'revoke') or (args.id and not re.fullmatch('[0-9a-f]{20}', args.id)):
        parser.error('Only revoke needs a 20-character invitation ID.')
    host = (PRIVATE / 'host.txt').read_text().strip()
    require(re.fullmatch(r'muse-avatar-sync\.[a-z0-9-]{1,63}\.workers\.dev', host))
    admin = json.loads((PRIVATE / 'invites.local.json').read_text(encoding='utf-8-sig'))['ADMIN_KEY']
    require(re.fullmatch('[a-f0-9]{64}', admin))

    def api(path='', method='POST', key=admin, body=None, expected=204):
        connection = http.client.HTTPSConnection(host, timeout=25)
        try:
            connection.request(method, path if path.startswith('/v2/') else '/v1/invites'+path,
                               body, {'Authorization': 'Bearer '+key, 'Content-Type': 'text/plain'})
            result = connection.getresponse()
            if result.status != expected:
                raise SystemExit(f'Unexpected HTTP {result.status}. Check deployment and invitation status.')
            if result.status in (200, 201):
                return json.loads(result.read())
        finally:
            connection.close()

    if args.action == 'list':
        for row in api(method='GET', expected=200):
            expiry = datetime.datetime.fromtimestamp(row['expires']/1000, datetime.timezone.utc)
            state = ('revoked' if row['revoked'] else 'active' if row['activated'] else
                     'expired' if expiry < datetime.datetime.now(datetime.timezone.utc) else
                     'pending until '+expiry.strftime('%Y-%m-%d %H:%M UTC'))
            print(row['id'], state, row['requests'], 'requests', row['conversions'], 'conversions', row['bytes'], 'bytes today')
        return
    if args.action == 'revoke':
        api('/'+args.id+'/revoke')
        print('Revoked', args.id)
        return
    if args.action == 'create':
        import tkinter as tk
        root = tk.Tk()
        root.title('Muse • Private avatar invitation')
        root.withdraw()
    item = api(expected=201)
    ref, secret = item['id'], item['secret']
    require(re.fullmatch('[0-9a-f]{20}', ref) and re.fullmatch('[0-9a-f]{48}', secret))
    if args.action == 'create':
        tk.Label(root, text='Send privately to one friend. Redeem within seven days.', padx=18, pady=18).pack()
        entry = tk.Entry(root, width=66, show='•')
        entry.insert(0, 'M1.'+host.split('.')[1]+'.'+secret)
        entry.configure(state='readonly')
        entry.pack(padx=18)
        tk.Button(root, text='Reveal invitation', command=lambda: entry.configure(show='')).pack(pady=12)
        tk.Label(root, text='Revoke by ID  '+ref).pack(pady=10)
        print('Invitation ID', ref)
        root.deiconify()
        root.mainloop()
        return
    guest = secrets.token_hex(32)
    digest = hashlib.sha256(guest.encode()).hexdigest()
    path = '/v2/pack/'+secrets.token_hex(32)+'/1'
    try:
        api('/redeem', key=secret, body=digest)
        api('/redeem', key=secret, body=digest)
        api('/redeem', key=secret, body=secrets.token_hex(32), expected=403)
        api(path, 'GET', guest, expected=404)
        rows = api(method='GET', expected=200)
        require(any(r['id']==ref and r['requests']==1 and r['activated'] for r in rows))
    finally:
        api('/'+ref+'/revoke')
    api(path, 'GET', guest, expected=401)
    owner = json.loads((PRIVATE / 'worker.json').read_text(encoding='utf-8-sig'))['DEVICE_KEY']
    api(path, 'GET', owner, expected=404)
    print('Redemption, retry, replay rejection, guest lookup, revocation and owner access passed.')


if __name__ == '__main__':
    try:
        main()
    except Exception as error:
        sys.exit('Invitation operation failed ('+type(error).__name__+'). Check the protected settings and connection.')
