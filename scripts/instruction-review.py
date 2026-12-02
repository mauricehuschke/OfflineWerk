#!/usr/bin/env python3
"""Sign a reviewed clinical pack with an independently enrolled encrypted key.

This utility proves key use, not professional qualifications or actual review.
It never creates or enrolls a trust key and never installs a clinical pack.
"""
import argparse
import base64
from datetime import datetime,timezone
import getpass
import hashlib
import os
from pathlib import Path
import stat
import sys
import time

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from offlinewerk.components import canonical
from offlinewerk.errors import OfflineError
from offlinewerk.instructions import MAX_PACK,REVIEW_ROLES,_date,_decode,_read_file,validate_pack
from offlinewerk.storage import identifier


def sign_approval(pack_path,key_path,reviewer_id,role,expires_at,confirm_digest,passphrase,*,now=None):
    identifier(reviewer_id)
    if role not in REVIEW_ROLES: raise OfflineError('Choose an independent review role.','invalid_request')
    raw=_read_file(Path(pack_path).absolute(),MAX_PACK)
    digest=hashlib.sha256(raw).hexdigest()
    if confirm_digest!=digest: raise OfflineError('The confirmed digest differs from the reviewed file.','review_changed')
    pack=validate_pack(_decode(raw))
    if pack['safety_class']!='clinical': raise OfflineError('This utility signs clinical approval statements only.','invalid_request')
    current=int(time.time() if now is None else now)
    if type(expires_at) is not int or not current<expires_at<=min(current+366*86400,_date(pack['review']['review_due'])):
        raise OfflineError('Choose an expiry within 366 days and no later than the pack review date.','invalid_request')
    path=Path(key_path).absolute()
    if path!=path.resolve(): raise OfflineError('Private key paths may not contain links.','unsafe_path')
    info=path.stat()
    if info.st_uid!=os.getuid() or info.st_mode&0o077 or not stat.S_ISREG(info.st_mode) or info.st_nlink!=1:
        raise OfflineError('Use a private key file owned by you and readable only by you.','unsafe_permissions')
    if not isinstance(passphrase,bytes) or not passphrase: raise OfflineError('An encrypted private-key passphrase is required.','authorization_required')
    try:
        private=serialization.load_pem_private_key(_read_file(path,65536),password=passphrase)
    except (TypeError,ValueError) as exc: raise OfflineError('The encrypted review key could not be unlocked.','authorization_required') from exc
    if not isinstance(private,Ed25519PrivateKey): raise OfflineError('An Ed25519 review key is required.','invalid_request')
    public=private.public_key().public_bytes(serialization.Encoding.Raw,serialization.PublicFormat.Raw)
    signed={'schema_version':1,'domain':'offlinewerk.clinical-approval.v1','component_id':pack['id'],'version':pack['version'],
            'pack_sha256':digest,'languages':['de','en'],'modes':sorted({lesson['mode'] for lesson in pack['lessons']}),
            'role':role,'reviewer_id':reviewer_id,'issued_at':current,'expires_at':expires_at,'license':pack['license']['spdx']}
    return {'signed':signed,'key_id':hashlib.sha256(public).hexdigest(),'signature':base64.b64encode(private.sign(canonical(signed))).decode()}


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--pack',type=Path,required=True)
    parser.add_argument('--key',type=Path,required=True,help='Your encrypted Ed25519 PEM file; never the key bytes.')
    parser.add_argument('--reviewer-id',required=True)
    parser.add_argument('--role',choices=sorted(REVIEW_ROLES),required=True)
    parser.add_argument('--valid-until',required=True,help='Expiry at 00:00 UTC on YYYY-MM-DD.')
    parser.add_argument('--confirm-digest',required=True,help='Exact SHA-256 of the file you independently reviewed.')
    parser.add_argument('--output',type=Path,required=True,help='New statement file; existing files are not replaced.')
    args=parser.parse_args(argv)
    try:
        if not sys.stdin.isatty():
            raise OfflineError('Run approval signing from a private interactive terminal.','authorization_required')
        expiry=int(datetime.strptime(args.valid_until,'%Y-%m-%d').replace(tzinfo=timezone.utc).timestamp())
        print(f'Review role: {args.role}; reviewer: {args.reviewer_id}; confirmed pack SHA-256: {args.confirm_digest}')
        password=getpass.getpass('Encrypted review-key passphrase: ').encode()
        statement=sign_approval(args.pack,args.key,args.reviewer_id,args.role,expiry,args.confirm_digest,password)
        descriptor=os.open(args.output,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
        with os.fdopen(descriptor,'wb') as output:
            output.write(canonical(statement)+b'\n');output.flush();os.fsync(output.fileno())
        print(f'Saved independent {args.role} statement: {args.output}')
        return 0
    except (OfflineError,OSError,ValueError) as exc:
        print(str(exc),file=sys.stderr)
        return 1


if __name__=='__main__':raise SystemExit(main())
