import json
import os
import re
from pathlib import Path
import requests
from dotenv import load_dotenv

load_dotenv()

SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_KEY = os.getenv("SUPABASE_KEY")

def normalizar_fecha(fecha_texto):
    if not fecha_texto:
        return None
    meses = {'enero': '01', 'febrero': '02', 'marzo': '03', 'abril': '04',
             'mayo': '05', 'junio': '06', 'julio': '07', 'agosto': '08',
             'septiembre': '09', 'octubre': '10', 'noviembre': '11', 'diciembre': '12'}
    patron = r'(\d+)\s+de\s+(\w+)\s+de\s+(\d{4})'
    match = re.search(patron, fecha_texto.lower())
    if match:
        dia = match.group(1).zfill(2)
        mes = meses.get(match.group(2), '01')
        año = match.group(3)
        return f"{año}-{mes}-{dia}"
    return None

# Buscar JSON más reciente
archivos_json = sorted(Path("output").glob("tesis_*.json"), key=lambda x: x.stat().st_mtime, reverse=True)
if not archivos_json:
    print("❌ No hay archivos JSON en output/")
    exit()

json_path = archivos_json[0]
print(f"📄 Usando: {json_path.name}")

with open(json_path, 'r', encoding='utf-8') as f:
    datos = json.load(f)

print(f"\n📤 Subiendo {len(datos)} tesis a Supabase...\n")

headers = {
    "apikey": SUPABASE_KEY,
    "Authorization": f"Bearer {SUPABASE_KEY}",
    "Content-Type": "application/json"
}

subidas = 0
duplicados = 0
errores = 0

for i, tesis in enumerate(datos, 1):
    registro = tesis.get('registro_digital', '')
    print(f"   {i}/{len(datos)}: {registro} - {tesis.get('tipo', '?')}")

    materias = tesis.get('materias', [])
    materias_texto = '|'.join(materias) if isinstance(materias, list) else str(materias)

    datos_tesis = {
    
        "registro_digital": int(registro) if registro else None,
        "tipo": tesis.get('tipo', ''),
        "rubro": tesis.get('rubro', '')[:5000],
        "epoca": tesis.get('epoca', ''),
        "instancia": tesis.get('instancia', ''),
        "fecha_publicacion": tesis.get('fecha_publicacion', ''),
        "fecha_normalizada": normalizar_fecha(tesis.get('fecha_publicacion', '')),
        "materias": materias_texto,
        "hechos": tesis.get('hechos', '')[:10000],
        "criterio_juridico": tesis.get('criterio_juridico', '')[:10000],
        "justificacion": tesis.get('justificacion', '')[:10000],
        "resumen_ia": tesis.get('resumen_ia', '')[:5000],
    }

    # Verificar duplicado
    url_check = f"{SUPABASE_URL}/rest/v1/jurisprudencias_xii_final?registro_digital=eq.{datos_tesis['registro_digital']}"
    if requests.get(url_check, headers=headers).json():
        print(f"      ⏭️ Duplicado")
        duplicados += 1
        continue

    # Insertar
    response = requests.post(f"{SUPABASE_URL}/rest/v1/jurisprudencias_xii_final", headers=headers, json=datos_tesis)
    if response.status_code == 201:
        subidas += 1
        print(f"      ✅ Subida exitosa")
    else:
        errores += 1
        print(f"      ❌ Error: {response.status_code}")

print(f"\n✅ Subidas: {subidas} | Duplicados: {duplicados} | Errores: {errores}")