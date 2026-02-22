import cv2

# Funcion callback que se ejecuta cada vez que se hace click en la ventana
def click_event(event, x, y, flags, param):
    # Si se presiona el botуn izquierdo del ratуn, mostrar las coordenadas y dibujar un punto
    if event == cv2.EVENT_LBUTTONDOWN:
        print("Coordenadas: ({}, {})".format(x, y))
        # Dibuja un pequeсo cнrculo en el punto seleccionado
        cv2.circle(frame, (x, y), 5, (0, 0, 255), -1)
        cv2.imshow("Primer Frame", frame)

# Ruta al video (ajusta esta ruta a tu archivo)
video_path = "rtsp://refugio:refugio2026@192.168.21.11:554/stream1"

# Abrir el video
cap = cv2.VideoCapture(video_path)

if not cap.isOpened():
    print("Error al abrir el video")
    exit()

# Leer el primer frame
ret, frame = cap.read()
if not ret:
    print("Error al leer el primer frame")
    cap.release()
    exit()

# Mostrar el primer frame en una ventana
cv2.imshow("Primer Frame", frame)
# Asignar la funciуn callback para capturar clicks en la ventana
cv2.setMouseCallback("Primer Frame", click_event)

# Esperar a que se presione alguna tecla para cerrar la ventana
cv2.waitKey(0)
cv2.destroyAllWindows()
cap.release()
