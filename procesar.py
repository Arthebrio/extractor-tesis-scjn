"""
Script principal para procesar PDFs de la SCJN
Ejecutar: python procesar.py
"""

from extractor_hibrido import ExtractorHibrido
from pathlib import Path
import os

def main():
    print("=" * 60)
    print("🚀 EXTRACTOR DE TESIS SCJN - VERSIÓN COMPLETA")
    print("=" * 60)
    
    # Verificar API key
    if not os.getenv("OPENAI_API_KEY"):
        print("\n⚠️ ADVERTENCIA: No se encontró OPENAI_API_KEY en .env")
        print("   Los resúmenes con IA NO funcionarán")
        print("   Crea un archivo .env con: OPENAI_API_KEY=tu_key_aqui\n")
    
    # Crear carpetas necesarias
    Path("data").mkdir(exist_ok=True)
    Path("output").mkdir(exist_ok=True)
    
    # Buscar PDFs
    pdfs = list(Path("data").glob("*.pdf"))
    
    if not pdfs:
        print("\n❌ No hay archivos PDF en la carpeta 'data/'")
        print("\n📌 INSTRUCCIONES:")
        print("   1. Coloca tu PDF en la carpeta 'data/'")
        print("   2. Ejecuta nuevamente: python procesar.py")
        return
    
    # Mostrar PDFs encontrados
    print(f"\n📁 PDFs encontrados:")
    for i, pdf in enumerate(pdfs, 1):
        tamaño_mb = pdf.stat().st_size / (1024 * 1024)
        print(f"   {i}. {pdf.name} ({tamaño_mb:.2f} MB)")
    
    # Seleccionar el más reciente
    pdf_path = max(pdfs, key=lambda x: x.stat().st_mtime)
    print(f"\n📄 Procesando: {pdf_path.name}")
    
    # Crear extractor
    extractor = ExtractorHibrido(str(pdf_path))  # ✅ CORRECTO (con E mayúscula)
    
    # Procesar todas las tesis
    print("\n🔄 Extrayendo tesis...\n")
    tesis = extractor.procesar_todo()
    
    if not tesis:
        print("\n❌ No se extrajo ninguna tesis")
        print("\nPosibles causas:")
        print("   - El PDF no es del formato esperado")
        print("   - El PDF contiene solo imágenes (no texto)")
        print("   - El PDF está protegido o dañado")
        return
    
    # Guardar resultados
    print("\n💾 Guardando resultados...")
    
    # Generar nombre de archivo
    from datetime import datetime
    fecha = datetime.now().strftime("%Y%m%d_%H%M%S")
    
    archivo_csv = f"output/tesis_{fecha}.csv"
    archivo_json = f"output/tesis_{fecha}.json"
    
    extractor.guardar_csv(archivo_csv)
    extractor.guardar_json(archivo_json)
    
    # Estadísticas
    jurisprudencias = len([t for t in tesis if t.get('tipo') == 'Jurisprudencia'])
    aisladas = len([t for t in tesis if t.get('tipo') == 'Aislada'])
    
    print("\n" + "=" * 60)
    print("✅ PROCESO COMPLETADO EXITOSAMENTE")
    print("=" * 60)
    print(f"\n📊 Estadísticas:")
    print(f"   Total tesis: {len(tesis)}")
    print(f"   Jurisprudencias: {jurisprudencias}")
    print(f"   Aisladas: {aisladas}")
    
    if os.getenv("OPENAI_API_KEY"):
        print(f"\n💰 Costo estimado: ~${len(tesis) * 0.002:.2f} USD")
    
    print(f"\n📁 Archivos generados:")
    print(f"   CSV:  {archivo_csv}")
    print(f"   JSON: {archivo_json}")
    
    # Mostrar primeras tesis como preview
    print("\n📋 Preview de primeras 3 tesis:")
    for t in tesis[:3]:
        print(f"\n   [{t.get('indice')}] {t.get('registro_digital')}")
        print(f"       Tipo: {t.get('tipo')}")
        print(f"       Rubro: {t.get('rubro', 'No extraído')[:80]}...")
        if t.get('resumen_ia'):
            print(f"       Resumen IA: {t.get('resumen_ia')[:100]}...")

if __name__ == "__main__":
    main()