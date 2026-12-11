"""Validación local de formato y dígitos; no consulta registros de identidad."""
import re
import unicodedata

DOCUMENT_LABELS={'UY_CI':'Cédula uruguaya','BR_CPF':'CPF / CIN de Brasil','BR_RG':'RG de Brasil',
                 'PASSPORT':'Pasaporte','OTHER':'Otro documento','LEGACY':'Documento'}
DDD={11,12,13,14,15,16,17,18,19,21,22,24,27,28,31,32,33,34,35,37,38,41,42,43,44,45,46,47,48,49,
     51,53,54,55,61,62,63,64,65,66,67,68,69,71,73,74,75,77,79,81,82,83,84,85,86,87,88,89,91,92,93,94,95,96,97,98,99}


def login_key(value):
    return ' '.join(unicodedata.normalize('NFKC',value).split()).casefold()


def numeric(value, message):
    if not re.fullmatch(r'[0-9.\-\s]+',value):
        raise ValueError(message)
    return re.sub(r'[^0-9]','',value)


def validate_document(kind, value):
    value=value.strip().upper()
    if kind=='UY_CI':
        digits=numeric(value,'La cédula lleva solo números, puntos y guion.')
        if len(digits) not in (7,8):
            raise ValueError('Revisá la cédula. Ejemplo: 1.234.567-2.')
        digits=digits.zfill(8)
        checksum=(-sum(int(d)*w for d,w in zip(digits[:7],[2,9,8,7,6,3,4])))%10
        if int(digits)==0 or checksum!=int(digits[-1]):
            raise ValueError('La cédula no coincide con su dígito final. Revisá el número.')
        return f'{digits[0]}.{digits[1:4]}.{digits[4:7]}-{digits[7]}'
    if kind=='BR_CPF':
        digits=numeric(value,'El CPF lleva solo números, puntos y guion.')
        if len(digits)!=11 or len(set(digits))==1:
            raise ValueError('El CPF debe tener 11 números válidos.')
        for end in (9,10):
            remainder=sum(int(d)*w for d,w in zip(digits[:end],range(end+1,1,-1)))%11
            check=0 if remainder<2 else 11-remainder
            if int(digits[end])!=check:
                raise ValueError('El CPF no coincide con sus dígitos finales. Revisá el número.')
        return f'{digits[:3]}.{digits[3:6]}.{digits[6:9]}-{digits[9:]}'
    if kind=='BR_RG':
        clean=re.sub(r'[.\-\s]','',value)
        if not re.fullmatch(r'[0-9]{5,13}[0-9X]?',clean):
            raise ValueError('Revisá el RG: usá los números del documento y X si corresponde.')
        return clean
    if kind=='PASSPORT':
        clean=re.sub(r'[\s-]','',value)
        if not re.fullmatch(r'[A-Z0-9]{5,20}',clean) or not re.search(r'[0-9]',clean):
            raise ValueError('Revisá el pasaporte: entre 5 y 20 letras o números, con al menos un número.')
        return clean
    if kind=='OTHER':
        if not re.fullmatch(r'[A-Z0-9][A-Z0-9 ./-]{1,29}',value) or not re.search(r'[0-9]',value):
            raise ValueError('Revisá el documento: entre 2 y 30 caracteres, con letras y números.')
        return value
    raise ValueError('Elegí el tipo de documento.')


def validate_phone(country,value):
    value=value.strip()
    if not re.fullmatch(r'\+?[0-9() .-]+',value):
        raise ValueError('El teléfono lleva solo números. Revisá también el país.')
    digits=re.sub(r'[^0-9]','',value)
    if country=='UY':
        if digits.startswith('00598'):
            digits=digits[5:]
        elif digits.startswith('598') and len(digits)==11:
            digits=digits[3:]
        elif value.startswith('+'):
            raise ValueError('Ese prefijo no es de Uruguay. Cambiá el país del teléfono.')
        if len(digits)==9 and digits.startswith('09'):
            digits=digits[1:]
        if not re.fullmatch(r'[249][0-9]{7}',digits) or len(set(digits))==1:
            raise ValueError('Revisá el teléfono de Uruguay. Ejemplo: 099 123 456 o 4622 1234.')
        return f'+598 {digits[:2]} {digits[2:5]} {digits[5:]}' if digits[0]=='9' else f'+598 {digits[:4]} {digits[4:]}'
    if country=='BR':
        if digits.startswith('0055'):
            digits=digits[4:]
        elif digits.startswith('55') and len(digits) in (12,13):
            digits=digits[2:]
        elif value.startswith('+'):
            raise ValueError('Ese prefijo no es de Brasil. Cambiá el país del teléfono.')
        if len(digits) not in (10,11) or int(digits[:2]) not in DDD:
            raise ValueError('Agregá el DDD y el número de Brasil. Ejemplo: (55) 99999-1234.')
        local=digits[2:]
        if not ((len(local)==9 and local[0]=='9') or (len(local)==8 and local[0] in '2345')) or len(set(local))==1:
            raise ValueError('Revisá el número de Brasil: celular con 9 números o fijo con 8, más el DDD.')
        return f'+55 ({digits[:2]}) {local[:-4]}-{local[-4:]}'
    if country=='OTHER':
        if not value.startswith('+') or not re.fullmatch(r'[1-9][0-9]{7,14}',digits) or len(set(digits))==1:
            raise ValueError('Agregá + y el código del país. Ejemplo: +54 911 1234 5678.')
        return '+'+digits
    raise ValueError('Elegí el país del teléfono.')
