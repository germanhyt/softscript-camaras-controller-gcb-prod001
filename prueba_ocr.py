import cv2
import numpy as np
from ultralytics import YOLO
import preprocesing as pr

# ===================== CONFIGURACIÓN MANUAL =====================
# Cámara y ROI de prueba
STREAM_URL = "rtsp://admin:@dmin123@192.168.1.62:554/0/profile5/media.smp"
# Coordenadas del polígono ROI (x, y)
ROI_COORDS = [(3, 796), (733, 571), (1565, 606), (1603, 1002)]

# Parámetros de filtrado
MIN_RATIO_PLATE = 0.95  # umbral de área dentro del ROI

# ===================== INICIALIZACIÓN DE MODELOS =====================
# Detector de placas (YOLO .engine)
model_plate = YOLO("placas.engine", task="detect")
# Reconocedor de texto (de preprocesing)
recognizer = pr.recognizer

# ===================== CAPTURA DE VÍDEO =====================
cap = cv2.VideoCapture(STREAM_URL)
if not cap.isOpened():
    print(f"ERROR: no se pudo abrir la fuente de vídeo: {STREAM_URL}")
    exit(1)

# Creamos el polígono ROI en formato de array float32 para intersección
roi_poly = np.array(ROI_COORDS, dtype=np.float32)

print("Iniciando prueba de OCR en vídeo. Presiona 'q' para salir.")

while True:
    ret, frame = cap.read()
    if not ret:
        break

    # Dibujar ROI en azul
    pts = np.array(ROI_COORDS, np.int32).reshape((-1, 1, 2))
    cv2.polylines(frame, [pts], isClosed=True, color=(255, 0, 0), thickness=2)

    # Detección de placas
    results = model_plate(frame)
    for res in results:
        for box in res.boxes:
            x1, y1, x2, y2 = box.xyxy[0].cpu().numpy().astype(int)
            # Intersección del rectángulo con el ROI
            rect = np.array([[x1, y1], [x2, y1], [x2, y2], [x1, y2]], dtype=np.float32)
            inter_area, _ = cv2.intersectConvexConvex(roi_poly, rect)
            bbox_area = float((x2 - x1) * (y2 - y1))
            if inter_area < MIN_RATIO_PLATE * bbox_area:
                continue

            # Recorte y preprocesado
            crop = frame[y1:y2, x1:x2]
            proc = pr.preprocess_image(crop, top_black=True, down_black=True)
            # Asegurar 3 canales para OCR
            if proc.ndim == 2:
                proc_bgr = cv2.cvtColor(proc, cv2.COLOR_GRAY2BGR)
            else:
                proc_bgr = proc

            # OCR de texto
            output = recognizer.predict(input=[proc_bgr], batch_size=1)
            if output:
                rec = output[0].json.get("res", {})
                rec_text = rec.get("rec_text", "??????")
            else:
                rec_text = "??????"

            # Formato placa peruana
            placa = pr.dar_formato_placa(rec_text, tipo="peru")

            # Dibujar bbox y texto en pantalla
            cv2.rectangle(frame, (x1, y1), (x2, y2), (0, 255, 0), 2)
            cv2.putText(frame, placa, (frame.shape[1] - 200, 30),
                        cv2.FONT_HERSHEY_SIMPLEX, 1.0, (0, 255, 0), 2)

    # Mostrar frame
    cv2.imshow("Prueba OCR Video", frame)
    if cv2.waitKey(1) & 0xFF == ord('q'):
        break

cap.release()
cv2.destroyAllWindows()
