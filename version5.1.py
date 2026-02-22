import cv2
import easyocr
import numpy as np
import re
import requests
import json
from datetime import datetime, timedelta

# Inicializar el lector EasyOCR
reader = easyocr.Reader(['en'], gpu=False)

# Configuración de la API
API_URL = "https://admin.estacionamiento.gcbprojects.site/api/v1/placa-camara/recibir"
ID_SEDE = 1
ID_PUERTA = 1

# Variables para control de placas detectadas
placas_enviadas = {}
TIEMPO_COOLDOWN = 30  # segundos antes de poder enviar la misma placa nuevamente

def enviar_placa_a_api(placa):
    """
    Envía la placa detectada a la API
    """
    try:
        payload = {
            "placa": placa,
            "id_sede": ID_SEDE,
            "id_puerta": ID_PUERTA
        }
        
        headers = {
            'Content-Type': 'application/json'
        }
        
        print(f"Enviando placa a API: {placa}")
        response = requests.post(API_URL, json=payload, headers=headers, timeout=5)
        
        if response.status_code == 200:
            print(f"✓ Placa {placa} enviada exitosamente")
            print(f"Respuesta: {response.text}")
            return True
        else:
            print(f"✗ Error al enviar placa. Status: {response.status_code}")
            print(f"Respuesta: {response.text}")
            return False
            
    except requests.exceptions.Timeout:
        print("✗ Timeout al conectar con la API")
        return False
    except requests.exceptions.ConnectionError:
        print("✗ Error de conexión con la API")
        return False
    except Exception as e:
        print(f"✗ Error inesperado: {str(e)}")
        return False

def puede_enviar_placa(placa):
    """
    Verifica si ha pasado suficiente tiempo desde el último envío de esta placa
    """
    ahora = datetime.now()
    
    if placa in placas_enviadas:
        tiempo_transcurrido = (ahora - placas_enviadas[placa]).total_seconds()
        if tiempo_transcurrido < TIEMPO_COOLDOWN:
            return False
    
    return True

def registrar_envio_placa(placa):
    """
    Registra el timestamp del envío de una placa
    """
    placas_enviadas[placa] = datetime.now()

def validar_formato_placa(texto):
    """
    Valida si el texto tiene el formato de placa peruano: XXX-### o ###-XXX
    """
    # Patrón para placas peruanas: 3 letras, guion, 3 números o viceversa
    patron1 = r'^[A-Z]{3}-\d{3}$'
    patron2 = r'^\d{3}-[A-Z]{3}$'
    
    if re.match(patron1, texto) or re.match(patron2, texto):
        return True
    return False

def limpiar_texto(texto):
    """
    Limpia el texto detectado por OCR
    """
    # Convertir a mayúsculas y eliminar espacios
    texto = texto.upper().strip()
    # Eliminar caracteres especiales excepto guiones
    texto = re.sub(r'[^A-Z0-9-]', '', texto)
    return texto

def detectar_placa(frame):
    """
    Detecta y lee texto de placas en el frame
    """
    # Convertir a escala de grises
    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    
    # Aplicar filtros para mejorar la detección
    gray = cv2.bilateralFilter(gray, 11, 17, 17)
    
    # Detectar bordes
    edged = cv2.Canny(gray, 30, 200)
    
    # Encontrar contornos
    contours, _ = cv2.findContours(edged.copy(), cv2.RETR_TREE, cv2.CHAIN_APPROX_SIMPLE)
    contours = sorted(contours, key=cv2.contourArea, reverse=True)[:10]
    
    placa_detectada = None
    
    # Buscar contorno rectangular (posible placa)
    for contour in contours:
        approx = cv2.approxPolyDP(contour, 10, True)
        
        if len(approx) == 4:  # Si es un rectángulo
            x, y, w, h = cv2.boundingRect(contour)
            
            # Filtrar por proporciones típicas de una placa
            aspect_ratio = w / float(h)
            if 2 < aspect_ratio < 5:  # Relación típica de placas
                # Extraer región de interés
                roi = gray[y:y+h, x:x+w]
                
                # Aplicar OCR
                resultado = reader.readtext(roi)
                
                for deteccion in resultado:
                    texto = limpiar_texto(deteccion[1])
                    
                    if validar_formato_placa(texto):
                        placa_detectada = texto
                        # Dibujar rectángulo en la placa detectada
                        cv2.rectangle(frame, (x, y), (x+w, y+h), (0, 255, 0), 2)
                        cv2.putText(frame, texto, (x, y-10), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (0, 255, 0), 2)
                        break
            
            if placa_detectada:
                break
    
    return frame, placa_detectada





def main():
    # Iniciar captura de video
    cap = cv2.VideoCapture(0)  # 0 para cámara por defecto
    
    if not cap.isOpened():
        print("Error: No se puede abrir la cámara")
        return
    
    print("Sistema de detección de placas iniciado...")
    print(f"API configurada: {API_URL}")
    print(f"ID Sede: {ID_SEDE}, ID Puerta: {ID_PUERTA}")
    print(f"Cooldown entre envíos: {TIEMPO_COOLDOWN} segundos")
    print("\nPresiona 'q' para salir\n")
    
    while True:
        ret, frame = cap.read()
        
        if not ret:
            print("Error: No se puede leer el frame")
            break
        
        # Detectar placa
        frame_procesado, placa = detectar_placa(frame)
        
        # Si se detectó una placa válida
        if placa:
            print(f"\n--- Placa detectada: {placa} ---")
            
            # Verificar si se puede enviar (cooldown)
            if puede_enviar_placa(placa):
                # Enviar a la API
                if enviar_placa_a_api(placa):
                    registrar_envio_placa(placa)
                    cv2.putText(frame_procesado, "ENVIADO A API", (10, 30), 
                              cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 0), 2)
                else:
                    cv2.putText(frame_procesado, "ERROR AL ENVIAR", (10, 30), 
                              cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 255), 2)
            else:
                tiempo_restante = TIEMPO_COOLDOWN - (datetime.now() - placas_enviadas[placa]).total_seconds()
                print(f"Cooldown activo. Espera {int(tiempo_restante)}s para reenviar")
                cv2.putText(frame_procesado, f"COOLDOWN: {int(tiempo_restante)}s", (10, 30), 
                          cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 165, 0), 2)
        
        # Mostrar el frame
        cv2.imshow('Detector de Placas', frame_procesado)
        
        # Salir con 'q'
        if cv2.waitKey(1) & 0xFF == ord('q'):
            break
    
    # Liberar recursos
    cap.release()
    cv2.destroyAllWindows()
    print("\nSistema detenido")

if __name__ == "__main__":
    main()