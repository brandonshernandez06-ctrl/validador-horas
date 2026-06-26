import ssl
import os
# Este parche previene errores de bloqueo SSL al descargar el modelo de idioma en el servidor
ssl._create_default_https_context = ssl._create_unverified_context

import streamlit as st
import easyocr
import re
from PIL import Image
import numpy as np
import pandas as pd

st.set_page_config(page_title="Analizador de Certificados", page_icon="📋", layout="wide")
st.title("📋 Analizador de Tiempos y Operación (Día a Día)")
st.write("Sube la foto derecha del certificado para procesar la planilla columna por columna.")

@st.cache_resource
def cargar_lector():
    # Inicializa el lector de IA en español sin usar tarjeta gráfica dedicada (GPU)
    return easyocr.Reader(['es'], gpu=False)

reader = cargar_lector()

archivo_subido = st.file_uploader("Selecciona la foto del certificado", type=["jpg", "jpeg", "png"])

if archivo_subido is not None:
    imagen = Image.open(archivo_subido)
    st.image(imagen, caption="Certificado cargado", width=450)
    
    with st.spinner("Leyendo las filas de la planilla día a día..."):
        img_np = np.array(imagen)
        resultados = reader.readtext(img_np)
        
        # Agrupar las lecturas por su altura en la página (coordenada Y)
        filas_detectadas = {}
        for (caja, texto, probabilidad) in resultados:
            if probabilidad > 0.15:  # Filtro de confianza para capturar escritura manual
                # Calculamos el centro vertical del texto para saber en qué fila está
                y_centro = int((caja[0][1] + caja[2][1]) / 2)
                x_inicio = caja[0][0]
                
                # Agrupar con elementos que compartan la misma fila aproximada (margen de 20 píxeles)
                agrupado = False
                for y_base in filas_detectadas.keys():
                    if abs(y_centro - y_base) < 20:
                        filas_detectadas[y_base].append((x_inicio, texto))
                        agrupado = True
                        break
                if not agrupado:
                    filas_detectadas[y_centro] = [(x_inicio, texto)]
        
        datos_tabla = []
        patron_fecha = r'\b\d{1,2}[-/\s]\d{1,2}[-/\s]\d{2,4}\b'
        patron_hora = r'\b\d{1,2}:\d{2}\b'
        
        # Procesar fila por fila de arriba hacia abajo
        for y_base in sorted(filas_detectadas.keys()):
            # Ordenar los textos de izquierda a derecha de la fila actual
            elementos = sorted(filas_detectadas[y_base], key=lambda x: x[0])
            texto_fila = " ".join([e[1] for e in elementos])
            
            # Buscar si en esta línea hay una fecha válida
            detectar_fecha = re.search(patron_fecha, texto_fila)
            
            if detectar_fecha:
                fecha = detectar_fecha.group(0)
                # Buscar todas las horas de esa misma línea
                todas_horas = re.findall(patron_hora, texto_fila)
                
                # Necesitamos al menos 2 horas en la misma fila (Inicio y Fin)
                if len(todas_horas) >= 2:
                    # Basado en la estructura del certificado, las últimas dos horas corresponden a Inicio y Fin
                    h_inicio = todas_horas[-2]
                    h_final = todas_horas[-1]
                    
                    datos_tabla.append({
                        "Día / Fecha": fecha,
                        "Hora Inicio": h_inicio,
                        "Hora Final": h_final
                    })

        if datos_tabla:
            st.success("¡Planilla procesada con éxito!")
            df = pd.DataFrame(datos_tabla)
            
            # Formatear y limpiar registros repetidos idénticos de la tabla
            df = df.drop_duplicates().reset_index(drop=True)
            
            # Mostrar la tabla estilizada e interactiva en la pantalla
            st.dataframe(df, use_container_width=True)
        else:
            st.warning("No se logró estructurar el día a día. Intenta tomar la foto más de cerca a la sección de la tabla, bien iluminada y completamente recta.")
            
        with st.expander("🔍 Ver textos detectados sueltos"):
            st.write([r[1] for r in resultados if r[2] > 0.15])