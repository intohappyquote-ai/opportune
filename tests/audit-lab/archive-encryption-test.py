#!/usr/bin/env python3
"""Synthetic authenticated encryption experiment; no production keys or storage."""
from dataclasses import dataclass, replace
from pathlib import Path
import os
import runpy

from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.exceptions import InvalidTag

retention=runpy.run_path(str(Path(__file__).with_name('retention-review-test.py')))
archive=retention['archive']

@dataclass(frozen=True)
class FixtureContext:
    generation: int
    key_id: str
    expected: object

def aad(ctx):
    if type(ctx.generation) is not int or ctx.generation<1 or not ctx.key_id:
        raise ValueError('invalid fixture context')
    return archive['canonical']({
        'format':'opportune-synthetic-aesgcm-v1',
        'dataset':'synthetic-audit-only',
        'generation':ctx.generation,
        'key_id':ctx.key_id,
        'checkpoint':ctx.expected.digest,
        'count':ctx.expected.row_count,
        'last_seq':ctx.expected.last_seq
    })

def cipher(key):
    if not isinstance(key,bytes) or len(key)!=32:
        raise ValueError('AES-256 key required')
    return AESGCM(key)

def seal(data, key, ctx):
    archive['verify'](data,ctx.expected)
    nonce=os.urandom(12)
    # In production, nonce uniqueness per key, usage limits and key custody need
    # their own verified controls. The fixture uses ephemeral keys only.
    return nonce+cipher(key).encrypt(nonce,data,aad(ctx))

def unseal(blob, key, ctx):
    if not isinstance(blob,bytes) or len(blob)<28:
        raise ValueError('invalid encrypted archive')
    try:
        plain=cipher(key).decrypt(blob[:12],blob[12:],aad(ctx))
    except InvalidTag:
        raise ValueError('archive authentication failed') from None
    archive['verify'](plain,ctx.expected)
    return plain

def main():
    data,anchor=retention['fixture']()
    key=AESGCM.generate_key(bit_length=256)
    ctx=FixtureContext(1,'fixture-key-a',anchor)
    encrypted=seal(data,key,ctx)
    assert unseal(encrypted,key,ctx)==data
    assert data not in encrypted
    assert b'fixture_admin_a' not in encrypted
    print('PASS: encrypted archive round trip and fixture plaintext absent')
    different=seal(data,key,ctx)
    assert different[:12]!=encrypted[:12]
    assert unseal(different,key,ctx)==data
    print('PASS: repeated fixture encryption uses fresh nonces')
    wrong_key=AESGCM.generate_key(bit_length=256)
    archive['rejected'](lambda:unseal(encrypted,wrong_key,ctx))
    archive['rejected'](lambda:unseal(encrypted,key,replace(ctx,key_id='fixture-key-b')))
    archive['rejected'](lambda:unseal(encrypted,key,replace(ctx,generation=2)))
    print('PASS: wrong key, key identifier and generation blocked')
    for index in (0,12,len(encrypted)-1):
        altered=bytearray(encrypted)
        altered[index]^=1
        archive['rejected'](lambda:unseal(bytes(altered),key,ctx))
    archive['rejected'](lambda:unseal(encrypted[:-1],key,ctx))
    archive['rejected'](lambda:unseal(encrypted+b'x',key,ctx))
    print('PASS: nonce, ciphertext and tag tampering and truncation blocked')
    # Valid AEAD alone does not prove the plaintext matches trusted history.
    import json
    obj=json.loads(data)
    obj['rows']=obj['rows'][:-1]
    older=archive['canonical'](obj)
    nonce=os.urandom(12)
    mismatch=nonce+cipher(key).encrypt(nonce,older,aad(ctx))
    archive['rejected'](lambda:unseal(mismatch,key,ctx))
    archive['rejected'](lambda:seal(older,key,ctx))
    print('PASS: valid encryption with wrong trusted checkpoint rejected')
    rotated=replace(ctx,generation=2,key_id='fixture-key-b')
    replacement=seal(unseal(encrypted,key,ctx),wrong_key,rotated)
    assert unseal(replacement,wrong_key,rotated)==data
    archive['rejected'](lambda:unseal(replacement,key,rotated))
    archive['rejected'](lambda:unseal(encrypted,wrong_key,rotated))
    print('PASS: synthetic key rotation and stale archive rejection')
    print('LIMIT: ephemeral keys only; no production key custody, independent authority, durable storage, actual deletion or restore activation.')

if __name__=='__main__':
    main()
