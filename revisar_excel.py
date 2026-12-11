"""Revisión de estructura XLSX sin modificar ni importar el archivo original."""
import argparse
import json
import posixpath
import re
import xml.etree.ElementTree as ET
import zipfile

NS={'s':'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}


def read_xlsx(path):
    with zipfile.ZipFile(path) as archive:
        if sum(info.file_size for info in archive.infolist())>50_000_000:
            raise ValueError('El Excel supera el límite de revisión de 50 MB descomprimidos.')
        strings=[]
        if 'xl/sharedStrings.xml' in archive.namelist():
            strings=[''.join(item.itertext()) for item in ET.fromstring(archive.read('xl/sharedStrings.xml'))]
        rels={item.attrib['Id']:item.attrib['Target'] for item in ET.fromstring(archive.read('xl/_rels/workbook.xml.rels'))}
        book=ET.fromstring(archive.read('xl/workbook.xml'))
        sheets={}
        for item in book.find('s:sheets',NS):
            target=rels[item.attrib['{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id']]
            target=target.lstrip('/') if target.startswith('/') else posixpath.normpath('xl/'+target)
            rows={}
            for cell in ET.fromstring(archive.read(target)).findall('.//s:sheetData/s:row/s:c',NS):
                match=re.fullmatch(r'([A-Z]+)([0-9]+)',cell.attrib['r'])
                col,row=match.group(1),int(match.group(2))
                kind=cell.attrib.get('t','n')
                value=cell.find('s:v',NS)
                value=value.text if value is not None else None
                if kind=='s' and value is not None:
                    value=strings[int(value)]
                elif kind=='inlineStr':
                    inline=cell.find('s:is',NS)
                    value=''.join(inline.itertext()) if inline is not None else None
                rows.setdefault(row,{})[col]={'value':value,'formula':cell.find('s:f',NS) is not None}
            sheets[item.attrib['name']]=rows
        return sheets


def review(path):
    sheets=read_xlsx(path)
    if not all(name in sheets for name in ('TABLERO','CONTROL')):
        raise ValueError('No se encontraron las hojas TABLERO y CONTROL.')
    result={'posiciones_numeradas':0,'filas_con_direccion':0,'cantidades_sin_confirmar':0,
            'cantidades_ambiguas':[],'filas_con_varios_juegos':[],
            'filas_control_con_nombre':0,'control_sin_numero':0,
            'control_direccion_con_formula':0,'advertencia':'Revisión solamente. No importa, modifica ni determina préstamos pendientes.'}
    for index,row in sheets['TABLERO'].items():
        if index<4:
            continue
        value=lambda col:row.get(col,{}).get('value')
        if value('B') is not None:
            result['posiciones_numeradas']+=1
        if not str(value('C') or '').strip():
            continue
        result['filas_con_direccion']+=1
        qty=str(value('D') or '').strip()
        if not qty:
            result['cantidades_sin_confirmar']+=1
        elif re.fullmatch(r'[1-9]\d*(?:\.0+)?',qty):
            pass
        elif re.fullmatch(r'[1-9]\d*\s+juegos?',qty,re.I):
            result['filas_con_varios_juegos'].append({'fila':index,'cantidad_original':qty,'revisar_piezas_de_cada_juego':True})
        else:
            result['cantidades_ambiguas'].append({'fila':index,'cantidad_original':qty})
    for index,row in sheets['CONTROL'].items():
        if index<4:
            continue
        if str(row.get('E',{}).get('value') or '').strip():
            result['filas_control_con_nombre']+=1
            if not row.get('C',{}).get('value'):
                result['control_sin_numero']+=1
        if row.get('D',{}).get('formula'):
            result['control_direccion_con_formula']+=1
    return result


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archivo',help='Ruta a la planilla XLSX')
    args=parser.parse_args()
    print(json.dumps(review(args.archivo),ensure_ascii=False,indent=2))
