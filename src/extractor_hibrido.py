import re
import json
import csv
import pdfplumber
import openai
from pathlib import Path
from typing import List, Dict
from dotenv import load_dotenv
import os

load_dotenv()
openai.api_key = os.getenv("OPENAI_API_KEY")


class ExtractorHibrido:
    def __init__(self, pdf_path: str):
        self.pdf_path = Path(pdf_path)
        self.tesis_lista = []
    
    def limpiar_texto(self, texto: str) -> str:
        """Elimina caracteres basura del PDF"""
        texto = re.sub(r'[]', '', texto)
        return texto
    
    def extraer_con_pdfplumber(self, texto_tesis: str) -> Dict:
        """Extrae campos que PDFplumber maneja bien (sin IA)"""
        
        def buscar(patron, grupo=1):
            match = re.search(patron, texto_tesis, re.IGNORECASE)
            return match.group(grupo).strip() if match else ""
        
        def extraer_materias():
            match = re.search(r'Materia\(s\):\s*([^\n]+)', texto_tesis)
            if match:
                raw = match.group(1)
                raw = re.sub(r'\s+Fuente.*', '', raw)
                return [m.strip() for m in raw.split(',') if m.strip()]
            return []
        
        def extraer_seccion(inicio: str, fin: str) -> str:
            start = re.search(inicio, texto_tesis, re.IGNORECASE)
            if not start:
                return ""
            end = re.search(fin, texto_tesis[start.end():], re.IGNORECASE)
            if end:
                contenido = texto_tesis[start.end():start.end() + end.start()]
            else:
                contenido = texto_tesis[start.end():]
            contenido = re.sub(r'\n{3,}', '\n\n', contenido)
            contenido = re.sub(r'Pág\.\s+\d+.*$', '', contenido, flags=re.MULTILINE)
            return contenido.strip()
        
        return {
            'registro_digital': buscar(r'Registro digital:\s*(\d+)'),
            'tipo': buscar(r'Tipo:\s*(Jurisprudencia|Aislada)'),
            'materias': extraer_materias(),
            'fecha_publicacion': self._extraer_fecha(texto_tesis),
            'epoca': buscar(r'(Undécima|Décima|Novena|Duodécima)\s+Época'),
            'expediente': self._extraer_expediente(texto_tesis),
            'hechos': extraer_seccion('Hechos:', 'Criterio jurídico:'),
            'criterio_juridico': extraer_seccion('Criterio jurídico:', 'Justificación:'),
            'justificacion': extraer_seccion('Justificación:', r'Nota:|Esta tesis se publicó|Pág\.'),

            # Estos los llenará IA
            'instancia': '',
            'rubro': '',
            'resumen_ia': '',
        }
    
    def _extraer_fecha(self, texto: str) -> str:
        """Extrae fecha limpia: '2 de enero de 2026'"""
        match = re.search(r'publicó el\s*([^\n.]+)', texto, re.IGNORECASE)
        if match:
            fecha_raw = match.group(1).strip()
            fecha_limpia = re.sub(r'^(lunes|martes|miércoles|jueves|viernes|sábado|domingo)\s+', '', fecha_raw)
            fecha_limpia = re.sub(r'\s+a las\s+\d{2}:\d{2}\s+horas.*$', '', fecha_limpia)
            return fecha_limpia
        return ""
    
    def _extraer_expediente(self, texto: str) -> str:
        """Extrae expediente: 'Amparo en revisión 249/2024'"""
        patrones = [
            r'(Amparo (?:en revisión|directo)\s+\d+/\d{4})',
            r'(Contradicción de (?:tesis|criterios)\s+\d+/\d{4})',
            r'(Recurso de reclamación\s+\d+/\d{4})',
        ]
        for patron in patrones:
            match = re.search(patron, texto, re.IGNORECASE)
            if match:
                return match.group(1)
        return ""
    
    def extraer_con_ia(self, texto_tesis: str) -> Dict:
        """Extrae campos difíciles con OpenAI"""
        
        prompt = f"""
        Analiza esta tesis judicial de la SCJN y extrae:

        1. INSTANCIA: ¿Es "Tribunal Colegiado de Circuito", "Pleno Regional" o "SCJN"?
        2. RUBRO: El título completo en MAYÚSCULAS
        3. RESUMEN: Explica de qué trata (directo, sin introducciones, máximo 120 palabras)

        Texto:
        {texto_tesis[:2500]}

        Responde SOLO con JSON:
        {{"instancia": "", "rubro": "", "resumen": ""}}
        """
        
        try:
            response = openai.chat.completions.create(
                model="gpt-3.5-turbo",
                messages=[
                    {"role": "system", "content": "Eres un abogado experto en jurisprudencia. Respondes SOLO con JSON válido."},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.2
            )
            resultado = response.choices[0].message.content
            resultado = resultado.replace('```json', '').replace('```', '')
            return json.loads(resultado)
        except Exception as e:
            print(f"   Error IA: {e}")
            return {'instancia': '', 'rubro': '', 'resumen': ''}
    
    def procesar_todo(self) -> List[Dict]:
        """Procesa todas las tesis del PDF"""
        
        print(f"\n📄 Leyendo: {self.pdf_path.name}")
        
        # Extraer texto completo del PDF
        texto_completo = ""
        with pdfplumber.open(self.pdf_path) as pdf:
            for i, pagina in enumerate(pdf.pages, 1):
                texto = pagina.extract_text()
                if texto:
                    texto_completo += self.limpiar_texto(texto) + "\n"
                print(f"   Página {i}/{len(pdf.pages)}", end="\r")
        
        print("\n")
        
        # Dividir en tesis individuales
        tesis_raw = re.split(r'\nTesis\s*\n', texto_completo)
        
        for i, raw in enumerate(tesis_raw[1:], 1):
            print(f"📍 Procesando tesis {i}...")
            
            # Paso 1: PDFplumber (campos fáciles)
            tesis = self.extraer_con_pdfplumber(raw)
            tesis['indice'] = i
            
            if not tesis['registro_digital']:
                print(f"   ⚠️ Sin registro digital, omitiendo")
                continue
            
            # Paso 2: IA (campos difíciles)
            ia_data = self.extraer_con_ia(raw)
            tesis['instancia'] = ia_data.get('instancia', '')
            tesis['rubro'] = ia_data.get('rubro', '')
            tesis['resumen_ia'] = ia_data.get('resumen', '')
            
            self.tesis_lista.append(tesis)
            print(f"   ✅ {tesis['registro_digital']} - {tesis['tipo']} - {tesis['instancia']}")
        
        return self.tesis_lista
    
    def guardar_csv(self, ruta: str):
        if not self.tesis_lista:
            print("No hay datos para guardar")
            return
        
        campos = ['indice', 'registro_digital', 'tipo', 'materias', 'expediente',
                  'fecha_publicacion', 'epoca', 'instancia', 'rubro', 'resumen_ia',
                  'hechos', 'criterio_juridico', 'justificacion']
        
        with open(ruta, 'w', encoding='utf-8-sig', newline='') as f:
            writer = csv.DictWriter(f, fieldnames=campos)
            writer.writeheader()
            for row in self.tesis_lista:
                row_copy = row.copy()
                if isinstance(row_copy.get('materias'), list):
                    row_copy['materias'] = '|'.join(row_copy['materias'])
                for campo in ['rubro', 'resumen_ia', 'hechos', 'criterio_juridico', 'justificacion']:
                    if row_copy.get(campo):
                        row_copy[campo] = row_copy[campo].replace('\n', ' ').replace('\r', ' ')
                writer.writerow(row_copy)
        
        print(f"\n📊 CSV guardado: {ruta}")
    
    def guardar_json(self, ruta: str):
        with open(ruta, 'w', encoding='utf-8') as f:
            json.dump(self.tesis_lista, f, ensure_ascii=False, indent=2)
        print(f"💾 JSON guardado: {ruta}")